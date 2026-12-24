import gzip
import json
import os
import time

import pytest
from conftest import URL, Browser, audit, erase, sql
from sqlalchemy import text
from itfactory import crypto, db, dbmove
from itfactory.core import moving
from itfactory.net import Refused
from test_vault import PW, account

SECOND = os.environ.get("TEST_DATABASE_URL_2", "")


def content(maint, user):
    i = account(maint, key={"do": "new"})
    user.post("/api/secrets", json={"kind": "password", "name": "mine", "value": "abc"})
    maint.post("/api/servers", json={"f": "web01.lab.test", "ip": "10.0.0.1", "env": "Lab"})
    maint.post("/api/subnets", json={"name": "N", "cidr": "10.1.0.0/24", "ranges": [{"type": "dhcp", "from": "10.1.0.5", "to": "10.1.0.9"}]})
    return i


def prints():
    with db.db.engine.connect() as c:
        return dbmove.fingerprint(c)


def test_backup_then_restore(maint, user):
    i = content(maint, user)
    before, data = prints(), dbmove.backup(db.db.engine, "a long password")
    assert PW.encode() not in data and b"svc-app" not in data
    maint.delete(f"/api/accounts/{i}")
    assert prints() != before
    dbmove.restore(db.db.engine, data, "a long password")
    assert prints() == before
    b = Browser()
    assert b.login("alice").status_code == 200 and b.post(f"/api/accounts/{i}/reveal", json={}).json() == {"value": PW}


def test_a_wrong_password_or_a_damaged_file_changes_nothing(maint, user):
    content(maint, user)
    before, data = prints(), dbmove.backup(db.db.engine, "a long password")
    for file, password in ((data, "another password"), (data[:-5] + b"xxxxx", "a long password"), (b"nonsense", "a long password"), (data[:40], "a long password")):
        with pytest.raises(Refused):
            dbmove.restore(db.db.engine, file, password)
    assert prints() == before


def test_a_backup_needs_the_same_master_key(maint):
    data, good = dbmove.backup(db.db.engine, "a long password"), crypto._box
    try:
        crypto.use_key(crypto.parse_key(crypto.new_key()))
        with pytest.raises(Refused, match="another master key"):
            dbmove.restore(db.db.engine, data, "a long password")
    finally:
        crypto._box = good


def as_made_by(data: bytes, **change) -> bytes:
    """The same backup file with other words in it, as another version makes it."""
    file = json.loads(gzip.decompress(crypto.unlock(data, "a long password")))
    for k, v in change.items():
        file[k] = v(file[k]) if callable(v) else v
    return crypto.lock(gzip.compress(json.dumps(file).encode()), "a long password")


def without(table: dict, column: str) -> dict:
    """The rows of a table without one column."""
    at = table["columns"].index(column)
    cut = lambda row: row[:at] + row[at + 1:]  # noqa: E731
    return {"columns": cut(table["columns"]), "rows": [cut(r) for r in table["rows"]]}


NEWER = ("prism_change", "cleanup_ask", "library_file", "library_link", "library_build", "devops_tool", "app_icon", "project_note", "dns_change", "account_place", "kube_change", "nkp_machine")


def before_it_operations(content: dict) -> dict:
    """What 2.4f wrote (tables 0026): no changes in Prism Central, no Clean up asks (2.5g), no library (2.6g), no journal and no DNS change (2.6k), accounts without what they open (2.6h), no machine for nkp (2.7d), and people without their role."""
    return {k: v for k, v in content.items() if k not in NEWER} | {"person": without(content["person"], "role"), "account": without(content["account"], "use")}


def test_a_backup_of_an_older_version_is_brought_up_to_this_one(maint, user):
    """2.5e: a server is lost, and its last export was made by an older version: the newest code takes it."""
    i = content(maint, user)
    sql("UPDATE person SET role = ''")
    before, data = prints(), dbmove.backup(db.db.engine, "a long password")
    old = as_made_by(data, version="2.4f", revision="0026", content=before_it_operations)
    maint.delete(f"/api/accounts/{i}")
    dbmove.restore(db.db.engine, old, "a long password")
    assert prints() == before and db.revision(db.db.engine) == db.newest_revision()
    b = Browser()
    assert b.login("alice").status_code == 200 and b.post(f"/api/accounts/{i}/reveal", json={}).json() == {"value": PW}
    db.migrate(db.db.engine)  # the next start has nothing to do


def test_an_older_backup_that_cannot_go_in_changes_nothing(maint, user):
    content(maint, user)
    before, data = prints(), dbmove.backup(db.db.engine, "a long password")
    twice = lambda c: before_it_operations(c) | {"server": {**c["server"], "rows": c["server"]["rows"] * 2}}  # noqa: E731
    with pytest.raises(Exception, match="duplicate key"):
        dbmove.restore(db.db.engine, as_made_by(data, revision="0026", content=twice), "a long password")
    assert prints() == before and db.revision(db.db.engine) == db.newest_revision()
    assert Browser().login("alice").status_code == 200


def test_a_backup_of_a_newer_version_says_which(maint):
    data = dbmove.backup(db.db.engine, "a long password")
    with pytest.raises(Refused, match=r"made by a newer version of IT Factory, 3\.1 \(here: 2\."):
        dbmove.restore(db.db.engine, as_made_by(data, version="3.1", revision="0099"), "a long password")
    with pytest.raises(Refused, match=r"made by a newer version of IT Factory \(here: 2\."):
        dbmove.restore(db.db.engine, as_made_by(data, version="", revision="0099"), "a long password")


def test_a_new_it_factory_is_known_from_one_in_use(maint):
    """rebuild.sh asks to type "replace" only when somebody used this IT Factory: not for what its first start wrote."""
    from itfactory.routes.look import first_texts
    from itfactory.tables import Setting

    def untouched():
        with db.db.engine.connect() as c:
            return dbmove.untouched(c)
    assert not untouched()  # a directory, people, Activity
    erase()
    db.migrate(db.db.engine)
    with db.session() as s:
        first_texts(s)
        s.add_all(Setting(key=k, value=v) for k, v in {"keycheck": {}, "tls": {"own": False}, "copies": {"itf-1": {}}, "turn": {"n": 0}, "updater:itf-1": {"ready": False}, "hoststats:itf-1": {}}.items())
        s.commit()
        assert untouched()
        s.get(Setting, "tls").value = {"own": True}  # a certificate of their own
        s.commit()
        assert not untouched()
        s.get(Setting, "tls").value = {"own": False}
        s.get(Setting, "look").value = {**s.get(Setting, "look").value, "welcome": "Our lab"}
        s.commit()
        assert not untouched()


def test_backup_through_the_page(maint):
    account(maint)
    r = maint.post("/api/db/backup", json={"password": "a long password"})
    assert r.status_code == 200 and r.content.startswith(crypto.BACKUP_MAGIC) and ".itfactory" in r.headers["content-disposition"]
    assert maint.post("/api/db/backup", json={"password": "short"}).status_code == 400
    r = maint.post("/api/db/restore", files={"file": ("b.itfactory", r.content)}, data={"password": "a long password"})
    assert r.status_code == 200, r.text
    assert Browser().login("alice").status_code == 200


def test_changing_the_master_key(maint):
    i = account(maint, key={"do": "new"})
    good, new = crypto._box, crypto.Box(crypto.parse_key(crypto.new_key()))
    try:
        n = dbmove.change_key(db.db.engine, good, new)
        assert n >= 3 and maint.post(f"/api/accounts/{i}/reveal", json={}).status_code == 500
        crypto._box = new
        db.check_key(db.db.engine)
        b = Browser()
        assert b.login("alice").status_code == 200 and b.post(f"/api/accounts/{i}/reveal", json={}).json() == {"value": PW} and "PRIVATE KEY" in b.post(f"/api/accounts/{i}/key").json()["value"]
    finally:
        crypto._box = good


def test_nothing_can_change_during_a_move(maint, user):
    i = account(maint)
    moving.on = True
    try:
        assert maint.post("/api/servers", json={"f": "x.lab.test", "ip": "10.0.0.1", "env": "Lab"}).status_code == 423
        assert user.get("/api/state").status_code == 200 and user.post(f"/api/accounts/{i}/reveal", json={}).status_code == 200
    finally:
        moving.on = False


def test_the_upgrade_can_run_twice_and_refuses_an_older_version(maint):
    account(maint)
    before = prints()
    db.migrate(db.db.engine)
    assert prints() == before
    sql("UPDATE alembic_version SET version_num = 'from-the-future'")
    with pytest.raises(RuntimeError, match="newer version"):
        db.migrate(db.db.engine)


needs_second = pytest.mark.skipif(not SECOND, reason="set TEST_DATABASE_URL_2 to a second empty database")


@needs_second
def test_copy_to_another_database(maint, user):
    content(maint, user)
    erase(SECOND)
    counts = dbmove.copy(db.db.engine, SECOND)
    assert counts["account"] == 1 and counts["personal_secret"] == 1
    other = db.make_engine(SECOND)
    with other.connect() as c:
        assert dbmove.fingerprint(c) == prints()
    with pytest.raises(Refused, match="not empty"):
        dbmove.copy(db.db.engine, SECOND)
    assert dbmove.check(SECOND, True)[-1]["ok"] is False
    other.dispose()


@needs_second
def test_a_database_used_by_something_else_is_refused():
    erase(SECOND)
    e = db.make_engine(SECOND)
    with e.begin() as c:
        c.execute(text("CREATE TABLE customers (x int)"))
    e.dispose()
    assert "something else" in dbmove.check(SECOND, True)[-1]["s"]


@needs_second
def test_moving_then_going_back(maint, user):
    from urllib.parse import urlsplit
    i = content(maint, user)
    erase(SECOND)
    u = urlsplit(SECOND)
    r = maint.post("/api/db/move", json={"host": u.hostname, "port": u.port or 5432, "name": u.path[1:], "user": u.username, "password": u.password, "enc": "none"})
    assert r.status_code == 200, r.text
    for _ in range(60):
        time.sleep(0.25)
        if not moving.on:
            break
    assert SECOND.rpartition("/")[2] in str(db.db.engine.url) and db.current_dsn() != URL
    b = Browser()
    assert b.login("alice").status_code == 200 and b.post(f"/api/accounts/{i}/reveal", json={}).json() == {"value": PW}
    assert any("Database moved" in x for x in audit()) and u.password not in (open(db._file()).read())
    assert b.post("/api/db/back").status_code == 403  # 2.3: an admin outside the maintenance group
    m = Browser()
    assert m.login("emergency").status_code == 200 and m.post("/api/db/back").status_code == 200
    assert str(db.db.engine.url.database) == URL.rpartition("/")[2] and Browser().login("alice").status_code == 200


def test_what_is_wrong_with_a_database_is_explained():
    assert "does not answer" in dbmove.check("postgresql://a:b@127.0.0.1:1/x?sslmode=disable", False)[0]["s"]
    assert "unknown to the DNS" in dbmove.check("postgresql://a:b@nowhere.invalid:5432/x", True)[0]["s"]


def test_backup_and_fingerprint_with_dates(maint, user):
    """2.0: projects and bookings hold dates (not times). The backup file, the S3 export and the move must carry them."""
    import datetime as dt
    from test_encryption import project_body
    content(maint, user)
    pid = maint.post("/api/projects", json=project_body()).json()["id"]
    before, data = prints(), dbmove.backup(db.db.engine, "a long password")  # failed before 2.0: "date is not JSON serializable"
    maint.delete(f"/api/projects/{pid}")
    dbmove.restore(db.db.engine, data, "a long password")
    assert prints() == before
    assert sql("SELECT start FROM project WHERE id = :i", i=pid)[0][0] == dt.date.fromisoformat(project_body()["start"])
