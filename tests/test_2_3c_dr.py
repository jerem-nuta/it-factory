"""2.3c: Disaster recovery, against two stand-in Prism Centrals (pc-north at 10.68.40.61, pc-south at 10.68.40.62).

anna (pc-north) runs web-01 and db-01 (AppType: WebShop, carol's) and crm-01 (AppType: CRM, bob's). bertha (pc-south) is the
recovery cluster: it has prod-web-120 and its test subnet, not prod-crm-125. The recovery plan rp-crm exists, with no mapping.
"""

import copy
import itertools

import pytest
from conftest import audit, sql
from itfactory import db, dr, prism, prismnet
from itfactory.core import put_setting
from itfactory.tables import Element, Subnet

N1, N2 = "https://10.68.40.61:9440", "https://10.68.40.62:9440"
VMS = [
    {"n": "web-01", "id": "v-web", "p": "ON", "cpu": 2, "mem": 4 << 30, "ips": ["10.68.120.11"], "o": "carol", "pj": "", "cats": ["AppType: WebShop", "AppTier: web"],
     "nics": [{"name": "prod-web-120", "vlan": "120", "cidr": "10.68.120.0/24", "type": "VLAN", "ips": ["10.68.120.11"]}]},
    {"n": "db-01", "id": "v-db", "p": "ON", "cpu": 4, "mem": 8 << 30, "ips": ["10.68.120.21"], "o": "carol", "pj": "", "cats": ["AppType: WebShop", "AppTier: db"],
     "nics": [{"name": "prod-web-120", "vlan": "120", "cidr": "10.68.120.0/24", "type": "VLAN", "ips": ["10.68.120.21"]}]},
    {"n": "crm-01", "id": "v-crm", "p": "ON", "cpu": 2, "mem": 4 << 30, "ips": ["10.68.125.11"], "o": "bob", "pj": "", "cats": ["AppType: CRM"],
     "nics": [{"name": "prod-crm-125", "vlan": "125", "cidr": "10.68.125.0/24", "type": "VLAN", "ips": ["10.68.125.11"]}]},
    {"n": "pay-01", "id": "v-pay", "p": "ON", "cpu": 2, "mem": 4 << 30, "ips": ["10.68.120.31"], "o": "carol", "pj": "", "cats": [],
     "nics": [{"name": "prod-web-120", "vlan": "120", "cidr": "10.68.120.0/24", "type": "VLAN", "ips": ["10.68.120.31"]}]},
]
PLAN = {"id": "rp-crm-uuid", "name": "rp-crm", "state": "COMPLETE", "primary": 0, "stages": [{"cats": ["AppType: CRM"], "vms": [], "delay": 0}],
        "zones": [{"az": "pc1-uuid", "cls": ["anna-uuid"]}, {"az": "pc2-uuid", "cls": ["bertha-uuid"]}], "maps": []}


class FakePrisms:
    """Two Prism Centrals, by address: categories, VMs with ETags, protection policies, v3 recovery plans, subnets, tasks."""

    def __init__(self):
        self.calls, self.n = [], itertools.count(1)
        self.cats = {N1: {("AppType", "WebShop"): "k-shop", ("AppType", "CRM"): "k-crm", ("AppTier", "web"): "k-web", ("AppTier", "db"): "k-db"},
                     N2: {("AppType", "WebShop"): "k2-shop", ("AppType", "CRM"): "k2-crm"}}
        self.vms = {"v-web": ["k-shop", "k-web"], "v-db": ["k-shop", "k-db"], "v-crm": ["k-crm"], "v-pay": []}
        self.etag = {k: 1 for k in self.vms}
        self.pol = {"categoryIds": ["k-shop"], "name": "pp-gold", "extId": "pp-1"}
        self.plans = {"rp-crm-uuid": {"spec": {"name": "rp-crm", "resources": {
            "stage_list": [{"stage_work": {"recover_entities": {"entity_info_list": [{"categories": {"AppType": "CRM"}}]}}}],
            "parameters": {"primary_location_index": 0, "availability_zone_list": [{"availability_zone_url": "pc1-uuid"}, {"availability_zone_url": "pc2-uuid"}],
                           "network_mapping_list": []}}}, "metadata": {"kind": "recovery_plan", "uuid": "rp-crm-uuid", "spec_version": 3}}}
        self.subnets = []
        self.refuse = set()

    def __call__(self, c, method, url, auth, body=None, headers=None):
        base, _, path = url.partition(":9440")
        base += ":9440"
        if method == "OPTIONS":  # 2.6k: the version of the API is asked here too; this one does not say it
            return 404, {}, {}
        self.calls.append((base, method, path, copy.deepcopy(body)))
        p = path.split("?")[0]
        if p in self.refuse:
            return 403, {"data": {"error": [{"message": "Permission denied"}]}}, {}
        if p == "/api/prism/v4.0/config/categories" and method == "GET":
            q = path.split("$filter=")[1]
            key, value = q.split("key eq '")[1].split("'")[0], q.split("value eq '")[1].split("'")[0]
            ext = self.cats[base].get((key, value))
            return 200, {"data": [{"extId": ext, "key": key, "value": value}] if ext else []}, {}
        if p == "/api/prism/v4.0/config/categories" and method == "POST":
            ext = f"new-{next(self.n)}"
            self.cats[base][(body["key"], body["value"])] = ext
            return 201, {"data": {"extId": ext, "key": body["key"], "value": body["value"]}}, {}
        if p.startswith("/api/vmm/v4.0/ahv/config/vms/"):
            vm = p.split("/")[7]
            if method == "GET":
                return 200, {"data": {"extId": vm, "categories": [{"extId": k} for k in self.vms[vm]]}}, {"ETag": f"e{self.etag[vm]}"}
            assert headers["If-Match"] == f"e{self.etag[vm]}", "the VM is changed with the ETag read just before"
            want = [x["extId"] for x in body["categories"]]
            self.vms[vm] = [k for k in self.vms[vm] if k not in want] if p.endswith("disassociate-categories") else self.vms[vm] + want
            self.etag[vm] += 1
            return 202, {"data": {"extId": f"task-{next(self.n)}"}}, {}
        if p.startswith("/api/prism/v4.0/config/tasks/"):
            return 200, {"data": {"status": "SUCCEEDED", "entitiesAffected": []}}, {}
        if p == "/api/datapolicies/v4.0/config/protection-policies":
            return 200, {"data": [self.pol]}, {}
        if p == "/api/datapolicies/v4.0/config/protection-policies/pp-1":
            if method == "GET":
                return 200, {"data": copy.deepcopy(self.pol)}, {"ETag": "pp-e1"}
            assert headers["If-Match"] == "pp-e1"
            self.pol = body
            return 202, {"data": {"extId": "task-pp"}}, {}
        if p == "/api/nutanix/v3/recovery_plans" and method == "POST":
            uid = f"rp-{next(self.n)}"
            self.plans[uid] = {"spec": body["spec"], "metadata": {"kind": "recovery_plan", "uuid": uid, "spec_version": 0}}
            return 202, {"metadata": {"uuid": uid}, "status": {"execution_context": {"task_uuid": "t3"}}}, {}
        if p.startswith("/api/nutanix/v3/recovery_plans/"):
            uid = p.rsplit("/", 1)[1]
            if method == "GET":
                return 200, copy.deepcopy(self.plans[uid]) | {"api_version": "3.1"}, {}
            assert body["metadata"]["spec_version"] == self.plans[uid]["metadata"]["spec_version"], "written with the spec_version read"
            self.plans[uid] = {"spec": body["spec"], "metadata": body["metadata"] | {"spec_version": body["metadata"]["spec_version"] + 1}}
            return 202, {"status": {"execution_context": {"task_uuid": "t4"}}}, {}
        if p.startswith("/api/nutanix/v3/tasks/"):
            return 200, {"status": "SUCCEEDED"}, {}
        if p == "/api/clustermgmt/v4.0/config/clusters":
            name = path.split("name eq '")[1].split("'")[0]
            return 200, {"data": [{"extId": name + "-uuid", "name": name}]}, {}
        if p == "/api/networking/v4.0/config/subnets" and method == "GET":
            vlan = int(path.split("networkId eq ")[1].split("&")[0])
            return 200, {"data": [x for x in self.subnets if x["networkId"] == vlan]}, {}
        if p == "/api/networking/v4.0/config/subnets" and method == "POST":
            self.subnets.append(body)
            return 202, {"data": {"extId": "task-sub"}}, {}
        raise AssertionError((method, path))


def lab(admin):
    with db.session() as s:
        pc1 = Element(name="pc-north", kind="Prism Central", meta={"region": "Paris · DC1", "ext": "pc1-uuid", "prism": {"url": N1}})
        pc2 = Element(name="pc-south", kind="Prism Central", meta={"region": "Lyon · DC2", "ext": "pc2-uuid", "prism": {"url": N2}})
        s.add_all([pc1, pc2])
        s.flush()
        anna = Element(name="anna", kind="AHV cluster", meta={"pc": pc1.id, "ext": "anna-uuid", "prot": {"ppsAt": "x", "pps": [
            {"name": "pp-gold", "cats": ["AppType: WebShop", "AppType: CRM"], "rpo": 3600, "to": ["bertha"]}]}})
        bertha = Element(name="bertha", kind="AHV cluster", meta={"pc": pc2.id, "ext": "bertha-uuid"})
        s.add_all([anna, bertha])
        s.flush()
        put_setting(s, prism.vms_key(anna), {"at": "x", "vms": copy.deepcopy(VMS)})
        put_setting(s, prism.nets_key(pc1), {"at": "x", "nets": [{"id": "n1-120", "name": "prod-web-120", "vlan": "120", "cidr": "10.68.120.0/24", "gw": "10.68.120.1", "cluster": "anna-uuid"},
                                                               {"id": "n1-125", "name": "prod-crm-125", "vlan": "125", "cidr": "10.68.125.0/24", "gw": "10.68.125.1", "cluster": "anna-uuid",
                                                                "pool": [["10.68.125.50", "10.68.125.99"]]}]})
        put_setting(s, prism.nets_key(pc2), {"at": "x", "nets": [{"id": "n2-120", "name": "prod-web-120", "vlan": "120", "cidr": "10.68.120.0/24", "gw": "10.68.120.1", "cluster": "bertha-uuid"},
                                                               {"id": "n2-3120", "name": "test-prod-web-120", "vlan": "3120", "cidr": "10.68.120.0/24", "gw": "", "cluster": "bertha-uuid"}]})
        put_setting(s, prism.pc_key("plans", pc1), {"at": "x", "plans": [copy.deepcopy(PLAN)]})
        put_setting(s, prism.pc_key("plans", pc2), {"at": "x", "plans": [copy.deepcopy(PLAN)]})  # the copy on the other Prism Central: shown once
        for name, cidr, vlan in (("prod-web-120", "10.68.120.0/24", "120"), ("prod-crm-125", "10.68.125.0/24", "125")):
            s.add(Subnet(name=name, cidr=cidr, vlan=vlan, gw=cidr.replace("0/24", "1"), lo=0, hi=0))
        s.commit()
        ids = {x.name: x.id for x in (pc1, pc2, anna, bertha)}
    acc = admin.post("/api/accounts", json={"name": "itf-dr", "desc": "Disaster recovery", "passwords": {"": "Dr-Passw0rd-9"}}).json()["id"]
    return ids | {"acc": acc}


def approval(*envs):
    """2.5c: another admin approves in these environments (IT operations, Settings); adam is the other admin."""
    from conftest import Browser
    adam = Browser()
    adam.login("adam")
    with db.session() as s:
        put_setting(s, "itops", {"acc": "", "approve": dict.fromkeys(envs, True)})
        s.commit()
    return adam


@pytest.fixture
def prisms(admin, monkeypatch):
    monkeypatch.setattr(dr, "INLINE", True)
    monkeypatch.setattr(prismnet, "sleep", lambda s: None)
    fake = FakePrisms()
    monkeypatch.setattr(prismnet, "_http", fake)
    ids = lab(admin)
    assert admin.put("/api/dr/settings", json={"acc": ids["acc"], "testBase": 3000}).status_code == 200
    return fake, ids


def test_the_plans_and_their_network_mappings(admin, prisms):
    fake, ids = prisms
    d = admin.get("/api/dr").json()
    ov = d["overview"]
    assert ov["pairs"] == [{"from": "pc-north", "to": "pc-south", "plans": ["rp-crm"]}]
    assert (ov["inPlan"], ov["noPlan"], ov["bare"]) == (1, 2, 1) and ov["noPlanApps"] == ["WebShop"]
    plan = ov["plans"][0]  # read on both Prism Centrals, shown once
    assert len(ov["plans"]) == 1 and (plan["from"], plan["to"], plan["toCls"], plan["vms"]) == ("pc-north", "pc-south", ["bertha"], 1)
    m = plan["maps"][0]
    assert (m["name"], m["how"], m["state"], m["test"], m["testVlan"], m["testOk"]) == ("prod-crm-125", "missing", "missing", "test-prod-crm-125", 3125, False)
    assert "prod-crm-125 does not exist on bertha" in ov["needs"][0]["why"]
    assert [x["what"] for x in plan["fix"]] == ["Create the subnet", "Create the test subnet", "Change the network mappings"]
    pairs = {x["name"]: x for x in d["pairs"]}
    assert pairs["prod-crm-125"]["how"] == "missing"


def test_an_admin_looks_then_writes_what_is_missing(admin, prisms):
    fake, ids = prisms
    look = admin.post("/api/dr/fix", json={"pc": ids["pc-north"], "plan": "rp-crm-uuid"}).json()
    assert len(look["steps"]) == 3 and not fake.calls  # looking sends nothing
    r = admin.post("/api/dr/fix", json={"pc": ids["pc-north"], "plan": "rp-crm-uuid", "write": True})
    assert r.status_code == 200, r.text
    req = next(x for x in r.json()["dr"]["mine"]["requests"] if x["kind"] == "fix")
    assert req["st"] == "written" and [s["state"] for s in req["steps"]] == ["done", "done", "done"]
    assert [(x["networkId"], x["name"], (x.get("ipConfig") or [{}])[0].get("ipv4", {}).get("defaultGatewayIp")) for x in fake.subnets] == [
        (125, "prod-crm-125", {"value": "10.68.125.1"}), (3125, "test-prod-crm-125", None)]
    maps = fake.plans["rp-crm-uuid"]["spec"]["resources"]["parameters"]["network_mapping_list"]
    assert maps == [{"availability_zone_network_mapping_list": [
        {"availability_zone_url": "pc1-uuid", "recovery_network": {"name": "prod-crm-125"}, "test_network": {"name": "prod-crm-125"}},
        {"availability_zone_url": "pc2-uuid", "recovery_network": {"name": "prod-crm-125"}, "test_network": {"name": "test-prod-crm-125"}}]}]
    assert all(base == N2 for base, m, p, b in fake.calls if "subnets" in p and m == "POST") and all(base == N1 for base, m, p, b in fake.calls if "recovery_plans" in p)
    log = audit()
    assert any(" Recovery plan fixed " in x for x in log) and sum(" Recovery plan step written " in x for x in log) == 3 and any(" Recovery plan written " in x for x in log)
    assert not any("Dr-Passw0rd-9" in x for x in log)


def test_a_user_asks_another_admin_approves_and_it_is_written(admin, carol, prisms):
    fake, ids = prisms
    body = {"kind": "new", "plan": "rp-shop", "pc": ids["pc-north"], "toPc": ids["pc-south"], "toCls": [ids["bertha"]],
            "cat": {"key": "AppType", "value": "WebShop"}, "vms": [{"cl": ids["anna"], "id": "v-web"}, {"cl": ids["anna"], "id": "v-db"}], "order": "tier",
            "tests": True, "policy": "", "why": "The web shop sells 40% of the year in December: it must start on the other site."}
    bad = carol.post("/api/dr/requests", json=body | {"vms": [{"cl": ids["anna"], "id": "v-crm"}]})
    assert bad.status_code == 403 and "crm-01 is not yours" in bad.json()["error"]
    assert "Say why" in carol.post("/api/dr/requests", json=body | {"why": "need"}).json()["error"]
    assert "another Prism Central" in carol.post("/api/dr/requests", json=body | {"toPc": ids["pc-north"]}).json()["error"]
    assert "exists already" in carol.post("/api/dr/requests", json=body | {"plan": "rp-crm"}).json()["error"]
    r = carol.post("/api/dr/requests", json=body)
    assert r.status_code == 200, r.text
    rid = r.json()["request"]
    req = next(x for x in r.json()["dr"]["mine"]["requests"] if x["id"] == rid)
    # the subnet and its test subnet are there; since 2.5a, each stage gets a category of its own: AppType: WebShop stays for the security policies
    assert req["st"] == "wait" and [s["what"] for s in req["steps"]] == ["Create the category of each stage", "Give each VM its stage", "Create the recovery plan"]
    assert "RecoveryPlan: rp-shop db, then RecoveryPlan: rp-shop web, 2 stages" in req["steps"][2]["detail"]
    assert "admin" not in r.json()["dr"] or r.json()["dr"]["admin"] is False
    assert not fake.calls  # nothing written before the approval
    r = admin.post(f"/api/dr/requests/{rid}/approve")
    assert r.status_code == 200, r.text
    req = next(x for x in r.json()["dr"]["mine"]["requests"] if x["id"] == rid)
    assert req["st"] == "written"
    new = next(v for k, v in fake.plans.items() if v["spec"]["name"] == "rp-shop")["spec"]["resources"]
    assert [x["stage_work"]["recover_entities"]["entity_info_list"] for x in new["stage_list"]] == [
        [{"categories": {"RecoveryPlan": "rp-shop db"}}], [{"categories": {"RecoveryPlan": "rp-shop web"}}]]  # db first, web last, never two categories in one stage
    assert new["parameters"]["availability_zone_list"] == [{"availability_zone_url": "pc1-uuid", "cluster_reference_list": [{"kind": "cluster", "uuid": "anna-uuid"}]},
                                                           {"availability_zone_url": "pc2-uuid", "cluster_reference_list": [{"kind": "cluster", "uuid": "bertha-uuid"}]}]
    assert new["parameters"]["network_mapping_list"][0]["availability_zone_network_mapping_list"][1] == {
        "availability_zone_url": "pc2-uuid", "recovery_network": {"name": "prod-web-120"}, "test_network": {"name": "test-prod-web-120"}}
    assert any(" Recovery plan approved rp-shop" in x or "Recovery plan approved DR-" in x for x in audit())


def test_an_admin_never_approves_their_own_request_where_another_admin_does(admin, prisms):
    fake, ids = prisms
    approval("No environment")  # 2.5c: an option of each environment, as in IT operations (test_2_5c_dr_option.py)
    body = {"kind": "new", "plan": "rp-pay", "pc": ids["pc-north"], "toPc": ids["pc-south"], "toCls": [ids["bertha"]], "cat": {"key": "AppType", "value": "Payroll", "new": True},
            "vms": [{"cl": ids["anna"], "id": "v-pay"}], "order": "tier", "tests": True, "policy": "pp-gold", "why": "Payroll must run on the 25th, whatever happens."}
    r = admin.post("/api/dr/requests", json=body)
    assert r.status_code == 200, r.text
    rid = r.json()["request"]
    req = next(x for x in r.json()["dr"]["mine"]["requests"] if x["id"] == rid)
    assert [s["what"] for s in req["steps"]] == ["Create the category value", "Add the category to the VMs", "Protect the VMs", "Create the recovery plan"]
    r = admin.post(f"/api/dr/requests/{rid}/approve")
    assert r.status_code == 403 and "Another admin" in r.json()["error"] and not fake.calls


def test_a_new_category_is_made_on_both_prism_centrals_then_protected(admin, prisms, monkeypatch):
    fake, ids = prisms
    body = {"kind": "new", "plan": "rp-pay", "pc": ids["pc-north"], "toPc": ids["pc-south"], "toCls": [ids["bertha"]], "cat": {"key": "AppType", "value": "Payroll", "new": True},
            "vms": [{"cl": ids["anna"], "id": "v-pay"}], "order": "tier", "tests": True, "policy": "pp-gold", "why": "Payroll must run on the 25th, whatever happens."}
    adam = approval("No environment")
    rid = admin.post("/api/dr/requests", json=body).json()["request"]
    r = adam.post(f"/api/dr/requests/{rid}/approve")
    assert r.status_code == 200, r.text
    req = next(x for x in r.json()["dr"]["mine"]["requests"] if x["id"] == rid)
    assert req["st"] == "written", req["steps"]
    assert ("AppType", "Payroll") in fake.cats[N1] and ("AppType", "Payroll") in fake.cats[N2]
    pay = fake.cats[N1][("AppType", "Payroll")]
    assert fake.vms["v-pay"] == [pay] and fake.etag["v-pay"] == 2
    assert fake.pol["categoryIds"] == ["k-shop", pay] and "links" not in fake.pol


def test_a_refused_step_stops_and_can_be_written_again(admin, carol, prisms):
    fake, ids = prisms
    fake.refuse.add("/api/nutanix/v3/recovery_plans")
    body = {"kind": "new", "plan": "rp-pay", "pc": ids["pc-north"], "toPc": ids["pc-south"], "toCls": [ids["bertha"]], "cat": {"key": "AppType", "value": "Payroll", "new": True},
            "vms": [{"cl": ids["anna"], "id": "v-pay"}], "order": "all", "tests": False, "policy": "", "why": "Payroll must run on the 25th, whatever happens."}
    rid = carol.post("/api/dr/requests", json=body).json()["request"]  # pay-01 is carol's
    r = admin.post(f"/api/dr/requests/{rid}/approve")
    req = next(x for x in r.json()["dr"]["mine"]["requests"] if x["id"] == rid)
    assert req["st"] == "failed" and [s["state"] for s in req["steps"]] == ["done", "done", "failed"]
    assert "may not do it" in req["steps"][2]["note"]
    fake.refuse.clear()
    r = admin.post(f"/api/dr/requests/{rid}/again")
    req = next(x for x in r.json()["dr"]["mine"]["requests"] if x["id"] == rid)
    assert req["st"] == "written" and [s["state"] for s in req["steps"]] == ["done", "done", "done"]
    assert sum(1 for b, m, p, x in fake.calls if p == "/api/prism/v4.0/config/categories" and m == "POST") == 2  # once on each: not again


def test_the_owner_takes_a_vm_out_and_it_keeps_its_categories(admin, user, carol, prisms):
    fake, ids = prisms
    # bob owns crm-01, in rp-crm by AppType: CRM: the plan first gets its own category, put on its other VMs (none here)
    assert "Only the owner" in carol.post("/api/dr/out", json={"ref": f"v:{ids['anna']}:v-crm", "reason": "Not needed after the move"}).json()["error"]
    assert "Say why" in user.post("/api/dr/out", json={"ref": f"v:{ids['anna']}:v-crm", "reason": "no"}).json()["error"]
    r = user.post("/api/dr/out", json={"ref": f"v:{ids['anna']}:v-crm", "reason": "Not needed after the move to SaaS"})
    assert r.status_code == 200, r.text
    req = next(x for x in r.json()["dr"]["mine"]["requests"] if x["kind"] == "out")
    assert req["st"] == "written" and [s["what"] for s in req["steps"]] == ["Create the category value", "Change the recovery plan"]
    assert fake.vms["v-crm"] == ["k-crm"]  # its AppType stays: its security policy and its copies do not change
    stages = fake.plans["rp-crm-uuid"]["spec"]["resources"]["stage_list"]
    assert stages[0]["stage_work"]["recover_entities"]["entity_info_list"] == [{"categories": {"RecoveryPlan": "rp-crm"}}]
    assert any(" VM taken out of its recovery plan " in x and "Not needed after the move to SaaS" in x for x in audit())


def test_the_owner_takes_out_a_vm_of_a_plan_with_its_own_category(admin, user, prisms):
    fake, ids = prisms
    with db.session() as s:
        anna = s.get(Element, ids["anna"])
        from itfactory.core import get_setting
        kept = get_setting(s, prism.vms_key(anna))
        for v in kept["vms"]:
            if v["n"] == "crm-01":
                v["cats"] = ["AppType: CRM", "RecoveryPlan: rp-crm"]
        put_setting(s, prism.vms_key(anna), kept)
        for pid in (ids["pc-north"], ids["pc-south"]):
            plans = get_setting(s, prism.pc_key("plans", pid))
            plans["plans"][0]["stages"][0]["cats"] = ["RecoveryPlan: rp-crm"]
            put_setting(s, prism.pc_key("plans", pid), plans)
        s.commit()
    fake.cats[N1][("RecoveryPlan", "rp-crm")] = "k-rp"
    fake.vms["v-crm"] = ["k-crm", "k-rp"]
    r = user.post("/api/dr/out", json={"ref": f"v:{ids['anna']}:v-crm", "reason": "Not needed after the move to SaaS"})
    req = next(x for x in r.json()["dr"]["mine"]["requests"] if x["kind"] == "out")
    assert req["st"] == "written" and [s["what"] for s in req["steps"]] == ["Take the VM out"]
    assert fake.vms["v-crm"] == ["k-crm"]


def test_my_applications_and_who_sees_what(admin, user, carol, prisms):
    fake, ids = prisms
    d = carol.get("/api/dr").json()
    assert d["admin"] is False and "overview" not in d and "pairs" not in d
    apps = {a["app"]: [v["n"] for v in a["vms"]] for a in d["mine"]["apps"]}
    assert apps == {"WebShop": ["db-01", "web-01"], "No AppType": ["pay-01"]}
    web = next(v for a in d["mine"]["apps"] for v in a["vms"] if v["n"] == "web-01")
    assert web["protected"] is True and web["plan"] is None
    bob = {a["app"]: a["vms"] for a in user.get("/api/dr").json()["mine"]["apps"]}
    assert bob["CRM"][0]["plan"] == {"name": "rp-crm", "stage": 1, "by": "AppType: CRM"}
    assert carol.post("/api/dr/fix", json={"pc": ids["pc-north"], "plan": "rp-crm-uuid"}).status_code == 403
    assert carol.put("/api/dr/settings", json={"acc": ""}).status_code == 403


def test_a_subnet_paired_by_an_admin_recovers_there(admin, prisms):
    fake, ids = prisms
    sid = next(r[0] for r in sql("SELECT id FROM subnet WHERE name = 'prod-crm-125'"))
    with db.session() as s:
        from itfactory.core import get_setting
        nets = get_setting(s, prism.nets_key(ids["pc-south"]))
        nets["nets"].append({"name": "dr-crm-225", "vlan": "225", "cidr": "10.70.125.0/24", "gw": "10.70.125.1", "cluster": "bertha-uuid"})
        put_setting(s, prism.nets_key(ids["pc-south"]), nets)
        s.commit()
    r = admin.put(f"/api/dr/pairs/{sid}", json={"to": "dr-crm-225", "test": ""})
    assert r.status_code == 200
    m = r.json()["dr"]["overview"]["plans"][0]["maps"][0]
    assert (m["how"], m["rec"], m["state"]) == ("paired", "dr-crm-225", "prism")
    assert any(" Subnet pair changed prod-crm-125 recovers to dr-crm-225" in x for x in audit())
