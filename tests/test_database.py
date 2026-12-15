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


def content(admin, user):
    i = account(admin, key={"do": "new"})
    user.post("/api/secrets", json={"kind": "password", "name": "mine", "value": "abc"})
    admin.post("/api/servers", json={"f": "web01.lab.test", "ip": "10.0.0.1", "env": "Lab"})
    admin.post("/api/subnets", json={"name": "N", "cidr": "10.1.0.0/24", "ranges": [{"type": "dhcp", "from": "10.1.0.5", "to": "10.1.0.9"}]})
    return i


def prints():
    with db.db.engine.connect() as c:
        return dbmove.fingerprint(c)


def test_backup_then_restore(admin, user):
    i = content(admin, user)
    before, data = prints(), dbmove.backup(db.db.engine, "a long password")
    assert PW.encode() not in data and b"svc-app" not in data
    admin.delete(f"/api/accounts/{i}")
    assert prints() != before
    dbmove.restore(db.db.engine, data, "a long password")
    assert prints() == before
    b = Browser()
    assert b.login("alice").status_code == 200 and b.post(f"/api/accounts/{i}/reveal", json={}).json() == {"value": PW}


def test_a_wrong_password_or_a_damaged_file_changes_nothing(admin, user):
    content(admin, user)
    before, data = prints(), dbmove.backup(db.db.engine, "a long password")
    for file, password in ((data, "another password"), (data[:-5] + b"xxxxx", "a long password"), (b"nonsense", "a long password"), (data[:40], "a long password")):
        with pytest.raises(Refused):
            dbmove.restore(db.db.engine, file, password)
    assert prints() == before


def test_a_backup_needs_the_same_master_key(admin):
    data, good = dbmove.backup(db.db.engine, "a long password"), crypto._box
    try:
        crypto.use_key(crypto.parse_key(crypto.new_key()))
        with pytest.raises(Refused, match="another master key"):
            dbmove.restore(db.db.engine, data, "a long password")
    finally:
        crypto._box = good


def test_backup_through_the_page(admin):
    account(admin)
    r = admin.post("/api/db/backup", json={"password": "a long password"})
    assert r.status_code == 200 and r.content.startswith(crypto.BACKUP_MAGIC) and ".itfactory" in r.headers["content-disposition"]
    assert admin.post("/api/db/backup", json={"password": "short"}).status_code == 400
    r = admin.post("/api/db/restore", files={"file": ("b.itfactory", r.content)}, data={"password": "a long password"})
    assert r.status_code == 200, r.text
    assert Browser().login("alice").status_code == 200


def test_changing_the_master_key(admin):
    i = account(admin, key={"do": "new"})
    good, new = crypto._box, crypto.Box(crypto.parse_key(crypto.new_key()))
    try:
        n = dbmove.change_key(db.db.engine, good, new)
        assert n >= 3 and admin.post(f"/api/accounts/{i}/reveal", json={}).status_code == 500
        crypto._box = new
        db.check_key(db.db.engine)
        b = Browser()
        assert b.login("alice").status_code == 200 and b.post(f"/api/accounts/{i}/reveal", json={}).json() == {"value": PW} and "PRIVATE KEY" in b.post(f"/api/accounts/{i}/key").json()["value"]
    finally:
        crypto._box = good


def test_nothing_can_change_during_a_move(admin, user):
    i = account(admin)
    moving.on = True
    try:
        assert admin.post("/api/servers", json={"f": "x.lab.test", "ip": "10.0.0.1", "env": "Lab"}).status_code == 423
        assert user.get("/api/state").status_code == 200 and user.post(f"/api/accounts/{i}/reveal", json={}).status_code == 200
    finally:
        moving.on = False


def test_the_upgrade_can_run_twice_and_refuses_an_older_version(admin):
    account(admin)
    before = prints()
    db.migrate(db.db.engine)
    assert prints() == before
    sql("UPDATE alembic_version SET version_num = 'from-the-future'")
    with pytest.raises(RuntimeError, match="newer version"):
        db.migrate(db.db.engine)


needs_second = pytest.mark.skipif(not SECOND, reason="set TEST_DATABASE_URL_2 to a second empty database")


@needs_second
def test_copy_to_another_database(admin, user):
    content(admin, user)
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
def test_moving_then_going_back(admin, user):
    from urllib.parse import urlsplit
    i = content(admin, user)
    erase(SECOND)
    u = urlsplit(SECOND)
    r = admin.post("/api/db/move", json={"host": u.hostname, "port": u.port or 5432, "name": u.path[1:], "user": u.username, "password": u.password, "enc": "none"})
    assert r.status_code == 200, r.text
    for _ in range(60):
        time.sleep(0.25)
        if not moving.on:
            break
    assert SECOND.rpartition("/")[2] in str(db.db.engine.url) and db.current_dsn() != URL
    b = Browser()
    assert b.login("alice").status_code == 200 and b.post(f"/api/accounts/{i}/reveal", json={}).json() == {"value": PW}
    assert any("Database moved" in x for x in audit()) and u.password not in (open(db._file()).read())
    assert b.post("/api/db/back").status_code == 200
    assert str(db.db.engine.url.database) == URL.rpartition("/")[2] and Browser().login("alice").status_code == 200


def test_what_is_wrong_with_a_database_is_explained():
    assert "does not answer" in dbmove.check("postgresql://a:b@127.0.0.1:1/x?sslmode=disable", False)[0]["s"]
    assert "unknown to the DNS" in dbmove.check("postgresql://a:b@nowhere.invalid:5432/x", True)[0]["s"]


def test_bringing_over_the_data_of_strongbox(admin, user):
    """1.0e: a database restored from Strongbox 1.0c is still under the labels and key of Strongbox. from-strongbox opens it."""
    i = content(admin, user)
    itfactory, old_key = crypto._box, crypto.parse_key(crypto.new_key())
    strongbox = crypto.Box(old_key, b"strongbox")
    sql("INSERT INTO setting (key, value) VALUES ('general', '{\"name\": \"Strongbox\", \"mode\": \"https\"}') ON CONFLICT (key) DO UPDATE SET value = excluded.value")
    assert dbmove.change_key(db.db.engine, itfactory, strongbox) >= 3  # now it is what Strongbox 1.0c left
    with pytest.raises(crypto.KeyProblem):
        db.check_key(db.db.engine)  # 1.0d started empty next to it: this is why
    with pytest.raises(crypto.KeyProblem, match="does not open"):
        dbmove.from_strongbox(db.db.engine, crypto.parse_key(crypto.new_key()), itfactory)
    assert dbmove.from_strongbox(db.db.engine, old_key, itfactory) >= 3
    db.check_key(db.db.engine)
    with pytest.raises(crypto.KeyProblem, match="already readable"):
        dbmove.from_strongbox(db.db.engine, old_key, itfactory)  # running it twice changes nothing
    assert sql("SELECT count(*) FROM session")[0][0] == 0
    b = Browser()
    assert b.login("alice").status_code == 200 and b.post(f"/api/accounts/{i}/reveal", json={}).json() == {"value": PW}
    st = b.state()
    assert [s["f"] for s in st["servers"]] == ["web01.lab.test"] and [s["name"] for s in st["subnets"]] == ["N"]
    assert sql("SELECT value->>'name' FROM setting WHERE key = 'general'")[0][0] == "IT Factory" and b.get("/api/public").json()["app"] == "IT Factory"


def test_backup_and_fingerprint_with_dates(admin, user):
    """2.0: projects and bookings hold dates (not times). The backup file, the S3 export and the move must carry them."""
    import datetime as dt
    from test_encryption import project_body
    content(admin, user)
    pid = admin.post("/api/projects", json=project_body()).json()["id"]
    before, data = prints(), dbmove.backup(db.db.engine, "a long password")  # failed before 2.0: "date is not JSON serializable"
    admin.delete(f"/api/projects/{pid}")
    dbmove.restore(db.db.engine, data, "a long password")
    assert prints() == before
    assert sql("SELECT start FROM project WHERE id = :i", i=pid)[0][0] == dt.date.fromisoformat(project_body()["start"])
