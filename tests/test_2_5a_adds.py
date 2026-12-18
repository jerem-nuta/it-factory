"""2.5a: a reading adds what it finds (Jerem, 18 December 13:39: "when we add a vcenter or prism central can you add all the elements that
you will get from the scan automaticaly ?"). The stand-ins are those of 2.0b, 2.1 and 2.4a: a Prism Central with two clusters, a vCenter with
a cluster on vSAN, a Nutanix cluster on ESXi and a host alone."""

import copy

import pytest
import test_2_0b_prism_import as base
import test_2_1_inventory as more
import test_2_4a_vcenter as vsphere
from conftest import audit, sql
from itfactory import prism, vcenter, web

ANNA, VORT, PW = base.ANNA, base.VORT, base.PW


def ext(id_, name, vlan, net, gw, nat):
    return {**more.subnet(id_, name, vlan, "", net, 24, gw), "isExternal": True, "isNatEnabled": nat}


@pytest.fixture
def pc(monkeypatch):
    """The Prism Central of 2.1, with a VPC: web-vpc behind NAT on ext-nat. Its answers can be changed by the test."""
    answers = copy.deepcopy(base.ANSWERS | more.MORE)
    nets = answers["/api/networking/v4.0/config/subnets"]["data"]
    nets[4] |= {"vpcReference": "vpc1"}
    nets.append(ext("s6", "ext-nat", 600, "10.60.0.0", "10.60.0.1", True))
    answers["/api/networking/v4.0/config/vpcs"] = base.page([{"extId": "vpc1", "name": "web-vpc", "externalSubnets": [{"subnetReference": "s6"}]}])

    def fetch(c, base_, path, auth, body=None):
        p = path.split("?")[0]
        if auth._auth_header != prism.httpx.BasicAuth("svc-prism-ro", PW)._auth_header:
            return 401, {}
        if body is not None:
            return (200, more.V3) if p == "/api/nutanix/v3/vms/list" and body.get("offset") == 0 else (404, {})
        out = answers.get(p)
        if out is None or "/stats/" in p:
            return 404, {}
        return (200, {"data": []}) if "$page=" in path and "$page=0" not in path else (200, out)
    monkeypatch.setattr(prism, "fetch", fetch)
    monkeypatch.setattr(web, "check_target", lambda url: None)
    return answers


def el(b, name):
    return next((x for x in b.state()["elements"] if x["name"] == name), None)


def first(admin, kind="prism", **body):
    b = {"fqdn": "pc01.lab.test", "ip": "10.10.10.40", "env": "Lab", "login": "svc-prism-ro", "password": PW} | body
    r = admin.post(f"/api/first-start/{kind}", json=b)
    assert r.status_code == 200, r.text
    return r.json()


def again(admin, i, kind="prism"):
    r = admin.post(f"/api/components/{i}/{kind}/read").json()
    assert r["ok"], r
    return [x for x in r["lines"] if x.startswith(("Added", "Not added"))]


def test_a_prism_central_added_in_first_start_brings_everything(admin, user, pc):
    v = first(admin)
    assert v["ok"], v
    said = [x for x in v["lines"] if x.startswith(("Added", "Not added"))]
    assert said == ["Added: anna, AHV cluster with 2 nodes and 2 CVMs", "Added: vortirgen, AHV cluster with 2 nodes and 2 CVMs",
                    "Added: 2 switches the hosts are plugged into: switch-10-0-0-2, tor-b",
                    "Added: 3 subnets, 1 other name for a subnet already there, 1 VLAN name, in Network",
                    "Added: external network ext-nat (10.60.0.0/24)", "Added: 1 overlay subnet in VPCs and overlay"], said
    st = admin.state()
    names = {x["name"]: x for x in st["elements"]}
    assert names["anna"]["env"] == "Lab" and names["anna-1"]["part"] == names["anna"]["id"] and names["vortirgen-2-cvm"]["kind"] == "CVM"
    # this same reading gave each new cluster its version, its VMs and its Prism Central
    assert names["anna"]["meta"]["pc"] == v["id"] and names["anna"]["meta"]["cap"]["vms"] == 2
    assert [x["n"] for x in admin.get(f"/api/clusters/{names['anna']['id']}/vms").json()["vms"]] == ["db-01", "web-01"]
    nets = {x["cidr"]: x for x in st["subnets"]}
    assert set(nets) == {"10.120.0.0/24", "10.130.0.0/24", "10.60.0.0/24"}
    assert nets["10.120.0.0/24"]["vlan"] == "120" and set(nets["10.120.0.0/24"]["els"]) == {names["anna"]["id"], names["vortirgen"]["id"]}
    # the addresses of its VMs are taken in the new subnets
    assert set(sql("select ip, host from ip_address where ip in ('10.120.0.11', '10.130.0.12')")) == {("10.120.0.11", "web-01"), ("10.130.0.12", "db-01")}
    assert sql("select name from vpc") == [("web-vpc",)] and sql("select name, nat from vpc_external") == [("ext-nat", True)]
    log = "\n".join(audit())
    assert all(x in log for x in ("Clusters added from Prism pc01", "Subnets added from Prism pc01", "Overlay subnets added from Prism pc01")) and PW not in log
    assert again(admin, v["id"]) == []  # nothing new: nothing said


def test_what_an_admin_deletes_stays_deleted_and_what_is_new_is_added(admin, pc):
    i = first(admin)["id"]
    vort = el(admin, "vortirgen")["id"]
    for x in [x for x in admin.state()["elements"] if x["part"] == vort] + [{"id": vort}]:
        assert admin.delete(f"/api/components/{x['id']}").status_code == 200
    sid = next(x["id"] for x in admin.state()["subnets"] if x["cidr"] == "10.130.0.0/24")
    assert admin.delete(f"/api/subnets/{sid}").status_code == 200
    assert again(admin, i) == [] and el(admin, "vortirgen") is None and len(admin.state()["subnets"]) == 2
    # a node and a subnet that were not there before
    pc["/api/clustermgmt/v4.0/config/hosts"]["data"].append(base.host("h-a3", "anna-3", ANNA, "10.10.10.13", "10.10.10.23", "10.10.9.13"))
    pc["/api/networking/v4.0/config/subnets"]["data"].append(more.subnet("s9", "shop-190", 190, ANNA, "10.190.0.0", 24, "10.190.0.1"))
    prism.run_all()  # the automatic scan does the same
    assert el(admin, "anna-3") and el(admin, "anna-3-cvm") and "10.190.0.0/24" in [x["cidr"] for x in admin.state()["subnets"]]
    assert el(admin, "vortirgen") is None
    # by hand, the admin can still take back what was deleted
    admin.post(f"/api/components/{i}/prism/clusters/add", json={"keys": [VORT]})
    assert el(admin, "vortirgen")
    # the component deleted: what it offered is forgotten
    assert admin.delete(f"/api/components/{i}").status_code == 200
    assert sql("select count(*) from setting where key like 'adds:%' or key like 'pcvpcs:%'") == [(0,)]


def test_what_cannot_be_added_is_said_once_and_tried_again(admin, pc):
    """A name already taken was one of those until 2.5c: the cluster comes in now (test_2_5c_fit.py)."""
    admin.post("/api/subnets", json={"name": "old", "cidr": "10.130.0.0/16", "vlan": "", "envs": [], "ranges": []})  # overlaps backup-130
    v = first(admin)
    bad = [x for x in v["lines"] if x.startswith("Not added")]
    assert bad == ["Not added: subnet backup-130 on anna: Overlaps old (10.130.0.0/16) in Network."]
    again(admin, v["id"])
    assert len([x for x in audit() if "Not added by the reading pc01" in x]) == 1
    admin.delete(f"/api/subnets/{next(x['id'] for x in admin.state()['subnets'] if x['name'] == 'old')}")
    assert "Added: 1 subnet, in Network" in again(admin, v["id"])


def test_without_the_tick_nothing_is_added(admin, pc):
    v = first(admin, add=False)
    assert v["ok"] and not any(x.startswith("Added") for x in v["lines"])
    assert "Not in Components yet: cluster anna (2 nodes); cluster Vortirgen (2 nodes). Look for clusters, nodes and CVMs to add them." in v["lines"]
    assert not el(admin, "anna") and not admin.state()["subnets"]
    # a Prism set before 2.5a to add its clusters at the automatic scan: its clusters only, until its form is saved again
    sql("update element set meta = jsonb_set(meta, '{prism,add}', 'true') where kind = 'Prism Central'")
    sql("update element set meta = meta #- '{prism,nets}' where kind = 'Prism Central'")
    assert again(admin, v["id"])[0].startswith("Added: anna") and not admin.state()["subnets"]


# ---------- vCenter

@pytest.fixture
def vc(monkeypatch):
    """The vCenter of 2.4a, with what 2.5a reads too: the masks and gateways of the hosts, the prefixes and the routes of the VMs."""
    ws, rest = copy.deepcopy(vsphere.WS), copy.deepcopy(vsphere.REST)
    for h in ws["hosts"].values():
        h["gw"] = "10.10.20.1"
        h["pgs"] += [{"name": "Management Network", "vlan": 20, "sw": "vSwitch0"}, {"name": "vmk-svm-iscsi-pg", "vlan": 0, "sw": "vSwitch0"}]
        h["vmks"][0] |= {"pg": "Management Network", "mask": "255.255.255.0"}
        h["vmks"][1] |= {"dvpg": "dvportgroup-40", "mask": "255.255.0.0"}
        h["vmks"].append({"dev": "vmk2", "ip": "192.168.5.1", "pg": "vmk-svm-iscsi-pg", "uses": [], "mask": "255.255.255.0"})
    ws["dvs"][0]["pgs"].append({"key": "dvportgroup-40", "name": "pg-vmotion", "vlan": 40, "trunk": [], "pvlan": None})
    ws["dvs"][0]["hosts"]["host-20"] = []
    rest["/api/vcenter/vm/vm-1/guest/networking/routes"] = [{"network": "10.120.0.0", "prefix_length": 24, "interface_index": 0},
                                                            {"network": "0.0.0.0", "prefix_length": 0, "gateway_address": "10.120.0.1", "interface_index": 0}]
    seen = {"ws": ws, "rest": rest, "calls": []}

    def fetch(c, base_, path, token="", method="GET", auth=None):
        seen["calls"].append(f"{method} {path}")
        if path == "/api/session":
            if method == "DELETE":
                return 204, {}
            return (201, "tok-123") if auth._auth_header == vcenter.httpx.BasicAuth("svc-vc-read", vsphere.PW)._auth_header else (401, {})
        body = rest.get(path)
        return (404, {}) if body is None or token != "tok-123" or method != "GET" else (200, body)
    monkeypatch.setattr(vcenter, "fetch", fetch)
    monkeypatch.setattr(vcenter, "ws_read", lambda *a: seen["ws"])
    monkeypatch.setattr(web, "check_target", lambda url: None)
    return seen


VC = {"fqdn": "vcenter01.lab.test", "ip": "10.10.20.5", "env": "Production", "login": "svc-vc-read", "password": vsphere.PW}


def test_a_vcenter_added_in_first_start_is_read_and_brings_everything(admin, vc):
    r = admin.post("/api/first-start/vcenter", json=VC | {"password": "wrong"})
    assert r.status_code == 400 and "vCenter refused the user name or the password" in r.json()["error"]
    assert not el(admin, "vcenter01") and not admin.state()["accounts"]  # nothing written
    v = first(admin, "vcenter", **VC)
    assert v["ok"], v
    said = [x for x in v["lines"] if x.startswith(("Added", "Not added"))]
    assert said == ["Added: esx99, ESXi host", "Added: vsphere-prod, VMware cluster with 2 ESXi hosts", "Added: 1 switch the hosts are plugged into: tor-a",
                    "Added: 3 subnets, 2 VLAN names, in Network"], said
    assert next(x for x in v["steps"] if x["id"] == "vcenter")["done"]
    prod, esx = el(admin, "vsphere-prod"), el(admin, "esx01")
    assert esx["part"] == prod["id"] and esx["kind"] == "ESXi host" and prod["env"] == "Production"
    assert esx["net"] == [{"name": "vSwitch0", "use": "Management", "bond": "", "mode": "Active-backup", "stop": True, "nics": [{"nic": "vmnic0", "sw": el(admin, "tor-a")["id"], "port": "Ethernet1/11"}]}]
    assert el(admin, "angharad") is None  # a Nutanix cluster on ESXi comes from its Prism Central
    nets = {x["cidr"]: x for x in admin.state()["subnets"]}
    assert {c: (x["name"], x["vlan"], x["gw"]) for c, x in nets.items()} == {"10.10.20.0/24": ("Management Network", "20", "10.10.20.1"), "10.40.0.0/16": ("pg-vmotion", "40", ""),
                                                                            "10.120.0.0/24": ("pg-120", "120", "10.120.0.1")}
    # its VMs at once, with their subnet, and the addresses taken there
    web01 = next(x for x in admin.get(f"/api/clusters/{prod['id']}/vms").json()["vms"] if x["n"] == "web-vs-01")
    assert web01["nics"][0]["cidr"] == "10.120.0.0/24"
    assert dict(sql("select ip, host from ip_address")) == {"10.10.20.5": "vcenter01", "10.120.0.51": "web-vs-01", "10.10.20.11": "esx01", "10.10.20.12": "esx02", "10.40.0.11": "esx01", "10.40.0.12": "esx02"}
    assert sql("select value->'list'->0->>'vlan', value->'list'->0->'names'->0->>'name' from setting where key = 'vlans'") == [("130", "pg-std-130")]
    assert "192.168.5.0/24" not in nets  # inside each Nutanix host
    assert vsphere.PW not in "\n".join(audit()) and again(admin, v["id"], "vcenter") == []


def test_a_new_esxi_host_joins_its_cluster(admin, vc):
    i = first(admin, "vcenter", **VC)["id"]
    vc["rest"]["/api/vcenter/host"].append({"host": "host-12", "name": "esx03.lab.test", "connection_state": "CONNECTED", "power_state": "POWERED_ON"})
    vc["rest"]["/api/vcenter/host?clusters=domain-c8"].append({"host": "host-12", "name": "esx03.lab.test"})
    vc["rest"]["/api/vcenter/vm?hosts=host-12"] = []
    vc["ws"]["hosts"]["host-12"] = vsphere.host("4", "10.10.20.13", "10.40.0.13", "Ethernet1/11")  # LLDP says a port that esx01 has already
    look = admin.post(f"/api/components/{i}/vcenter/read").json()
    assert "Added: esx03 in vsphere-prod" in look["lines"], look["lines"]
    esx = el(admin, "esx03")
    assert esx["part"] == el(admin, "vsphere-prod")["id"]
    assert [(n["sw"] != "", n["port"]) for v in esx["net"] for n in v["nics"]] == [(True, "")]  # the switch is kept, that port is left out
    assert any(x.startswith("To check: esx03 ") and "is already used by esx01" in x for x in look["lines"]), look["lines"]
    # deleted here: not added again by itself
    d = admin.delete(f"/api/components/{esx['id']}")
    assert d.status_code == 200, d.text
    assert again(admin, i, "vcenter") == [] and not el(admin, "esx03")
    row = next(x for x in admin.post(f"/api/components/{i}/vcenter/clusters").json()["clusters"] if x["name"] == "vsphere-prod")
    assert (row["state"], row["changes"]) == ("changes", ["New host esx03: 10.10.20.13"])  # Look for clusters still offers it
    assert admin.post(f"/api/components/{i}/vcenter/clusters/add", json={"keys": ["domain-c8"]}).status_code == 200 and el(admin, "esx03")


def test_names_vcenter_takes_and_components_do_not(admin, vc):
    vc["rest"]["/api/vcenter/cluster?datacenters=datacenter-1"][0]["name"] = "Cluster Prod 01"
    first(admin, "vcenter", **VC)
    assert el(admin, "cluster-prod-01")["kind"] == "VMware cluster"


def test_the_range_of_a_port_group():
    got = {"ws": {"hosts": {}, "dvs": []}, "gws": {"pg": "10.1.0.1"}, "vms": [{"nics": [{"net": "pg", "nets": ["10.1.0.0/24"]}]}, {"nics": [{"net": "pg", "nets": ["10.1.0.0/24", "10.9.0.0/24"]}]},
                                                                            {"nics": [{"net": "pg"}]}]}
    assert vcenter.ranges(got) == {"pg": {"cidr": "10.1.0.0/24", "gw": "10.1.0.1"}}  # the range most of its VMs have
    assert vcenter.span("10.1.0.5", 32) == "" and vcenter.span("10.1.0.5", None) == "" and vcenter.span("169.254.1.1", 16) == ""
    assert vcenter.span("10.1.0.5", "255.255.254.0") == "10.1.0.0/23"


# ---------- whatever happens, the reading is kept

def test_an_error_nobody_expected_undoes_its_part_only(admin, pc, monkeypatch):
    from itfactory.routes import inventory

    def odd(*a, **k):
        raise KeyError("a field this Prism Central does not send")
    with monkeypatch.context() as m:
        m.setattr(inventory, "add_rows", odd)
        v = first(admin)
    assert v["ok"], v
    said = [x for x in v["lines"] if x.startswith(("Added", "Not added"))]
    assert said[0].startswith("Added: anna") and said[-1] == ("Not added: its subnets and VPCs: an error that IT Factory did not expect. Send the lines of Maintenance, Logs at this time."), said
    assert el(admin, "anna")["meta"]["cap"]["vms"] == 2 and not admin.state()["subnets"] and sql("select count(*) from vpc") == [(0,)]
    assert again(admin, v["id"])[0].startswith("Added: 3 subnets")  # corrected by an update: the next reading adds what was left


def test_a_fresh_server_filled_by_the_emergency_account(maint, pc, vc):
    """His first day with 2.5: the only account there is, First start, a Prism Central then a vCenter."""
    v = first(maint)
    assert v["ok"] and el(maint, "anna") and len(maint.state()["subnets"]) == 3
    v = first(maint, "vcenter", **VC)
    assert v["ok"] and el(maint, "vsphere-prod") and not [x for x in v["lines"] if x.startswith("Not added")], v["lines"]
    nets = {x["cidr"]: x for x in maint.state()["subnets"]}
    assert len(nets["10.120.0.0/24"]["els"]) == 3  # the same network, on both Nutanix clusters and on the VMware one


# ---------- the floating IPs (Jerem, 18 December 15:26: "Why not import ?")
FIPS = "/api/networking/v4.0/config/floating-ips"


def fip(id_, ext_, **more_):
    return {"extId": id_, "name": id_, "floatingIp": {"ipv4": {"value": ext_, "prefixLength": 32}}, "externalSubnetReference": "s6", **more_}


def to_ip(ip):
    return {"association": {"$objectType": "networking.v4.config.PrivateIpAssociation", "vpcReference": "vpc1", "privateIp": {"ipv4": {"value": ip}}}, "vpcReference": "vpc1"}


@pytest.fixture
def fips(pc):
    """Two VMs of web-vpc: one floating IP to the card of the first, one to the address of the second, one that goes nowhere."""
    vms = pc["/api/vmm/v4.0/ahv/config/vms"]["data"]
    card = lambda i, ip: {"extId": i, "networkInfo": {"subnet": {"extId": "s5"}, "ipv4Config": {"ipAddress": {"value": ip}}}}  # noqa: E731
    vms[0].setdefault("nics", []).append(card("card-web", "192.168.10.11"))
    vms[2].setdefault("nics", []).append(card("card-app", "192.168.10.21"))
    nic = {"association": {"$objectType": "networking.v4.config.VmNicAssociation", "vmNicReference": "card-web", "vpcReference": "vpc1"}, "vpcReference": "vpc1", "vmNicReference": "card-web"}
    pc[FIPS] = base.page([fip("f2", "10.60.0.21", **nic), fip("f1", "10.60.0.20", **to_ip("192.168.10.21"), floatingIpValue="10.60.0.20"), fip("f3", "10.60.0.22")])
    return pc


def mine(admin):
    return {f["ext"]: (f["int"], f["vm"]) for v in admin.state()["vpc"]["list"] for f in v["fips"]}


def test_floating_ips_come_with_their_vpc(admin, fips):
    v = first(admin)
    assert "Added: 2 floating IPs in VPCs and overlay" in v["lines"], v["lines"]
    assert mine(admin) == {"10.60.0.20": ("192.168.10.21", "app-01"), "10.60.0.21": ("192.168.10.11", "web-01")}
    assert any("Floating IPs added from Prism pc01" in x and "10.60.0.20 to 192.168.10.21 in web-vpc" in x for x in audit())
    assert not sql("select 1 from setting where cast(value as text) like '%card-web%'")  # the card is used, not kept
    assert again(admin, v["id"]) == []
    # one goes to another VM now, one more is there, and one cannot be one of ext-nat
    fips[FIPS]["data"] = [fip("f2", "10.60.0.21", **to_ip("192.168.10.21")), fip("f1", "10.60.0.20", **to_ip("192.168.10.21")), fip("f4", "10.60.0.23", **to_ip("192.168.10.11")),
                          fip("f5", "10.99.0.5", **to_ip("192.168.10.11"))]
    assert again(admin, v["id"]) == ["Added: 1 floating IP in VPCs and overlay", "Not added: floating IP 10.99.0.5 of web-vpc: 10.99.0.5 is not in ext-nat 10.60.0.0/24."]
    assert mine(admin)["10.60.0.21"] == ("192.168.10.11", "web-01")  # a reading changes nothing by itself
    rows = {f["ext"]: f for f in admin.get("/api/vpcs/prism").json()["fips"]}
    assert rows["10.60.0.21"]["old"] and rows["10.60.0.21"]["what"] == "Goes to 192.168.10.21 (app-01) in Prism, and to 192.168.10.11 (web-01) here."
    r = admin.post("/api/vpcs/prism/add", json={"keys": [f["key"] for f in rows.values()]}).json()
    assert r["fips"] == ["10.60.0.21 to 192.168.10.21 in web-vpc"] and len(r["refused"]) == 1 and mine(admin)["10.60.0.21"] == ("192.168.10.21", "app-01")


def test_a_floating_ip_deleted_here_stays_deleted_until_it_goes_somewhere_else(admin, fips):
    i = first(admin)["id"]
    sql("update vpc set fips = '[]'")
    assert again(admin, i) == [] and mine(admin) == {}
    fips[FIPS]["data"] = [fip("f1", "10.60.0.20", **to_ip("192.168.10.11"))]
    assert again(admin, i) == ["Added: 1 floating IP in VPCs and overlay"] and mine(admin) == {"10.60.0.20": ("192.168.10.11", "web-01")}
    # a reading that could not read them keeps the ones of the last reading
    del fips[FIPS]
    assert again(admin, i) == [] and [f["ext"] for v in sql("select value from setting where key like 'pcvpcs:%'")[0][0]["vpcs"] for f in v["fips"]] == ["10.60.0.20"]


def test_floating_ips_by_hand_with_the_subnet_of_their_vpc(admin, user, fips):
    first(admin, add=False)
    got = admin.get("/api/vpcs/prism").json()
    assert [f["what"] for f in got["fips"]] == ["Goes to 192.168.10.21 (app-01). With web-vpc, once it is here.", "Goes to 192.168.10.11 (web-01). With web-vpc, once it is here."]
    keys = [r["key"] for r in got["rows"]] + [f["key"] for f in got["fips"]]
    assert user.post("/api/vpcs/prism/add", json={"keys": keys}).status_code == 403
    # no external network here yet: the subnet is added, the floating IPs are refused, with the reason
    r = admin.post("/api/vpcs/prism/add", json={"keys": keys}).json()
    assert r["added"] == ["web-tier 192.168.10.0/24 in web-vpc"] and r["fips"] == [] and r["refused"][0] == "floating IP 10.60.0.20 of web-vpc: choose the external network first."
    assert admin.post("/api/vpcs/prism/add", json={"keys": keys}).status_code == 400
