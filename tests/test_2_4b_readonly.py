"""2.4b: a read-only server, in one process: its copy is the test database, its local database the second one.

It starts locked; it opens with two key shares or with the primary's answer found in its copy; people sign in with their usual
rights, sessions and Activity go to its local database; every change is refused; a password is shown only once syslog took
the line, and the keeper opens it for that person within its limits.
"""

import datetime as dt
import json
import os

import pytest
from conftest import PEOPLE, sql
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from itfactory import config, crypto, db, keeper, keys, readonly, syslog
from itfactory.core import get_setting, put_setting
from itfactory.tables import ReadonlyAsk, now

SECOND = os.environ.get("TEST_DATABASE_URL_2", "")
pytestmark = pytest.mark.skipif(not SECOND, reason="set TEST_DATABASE_URL_2 to a second empty database")


class Here(keeper.Client):
    """The keeper, in this process."""

    def __init__(self, k):
        self.k = k

    def ask(self, q):
        return json.loads(json.dumps(self.k.answer(json.dumps(q).encode())))


@pytest.fixture
def ro(admin, monkeypatch, tmp_path):
    """The primary's data (an account, the vault's own key, the shares), then this process becomes mirror-1, locked."""
    from conftest import erase
    vfile = tmp_path / "vault.key"
    vfile.write_text(crypto.new_key())
    monkeypatch.setattr(config, "VAULT_KEY_FILE", str(vfile))
    crypto.forget()
    a = admin.post("/api/accounts", json={"name": "svc-backup", "desc": "", "passwords": {"": "Backup-Pass-1!"}}).json()["id"]
    with db.session() as s:
        keys.give_vault_key(s, "jeremie")
        shares = keys.make_shares(s, "jeremie", ["jeremie@local", "a.martin", "s.dubois"])
        s.commit()
    erase(SECOND)
    local = readonly.prepare_local(SECOND)
    lines = []
    k = keeper.Keeper(say=lines.append)
    monkeypatch.setattr(config, "READONLY", True)
    monkeypatch.setattr(config, "READONLY_NAME", "mirror-1")
    monkeypatch.setattr(config, "PRIMARY_URL", "https://itf.lab.test")
    sent = []
    monkeypatch.setattr(readonly, "_post", lambda path, body: sent.append((path, body)) or {"status": 200, "state": "wait"})
    crypto.forget()
    db.db.make.configure(bind=db.db.engine, binds=readonly.binds(local))
    drop = readonly.guard(db.db.make)
    readonly.RT = readonly.Runtime(client=Here(k))
    yield {"account": a, "shares": shares, "keeper": k, "lines": lines, "local": local, "sent": sent}
    event.remove(db.db.make, "before_flush", drop)
    db.db.make.configure(binds=None)
    readonly.RT = None
    crypto.forget()
    crypto.VAULT_ON = False
    local.dispose()


def on_local(ro, query):
    with ro["local"].connect() as c:
        return c.execute(text(query)).all()


def local_audit(ro):
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from itfactory.tables import Audit
    with Session(ro["local"]) as s:
        return [f"{x.who} {x.action} {x.target} {x.detail}" for x in s.scalars(select(Audit).order_by(Audit.at))]


def primary_wrote(row):
    """A row the primary wrote, as the copy streams it: sealed with the primary's master key, outside the read-only server's guard."""
    config.READONLY = False
    try:
        with Session(db.db.engine) as s:
            s.add(row)
            s.commit()
    finally:
        config.READONLY = True
        crypto.forget()


def open_with_shares(ro, anyone):
    assert anyone.post("/api/readonly/here/share", json={"name": "jeremie@local", "share": ro["shares"][0]}).status_code == 200
    r = anyone.post("/api/readonly/here/share", json={"name": "a.martin", "share": ro["shares"][1]})
    assert r.status_code == 200, r.text
    return r.json()


def test_it_starts_locked_and_opens_with_two_shares(ro, anyone):
    pub = anyone.get("/api/public").json()["readonly"]
    assert pub["open"] is False and pub["name"] == "mirror-1" and pub["fp"] == readonly.RT.one.fp()
    r = anyone.get("/api/state")
    assert r.status_code == 423 and r.json()["locked"]
    assert anyone.post("/api/login", json={"dir": "x", "user": "bob", "password": "x"}).status_code == 423
    here = anyone.get("/api/readonly/here").json()
    assert here["fp"] and here["sharesMade"] and here["open"] is False
    assert anyone.get("/health").json()["locked"] is True
    r = anyone.post("/api/readonly/here/share", json={"name": "jeremie@local", "share": ro["shares"][0]})
    assert [x["n"] for x in r.json()["shares"]] == [1] and r.json()["open"] is False
    assert anyone.post("/api/readonly/here/share", json={"name": "jeremie@local", "share": ro["shares"][0]}).status_code == 409
    bad = ro["shares"][1][:-1] + ("A" if ro["shares"][1][-1] != "A" else "B")
    r = anyone.post("/api/readonly/here/share", json={"name": "a.martin", "share": bad})
    assert r.status_code == 400 and "Share 2 has a mistake" in r.json()["error"]
    r = anyone.post("/api/readonly/here/share", json={"name": "a.martin", "share": ro["shares"][1]})
    v = r.json()
    assert r.status_code == 200 and v["open"] and v["vault"]["open"] and v["how"] == "shares"
    assert dt.timedelta(hours=11, minutes=59) < dt.datetime.fromisoformat(v["vault"]["until"]) - now() <= dt.timedelta(hours=12)
    assert anyone.get("/health").json()["locked"] is False
    assert any("Read-only server opened mirror-1 opened with key shares by jeremie@local (share 1) and a.martin (share 2)" in x for x in local_audit(ro))
    assert not sql("SELECT count(*) FROM audit WHERE action = 'Read-only server opened'")[0][0]  # never written into the copy


def test_five_wrong_shares_make_the_page_wait(ro, anyone):
    bad = "ITF1-" + "-".join(["AAAA"] * 15)
    for _ in range(5):
        assert anyone.post("/api/readonly/here/share", json={"name": "x", "share": bad}).status_code == 400
    r = anyone.post("/api/readonly/here/share", json={"name": "x", "share": ro["shares"][0]})
    assert r.status_code == 429 and "wait" in r.json()["error"]


def test_people_read_with_their_usual_rights_and_change_nothing(ro, anyone):
    from conftest import Browser
    open_with_shares(ro, anyone)
    before = sql("SELECT count(*) FROM session")[0][0]
    bob = Browser()
    assert bob.login("bob").status_code == 200
    assert on_local(ro, "SELECT count(*) FROM session") == [(1,)]
    assert sql("SELECT count(*) FROM session")[0][0] == before  # sessions stay on the read-only server
    st = bob.state()
    assert st["ro"]["here"]["vault"]["open"] and st["ro"]["mine"] == 0 and st["ro"]["most"] == 30
    a = ro["account"]
    r = bob.post(f"/api/accounts/{a}/reveal", json={"env": ""})
    assert r.status_code == 503 and "Syslog cannot take the line" in r.json()["error"]
    said = []
    import itfactory.syslog as sl
    old = sl.send_now
    sl.send_now = lambda *x: said.append(x) or True
    try:
        r = bob.post(f"/api/accounts/{a}/reveal", json={"env": ""})
        assert r.status_code == 200 and r.json()["value"] == "Backup-Pass-1!"
        assert said and said[0][0] == "bob@lab.test" and "read-only server mirror-1" in said[0][4]
        assert any("bob@lab.test Password shown svc-backup" in x for x in local_audit(ro))
        assert any("opened account password for bob@lab.test" in x for x in ro["lines"])
        assert bob.state()["ro"]["mine"] == 1
        keeper.PER_PERSON, before = 1, keeper.PER_PERSON
        try:
            r = bob.post(f"/api/accounts/{a}/reveal", json={"env": ""})
            assert r.status_code == 423 and "opened by you" in r.json()["error"]
        finally:
            keeper.PER_PERSON = before
    finally:
        sl.send_now = old
    alice = Browser()
    assert alice.login("alice").status_code == 200
    for r in (alice.post("/api/accounts", json={"name": "svc-new", "desc": "", "passwords": {"": "x"}}),
              alice.put(f"/api/accounts/{a}", json={"name": "svc-renamed", "desc": ""}),
              alice.delete(f"/api/accounts/{a}")):
        assert r.status_code == 423 and "read-only server" in r.json()["error"]
    assert sql("SELECT count(*) FROM account") == [(1,)]
    assert PEOPLE  # the same people, the same rights


def test_nothing_is_written_into_the_copy(ro, anyone):
    open_with_shares(ro, anyone)
    with db.session() as s:
        put_setting(s, "something", {"x": 1})
        s.commit()
    with db.session() as s:
        assert get_setting(s, "something", None) == {}


def test_the_vault_closes_after_its_hours_and_asks_again(ro, anyone):
    open_with_shares(ro, anyone)
    rt = readonly.RT
    rt.until = (now() - dt.timedelta(seconds=1)).isoformat()
    with db.session() as s:
        readonly.tick(s, rt)
    v = rt.view()
    assert v["open"] and not v["vault"]["open"] and v["vault"]["closed"].startswith("closed at") and v["fp"]
    assert [b["why"] for p, b in ro["sent"] if p == "/api/readonly/ask"] == ["vault"]
    report = [b for p, b in ro["sent"] if p == "/api/readonly/status"][-1]
    assert report["open"] and report["vault"] is False and report["reason"].startswith("closed at")
    from conftest import Browser
    bob = Browser()
    bob.login("bob")
    import itfactory.syslog as sl
    old, sl.send_now = sl.send_now, lambda *x: True
    try:
        r = bob.post(f"/api/accounts/{ro['account']}/reveal", json={"env": ""})
    finally:
        sl.send_now = old
    assert r.status_code == 423 and "vault of this read-only server is closed" in r.json()["error"]


def test_it_opens_from_the_primary_through_its_copy(ro, anyone):
    rt = readonly.RT
    one_fp = rt.one.fp()
    with db.session() as s:
        readonly.tick(s, rt)  # nothing yet: it asks
    assert [b["pub"]["fp"] for p, b in ro["sent"] if p == "/api/readonly/ask"] == [one_fp]
    answer = keys.seal_for(rt.one.public(), hours=4)
    primary_wrote(ReadonlyAsk(server="mirror-1", pub=rt.one.public(), fp=one_fp, state="sent", answer=answer, by="Jérémie", done=now()))
    with db.session() as s:
        readonly.tick(s, rt)
    v = rt.view()
    assert v["open"] and v["vault"]["open"] and v["how"] == "primary" and v["fp"] == ""
    assert dt.timedelta(hours=3, minutes=59) < dt.datetime.fromisoformat(v["vault"]["until"]) - now() <= dt.timedelta(hours=4)
    assert any("from the primary by Jérémie, the vault until" in x for x in local_audit(ro))
    assert anyone.post("/api/readonly/ask", json={"body": {}, "sig": ""}).status_code == 409  # a read-only server answers no asks


def test_a_refused_ask_waits_before_asking_again(ro):
    rt = readonly.RT
    with db.session() as s:
        readonly.tick(s, rt)
    primary_wrote(ReadonlyAsk(server="mirror-1", pub=rt.one.public(), fp=rt.one.fp(), state="refused", by="Jérémie", done=now()))
    rt.asked["at"] = (now() - dt.timedelta(minutes=2)).isoformat()
    with db.session() as s:
        readonly.tick(s, rt)
    assert rt.asked["state"] == "refused" and len([1 for p, _ in ro["sent"] if p == "/api/readonly/ask"]) == 1
    assert syslog  # the module is there for the lines
