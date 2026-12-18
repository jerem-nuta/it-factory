"""2.5d: Prism Central, then vCenter, before the clusters they manage, at each level of the map (Jerem, 18 December 19:26, about the region
Alien world: "I don't see prism central or vcenter before the nodes"); and the copies from cluster to cluster. The lab is the one of 2.3c."""

import pytest
import test_2_4a_vcenter as vsphere
from conftest import sql
from itfactory import companymap, db, prism, vcenter
from itfactory.core import get_setting, put_setting
from itfactory.tables import Dependency, Element
from test_2_3c_map import lab, place_ids, placed, places_body  # noqa: F401  placed is a fixture

vc = vsphere.vc


def add(*els):
    """More components, written as a reading writes them. Gives their ids."""
    with db.session() as s:
        s.add_all(els)
        s.flush()
        out = {x.name: x.id for x in els}
        s.commit()
        return out


def names(tree):
    """The tree of a site in short: (name, [its clusters])."""
    return [(x["box"]["name"], names(x["kids"])) if x["kids"] else x["box"]["name"] for x in tree]


@pytest.fixture
def esxi(admin):
    """The lab with no place, and a vCenter: angharad on Nutanix under both, vsan-1 under the vCenter alone. Gives the ids."""
    ids = lab()
    ids |= add(Element(name="vcenter01", kind="vCenter", ips=["10.10.20.5"], meta={"vc": {"url": "https://vcenter01.lab.test", "err": ""}}))
    ids |= add(Element(name="angharad", kind="Nutanix ESXi cluster", meta={"pc": ids["pc-1"], "vc": ids["vcenter01"]}),
               Element(name="vsan-1", kind="VMware cluster", meta={"vc": ids["vcenter01"]}))
    sql("update element set meta = meta - 'region' where name = 'pc-1'")  # nothing has a place: all is in Alien world
    return ids


def test_prism_central_then_vcenter_then_the_clusters_in_a_region(esxi, admin):
    s = admin.get("/api/map/region?id=alien").json()["sites"][0]
    # vsan-1 has no Prism Central: its vCenter comes a second time, with it; vort has no manager at all
    assert names(s["tree"]) == [("pc-1", [("vcenter01", ["angharad"]), "anna"]), ("vcenter01", ["vsan-1"]), "vort"]
    pc = s["tree"][0]["box"]
    assert (pc["kind"], pc["clusters"], "at" in pc) == ("Prism Central", 2, False) and s["tree"][1]["box"]["clusters"] == 1
    assert [c["name"] for c in s["clusters"]] == ["angharad", "anna", "vort", "vsan-1"]  # the list of 2.3c is still there
    # the card of Alien world on the first level: the managers first too
    a = next(r for r in admin.get("/api/map/world").json()["regions"] if r["id"] == "alien")
    assert [x["name"] for x in a["some"]][:6] == ["pc-1", "vcenter01", "angharad", "anna", "vort", "vsan-1"]


def test_a_manager_on_another_site_is_there_with_its_place(placed, admin):  # noqa: F811
    ids, p = placed
    dc1, dc2 = (x for x in admin.get("/api/map/region", params={"id": p["EMEA"]}).json()["sites"])
    assert names(dc1["tree"]) == [("pc-1", ["anna"])] and dc1["tree"][0]["box"]["at"] == "Alien world" and names(dc2["tree"]) == ["vort"]
    assert admin.put("/api/places/where", json={"rows": [{"id": ids["pc-1"], "place": p["DC2"]}]}).status_code == 200
    dc1, dc2 = (x for x in admin.get("/api/map/region", params={"id": p["EMEA"]}).json()["sites"])
    assert dc1["tree"][0]["box"]["at"] == "DC2"
    here = dc2["tree"][0]["box"]  # it stands here and manages nothing here
    assert (here["name"], here["clusters"], dc2["tree"][0]["kids"]) == ("pc-1", 0, [])


def test_a_dot_says_why(esxi, admin):
    sql("""update element set meta = jsonb_set(meta, '{vc,err}', '"No route to host"') where name = 'vcenter01'""")
    sql("""update element set meta = meta || '{"prism": {"err": "Prism answered 401"}}' where name = 'pc-1'""")
    s = admin.get("/api/map/region?id=alien").json()["sites"][0]
    pc, v = s["tree"][0]["box"], s["tree"][1]["box"]
    assert (pc["health"], pc["notes"], v["health"], v["notes"]) == ("bad", ["Prism was not read"], "bad", ["vCenter was not read"])
    a = next(r for r in admin.get("/api/map/world").json()["regions"] if r["id"] == "alien")
    assert next(x for x in a["some"] if x["name"] == "pc-1")["notes"] == ["Prism was not read"]
    # a cluster whose "vc" names its vCenter is not taken for a vCenter that was not read
    assert next(x for x in a["some"] if x["name"] == "angharad")["health"] == "ok"


def test_the_site_has_the_same_tree(esxi, admin):
    s = admin.get("/api/map/site?id=alien-site&view=logical").json()
    tiers = [t["id"] for t in s["tiers"]]
    assert tiers.index("mgmt") == tiers.index("compute") - 1  # the rows a page before 2.5d draws
    assert names(s["tree"]) == [("pc-1", [("vcenter01", ["angharad"]), "anna"]), ("vcenter01", ["vsan-1"]), "vort"]
    anna = next(x for x in s["tree"][0]["kids"] if x["box"]["name"] == "anna")["box"]
    assert anna["parts"] == 1 and [c["name"] for c in anna["containers"]] == ["ctr-gold", "ctr-silver"]  # the same box as in the rows


def test_the_page_of_a_cluster_and_the_page_of_its_manager(esxi, admin):
    def focus(name):
        return admin.get(f"/api/map/focus?ref=c:{esxi[name]}").json()
    f = focus("angharad")
    assert [x["name"] for x in f["above"]] == ["Alien world", "pc-1", "vcenter01"]
    # 2.5e: what manages it is apart, not among what comes in: it goes on when they stop
    assert f["in"] == [] and [(x["name"], x["why"]) for x in f["over"]] == [("pc-1", "manages it"), ("vcenter01", "manages it")]
    f = focus("vcenter01")
    assert [(x["name"], x["port"]) for x in f["out"]] == [("angharad", "managed by it"), ("vsan-1", "managed by it")]
    # anna needs pc-1, which says it already: once, not twice
    assert [x["name"] for x in focus("anna")["out"]] == ["pc-1", "tor-a"] or {x["name"] for x in focus("anna")["out"]} == {"pc-1", "tor-a"}
    assert not [x for x in focus("anna")["in"] if x["name"] == "pc-1"] and [x["name"] for x in focus("anna")["above"]][-1] == "pc-1"
    assert [(x["name"], x["port"]) for x in focus("pc-1")["out"]] == [("angharad", "managed by it")]


def test_a_dependency_names_the_manager_when_nothing_else_does(admin):
    """A cluster typed by hand: it depends on its vCenter, and its vCenter's Prism Central, on a Nutanix Central."""
    ids = add(Element(name="nc", kind="Nutanix Central"), Element(name="pc-a", kind="Prism Central", meta={}), Element(name="vc-a", kind="vCenter", meta={}),
              Element(name="hand-1", kind="VMware cluster", meta={}), Element(name="hand-2", kind="AHV cluster", meta={}))
    with db.session() as s:
        s.add_all([Dependency(element_id=ids[a], needs_id=ids[b], kind="limit") for a, b in (("hand-1", "vc-a"), ("hand-2", "pc-a"), ("pc-a", "nc"))])
        s.commit()
    s = admin.get("/api/map/region?id=alien").json()["sites"][0]
    assert names(s["tree"]) == [("nc", [("pc-a", ["hand-2"])]), ("vc-a", ["hand-1"])]


def test_a_user_sees_the_clusters_of_their_vms_and_no_manager(esxi, carol):
    s = carol.get("/api/map/region?id=alien").json()["sites"][0]
    assert names(s["tree"]) == ["anna"] and s["tree"][0]["box"]["vms"] == 2
    assert "pc-1" not in carol.get("/api/map/site?id=alien-site&view=logical").text


# ---------- the copies

def prot(name, **p):
    with db.session() as s:
        e = s.query(Element).filter(Element.name == name).one()
        e.meta = {**(e.meta or {}), "prot": p}
        s.commit()


def test_copies_go_from_cluster_to_cluster_where_the_sites_say_nothing(esxi, admin):
    """His picture: every line began with "Alien world →", and anna, tatooine, blanchefleur were drawn as if nobody knew them."""
    prot("anna", ppsAt="x", pps=[{"name": "pp-web", "cats": ["AppType: Web"], "rpo": 3600, "to": ["vort"]}, {"name": "pp-none", "cats": ["AppType: Nobody"], "rpo": 60, "to": ["vort"]}],
         pdsAt="x", pds=[{"name": "pd-nas", "on": True, "vms": ["db-01", "other-01"], "every": "every 1 hour", "to": ["VORT", "somewhere"]}, {"name": "pd-empty", "on": True, "vms": [], "every": "", "to": ["vort"]}])
    r = admin.get("/api/map/region?id=alien").json()
    got = {(c["from"], c["into"]): c for c in r["copies"]}
    assert list(got) == [("anna", "somewhere"), ("anna", "vort")]  # the remote site VORT is the cluster vort
    v = got[("anna", "vort")]
    assert [(p["name"], p["vms"]) for p in v["policies"]] == [("pp-web", 1), ("pd-nas", 2)] and (v["met"], v["unknown"], v["state"], v["vms"]) == (1, 2, "met", 3)
    assert v["a"] == v["b"] == "alien-site" and got[("anna", "somewhere")]["b"] == ""
    assert r["idle"] == 2  # pp-none and pd-empty cover no VM: counted, not listed


def test_copies_between_sites_keep_the_names_of_the_sites(placed, admin, carol):  # noqa: F811
    """Two clusters of DC1 with the same policy: the VMs of both count (the second was left out before)."""
    ids, p = placed
    b = add(Element(name="anna-b", kind="AHV cluster", place=p["DC1"], meta={"pc": ids["pc-1"], "prot": {"ppsAt": "x", "pps": [{"name": "pp-web", "cats": ["AppType: Web"], "rpo": 3600, "to": ["vort"]}]}}))
    with db.session() as s:
        put_setting(s, f"vms:{b['anna-b']}", {"at": "x", "vms": [{"n": "web-11", "id": "v11", "p": "ON", "ips": [], "o": "dave", "pj": "", "cats": ["AppType: Web"], "d": []},
                                                                {"n": "web-12", "id": "v12", "p": "ON", "ips": [], "o": "dave", "pj": "", "cats": ["AppType: Web"], "d": []}]})
        s.commit()
    r = admin.get("/api/map/region", params={"id": p["EMEA"]}).json()
    (c,) = r["copies"]
    assert (c["a"], c["b"], c["bName"], c["policies"][0]["vms"], c["met"], c["unknown"]) == (p["DC1"], p["DC2"], "DC2", 3, 1, 2) and "from" not in c
    # a copy to a cluster with no place: the two clusters are named, and so is the place
    sql("update element set place = '' where name = 'vort'")
    r = admin.get("/api/map/region", params={"id": p["EMEA"]}).json()
    assert [(c["from"], c["into"], c["bName"]) for c in r["copies"]] == [("anna", "vort", "Alien world"), ("anna-b", "vort", "Alien world")]
    # carol has a VM on anna, and nothing on vort: no name of it
    for c in carol.get("/api/map/region", params={"id": p["EMEA"]}).json()["copies"]:
        assert "vort" not in str(c) and (c.get("into") or c["toName"]) in ("another cluster", "another site")


# ---------- the vCenter of a Nutanix cluster on ESXi

def meta_vc(name):
    return sql("select meta->>'vc' from element where name = :n", n=name)[0][0]


@pytest.mark.parametrize("node", [{"name": "ang-node-a", "ips": ["10.10.30.11"]}, {"name": "angharad-1"}, {"name": "x-1", "fqdns": ["angharad-1.lab.test"]}])
def test_a_nutanix_cluster_on_esxi_goes_under_its_vcenter_by_itself(admin, vc, node):
    """By the management address of one of its hosts, by the name of one, or by its FQDN. Whatever its own name."""
    ids = add(Element(name="pe-ang", kind="Nutanix ESXi cluster", meta={}), Element(name="other-esx", kind="Nutanix ESXi cluster", meta={}))
    with db.session() as s:
        s.add(Element(kind="Node", part=ids["pe-ang"], **node))
        s.commit()
    vid, r = vsphere.setup(admin)
    assert r["ok"], r
    assert meta_vc("pe-ang") == vid and meta_vc("other-esx") is None
    with db.session() as s:
        inv = get_setting(s, vcenter.inv_key(vid), {})
        assert next(h for h in inv["hosts"] if h["name"] == "angharad-1.lab.test")["mgmt"] == "10.10.30.11"


def test_by_its_name_only_on_aos_and_a_choice_by_hand_stays(admin, vc):
    ids = add(Element(name="angharad", kind="Nutanix ESXi cluster", meta={}), Element(name="vsphere-prod", kind="Nutanix ESXi cluster", meta={}),
              Element(name="vc-hand", kind="vCenter", meta={}))
    vid, _ = vsphere.setup(admin)
    assert meta_vc("angharad") == vid and meta_vc("vsphere-prod") is None  # vSAN there: not this cluster
    r = admin.get(f"/api/map/focus?ref=c:{ids['angharad']}").json()
    assert [x["name"] for x in r["above"]] == ["Alien world", "vcenter01"]
    sql("update element set meta = jsonb_set(meta, '{vc}', to_jsonb(cast(:v as text))) where name = 'angharad'", v=ids["vc-hand"])
    assert admin.post(f"/api/components/{vid}/vcenter/read").json()["ok"]
    assert meta_vc("angharad") == ids["vc-hand"]
    assert admin.delete(f"/api/components/{ids['vc-hand']}").status_code == 200  # gone: the reading says it again
    assert admin.post(f"/api/components/{vid}/vcenter/read").json()["ok"] and meta_vc("angharad") == vid


def test_the_order_of_the_levels():
    assert companymap.MANAGERS == ("Nutanix Central", "Prism Central", "vCenter") and [t for t, _ in companymap.TIERS].index("mgmt") == 3
    assert set(prism.NX_KINDS) <= set(companymap.CLUSTERS) and place_ids and places_body


# ---------- the network of a VM, without opening its page (19:41)

def test_the_network_of_a_vm_on_the_map(placed, admin, carol):  # noqa: F811
    """Jerem: "On the view I would like to see the network connectivity (ie mean detailes without the need to open the page"."""
    ids, _ = placed
    ref = {"ref": f"v:{ids['anna']}:v1"}
    r = admin.post("/api/subnets", json={"name": "Web front", "cidr": "10.120.0.0/24", "gw": "10.120.0.1", "vlan": "120", "who": "all", "groups": [], "user": "", "right": "take", "envs": [], "els": [], "ranges": []})
    assert r.status_code == 200, r.text
    sql("update element set ips = '[\"10.120.0.1\"]' where name = 'fw-edge'")
    (n,) = admin.get("/api/map/focus", params=ref).json()["center"]["details"]["net"]
    assert (n["name"], n["vlan"], n["cidr"], n["ips"], n["gw"], n["net"], n["gwOn"]) == ("vm-120", "120", "10.120.0.0/24", ["10.120.0.11"], "10.120.0.1", "Web front", "fw-edge")
    assert n["out"] == {"sw": "vs0", "mode": "active-backup", "node": "anna-1", "links": [{"nic": "eth0", "to": "tor-a", "ref": f"c:{ids['tor-a']}", "port": "Ethernet1/7"}]}
    # a VM whose node is not read: its card, and no way out; its owner sees the network, never a host nor a switch
    (n,) = admin.get("/api/map/focus", params={"ref": f"v:{ids['anna']}:v2"}).json()["center"]["details"]["net"]
    assert n["out"] == {"sw": "", "mode": "", "node": "", "links": []}
    (n,) = carol.get("/api/map/focus", params=ref).json()["center"]["details"]["net"]
    assert n["ips"] == ["10.120.0.11"] and n["gw"] == "10.120.0.1" and "out" not in n and "gwOn" not in n


def test_the_virtual_switch_of_a_card_decides_the_way_out(placed, admin):  # noqa: F811
    """Two virtual switches on the node: the one of the subnet, not the first."""
    ids, _ = placed
    with db.session() as s:
        node = s.get(Element, ids["anna-1"])
        node.net = [{"name": "vs0", "mode": "active-backup", "nics": [{"nic": "eth0", "sw": ids["tor-a"], "port": "Ethernet1/7"}]},
                    {"name": "vs1", "mode": "balance-tcp", "nics": [{"nic": "eth2", "sw": ids["core-1"], "port": "Ethernet1/9"}, {"nic": "eth3", "sw": "gone", "port": "x"}]}]
        v = get_setting(s, prism.vms_key(ids["anna"]), {})
        v["vms"][0]["nics"][0]["sw"] = "vs1"
        put_setting(s, prism.vms_key(ids["anna"]), v)
        s.commit()
    (n,) = admin.get("/api/map/focus", params={"ref": f"v:{ids['anna']}:v1"}).json()["center"]["details"]["net"]
    assert (n["out"]["sw"], n["out"]["mode"], [(x["nic"], x["to"], x["port"]) for x in n["out"]["links"]]) == ("vs1", "balance-tcp", [("eth2", "core-1", "Ethernet1/9")])


def test_a_reading_keeps_the_virtual_switch_of_each_subnet(admin, monkeypatch):
    """Prism Central names a virtual switch by its id in a subnet: the VM keeps its name, and a light reading keeps the names of the last full one."""
    import fakepc
    fakepc.Prisms().install(monkeypatch)
    ids = fakepc.lab(admin)
    with db.session() as s:
        pc = s.get(Element, ids["pc-anna"])
        pc.meta = {**pc.meta, "prism": {**pc.meta["prism"], "add": True}}
        prism.run_one(s, pc, "test")
        s.commit()
        kept = get_setting(s, prism.nets_key(pc), {})
        vm = next(v for v in get_setting(s, prism.vms_key(s.get(Element, ids["anna"])), {})["vms"] if v["n"] == "crm-db-01")
        assert sorted(kept["vss"].values()) == ["vs0", "vs0", "vs1"] and vm["nics"][0]["sw"] == "vs0"
        pc.meta = {**pc.meta, "prism": {**pc.meta["prism"], "add": False}}
        prism.run_one(s, pc, "test")
        s.commit()
        vm = next(v for v in get_setting(s, prism.vms_key(s.get(Element, ids["anna"])), {})["vms"] if v["n"] == "crm-db-01")
        assert vm["nics"][0]["sw"] == "vs0"


def test_a_vm_of_a_vcenter_has_its_page(esxi, admin):
    """Since 2.4a the map shows the VMs of a VMware cluster, and "Open the page of this VM" answered that it does not exist."""
    with db.session() as s:
        put_setting(s, prism.vms_key(esxi["vsan-1"]), {"at": "x", "pc": "vcenter01", "from": "vCenter", "cluster": "vsan-1", "vms": [
            {"n": "web-vs-01", "id": "vm-1", "p": "ON", "h": "ESXi", "cpu": 2, "mem": 1 << 30, "ips": ["10.50.0.9"], "o": "", "pj": "", "subs": [], "cats": [], "host": "esx01.lab.test",
             "nics": [{"name": "pg-50", "vlan": "50", "cidr": "", "type": "Port group", "ips": ["10.50.0.9"], "sw": "dvs-prod"}], "d": [["Hard disk 1", 40 << 30, "vsanDatastore", ""]]}]})
        s.commit()
    r = admin.get(f"/api/clusters/{esxi['vsan-1']}/vms/vm-1")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["vm"]["n"] == "web-vs-01" and d["cluster"]["kind"] == "VMware cluster" and d["pc"] is None and d["subnets"][0]["vlan"] == "50"
    assert [x["n"] for x in admin.get("/api/vms/find?q=web-vs").json()["vms"]] == ["web-vs-01"]
    gone = admin.get(f"/api/clusters/{esxi['vsan-1']}/vms/vm-9")
    assert gone.status_code == 404 and "its vCenter" in gone.json()["error"]
    (n,) = admin.get("/api/map/focus", params={"ref": f"v:{esxi['vsan-1']}:vm-1"}).json()["center"]["details"]["net"]
    assert (n["name"], n["vlan"], n["out"]["sw"], n["out"]["node"]) == ("pg-50", "50", "dvs-prod", "esx01.lab.test")


def test_a_vm_of_a_nutanix_cluster_on_esxi_has_its_port_group_and_its_addresses(admin, monkeypatch):
    """Nutanix describes such a card in other words (vmm.v4.esxi.config.Nic): no subnet id, the name of a port group, and ipAddressInfo."""
    import fakepc
    w = fakepc.Prisms().install(monkeypatch)
    u = fakepc.u
    w.pcs[fakepc.P1].put("ctrs", {"extId": u("ctr ang"), "containerExtId": u("ctr ang"), "name": "ang-ctr", "clusterExtId": u("angharad"), "isInternal": False, "maxCapacityBytes": 9 << 40})
    w.pcs[fakepc.P1].put("esx", {"extId": u("vm erp-01"), "name": "erp-01", "cluster": {"extId": u("angharad")}, "powerState": "ON", "numCpus": 4, "memorySizeBytes": 8 << 30, "categories": [],
                                 "nics": [{"backingInfo": {"macAddress": "50:6b:8d:00:00:01"}, "networkInfo": {"portGroupInfo": {"name": "pg-erp"}, "ipAddressInfo": {"ipv4Addresses": [{"value": "10.66.0.21", "prefixLength": 24}]}}},
                                          {"networkInfo": {"portGroupInfo": {"name": "pg-unknown"}}}],
                                 "disks": [{"diskAddress": {"busType": "SCSI", "index": 0}, "backingInfo": {"diskSizeBytes": 50 << 30, "storageContainer": {"extId": u("ctr ang")}}}]})
    r = admin.post("/api/subnets", json={"name": "ERP", "cidr": "10.66.0.0/24", "gw": "10.66.0.1", "vlan": "166", "who": "all", "groups": [], "user": "", "right": "take", "envs": [], "els": [], "ranges": []})
    assert r.status_code == 200, r.text
    with db.session() as s:
        v = Element(name="vc-x", kind="vCenter", meta={})
        s.add(v)
        s.flush()
        put_setting(s, vcenter.inv_key(v), {"hosts": [], "clusters": [{"id": "domain-c1", "name": "angharad", "storage": "Nutanix (AOS)"}], "pgs": [{"name": "pg-erp", "vlan": 166, "sw": "dvs-erp"}]})
        s.commit()
    ids = fakepc.lab(admin)
    vm = next(x for x in admin.get(f"/api/clusters/{ids['angharad']}/vms").json()["vms"] if x["n"] == "erp-01")
    assert vm["ips"] == ["10.66.0.21"] and vm["d"] == [["scsi.0", 50 << 30, "ang-ctr", ""]]
    assert vm["nics"] == [{"name": "pg-erp", "vlan": "166", "cidr": "10.66.0.0/24", "type": "Port group", "ips": ["10.66.0.21"], "sw": "dvs-erp"},
                          {"name": "pg-unknown", "vlan": "", "cidr": "", "type": "Port group", "ips": [], "sw": ""}]
    assert [x["vlan"] for x in vm["subs"]] == ["166", ""]
    page = admin.get(f"/api/clusters/{ids['angharad']}/vms/{vm['id']}").json()["subnets"]
    assert (page[0]["as"], page[0]["vlan"], page[0]["subnet"]["name"], page[0]["ip"]) == ("pg-erp", "166", "ERP", "10.66.0.21")
    assert sql("select host from ip_address where ip = '10.66.0.21'") == [("erp-01",)]  # in Network, under its name
