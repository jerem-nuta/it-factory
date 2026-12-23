"""2.5d, IT operations: what nothing uses (Clean up), the Delete of Subnets and VLANs, and the names that must stay.

On the two stand-in Prism Centrals of tests/fakepc.py. Jerem, 18 December: 19:32 (a subnet), 19:43 (what is inactive), 19:51 (NKP uses the names
of the subnets)."""

import copy

import fakepc
import pytest
from conftest import _as, audit, sql
from itfactory import db, itops, k8sinv
from itfactory.core import put_setting
from itfactory.tables import SecSource

u = fakepc.u


@pytest.fixture
def w(monkeypatch):
    monkeypatch.setattr(itops, "INLINE", True)
    return fakepc.Prisms().install(monkeypatch)


@pytest.fixture
def lab(w, admin):
    ids = fakepc.lab(admin)
    assert admin.put("/api/itops/settings", json={"acc": ids["write"], "approve": {}}).status_code == 200
    return ids


def look(b, **body):
    r = b.post("/api/itops/look", json={"op": "clean", **body})
    assert r.status_code == 200, r.text
    return r.json()


def go(b, **body):
    r = b.post("/api/itops/changes", json={"op": "clean", "why": "Not used any more.", **body})
    assert r.status_code == 200, r.text
    return b.get("/api/itops/changes/" + r.json()["change"]).json()


def there(w, pc, part, name):
    return any(x.get("name") == name for x in w.pcs[pc].db[part].values())


def unused(b):
    return b.get("/api/itops/unused").json()


def reads(admin, ids):
    for n in ("pc-anna", "pc-vortirgen"):
        assert admin.post(f"/api/components/{ids[n]}/prism/read").json()["ok"]


def test_what_nothing_uses_on_the_two_prism_centrals(lab, admin, user, w):
    got = unused(admin)
    rows = {(r["what"], r["name"], r["on"]): r for r in got["rows"]}
    assert rows[("subnet", "old-dmz", "anna")]["why"] == "No VM has a card on it" and ("subnet", "old-dmz", "vortirgen") in rows
    # the same VLAN has VMs elsewhere: it is said, the admin decides
    assert rows[("subnet", "payroll", "vortirgen")]["why"] == "No VM has a card on it there (the same VLAN has 4 VMs on anna)"
    assert ("subnet", "payroll", "anna") not in rows and ("subnet", "prod-web", "anna") not in rows
    assert ("container", "old-ctr", "blanchefleur") in rows and ("container", "prod-ctr", "anna") not in rows
    assert not [k for k in rows if k[1] == "SelfServiceContainer" or k[1].startswith(("msp-", "objects"))]  # 2.6d: made for Objects
    # pp-web and rp-web are used; the Monitor policy on Unclassified is the product's own
    assert not [k for k in rows if k[1] in ("pp-web", "pp-kafka", "rp-web", "unclassified-monitor", "app-crm", "app-web")]
    cats = {r["name"] for r in got["rows"] if r["what"] == "category"}
    assert "AppType: Old" in cats and "AppType: CRM" not in cats and "ProtectionPolicy: pp-web" not in cats  # used on the other Prism Central: kept on both
    assert got["n"]["subnet"] == len([k for k in rows if k[0] == "subnet"]) and user.get("/api/itops/unused").status_code == 403


def test_a_saved_policy_a_policy_and_a_plan_with_no_vm_are_listed(lab, admin, w):
    a = w.pcs[fakepc.P1]
    pol = copy.deepcopy(a.named("pols", "app-crm"))
    a.put("pols", pol | {"extId": u("app-saved"), "name": "app-saved", "state": "SAVE"})
    old = a.cat("AppType: Old")
    pol["rules"] = [copy.deepcopy(pol["rules"][0])]
    pol["rules"][0]["spec"]["securedGroupCategoryReferences"] = [old]
    a.put("pols", pol | {"extId": u("app-old"), "name": "app-old", "state": "ENFORCE"})
    pp = copy.deepcopy(a.named("pps", "pp-web"))
    a.put("pps", pp | {"extId": u("pp-old"), "name": "pp-old", "categoryIds": [old]})
    plan = copy.deepcopy(a.plans[u("rp-web")])
    plan["spec"]["name"], plan["metadata"]["uuid"] = "rp-old", u("rp-old")
    plan["spec"]["resources"]["stage_list"] = [{"stage_work": {"recover_entities": {"entity_info_list": [{"categories": {"AppType": "Old"}}]}}, "delay_time_secs": 0}]
    a.plans[u("rp-old")] = plan
    reads(admin, lab)
    rows = {(r["what"], r["name"]): r["why"] for r in unused(admin)["rows"]}
    assert rows[("policy", "app-saved")].startswith("Only saved") and rows[("policy", "app-old")] == "It secures no VM"
    assert rows[("protect", "pp-old")] == "It covers no VM" and rows[("plan", "rp-old")] == "It starts no VM"
    assert ("category", "AppType: Old") not in rows  # three of them use it
    # the four in one change: the names of the things, and the words to type
    items = [{"what": r["what"], "pc": r["pc"], "id": r["id"]} for r in unused(admin)["rows"] if r["name"] in ("app-saved", "app-old", "pp-old", "rp-old")]
    p = look(admin, items=items)
    assert (p["typed"], len(p["steps"]), p["errors"], p["title"]) == ("delete 4", 4, [], "Delete 4 things")
    assert p["info"]["many"] is True and not any("Enforce" in t for _k, t in p["checks"])  # app-old is in Enforce and secures no VM: it cuts nothing
    x = go(admin, items=items, typed="delete 4")
    assert x["st"] == "done" and [s["state"] for s in x["steps"]] == ["done"] * 4
    assert not there(w, fakepc.P1, "pols", "app-old") and u("rp-old") not in a.plans
    assert ("category", "AppType: Old") in {(r["what"], r["name"]) for r in unused(admin)["rows"]}  # now nothing uses it
    # and back, with their settings
    r = admin.post(f"/api/itops/changes/{x['id']}/recreate")
    assert r.status_code == 200, r.text
    assert there(w, fakepc.P1, "pols", "app-old") and there(w, fakepc.P1, "pps", "pp-old")


def test_where_the_copies_arrive_is_used(lab, admin, w):
    """A container that holds no VM on the site that receives the copies, with the name the copies look for."""
    b = w.pcs[fakepc.P2]
    ext = u("ctr vortirgen prod-ctr")
    b.put("ctrs", {"extId": ext, "containerExtId": ext, "name": "prod-ctr", "clusterExtId": u("vortirgen"), "isInternal": False, "maxCapacityBytes": 1 << 40})
    reads(admin, lab)
    assert ("prod-ctr", "vortirgen") not in {(r["name"], r["on"]) for r in unused(admin)["rows"] if r["what"] == "container"}  # pp-web copies web-01 from prod-ctr of anna


def test_what_is_used_now_is_left_out_and_the_others_go_on(lab, admin, w):
    """A VM got a card on one of them since the reading: it stays, with its reason, and the others are deleted."""
    a = w.pcs[fakepc.P1]
    rows = {(r["name"], r["on"]): r for r in unused(admin)["rows"] if r["what"] == "subnet"}
    items = [{"what": "subnet", "pc": rows[k]["pc"], "id": rows[k]["id"]} for k in (("old-dmz", "anna"), ("old-dmz", "vortirgen"), ("test-old", "blanchefleur"))]
    vm = copy.deepcopy(a.named("vms", "web-01"))
    vm["nics"][0]["networkInfo"]["subnet"]["extId"] = items[0]["id"]
    a.put("vms", vm | {"extId": u("vm late"), "name": "late"})
    p = look(admin, items=items)
    assert p["errors"] == [] and len(p["steps"]) == 2 and any("Left out, the subnet old-dmz on anna: On anna, 1 VM card is on old-dmz" in t for _k, t in p["checks"]), p["checks"]
    # alone, it is refused: that is the reason
    assert look(admin, items=items[:1])["errors"] and look(admin, items=items[:1])["steps"] == []
    # one that Prism Central refuses while the change runs does not stop the others
    w.fail["DELETE /networking/config/subnets/" + items[1]["id"]] = "The subnet is being used by a task"
    x = go(admin, items=items[1:], typed="delete 2")
    assert x["st"] == "done" and [s["state"] for s in x["steps"]] == ["later", "done"] and "used by a task" in x["steps"][0]["note"]
    assert not there(w, fakepc.P2, "subnets", "test-old")


def test_the_approval_of_the_environment_counts_here_too(lab, admin, w):
    adam = _as("adam")
    assert admin.put("/api/itops/settings", json={"acc": lab["write"], "approve": {"Staging": True}}).status_code == 200
    rows = {(r["name"], r["on"]): r for r in unused(admin)["rows"] if r["what"] == "subnet"}
    assert rows[("test-old", "blanchefleur")]["gate"] is True and rows[("old-dmz", "anna")]["gate"] is False
    items = [{"what": "subnet", "pc": rows[k]["pc"], "id": rows[k]["id"]} for k in (("test-old", "blanchefleur"), ("old-dmz", "anna"))]
    x = go(admin, items=items)
    assert x["waits"] and x["typed"] == "delete 2" and there(w, fakepc.P1, "subnets", "old-dmz")  # one approval covers the change
    assert adam.post(f"/api/itops/changes/{x['id']}/approve", json={"typed": "old-dmz"}).status_code == 400
    assert adam.post(f"/api/itops/changes/{x['id']}/approve", json={"typed": "delete 2"}).status_code == 200
    assert not there(w, fakepc.P1, "subnets", "old-dmz") and not there(w, fakepc.P2, "subnets", "test-old")


# ---------- the Delete of Subnets and VLANs

@pytest.fixture
def nets(lab, admin):
    """Two subnets of Network: one that VMs use, one that nothing uses."""
    out = {}
    for name, cidr, vlan in (("web", "10.68.41.0/24", "141"), ("dmz-old", "10.71.2.0/24", "712")):
        r = admin.post("/api/subnets", json={"name": name, "cidr": cidr, "gw": "", "vlan": vlan, "who": "all", "groups": [], "user": "", "right": "take", "envs": [], "els": [], "ranges": []})
        assert r.status_code == 200, r.text
        out[name] = sql("select id from subnet where name = :n", n=name)[0][0]
    return lab | out


def test_where_a_subnet_is_and_who_uses_it(nets, admin, user):
    got = {r["name"]: r for r in admin.get(f"/api/itops/places?ids={nets['web']},{nets['dmz-old']}").json()["rows"]}
    web = got["web"]
    assert [(p["pcName"], p["clName"], p["name"], len(p["vms"])) for p in web["places"]] == [("pc-anna", "anna", "prod-web", 4), ("pc-vortirgen", "blanchefleur", "Prod_Web", 1), ("pc-vortirgen", "vortirgen", "VLAN141", 5)]
    assert web["places"][0]["why"] == "4 VMs use it" and web["nVms"] == 10 and "web-01" in web["vms"]
    assert [(p["clName"], p["why"]) for p in got["dmz-old"]["places"]] == [("anna", ""), ("vortirgen", "")] and got["dmz-old"]["nVms"] == 0
    assert user.get(f"/api/itops/places?ids={nets['web']}").status_code == 403 and admin.get("/api/itops/places?ids=nothing").status_code == 404


def test_a_subnet_goes_from_prism_central_then_from_it_factory_and_comes_back(nets, admin, w):
    assert admin.put(f"/api/subnets/{nets['dmz-old']}/ips", json={"ip": "10.71.2.9", "host": "fw-old", "fqdn": "", "fn": "Firewall"}).status_code == 200
    places = admin.get(f"/api/itops/places?ids={nets['dmz-old']}").json()["rows"][0]["places"]
    items = [{"what": "subnet", "pc": p["pc"], "id": p["id"]} for p in places]
    p = look(admin, items=items, net=[nets["dmz-old"]])
    assert [s["title"] for s in p["steps"]] == ["Delete old-dmz on anna", "Delete old-dmz on vortirgen", "Delete dmz-old in IT Factory"] and p["errors"] == []
    assert any("1 address taken in dmz-old goes with it" in t for _k, t in p["checks"])
    x = go(admin, items=items, net=[nets["dmz-old"]], typed=p["typed"])
    assert x["st"] == "done", x
    assert sql("select count(*) from subnet where name = 'dmz-old'") == [(0,)] and not there(w, fakepc.P1, "subnets", "old-dmz")
    log = audit()
    assert any(" Subnet deleted CHG-0001, step 3: Delete dmz-old in IT Factory" in a for a in log) and sum(" Prism Central step written " in a for a in log) == 2
    r = admin.post(f"/api/itops/changes/{x['id']}/recreate")
    assert r.status_code == 200, r.text
    assert sql("select host from ip_address where ip = '10.71.2.9'") == [("fw-old",)] and there(w, fakepc.P1, "subnets", "old-dmz")


def test_network_follows_what_is_written(lab, admin, w):
    """A subnet deleted on one cluster only, and one renamed: Network says where it is and how it is named there, without a reading to add it."""
    rows = [r["key"] for r in admin.get("/api/prism-subnets").json()["rows"] if r["state"] in ("new", "vlan")]
    assert admin.post("/api/prism-subnets/add", json={"keys": rows}).status_code == 200
    more = [r["key"] for r in admin.get("/api/prism-subnets").json()["rows"] if r["state"] in ("alias", "vlan", "same")]
    admin.post("/api/prism-subnets/add", json={"keys": more})
    one = lambda cidr: next(x for x in admin.state()["subnets"] if x["cidr"] == cidr)  # noqa: E731
    old = one("10.71.2.0/24")
    assert {a["clname"] for a in old["aliases"]} == {"anna"} and set(old["els"]) == {lab["anna"], lab["vortirgen"]}  # the same name on the other: no second line
    assert go(admin, items=[{"what": "subnet", "pc": lab["pc-anna"], "id": u("net anna 712")}], typed="old-dmz")["st"] == "done"
    now = one("10.71.2.0/24")
    assert now["aliases"] == [] and now["els"] == [lab["vortirgen"]] and not [r for r in now["ranges"] if r.get("el") == lab["anna"]]
    web = one("10.68.41.0/24")
    assert ("VLAN141", "vortirgen") in {(a["name"], a["clname"]) for a in web["aliases"]}
    r = admin.post("/api/itops/changes", json={"op": "names", "pick": [{"pc": lab["pc-vortirgen"], "id": u("net vortirgen 141"), "new": "prod-web"}]})
    assert r.status_code == 200, r.text
    got = {(a["name"], a["clname"]) for a in one("10.68.41.0/24")["aliases"]}
    assert ("prod-web", "vortirgen") in got and ("VLAN141", "vortirgen") not in got and one("10.68.41.0/24")["els"] == web["els"]


def test_a_subnet_that_vms_use_is_refused(nets, admin):
    """ "it add a forbidden because some vms are still used it": in Prism Central always; in IT Factory unless the admin says so."""
    p = look(admin, net=[nets["web"]])
    assert "10 VMs use web: " in p["errors"][0] and "Take it off the list anyway" in p["errors"][0]
    assert admin.post("/api/itops/changes", json={"op": "clean", "net": [nets["web"]], "typed": "web"}).status_code == 409
    p = look(admin, net=[nets["web"]], anyway=True)
    assert p["errors"] == [] and any("10 VMs keep running on web" in t for _k, t in p["checks"]) and any("stays on anna, blanchefleur and vortirgen. A reading" in t for _k, t in p["checks"])
    assert go(admin, net=[nets["web"]], anyway=True, typed="web")["st"] == "done" and sql("select count(*) from subnet where name = 'web'") == [(0,)]
    place = {"what": "subnet", "pc": nets["pc-anna"], "id": u("net anna 141")}
    assert "4 VM cards are on prod-web" in look(admin, items=[place])["errors"][0]


def test_without_the_account_that_writes_it_factory_still_deletes_its_own(w, admin):
    ids = fakepc.lab(admin)
    r = admin.post("/api/subnets", json={"name": "lone", "cidr": "10.99.0.0/24", "gw": "", "vlan": "", "who": "all", "groups": [], "user": "", "right": "take", "envs": [], "els": [], "ranges": []})
    assert r.status_code == 200
    i = sql("select id from subnet where name = 'lone'")[0][0]
    assert admin.get(f"/api/itops/places?ids={i}").json()["acc"] is False and ids
    assert go(admin, net=[i], typed="lone")["st"] == "done" and sql("select count(*) from subnet where name = 'lone'") == [(0,)]


# ---------- the names that must stay (19:51)

def node(w, pc, cl, name, vlan, k8s, box="prod-ctr", key="KubernetesClusterName"):
    """A VM that the Nutanix provider of Cluster API made: it has the category of its cluster."""
    p = w.pcs[pc]
    k, v = (key, k8s) if key == "KubernetesClusterName" else (key + k8s, "owned")
    p.put("cats", {"extId": u(f"{p.name} {k}: {v}"), "key": k, "value": v, "type": "USER"})
    p.put("vms", {"extId": u("vm " + name), "name": name, "cluster": {"extId": u(cl)}, "powerState": "ON", "numSockets": 1, "memorySizeBytes": 1 << 30, "categories": [{"extId": u(f"{p.name} {k}: {v}")}],
                  "nics": [{"networkInfo": {"subnet": {"extId": u(f"net {cl} {vlan}")}}}], "disks": [{"diskAddress": {"busType": "SCSI", "index": 0}, "backingInfo": {"diskSizeBytes": 1 << 30,
                                                                                                                                       "storageContainer": {"extId": u(f"ctr {cl} {box}")}}}]})


def names(b):
    return {r["vlan"]: r for r in b.get("/api/itops/names").json()["subnets"]}


def test_a_subnet_where_nkp_has_nodes_keeps_its_name(lab, admin, w):
    """NKP finds a subnet by its name: that name is the one to keep, and the other clusters take it."""
    for n in range(3):
        node(w, fakepc.P2, "vortirgen", f"nkp-prod-{n}", 141, "nkp-prod", "default-container-90210")
    reads(admin, lab)
    r = names(admin)["141"]
    assert (r["keep"], r["only"], r["stuck"], r["differs"]) == ("VLAN141", "VLAN141", "", True)
    assert r["cells"][lab["vortirgen"]][0]["by"] == ["3 nodes of the Kubernetes cluster nkp-prod"]
    pick = {"pc": lab["pc-vortirgen"], "id": u("net vortirgen 141"), "new": "prod-web"}
    p = admin.post("/api/itops/look", json={"op": "names", "pick": [pick]}).json()
    assert "VLAN141 stays on vortirgen: Kubernetes finds it by its name (3 nodes of the Kubernetes cluster nkp-prod)" in p["errors"][0]
    assert admin.post("/api/itops/changes", json={"op": "names", "pick": [pick]}).status_code == 409
    # the other way is right: anna takes the name that NKP knows
    p = admin.post("/api/itops/look", json={"op": "names", "pick": [{"pc": lab["pc-anna"], "id": u("net anna 141"), "new": "VLAN141"}]}).json()
    assert p["errors"] == [] and p["steps"]
    assert any("Kubernetes finds it by its name" in e for e in look(admin, items=[{"what": "subnet", "pc": lab["pc-vortirgen"], "id": u("net vortirgen 141")}])["errors"])


def test_two_kubernetes_clusters_with_two_names_lock_the_line(lab, admin, w):
    node(w, fakepc.P2, "vortirgen", "nkp-prod-1", 141, "nkp-prod", "default-container-90210")
    node(w, fakepc.P1, "anna", "old-k8s-1", 141, "old", key="kubernetes-io-cluster-")  # the category of CAPX before
    reads(admin, lab)
    r = names(admin)["141"]
    assert r["differs"] is False and r["only"] == "" and "they cannot have one name" in r["stuck"] and "the Kubernetes cluster old on anna" in r["stuck"]


def test_ndb_finds_a_vlan_by_its_name_too(lab, admin):
    """A VLAN is added to NDB by its name, on one cluster; its DB servers have their disks in a container."""
    from itfactory import ndb
    from itfactory.tables import Element
    with db.session() as s:
        e = Element(name="ndb-prod", kind="NDB", meta={"ndb": {"url": "https://ndb.lab.test"}})
        s.add(e)
        s.flush()
        put_setting(s, ndb.key(e), {"networks": [{"name": "Prod_Web", "cluster": "Blanchefleur"}], "dbservers": [{"id": "1", "name": "stage-01", "vm": "stage-01", "ips": []}]})
        s.commit()
    r = names(admin)["141"]
    assert r["only"] == "Prod_Web" and r["cells"][lab["blanchefleur"]][0]["by"] == ["NDB ndb-prod, in its networks"] and r["cells"][lab["anna"]][0]["by"] == []
    p = admin.post("/api/itops/look", json={"op": "names", "pick": [{"pc": lab["pc-vortirgen"], "id": u("net blanchefleur 141"), "new": "prod-web"}]}).json()
    assert "Prod_Web stays on blanchefleur: NDB finds it by its name (NDB ndb-prod, in its networks)" in p["errors"][0]
    boxes = [b["cells"].get(lab["blanchefleur"]) for b in admin.get("/api/itops/names").json()["containers"]]
    assert [x["by"] for x in boxes if x and x["by"]] == [["1 DB server of NDB ndb-prod"]]


def test_the_management_network_is_never_listed(lab, admin):
    """Clusters, nodes and CVMs have their addresses in it: it needs no VM. And the VMs of vCenter on the same VLAN are said."""
    from itfactory.tables import Element
    rows = lambda: {(r["name"], r["on"]): r["why"] for r in unused(admin)["rows"] if r["what"] == "subnet"}  # noqa: E731
    assert ("mgmt", "anna") in rows() and rows()[("DMZ-160", "anna")] == "No VM has a card on it"
    with db.session() as s:
        s.add(Element(name="anna-1-cvm", kind="CVM", ips=["10.68.40.41"], meta={}))
        esx = Element(name="vsphere-dmz", kind="VMware cluster", env="Production", meta={})
        s.add(esx)
        s.flush()
        put_setting(s, f"vms:{esx.id}", {"vms": [{"n": "dmz-proxy-01", "p": "ON", "id": "vm-31", "ips": [], "cats": [], "subs": [], "d": [], "nics": [{"name": "pg-dmz", "vlan": "160", "cidr": "", "ips": []}]}]})
        s.commit()
    assert ("mgmt", "anna") not in rows() and rows()[("DMZ-160", "anna")] == "No VM has a card on it there (the same VLAN has 1 VM on vsphere-dmz)"


def test_a_line_left_as_it_is_with_its_reason(lab, admin, user, w):
    n = admin.get("/api/itops/names").json()["nSubnets"]
    r = admin.put("/api/itops/names/lock", json={"key": "141|10.68.41.0/24", "why": "Terraform finds it by its name"})
    assert r.status_code == 200, r.text
    row = next(x for x in r.json()["subnets"] if x["vlan"] == "141")
    assert row["lock"]["why"] == "Terraform finds it by its name" and row["differs"] is False and row["many"] is True and r.json()["nSubnets"] == n - 1
    assert any(" Names left as they are VLAN 141 10.68.41.0/24" in a for a in audit())
    pick = {"pc": lab["pc-vortirgen"], "id": u("net vortirgen 141"), "new": "prod-web"}
    assert "VLAN 141 is left as it is: Terraform finds it by its name" in admin.post("/api/itops/look", json={"op": "names", "pick": [pick]}).json()["errors"][0]
    assert user.put("/api/itops/names/lock", json={"key": "141|10.68.41.0/24", "on": False}).status_code == 403
    assert admin.put("/api/itops/names/lock", json={"key": "141|10.68.41.0/24", "on": False}).json()["nSubnets"] == n
    assert admin.put("/api/itops/names/lock", json={"key": "141|10.68.41.0/24", "on": False}).status_code == 409 and admin.put("/api/itops/names/lock", json={"key": "x"}).status_code == 400


def test_a_container_that_kubernetes_names_is_not_emptied(lab, admin, w):
    """By the disks of its nodes, or by a StorageClass of a cluster that IT Factory reads."""
    with db.session() as s:
        src = SecSource(kind="k8s", ref="", name="nkp-dev", meta={})
        s.add(src)
        s.flush()
        put_setting(s, k8sinv.key(src.id), {"classes": [{"name": "nutanix-volume", "ctr": "old-ctr"}]})
        s.commit()
    assert ("old-ctr", "blanchefleur") not in {(r["name"], r["on"]) for r in unused(admin)["rows"]}
    body = {"op": "ctrmove", "cl": lab["blanchefleur"], "id": u("ctr blanchefleur old-ctr"), "new": "prod-2", "del": True}
    p = admin.post("/api/itops/look", json=body).json()
    assert "old-ctr stays on blanchefleur: Kubernetes finds it by its name (the StorageClass nutanix-volume of nkp-dev)" in p["errors"][0]
    assert admin.post("/api/itops/look", json=body | {"only": True}).json()["errors"] == []  # only making the other one harms nothing
    assert "StorageClass nutanix-volume" in look(admin, items=[{"what": "container", "pc": lab["pc-vortirgen"], "id": u("ctr blanchefleur old-ctr")}])["errors"][0]
    assert admin.put("/api/itops/names/lock", json={"key": "ctr|prod-ctr", "why": "Objects uses it"}).status_code == 200
    p = admin.post("/api/itops/look", json={"op": "ctrmove", "cl": lab["anna"], "id": u("ctr anna prod-ctr"), "new": "prod-3"}).json()
    assert "prod-ctr is left as it is: Objects uses it" in p["errors"][0]


def test_the_storage_class_of_a_reading_names_its_container():
    raw = {"classes": [{"metadata": {"name": "nutanix-volume"}, "provisioner": "csi.nutanix.com", "parameters": {"storageContainer": "nkp-data", "csi.storage.k8s.io/fstype": "xfs"}},
                       {"metadata": {"name": "local"}, "provisioner": "kubernetes.io/no-provisioner"}]}
    assert [(x["name"], x["ctr"]) for x in k8sinv.inventory(raw)["classes"]] == [("nutanix-volume", "nkp-data"), ("local", "")]


def test_a_container_is_offered_only_when_it_is_seen_empty(lab, admin, w):
    """2.6d (Jerem, 21 December 2026, 08:21 to 08:23): Prism Central refused to delete the containers of Objects, "referenced by a resource group",
    "contains VDisk(s) not marked for removal"; "can you check better if it used or not then ?"."""
    b = w.pcs[fakepc.P2]
    b.put("vgs", {"extId": u("vg pvc-1"), "name": "pvc-1", "description": "", "clusterReference": u("blanchefleur"), "sharingStatus": "NOT_SHARED", "targetName": "pvc-1",
                  "usageType": "USER", "isHidden": False, "storageFeatures": {}, "_disks": [10], "_ctr": u("ctr blanchefleur old-ctr"), "_cats": []})
    reads(admin, lab)
    rows = {(r["what"], r["name"], r["on"]) for r in unused(admin)["rows"]}
    assert ("container", "old-ctr", "blanchefleur") not in rows  # a volume group has a disk in it
    assert not [k for k in rows if k[1].startswith(("msp-", "objects"))]  # made by Objects, though no VM has a disk in them
    errors = look(admin, items=[{"what": "container", "pc": lab["pc-vortirgen"], "id": u("ctr blanchefleur old-ctr")}])["errors"]
    assert any("the volume group pvc-1 has disks in old-ctr" in x for x in errors), errors
    errors = look(admin, items=[{"what": "container", "pc": lab["pc-vortirgen"], "id": u("ctr blanchefleur objectsd8317067b371b41a96a98004b9b4fd130")}])["errors"]
    assert any("is made by Objects, Nutanix Files or Prism itself" in x for x in errors), errors


def test_a_container_of_files_is_never_offered_and_a_refused_one_is_remembered(lab, admin, w):
    """Jerem, 23 December 2026, 21:56: "Prism Central answered 500 when asked to delete NTNX_FilesMH_ctr (...) is referenced by a resource group"."""
    b = w.pcs[fakepc.P2]
    old = b.db["ctrs"][u("ctr blanchefleur old-ctr")]
    b.put("ctrs", copy.deepcopy(old) | {"extId": u("ntnx"), "containerExtId": u("ntnx"), "name": "NTNX_FilesMH_ctr"})
    b.put("ctrs", old | {"_group": True})
    reads(admin, lab)
    offered = lambda: {r["name"] for r in unused(admin)["rows"] if r["what"] == "container"}
    assert "old-ctr" in offered() and "NTNX_FilesMH_ctr" not in offered() and unused(admin)["refused"] == []
    errors = look(admin, items=[{"what": "container", "pc": lab["pc-vortirgen"], "id": u("ntnx")}])["errors"]
    assert any("is made by Objects, Nutanix Files or Prism itself" in x for x in errors), errors
    x = go(admin, items=[{"what": "container", "pc": lab["pc-vortirgen"], "id": u("ctr blanchefleur old-ctr")}], typed="old-ctr")
    assert "referenced by a resource group" in str(x) and there(w, fakepc.P2, "ctrs", "old-ctr")
    got = unused(admin)
    assert "old-ctr" not in offered() and [(r["name"], r["on"], r["why"]) for r in got["refused"]] == [("old-ctr", "blanchefleur", "a resource group uses it")]
    sql("UPDATE prism_change SET changed = changed - interval '31 days'")
    assert "old-ctr" in offered() and unused(admin)["refused"] == []
