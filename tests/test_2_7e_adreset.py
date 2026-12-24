"""2.7e: Reset an AD password by IT demand (AD passwords, part 2; Jerem, 16 December and 24 December 2026, 11:46).

The directory is played here, as in test_2_2_ad_passwords.py. Never tried on a real Active Directory."""

import pytest
from conftest import DIR, audit, sql

from itfactory import adpw, directory

OU = "OU=Service Accounts,DC=lab,DC=test"
DN = f"CN=svc-backup,{OU}"


@pytest.fixture
def played(monkeypatch):
    """Two accounts found by name: one in the allowed OU, one outside. The reset is recorded, never done."""
    seen = {"resets": [], "refuse": None, "locked": False, "right": True}
    rows = [{"type": "searchResEntry", "dn": DN, "attributes": {"sAMAccountName": "svc-backup", "cn": "svc-backup"}},
            {"type": "searchResEntry", "dn": "CN=da-alice,OU=Admins,DC=lab,DC=test", "attributes": {"sAMAccountName": "da-alice", "cn": "da-alice"}}]

    class Conn:
        itfactory_server = ("dc-01.lab.test", 636)
        response: list = []

        def search(self, base, flt, *a, **k):
            self.response = [r for r in rows if "svc" in flt and "svc" in r["dn"] or "da-" in flt and "da-" in r["dn"]]

    class Service:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return Conn()

        def __exit__(self, *a):
            return False

    def find(conn, d, name):
        r = next((r for r in rows if r["dn"] == name), None)
        return r and {"dn": r["dn"], "attributes": r["attributes"] | {"lockoutTime": 5 if seen["locked"] else 0}}

    def reset(d, login, password, dn, new, must=True, unlock=True, p=None, first=None):
        if seen["refuse"]:
            raise adpw.Refused(seen["refuse"])
        seen["resets"].append({"login": login, "with": password, "dn": dn, "new": new, "must": must, "unlock": unlock, "first": first})
        return "dc-01.lab.test"

    monkeypatch.setattr(directory, "service", Service)
    monkeypatch.setattr(adpw, "find_account", find)
    monkeypatch.setattr(adpw, "protected", lambda conn, dn: "")
    monkeypatch.setattr(adpw, "pdc", lambda conn, d: ("dc-01.lab.test", 636))
    monkeypatch.setattr(adpw, "policy", lambda conn, d: {"len": 14, "history": 24, "complex": True, "minAge": 1, "maxAge": 60})
    monkeypatch.setattr(adpw, "rights", lambda conn, d, login, ous: {"ous": [{"exists": True, "reset": seen["right"], "last": seen["right"], "lock": True}]})
    monkeypatch.setattr(adpw, "reset", reset)
    return seen


def _on(admin, **more):
    acc = admin.post("/api/accounts", json={"name": "svc-it-factory-reset", "passwords": {"": "Reset-Passw0rd-1"}}).json()
    acc_id = next(a["id"] for a in acc["state"]["accounts"] if a["name"] == "svc-it-factory-reset")
    body = {"warn": 14, "banner": False, "expired": False, "mine": False, "reset": True, "rot": False, "approve": False, "team": "", "time": "1 working hour", "dirs": {DIR: {"acc": acc_id, "ous": [OU]}}}
    r = admin.put("/api/adpw", json=body | more)
    assert r.status_code == 200, r.text
    return acc_id


ASK = {"dir": DIR, "dn": DN, "why": "The backup job fails since Monday: the password is lost.", "must": True, "unlock": True, "dest": "me"}


def test_it_is_off_until_an_admin_turns_it_on(admin, user, played):
    assert user.get("/api/adpw/accounts?q=svc").status_code == 404 and user.post("/api/adpw-requests", json=ASK).status_code == 404
    assert "resetTeam" not in user.state()["adpw"]
    _on(admin)
    got = user.state()["adpw"]
    assert got["reset"] and got["resetTime"] == "1 working hour" and got["resetApprove"] is False and "cfg" not in got


def test_only_an_account_of_an_allowed_ou_is_asked_for(admin, user, played):
    _on(admin)
    got = user.get("/api/adpw/accounts?q=svc").json()["list"]
    assert [(x["name"], x["ok"], x["ou"]) for x in got] == [("svc-backup", True, "OU=Service Accounts")]
    out = user.get("/api/adpw/accounts?q=da-").json()["list"]
    assert out[0]["ok"] is False and out[0]["why"] == "Not in an OU allowed for resets"
    assert user.get("/api/adpw/accounts?q=s").json() == {"list": []}, "two letters at least"
    r = user.post("/api/adpw-requests", json=ASK | {"dn": "CN=da-alice,OU=Admins,DC=lab,DC=test"})
    assert r.status_code == 400 and "not in an ou allowed" in r.json()["error"] and not played["resets"]
    assert user.post("/api/adpw-requests", json=ASK | {"why": "short"}).status_code == 400
    r = user.post("/api/adpw-requests", json=ASK | {"dest": "vault"})
    assert r.status_code == 400 and "not in the vault" in r.json()["error"]


def test_the_steps_are_shown_then_the_team_resets_and_the_person_sees_it_one_time(admin, user, played):
    _on(admin)
    r = user.post("/api/adpw-requests", json=ASK)
    assert r.status_code == 200, r.text
    did = r.json()["id"]
    assert user.get(f"/api/demands/{did}/adreset").status_code == 403 and user.post(f"/api/demands/{did}/adreset").status_code == 403, "the person who asks does not reset"
    look = admin.get(f"/api/demands/{did}/adreset").json()
    assert look["can"] and look["as"] == "svc-it-factory-reset" and not played["resets"], "reading writes nothing"
    assert look["steps"] == [
        "Replace the password of svc-backup with one IT Factory makes: it meets the rules of the domain, and nobody chooses it",
        "Set pwdLastSet to 0: the password must be changed at the next logon",
        "Set lockoutTime to 0: the account is unlocked",
        "Keep the new password, sealed, for Bob User alone: shown one time, within 24 hours",
    ]
    assert [x["t"] for x in look["lines"]][-1] == "Sent to dc-01.lab.test, the PDC emulator, over LDAPS"
    assert admin.post(f"/api/demands/{did}/adreset/show").status_code == 403, "not even an admin sees it"
    assert user.post(f"/api/demands/{did}/adreset/show").status_code == 410, "nothing to show before the reset"
    r = admin.post(f"/api/demands/{did}/adreset")
    assert r.status_code == 200, r.text
    (one,) = played["resets"]
    assert one["login"] == "svc-it-factory-reset@lab.test" and one["with"] == "Reset-Passw0rd-1" and one["dn"] == DN and one["must"] and one["unlock"] and one["first"] == ("dc-01.lab.test", 636)
    new = one["new"]
    assert len(new) >= 14 and admin.post(f"/api/demands/{did}/adreset").status_code == 409, "a demand is reset one time"
    everything = str(sql("SELECT * FROM audit")) + str(sql("SELECT answers, log, reason, ask FROM demand")) + admin.get("/api/state").text + user.get("/api/state").text
    assert new not in everything, "the new password is in no page, no Activity line and no column in clear"
    acts = "\n".join(audit())
    assert "AD password reset svc-backup" in acts and "on dc-01.lab.test through svc-it-factory-reset" in acts and "IT demand done" in acts
    r = user.post(f"/api/demands/{did}/adreset/show")
    assert r.status_code == 200 and r.json() == {"password": new}
    assert user.post(f"/api/demands/{did}/adreset/show").status_code == 410, "one time"
    assert sql("SELECT handout FROM demand")[0][0] is None and "Reset password shown svc-backup" in "\n".join(audit())


def test_a_refusal_of_the_directory_changes_nothing_and_is_said(admin, user, played):
    _on(admin)
    did = user.post("/api/adpw-requests", json=ASK).json()["id"]
    played["right"] = False
    look = admin.get(f"/api/demands/{did}/adreset").json()
    assert look["can"] is False and any("lacks the right there" in x["t"] for x in look["lines"])
    played["refuse"] = "svc-it-factory-reset@lab.test may not do this in OU=Service Accounts"
    r = admin.post(f"/api/demands/{did}/adreset")
    assert r.status_code == 409 and "may not do this" in r.json()["error"]
    assert sql("SELECT st, handout FROM demand") == [("todo", None)] and "AD password not reset svc-backup" in "\n".join(audit())


def test_with_an_approval_a_manager_comes_first_and_the_vault_can_take_it(admin, user, played):
    acc_id = _on(admin)
    admin.post("/api/accounts", json={"name": "svc-backup", "passwords": {"": "Old-Passw0rd-11"}})
    admin.post("/api/accounts", json={"name": "svc-backup", "use": "AWX", "passwords": {"": "Other-Passw0rd-1"}})
    assert user.get("/api/adpw/accounts?q=svc").json()["list"][0]["vault"] is True, "the one kept for no system is the AD account (2.6h)"
    r = user.post("/api/adpw-requests", json=ASK | {"dest": "vault"})
    assert r.status_code == 200, r.text
    did = r.json()["id"]
    look = admin.get(f"/api/demands/{did}/adreset").json()
    assert look["steps"][-1] == "Put the new password in the vault account svc-backup: nobody sees it" and len(look["steps"]) == 3, "into the vault: no change at next logon"
    assert admin.post(f"/api/demands/{did}/adreset").status_code == 200
    (one,) = played["resets"]
    assert one["must"] is False and user.post(f"/api/demands/{did}/adreset/show").status_code == 410
    assert sql("SELECT handout FROM demand")[0][0] is None and "Password changed svc-backup by the reset of" in "\n".join(audit())
    assert acc_id
