import datetime as dt

from conftest import DIR, DOMAIN, Browser, audit, sql
from itfactory import app as web_app


def test_right_password(anyone):
    r = anyone.login("bob")
    assert r.status_code == 200 and r.json() == {"role": "User"}
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie
    assert anyone.state()["me"] == {"id": f"bob@{DOMAIN}", "name": "Bob User", "emergency": False, "local": False}
    assert anyone.state()["mv"] == {"on": False, "needCode": False}


def test_wrong_password_and_unknown_person_look_the_same(anyone):
    a, b = anyone.login("bob", "nope"), anyone.login("nobody", "nope")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_five_wrong_passwords_then_a_pause(anyone):
    for _ in range(5):
        assert anyone.login("bob", "nope").status_code == 401
    assert anyone.login("bob").status_code == 429  # even with the right password
    assert anyone.login("carol").status_code == 200  # others are not affected


def test_the_pause_cannot_be_avoided_by_writing_the_name_differently(anyone):
    for name in ("bob", "BOB", f"bob@{DOMAIN}", "LAB\\bob", " bob "):
        assert anyone.login(name, "nope").status_code == 401
    assert anyone.login("bob").status_code == 429


def test_no_group_no_entry(anyone):
    r = anyone.login("nina")
    assert r.status_code == 403 and "group" in r.json()["error"] and anyone.get("/api/state").status_code == 401


def test_admin_wins_when_in_both_groups(anyone):
    assert anyone.login("adam").json() == {"role": "Admin"}


def test_rights_are_checked_again_at_every_request(anyone, admin):
    anyone.login("bob")
    assert admin.put("/api/rights", json={"map": {f"{DIR}|Admins": "Admin"}}).status_code == 200
    assert anyone.get("/api/state").status_code == 401


def test_turning_a_directory_off_ends_its_sessions(user):
    assert user.get("/api/state").status_code == 200
    sql('UPDATE directory SET "on" = false')
    assert user.get("/api/state").status_code == 401


def test_an_admin_cannot_lock_everyone_out(admin):
    assert admin.put("/api/rights", json={"map": {f"{DIR}|Users": "User"}}).status_code == 400
    assert admin.post(f"/api/dirs/{DIR}/switch").status_code == 409
    assert admin.delete(f"/api/dirs/{DIR}").status_code == 409


def test_session_ends_when_idle(user):
    sql("UPDATE session SET used = now() - interval '31 minutes'")
    assert user.get("/api/state").status_code == 401


def test_session_ends_after_ten_hours_even_when_used(user):
    sql("UPDATE session SET created = now() - interval '11 hours', used = now()")
    assert user.get("/api/state").status_code == 401


def test_signing_out_really_ends_the_session(user):
    cookie = user.cookies["itfactory_session"]
    user.post("/api/logout")
    other = Browser()
    other.cookies.set("itfactory_session", cookie)
    assert other.get("/api/state").status_code == 401


def test_the_cookie_itself_is_not_in_the_database(user):
    cookie = user.cookies["itfactory_session"]
    assert cookie not in str(sql("SELECT * FROM session"))


def test_another_site_cannot_act_for_someone(user):
    body = {"kind": "password", "name": "x", "value": "y"}
    assert user.post("/api/secrets", json=body, headers={"X-It-Factory": ""}).status_code == 403
    assert user.post("/api/secrets", json=body, headers={"Origin": "https://evil.test"}).status_code == 403
    assert user.post("/api/secrets", json=body, headers={"Origin": "https://it-factory.test"}).status_code == 200


def test_emergency_account_is_recorded(anyone):
    assert anyone.login("emergency").json() == {"role": "Admin"}
    assert any("emergency@local Emergency sign-in" in x for x in audit())
    sql("UPDATE setting SET value = jsonb_set(value, '{on}', 'false') WHERE key = 'emergency'")
    assert anyone.get("/api/state").status_code == 401 and Browser().login("emergency").status_code == 401


def test_every_attempt_is_recorded(anyone):
    anyone.login("bob", "nope"), anyone.login("nina"), anyone.login("bob")
    text = "\n".join(audit())
    assert "bob@lab.test Sign-in refused" in text and "nina@lab.test Sign-in refused" in text and "bob@lab.test Signed in" in text and "nope" not in text


def test_security_headers_and_redirect(anyone):
    r = anyone.get("/")
    assert "script-src 'self'" in r.headers["content-security-policy"] and "unsafe-inline" not in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY" and anyone.get("/api/public").headers["cache-control"] == "no-store"
    from itfactory import __version__
    assert anyone.get("/api/public").json()["version"] == __version__  # shown on the sign-in page and in the menu
    web_app.redirect_to["https"] = "8443"
    r = anyone.get("http://it-factory.test:8080/a?b=1", follow_redirects=False)
    assert r.status_code == 308 and r.headers["location"] == "https://it-factory.test:8443/a?b=1"
    assert anyone.get("http://it-factory.test/health").status_code == 200


def test_maintenance(user, admin, maint):
    assert admin.put("/api/maintenance", json={"on": True, "mode": "ro", "msg": "Soon"}).status_code == 403  # 2.3: the Maintenance view
    assert maint.put("/api/maintenance", json={"on": True, "mode": "ro", "msg": "Soon"}).status_code == 200
    assert user.get("/api/state").status_code == 200
    assert user.post("/api/secrets", json={"kind": "password", "name": "x", "value": "y"}).status_code == 423
    maint.put("/api/maintenance", json={"on": True, "mode": "closed", "msg": "Closed"})
    r = user.get("/api/state")
    assert r.status_code == 503 and r.json()["closed"]["msg"] == "Closed" and admin.get("/api/state").status_code == 200
    maint.put("/api/maintenance", json={"on": False})
    assert user.get("/api/state").status_code == 200


def test_expired_attempts_are_forgotten(anyone):
    for _ in range(5):
        anyone.login("bob", "nope")
    sql("UPDATE login_attempt SET at = at - :d", d=dt.timedelta(minutes=31))  # the pause lasts 30 minutes since 1.2
    assert anyone.login("bob").status_code == 200
