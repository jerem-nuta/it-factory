"""2.2: the Dependency map's pages of a cluster and of a VM, Open a VM, and VM traffic.

The stand-in Prism Central of 2.1 also answers the categories, the protection policies and, passed on to each Prism Element,
the protection domains; its VMs carry categories, disks, a host and a subnet on each card. The traffic comes from totals of
Flow logs written straight into flow_hour, as the receiver writes them."""

import datetime as dt

import pytest
import test_2_0b_prism_import as base
import test_2_1_inventory as inv1
from conftest import sql
from itfactory import prism, web

ANNA, VORT, GB = base.ANNA, base.VORT, inv1.GB


def vm(id_, name, cl, power="ON", cats=(), host="", disks=(), **kw):
    x = inv1.vm(id_, name, cl, power, **kw)
    x["categories"] = [{"extId": c} for c in cats]
    x["host"] = {"extId": host} if host else None
    x["disks"] = [{"diskAddress": {"busType": "SCSI", "index": i}, "backingInfo": {"diskSizeBytes": size * GB, "storageContainer": {"extId": "c1"}}}
                  for i, size in enumerate(disks)] + [{"diskAddress": {"busType": "SCSI", "index": 9}, "backingInfo": {"volumeGroupExtId": "g1"}}]
    return x


MORE = {
    "/api/vmm/v4.0/ahv/config/vms": base.page([
        vm("v1", "web-01", ANNA, cats=["k-web", "k-prod"], host="h1", disks=[40, 100], subs=["s1"], ips=["10.120.0.11"], owner="u1"),
        vm("v2", "db-01", ANNA, "OFF", cats=["k-db"], subs=["s1", "s3"], ips=["10.120.0.150", "10.130.0.12"]),
        vm("v3", "app-01", VORT, cats=["k-web"], subs=["s2"], ips=["10.120.0.21"], owner="u2"),
    ]),
    "/api/prism/v4.0/config/categories": base.page([{"extId": "k-web", "key": "AppType", "value": "Web"}, {"extId": "k-db", "key": "AppType", "value": "Database"},
                                                    {"extId": "k-prod", "key": "Environment", "value": "Production"}]),
    "/api/datapolicies/v4.0/config/protection-policies": base.page([{
        "name": "pp-web", "categoryIds": ["k-web"],
        "replicationLocations": [{"label": "A", "replicationSubLocation": {"clusterExtIds": {"clusterExtIds": [ANNA]}}},
                                 {"label": "B", "replicationSubLocation": {"clusterExtIds": {"clusterExtIds": [VORT]}}}],
        "replicationConfigurations": [{"sourceLocationLabel": "A", "remoteLocationLabel": "B", "schedule": {"recoveryPointObjectiveTimeSeconds": 3600}}]}]),
    "/PrismGateway/services/rest/v2.0/protection_domains": {"entities": [
        {"name": "pd-db", "active": True, "vms": [{"vm_name": "db-01"}], "cron_schedules": [{"type": "HOURLY", "every_nth": 4}], "remote_site_names": ["dr-site"]},
        {"name": "metro-1", "metro_avail": {"role": "ACTIVE"}, "vms": [{"vm_name": "web-01"}]}]},
}


@pytest.fixture
def lab(monkeypatch):
    seen, answers = [], base.ANSWERS | inv1.MORE | MORE

    def fetch(c, base_, path, auth, body=None):
        p = path.split("?")[0]
        seen.append(("POST " if body is not None else "") + path)
        if body is not None:
            return (200, inv1.V3) if p == "/api/nutanix/v3/vms/list" and body.get("offset") == 0 else (404, {})
        if "/stats/" in p and "$startTime=" not in path:
            return 400, {}
        if p.startswith("/PrismGateway/") and f"proxyClusterUuid={VORT}" in path:
            return 200, {"entities": []}
        out = answers.get(p)
        if out is None:
            return 404, {}
        return (200, {"data": []}) if "$page=" in path and "$page=0" not in path else (200, out)
    monkeypatch.setattr(prism, "fetch", fetch)
    monkeypatch.setattr(web, "check_target", lambda url: None)
    return answers, seen


def read(admin):
    pc = inv1.ready(admin)
    r = admin.post(f"/api/components/{pc}/prism/read")
    assert r.status_code == 200, r.text
    return pc


def test_vms_keep_their_categories_disks_host_and_cards(admin, lab):
    read(admin)
    anna = base.el(admin, "anna")
    web01 = next(v for v in admin.get(f"/api/clusters/{anna['id']}/vms").json()["vms"] if v["n"] == "web-01")
    assert web01["id"] == "v1" and web01["cats"] == ["AppType: Web", "Environment: Production"]
    assert web01["d"] == [["scsi.0", 40 * GB, "default-container", ""], ["scsi.1", 100 * GB, "default-container", ""], ["scsi.9", 0, "", "pvc-1234"]]
    assert web01["nics"] == [{"name": "vm-120", "vlan": "120", "cidr": "10.120.0.0/24", "type": "VLAN", "ips": ["10.120.0.11"]}]
    prot = anna["meta"]["prot"]
    assert prot["pds"] == [{"name": "pd-db", "on": True, "vms": ["db-01"], "every": "every 4 hours", "to": ["dr-site"]}]  # metro: not a protection domain to list
    assert prot["pps"] == [{"name": "pp-web", "cats": ["AppType: Web"], "rpo": 3600, "vms": 1, "to": ["vortirgen"]}]
    assert base.el(admin, "vortirgen")["meta"]["prot"]["pds"] == []
    seen = base.el(admin, "pc01")["meta"]["prism"]["seen"]
    assert "1 protection policy" in seen and "1 protection domain(s)" in seen
    _, calls = lab
    assert f"/PrismGateway/services/rest/v2.0/protection_domains?proxyClusterUuid={ANNA}" in calls  # through Prism Central, GET only
    assert {p.split("?")[0] for p in calls if p.startswith("POST")} == {"POST /api/nutanix/v3/vms/list"}


def test_a_refused_part_keeps_what_was_kept(admin, lab):
    pc = read(admin)
    answers, _ = lab
    del answers["/api/datapolicies/v4.0/config/protection-policies"], answers["/PrismGateway/services/rest/v2.0/protection_domains"]
    admin.post(f"/api/components/{pc}/prism/read")
    prot = base.el(admin, "anna")["meta"]["prot"]
    assert prot["pps"][0]["name"] == "pp-web" and prot["pds"][0]["name"] == "pd-db"


def test_open_a_vm(admin, user, lab):
    read(admin)
    assert [v["n"] for v in user.get("/api/vms/find?q=01").json()["vms"]] == ["app-01", "db-01", "web-01"]
    hit = user.get("/api/vms/find?q=10.130").json()["vms"]
    assert [(v["n"], v["clName"], v["id"]) for v in hit] == [("db-01", "anna", "v2")]
    assert user.get("/api/vms/find?q=").json() == {"vms": []}
    anna = base.el(admin, "anna")
    admin.put(f"/api/components/{anna['id']}", json={**{k: anna[k] for k in ("name", "kind", "fqdns", "ips")}, "restricted": True})
    assert [v["n"] for v in user.get("/api/vms/find?q=01").json()["vms"]] == ["app-01"]  # anna is hidden from users now
    assert user.get(f"/api/clusters/{anna['id']}/vms/v1").status_code == 404


def flows(rows):
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    for src, dst, port, n, at in rows:
        sql("INSERT INTO flow_hour (at, src, dst, port, proto, action, policy, n) VALUES (:at, :s, :d, :p, 'TCP', 'ALLOW', 'app-web', :n)",
            at=now - dt.timedelta(hours=at), s=src, d=dst, p=port, n=n)


def test_the_page_of_a_vm(admin, user, lab):
    read(admin)
    anna = base.el(admin, "anna")
    r = admin.post("/api/subnets", json={"name": "Web 120", "cidr": "10.120.0.0/24", "gw": "10.120.0.1", "vlan": "120", "els": [anna["id"]],
                                          "ranges": [{"type": "ipam", "from": "10.120.0.100", "to": "10.120.0.199", "note": "pool", "el": anna["id"]}]})
    assert r.status_code == 200, r.text
    admin.post("/api/components", json={"name": "dns01", "kind": "DNS service", "ips": ["10.68.40.11"]})
    flows([("10.120.0.11", "10.120.0.150", 5432, 120, 1), ("10.120.0.11", "10.120.0.150", 5432, 30, 3), ("10.120.0.21", "10.120.0.11", 443, 900, 2),
           ("10.120.0.11", "10.68.40.11", 53, 40, 1), ("10.120.0.11", "10.9.9.9", 22, 5, 30)])  # the last one is older than 24 hours
    got = user.get(f"/api/clusters/{anna['id']}/vms/v1").json()
    assert got["vm"]["n"] == "web-01" and got["cluster"]["name"] == "anna" and got["pc"]["name"] == "pc01"
    assert [(s["ip"], s["subnet"]["name"], s["vlan"], s["how"]) for s in got["subnets"]] == [("10.120.0.11", "Web 120", "120", "Static, or from a DHCP server")]
    assert [(p["kind"], p["name"], p["how"]) for p in got["prot"]] == [("Protection policy", "pp-web", "RPO 1 h, to vortirgen, AppType: Web")]
    assert sorted((f["dir"], f["name"], f["p"], f["n"]) for f in got["flows"]) == [("in", "app-01", "TCP 443", 900), ("out", "db-01", "TCP 5432", 150), ("out", "dns01", "TCP 53", 40)]
    db = user.get(f"/api/clusters/{anna['id']}/vms/v2").json()
    assert [(s["ip"], s["how"]) for s in db["subnets"]][0] == ("10.120.0.150", "IPAM pool of anna")
    assert [(p["kind"], p["name"], p["how"]) for p in db["prot"]] == [("Protection domain", "pd-db", "every 4 hours, to dr-site")]
    assert user.get(f"/api/clusters/{anna['id']}/vms/nope").status_code == 404


def test_vm_traffic_by_apptype(admin, user, lab):
    read(admin)
    admin.post("/api/components", json={"name": "dns01", "kind": "DNS service", "ips": ["10.68.40.11"]})
    flows([("10.120.0.11", "10.120.0.150", 5432, 120, 1), ("10.120.0.21", "10.120.0.150", 5432, 30, 2), ("10.120.0.21", "10.120.0.11", 443, 900, 2),
           ("10.120.0.11", "10.68.40.11", 53, 40, 1), ("10.120.0.11", "10.68.40.11", 123, 2, 1), ("10.120.0.150", "172.16.0.9", 443, 7, 1)])
    t = user.get("/api/traffic").json()
    names = {g["id"]: g["name"] for g in t["groups"]}
    got = sorted((names[f["f"]], names[f["t"]], f["p"], f["n"]) for f in t["flows"])
    assert got == [("Database", "172.16.0.9", ["TCP 443"], 7), ("Web", "Database", ["TCP 5432"], 150), ("Web", "Web", ["TCP 443"], 900),
                   ("Web", "dns01", ["TCP 53", "TCP 123"], 42)]
    assert {g["name"]: g["kind"] for g in t["groups"]} == {"Database": "app", "Web": "app", "dns01": "component", "172.16.0.9": "other"}
    assert t["hours"] == 24 and t["on"] is False  # the receiver has not reported: the page says Flow logs are not on
    # a hidden component's traffic is not shown to users
    dns = base.el(admin, "dns01")
    admin.put(f"/api/components/{dns['id']}", json={**{k: dns[k] for k in ("name", "kind", "fqdns", "ips")}, "restricted": True})
    assert "dns01" not in {g["name"] for g in user.get("/api/traffic").json()["groups"]}
    assert "dns01" in {g["name"] for g in admin.get("/api/traffic").json()["groups"]}
