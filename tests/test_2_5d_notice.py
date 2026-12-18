"""2.5d: the notice of the sign-in page is accepted once by each person (Jerem, 18 December 20:34: "Once someone accepts the disclaimer you
don't have to keep it no ?"), after the right password and before anything opens; once more when its text changes."""

import test_sso
from conftest import DIR, EMERGENCY, PEOPLE, Browser, audit, sql
from itfactory import totp
from test_look_vpcs import save

TEXT = "Beta: pages can change.\nYour actions are recorded."


def sign_in(b, who, **more):
    r = b.post("/api/login", json={"dir": DIR, "user": who, "password": PEOPLE[who][0], **more})
    assert r.status_code == 200, r.text
    return r.json()


def opens(b):
    return b.get("/api/state").status_code == 200


def test_once_for_each_person_and_again_when_the_text_changes(admin):
    assert save(admin, notice=TEXT, accept=True).status_code == 200
    bob = Browser()
    assert sign_in(bob, "bob") == {"notice": TEXT} and not opens(bob)  # the password was right: nothing is open yet
    assert bob.post("/api/login/accept").json() == {"role": "User"} and opens(bob)
    again = Browser()  # another browser, another day
    assert sign_in(again, "bob") == {"role": "User"} and opens(again)
    assert sign_in(Browser(), "carol") == {"notice": TEXT}  # carol has not accepted it
    log = [a for a in audit() if "Notice accepted" in a]
    assert len(log) == 1 and log[0].startswith("bob@") and admin.state()["look"]["said"] == 1
    # the prefs of the person are kept beside it
    assert bob.put("/api/me/prefs", json={"size": "l"}).status_code in (200, 400, 422)
    assert sign_in(Browser(), "bob") == {"role": "User"}
    # its text changes: once more, at the next sign-in; a session already open goes on
    assert save(admin, notice=TEXT + "\nNew rule.", accept=True).status_code == 200 and opens(bob)
    assert sign_in(Browser(), "bob") == {"notice": TEXT + "\nNew rule."} and admin.state()["look"]["said"] == 0
    # nobody has to accept it any more: it is on the sign-in page, as before
    assert save(admin, notice=TEXT, accept=False).status_code == 200 and sign_in(Browser(), "carol") == {"role": "User"}


def test_without_the_right_password_there_is_nothing_to_accept(admin):
    assert save(admin, notice=TEXT, accept=True).status_code == 200
    b = Browser()
    assert b.post("/api/login", json={"dir": DIR, "user": "bob", "password": "wrong"}).status_code == 401
    assert b.post("/api/login/accept").status_code == 401 and not opens(b)
    assert sign_in(b, "bob")["notice"]
    sql("update pending_sign_in set created = now() - interval '6 minutes'")
    r = b.post("/api/login/accept")
    assert r.status_code == 401 and "took too long" in r.json()["error"] and not opens(b)
    assert b.post("/api/login/accept", headers={"X-It-Factory": ""}).status_code == 403  # only from IT Factory's own pages


def test_the_phone_code_still_comes_after_it(admin):
    assert save(admin, notice=TEXT, accept=True).status_code == 200
    assert admin.put("/api/signin-rules", json={"mfa": "all", "idle": 30, "pause": 15}).status_code == 200
    b = Browser()
    assert sign_in(b, "bob") == {"notice": TEXT}
    d = b.post("/api/login/accept").json()
    assert d["code"] == "setup" and not opens(b)  # accepted: the code is still missing
    codes = b.post("/api/login/code", json={"code": totp.code_at(d["key"], totp.step_now())}).json()
    assert len(codes["codes"]) == 10 and opens(b)
    assert sign_in(Browser(), "bob") == {"code": "ask"}  # no notice the second time
    # the code never opens what the notice keeps closed
    assert save(admin, notice="Other text.", accept=True).status_code == 200
    b = Browser()
    assert sign_in(b, "bob") == {"notice": "Other text."}
    r = b.post("/api/login/code", json={"code": totp.code_at(d["key"], totp.step_now() + 1)})
    assert r.status_code == 401 and "Accept the notice first" in r.json()["error"] and not opens(b)


def test_the_emergency_account_accepts_it_once_too(admin):
    assert save(admin, notice=TEXT, accept=True).status_code == 200
    enter = lambda b: b.post("/api/login", json={"dir": "local", "user": "emergency", "password": EMERGENCY}).json()  # noqa: E731
    b = Browser()
    assert enter(b) == {"notice": TEXT} and b.post("/api/login/accept").json() == {"role": "Admin"} and opens(b)
    assert enter(Browser()) == {"role": "Admin"}
    assert sum("Emergency sign-in" in a for a in audit()) == 2


provider = test_sso.provider
providers = test_sso.providers


def test_after_single_sign_on_too(providers, provider, admin):
    """The provider sends the person back: the page Notice, then the same acceptance."""
    assert save(admin, notice=TEXT, accept=True).status_code == 200
    b = Browser()
    r, _q = test_sso.oidc(b, provider)
    assert r.status_code == 303 and r.headers["location"] == "/#Notice" and not opens(b)
    assert b.post("/api/login/accept").status_code == 200 and opens(b)
    b = Browser()
    r, _q = test_sso.oidc(b, provider)
    assert r.headers["location"] == "/#Main" and opens(b)
