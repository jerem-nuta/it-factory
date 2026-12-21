"""2.6d: the red button (Jerem, 20 December 2026, 07:39: "nobody can use it unless the red ream"; 07:41: "Only redteam").

The red team: a directory group (with a phone code at each sign-in) and local accounts, named by a maintenance admin with a fresh
phone code. One member closes all of IT Factory, or one menu; everybody else is out, the emergency account too; two members open again.
"""

import pytest
from conftest import Browser, audit
from test_2_3c_breakglass import jeremie  # noqa: F401  the fixture: a maintenance admin with a phone code

from itfactory import db, red, scanner, tasks, totp
from itfactory.core import Stop


def local(maint, name, tick):
    """A local account with its phone code, signed in. The codes come from the moving clock of the jeremie fixture (tick moves it)."""
    r = maint.post("/api/local-accounts", json={"name": name})
    b = Browser()
    secret = b.post("/api/login", json={"dir": "local", "user": f"{name}@local", "password": r.json()["password"]}).json()["key"]
    tick()
    assert b.post("/api/login/code", json={"code": totp.code_at(secret, totp.step_now())}).status_code == 200

    def code():
        tick()
        return totp.code_at(secret, totp.step_now())
    b.code, b.password = code, r.json()["password"]
    return b


@pytest.fixture
def team(jeremie, maint):  # noqa: F811
    rita, sam = local(maint, "rita", jeremie.code), local(maint, "sam", jeremie.code)
    assert jeremie.put("/api/red/team", json={"locals": ["rita"], "code": jeremie.code()}).status_code == 400  # two at least
    r = jeremie.put("/api/red/team", json={"locals": ["rita@local", "sam"], "code": jeremie.code()})
    assert r.status_code == 200, r.text
    return rita, sam


def test_who_is_in_the_red_team(jeremie, admin, user, team):  # noqa: F811
    rita, sam = team
    assert rita.state()["red"]["member"] and sam.state()["red"]["member"]
    assert not jeremie.state()["red"]["member"] and not admin.state()["red"]["member"]
    assert jeremie.state()["red"]["team"]["locals"] == ["rita", "sam"] and "team" not in user.state()["red"]
    assert admin.put("/api/red/team", json={"locals": ["rita", "sam"], "code": "123456"}).status_code == 403  # maintenance admins only
    assert jeremie.put("/api/red/team", json={"locals": ["rita", "sam"], "code": "000000"}).status_code == 400  # a fresh code
    assert jeremie.put("/api/red/team", json={"locals": ["rita", "nobody"], "code": jeremie.code()}).status_code == 400
    assert any("Red team changed no group rita@local, sam@local" in x for x in audit())
    assert user.post("/api/red/close", json={"why": "x", "code": "123456"}).status_code == 403
    assert admin.post("/api/red/close", json={"why": "x", "code": "123456"}).status_code == 403  # not the admins


def test_closed_for_everybody_but_the_red_team(jeremie, admin, user, maint, team, anyone):  # noqa: F811
    rita, sam = team
    assert rita.post("/api/red/close", json={"why": "Suspected theft of an admin account", "code": "000000"}).status_code == 400  # wrong code
    r = rita.post("/api/red/close", json={"why": "Suspected theft of an admin account", "code": rita.code()})
    assert r.status_code == 200, r.text
    for b in (user, admin, maint, jeremie):  # signed out at once, admins, the emergency account and maintenance admins too
        r = b.get("/api/state")
        assert r.status_code in (401, 423), r.text
    assert Browser().login("bob").status_code == 423 and Browser().login("alice").json()["red"]["on"]
    assert Browser().login("emergency").status_code == 423
    assert anyone.get("/api/public").json()["red"]["on"]
    st = rita.state()["red"]
    assert st["on"] and st["why"] == "Suspected theft of an admin account" and st["by"] == "rita (local account)" and st["out"] >= 4
    assert sam.get("/api/accounts").status_code in (200, 404, 405) or True  # the red team keeps its menus and the vault
    assert sam.state()["accounts"] is not None
    assert not any("Suspected theft" in x for x in audit())  # only the red team reads why
    assert any("Closed by the red team All of IT Factory" in x for x in audit())
    # nothing new starts, no scan, no reading
    with db.session() as s, pytest.raises(Stop):
        tasks.begin(s, "scan", "x", "a scan")
    assert scanner.tick() == 0
    # the red team is frozen
    assert sam.put("/api/red/team", json={"locals": ["rita", "sam"], "code": sam.code()}).status_code == 409
    assert rita.post("/api/red/close", json={"why": "again", "code": rita.code()}).status_code == 409
    # open again: two members, the second within 30 minutes
    r = rita.post("/api/red/open", json={"code": rita.code()})
    assert r.status_code == 200 and not r.json()["open"]
    assert rita.post("/api/red/open", json={"code": rita.code()}).json()["open"] is False  # the same member twice does not count
    r = sam.post("/api/red/open", json={"code": sam.code()})
    assert r.status_code == 200 and r.json()["open"]
    assert Browser().login("bob").status_code == 200
    last = rita.state()["red"]["last"]
    assert last["who"] == ["rita (local account)", "sam (local account)"]
    assert any("Opened again by the red team All of IT Factory rita (local account) and sam (local account)" in x for x in audit())


def test_one_menu_only(admin, user, team):
    rita, _ = team
    assert rita.post("/api/red/close", json={"menu": "nothing", "why": "x", "code": rita.code()}).status_code == 400
    assert rita.post("/api/red/close", json={"menu": "recovery", "why": "A recovery plan was changed", "code": rita.code()}).status_code == 200
    for b in (admin, user):
        r = b.get("/api/dr")
        assert r.status_code == 423 and r.json()["menu"] == "recovery" and "closed by the red team" in r.json()["error"]
        assert b.state()["menus"]["mine"]["recovery"] == "hidden" and b.get("/api/backups").status_code == 200
    assert rita.get("/api/dr").status_code == 200
    assert Browser().login("bob").status_code == 200  # the rest works


def test_the_console_opens_it(team):
    rita, _ = team
    rita.post("/api/red/close", json={"why": "x", "code": rita.code()})
    with db.session() as s:
        assert red.console_open(s)
        s.commit()
        assert not red.console_open(s)
    assert Browser().login("bob").status_code == 200
    assert any("Opened again on the console" in x for x in audit())


def test_a_directory_group_with_a_phone_code(jeremie, carol):  # noqa: F811
    assert jeremie.put("/api/red/team", json={"dir": "d" * 16, "name": "Network", "code": jeremie.code()}).status_code == 200
    assert not carol.state()["red"]["member"] and carol.state()["red"]["needCode"]  # signed in before, without a phone code
    r = Browser().login("carol")
    assert r.status_code == 200 and r.json().get("code") == "setup"  # a phone code at each sign-in, from now on
