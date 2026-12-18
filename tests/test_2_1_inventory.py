"""2.1: what runs on the clusters, read from Prism Central with the Viewer account.

The same stand-in Prism Central as 2.0b, which also answers the subnets, VMs (AHV, and owners and projects), containers, volume
groups and statistics. Each part is kept on its cluster; a part Prism refuses keeps what was kept before; subnets are offered in
Network (From Prism) and added only when ticked."""

import pytest
import test_2_0b_prism_import as base
from conftest import audit
from itfactory import prism, web

ANNA, VORT = base.ANNA, base.VORT
GB = 1024 ** 3


def ip(v):
    return {"value": v}


def subnet(id_, name, vlan, cl, net="", prefix=24, gw="", pool=None, kind="VLAN"):
    cfg = [{"ipv4": {"ipSubnet": {"ip": ip(net), "prefixLength": prefix}, "defaultGatewayIp": ip(gw) if gw else None,
                     "poolList": [{"startIp": ip(a), "endIp": ip(b)} for a, b in pool or []]}}] if net else []
    return {"extId": id_, "name": name, "subnetType": kind, "networkId": vlan, "clusterReference": cl, "ipConfig": cfg}


def vm(id_, name, cl, power="ON", subs=(), ips=(), owner=""):
    return {"extId": id_, "name": name, "cluster": {"extId": cl}, "powerState": power, "numSockets": 2, "numCoresPerSocket": 2, "memorySizeBytes": 8 * GB,
            "nics": [{"networkInfo": {"subnet": {"extId": s}, "ipv4Config": {"ipAddress": ip(a)} if a else None}} for s, a in zip(subs, list(ips) + [""] * 4, strict=False)],
            "ownershipInfo": {"owner": {"extId": owner}} if owner else None}


def series(v):
    return [{"value": v - 5, "timestamp": "2026-12-15T01:00:00Z"}, {"value": v, "timestamp": "2026-12-15T02:00:00Z"}]


MORE = {
    "/api/networking/v4.0/config/subnets": base.page([
        subnet("s1", "vm-120", 120, ANNA, "10.120.0.0", 24, "10.120.0.1", [("10.120.0.100", "10.120.0.199")]),
        subnet("s2", "prod-120", 120, VORT, "10.120.0.0", 24, "10.120.0.1"),  # the same network on another cluster, another name
        subnet("s3", "backup-130", 130, ANNA, "10.130.0.0", 24, "10.130.0.1"),
        subnet("s4", "dmz-400", 400, VORT),  # a VLAN only: no addresses in Prism
        subnet("s5", "web-tier", 0, "", "192.168.10.0", 24, "192.168.10.1", kind="OVERLAY"),  # a VPC subnet: not offered
    ]),
    "/api/vmm/v4.0/ahv/config/vms": base.page([
        vm("v1", "web-01", ANNA, subs=["s1"], ips=["10.120.0.11"], owner="u1"), vm("v2", "db-01", ANNA, "OFF", subs=["s1", "s3"], ips=["10.120.0.12", "10.130.0.12"]),
        vm("v3", "app-01", VORT, subs=["s2"], ips=["10.120.0.21"], owner="u2"),
    ]),
    "/api/iam/v4.0/authn/users": base.page([{"extId": "u1", "username": "claire.martin@lab.test"}, {"extId": "u2", "username": "admin"}]),
    "/api/clustermgmt/v4.0/config/storage-containers": base.page([
        {"containerExtId": "c1", "name": "default-container", "clusterExtId": ANNA, "maxCapacityBytes": 20000 * GB, "replicationFactor": 2, "isCompressionEnabled": True,
         "onDiskDedup": "NONE", "erasureCode": "OFF"},
        {"containerExtId": "c2", "name": "NutanixManagementShare", "clusterExtId": ANNA, "isInternal": True},
        {"containerExtId": "c3", "name": "images", "clusterExtId": VORT, "maxCapacityBytes": 9000 * GB, "replicationFactor": 2}]),
    "/api/clustermgmt/v4.0/stats/storage-containers/c1": {"data": {"storageUsageBytes": series(1200 * GB)}},
    "/api/clustermgmt/v4.0/stats/storage-containers/c3": {"data": {"storageUsageBytes": series(300 * GB)}},
    "/api/volumes/v4.0/config/volume-groups": base.page([{"extId": "g1", "name": "pvc-1234", "clusterReference": ANNA, "sharingStatus": "SHARED"}]),
    "/api/volumes/v4.0/config/volume-groups/g1/disks": base.page([{"diskSizeBytes": 50 * GB}, {"diskSizeBytes": 10 * GB}]),
    "/api/clustermgmt/v4.0/stats/clusters/anna-uuid": {"data": {"cpuCapacityHz": series(200e9), "hypervisorCpuUsagePpm": series(235000), "memoryCapacityBytes": series(1024 * GB),
                                                                "overallMemoryUsageBytes": series(400 * GB), "storageCapacityBytes": series(40000 * GB),
                                                                "storageUsageBytes": series(9000 * GB)}},
}
V3 = {"entities": [{"metadata": {"uuid": "v1", "project_reference": {"name": "Team web"}, "owner_reference": {"name": "claire.martin@lab.test"}}},
                   {"metadata": {"uuid": "v2", "project_reference": {"name": "_internal"}, "owner_reference": {"name": "bob@lab.test"}}}]}


@pytest.fixture
def inv(monkeypatch):
    seen, answers = [], base.ANSWERS | MORE

    def fetch(c, base_, path, auth, body=None):
        p = path.split("?")[0]
        seen.append(("POST " if body is not None else "") + p)
        if body is not None:
            return (200, V3) if p == "/api/nutanix/v3/vms/list" and body.get("offset") == 0 else (404, {})
        if "/stats/" in p and "$startTime=" not in path:
            return 400, {}
        out = answers.get(p)
        if out is None:
            return 404, {}
        return (200, {"data": []}) if "$page=" in path and "$page=0" not in path else (200, out)
    monkeypatch.setattr(prism, "fetch", fetch)
    monkeypatch.setattr(web, "check_target", lambda url: None)
    return answers, seen


def ready(admin):
    pc, _ = base.setup(admin)
    assert admin.post(f"/api/components/{pc}/prism/clusters/add", json={"keys": [ANNA, VORT]}).status_code == 200
    return pc


def test_each_cluster_keeps_its_capacity_storage_and_vms(admin, user, inv):
    pc = ready(admin)
    r = admin.post(f"/api/components/{pc}/prism/read")
    assert r.status_code == 200, r.text
    anna, vort = base.el(admin, "anna"), base.el(admin, "vortirgen")
    cap = anna["meta"]["cap"]
    assert (cap["hz"], cap["cpuPct"], cap["mem"], cap["memUsed"], cap["sto"], cap["stoUsed"]) == (200e9, 23.5, 1024 * GB, 400 * GB, 40000 * GB, 9000 * GB)
    assert (cap["nodes"], cap["vms"], cap["vmsOn"], cap["vcpu"], cap["vmem"]) == (2, 2, 1, 8, 16 * GB)
    assert vort["meta"]["cap"]["vms"] == 1 and "cpuPct" not in vort["meta"]["cap"]  # no statistics for vortirgen: only what the nodes say
    sto = anna["meta"]["sto"]
    assert [(x["name"], x["max"], x["used"], x["internal"]) for x in sto["containers"]] == [("default-container", 20000 * GB, 1200 * GB, False),
                                                                                         ("NutanixManagementShare", None, None, True)]
    assert sto["vgn"] == 1 and "vgs" not in sto  # 2.5d: the volume groups have an address of their own
    assert [(x["name"], x["size"], x["disks"], x["share"]) for x in admin.get(f"/api/clusters/{anna['id']}/vgs").json()["rows"]] == [("pvc-1234", 60 * GB, 2, "SHARED")]
    got = user.get(f"/api/clusters/{anna['id']}/vms").json()
    assert got["pc"] == "pc01" and [v["n"] for v in got["vms"]] == ["db-01", "web-01"]
    web01 = got["vms"][1]
    assert (web01["p"], web01["cpu"], web01["ips"], web01["o"], web01["pj"]) == ("ON", 4, ["10.120.0.11"], "claire.martin@lab.test", "Team web")
    assert web01["subs"] == [{"name": "vm-120", "vlan": "120", "cidr": "10.120.0.0/24", "type": "VLAN"}]
    assert got["vms"][0]["o"] == "bob@lab.test" and [s["name"] for s in got["vms"][0]["subs"]] == ["vm-120", "backup-130"]  # owner from v3 when v4 has none
    pcel = base.el(admin, "pc01")
    assert "5 subnet(s), 3 VM(s), 2 container(s), 1 volume group(s), usage of 1 cluster(s)" in pcel["meta"]["prism"]["seen"]
    # the reading stays read-only: GET everywhere, one POST for the v3 list of VMs
    _, seen = inv
    assert {p for p in seen if p.startswith("POST")} == {"POST /api/nutanix/v3/vms/list", "POST /api/nutanix/v3/recovery_plans/list"}  # v3 lists: reads (2.3c: plans)


def test_a_part_refused_keeps_what_was_kept(admin, inv):
    pc = ready(admin)
    admin.post(f"/api/components/{pc}/prism/read")
    answers, _ = inv
    for k in [k for k in answers if "/vmm/" in k or "storage-containers" in k or "/stats/" in k]:
        del answers[k]
    admin.post(f"/api/components/{pc}/prism/read")
    anna = base.el(admin, "anna")
    assert anna["meta"]["cap"]["vms"] == 2 and anna["meta"]["cap"]["cpuPct"] == 23.5 and anna["meta"]["sto"]["containers"][0]["used"] == 1200 * GB
    assert len(admin.get(f"/api/clusters/{anna['id']}/vms").json()["vms"]) == 2


def test_a_hidden_cluster_hides_its_vms(admin, user, inv):
    pc = ready(admin)
    admin.post(f"/api/components/{pc}/prism/read")
    anna = base.el(admin, "anna")
    r = admin.put(f"/api/components/{anna['id']}", json={**{k: anna[k] for k in ("name", "kind", "fqdns", "ips")}, "restricted": True})
    assert r.status_code == 200 and base.el(admin, "anna")["restricted"], r.text
    assert user.get(f"/api/clusters/{anna['id']}/vms").status_code == 404
    assert admin.get(f"/api/clusters/{anna['id']}/vms").status_code == 200


def test_subnets_from_prism_are_offered_then_added(admin, user, inv):
    pc = ready(admin)
    admin.post(f"/api/components/{pc}/prism/read")
    assert user.get("/api/prism-subnets").status_code == 403
    admin.post("/api/subnets", json={"name": "Backups", "cidr": "10.130.0.0/24", "gw": "10.130.0.1", "vlan": "131", "envs": [], "ranges": []})
    rows = {(r["name"], r["clname"]): r for r in admin.get("/api/prism-subnets").json()["rows"]}
    assert set(rows) == {("vm-120", "anna"), ("prod-120", "vortirgen"), ("backup-130", "anna"), ("dmz-400", "vortirgen")}  # not the VPC subnet
    assert rows[("vm-120", "anna")]["state"] == "new" and rows[("prod-120", "vortirgen")]["state"] == "new"
    assert rows[("backup-130", "anna")]["state"] == "clash" and "on VLAN 131; Prism says VLAN 130" in rows[("backup-130", "anna")]["said"]
    assert rows[("dmz-400", "vortirgen")]["state"] == "vlan"
    keys = [rows[k]["key"] for k in [("vm-120", "anna"), ("prod-120", "vortirgen"), ("dmz-400", "vortirgen"), ("backup-130", "anna")]]
    r = admin.post("/api/prism-subnets/add", json={"keys": keys})
    assert r.status_code == 200 and r.json()["added"] == 3, r.text
    st = admin.state()
    s120 = next(s for s in st["subnets"] if s["cidr"] == "10.120.0.0/24")
    anna, vort = base.el(admin, "anna")["id"], base.el(admin, "vortirgen")["id"]
    assert (s120["name"], s120["vlan"], s120["gw"], s120["who"]) == ("vm-120", "120", "10.120.0.1", "all")
    assert s120["aliases"] == [{"name": "vm-120", "clname": "anna", "cl": anna}, {"name": "prod-120", "clname": "vortirgen", "cl": vort}]
    assert set(s120["els"]) == {anna, vort}
    assert [(x["type"], x["from"], x["to"], x["el"]) for x in s120["ranges"]] == [("ipam", "10.120.0.100", "10.120.0.199", anna)]
    assert st["vlans"] == [{"vlan": "400", "names": [{"name": "dmz-400", "clname": "vortirgen", "cl": vort}]}]
    assert user.state()["vlans"] == st["vlans"]
    assert {r["state"] for r in admin.get("/api/prism-subnets").json()["rows"]} == {"same", "clash"}
    assert any("Subnets added from Prism 3 change(s)" in x for x in audit())
    # names and VLANs can be removed by admins
    assert user.delete(f"/api/subnets/{s120['id']}/aliases/1").status_code == 403
    assert admin.delete(f"/api/subnets/{s120['id']}/aliases/1").status_code == 200
    assert [a["name"] for a in next(s for s in admin.state()["subnets"] if s["id"] == s120["id"])["aliases"]] == ["vm-120"]
    assert admin.delete("/api/vlans/400").status_code == 200 and admin.state()["vlans"] == []
    assert admin.post("/api/prism-subnets/add", json={"keys": keys[:1]}).status_code == 409  # already there


def test_deleting_a_cluster_forgets_its_vms(admin, inv):
    pc = ready(admin)
    admin.post(f"/api/components/{pc}/prism/read")
    from conftest import sql
    assert sql("select count(*) from setting where key like 'vms:%'")[0][0] == 2
    vort = base.el(admin, "vortirgen")
    for e in admin.state()["elements"]:
        if e["part"] == vort["id"]:
            assert admin.delete(f"/api/components/{e['id']}").status_code == 200
    assert admin.delete(f"/api/components/{vort['id']}").status_code == 200
    assert sql("select count(*) from setting where key like 'vms:%'")[0][0] == 1
