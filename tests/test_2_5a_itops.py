"""2.5a, IT operations, against two stand-in Prism Centrals (tests/fakepc.py): every body is checked against Nutanix's own fields."""

import fakepc
import pytest
from conftest import _as, audit, sql
from fakepc import P1, P2, TIB, u
from itfactory import dr, itops, prism


@pytest.fixture
def ops(admin, monkeypatch):
    """Both Prism Centrals read, the account that writes chosen, and another admin who has signed in."""
    monkeypatch.setattr(itops, "INLINE", True)
    monkeypatch.setattr(dr, "INLINE", True)
    w = fakepc.Prisms().install(monkeypatch)
    w.ids = fakepc.lab(admin)
    w.a, w.b = w.pcs[P1], w.pcs[P2]
    w.adam = _as("adam")
    r = admin.put("/api/itops/settings", json={"acc": w.ids["write"], "approve": {}})
    assert r.status_code == 200, r.text
    w.calls.clear()
    return w


def go(b, op, ok=200, **body):
    """The last button of an operation. Gives the change."""
    r = b.post("/api/itops/changes", json={"op": op, **body})
    assert r.status_code == ok, r.text[:600]
    return b.get(f"/api/itops/changes/{r.json()['change']}").json() if ok == 200 else r.json()["error"]


def look(b, op, **body):
    """What it would write."""
    r = b.post("/api/itops/look", json={"op": op, **body})
    assert r.status_code == 200, r.text[:600]
    return r.json()


def approval(b, **envs):
    """Turn the approval on."""
    r = b.put("/api/itops/settings", json={"acc": b.get("/api/itops").json()["acc"], "approve": envs})
    assert r.status_code == 200, r.text


def states(x):
    return [s["state"] for s in x["steps"]]


def writes(w, part=""):
    """The writes sent, in short."""
    return [f"{pc} {m} {p.split('/')[0]}/{p.split('/')[2] if '/ahv/' not in p else p.split('/$actions/')[-1]}" for pc, m, p, _b in w.calls if part in f"{m} {p}"]


# ---------- 1. names

def test_names_one_line_for_each_vlan(admin, ops):
    d = admin.get("/api/itops/names").json()
    assert [c["name"] for c in d["clusters"]] == ["anna", "blanchefleur", "vortirgen"]  # no ESXi cluster: its port groups are in vCenter
    rows = {r["vlan"]: r for r in d["subnets"]}
    assert d["nSubnets"] == 3 and [r["vlan"] for r in d["subnets"]][:3] == ["140", "141", "160"]
    assert rows["141"]["names"] == ["prod-web", "Prod_Web", "VLAN141"]
    assert rows["140"]["keep"] == "mgmt" and rows["143"]["differs"] is False
    boxes = {b["name"]: b for b in d["containers"]}
    assert d["nContainers"] == 2, "a protection policy copies VMs to a cluster that has not their container"
    assert boxes["prod-ctr"]["missing"] == [{"cl": ops.ids["vortirgen"], "policy": "pp-web", "vms": 4}]
    assert boxes["default-container-90210"]["missing"] == [{"cl": ops.ids["anna"], "policy": "pp-kafka", "vms": 2}]
    assert boxes["default-container-90210"]["cells"][ops.ids["vortirgen"]]["vms"] == 5


def test_names_are_looked_at_then_written_and_the_plan_follows(admin, ops):
    pick = [{"pc": ops.ids["pc-vortirgen"], "id": u("net vortirgen 141"), "new": "prod-web"}, {"pc": ops.ids["pc-vortirgen"], "id": u("net blanchefleur 141"), "new": "prod-web"},
            {"pc": ops.ids["pc-vortirgen"], "id": u("net vortirgen 140"), "new": "mgmt"}, {"pc": ops.ids["pc-anna"], "id": u("net anna 160"), "new": "dmz"}]
    p = look(admin, "names", pick=pick)
    assert not ops.calls, "looking writes nothing"
    assert p["errors"] == [] and p["gate"] is False and p["title"] == "Rename 4 subnets"
    assert [s["title"] for s in p["steps"]] == ["vortirgen, VLAN 141", "Recovery plan rp-web", "blanchefleur, VLAN 141", "vortirgen, VLAN 140", "anna, VLAN 160"]
    assert p["envs"] == ["Production", "Staging"]
    ops.meanwhile["PUT /api/networking/v4.0/config/subnets/" + u("net blanchefleur 141")] = lambda: ops.b.put("subnets", ops.b.named("subnets", "Prod_Web") | {"description": "someone else"})
    x = go(admin, "names", pick=pick)
    assert x["st"] == "done" and states(x) == ["done"] * 5, x
    assert {s["name"] for s in ops.b.db["subnets"].values() if s["networkId"] == 141} == {"prod-web"}
    assert ops.b.named("subnets", "prod-web")["ipConfig"], "written whole: its range and its pool stay"
    assert next(s for s in ops.b.db["subnets"].values() if s["clusterReference"] == u("blanchefleur") and s["networkId"] == 141)["description"] == "someone else"
    assert "read again, then written" in x["steps"][2]["note"]
    maps = ops.a.plans[u("rp-web")]["spec"]["resources"]["parameters"]["network_mapping_list"][0]["availability_zone_network_mapping_list"]
    assert [z["recovery_network"]["name"] for z in maps] == ["prod-web", "prod-web"]
    d = admin.get("/api/itops/names").json()
    assert d["nSubnets"] == 0, "both Prism Centrals were read again at the end"
    log = audit()
    assert sum(" Prism Central step written " in a for a in log) == 5 and any(" Prism Central change done CHG-0001: Rename 4 subnets" in a for a in log)
    assert not any("Passw0rd" in a for a in log)


def test_the_old_names_come_back_for_30_days(admin, ops):
    x = go(admin, "names", pick=[{"pc": ops.ids["pc-vortirgen"], "id": u("net vortirgen 141"), "new": "prod-web"}])
    assert x["title"] == "Rename VLAN141 to prod-web" and x["canBack"] is True
    r = admin.post(f"/api/itops/changes/{x['id']}/back")
    assert r.status_code == 200, r.text
    y = admin.get(f"/api/itops/changes/{r.json()['change']}").json()
    assert y["title"] == "Rename prod-web to VLAN141" and y["st"] == "done" and ops.b.named("subnets", "VLAN141")
    assert [s["title"] for s in y["steps"]] == ["vortirgen, VLAN 141", "Recovery plan rp-web"]
    x = admin.get(f"/api/itops/changes/{x['id']}").json()
    assert x["canBack"] is False and x["undoBy"] == "CHG-0002"
    assert admin.post(f"/api/itops/changes/{x['id']}/back").status_code == 409
    z = go(admin, "names", pick=[{"pc": ops.ids["pc-vortirgen"], "id": u("net vortirgen 141"), "new": "prod-web"}])
    sql("UPDATE prism_change SET at = now() - interval '31 days' WHERE id = :i", i=z["id"])
    r = admin.post(f"/api/itops/changes/{z['id']}/back")
    assert r.status_code == 409 and "30 days" in r.json()["error"]


def test_names_that_changed_since_the_reading_are_refused(admin, ops):
    ops.b.put("subnets", ops.b.named("subnets", "VLAN141") | {"name": "renamed-by-hand"})
    one = [{"pc": ops.ids["pc-vortirgen"], "id": u("net vortirgen 141"), "new": "prod-web"}]
    assert "is now named renamed-by-hand" in look(admin, "names", pick=one)["errors"][0]
    assert "press Read now" in go(admin, "names", 409, pick=one)
    assert "another subnet named mgmt" in look(admin, "names", pick=[{"pc": ops.ids["pc-vortirgen"], "id": u("net blanchefleur 141"), "new": "mgmt"}])["errors"][0]
    assert admin.post("/api/itops/look", json={"op": "names", "pick": [one[0] | {"new": "bad/name"}]}).status_code == 400
    assert not ops.calls


# ---------- a Prism Central that does not answer, and Write it again

def test_a_change_that_stops_goes_on_from_its_step(admin, ops):
    pick = [{"pc": ops.ids["pc-vortirgen"], "id": u("net vortirgen 140"), "new": "mgmt"}, {"pc": ops.ids["pc-anna"], "id": u("net anna 160"), "new": "dmz"}]
    ops.meanwhile["PUT /api/networking/v4.0/config/subnets/" + u("net vortirgen 140")] = lambda: ops.down.add(P1)  # after the check
    x = go(admin, "names", pick=pick)
    assert x["st"] == "stopped" and states(x) == ["done", "failed"] and "stopped answering, after 4 tries" in x["steps"][1]["note"]
    assert ops.a.named("subnets", "DMZ-160"), "nothing half written"
    ops.down.clear()
    r = admin.post(f"/api/itops/changes/{x['id']}/again")
    assert r.status_code == 200, r.text
    x = admin.get(f"/api/itops/changes/{x['id']}").json()
    assert x["st"] == "done" and states(x) == ["done", "done"] and ops.a.named("subnets", "dmz")
    assert len(writes(ops, "PUT networking")) == 2, "the first subnet is not written twice"


def test_the_version_of_the_api_is_asked_and_only_the_number_changes(admin, ops):
    one = [{"pc": ops.ids["pc-vortirgen"], "id": u("net vortirgen 140"), "new": "mgmt"}]
    ops.b.has = "v5.0"
    assert "has version v5.0 of the Nutanix API" in look(admin, "names", pick=one)["errors"][0] and not ops.calls
    ops.b.has, ops.gone40 = "v4.4", True
    x = go(admin, "names", pick=one)
    assert x["steps"][0]["state"] == "done" and ops.b.named("subnets", "mgmt")


def test_a_busy_prism_central_gets_the_same_request_again(admin, ops):
    ops.busy["PUT /api/networking"] = 2
    x = go(admin, "names", pick=[{"pc": ops.ids["pc-vortirgen"], "id": u("net vortirgen 140"), "new": "mgmt"}])
    assert x["st"] == "done"


# ---------- 2. containers

def test_a_container_is_replaced_its_disks_moved_and_the_old_one_deleted(admin, ops):
    old = u("ctr vortirgen default-container-90210")
    p = look(admin, "ctrmove", cl=ops.ids["vortirgen"], id=old, new="prod-ctr")
    assert p["errors"] == [], p["errors"]
    assert [s["title"] for s in p["steps"]] == ["Create prod-ctr", "Move the disks of 3 VMs", "Move kafka-01 and kafka-02", "Delete default-container-90210"]
    assert any("38.0 TiB free" in t for _k, t in p["checks"])
    x = go(admin, "ctrmove", cl=ops.ids["vortirgen"], id=old, new="prod-ctr")
    assert x["st"] == "done" and states(x) == ["done"] * 4, [s["note"] for s in x["steps"]]
    new = next(c for c in ops.b.db["ctrs"].values() if c["name"] == "prod-ctr" and c["clusterExtId"] == u("vortirgen"))
    assert (new["replicationFactor"], new["isCompressionEnabled"], new["compressionDelaySecs"]) == (2, True, 0)
    assert old not in ops.b.db["ctrs"]
    assert all(d["backingInfo"]["storageContainer"]["extId"] == new["extId"] for n in ("reports-01", "kafka-01", "kafka-02") for d in ops.b.named("vms", n)["disks"])
    assert "Backup: Hourly" in ops.b.cats_of("kafka-01") and "Backup: Hourly" in ops.b.cats_of("kafka-02"), "back in their protection policy"


def test_a_protected_vm_gets_its_protection_back_when_its_move_fails(admin, ops):
    old = u("ctr vortirgen default-container-90210")
    ops.fail[f"vms/{u('vm kafka-01')}/$actions/migrate-vm-disks"] = "No space left"
    x = go(admin, "ctrmove", cl=ops.ids["vortirgen"], id=old, new="prod-ctr")
    assert x["st"] == "stopped" and states(x) == ["done", "done", "failed", ""] and "kafka-01: Prism Central did not do it: No space left" in x["steps"][2]["note"]
    assert "Backup: Hourly" in ops.b.cats_of("kafka-01")
    ops.fail.clear()
    admin.post(f"/api/itops/changes/{x['id']}/again")
    x = admin.get(f"/api/itops/changes/{x['id']}").json()
    assert x["st"] == "done" and [v["ok"] for v in x["steps"][2]["vms"]] == [True, True]


def test_protected_vms_can_stay_and_the_container_too(admin, ops):
    old = u("ctr vortirgen default-container-90210")
    p = look(admin, "ctrmove", cl=ops.ids["vortirgen"], id=old, new="prod-ctr", leave=True)
    assert [s["title"] for s in p["steps"]] == ["Create prod-ctr", "Move the disks of 3 VMs"] and any("stays: 2 VMs still use it" in t for _k, t in p["checks"])
    p = look(admin, "ctrmove", cl=ops.ids["vortirgen"], id=old, new="prod-ctr", only=True)
    assert [s["title"] for s in p["steps"]] == ["Create prod-ctr"]


def test_a_container_not_empty_yet_is_left_for_later(admin, ops):
    ops.fail["DELETE /clustermgmt"] = "The container has recovery points"
    x = go(admin, "ctrmove", cl=ops.ids["vortirgen"], id=u("ctr vortirgen default-container-90210"), new="prod-ctr")
    assert x["st"] == "done" and states(x)[-1] == "later" and "not empty yet" in x["steps"][3]["note"]


# ---------- 3 and 4. a subnet, a container

SUB = {"name": "shop", "vlan": "146", "cidr": "10.68.46.0/24", "gw": "10.68.46.1", "ipam": True, "stretched": True, "dns": ["10.68.40.50"], "domain": "lab.test", "who": "all"}


def test_a_new_subnet_on_two_clusters_then_in_network(admin, ops):
    cls = [{"cl": ops.ids["anna"], "from": "10.68.46.10", "to": "10.68.46.59", "vs": u("vs1 anna")}, {"cl": ops.ids["vortirgen"], "from": "10.68.46.60", "to": "10.68.46.109"}]
    p = look(admin, "subnet", **SUB, clusters=cls)
    assert p["errors"] == [] and len(p["steps"]) == 3 and [s["name"] for s in admin.get("/api/itops/switches").json()["clusters"][ops.ids["anna"]]["switches"]] == ["vs0", "vs1"]
    x = go(admin, "subnet", **SUB, clusters=cls)
    assert x["st"] == "done", x["steps"]
    made = ops.a.named("subnets", "shop")
    assert made["virtualSwitchReference"] == u("vs1 anna") and made["dhcpOptions"]["domainNameServers"] == [{"ipv4": {"value": "10.68.40.50"}}]
    assert ops.b.named("subnets", "shop")["ipConfig"][0]["ipv4"]["poolList"][0]["startIp"]["value"] == "10.68.46.60"
    net = next(s for s in admin.state()["subnets"] if s["name"] == "shop")
    assert net["vlan"] == "146" and set(net["els"]) == {ops.ids["anna"], ops.ids["vortirgen"]} and len([r for r in net["ranges"] if r["type"] == "ipam"]) == 2


def test_a_subnet_that_cannot_be_is_refused(admin, ops):
    one = [{"cl": ops.ids["anna"], "from": "10.68.46.10", "to": "10.68.46.59"}]
    bad = lambda **k: admin.post("/api/itops/look", json={"op": "subnet", **SUB, "clusters": one, **k}).json()  # noqa: E731
    assert "VLAN 141 is already on anna (vs0), as prod-web" in bad(vlan="141")["errors"][0]
    assert "from 1 to 4094" in bad(vlan="5000")["error"]
    assert "gateway is inside the pool" in bad(gw="10.68.46.20")["error"]
    assert "two VMs would get the same address" in bad(clusters=one + [{"cl": ops.ids["vortirgen"], "from": "10.68.46.50", "to": "10.68.46.70"}])["error"]
    assert "is in no vCenter that was read" in bad(clusters=[{"cl": ops.ids["angharad"]}])["error"]
    assert not ops.calls


def test_a_new_container_on_two_clusters(admin, ops):
    s = {"rf": 2, "comp": True, "delay": 3600, "dedup": "OFF", "ec": "ON", "adv": 10 * TIB, "res": 0}
    p = look(admin, "container", name="nkp-data", set=s, clusters=[ops.ids["anna"], ops.ids["vortirgen"]])
    assert p["errors"] == [] and any("anna copies to vortirgen" in t for _k, t in p["checks"])
    x = go(admin, "container", name="nkp-data", set=s, clusters=[ops.ids["anna"], ops.ids["vortirgen"]])
    assert x["st"] == "done"
    made = ops.a.named("ctrs", "nkp-data")
    assert (made["compressionDelaySecs"], made["erasureCode"], made["logicalAdvertisedCapacityBytes"], "logicalExplicitReservedCapacityBytes" in made) == (3600, "ON", 10 * TIB, False)
    assert "already" in look(admin, "container", name="prod-ctr", set=s, clusters=[ops.ids["anna"]])["errors"][0]
    assert "3 copies of the data need 5" in look(admin, "container", name="x3", set=s | {"rf": 3}, clusters=[ops.ids["anna"]])["errors"][0]


# ---------- 5. a security policy

PAY = ["pay-web-01", "pay-web-02", "pay-app-01", "pay-db-01"]
RULES = [{"dir": "in", "tier": "AppTier: Web", "far": "ip", "ip": "10.68.41.20", "proto": "TCP", "port": "443"}, {"dir": "in", "tier": "AppTier: App", "far": "tier", "ip": "AppTier: Web", "proto": "TCP", "port": "8080"},
         {"dir": "in", "tier": "", "far": "ip", "ip": "10.68.40.61", "proto": "TCP", "port": "9100, 9200-9210"}, {"dir": "out", "tier": "", "far": "ip", "ip": "10.68.40.50", "proto": "UDP", "port": "53"}]


def ref(w, name, cl="anna"):
    return f"v:{w.ids[cl]}:{u('vm ' + name)}"


def pay(w):
    return [{"ref": ref(w, n), "tier": n.split("-")[1].capitalize() if n != "pay-db-01" else "DB"} for n in PAY]


def flow(src, dst, port, proto="TCP", n=1400, hours=5, action="ALLOW"):
    sql("INSERT INTO flow_hour (at, src, dst, port, proto, action, policy, n) VALUES (date_trunc('hour', now()) - make_interval(hours => :h), :s, :d, :p, :o, :a, '', :n)", h=hours, s=src, d=dst, p=port, o=proto, a=action, n=n)


def test_a_security_policy_with_its_category_on_both_sites(admin, ops):
    for f in (("10.68.41.20", "10.68.45.11", 443), ("10.68.45.11", "10.68.45.21", 8080), ("10.68.52.17", "10.68.45.31", 22), ("10.68.45.31", "10.68.40.50", 636), ("10.68.45.11", "10.68.45.12", 7000)):
        flow(*f)
    body = {"name": "app-payroll", "value": "Payroll", "pc": ops.ids["pc-anna"], "also": [ops.ids["pc-vortirgen"]], "vms": pay(ops), "rules": RULES, "within": "ALLOW", "out": "ticked"}
    p = look(admin, "policy", **body)
    assert p["errors"] == [] and p["gate"] is False and p["seen"] is True, p["errors"]
    got = [(r["dir"], r["tier"], r["ip"], r["port"], r["day"], r["on"], r.get("name")) for r in p["rules"]]
    assert ("in", "AppTier: App", "AppTier: Web", 8080, 100, True, None) in got and ("in", "AppTier: DB", "10.68.52.17", 22, 100, False, "") in got and ("out", "AppTier: DB", "10.68.40.50", 636, 100, False, "") in got
    assert not any(r[3] == 7000 for r in got), "between two VMs of the same tier: the choice of the page"
    assert [s["title"] for s in p["steps"]] == ["Create the category AppType: Payroll", "Put AppType: Payroll and AppTier: Web on 2 VMs", "Put AppType: Payroll and AppTier: App on 1 VM",
                                               "Put AppType: Payroll and AppTier: DB on 1 VM", "Create app-payroll on pc-anna", "Create app-payroll on pc-vortirgen"]
    x = go(admin, "policy", **body)
    assert x["st"] == "done", [(s["title"], s["note"]) for s in x["steps"]]
    assert ops.a.cats_of("pay-web-01") == ["AppTier: Web", "AppType: Payroll", "Environment: Production"], "Unclassified came off"
    for pc in (ops.a, ops.b):
        pol = pc.named("pols", "app-payroll")
        assert (pol["state"], pol["scope"], pol["isHitlogEnabled"], len(pol["rules"])) == ("MONITOR", "ALL_VLAN", True, 5)
        web = pol["rules"][1]["spec"]
        assert web["securedGroupCategoryReferences"] == [pc.cat("AppType: Payroll"), pc.cat("AppTier: App")] and web["srcCategoryReferences"] == [pc.cat("AppType: Payroll"), pc.cat("AppTier: Web")]
        assert pol["rules"][2]["spec"]["tcpServices"] == [{"startPort": 9100, "endPort": 9100}, {"startPort": 9200, "endPort": 9210}]
        assert pol["rules"][3]["spec"]["destSubnet"] == {"value": "10.68.40.50", "prefixLength": 32}
        assert pol["rules"][4]["type"] == "INTRA_GROUP" and pol["rules"][4]["spec"]["securedGroupAction"] == "ALLOW"
    assert any(q["name"] == "app-payroll" and q["vms"] == 4 for q in admin.get("/api/itops/lists").json()["policies"]), "read again: Security knows it"


def test_a_vm_that_leaves_another_policy_waits_where_the_environment_needs_it(admin, ops):
    body = {"name": "app-pay", "value": "Payroll", "pc": ops.ids["pc-anna"], "vms": [{"ref": ref(ops, "crm-db-01"), "tier": "DB"}, {"ref": ref(ops, "pay-db-01"), "tier": "DB"}], "rules": [], "within": "DENY", "why": "The database moved to payroll."}
    assert look(admin, "policy", **body)["gate"] is False
    approval(admin, Production=True)
    p = look(admin, "policy", **body)
    assert p["gate"] is True and [s["gate"] for s in p["steps"]] == [False, False, True, False], p["steps"]
    assert any("crm-db-01 leaves app-crm" in t for _k, t in p["checks"])
    assert p["others"] == ["Adam Admin"]


def test_a_policy_that_cannot_be_is_refused(admin, ops):
    body = {"name": "app-payroll", "value": "Payroll", "pc": ops.ids["pc-anna"], "vms": pay(ops), "rules": []}
    bad = lambda **k: admin.post("/api/itops/look", json={"op": "policy", **body, **k}).json()  # noqa: E731
    assert "already what app-crm secures" in bad(value="CRM")["errors"][0]
    assert "has a security policy named app-crm already" in bad(name="app-crm")["errors"][0]
    assert "starts in Monitor" in bad(mode="ENFORCE")["errors"][0]
    assert "is not a port" in bad(rules=[RULES[0] | {"port": "https"}])["error"]
    assert "not an address" in bad(rules=[RULES[0] | {"ip": "lb-01"}])["error"]
    assert bad(name="", peek=True)["rules"] == []


# ---------- 6. a protection policy and its plan

def test_a_protection_policy_with_its_recovery_plan(admin, ops):
    body = {"name": "pp-payroll", "vms": [ref(ops, n) for n in PAY], "to": ops.ids["vortirgen"], "rpo": 3600, "keep": 24, "toKeep": 48, "plan": {"on": True, "name": "rp-payroll", "order": "tier", "tests": True}, "why": "The salaries."}
    p = look(admin, "protect", **body)
    assert p["errors"] == [], p["errors"]
    assert [s["title"] for s in p["steps"]] == ["Create the category ProtectionPolicy: pp-payroll", "Put it on 4 VMs", "Create pp-payroll", "Create the category value", "Add the category to the VMs", "Create the test subnet",
                                               "Create the recovery plan"], p["steps"]
    assert p["info"]["order"] == [{"name": "Together", "vms": PAY}]  # no AppTier on these VMs
    assert any("prod-ctr is missing on vortirgen" in t for _k, t in p["checks"])
    x = go(admin, "protect", **body)
    assert x["st"] == "done", [(s["title"], s["state"], s["note"]) for s in x["steps"]]
    pol = ops.a.named("pps", "pp-payroll")
    assert pol["categoryIds"] == [ops.a.cat("ProtectionPolicy: pp-payroll")] and [loc["domainManagerExtId"] for loc in pol["replicationLocations"]] == [ops.a.ext, ops.b.ext]
    assert [c["schedule"]["retention"]["local"] for c in pol["replicationConfigurations"]] == [24, 48]
    assert ops.b.named("subnets", "test-payroll")["networkId"] == 3145
    plan = next(x for x in ops.a.plans.values() if x["spec"]["name"] == "rp-payroll")["spec"]["resources"]
    assert plan["parameters"]["network_mapping_list"][0]["availability_zone_network_mapping_list"][1]["test_network"] == {"name": "test-payroll"}
    assert "ProtectionPolicy: pp-payroll" in ops.a.cats_of("pay-db-01") and "RecoveryPlan: rp-payroll" in ops.a.cats_of("pay-db-01")
    assert "is copied by pp-payroll already" in look(admin, "protect", **body | {"name": "pp-two"})["errors"][0]


def tiers(ops, admin):
    """The payroll VMs get their tier, as New security policy does."""
    for n, t in zip(PAY, ("Web", "Web", "App", "DB"), strict=True):
        v = ops.a.named("vms", n)
        ops.a.put("vms", v | {"categories": v["categories"] + [{"extId": ops.a.cat(f"AppTier: {t}")}]})
    read_again(ops)


def read_again(ops):
    with itops.db.session() as s:
        for x in ("pc-anna", "pc-vortirgen"):
            prism.run_one(s, s.get(itops.Element, ops.ids[x]), "test")
        s.commit()


def in_plan(admin, plan):
    """The VMs that IT operations shows in a recovery plan."""
    return sorted(r["n"] for r in admin.get("/api/itops/vms?q=").json()["rows"] if plan in [x["name"] for x in r["plan"]])


def test_each_stage_of_a_plan_has_a_category_of_its_own(admin, ops):
    """Found by the test guide (18 December): a VM could not leave a plan made by tier, and its stages gave two categories at once."""
    tiers(ops, admin)
    body = {"name": "pp-payroll", "vms": [ref(ops, n) for n in PAY], "to": ops.ids["vortirgen"], "plan": {"on": True, "name": "rp-payroll", "order": "tier"}, "why": "The salaries."}
    p = look(admin, "protect", **body)
    assert p["errors"] == [] and [s["title"] for s in p["steps"]][3:5] == ["Create the category of each stage", "Give each VM its stage"], p
    assert p["info"]["order"] == [{"name": "DB", "vms": ["pay-db-01"]}, {"name": "App", "vms": ["pay-app-01"]}, {"name": "Web", "vms": ["pay-web-01", "pay-web-02"]}]
    x = go(admin, "protect", **body)
    assert x["st"] == "done", [(s["title"], s["state"], s["note"]) for s in x["steps"]]
    plan = next(x for x in ops.a.plans.values() if x["spec"]["name"] == "rp-payroll")["spec"]["resources"]
    assert [s["stage_work"]["recover_entities"]["entity_info_list"] for s in plan["stage_list"]] == [[{"categories": {"RecoveryPlan": f"rp-payroll {t}"}}] for t in ("DB", "App", "Web")]
    assert "RecoveryPlan: rp-payroll Web" in ops.a.cats_of("pay-web-02") and "RecoveryPlan: rp-payroll" not in ops.a.cats_of("pay-web-02")
    assert in_plan(admin, "rp-payroll") == sorted(PAY)  # web-01 and crm-web-01 have AppTier: Web too, and are not in it
    r = next(r for r in admin.get("/api/itops/vms?q=pay-web-02").json()["rows"])
    x = go(admin, "out", out=[{"ref": r["ref"], "plan": [r["plan"][0]["id"]], "pp": [], "sec": []}], why="It goes away.")
    assert x["st"] == "done" and in_plan(admin, "rp-payroll") == ["pay-app-01", "pay-db-01", "pay-web-01"] and "AppTier: Web" in ops.a.cats_of("pay-web-02")


def test_a_plan_made_before_2_5a_gives_two_categories_together(admin, ops):
    """2.3c to 2.4f wrote {"RecoveryPlan": ..., "AppTier": ...} in one stage: it starts the VMs that have both, and a VM can leave it."""
    tiers(ops, admin)
    uid = next(k for k, v in ops.a.plans.items() if v["spec"]["name"] == "rp-web")
    for n in ("pay-web-01", "pay-db-01"):
        v = ops.a.named("vms", n)
        ops.a.put("vms", v | {"categories": v["categories"] + [{"extId": ops.a.cat("RecoveryPlan: rp-web")}]})
    for pc in (ops.a, ops.b):
        pc.plans[uid]["spec"]["resources"]["stage_list"] = [{"stage_work": {"recover_entities": {"entity_info_list": [{"categories": {"RecoveryPlan": "rp-web", "AppTier": t}}]}}, "delay_time_secs": 0} for t in ("DB", "Web")]
    read_again(ops)
    assert in_plan(admin, "rp-web") == ["pay-db-01", "pay-web-01", "web-01", "web-02", "web-old-01", "web-old-02"]  # not crm-web-01, which has the tier alone
    r = next(r for r in admin.get("/api/itops/vms?q=web-old-01").json()["rows"])
    p = look(admin, "out", out=[{"ref": r["ref"], "plan": [r["plan"][0]["id"]], "pp": [], "sec": []}], why="It goes away.")
    assert p["errors"] == [] and "RecoveryPlan: rp-web comes off" in p["steps"][0]["detail"] and "AppTier" not in p["steps"][0]["detail"], p


def test_the_policy_runs_at_once_and_its_plan_waits(admin, ops):
    approval(admin, Production=True)
    body = {"name": "pp-payroll", "vms": [ref(ops, n) for n in PAY], "to": ops.ids["vortirgen"], "plan": {"on": True, "name": "rp-payroll"}, "why": "The salaries are paid from it."}
    x = go(admin, "protect", **body)
    assert x["st"] == "wait" and x["step"] == 4 and states(x)[:4] == ["done", "done", "done", ""] and ops.a.named("pps", "pp-payroll")
    assert not any(p["spec"]["name"] == "rp-payroll" for p in ops.a.plans.values())
    assert ops.adam.state()["opsN"] == 1 and admin.state()["opsN"] == 0
    assert ops.adam.post(f"/api/itops/changes/{x['id']}/approve", json={}).status_code == 200
    x = admin.get(f"/api/itops/changes/{x['id']}").json()
    assert x["st"] == "done" and x["byName"] == "Adam Admin" and any(p["spec"]["name"] == "rp-payroll" for p in ops.a.plans.values())


# ---------- 7. Enforce, and back

def test_monitor_to_enforce_once_every_flow_has_an_answer(admin, ops):
    for f in (("10.68.40.61", "10.68.43.31", 9100), ("10.68.41.20", "10.68.43.11", 443), ("10.68.52.17", "10.68.43.31", 22), ("10.68.43.21", "10.68.40.90", 25)):
        flow(*f)
    pol = next(q for q in admin.get("/api/itops/lists").json()["policies"] if q["name"] == "app-crm")
    p = look(admin, "enforce", policy=[pol["id"]])
    assert "Answer 2 flows first" in p["errors"][0] and p["matched"] == 2800 and p["vms"] == ["crm-app-01", "crm-db-01", "crm-web-01"]
    assert sorted((f["dir"], f["ip"], f["port"], f["day"], *f["vms"]) for f in p["flows"]) == [("in", "10.68.52.17", 22, 100, "crm-db-01"), ("out", "10.68.40.90", 25, 100, "crm-app-01")]
    keys = {f["ip"]: f["key"] for f in p["flows"]}
    body = {"policy": [pol["id"]], "answers": [{"key": keys["10.68.52.17"], "do": "cut"}, {"key": keys["10.68.40.90"], "do": "allow"}], "why": "Two weeks in Monitor."}
    p = look(admin, "enforce", **body)
    assert p["errors"] == [] and [s["title"] for s in p["steps"]] == ["Add 1 rule to app-crm", "Move app-crm from Monitor to Enforce"] and "Cut: 10.68.52.17 to crm-db-01, TCP 22." in p["steps"][1]["detail"]
    approval(admin, Production=True)
    x = go(admin, "enforce", **body)
    assert x["st"] == "wait" and not ops.calls and ops.a.named("pols", "app-crm")["state"] == "MONITOR"
    assert admin.post(f"/api/itops/changes/{x['id']}/approve", json={}).json()["error"] == "You asked for this change: another admin approves it."
    ops.adam.post(f"/api/itops/changes/{x['id']}/approve", json={})
    x = admin.get(f"/api/itops/changes/{x['id']}").json()
    pol2 = ops.a.named("pols", "app-crm")
    assert x["st"] == "done" and pol2["state"] == "ENFORCE" and len(pol2["rules"]) == 3 and pol2["rules"][2]["spec"]["destSubnet"]["value"] == "10.68.40.90"
    pol = next(q for q in admin.get("/api/itops/lists").json()["policies"] if q["name"] == "app-crm")
    y = go(admin, "monitor", policy=[pol["id"]])  # back at once, with no approval, even in Production
    assert y["st"] == "done" and y["gate"] is False and ops.a.named("pols", "app-crm")["state"] == "MONITOR"


# ---------- 8. VMs taken out

def test_vms_leave_a_protection_policy_and_a_plan(admin, ops):
    rows = admin.get("/api/itops/vms?q=web-old").json()["rows"]
    assert [(r["n"], [x["name"] for x in r["sec"]], [x["name"] for x in r["pp"]], [x["name"] for x in r["plan"]]) for r in rows] == [(n, ["app-web"], ["pp-web"], ["rp-web"]) for n in ("web-old-01", "web-old-02")]
    body = {"out": [{"ref": r["ref"], "pp": [r["pp"][0]["id"]], "plan": [r["plan"][0]["id"]], "sec": []} for r in rows], "why": "web-03 replaced them."}
    p = look(admin, "out", **body)
    assert p["errors"] == [] and [s["title"] for s in p["steps"]] == ["Take 2 VMs out of rp-web", "Take 2 VMs out of pp-web"]
    assert any("stays in app-web" in t for _k, t in p["checks"])
    x = go(admin, "out", **body)
    assert x["st"] == "done" and ops.a.cats_of("web-old-01") == ["AppTier: Web", "AppType: Web", "Environment: Production"] and "RecoveryPlan: rp-web" in ops.a.cats_of("web-01")


def test_a_policy_gets_a_category_of_its_own_when_two_share_one(admin, ops):
    """pp-web protects AppType: Web, what app-web secures too: the VM leaves pp-web and stays in app-web."""
    pol = ops.a.named("pps", "pp-web")
    ops.a.put("pps", pol | {"categoryIds": [ops.a.cat("AppType: Web")]})
    with itops.db.session() as s:
        prism.run_one(s, s.get(itops.Element, ops.ids["pc-anna"]), "test")
        s.commit()
    r = admin.get("/api/itops/vms?q=web-old-01").json()["rows"][0]
    x = go(admin, "out", out=[{"ref": r["ref"], "pp": [r["pp"][0]["id"]]}], why="It goes away.")
    assert x["st"] == "done", [(s["title"], s["note"]) for s in x["steps"]]
    assert [s["title"] for s in x["steps"]][-1] == "pp-web protects ProtectionPolicy: pp-web only"
    assert ops.a.named("pps", "pp-web")["categoryIds"] == [ops.a.cat("ProtectionPolicy: pp-web")] and "AppType: Web" in ops.a.cats_of("web-old-01")
    rows = {r["n"]: r for r in admin.get("/api/itops/vms?q=web-0").json()["rows"]}
    assert [x["name"] for x in rows["web-01"]["pp"]] == ["pp-web"]


def test_a_vm_that_leaves_its_security_policy_is_unclassified(admin, ops):
    r = admin.get("/api/itops/vms?q=crm-app-01").json()["rows"][0]
    x = go(admin, "out", out=[{"ref": r["ref"], "sec": [r["sec"][0]["id"]]}], why="It is not the CRM.")
    assert x["st"] == "done" and ops.a.cats_of("crm-app-01") == ["AppTier: App", "AppType: Unclassified", "Environment: Production"]


# ---------- 9. delete, and create again

def subnet_items(w, name):
    return [{"pc": w.ids[pc.name], "id": s["extId"]} for pc in (w.a, w.b) for s in pc.db["subnets"].values() if s["name"] == name]


def test_a_delete_where_no_approval_is_needed(admin, ops):
    items = subnet_items(ops, "test-old")
    p = look(admin, "delete", what="subnet", items=items)
    assert p["errors"] == [] and p["envs"] == ["Staging"] and p["typed"] == "test-old" and p["gate"] is False
    assert "Type test-old to delete it" in go(admin, "delete", 400, what="subnet", items=items, why="Old.")
    x = go(admin, "delete", what="subnet", items=items, why="Old.", typed="test-old")
    assert x["st"] == "done" and x["canCreate"] is True and not any(s["name"] == "test-old" for s in ops.b.db["subnets"].values())
    r = admin.post(f"/api/itops/changes/{x['id']}/recreate")
    assert r.status_code == 200, r.text
    made = ops.b.named("subnets", "test-old")
    assert made["networkId"] == 713 and made["ipConfig"][0]["ipv4"]["poolList"][0]["startIp"]["value"] == "10.71.3.50" and made["extId"] != items[0]["id"]
    assert admin.post(f"/api/itops/changes/{x['id']}/recreate").status_code == 409


def test_nothing_is_deleted_while_something_uses_it(admin, ops):
    assert "VM cards are on prod-web: web-01" in look(admin, "delete", what="subnet", items=subnet_items(ops, "prod-web"))["errors"][1]
    assert "rp-web maps prod-web" in look(admin, "delete", what="subnet", items=subnet_items(ops, "prod-web"))["errors"][0]
    box = [{"pc": ops.ids["pc-vortirgen"], "id": u("ctr vortirgen default-container-90210")}]
    assert "5 VMs have disks in default-container-90210" in look(admin, "delete", what="container", items=box)["errors"][0]
    cat = [{"pc": ops.ids["pc-anna"], "id": ops.a.cat("AppType: CRM")}]
    assert "app-crm uses AppType: CRM" in look(admin, "delete", what="category", items=cat)["errors"][0]
    assert not ops.calls


def test_a_delete_looks_once_more_just_before(admin, ops):
    approval(admin, Staging=True)
    items = subnet_items(ops, "test-old")
    x = go(admin, "delete", what="subnet", items=items, why="The tests ended in November.")
    assert x["st"] == "wait" and x["typed"] == "test-old" and not ops.calls
    ops.b.named("vms", "stage-01")["nics"][0]["networkInfo"]["subnet"]["extId"] = items[0]["id"]  # a VM takes a card on it meanwhile
    assert "Type test-old to approve" in ops.adam.post(f"/api/itops/changes/{x['id']}/approve", json={"typed": "old"}).json()["error"]
    assert ops.adam.post(f"/api/itops/changes/{x['id']}/approve", json={"typed": "test-old"}).status_code == 200
    x = admin.get(f"/api/itops/changes/{x['id']}").json()
    assert x["st"] == "stopped" and "Nothing was deleted: 1 VM card is on it now." == x["steps"][0]["note"] and ops.b.named("subnets", "test-old")


@pytest.mark.parametrize("what,part,name", [("policy", "pols", "app-web"), ("protect", "pps", "pp-web"), ("plan", "", "rp-web"), ("category", "cats", "AppType: Old"), ("container", "ctrs", "old-ctr")])
def test_every_kind_is_deleted_and_created_again(admin, ops, what, part, name):
    d = admin.get("/api/itops/lists").json()
    if what == "container":
        items = [{"pc": c["pc"], "id": b["id"]} for c in d["clusters"] for b in c["boxes"] if b["name"] == name]
    else:
        rows = d[{"policy": "policies", "protect": "protections", "plan": "plans", "category": "categories"}[what]]
        items = [{"pc": x["pc"], "id": x["ext"] if what == "policy" else x["id"]} for x in rows if x["name"] == name]
    x = go(admin, "delete", what=what, items=items, why="Not used.", typed=name)
    assert x["st"] == "done", [(s["title"], s["note"]) for s in x["steps"]]
    there = lambda: [q["spec"]["name"] for q in ops.a.plans.values()] if what == "plan" else [q.get("name") or f"{q['key']}: {q['value']}" for pc in (ops.a, ops.b) for q in pc.db[part].values()]  # noqa: E731
    assert name not in there()
    r = admin.post(f"/api/itops/changes/{x['id']}/recreate")
    y = admin.get(f"/api/itops/changes/{r.json()['change']}").json()
    assert y["st"] == "done", [(s["title"], s["note"]) for s in y["steps"]]
    assert name in there()


# ---------- the approval, for each environment

def test_the_approval_is_off_at_first_and_set_for_each_environment(admin, ops):
    d = admin.get("/api/itops").json()
    assert d["approve"] == {"Production": False, "Staging": False, "Lab": False, "No environment": False} and d["accName"] == "svc-itf-write" and d["others"] == ["Adam Admin"]
    approval(admin, Production=True)
    assert look(admin, "delete", what="subnet", items=subnet_items(ops, "old-dmz"))["gateIn"] == ["Production"]
    assert look(admin, "delete", what="subnet", items=subnet_items(ops, "test-old"))["gate"] is False
    sql("INSERT INTO subnet (id, name, cidr, lo, hi, gw, vlan, who, groups, person, \"right\", envs, els, ranges) SELECT md5('n'), 'x', '10.71.3.0/24', 0, 0, '', '713', 'all', '[]', person, 'take', '[\"Production\"]', '[]', '[]' FROM (SELECT '' AS person) q")
    assert look(admin, "delete", what="subnet", items=subnet_items(ops, "test-old"))["gateIn"] == ["Production"], "its environments in Network come before its cluster"


def test_one_change_over_two_environments_needs_the_approval_of_one(admin, ops):
    approval(admin, Staging=True)
    ops.b.put("subnets", ops.b.named("subnets", "test-old") | {"name": "old-dmz"})  # old-dmz is now in Production and in Staging
    with itops.db.session() as s:
        prism.run_one(s, s.get(itops.Element, ops.ids["pc-vortirgen"]), "test")
        s.commit()
    items = subnet_items(ops, "old-dmz")
    p = look(admin, "delete", what="subnet", items=items)
    assert p["envs"] == ["Production", "Staging"] and p["gateIn"] == ["Staging"] and all(s["gate"] for s in p["steps"])
    assert look(admin, "delete", what="subnet", items=[x for x in items if x["id"] != u("net blanchefleur 713")])["gate"] is False


def test_turning_the_approval_off_waits_for_another_admin(admin, ops):
    approval(admin, Production=True, Lab=True)
    r = admin.put("/api/itops/settings", json={"acc": ops.ids["write"], "approve": {"Lab": True}})
    assert r.status_code == 200 and r.json()["itops"]["approve"]["Production"] is True, "still on until another admin approves"
    cid = r.json()["change"]
    assert ops.adam.post(f"/api/itops/changes/{cid}/approve", json={}).status_code == 200
    d = admin.get("/api/itops").json()
    assert d["approve"]["Production"] is False and d["approve"]["Lab"] is True
    log = audit()
    assert any(" IT operations settings changed Production, Lab " in a for a in log) and any("Turn the approval off in Production" in a for a in log)


def test_with_one_admin_only_it_cannot_be_turned_on(admin, monkeypatch):
    r = admin.put("/api/itops/settings", json={"acc": "", "approve": {"Production": True}})
    assert r.status_code == 409 and "nobody could approve" in r.json()["error"]


def test_refuse_take_back_and_the_emergency_account(admin, ops):
    approval(admin, Staging=True)
    items = subnet_items(ops, "test-old")
    x = go(admin, "delete", what="subnet", items=items, why="Old tests.")
    url = f"/api/itops/changes/{x['id']}"
    em = _as("emergency")
    assert em.post(f"{url}/approve", json={"typed": "test-old"}).status_code == 403 and em.state()["opsN"] == 0
    assert ops.adam.post(f"{url}/cancel").status_code == 403
    assert "Say why you refuse" in ops.adam.post(f"{url}/refuse", json={"reason": "no"}).json()["error"]
    assert ops.adam.post(f"{url}/refuse", json={"reason": "The audit of January still needs it."}).status_code == 200
    x = admin.get(url).json()
    assert x["st"] == "refused" and x["reason"].startswith("The audit") and not ops.calls
    y = go(admin, "delete", what="subnet", items=items, why="Old tests.")
    assert admin.post(f"/api/itops/changes/{y['id']}/cancel").status_code == 200
    assert ops.adam.post(f"/api/itops/changes/{y['id']}/approve", json={"typed": "test-old"}).status_code == 409
    assert "Say why" in go(admin, "delete", 400, what="subnet", items=items)


def test_the_account_is_chosen_and_tried(admin, ops):
    rows = admin.post("/api/itops/settings/test", json={"acc": ""}).json()["rows"]
    assert [(r["pc"], r["ok"], r["has"]["networking"], r["use"]["networking"]) for r in rows] == [("pc-anna", True, "v4.2", "v4.0"), ("pc-vortirgen", True, "v4.2", "v4.0")]
    ops.refuse.append("/api/microseg/")
    assert "microseg (403)" in admin.post("/api/itops/settings/test", json={"acc": ""}).json()["rows"][0]["said"]
    ops.refuse.clear()
    admin.put("/api/itops/settings", json={"acc": "", "approve": {}})
    assert "Choose the account that writes first" in look(admin, "names", pick=[{"pc": ops.ids["pc-vortirgen"], "id": u("net vortirgen 140"), "new": "mgmt"}])["errors"][0]


def test_a_server_that_stopped_says_at_which_step(admin, ops):
    x = go(admin, "names", pick=[{"pc": ops.ids["pc-vortirgen"], "id": u("net vortirgen 140"), "new": "mgmt"}])
    sql("UPDATE prism_change SET st = 'running', steps = jsonb_set(steps, '{0,state}', '\"run\"') WHERE id = :i", i=x["id"])
    itops.lost({"ref": x["id"], "by": ""})
    x = admin.get(f"/api/itops/changes/{x['id']}").json()
    assert x["st"] == "stopped" and x["steps"][0]["state"] == "failed" and x["canAgain"] is True
    admin.post(f"/api/itops/changes/{x['id']}/again")
    x = admin.get(f"/api/itops/changes/{x['id']}").json()
    assert x["st"] == "done" and x["steps"][0]["state"] == "exists", "IT Factory first looks at what is there"


def test_only_admins(user, admin, ops):
    for m, p in (("GET", "/api/itops"), ("GET", "/api/itops/names"), ("GET", "/api/itops/lists"), ("GET", "/api/itops/vms"), ("POST", "/api/itops/look"), ("POST", "/api/itops/changes")):
        assert user.request(m, p, json={"op": "names"} if m == "POST" else None).status_code == 403, p
    assert user.state()["opsN"] == 0
