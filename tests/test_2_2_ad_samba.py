"""2.2: AD passwords against a real Samba Active Directory (LDAPS), when one is given.

Skipped unless ITF_TEST_SAMBA names the CA file of a Samba AD DC for the realm LAB.TEST reached as dc1.lab.test:636,
made by tests/samba/setup.sh (people, OUs, and the Reset Password right given to svc-it-factory-reset on two OUs).
"""

import datetime as dt
import os
import secrets
import ssl

import pytest
from conftest import DIR, Browser, audit, sql

from itfactory import adpw, crypto, db, directory
from itfactory.tables import Certificate, Directory, GroupRight

CA_FILE = os.environ.get("ITF_TEST_SAMBA", "")
pytestmark = pytest.mark.skipif(not CA_FILE or not os.path.exists(CA_FILE), reason="no Samba AD to test with (ITF_TEST_SAMBA)")
B = "DC=lab,DC=test"
ADMIN_PW = "Adm1n-Lab-Pass!"
KNOWN = {"bob.user": ("CN=Bob User,OU=People," + B, "Bob-Lab-Pass-2026!"), "test-nkp-01": ("CN=Test NKP,OU=Test accounts," + B, "TestNkp-Lab-Pass-2026!"),
         "adm-bob.user": ("CN=Bob Admin,OU=Admin accounts," + B, "AdmBob-Lab-Pass-2026!"), "adm-jerem": ("CN=Jerem Admin,OU=Admin accounts," + B, "AdmJerem-Lab-Pass-2026!"),
         "svc-backup-veeam": ("CN=Backup Veeam,OU=Service Accounts," + B, "Veeam-Lab-Pass-2026!")}


def fresh_pw(word: str) -> str:
    """A password never used before: AD keeps the last 24 of each account, and these tests run again and again."""
    return f"{word}-{secrets.token_hex(4)}-Lacanau!"


def _as_admin():
    from ldap3 import Connection, Server, Tls
    tls = Tls(validate=ssl.CERT_REQUIRED, version=ssl.PROTOCOL_TLS_CLIENT, ca_certs_file=CA_FILE)
    c = Connection(Server("dc1.lab.test", port=636, use_ssl=True, tls=tls), user="Administrator@lab.test", password=ADMIN_PW, raise_exceptions=True)
    c.open()
    c.bind()
    return c


def _known():
    """Every test starts from the same passwords (an administrator's reset skips the history), unlocked, nothing to change."""
    from ldap3 import MODIFY_REPLACE
    c = _as_admin()
    for dn, pw in KNOWN.values():
        c.modify(dn, {"unicodePwd": [(MODIFY_REPLACE, [f'"{pw}"'.encode("utf-16-le")])]})
        c.modify(dn, {"pwdLastSet": [(MODIFY_REPLACE, ["-1"])], "lockoutTime": [(MODIFY_REPLACE, ["0"])]})
    return c


@pytest.fixture
def samba(monkeypatch):
    monkeypatch.setattr(directory, "sign_in", _REAL)  # the real one, in place of the one the tests play
    pem = open(CA_FILE).read()
    with db.session() as s:
        d = s.get(Directory, DIR)
        d.config = {"servers": ["dc1.lab.test"], "enc": "LDAPS", "user": "svc-it-factory@lab.test"}
        d.secret = crypto.box().seal("ItfRead-Lab-Pass-2026!", f"directory:{DIR}")
        s.add(Certificate(name="samba", kind="CA", is_root=True, pem=pem, expires=dt.datetime(2099, 1, 1, tzinfo=dt.UTC)))
        s.add(GroupRight(dir_id=DIR, name="Domain Users", right="User"))
        s.commit()
    return _known()


_REAL = directory.sign_in


def _conf():
    with db.session() as s:
        from itfactory.routes.sign_in import open_directory
        return open_directory(s, s.get(Directory, DIR))


def test_the_operations_on_a_real_domain(samba):
    conf = _conf()
    with directory.service(conf) as conn:
        rules = adpw.policy(conn, conf)
        assert rules["len"] == 12 and rules["history"] == 24 and rules["complex"]
        assert adpw.pdc(conn, conf) == ("dc1.lab.test", 636)
        assert adpw.protected(conn, KNOWN["adm-jerem"][0]) == "Domain Admins"
        assert adpw.protected(conn, KNOWN["test-nkp-01"][0]) == ""
        r = adpw.rights(conn, conf, "svc-it-factory-reset", ["OU=Test accounts," + B, "OU=Admin accounts," + B, "OU=Nowhere," + B])
        assert [(o["reset"], o["last"], o["lock"], o["exists"]) for o in r["ous"]] == [(True, True, True, True), (False, False, False, True), (False, False, False, False)]
        found = adpw.find_account(conn, conf, "test-nkp-01")
        assert found["dn"] == KNOWN["test-nkp-01"][0]
    # a change: the read-only account sends it, AD checks the current password and its rules
    bob, pw = KNOWN["bob.user"]
    winter = fresh_pw("Winter")
    with pytest.raises(adpw.Refused) as e:
        adpw.change(conf, bob, "not-the-one", winter, rules)
    assert e.value.wrong
    with pytest.raises(adpw.Refused) as e:
        adpw.change(conf, bob, pw, "short", rules)
    assert not e.value.wrong and "too short" in str(e.value)
    adpw.change(conf, bob, pw, winter, rules)
    assert directory.check_password(conf, bob, winter, ("dc1.lab.test", 636))
    with pytest.raises(adpw.Refused):  # the history: AD refuses the one before
        adpw.change(conf, bob, winter, pw, rules)
    # a reset by the delegated account, where it has the right, and refused where it has not
    new = adpw.make_password(rules)
    server = adpw.reset(conf, "svc-it-factory-reset@lab.test", "ItfReset-Lab-Pass-2026!", KNOWN["test-nkp-01"][0], new, must=True, unlock=True, p=rules)
    assert server == "dc1.lab.test" and adpw.works(conf, KNOWN["test-nkp-01"][0], new, ("dc1.lab.test", 636))
    with pytest.raises(directory.MustChange):  # must change at next logon: 773
        directory.check_password(conf, KNOWN["test-nkp-01"][0], new, ("dc1.lab.test", 636))
    with pytest.raises(adpw.Refused) as e:
        adpw.reset(conf, "svc-it-factory-reset@lab.test", "ItfReset-Lab-Pass-2026!", KNOWN["adm-bob.user"][0], new, p=rules)
    assert "may not do this in OU=Admin accounts" in str(e.value)


def test_expired_at_sign_in_then_my_ad_password(admin, samba):
    from ldap3 import MODIFY_REPLACE
    assert admin.put("/api/adpw", json={"warn": 14, "banner": True, "expired": True, "mine": True}).status_code == 200
    bob, pw = KNOWN["bob.user"]
    samba.modify(bob, {"pwdLastSet": [(MODIFY_REPLACE, ["0"])]})
    b = Browser()
    body = {"dir": DIR, "user": "bob.user", "password": pw}
    r = b.post("/api/login", json=body)
    assert r.status_code == 200 and r.json() == {"change": "must"}
    winter, spring = fresh_pw("Winter"), fresh_pw("Spring")
    r = b.post("/api/login/new-password", json=body | {"new": winter})
    assert r.status_code == 200 and r.json() == {"role": "User"}
    v = b.state()["adpw"]
    assert v["ad"] and v["mine"] and v["ends"] > dt.datetime.now(dt.UTC).isoformat()
    info = b.get("/api/me/ad-password").json()
    assert "At least 12 characters" in info["rules"] and info["ends"] == v["ends"]
    r = b.post("/api/me/ad-password", json={"old": winter, "new": spring})
    assert r.status_code == 200
    assert Browser().post("/api/login", json=body | {"password": spring}).json() == {"role": "User"}
    acts = "\n".join(audit())
    assert "AD password changed at sign-in lab.test" in acts and "AD password changed lab.test" in acts
    assert "Lacanau" not in str(sql("SELECT * FROM audit")) + str(sql("SELECT * FROM person"))


def test_check_reads_the_rights(admin, samba):
    acc = admin.post("/api/accounts", json={"name": "svc-it-factory-reset", "passwords": {"": "ItfReset-Lab-Pass-2026!"}}).json()
    acc_id = next(a["id"] for a in acc["state"]["accounts"] if a["name"] == "svc-it-factory-reset")
    ous = ["OU=Test accounts," + B, "OU=Admin accounts," + B]
    assert admin.put("/api/adpw", json={"reset": True, "approve": False, "dirs": {DIR: {"acc": acc_id, "ous": ous}}}).status_code == 200
    r = admin.post(f"/api/adpw/{DIR}/check").json()
    assert all(x["ok"] for x in r["lines"]), r["lines"]
    assert [x["ok"] for x in r["ous"]] == [True, False]
    assert r["ous"][1]["cmd"].startswith('dsacls "OU=Admin accounts,DC=lab,DC=test" /I:S /G "svc-it-factory-reset@lab.test:CA;Reset Password;user"')


def test_test_connection_on_the_real_domain(admin, samba):
    """2.4f: Test connection pressed on a real AD (it ended in a 500 from 2.2 to 2.4e), then the line of the list of directories."""
    body = {"id": DIR, "name": "lab.test", "type": "Active Directory", "servers": ["dc1.lab.test"], "enc": "LDAPS", "user": "svc-it-factory@lab.test",
            "password": "ItfRead-Lab-Pass-2026!"}
    steps = admin.post("/api/dirs/test", json=body).json()["steps"]
    assert [x["ok"] for x in steps] == [True, True, True, True], steps
    assert steps[3]["s"].endswith("groups found")
    assert admin.get(f"/api/dirs/{DIR}/status").json() == {"status": "The server answers"}
    body["password"] = "Wrong-Pass-2026!"
    steps = admin.post("/api/dirs/test", json=body).json()["steps"]
    assert steps[2] == {"t": "Sign in with the service account", "s": "dc1.lab.test: it refused the service account or its password", "ok": False}
