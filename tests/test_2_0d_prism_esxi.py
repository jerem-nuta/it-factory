"""2.0d: a Nutanix cluster whose hosts run ESXi is read as such from Prism, not as an AHV cluster.

Its type is Nutanix ESXi cluster, its hosts' addresses are ESXi host, its nodes get the Host client, and Prism's virtual switches
(AHV only) are not used. A cluster read as AHV before is corrected when an admin ticks it."""

import pytest
from conftest import audit
from itfactory import prism, web

PW = "Viewer-Passw0rd-123"
ANG = "angharad-uuid"


def ip(v):
    return {"ipv4": {"value": v}} if v else None


def host(id_, name, esx, cvm, ipmi):
    return {"extId": id_, "hostName": name, "cluster": {"uuid": ANG}, "hypervisor": {"fullName": "VMware ESXi 8.0.3 build-24674464", "externalAddress": ip(esx)},
            "controllerVm": {"externalAddress": ip(cvm)}, "ipmi": {"ip": ip(ipmi)}}


HOSTS = [host("h1", "angharad03-1", "10.68.230.79", "10.68.230.74", "10.68.97.236"), host("h2", "angharad03-2", "10.68.230.80", "10.68.230.75", "10.68.97.237")]
ANSWERS = {
    "/api/clustermgmt/v4.0/config/clusters": {"data": [
        {"extId": "pc-uuid", "name": "pc01", "config": {"clusterFunction": ["PRISM_CENTRAL"], "buildInfo": {"version": "pc.2024.3"}}},
        {"extId": ANG, "name": "angharad", "network": {"externalAddress": ip("10.68.230.70"), "fqdn": "angharad.emeagso2026.local"},
         "config": {"clusterFunction": ["AOS"], "buildInfo": {"version": "7.0.1"}, "hypervisorTypes": ["ESX"]}}]},
    "/api/clustermgmt/v4.0/config/hosts": {"data": HOSTS},
    "/api/networking/v4.0/config/virtual-switches": {"data": [{"extId": "vs0-id", "name": "vs0", "bondMode": "ACTIVE_BACKUP", "isDefault": True, "clusters": []}]},
} | {f"/api/clustermgmt/v4.0/config/clusters/{ANG}/hosts/{h['extId']}/host-nics": {"data": [{"extId": h["extId"] + "-0", "name": "vmnic0", "virtualSwitchExtId": "vs0-id"}]}
     for h in HOSTS}


@pytest.fixture
def fake(monkeypatch):
    def fetch(c, base, path, auth):
        body = ANSWERS.get(path.split("?")[0])
        if body is None:
            return 404, {}
        return (200, {"data": []}) if "$page=" in path and "$page=0" not in path else (200, body)
    monkeypatch.setattr(prism, "fetch", fetch)
    monkeypatch.setattr(web, "check_target", lambda url: None)


def el(b, name):
    return next((x for x in b.state()["elements"] if x["name"] == name), None)


def pc_with_prism(admin):
    pc = admin.post("/api/components", json={"name": "pc01", "kind": "Prism Central", "fqdns": ["pc01.emeagso2026.local"], "ips": ["10.68.40.53"]}).json()["id"]
    acc = admin.post("/api/accounts", json={"name": "svc-prism-ro", "passwords": {"": PW}}).json()["id"]
    assert admin.put(f"/api/components/{pc}/prism", json={"url": "https://pc01.emeagso2026.local:9440", "acc": acc, "env": "", "on": True}).json()["ok"]
    return pc


def test_a_new_esxi_cluster_is_not_an_ahv_cluster(admin, fake):
    pc = pc_with_prism(admin)
    r = admin.post(f"/api/components/{pc}/prism/clusters").json()["clusters"]
    a = next(x for x in r if x["key"] == ANG)
    assert a["state"] == "new" and a["changes"][0].startswith("New Nutanix ESXi cluster angharad: 2 nodes, 2 CVMs"), a
    assert "angharad03-1: ESXi host 10.68.230.79, IPMI 10.68.97.236; CVM 10.68.230.74" in a["changes"]
    assert any("Its hosts run ESXi: their virtual switches are not in Prism (vCenter has them)" in n for n in a["notes"])
    assert admin.post(f"/api/components/{pc}/prism/clusters/add", json={"keys": [ANG]}).json()["clusters"][0]["done"]
    cl, n1 = el(admin, "angharad"), el(admin, "angharad03-1")
    assert cl["kind"] == "Nutanix ESXi cluster" and cl["meta"]["platform"] == "nutanix-esxi"
    assert n1["roles"]["10.68.230.79"] == "ESXi host" and n1["net"] == []
    assert [(w["kind"], w["label"], w.get("extra", ""), w.get("user", "")) for w in n1["access"]][:2] == [("web", "Host client", "/ui", "root"), ("ssh", "", "root", "")]
    assert "Nutanix ESXi cluster" in admin.state()["names"]["type"]["items"]
    assert any("Nutanix ESXi cluster" in f["types"] and "AHV cluster" in f["types"] for f in admin.state()["tree"]["folders"])
    assert {x["state"] for x in admin.post(f"/api/components/{pc}/prism/clusters").json()["clusters"]} == {"same"}


def test_a_cluster_read_as_ahv_before_is_corrected(admin, fake):
    body = {"platform": "nutanix", "name": "angharad", "kind": "AHV cluster", "domain": "emeagso2026.local", "need": 1, "ips": [{"role": "Cluster virtual IP", "ip": "10.68.230.70"}],
            "nodes": [{"name": "angharad03-1", "kind": "Node", "ips": [{"role": "AHV host", "ip": "10.68.230.79"}, {"role": "IPMI", "ip": "10.68.97.236"}]}],
            "ctls": [{"name": "angharad03-1-cvm", "kind": "CVM", "on": 0, "ips": [{"role": "CVM", "ip": "10.68.230.74"}]}]}
    assert admin.post("/api/clusters", json=body).status_code == 200
    pc = pc_with_prism(admin)
    a = next(x for x in admin.post(f"/api/components/{pc}/prism/clusters").json()["clusters"] if x["key"] == ANG)
    assert a["state"] == "changes" and "angharad: AHV cluster → Nutanix ESXi cluster (its hosts run ESXi)" in a["changes"], a
    assert "Host addresses now ESXi host on angharad03-1" in a["changes"]
    assert el(admin, "angharad")["kind"] == "AHV cluster"  # looking changes nothing
    assert admin.post(f"/api/components/{pc}/prism/clusters/add", json={"keys": [ANG]}).json()["clusters"][0]["done"]
    cl, n1 = el(admin, "angharad"), el(admin, "angharad03-1")
    assert cl["kind"] == "Nutanix ESXi cluster" and cl["meta"]["platform"] == "nutanix-esxi"
    assert n1["roles"]["10.68.230.79"] == "ESXi host" and el(admin, "angharad03-2")["roles"]["10.68.230.80"] == "ESXi host"
    assert any("Cluster changed angharad AHV cluster → Nutanix ESXi cluster" in x for x in audit()), [x for x in audit() if "angharad" in x]


def test_hypervisor_of_a_cluster():
    assert prism.hyp_of({"hyp": []}, [{"hyp": "VMware ESXi 8.0.3"}, {"hyp": "VMware ESXi 8.0.3"}]) == "ESXi"
    assert prism.hyp_of({"hyp": ["ESX"]}, []) == "ESXi" and prism.hyp_of({"hyp": ["kVMware"]}, []) == "ESXi"
    assert prism.hyp_of({"hyp": ["HYPERV"]}, []) == "Hyper-V" and prism.hyp_of({"hyp": ["AHV"]}, []) == "AHV" and prism.hyp_of({}, []) == "AHV"
    assert prism.hyp_of({}, [{"hyp": "AHV 10.0.1"}, {"hyp": "Nutanix 20230302.100173"}]) == "AHV"
