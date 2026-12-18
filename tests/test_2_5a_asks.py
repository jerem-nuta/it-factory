"""2.5a, what people ask of IT operations in IT demands: their own VMs only, the machines of other teams without a name or an address, a manager
first, then the operation filled in, and the demand done once the change is written."""

import json

import conftest
import fakepc
import pytest
from conftest import DIR, _as, audit, sql
from fakepc import P1, P2, TIB, u
from itfactory import dr, itops

RIGHTS = {f"{DIR}|Admins": "Admin", f"{DIR}|Users": "User", f"{DIR}|Network": "Manager"}  # Carol is a user and a manager, so is Marie
PAY = ("pay-web-01", "pay-web-02", "pay-app-01", "pay-db-01")  # Carol's, in the stand-in Prism Central
ALL = {"policy": True, "container": True, "copies": True, "time": "2 working days"}


def saw(*rows):
    """What Flow logs counted: (from, to, port, protocol, connections)."""
    for src, dst, port, proto, n in rows:
        sql("INSERT INTO flow_hour (at, src, dst, port, proto, action, policy, n) VALUES (date_trunc('hour', now()), :s, :d, :p, :o, 'ALLOW', '', :n)", s=src, d=dst, p=port, o=proto, n=n)


@pytest.fixture
def lab(admin, monkeypatch):
    """Both Prism Centrals read, the account that writes chosen, two managers, and the three forms offered."""
    monkeypatch.setattr(itops, "INLINE", True)
    monkeypatch.setattr(dr, "INLINE", True)
    monkeypatch.setitem(conftest.PEOPLE, "marie", ("pw-marie", "Marie Martin", ["Users", "Network"]))
    w = fakepc.Prisms().install(monkeypatch)
    w.ids = fakepc.lab(admin)
    w.a, w.b = w.pcs[P1], w.pcs[P2]
    refused = admin.put("/api/itops/settings", json={"acc": w.ids["write"], "approve": {}, "ask": ALL})
    assert refused.status_code == 409 and "Manager right" in refused.json()["error"], "nobody could approve"
    r = admin.put("/api/rights", json={"map": RIGHTS})
    assert r.status_code == 200, r.text
    r = admin.put("/api/itops/settings", json={"acc": w.ids["write"], "approve": {}, "ask": ALL})
    assert r.status_code == 200, r.text
    w.carol, w.marie = _as("carol"), _as("marie")
    w.ref = lambda n, cl="anna": f"v:{w.ids[cl]}:{u('vm ' + n)}"
    w.calls.clear()
    return w


def ask(b, kind, ok=200, **body):
    """Send a form. Gives the demand's id, or the reason of the refusal."""
    r = b.post(f"/api/ops-ask/{kind}", json={"why": "The salaries are paid from it on the 25th.", **body})
    assert r.status_code == ok, r.text[:500]
    return r.json()["id"] if ok == 200 else r.json()["error"]


def one(b, did):
    return next(d for d in b.state()["dem"]["list"] if d["id"] == did)


def test_the_forms_are_offered_only_when_an_admin_ticks_them(admin, lab, user):
    assert [f["kind"] for f in user.state()["dem"]["opsAsk"]] == ["policy", "container", "copies"]
    r = admin.put("/api/itops/settings", json={"acc": lab.ids["write"], "approve": {}, "ask": {**ALL, "policy": False, "copies": False}})
    assert r.status_code == 200 and r.json()["itops"]["ask"] == {"policy": False, "container": True, "copies": False, "time": "2 working days"}
    assert [f["kind"] for f in user.state()["dem"]["opsAsk"]] == ["container"]
    assert user.get("/api/ops-ask/policy").status_code == 404 and user.get("/api/ops-ask/container").status_code == 200
    assert user.post("/api/ops-ask/policy", json={"why": "x" * 20}).status_code == 404 and user.get("/api/ops-ask/other").status_code == 404
    assert any("IT operations settings changed IT demands people may ask for a storage container" in x for x in audit())
    # saving the rest of the settings leaves them as they are
    admin.put("/api/itops/settings", json={"acc": lab.ids["write"], "approve": {}})
    assert [f["kind"] for f in user.state()["dem"]["opsAsk"]] == ["container"]


def test_people_see_only_their_own_vms(admin, lab, user):
    d = lab.carol.get("/api/ops-ask/policy").json()
    assert [v["n"] for v in d["vms"]] == sorted(PAY) and d["tiers"][:3] == ["Web", "App", "DB"]
    assert {v["n"] for v in user.get("/api/ops-ask/copies").json()["vms"]} == {"crm-web-01", "crm-app-01", "crm-db-01"}
    assert "web-old-01" not in json.dumps(d) and "svc-itf-write" not in json.dumps(d)
    # a VM of someone else, typed by hand
    assert "not yours" in ask(user, "copies", 400, app="Payroll", vms=[{"ref": lab.ref("pay-db-01")}], every=3600, site="Lyon · DC2")
    r = user.post("/api/ops-ask/policy/seen", json={"vms": [{"ref": lab.ref("pay-db-01"), "tier": "DB"}]})
    assert r.status_code == 400 and "not yours" in r.json()["error"]


def test_the_machine_of_another_team_has_no_name_and_no_address(admin, lab):
    assert admin.post("/api/components", json={"name": "mon-01", "kind": "Server", "ips": ["10.68.40.61"]}).status_code == 200
    saw(("10.68.43.21", "10.68.45.11", 443, "TCP", 1400), ("10.68.45.11", "10.68.45.21", 8080, "TCP", 280000), ("10.68.40.61", "10.68.45.31", 9100, "TCP", 14000), ("10.99.0.7", "10.68.45.31", 22, "TCP", 42))
    vms = [{"ref": lab.ref("pay-web-01"), "tier": "Web"}, {"ref": lab.ref("pay-app-01"), "tier": "App"}, {"ref": lab.ref("pay-db-01"), "tier": "DB"}]
    r = lab.carol.post("/api/ops-ask/policy/seen", json={"vms": vms})
    assert r.status_code == 200, r.text
    rows = {x["what"]: x for x in r.json()["rules"]}
    assert rows["TCP 8080"]["from"]["t"] == "Web" and rows["TCP 8080"]["to"]["t"] == "App" and rows["TCP 8080"]["on"] and rows["TCP 8080"]["day"] == 20000
    assert rows["TCP 443"]["from"] == {"t": "Another team’s VM", "sub": "", "lock": True} and rows["TCP 443"]["on"], "Bob's VM: locked, as in Security"
    assert rows["TCP 22"]["from"]["t"] == "10.99.0.7" and not rows["TCP 22"]["on"], "an address with no name: the person ticks it if they know it"
    for secret in ("crm-app-01", "10.68.43.21", "mon-01", "10.68.40.61"):
        assert secret not in r.text, secret
    # sent: the demand says no more, to Carol and to the manager; the admin who opens it reads which machines they are
    did = ask(lab.carol, "policy", app="Payroll", vms=vms, rules=[x["k"] for x in r.json()["rules"] if x["on"]], more=[{"who": "The bank's gateway", "port": "8443", "proto": "TCP", "tier": "App"}, {"who": "10.68.0.0/16", "port": "443", "proto": "TCP", "tier": "Web"}])
    for who in (lab.carol, lab.marie):
        text = json.dumps(one(who, did))
        assert "Another team" in text and "The bank's gateway" in text
        for secret in ("crm-app-01", "10.68.43.21", "mon-01", "10.68.40.61"):
            assert secret not in text, (secret, "in the demand")
    assert one(lab.carol, did)["ask"] == {"op": "policy"}
    assert not lab.calls, "a demand writes nothing"


def test_a_policy_from_the_demand_to_prism_central(admin, lab, user):
    saw(("10.68.43.21", "10.68.45.11", 443, "TCP", 1400), ("10.68.45.11", "10.68.45.21", 8080, "TCP", 280000), ("10.99.0.7", "10.68.45.31", 22, "TCP", 42))
    vms = [{"ref": lab.ref("pay-web-01"), "tier": "Web"}, {"ref": lab.ref("pay-app-01"), "tier": "App"}]
    keys = [x["k"] for x in lab.carol.post("/api/ops-ask/policy/seen", json={"vms": vms}).json()["rules"]]
    did = ask(lab.carol, "policy", app="Payroll", vms=vms, rules=keys, more=[{"who": "10.68.0.0/16", "port": "443", "proto": "TCP", "tier": "Web"}, {"who": "The bank", "port": "8443", "proto": "TCP", "tier": ""}], needed="2099-01-08")
    assert one(admin, did)["st"] == "wait" and one(admin, did)["approve"]
    assert admin.get(f"/api/itops/asked/{did}").status_code == 409, "a manager first"
    assert admin.post("/api/itops/changes", json={"op": "policy", "demand": did, "name": "app-payroll", "value": "Payroll", "pc": lab.ids["pc-anna"], "vms": vms, "rules": []}).status_code == 409
    assert lab.carol.post(f"/api/demands/{did}/approve").status_code == 403, "never the one who asks, a manager or not"
    assert lab.marie.post(f"/api/demands/{did}/approve").status_code == 200
    assert lab.carol.get(f"/api/itops/asked/{did}").status_code == 403 and user.get(f"/api/itops/asked/{did}").status_code == 403
    a = admin.get(f"/api/itops/asked/{did}").json()
    assert (a["op"], a["who"], a["needed"], a["ask"]["value"], a["ask"]["name"], a["ask"]["pc"]) == ("policy", "Carol User", "2099-01-08", "Payroll", "app-payroll", lab.ids["pc-anna"])
    assert [(v["n"], v["tier"], v["clId"]) for v in a["ask"]["vms"]] == [("pay-web-01", "Web", lab.ids["anna"]), ("pay-app-01", "App", lab.ids["anna"])]
    assert {x["ip"] for x in a["ask"]["rules"]} == {"10.68.43.21", "AppTier: Web"}, "the admin reads the address"
    assert a["notes"] == ["The bank must reach every VM on TCP 8443"] and a["why"].startswith("The salaries")
    # the last button, with the demand: it is taken, then done
    rules = [{k: x[k] for k in ("dir", "tier", "far", "ip", "proto", "port")} for x in a["ask"]["rules"]] + [{"dir": "in", "tier": "AppTier: Web", "far": "ip", "ip": "10.68.0.0/16", "proto": "TCP", "port": "443"}]
    body = {"op": "policy", "demand": did, "name": "app-payroll", "value": "Payroll", "pc": lab.ids["pc-anna"], "also": [], "vms": vms, "rules": rules, "within": "ALLOW", "out": "ticked"}
    assert admin.post("/api/itops/changes", json={**body, "op": "container"}).status_code in (400, 404), "a demand for a policy does not answer another operation"
    r = admin.post("/api/itops/changes", json=body)
    assert r.status_code == 200, r.text[:500]
    assert lab.a.named("pols", "app-payroll")["state"] == "MONITOR"
    d = one(lab.carol, did)
    assert d["st"] == "done" and d["takerName"] == "Alice Admin" and d["reason"].startswith("Create app-payroll, in Monitor: written in Prism Central (CHG-")
    assert [e[2] for e in d["log"]][-2:] == ["Alice Admin works on it: CHG-0001", "Done: " + d["reason"]]
    assert any("IT demand done DEM-0001 A security policy for my application" in x for x in audit())
    assert admin.get(f"/api/itops/asked/{did}").status_code == 409, "finished"


def test_a_container_and_copies(admin, lab, user):
    page = user.get("/api/ops-ask/container").json()
    assert [c["name"] for s in page["sites"] for c in s["clusters"]] and "angharad" not in json.dumps(page), "AHV clusters only"
    assert "a number" in ask(user, "container", 400, name="crm-data", tib="much", clusters=[lab.ids["anna"]])
    assert "at least one cluster" in ask(user, "container", 400, name="crm-data", tib="5", clusters=["nothing"])
    did = ask(user, "container", name="crm-data", tib="2,5", clusters=[lab.ids["anna"], lab.ids["vortirgen"]])
    lab.marie.post(f"/api/demands/{did}/approve")
    a = admin.get(f"/api/itops/asked/{did}").json()["ask"]
    assert a == {"op": "container", "name": "crm-data", "tib": 2.5, "clusters": [lab.ids["anna"], lab.ids["vortirgen"]]}
    r = admin.post("/api/itops/changes", json={"op": "container", "demand": did, "name": a["name"], "clusters": a["clusters"], "set": {"rf": 2, "comp": True, "adv": int(a["tib"] * TIB)}})
    assert r.status_code == 200, r.text[:400]
    assert one(user, did)["st"] == "done" and lab.b.named("ctrs", "crm-data")["logicalAdvertisedCapacityBytes"] == int(2.5 * TIB)

    d = lab.carol.get("/api/ops-ask/copies").json()
    sites = {s["name"]: s for s in d["sites"]}
    here, there = next(v["site"] for v in d["vms"]), next(n for n, s in sites.items() if any(c["id"] == lab.ids["vortirgen"] for c in s["clusters"]))
    vms = [{"ref": lab.ref(n)} for n in PAY]
    assert here != there
    assert "how often" in ask(lab.carol, "copies", 400, app="Payroll", vms=vms, every=60, site=there)
    assert "another one" in ask(lab.carol, "copies", 400, app="Payroll", vms=vms, every=3600, site="Mars")
    did = ask(lab.carol, "copies", app="Payroll", vms=vms, every=86400, site=there, start=True)
    assert [x["show"] for x in one(lab.marie, did)["answers"] if x["f"] in ("every", "site", "start")] == ["Every day", there, "They start on that site"]
    lab.marie.post(f"/api/demands/{did}/approve")
    a = admin.get(f"/api/itops/asked/{did}").json()["ask"]
    assert (a["op"], a["name"], a["rpo"], a["plan"], len(a["vms"])) == ("protect", "pp-payroll", 86400, True, 4) and a["to"] in (lab.ids["vortirgen"], lab.ids["blanchefleur"])
    r = admin.post("/api/itops/changes", json={"op": "protect", "demand": did, "name": a["name"], "vms": [v["ref"] for v in a["vms"]], "to": a["to"], "rpo": a["rpo"], "plan": {"on": False}})
    assert r.status_code == 200, r.text[:400]
    assert one(lab.carol, did)["st"] == "done" and lab.a.named("pps", "pp-payroll")
    assert "copies already" in ask(lab.carol, "copies", 409, app="Payroll", vms=vms, every=86400, site=there)


def test_what_is_refused_before_anything_is_sent(admin, lab, user):
    vms = [{"ref": lab.ref("pay-web-01"), "tier": "Web"}]
    assert "at least one of your VMs" in ask(lab.carol, "policy", 400, app="Payroll", vms=[])
    assert "name of your application" in ask(lab.carol, "policy", 400, app="", vms=vms)
    assert "has a security policy already" in ask(lab.carol, "policy", 409, app="crm", vms=vms, rules=[], more=[{"who": "x", "port": "1", "proto": "TCP"}])
    assert "lets nobody in" in ask(lab.carol, "policy", 400, app="Payroll", vms=vms, rules=["not a line"])
    assert "give its port" in ask(lab.carol, "policy", 400, app="Payroll", vms=vms, more=[{"who": "The bank", "port": "99999", "proto": "TCP"}])
    assert "no VM ticked is DB" in ask(lab.carol, "policy", 400, app="Payroll", vms=vms, more=[{"who": "The bank", "port": "443", "proto": "TCP", "tier": "DB"}])
    more = [{"who": "The bank", "port": "443", "proto": "TCP"}]
    assert "ten characters" in ask(lab.carol, "policy", 400, app="Payroll", vms=vms, more=more, why="Short")
    assert "in the past" in ask(lab.carol, "policy", 400, app="Payroll", vms=vms, more=more, needed="2020-01-01")
    assert not [d for d in admin.state()["dem"]["list"]], "nothing was sent"


def test_many_addresses_of_one_range_make_one_line(admin, lab):
    admin.post("/api/subnets", json={"name": "office", "cidr": "10.20.8.0/22", "vlan": "208", "who": "all"})
    saw(*[(f"10.20.9.{i}", "10.68.45.11", 443, "TCP", 140) for i in range(1, 31)], ("10.20.9.200", "10.68.45.11", 22, "TCP", 14), *[(f"172.30.4.{i}", "10.68.45.11", 443, "TCP", 14) for i in range(1, 6)])
    r = admin.post("/api/itops/look", json={"op": "policy", "peek": True, "pc": lab.ids["pc-anna"], "vms": [{"ref": lab.ref("pay-web-01"), "tier": "Web"}]}).json()["rules"]
    assert [(x["ip"], x.get("many"), x["port"], x["on"]) for x in r] == [("10.20.8.0/22", 30, 443, False), ("172.30.4.0/24", 5, 443, False), ("10.20.9.200", None, 22, False)]
    assert r[0]["net"] == "office (VLAN 208)" and r[0]["day"] == 300
    mine = lab.carol.post("/api/ops-ask/policy/seen", json={"vms": [{"ref": lab.ref("pay-web-01"), "tier": "Web"}]}).json()["rules"]
    assert mine[0]["from"] == {"t": "10.20.8.0/22", "sub": "30 addresses, in office"}
