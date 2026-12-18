"""2.5a: what Jerem's lab showed while 2.5a was being finished (18 December, 14:50 to 14:58).

Only what is physical goes in a rack; versions come when a component is added; a copy is late at the time of the reading, not now, and a
policy opens on its VMs; Disaster recovery asks for its account before it writes anything.
"""

import datetime as dt

import pytest
import test_2_3c_map as m
import test_2_5a_adds as adds
from conftest import sql
from test_1_7 import body_of
from test_2_3c_dr import prisms  # noqa: F401  the stand-ins, by name
from test_2_5a_adds import VC, el, first, pc, vc  # noqa: F401  the stand-ins, by name
from test_clusters import lab, made, nutanix  # noqa: F401  lab is a fixture
from test_components import add

from itfactory import db, prism
from itfactory.core import get_setting, put_setting
from itfactory.tables import Element


# ---------- 14:50, racks: "only components physical can placed on a rack. CVM is virtual machine so in this case it stick to a specific node"

@pytest.fixture
def racks(admin, pc, vc):  # noqa: F811
    """What First start brought, in two sites with a rack each."""
    first(admin)
    first(admin, "vcenter", **VC)
    r = admin.put("/api/places", json={"places": [
        {"id": "new:1", "kind": "region", "name": "EMEA"}, {"id": "new:2", "kind": "site", "name": "DC1", "parent": "new:1", "meta": {"type": "dc"}},
        {"id": "new:3", "kind": "site", "name": "DC2", "parent": "new:1", "meta": {"type": "dc"}}, {"id": "new:4", "kind": "rack", "name": "A01", "parent": "new:2", "meta": {"u": 42}},
        {"id": "new:5", "kind": "rack", "name": "B01", "parent": "new:3", "meta": {"u": 42}}], "links": []})
    assert r.status_code == 200, r.text
    return {p["name"]: p["id"] for p in admin.state()["places"]["places"]}


def put(admin, name, place, **more):
    return admin.put("/api/places/where", json={"rows": [{"id": el(admin, name)["id"], "place": place, **more}]})


def test_only_what_is_physical_goes_in_a_rack(admin, user, racks):
    for name, u in (("anna-1", 10), ("anna-2", 12), ("esx01", 14), ("tor-b", 40)):
        assert put(admin, name, racks["A01"], u=u).status_code == 200, name
    said = {n: put(admin, n, racks["A01"]).json()["error"] for n in ("anna-1-cvm", "anna", "vsphere-prod", "pc01", "vcenter01")}
    assert said["anna-1-cvm"] == "anna-1-cvm is a virtual machine: it is where its node is. Place anna-1."
    assert "place its nodes, hosts or switches in the racks" in said["anna"] and "place its nodes" in said["vsphere-prod"]
    assert said["pc01"] == "Only what is physical goes in a rack. pc01: it is a virtual machine: choose a site or a room." and "choose a site or a room" in said["vcenter01"]
    assert put(admin, "anna-1-cvm", racks["DC1"]).status_code == 400 and put(admin, "anna", racks["DC1"]).status_code == 200 and put(admin, "pc01", racks["DC1"]).status_code == 200
    # a server made by hand is physical, until a reading sees it as a VM
    admin.post("/api/components", json={"name": "backup01", "kind": "Server", "fqdns": [], "ips": ["10.10.10.90"], "needs": [], "used": []})
    admin.post("/api/components", json={"name": "web-01", "kind": "Server", "fqdns": [], "ips": ["10.120.0.11"], "needs": [], "used": []})
    assert put(admin, "backup01", racks["A01"], u=1).status_code == 200
    assert put(admin, "web-01", racks["A01"]).json()["error"] == "Only what is physical goes in a rack. web-01: it is a virtual machine of anna: it is where this cluster is."
    rows = admin.get("/api/places/stands").json()["rows"]
    by = {x["name"]: rows.get(x["id"], {"as": "device"}) for x in admin.state()["elements"]}
    assert by["anna-1-cvm"] == {"as": "node", "id": el(admin, "anna-1")["id"], "name": "anna-1"} and by["web-01"]["name"] == "anna" and by["anna"] == {"as": "group"}
    assert by["pc01"] == {"as": "virtual"} and by["backup01"] == by["esx01"] == by["anna-1"] == by["tor-b"] == {"as": "device"}
    assert user.get("/api/places/stands").status_code == 403


def test_a_cvm_and_a_vm_are_where_what_they_run_on_is(admin, racks):
    """vortirgen has a node on each site: each CVM is on the site of its node, and follows it."""
    assert put(admin, "vortirgen-1", racks["A01"], u=3).status_code == 200 and put(admin, "vortirgen-2", racks["B01"], u=7).status_code == 200
    admin.post("/api/components", json={"name": "web-01", "kind": "Server", "fqdns": [], "ips": ["10.120.0.11"], "needs": [], "used": []})
    assert put(admin, "anna", racks["DC2"]).status_code == 200

    def where(name):
        d = admin.get(f"/api/map/focus?ref=c:{el(admin, name)['id']}").json()
        return [x["name"] for x in d["above"]]
    assert where("vortirgen-2") == ["EMEA", "DC2", "B01", "U7"] and where("vortirgen-2-cvm") == ["EMEA", "DC2", "B01", "vortirgen-2"]
    assert where("web-01") == ["EMEA", "DC2", "anna"]
    put(admin, "vortirgen-2", racks["A01"], u=5)
    assert where("vortirgen-2-cvm") == ["EMEA", "DC1", "A01", "vortirgen-2"]
    rack = admin.get(f"/api/map/rack?id={racks['A01']}").json()
    assert [(x["name"], x["u"]) for x in rack["units"]] == [("vortirgen-2", 5), ("vortirgen-1", 3)] and rack["loose"] == []


def test_a_vm_left_in_a_rack_before_2_5a_takes_no_unit(admin, racks):
    sql("update element set place = :p, u = 10 where name = 'anna-1-cvm'", p=racks["A01"])
    sql("update element set place = :p, u = 10 where name = 'pc01'", p=racks["A01"])
    assert put(admin, "anna-1", racks["A01"], u=10).status_code == 200  # the unit is free
    rack = admin.get(f"/api/map/rack?id={racks['A01']}").json()
    assert [x["name"] for x in rack["units"] + rack["loose"]] == ["anna-1"]
    site = admin.get(f"/api/map/site?id={racks['DC1']}&view=physical").json()
    assert "anna-1-cvm" not in str(site["physical"]["notInRack"] if "physical" in site else site) and "pc01" not in str(site.get("physical", site).get("notInRack"))


# ---------- 14:55, versions: "the versions of prism central or others components is not added automaticaly when we add it"

def vers(b, name):
    x = el(b, name)
    return {v["product"]: v["version"] for v in (x["meta"] or {}).get("vers") or []}


def test_versions_come_when_a_prism_central_is_added(admin, pc):  # noqa: F811
    v = first(admin)
    assert v["ok"] and vers(admin, "pc01")["Prism Central"] and vers(admin, "anna")["AOS"] and vers(admin, "anna")["AHV"] and vers(admin, "anna-1")["AHV"] and vers(admin, "anna-1-cvm")["AOS"]


def test_versions_come_when_clusters_are_ticked_too(admin, pc):  # noqa: F811
    i = first(admin, add=False)["id"]
    r = admin.post(f"/api/components/{i}/prism/clusters/add", json={"keys": [adds.ANNA]}).json()
    assert any(x.startswith("anna: AOS") for x in r["lines"]), r["lines"]
    assert vers(admin, "anna")["AOS"] and vers(admin, "anna-2")["AHV"] and el(admin, "anna")["meta"]["cap"]["vms"] == 2  # and its VMs


def test_a_prism_central_that_does_not_list_itself_says_its_version(admin, pc):  # noqa: F811
    cls = pc["/api/clustermgmt/v4.0/config/clusters"]["data"]
    cls[:] = [x for x in cls if "PRISM_CENTRAL" not in ((x.get("config") or {}).get("clusterFunction") or [])]
    pc["/api/prism/v4.0/config/domain-managers"] = {"data": [{"extId": "pc-uuid-9", "config": {"name": "pc01", "buildInfo": {"version": "pc.2024.3.1"}}, "hostingClusterExtId": adds.ANNA}]}
    first(admin)
    assert vers(admin, "pc01") == {"Prism Central": "pc.2024.3.1"} and el(admin, "pc01")["meta"]["ext"] == "pc-uuid-9"
    rows = admin.get("/api/places/stands").json()["rows"]
    assert rows[el(admin, "pc01")["id"]] == {"as": "vm", "id": el(admin, "anna")["id"], "name": "anna"}  # it says the cluster it runs on


def test_versions_of_vcenter_and_esxi(admin, vc):  # noqa: F811
    vc["ws"]["about"] = {"version": "8.0.3", "build": "24322831"}
    v = first(admin, "vcenter", **VC)
    assert vers(admin, "vcenter01") == {"vCenter": "8.0.3 (24322831)"} and vers(admin, "esx01") == {"ESXi": "8.0.3 (24280767)"} == vers(admin, "vsphere-prod"), v["lines"]
    x = el(admin, "esx01")["meta"]
    assert x["vby"] == {"ESXi": "vCenter"} and x["vsrc"]["ESXi"]
    # an ESXi host that is upgraded, then a version typed by hand
    vc["ws"]["hosts"]["host-10"] |= {"build": "24674464"}
    lines = admin.post(f"/api/components/{v['id']}/vcenter/read").json()["lines"]
    assert [x for x in lines if "→" in x] == ["esx01: ESXi 8.0.3 (24280767) → 8.0.3 (24674464)"]
    e = el(admin, "esx01")
    body = {"name": "esx01", "kind": "ESXi host", "fqdns": e["fqdns"], "ips": e["ips"], "needs": [], "used": [], "part": e["part"], "vers": [{"product": "ESXi", "version": "8.0 U3e"}]}
    assert admin.put(f"/api/components/{e['id']}", json=body).status_code == 200
    assert el(admin, "esx01")["meta"].get("vby") == {} or "ESXi" not in (el(admin, "esx01")["meta"].get("vby") or {})


def test_clusters_of_vcenter_ticked_by_hand_bring_their_vms_and_versions(admin, vc):  # noqa: F811
    i = first(admin, "vcenter", **VC | {"add": False})["id"]
    r = admin.post(f"/api/components/{i}/vcenter/clusters/add", json={"keys": ["domain-c8"]}).json()
    assert r["ok"] and r["clusters"][0]["done"]
    prod = el(admin, "vsphere-prod")
    assert vers(admin, "vsphere-prod")["ESXi"] and vers(admin, "esx02")["ESXi"] and len(admin.get(f"/api/clusters/{prod['id']}/vms").json()["vms"]) == 2


# ---------- 14:57, copies: "When this occurs can we open a link to have a details ?" (1 missed)

def copies(lab, read, last, **pol):
    """web-01 (AppType: Web) under pp-web, every hour: its newest copy, and when the Prism Central was read."""
    with db.session() as s:
        rps = get_setting(s, prism.pc_key("rp", lab["pc-1"]))
        put_setting(s, prism.pc_key("rp", lab["pc-1"]), rps | {"at": read.isoformat(), "rps": {"v1": {"at": last.isoformat(), "kind": "CRASH_CONSISTENT", "where": [], "n": 3}}})
        anna = s.get(Element, lab["anna"])
        pps = [{"name": "pp-web", "cats": ["AppType: Web"], "rpo": 3600, "to": ["vort"]} | pol, {"name": "pp-none", "cats": ["AppType: Nobody"], "rpo": 3600, "to": ["vort"]}]
        anna.meta = {**anna.meta, "prot": {"ppsAt": "x", "pps": pps}}
        s.commit()


def test_a_copy_is_late_at_the_reading_not_now(admin):
    ids = m.lab()
    read = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=5)  # the last automatic scan
    copies(ids, read, read - dt.timedelta(minutes=40))
    b = admin.get("/api/backups").json()
    web = next(x for x in b["policies"] if x["name"] == "pp-web")
    assert (web["state"], web["met"], web["missed"]) == ("met", 1, 0)  # until 2.4f: 1 missed
    assert web["read"] == [{"id": ids["pc-1"], "pc": "pc-1", "at": read.isoformat()}]
    vm = next(x for x in b["vms"] if x["n"] == "web-01")
    assert (vm["age"], vm["rpoSec"], vm["met"], vm["read"]) == (2400, 3600, True, read.isoformat())
    copies(ids, read, read - dt.timedelta(hours=2, minutes=10))
    b = admin.get("/api/backups").json()
    assert next(x for x in b["policies"] if x["name"] == "pp-web")["missed"] == 1 and next(x for x in b["vms"] if x["n"] == "web-01")["age"] == 7800
    assert next(x for x in b["policies"] if x["name"] == "pp-none")["state"] == "none"  # no VM, not "not read"


def test_the_cluster_of_the_other_prism_central_has_its_name(admin, carol):
    ids = m.lab()
    now = dt.datetime.now(dt.timezone.utc)
    copies(ids, now, now, to=["vort", "another cluster"], ids=["", "uuid-of-tintagel"])
    to = lambda: next(x for x in admin.get("/api/backups").json()["policies"] if x["name"] == "pp-web")["to"]  # noqa: E731
    assert to() == ["vort", "another cluster"]
    with db.session() as s:  # the other Prism Central is read later
        s.add(Element(name="tintagel", kind="AHV cluster", meta={"ext": "uuid-of-tintagel"}))
        s.commit()
    assert to() == ["vort", "tintagel"]
    mine = next(x for x in carol.get("/api/backups").json()["policies"] if x["name"] == "pp-web")
    assert mine["read"] == [{"id": "", "pc": "pc-1", "at": now.isoformat()}]


# ---------- 14:58, DR-0001: "Choose the account of Disaster recovery first", at the first step

def test_disaster_recovery_asks_for_its_account_before_it_writes(admin, prisms):  # noqa: F811
    fake, ids = prisms
    admin.put("/api/dr/settings", json={"acc": "", "testBase": 3000})
    assert admin.get("/api/dr").json()["form"]["acc"] is False
    body = {"pc": ids["pc-north"], "plan": "rp-crm-uuid", "write": True}
    r = admin.post("/api/dr/fix", json=body)
    assert r.status_code == 409 and r.json()["error"].startswith("Choose the account that writes first (Disaster recovery, Settings)")
    assert not fake.calls and not admin.get("/api/dr").json()["mine"]["requests"]  # nothing kept, nothing written
    assert admin.put("/api/itops/settings", json={"acc": ids["acc"], "approve": {}}).status_code == 200
    assert admin.get("/api/dr").json()["form"]["acc"] is True  # chosen once, for IT operations and for Disaster recovery
    r = admin.post("/api/dr/fix", json=body)
    assert next(x for x in r.json()["dr"]["mine"]["requests"] if x["kind"] == "fix")["st"] == "written"


# ---------- 15:15, the start order: a cluster runs without what manages it, so it starts before it
def test_a_cluster_works_without_its_vcenter(admin, vc):  # noqa: F811
    first(admin, "vcenter", **VC)
    v, prod = el(admin, "vcenter01"), el(admin, "vsphere-prod")
    assert {"id": v["id"], "k": "limit"} in prod["deps"]


def test_editing_a_cluster_keeps_how_much_it_needs_a_component(admin, lab):  # noqa: F811
    pc9 = add(admin, "pc09", kind="Prism Central")
    d = made(admin, {**nutanix(lab), "deps": [lab["dns"], pc9]})
    ways = lambda: {x["id"]: x["k"] for x in el(admin, "ahv-dr")["deps"] if "id" in x and x["id"] in (lab["dns"], pc9)}  # noqa: E731
    assert ways() == {lab["dns"]: "stop", pc9: "limit"}
    sql("UPDATE dependency SET kind='limit' WHERE element_id=:e AND needs_id=:n", e=d["id"], n=lab["dns"])  # chosen in the component's form
    assert admin.put(f"/api/clusters/{d['id']}", json={**body_of(admin, lab, d["id"]), "deps": [lab["dns"], pc9]}).status_code == 200
    assert ways() == {lab["dns"]: "limit", pc9: "limit"}
