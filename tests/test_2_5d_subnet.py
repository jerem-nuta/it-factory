"""2.5d, New subnet after Jerem's test of 18 December: the virtual switches listed at once (20:40, 20:42, 20:44), the clusters of vCenter
(standard vSwitch and dvSwitch), no range without IPAM, external connectivity for VPCs, VLAN basic networking (20:45).

On the two stand-in Prism Centrals (fakepc.py) and on a stand-in vCenter that answers with the types of pyVmomi (fakevc.py)."""

import fakepc
import fakevc
import pytest
from conftest import audit, sql
from itfactory import itops, itopsvc, prismwrite
from pyVmomi import vim

u = fakepc.u


@pytest.fixture
def w(monkeypatch):
    monkeypatch.setattr(itops, "INLINE", True)
    return fakepc.Prisms().install(monkeypatch)


@pytest.fixture
def v(monkeypatch):
    return fakevc.lab_vcenter().install(monkeypatch)


@pytest.fixture
def lab(w, v, admin):
    ids = fakepc.lab(admin)
    ids["vcw"] = admin.post("/api/accounts", json={"name": fakevc.WRITER, "desc": "Writes in vCenter", "passwords": {"": "Vc-Passw0rd-7"}}).json()["id"]
    assert admin.put("/api/itops/settings", json={"acc": ids["write"], "accVc": ids["vcw"], "approve": {}}).status_code == 200
    ids |= fakevc.components(admin, ids["read"])
    v.calls.clear()
    return ids


def look(b, **body):
    r = b.post("/api/itops/look", json={"op": "subnet", "name": "shop", "vlan": "146", "who": "admins", **body})
    assert r.status_code == 200, r.text
    return r.json()


def go(b, op="subnet", ok=200, **body):
    r = b.post("/api/itops/changes", json={"op": op, **({"name": "shop", "vlan": "146", "who": "admins"} if op == "subnet" else {}), **body})
    assert r.status_code == ok, r.text[:500]
    return b.get("/api/itops/changes/" + r.json()["change"]).json() if ok == 200 else r.json()["error"]


# ---------- AHV

def test_the_switches_are_listed_without_the_form(lab, admin, user, w):
    d = admin.get("/api/itops/switches").json()
    anna = d["clusters"][lab["anna"]]
    assert [(x["name"], x["default"]) for x in anna["switches"]] == [("vs0", True), ("vs1", False)] and anna["err"] == ""
    assert {lab[n] for n in ("anna", "vortirgen", "blanchefleur", "angharad", "vsphere-dmz")} <= set(d["clusters"]) and d["accVc"] is True
    dmz = d["clusters"][lab["vsphere-dmz"]]["switches"]
    assert {(x["name"], x["kind"], x["on"], x["of"]) for x in dmz} == {("vSwitch0", "standard", 3, 3), ("dvs-prod", "distributed", 3, 3), ("vSwitch1", "standard", 2, 3)}
    assert [(x["name"], x["kind"], x["vcName"]) for x in d["vmware"]] == [("angharad", "Nutanix ESXi cluster", "vcenter"), ("vsphere-dmz", "VMware cluster", "vcenter")]
    ang = d["clusters"][lab["angharad"]]["switches"]  # tied to its vCenter by its hosts; vSwitchNutanix is never offered
    assert {(x["name"], x["out"]) for x in ang} == {("vSwitch0", True), ("dvs-prod", True), ("vSwitch-inside", False)} and ang[-1]["name"] == "vSwitch-inside"
    assert user.get("/api/itops/switches").status_code == 403
    # a Prism Central that does not answer says it on its own clusters; the others are there
    w.down.add(fakepc.P1)
    d = admin.get("/api/itops/switches").json()["clusters"]
    assert d[lab["anna"]]["switches"] == [] and "pc-anna" in d[lab["anna"]]["err"] and d[lab["vortirgen"]]["switches"]


def test_a_cluster_left_out_of_the_list_is_asked_alone():
    """Prism Central gives the virtual switches of some clusters only: the header X-Cluster-Id asks for the others."""
    seen = []

    def get(method, path, body=None, headers=None):
        one = (headers or {}).get("X-Cluster-Id")
        seen.append(one)
        rows = {None: [{"extId": "s0", "name": "vs0", "isDefault": True, "clusters": [{"extId": "c1"}]}], "c2": [{"extId": "s9", "name": "vs0", "isDefault": True}, {"extId": "s8", "name": "vs1"}]}
        return 200, {"data": rows.get(one, [])}, {}
    got = prismwrite.switches(get, ["c1", "c2"])
    assert seen == [None, "c2"] and [(x["name"], sorted(x["clusters"])) for x in got] == [("vs0", ["c1"]), ("vs0", ["c2"]), ("vs1", ["c2"])]


def test_without_ipam_a_name_and_a_vlan_are_enough(lab, admin, w):
    p = look(admin, ipam=False, clusters=[{"cl": lab["anna"], "vs": u("vs1 anna")}, {"cl": lab["vortirgen"]}])
    assert p["errors"] == [] and [s["title"] for s in p["steps"]] == ["Create shop on anna", "Create shop on vortirgen", "Add its name to Network"]
    assert p["steps"][0]["detail"] == "VLAN 146 on vs1, no IPAM"
    x = go(admin, ipam=False, clusters=[{"cl": lab["anna"], "vs": u("vs1 anna")}, {"cl": lab["vortirgen"]}])
    assert x["st"] == "done", x["steps"]
    made = w.pcs[fakepc.P1].named("subnets", "shop")
    assert made["networkId"] == 146 and made["virtualSwitchReference"] == u("vs1 anna") and not {"ipConfig", "isExternal", "isAdvancedNetworking"} & set(made)
    vlans = sql("select value from setting where key = 'vlans'")[0][0]["list"]
    assert next(v for v in vlans if v["vlan"] == "146")["names"] == [{"name": "shop", "clname": "anna", "cl": lab["anna"]}, {"name": "shop", "clname": "vortirgen", "cl": lab["vortirgen"]}]
    assert "Give the range" in admin.post("/api/itops/look", json={"op": "subnet", "name": "x", "vlan": "147", "ipam": True, "clusters": [{"cl": lab["anna"]}]}).json()["error"]
    # with a range and no IPAM: the range stays here, Prism Central gets a VLAN alone
    x = go(admin, name="docs", vlan="148", ipam=False, cidr="10.68.48.0/24", gw="10.68.48.1", clusters=[{"cl": lab["anna"]}])
    assert x["st"] == "done" and "ipConfig" not in w.pcs[fakepc.P1].named("subnets", "docs") and sql("select gw from subnet where name = 'docs'") == [("10.68.48.1",)]
    # with IPAM and no pool: the range and the gateway, no poolList
    x = go(admin, name="nopool", vlan="149", ipam=True, cidr="10.68.49.0/24", gw="10.68.49.1", clusters=[{"cl": lab["anna"]}])
    ip = w.pcs[fakepc.P1].named("subnets", "nopool")["ipConfig"][0]["ipv4"]
    assert x["st"] == "done" and "poolList" not in ip and ip["defaultGatewayIp"] == {"value": "10.68.49.1"}


def test_a_vlan_goes_from_0_to_4094(lab, admin, w):
    bad = lambda v: admin.post("/api/itops/look", json={"op": "subnet", "name": "x", "vlan": v, "ipam": False, "clusters": [{"cl": lab["anna"]}]}).json().get("error", "")  # noqa: E731
    assert all("from 1 to 4094" in bad(v) for v in ("4095", "54835", "-1", "abc", "")) and bad("4094") == ""
    x = go(admin, name="native", vlan="0", ipam=False, cidr="10.68.50.0/24", clusters=[{"cl": lab["anna"]}])
    assert x["st"] == "done" and w.pcs[fakepc.P1].named("subnets", "native")["networkId"] == 0 and sql("select vlan from subnet where name = 'native'") == [("",)]


def test_external_connectivity_for_vpcs(lab, admin, w):
    """The window Create Subnet: External Connectivity for VPCs, with NAT or without; its range, its gateway and its pool are needed."""
    net = {"name": "ext-nat", "vlan": "201", "cidr": "10.68.201.0/24", "gw": "10.68.201.1", "ext": True}
    err = lambda **k: admin.post("/api/itops/look", json={"op": "subnet", **net, "clusters": [{"cl": lab["anna"]}], **k}).json().get("error", "")  # noqa: E731
    assert "first address of the pool" in err() and "not with VLAN basic networking" in err(adv="basic")
    assert "for AHV clusters: untick vsphere-dmz" in err(clusters=[{"cl": lab["vsphere-dmz"], "vs": "standard|vSwitch0"}])
    one = [{"cl": lab["anna"], "from": "10.68.201.10", "to": "10.68.201.99"}]
    x = go(admin, **net, nat=True, clusters=one)
    made = w.pcs[fakepc.P1].named("subnets", "ext-nat")
    assert x["st"] == "done" and (made["isExternal"], made["isNatEnabled"]) == (True, True) and "external connectivity for VPCs, with NAT" in x["steps"][0]["detail"]
    assert sql("select name, vlan, nat from vpc_external") == [("ext-nat", "201", True)] and sql("select count(*) from subnet where name = 'ext-nat'") == [(0,)]
    x = go(admin, **net | {"name": "ext-bgp", "vlan": "202", "cidr": "10.68.202.0/24", "gw": "10.68.202.1"}, nat=False, adv="controller", clusters=[{"cl": lab["anna"], "from": "10.68.202.10", "to": "10.68.202.99"}])
    made = w.pcs[fakepc.P1].named("subnets", "ext-bgp")
    assert x["st"] == "done" and (made["isNatEnabled"], made["isAdvancedNetworking"]) == (False, True) and len(sql("select name from vpc_external")) == 2
    # VLAN basic networking, for VMs
    go(admin, name="basic", vlan="203", ipam=False, adv="basic", clusters=[{"cl": lab["anna"]}])
    assert w.pcs[fakepc.P1].named("subnets", "basic")["isAdvancedNetworking"] is False


def test_the_same_vlan_on_another_virtual_switch_is_another_network(lab, admin, w):
    assert "VLAN 141 is already on anna (vs0), as prod-web" in look(admin, vlan="141", ipam=False, clusters=[{"cl": lab["anna"]}])["errors"][0]
    p = look(admin, vlan="141", ipam=False, clusters=[{"cl": lab["anna"], "vs": u("vs1 anna")}])
    assert p["errors"] == [] and any("on another virtual switch" in t for _k, t in p["checks"])


# ---------- vCenter

STD, DVS = "standard|vSwitch0", "distributed|dvs-prod"


def test_a_port_group_on_every_host_of_a_standard_switch(lab, admin, v):
    one = [{"cl": lab["vsphere-dmz"], "vs": STD}]
    p = look(admin, ipam=False, clusters=one)
    assert p["errors"] == [] and p["steps"][0] == {"title": "Create shop on vsphere-dmz", "detail": "Port group, VLAN 146, on vSwitch0 of its 3 hosts", "gate": False}
    assert v.calls == [] and set(v.login) == {"svc-itf-read", fakevc.WRITER}  # the check writes nothing, and the two accounts stay apart
    x = go(admin, ipam=False, clusters=one)
    assert x["st"] == "done" and x["steps"][0]["note"] == "Created on vSwitch0 of esx-dmz-1.lab.test, esx-dmz-2.lab.test and esx-dmz-3.lab.test."
    assert x["accNames"] == [fakevc.WRITER]  # the page of the change names the account of vCenter alone
    assert all(v.names(f"host-1{n}")["shop"] == 146 for n in (1, 2, 3)) and "shop" not in v.names("host-21")
    log = audit()
    assert any(" vCenter step written CHG-0001, step 1: Create shop on vsphere-dmz" in a for a in log) and any(" vCenter read vcenter" in a for a in log)  # read again after it
    assert "Vc-Passw0rd-7" not in " ".join(log)
    vlans = sql("select value from setting where key = 'vlans'")[0][0]["list"]
    assert any(a["cl"] == lab["vsphere-dmz"] and a["name"] == "shop" for x in vlans if x["vlan"] == "146" for a in x["names"])


def test_what_stops_a_port_group(lab, admin, v):
    bad = lambda **k: look(admin, **{"ipam": False, "clusters": [{"cl": lab["vsphere-dmz"], "vs": STD}], **k})  # noqa: E731
    assert "esx-dmz-3.lab.test has no vSwitch named vSwitch1" in bad(clusters=[{"cl": lab["vsphere-dmz"], "vs": "standard|vSwitch1"}])["errors"][0]
    assert "has a port group named pg-dmz-160 already, with VLAN 160" in bad(name="pg-dmz-160", vlan="146")["errors"][0]
    assert any("VLAN 160 is already on vSwitch0, as pg-dmz-160" in t for _k, t in bad(vlan="160")["checks"]) and bad(vlan="160")["errors"] == []
    v.down.add("host-12")
    assert "esx-dmz-2.lab.test does not answer vcenter" in bad()["errors"][0]
    v.down.clear()
    r = admin.post("/api/itops/look", json={"op": "subnet", "name": "shop", "vlan": "146", "ipam": False, "clusters": [{"cl": lab["vsphere-dmz"]}]})
    assert "Choose the switch of vsphere-dmz" in r.json()["error"]


def test_a_host_that_refuses_stops_it_and_the_next_press_goes_on(lab, admin, v):
    one = [{"cl": lab["vsphere-dmz"], "vs": STD}]
    v.fail[("networkSystem-host-12", "AddPortGroup")] = vim.fault.HostConfigFault(msg="The host is busy")
    v.fail[("networkSystem-host-12", "addPortGroup")] = vim.fault.HostConfigFault(msg="The host is busy")
    x = go(admin, ipam=False, clusters=one)
    assert x["st"] == "stopped" and x["steps"][0]["note"] == "esx-dmz-2.lab.test: vCenter refused: The host is busy. It is created on esx-dmz-1.lab.test."
    v.fail.clear()
    assert admin.post(f"/api/itops/changes/{x['id']}/again").status_code == 200
    y = admin.get(f"/api/itops/changes/{x['id']}").json()
    assert y["st"] == "done" and "esx-dmz-1.lab.test had it" in y["steps"][0]["note"]
    v.no_right.add("Host.Config.Network")
    x = go(admin, name="other", vlan="147", ipam=False, clusters=one)
    assert "the account needs Host, Configuration, Network configuration" in x["steps"][0]["note"]


def test_one_port_group_on_a_distributed_switch_for_two_clusters(lab, admin, v):
    both = [{"cl": lab["vsphere-dmz"], "vs": DVS}, {"cl": lab["angharad"], "vs": DVS}, {"cl": lab["anna"]}]
    p = look(admin, ipam=False, clusters=both)
    assert p["errors"] == [] and [s["title"] for s in p["steps"]] == ["Create shop on anna", "Create shop on vsphere-dmz and angharad", "Add its name to Network"]
    x = go(admin, ipam=False, clusters=both)
    assert x["st"] == "done", [s["note"] for s in x["steps"]]
    assert x["accNames"] == ["svc-itf-write", fakevc.WRITER]
    assert x["steps"][1]["note"] == "Created on dvs-prod, for its 5 hosts." and len(v.calls) == 1, v.calls
    made = next(g for g in v.dvs[0].portgroup if g.name == "shop")
    assert made.config.defaultPortConfig.vlan.vlanId == 146
    assert go(admin, ipam=False, name="shop", vlan="146", clusters=both[:1])["steps"][0]["note"] == "shop is on dvs-prod already."
    assert "dvs-prod has a port group named dv-web-141 already, with VLAN 141" in look(admin, name="dv-web-141", ipam=False, clusters=both[:1])["errors"][0]


def test_the_account_of_vcenter_is_its_own(lab, admin, v, user):
    assert admin.put("/api/itops/settings", json={"acc": lab["write"], "accVc": "", "approve": {}}).status_code == 200
    p = look(admin, ipam=False, clusters=[{"cl": lab["vsphere-dmz"], "vs": STD}])
    assert p["errors"] == ["Choose the account that writes in vCenter first: IT operations, Settings."] and admin.get("/api/itops/switches").json()["accVc"] is False
    assert admin.put("/api/itops/settings", json={"acc": lab["write"], "approve": {}}).json()["itops"]["accVc"] == ""  # not said: unchanged
    t = lambda: admin.post("/api/itops/settings/test", json={"acc": lab["vcw"], "vc": True}).json()["rows"]  # noqa: E731
    assert t() == [{"pc": "vcenter", "ok": True, "said": "Signs in, and may create and delete port groups."}]
    v.no_right |= {"DVPortgroup.Create"}
    assert t()[0]["said"] == "Signs in, but it needs also: dvPort group, Create." and v.calls == []
    assert any("IT operations settings changed the account that writes in vCenter" in a for a in audit())
    assert user.post("/api/itops/settings/test", json={"acc": lab["vcw"], "vc": True}).status_code == 403


# ---------- and their delete

def test_the_port_groups_of_a_subnet_are_deleted_too(lab, admin, v):
    r = admin.post("/api/subnets", json={"name": "dmz", "cidr": "10.68.60.0/26", "gw": "", "vlan": "160", "who": "all", "groups": [], "user": "", "right": "take", "envs": [], "els": [lab["vsphere-dmz"]], "ranges": []})
    assert r.status_code == 200
    i = sql("select id from subnet where name = 'dmz'")[0][0]
    row = admin.get(f"/api/itops/places?ids={i}").json()["rows"][0]
    g = next(p for p in row["places"] if p["what"] == "group")
    assert (g["clName"], g["on"], g["why"], g["vms"]) == ("pg-dmz-160 on vSwitch0", "vCenter vcenter, standard switch, 5 hosts", "1 VM uses it", ["dmz-proxy-01"])
    item = [{"what": "group", "pc": g["pc"], "id": g["id"]}]
    p = admin.post("/api/itops/look", json={"op": "clean", "items": item}).json()
    assert "The port group pg-dmz-160 stays on vcenter. In vcenter, 1 VM has a card on pg-dmz-160: dmz-proxy-01." in p["errors"][0]
    v.vms = [x for x in v.vms if x[2] != "pg-dmz-160"]
    x = go(admin, op="clean", items=item, net=[i], anyway=True, typed="delete 2", why="Old.")
    assert x["st"] == "done", x
    assert all("pg-dmz-160" not in v.names(f"host-{n}") for n in (11, 12, 13, 21, 22)) and sql("select count(*) from subnet where name = 'dmz'") == [(0,)]
    r = admin.post(f"/api/itops/changes/{x['id']}/recreate")
    assert r.status_code == 200, r.text
    assert v.names("host-13")["pg-dmz-160"] == 160 and sql("select els from subnet where name = 'dmz'") == [([lab["vsphere-dmz"]],)]


def test_an_address_of_the_hosts_keeps_a_port_group(lab, admin, v):
    with pytest.raises(itopsvc.Refused, match="vmk0 of"):
        itopsvc.Vc(v.content, vim, "vcenter").remove({"kind": "standard", "name": "Management Network", "vlan": "0", "sw": "vSwitch0"})
    vc = itopsvc.Vc(v.content, vim, "vcenter")
    with pytest.raises(itopsvc.Refused, match="dmz-web-01 uses it now"):
        vc.remove({"kind": "distributed", "name": "dv-web-141", "vlan": "141", "sw": "dvs-prod"})
    v.vms.clear()
    assert vc.remove({"kind": "distributed", "name": "dv-web-141", "vlan": "141", "sw": "dvs-prod"})["state"] == "done" and not v.dvs[0].portgroup
