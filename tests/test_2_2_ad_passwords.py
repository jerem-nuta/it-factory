"""2.2: AD passwords: settings, an expired password at sign-in, My AD password, the banner. With the directory played here.

The same operations against a real Samba Active Directory are in test_2_2_ad_samba.py.
"""

import struct
import uuid

import pytest
from conftest import DIR, PEOPLE, Browser, audit, fake_sign_in, sql

from itfactory import adpw, directory
from itfactory.routes import adpasswords


def acts() -> str:
    return "\n".join(audit())


def _settings(admin, **more):
    body = {"warn": 14, "banner": True, "expired": True, "mine": True, "reset": False, "rot": False, "approve": True, "team": "", "time": "", "dirs": {}} | more
    return admin.put("/api/adpw", json=body)


def test_settings_are_checked(admin, user):
    assert user.put("/api/adpw", json={}).status_code == 403
    r = _settings(admin, dirs={DIR: {"acc": "", "ous": ["Service Accounts"]}})
    assert r.status_code == 400 and "as a DN of lab.test" in r.json()["error"]
    r = _settings(admin, dirs={DIR: {"acc": "", "ous": ["OU=Service Accounts,DC=other,DC=test"]}})
    assert r.status_code == 400
    r = _settings(admin, reset=True, approve=False, dirs={DIR: {"acc": "", "ous": ["OU=Service Accounts,DC=lab,DC=test"]}})
    assert r.status_code == 400 and "account that resets" in r.json()["error"]
    acc = admin.post("/api/accounts", json={"name": "svc-reset", "passwords": {"": "Reset-Passw0rd-1"}, "approval": {"by": "", "max": 4}}).json()
    acc_id = next(a["id"] for a in acc["state"]["accounts"] if a["name"] == "svc-reset")
    r = _settings(admin, reset=True, approve=False, dirs={DIR: {"acc": acc_id, "ous": ["OU=Service Accounts,DC=lab,DC=test"]}})
    assert r.status_code == 400 and "needs an approval" in r.json()["error"]
    r = _settings(admin, dirs={DIR: {"acc": "", "ous": ["OU=Service Accounts, DC=lab, DC=test", "ou=service accounts,dc=lab,dc=test"]}})
    assert r.status_code == 200
    v = r.json()["state"]["adpw"]
    assert v["cfg"]["banner"] and v["cfg"]["mine"] and v["dirs"][0]["ous"] == ["OU=Service Accounts,DC=lab,DC=test"]
    assert "AD passwords changed Directories" in acts()
    assert "cfg" not in user.state()["adpw"]


def test_the_banner_knows_when_the_password_ends(admin, monkeypatch):
    def with_end(d, login, password):
        found = fake_sign_in(d, login, password)
        return found and found | {"ends": "2026-12-29T09:00:00+00:00"}
    monkeypatch.setattr(directory, "sign_in", with_end)
    _settings(admin)
    b = Browser()
    assert b.login("bob").status_code == 200
    v = b.state()["adpw"]
    assert v["ends"] == "2026-12-29T09:00:00+00:00" and v["banner"] and v["warn"] == 14 and v["mine"] and v["dir"] == "lab.test"
    _settings(admin, banner=False, mine=False)
    v = b.state()["adpw"]
    assert not v["banner"] and not v["mine"]
    e = Browser()
    assert e.login("emergency").status_code == 200 and e.state()["adpw"]["ad"] is False


@pytest.fixture
def expired(monkeypatch):
    """Bob's password has expired: the right password gives AD's code 532, as a real AD does."""
    now = {"pw": PEOPLE["bob"][0], "changed": []}

    def sign_in(d, login, password):
        if login.lower().removesuffix("@lab.test") == "bob":
            if password == "pw-bob":
                e = directory.MustChange("532")
                e.dn = "CN=Bob User,OU=People,DC=lab,DC=test"
                raise e
            if password == now["pw"]:
                return {"login": "bob", "id": "bob@lab.test", "upn": "bob@lab.test", "name": "Bob User", "groups": ["Users"], "ends": "2027-03-16T00:00:00+00:00"}
            return None
        if login.lower().startswith("dave"):
            raise directory.AccountRefused("775")
        return fake_sign_in(d, login, password)

    def change(conf, dn, old, new):
        if len(new) < 12:
            raise adpw.Refused(adpw.refused_text({"history": 24}))
        now["changed"].append((dn, old, new))
        now["pw"] = new

    monkeypatch.setattr(directory, "sign_in", sign_in)
    monkeypatch.setattr(adpasswords, "change_now", change)
    return now


def test_an_expired_password_is_changed_at_sign_in(admin, expired):
    b = Browser()
    r = b.login("bob", "pw-bob")
    assert r.status_code == 401 and "Change it in Windows" in r.json()["error"]  # not turned on: a clear message, not "wrong password"
    _settings(admin)
    r = b.login("bob", "pw-bob")
    assert r.status_code == 200 and r.json() == {"change": "expired"}
    body = {"dir": DIR, "user": "bob", "password": "pw-bob"}
    r = b.post("/api/login/new-password", json=body | {"new": "short"})
    assert r.status_code == 400 and "one of the last 24 passwords" in r.json()["error"]
    r = b.post("/api/login/new-password", json=body | {"password": "not-mine", "new": "Winter-Lacanau-2026!"})
    assert r.status_code == 401
    r = b.post("/api/login/new-password", json=body | {"new": "Winter-Lacanau-2026!"})
    assert r.status_code == 200 and r.json() == {"role": "User"}
    assert expired["changed"] == [("CN=Bob User,OU=People,DC=lab,DC=test", "pw-bob", "Winter-Lacanau-2026!")]
    assert b.state()["adpw"]["ends"] == "2027-03-16T00:00:00+00:00"
    a = acts()
    assert "Sign-in: new password needed lab.test expired" in a and "AD password changed at sign-in lab.test" in a and "Signed in" in a
    everything = str(sql("SELECT * FROM audit")) + str(sql("SELECT * FROM person")) + str(sql("SELECT * FROM session"))
    assert "Winter-Lacanau" not in everything and "pw-bob" not in everything


def test_a_locked_account_says_so(admin, expired):
    PEOPLE.setdefault("dave", ("pw-dave", "Dave User", ["Users"]))
    r = Browser().login("dave", "anything")
    assert r.status_code == 401 and "locked" in r.json()["error"]
    assert "Sign-in refused lab.test Locked in the directory" in acts()


@pytest.fixture
def played(monkeypatch):
    """The directory for My AD password: Bob's entry, the rules, and the change."""
    seen = {"changes": []}

    class Conn:
        itfactory_server = ("dc.lab.test", 636)

    class Service:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return Conn()

        def __exit__(self, *a):
            return False

    entry = {"dn": "CN=Bob User,OU=People,DC=lab,DC=test", "attributes": {"msDS-UserPasswordExpiryTimeComputed": 134470404003594410, "pwdLastSet": []}}
    monkeypatch.setattr(directory, "service", Service)
    monkeypatch.setattr(directory, "find_person", lambda conn, d, login: entry if login == "bob" else None)
    monkeypatch.setattr(adpw, "policy", lambda conn, d: {"len": 12, "history": 24, "complex": True, "minAge": 1, "maxAge": 60})

    def change(d, dn, old, new, p=None):
        if old != "pw-bob":
            raise adpw.Refused("The current password is not right. Nothing was changed.", wrong=True)
        seen["changes"].append((dn, new))

    monkeypatch.setattr(adpw, "change", change)
    return seen


def test_my_ad_password(admin, user, played):
    assert user.get("/api/me/ad-password").status_code == 404  # not turned on
    _settings(admin)
    info = user.get("/api/me/ad-password").json()
    assert info["ends"] == "2027-02-14T01:00:00+00:00" and "Not your name (bob)" in info["rules"] and "Changed at most once a day" in info["rules"]
    other = Browser()
    assert other.login("bob").status_code == 200
    for _ in range(5):
        r = user.post("/api/me/ad-password", json={"old": "wrong", "new": "Winter-Lacanau-2026!"})
        assert r.status_code == 400 and "not right" in r.json()["error"]
    r = user.post("/api/me/ad-password", json={"old": "pw-bob", "new": "Winter-Lacanau-2026!"})
    assert r.status_code == 429  # five wrong current passwords: the pause, as for sign-in
    sql("DELETE FROM login_attempt")
    r = user.post("/api/me/ad-password", json={"old": "pw-bob", "new": "Winter-Lacanau-2026!"})
    assert r.status_code == 200 and r.json()["closed"] == 1
    assert played["changes"] == [("CN=Bob User,OU=People,DC=lab,DC=test", "Winter-Lacanau-2026!")]
    assert other.get("/api/state").status_code == 401 and user.get("/api/state").status_code == 200
    assert "AD password changed lab.test signed out of 1 other session" in acts()
    assert "Winter-Lacanau" not in str(sql("SELECT * FROM audit"))
    assert admin.post("/api/me/ad-password", json={"old": "x", "new": "y"}).status_code == 404  # Alice is not in this played directory


def test_the_pieces():
    assert directory.ad_code(Exception("80090308: LdapErr: DSID-0C0903A9, comment: AcceptSecurityContext error, data 773, v1db1")) == "773"
    assert directory.password_ends({"attributes": {"msDS-UserPasswordExpiryTimeComputed": [9223372036854775807]}}) is None
    assert directory.password_ends({"attributes": {"msDS-UserPasswordExpiryTimeComputed": 0}}) is None
    assert adpw.in_ous("CN=x,OU=Test accounts,DC=lab,DC=test", ["OU=Admin,DC=lab,DC=test", "OU=Test accounts, DC=lab, DC=test"]) == "OU=Test accounts, DC=lab, DC=test"
    assert adpw.in_ous("CN=x,OU=Other,DC=lab,DC=test", ["OU=Test accounts,DC=lab,DC=test"]) == ""
    assert adpw.ou_label("CN=Bob\\, User,OU=Admin accounts,DC=lab,DC=test") == "OU=Admin accounts"
    for _ in range(50):
        pw = adpw.make_password({"len": 30})
        assert len(pw) == 34 and any(c.isupper() for c in pw) and any(c.islower() for c in pw) and any(c.isdigit() for c in pw)
    assert adpw.refused_text(None) == "AD refused the new password: it may be too short or too simple. Nothing was changed."
    assert "or changed less than a day ago" in adpw.refused_text({"history": 24, "minAge": 1})
    cmd = adpw.dsacls("OU=Admin accounts,DC=lab,DC=test", "svc-it-factory-reset", "lab.test")
    assert cmd == ('dsacls "OU=Admin accounts,DC=lab,DC=test" /I:S /G "svc-it-factory-reset@lab.test:CA;Reset Password;user" '
                   '"svc-it-factory-reset@lab.test:WP;pwdLastSet;user" "svc-it-factory-reset@lab.test:WP;lockoutTime;user"')


def _sid_bytes(sid: str) -> bytes:
    parts = sid.split("-")
    subs = [int(x) for x in parts[3:]]
    return bytes([int(parts[1]), len(subs)]) + int(parts[2]).to_bytes(6, "big") + b"".join(struct.pack("<I", x) for x in subs)


def _object_ace(mask: int, flags: int, obj: str, inh: str, sid: str) -> bytes:
    body = struct.pack("<II", mask, 3) + uuid.UUID(obj).bytes_le + uuid.UUID(inh).bytes_le + _sid_bytes(sid)
    return struct.pack("<BBH", 5, flags, 4 + len(body)) + body


def test_the_rights_are_read_from_the_permissions():
    sid = "S-1-5-21-1-2-3-1109"
    entries = [_object_ace(0x100, 0x0A, adpw.RESET_PASSWORD, adpw.USER_CLASS, sid), _object_ace(0x20, 0x0A, adpw.PWD_LAST_SET, adpw.USER_CLASS, sid),
               _object_ace(0x20, 0x00, adpw.LOCKOUT_TIME, adpw.USER_CLASS, sid)]  # this one does not reach the users under the OU
    acl = b"".join(entries)
    dacl = struct.pack("<BBHHH", 2, 0, 8 + len(acl), len(entries), 0) + acl
    sd = struct.pack("<BBHIIII", 1, 0, 0x8004, 0, 0, 0, 20) + dacl
    found = adpw.aces(sd)
    assert [a["sid"] for a in found] == [sid] * 3
    assert adpw._grants(found, {sid}, adpw.RESET_PASSWORD, 0x100) and adpw._grants(found, {sid}, adpw.PWD_LAST_SET, 0x20)
    assert not adpw._grants(found, {sid}, adpw.LOCKOUT_TIME, 0x20)
    assert not adpw._grants(found, {"S-1-5-21-1-2-3-1110"}, adpw.RESET_PASSWORD, 0x100)
