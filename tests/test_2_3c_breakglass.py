"""2.3c: the break-glass export: maintenance admins with a phone code, one HTML file, AES-256-GCM, nothing kept on the server."""

import json
import re

import pytest
from conftest import EMERGENCY, FOLDER, Browser, audit, sql, whole_database
from cryptography.exceptions import InvalidTag
from itfactory import breakglass, totp

PW = "Rebuild-the-lab: three words, one sentence"


@pytest.fixture
def jeremie(maint, monkeypatch):
    """A named local account: a maintenance admin with a phone code. The phone's clock moves 30 seconds for each new code."""
    clock = [totp.step_now()]
    monkeypatch.setattr(totp, "step_now", lambda at=None: clock[0])
    r = maint.post("/api/local-accounts", json={"name": "jeremie"})
    b = Browser()
    r = b.post("/api/login", json={"dir": "local", "user": "jeremie@local", "password": r.json()["password"]})
    secret = r.json()["key"]
    assert b.post("/api/login/code", json={"code": totp.code_at(secret, clock[0])}).status_code == 200

    def code():
        clock[0] += 1
        return totp.code_at(secret, clock[0])
    b.code = code
    return b


@pytest.fixture
def vault(admin):
    env = admin.state()["envNames"][0]
    sid = admin.post("/api/servers", json={"f": "adds01.lab.test", "ip": "10.68.40.10", "env": env, "cats": []}).json()["id"]
    ids = {}
    for name, desc, pws, more in (("Administrator (adds01)", "Domain admin", {"": "Adm1n-Of-The-Domain!"}, {"srv": [sid]}),
                                  ("admin (pc-central)", "Prism Central", {"": "Pc-Adm1n-Pass!"}, {"approval": {"by": "", "max": 4}}),
                                  ("nutanix (CVM)", "CVM", {env: "Cvm-Pr0d-Pass!"}, {"pwMode": "env"}),
                                  ("svc-other", "Not in the kit", {"": "Not-1n-The-Kit!"}, {})):
        r = admin.post("/api/accounts", json={"name": name, "desc": desc, "passwords": pws, **more})
        assert r.status_code == 200, r.text
        ids[name] = r.json()["id"]
    return ids, env


def kit_of(page: str) -> dict:
    return json.loads(re.search(r'<script type="application/json" id="kit">(.*?)</script>', page, re.S).group(1))


def test_who_may_make_the_file(admin, maint, jeremie, vault):
    ids, _ = vault
    assert admin.get("/api/break-glass").status_code == 403  # an admin, not a maintenance admin
    v = maint.get("/api/break-glass").json()
    assert v["code"] is False and v["last"] is None and {a["name"] for a in v["accounts"]} >= set(ids)
    body = {"ids": [ids["Administrator (adds01)"]], "password": PW, "again": PW, "code": "123456"}
    r = maint.post("/api/break-glass", json=body)
    assert r.status_code == 403 and "emergency account cannot make it" in r.json()["error"]
    assert jeremie.get("/api/break-glass").json()["code"] is True
    assert "14 characters" in jeremie.post("/api/break-glass", json=body | {"password": "short", "again": "short"}).json()["error"]
    assert "not the same" in jeremie.post("/api/break-glass", json=body | {"again": PW + "!"}).json()["error"]
    assert "Tick at least one" in jeremie.post("/api/break-glass", json=body | {"ids": [], "master": False}).json()["error"]
    r = jeremie.post("/api/break-glass", json=body | {"code": "000000"})
    assert r.status_code == 400 and "Wrong phone code" in r.json()["error"]
    assert any(" Break-glass file refused wrong phone code" in a for a in audit())
    for _ in range(4):
        jeremie.post("/api/break-glass", json=body | {"code": "000000"})
    r = jeremie.post("/api/break-glass", json=body | {"code": jeremie.code()})
    assert r.status_code == 429 and "Too many wrong phone codes" in r.json()["error"]  # even with the right code
    sql("UPDATE setting SET value = '{}'::jsonb WHERE key = 'breakglass-wrong'")
    assert jeremie.post("/api/break-glass", json=body | {"code": jeremie.code()}).status_code == 200


def test_the_file_opens_with_its_password_only_and_nothing_stays_on_the_server(jeremie, vault):
    ids, env = vault
    kit = [ids["Administrator (adds01)"], ids["admin (pc-central)"], ids["nutanix (CVM)"]]
    code = jeremie.code()
    r = jeremie.post("/api/break-glass", json={"ids": kit, "master": True, "password": PW, "again": PW, "emergency": EMERGENCY, "code": code})
    assert r.status_code == 200, r.text
    assert re.fullmatch(r'attachment; filename="it-factory-break-glass-\d{4}-\d{2}-\d{2}\.html"', r.headers["content-disposition"])
    assert r.headers["cache-control"] == "no-store"
    page = r.text
    assert "Made on " in page and "In it: 3 accounts, the master key, the emergency password." in page
    csp = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', page).group(1)
    assert csp.startswith("default-src 'none'; script-src 'sha256-") and "unsafe" not in csp
    for secret in ("Adm1n-Of-The-Domain!", "Pc-Adm1n-Pass!", "Cvm-Pr0d-Pass!", EMERGENCY, PW, "Not-1n-The-Kit!"):
        assert secret not in page  # encrypted
    k = kit_of(page)
    assert k["rounds"] == 600_000 and k["aad"] == "IT Factory break-glass 1"
    with pytest.raises(InvalidTag):
        breakglass.open_kit(k, PW + " ")
    d = breakglass.open_kit(k, PW)
    got = {a["name"]: a for a in d["accounts"]}
    assert list(got) == ["Administrator (adds01)", "admin (pc-central)", "nutanix (CVM)"]  # in the order ticked
    assert got["Administrator (adds01)"]["passwords"] == [{"env": "", "value": "Adm1n-Of-The-Domain!"}]
    assert got["Administrator (adds01)"]["servers"] == [{"f": "adds01.lab.test", "ip": "10.68.40.10", "env": env}]
    assert got["nutanix (CVM)"]["passwords"] == [{"env": env, "value": "Cvm-Pr0d-Pass!"}]
    assert got["admin (pc-central)"]["passwords"][0]["value"] == "Pc-Adm1n-Pass!"  # needs approval in the vault: the export has its own checks
    assert d["master"]["key"] == (FOLDER / "master.key").read_text().strip() and d["emergency"] == EMERGENCY and d["by"] == "jeremie (local account)"
    a = [x for x in audit() if "Break-glass file made" in x]
    assert a == ["jeremie@local Break-glass file made 3 accounts Administrator (adds01), admin (pc-central), nutanix (CVM); master key: yes; emergency password: yes"]
    everything = whole_database() + "\n".join(audit())
    for secret in (PW, EMERGENCY, "Adm1n-Of-The-Domain!"):
        assert secret not in everything  # the file and its password are not kept
    r = jeremie.post("/api/break-glass", json={"ids": kit, "password": PW, "again": PW, "code": code})
    assert "Wrong phone code" in r.json()["error"]  # the same code twice
    r = jeremie.post("/api/break-glass", json={"ids": kit, "password": PW, "again": PW, "emergency": "not it", "code": jeremie.code()})
    assert "not the emergency password" in r.json()["error"]
    v = jeremie.get("/api/break-glass").json()
    assert [a["name"] for a in v["accounts"] if a["in"]] == ["admin (pc-central)", "Administrator (adds01)", "nutanix (CVM)"]  # by name
    assert v["last"]["n"] == 3 and v["last"]["emergency"] is True and v["changed"] == [] and jeremie.state()["bgChanged"] == 0


def test_a_reminder_when_an_account_in_the_kit_changes(admin, jeremie, vault):
    ids, _ = vault
    kit = [ids["Administrator (adds01)"], ids["svc-other"]]
    assert jeremie.post("/api/break-glass", json={"ids": kit, "password": PW, "again": PW, "code": jeremie.code()}).status_code == 200
    r = admin.put(f"/api/accounts/{ids['Administrator (adds01)']}", json={"name": "Administrator (adds01)", "desc": "Domain admin", "passwords": {"": "A-New-Passw0rd!"}})
    assert r.status_code == 200, r.text
    assert admin.delete(f"/api/accounts/{ids['svc-other']}").status_code == 200
    v = jeremie.get("/api/break-glass").json()
    assert v["changed"] == ["Administrator (adds01)"] and v["gone"] == ["svc-other"] and not v["keyChanged"]
    assert jeremie.state()["bgChanged"] == 2 and admin.state()["bgChanged"] == 0
    r = jeremie.post("/api/break-glass", json={"ids": [ids["Administrator (adds01)"]], "password": PW, "again": PW, "code": jeremie.code()})
    assert breakglass.open_kit(kit_of(r.text), PW)["accounts"][0]["passwords"][0]["value"] == "A-New-Passw0rd!"
    assert jeremie.state()["bgChanged"] == 0
