"""2.4a: reading vCenter (Jerem, 16 December 15:41 and 15:44; in 2.4a, 17 December 14:00), against a stand-in vCenter 8.0.

REST answers like vSphere 8.0 U3 (/api/session, /api/vcenter/...); the Web Services part (pyVmomi) is replaced by what it gives:
the switches, port groups and VLANs, the physical cards with their LLDP neighbour, the VMkernel adapters, the datastores.
vsphere-prod runs on vSAN with two hosts; angharad is a Nutanix cluster on ESXi (NFS from its CVM); esx99 stands alone.
"""

import pytest
from conftest import audit, sql
from itfactory import vcenter, web

PW = "vc-read-password"
GB = 1024 ** 3
HOSTS = {"host-10": ("esx01.lab.test", "domain-c8"), "host-11": ("esx02.lab.test", "domain-c8"), "host-20": ("angharad-1.lab.test", "domain-c9"), "host-30": ("esx99.lab.test", "")}
VMS = {"vm-1": ("web-vs-01", "host-10", "POWERED_ON"), "vm-2": ("db-vs-01", "host-11", "POWERED_OFF"), "vm-3": ("NTNX-angharad-1-CVM", "host-20", "POWERED_ON")}
REST = {
    "/api/appliance/system/version": {"version": "8.0.3.00400", "build": "24322831"},
    "/api/vcenter/datacenter": [{"datacenter": "datacenter-1", "name": "DC1"}],
    "/api/vcenter/cluster?datacenters=datacenter-1": [{"cluster": "domain-c8", "name": "vsphere-prod", "ha_enabled": True, "drs_enabled": True},
                                                      {"cluster": "domain-c9", "name": "angharad", "ha_enabled": True, "drs_enabled": False}],
    "/api/vcenter/host": [{"host": h, "name": n, "connection_state": "CONNECTED", "power_state": "POWERED_ON"} for h, (n, _) in HOSTS.items()],
    "/api/vcenter/network": [{"network": "dvportgroup-21", "name": "pg-120", "type": "DISTRIBUTED_PORTGROUP"},
                             {"network": "network-5", "name": "VM Network", "type": "STANDARD_PORTGROUP"}],
    "/api/vcenter/vm": [{"vm": v, "name": n, "power_state": p, "cpu_count": 2, "memory_size_MiB": 4096} for v, (n, _, p) in VMS.items()],
    "/api/vcenter/vm/vm-1": {"name": "web-vs-01", "guest_OS": "RHEL_9_64",
                             "nics": {"4000": {"mac_address": "00:50:56:aa:bb:01", "backing": {"network": "dvportgroup-21", "type": "DISTRIBUTED_PORTGROUP"}}},
                             "disks": {"2000": {"label": "Hard disk 1", "capacity": 40 * GB, "backing": {"vmdk_file": "[vsanDatastore] web-vs-01/web-vs-01.vmdk"}}}},
    "/api/vcenter/vm/vm-1/guest/networking/interfaces": [{"mac_address": "00:50:56:AA:BB:01", "ip": {"ip_addresses": [{"ip_address": "10.120.0.51", "prefix_length": 24},
                                                                                                                       {"ip_address": "fe80::1", "prefix_length": 64}]}}],
    "/api/vcenter/vm/vm-2": {"name": "db-vs-01", "guest_OS": "WINDOWS_SERVER_2022", "nics": {}, "disks": {}},
} | {f"/api/vcenter/host?clusters={c}": [{"host": h, "name": n} for h, (n, cl) in HOSTS.items() if cl == c] for c in ("domain-c8", "domain-c9")} \
  | {f"/api/vcenter/vm?hosts={h}": [{"vm": v, "name": n} for v, (n, hh, _) in VMS.items() if hh == h] for h in HOSTS}


def vmk(dev, ip, *uses):
    return {"dev": dev, "ip": ip, "pg": "", "uses": list(uses)}


def host(n, mgmt, vmo, peer_port):
    return {"version": "8.0.3", "build": "24280767", "vendor": "Dell Inc.", "model": "PowerEdge R760", "serial": "SN" + n, "cores": 32, "mem": 512 * GB, "maint": False,
            "pnics": [{"dev": "vmnic0", "speed": 25000, "mac": "", "peer": {"sw": "tor-a", "port": peer_port, "ip": "10.0.0.2", "via": "LLDP"}},
                      {"dev": "vmnic1", "speed": 25000, "mac": ""}],
            "vss": [{"name": "vSwitch0", "mtu": 1500, "nics": ["vmnic0"]}], "pgs": [{"name": "VM Network", "vlan": 0, "sw": "vSwitch0"},
                                                                                {"name": "pg-std-130", "vlan": 130, "sw": "vSwitch0"}],
            "vmks": [vmk("vmk0", mgmt, "Management"), vmk("vmk1", vmo, "vMotion")]}


WS = {"clusters": {"domain-c8": {"name": "vsphere-prod", "ds": [{"name": "vsanDatastore", "type": "vsan", "cap": 40000 * GB, "free": 20000 * GB, "shared": True, "nas": ""}]},
                   "domain-c9": {"name": "angharad", "ds": [{"name": "ctr-default", "type": "NFS", "cap": 9000 * GB, "free": 1000 * GB, "shared": True, "nas": "192.168.5.2"}]}},
      "hosts": {"host-10": host("1", "10.10.20.11", "10.40.0.11", "Ethernet1/11"), "host-11": host("2", "10.10.20.12", "10.40.0.12", "Ethernet1/12"),
                "host-20": host("3", "10.10.30.11", "10.40.1.11", "Ethernet1/21")},
      "dvs": [{"name": "dvs-prod", "mtu": 9000, "version": "8.0.3", "uplinks": 2, "hosts": {"host-10": ["vmnic1"], "host-11": ["vmnic1"]},
               "pgs": [{"name": "pg-120", "vlan": 120, "trunk": [], "pvlan": None}, {"name": "pg-trunk", "vlan": None, "trunk": [[100, 199]], "pvlan": None}]}]}


@pytest.fixture
def vc(monkeypatch):
    seen = {"calls": [], "ws": dict(WS), "wsErr": None}

    def fetch(c, base, path, token="", method="GET", auth=None):
        seen["calls"].append(f"{method} {path}")
        if path == "/api/session":
            if method == "POST":
                ok = auth is not None and auth._auth_header == vcenter.httpx.BasicAuth("svc-vc-read", PW)._auth_header
                return (201, "tok-123") if ok else (401, {})
            return 204, {}
        if token != "tok-123":
            return 401, {}
        if method != "GET":
            return 405, {}
        body = REST.get(path)
        return (404, {}) if body is None else (200, body)

    def ws_read(url, login, password, cas):
        if seen["wsErr"]:
            raise vcenter.Refused(seen["wsErr"])
        return seen["ws"]
    monkeypatch.setattr(vcenter, "fetch", fetch)
    monkeypatch.setattr(vcenter, "ws_read", ws_read)
    monkeypatch.setattr(web, "check_target", lambda url: None)
    return seen


def setup(admin, pw=PW):
    vid = admin.post("/api/components", json={"name": "vcenter01", "kind": "vCenter", "fqdns": ["vcenter01.lab.test"], "ips": ["10.10.20.5"]}).json()["id"]
    acc = admin.post("/api/accounts", json={"name": "svc-vc-read", "passwords": {"": pw}}).json()["id"]
    r = admin.put(f"/api/components/{vid}/vcenter", json={"url": "https://vcenter01.lab.test", "acc": acc, "env": "", "on": True})
    assert r.status_code == 200, r.text
    return vid, r.json()


def el(b, name):
    return next((x for x in b.state()["elements"] if x["name"] == name), None)


def test_a_reading_keeps_clusters_hosts_switches_and_storage(admin, vc):
    vid, r = setup(admin)
    assert r["ok"], r
    assert r["lines"][:4] == ["2 cluster(s)", "4 host(s)", "4 port group(s)", "3 VM(s)"]
    x = el(admin, "vcenter01")["meta"]["vc"]
    assert (x["version"], x["err"]) == ("8.0.3.00400", "") and x["calls"] > 10 and "PASSWORD" not in str(x).upper()
    with __import__("itfactory").db.session() as s:
        inv = vcenter.get_setting(s, vcenter.inv_key(vid), None)
    cls = {c["name"]: c for c in inv["clusters"]}
    assert (cls["vsphere-prod"]["storage"], cls["angharad"]["storage"]) == ("vSAN", "Nutanix (AOS)")
    esx01 = next(h for h in inv["hosts"] if h["name"] == "esx01.lab.test")
    assert (esx01["mgmt"], esx01["model"], esx01["pnics"][0]["peer"]["port"]) == ("10.10.20.11", "PowerEdge R760", "Ethernet1/11")
    assert next(h for h in inv["hosts"] if h["name"] == "angharad-1.lab.test")["cvm"] is True
    assert [d["name"] for d in inv["dvs"]] == ["dvs-prod"]
    assert any("vCenter read vcenter01" in a for a in audit())
    assert {"GET", "DELETE", "POST"} >= {c.split()[0] for c in vc["calls"]} and "DELETE /api/session" in vc["calls"]  # the session is closed


def test_look_first_then_add_the_ticked_clusters(admin, user, vc):
    vid, _ = setup(admin)
    before = len(admin.state()["elements"])
    look = admin.post(f"/api/components/{vid}/vcenter/clusters").json()["clusters"]
    assert len(admin.state()["elements"]) == before  # looking adds nothing
    prod = next(r for r in look if r["name"] == "vsphere-prod")
    assert (prod["state"], prod["storage"], prod["problem"], len(prod["hosts"])) == ("new", "vSAN", "", 2)
    assert prod["hosts"][0]["uplinks"][0] == {"dev": "vmnic0", "speed": 25000, "sw": "tor-a", "port": "Ethernet1/11", "via": "LLDP"}
    assert user.post(f"/api/components/{vid}/vcenter/clusters/add", json={"keys": ["domain-c8"]}).status_code == 403
    r = admin.post(f"/api/components/{vid}/vcenter/clusters/add", json={"keys": ["domain-c8"]}).json()
    assert [x["name"] for x in r["clusters"] if x["done"]] == ["vsphere-prod"]
    cl = el(admin, "vsphere-prod")
    assert cl["kind"] == "VMware cluster" and vid in [d["needs"] for d in admin.state()["deps"] if d["element"] == cl["id"]] if "deps" in admin.state() else cl["kind"] == "VMware cluster"
    esx = el(admin, "esx01")
    assert esx["kind"] == "ESXi host" and esx["part"] == cl["id"] and set(esx["ips"]) == {"10.10.20.11", "10.40.0.11"}
    assert el(admin, "angharad") is None and next(x for x in look if x["name"] == "angharad")["state"] == "nutanix"  # added from Prism Central, with its CVMs
    again = admin.post(f"/api/components/{vid}/vcenter/clusters").json()["clusters"]
    assert next(x for x in again if x["name"] == "vsphere-prod")["state"] == "there"
    assert any("Clusters added from vCenter vcenter01" in a and "vsphere-prod: 2 host(s), vSAN" in a for a in audit())
    # the next reading keeps the VMs of the cluster, in the shape of Prism's, for its page
    assert admin.post(f"/api/components/{vid}/vcenter/read").json()["ok"]
    vms = admin.get(f"/api/clusters/{cl['id']}/vms").json()["vms"]
    web01 = next(v for v in vms if v["n"] == "web-vs-01")
    assert (web01["p"], web01["ips"], web01["nics"][0]["name"], web01["nics"][0]["vlan"], web01["d"][0][2]) == ("ON", ["10.120.0.51"], "pg-120", "120", "vsanDatastore")
    assert el(admin, "vsphere-prod")["meta"]["vcsrc"]["storage"] == "vSAN"


def test_a_nutanix_cluster_on_esxi_is_known_by_its_hosts(admin, vc):
    """2.5e: its datastores were not read, and its name in the vCenter is another one: its nodes in Components say which cluster it is."""
    ws = {**WS, "clusters": {**WS["clusters"], "domain-c9": {"name": "angharad", "ds": []}}}
    vc["ws"] = ws
    cid = admin.post("/api/components", json={"name": "ntnx-esxi", "kind": "Nutanix ESXi cluster"}).json()["id"]
    assert admin.post("/api/components", json={"name": "ntnx-esxi-1", "kind": "Node", "ips": ["10.10.30.11"], "part": cid}).status_code == 200
    vid, _ = setup(admin)
    rows = {r["name"]: r["state"] for r in admin.post(f"/api/components/{vid}/vcenter/clusters").json()["clusters"]}
    assert rows == {"vsphere-prod": "new", "angharad": "nutanix"}


def test_port_groups_are_matched_to_network_by_vlan(admin, user, vc):
    admin.post("/api/subnets", json={"name": "prod-120", "cidr": "10.120.0.0/24", "vlan": "120"})
    setup(admin)
    assert user.get("/api/vcenter/portgroups").status_code == 403
    rows = {r["name"]: r for r in admin.get("/api/vcenter/portgroups").json()["rows"]}
    assert rows["pg-120"]["how"] == "VLAN 120" and [x["cidr"] for x in rows["pg-120"]["subnets"]] == ["10.120.0.0/24"] and not rows["pg-120"]["missing"]
    assert rows["pg-std-130"]["missing"] is True and rows["pg-std-130"]["hosts"] == 3 and rows["pg-std-130"]["kind"] == "standard"
    assert rows["pg-trunk"]["how"] == "Trunk 100-199" and rows["VM Network"]["how"] == "No VLAN (untagged)"


def test_refusals_are_said_and_rest_is_kept_without_the_web_services_api(admin, vc):
    vid = admin.post("/api/components", json={"name": "vcenter01", "kind": "vCenter", "ips": ["10.10.20.5"]}).json()["id"]
    acc = admin.post("/api/accounts", json={"name": "svc-vc-read", "passwords": {"": "wrong"}}).json()["id"]
    r = admin.put(f"/api/components/{vid}/vcenter", json={"url": "https://vcenter01.lab.test", "acc": acc, "env": "", "on": False}).json()
    assert r["ok"] is False and r["error"] == "vCenter refused the user name or the password."
    assert any("vCenter not read vcenter01" in a for a in audit())
    assert admin.put(f"/api/components/{vid}/vcenter", json={"url": "http://vcenter01", "acc": acc}).status_code == 400
    other = admin.post("/api/components", json={"name": "pc99", "kind": "Prism Central", "ips": ["10.10.20.6"]}).json()["id"]
    assert admin.put(f"/api/components/{other}/vcenter", json={"url": "https://pc99.lab.test", "acc": acc}).status_code == 400
    sql("UPDATE account_password SET secret = secret")  # nothing to change: the wrong password stays in the vault
    vc["wsErr"] = "pyVmomi is not installed here: the VLANs, switches and uplinks were not read (pyvmomi 8.0.3 in the PyPI mirror, then update)."
    acc2 = admin.post("/api/accounts", json={"name": "svc-vc-read-2", "passwords": {"": PW}}).json()["id"]
    r = admin.put(f"/api/components/{vid}/vcenter", json={"url": "https://vcenter01.lab.test", "acc": acc2, "env": "", "on": False}).json()
    assert r["ok"] is False  # the stand-in only knows svc-vc-read


def test_storage_kinds():
    assert vcenter.storage_kind([{"type": "vsan"}]) == "vSAN"
    assert vcenter.storage_kind([{"type": "NFS41", "nas": "192.168.5.2", "shared": True}]) == "Nutanix (AOS)"
    assert vcenter.storage_kind([{"type": "VMFS", "shared": True}, {"type": "VMFS", "shared": False}]) == "external"
    assert vcenter.storage_kind([{"type": "VMFS", "shared": False}]) == "local"
    assert vcenter.storage_kind([]) == ""


def test_the_web_services_api_missing_keeps_what_rest_gave(admin, vc):
    vc["wsErr"] = "pyVmomi is not installed here: the VLANs, switches and uplinks were not read (pyvmomi 8.0.3 in the PyPI mirror, then update)."
    vid, r = setup(admin)
    assert r["ok"] and r["lines"][:2] == ["2 cluster(s)", "4 host(s)"] and any(x.startswith("pyVmomi is not installed here") for x in r["lines"])
    look = admin.post(f"/api/components/{vid}/vcenter/clusters").json()["clusters"]
    prod = next(x for x in look if x["name"] == "vsphere-prod")
    assert prod["storage"] == "" and prod["state"] == "new"
