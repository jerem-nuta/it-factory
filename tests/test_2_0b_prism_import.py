"""2.0b: clusters, nodes and CVMs read from Prism Central, with the network of the nodes and the usual ways in.

Prism is replaced by its answers, as the v4 API describes them (clustermgmt and networking). Nothing changes until an admin ticks
a cluster; a problem stops that cluster only; the automatic scan adds only what is new, or only says it."""

import pytest
from conftest import audit, sql
from itfactory import prism, web

PW = "Viewer-Passw0rd-123"
PC, ANNA, VORT = "pc-uuid", "anna-uuid", "vort-uuid"


def ip(v):
    return {"ipv4": {"value": v}} if v else None


def page(rows):
    return {"data": rows}


def host(id_, name, cl, ahv, cvm, ipmi):
    return {"extId": id_, "hostName": name, "cluster": {"uuid": cl}, "hypervisor": {"fullName": "AHV 10.0.1", "externalAddress": ip(ahv)},
            "controllerVm": {"externalAddress": ip(cvm)}, "ipmi": {"ip": ip(ipmi)}}


def nics(h, n):
    """eth0 on tor-a (found by its address), eth1 on tor-b (by its LLDP name only), eth2 in vs1 without LLDP."""
    return page([{"extId": f"{h}-0", "name": "eth0", "virtualSwitchExtId": "vs0-id", "switchManagementIp": ip("10.0.0.2"),
                  "attachedSwitchInterfaceList": [{"switchInterfaceName": f"Ethernet{n}"}]},
                 {"extId": f"{h}-1", "name": "eth1", "virtualSwitchExtId": "vs0-id", "switchDeviceId": "tor-b.lab.test", "switchPortId": f"Ethernet{n}"},
                 {"extId": f"{h}-2", "name": "eth2"}])


HOSTS = [host("h-a1", "anna-1", ANNA, "10.10.10.11", "10.10.10.21", "10.10.9.11"), host("h-a2", "anna-2", ANNA, "10.10.10.12", "10.10.10.22", "10.10.9.12"),
         host("h-v1", "vortirgen-1", VORT, "10.20.0.11", "10.20.0.21", "10.20.9.11"), host("h-v2", "vortirgen-2", VORT, "10.20.0.12", "10.20.0.22", "")]
ANSWERS = {
    "/api/clustermgmt/v4.0/config/clusters": page([
        {"extId": PC, "name": "pc01", "config": {"clusterFunction": ["PRISM_CENTRAL"], "buildInfo": {"version": "pc.2024.3"}}},
        {"extId": ANNA, "name": "anna", "network": {"externalAddress": ip("10.10.10.50"), "externalDataServiceIp": ip("10.10.10.51"), "fqdn": "anna.lab.test"},
         "config": {"clusterFunction": ["AOS"], "buildInfo": {"version": "7.0.1"}}},
        {"extId": VORT, "name": "Vortirgen", "network": {"externalAddress": ip("10.20.0.50"), "fqdn": "vortirgen.lab.test"},
         "config": {"clusterFunction": ["AOS"], "buildInfo": {"version": "7.0.1"}}},
    ]),
    "/api/clustermgmt/v4.0/config/hosts": page(HOSTS),
    "/api/networking/v4.0/config/virtual-switches": page([
        {"extId": "vs0-id", "name": "vs0", "bondMode": "BALANCE_SLB", "isDefault": True, "clusters": []},
        {"extId": "vs1-id", "name": "vs1", "bondMode": "ACTIVE_BACKUP", "clusters": [{"extId": c, "hosts": [{"extId": h["extId"], "hostNics": [h["extId"] + "-2"]} for h in HOSTS]}
                                                                                     for c in (ANNA, VORT)]},
    ]),
} | {f"/api/clustermgmt/v4.0/config/clusters/{h['cluster']['uuid']}/hosts/{h['extId']}/host-nics": nics(h["extId"], i + 1) for i, h in enumerate(HOSTS)}


@pytest.fixture
def fake(monkeypatch):
    seen = []

    def fetch(c, base, path, auth):
        seen.append(path.split("?")[0])
        if auth._auth_header != prism.httpx.BasicAuth("svc-prism-ro", PW)._auth_header:
            return 401, {}
        body = ANSWERS.get(path.split("?")[0])
        if body is None:
            return 404, {}
        return (200, {"data": []}) if "$page=" in path and "$page=0" not in path else (200, body)
    monkeypatch.setattr(prism, "fetch", fetch)
    monkeypatch.setattr(web, "check_target", lambda url: None)
    return seen


def setup(admin):
    """tor-a (10.0.0.2), anna with one node and its CVM, and the Prism Central read with a Viewer account."""
    r = admin.post("/api/components", json={"name": "tor-a", "kind": "Switch", "ips": ["10.0.0.2"]})
    tor = r.json()["id"]
    body = {"platform": "nutanix", "name": "anna", "kind": "AHV cluster", "domain": "lab.test", "need": 1, "ips": [{"role": "Cluster virtual IP", "ip": "10.10.10.50"}],
            "nodes": [{"name": "anna-1", "kind": "Node", "ips": [{"role": "AHV host", "ip": "10.10.10.11"}],
                       "net": [{"name": "vs0", "mode": "active-backup", "nics": [{"nic": "eth0", "sw": tor, "port": "Ethernet9"}]}]}],
            "ctls": [{"name": "anna-1-cvm", "kind": "CVM", "on": 0, "ips": [{"role": "CVM", "ip": "10.10.10.21"}]}]}
    assert admin.post("/api/clusters", json=body).status_code == 200
    pc = admin.post("/api/components", json={"name": "pc01", "kind": "Prism Central", "fqdns": ["pc01.lab.test"], "ips": ["10.10.10.40"]}).json()["id"]
    acc = admin.post("/api/accounts", json={"name": "svc-prism-ro", "passwords": {"": PW}}).json()["id"]
    r = admin.put(f"/api/components/{pc}/prism", json={"url": "https://pc01.lab.test:9440", "acc": acc, "env": "", "on": True})
    assert r.json()["ok"], r.text
    assert "Not in Components yet: anna: node anna-2; cluster Vortirgen (2 nodes). Look for clusters, nodes and CVMs to add them." in r.json()["lines"]
    return pc, tor


def el(b, name):
    return next((x for x in b.state()["elements"] if x["name"] == name), None)


def test_look_first_then_add_the_clusters_ticked(admin, user, fake):
    pc, tor = setup(admin)
    before = admin.state()["elements"]
    assert user.post(f"/api/components/{pc}/prism/clusters").status_code == 403
    r = admin.post(f"/api/components/{pc}/prism/clusters")
    assert r.status_code == 200, r.text
    got = {x["name"]: x for x in r.json()["clusters"]}
    assert r.json()["net"] and admin.state()["elements"] == before  # looking changes nothing
    v, a = got["Vortirgen"], got["anna"]
    assert v["state"] == "new" and not v["problem"] and v["changes"][0] == "New AHV cluster vortirgen: 2 nodes, 2 CVMs · Cluster virtual IP 10.20.0.50"
    assert "vortirgen-1: AHV host 10.20.0.11, IPMI 10.20.9.11; CVM 10.20.0.21; vs0 balance-slb: eth0 tor-a Ethernet3, eth1 tor-b Ethernet3; vs1 active-backup: no card with a known switch" in v["changes"]
    assert "Switches found by LLDP, added: tor-b" in v["changes"] and any("No switch from LLDP for vortirgen-1 eth2" in n for n in v["notes"])
    assert a["state"] == "changes" and not a["problem"], a
    assert {"anna Data services IP: none → 10.10.10.51", "New node anna-2: AHV host 10.10.10.12, IPMI 10.10.9.12", "New CVM anna-2-cvm: 10.10.10.22",
            "anna-1 IPMI: none → 10.10.9.11", "anna-1 vs0: active-backup → balance-slb", "anna-1 eth0: vs0, Ethernet9 on tor-a → vs0, Ethernet1 on tor-a",
            "anna-1 eth1: new, vs0, Ethernet1 on tor-b", "anna-1 vs1: new, active-backup"} <= set(a["changes"]), a["changes"]
    assert any("/host-nics" in p for p in fake) and "/api/networking/v4.0/config/virtual-switches" in fake
    # add only vortirgen; its CVMs get their card in the subnet of their address
    assert admin.post("/api/subnets", json={"name": "Vortirgen mgmt", "cidr": "10.20.0.0/24", "gw": "10.20.0.1", "vlan": "20", "envs": [], "ranges": []}).status_code == 200
    r = admin.post(f"/api/components/{pc}/prism/clusters/add", json={"keys": [VORT]})
    assert r.status_code == 200, r.text
    assert [x["done"] for x in r.json()["clusters"] if x["key"] == VORT] == [True] and not el(admin, "anna-2")
    cl, n1, c1, torb = el(admin, "vortirgen"), el(admin, "vortirgen-1"), el(admin, "vortirgen-1-cvm"), el(admin, "tor-b")
    assert cl["kind"] == "AHV cluster" and cl["fqdns"] == ["vortirgen.lab.test"] and cl["ips"] == ["10.20.0.50"]
    assert n1["part"] == cl["id"] and n1["ips"] == ["10.20.0.11", "10.20.9.11"] and c1["ips"] == ["10.20.0.21"]
    assert torb["kind"] == "Switch" and torb["desc"] == "Found by LLDP in Prism"
    assert n1["net"] == [{"name": "vs0", "use": "Management and CVM", "bond": "", "mode": "balance-slb", "stop": True,
                          "nics": [{"nic": "eth0", "sw": tor, "port": "Ethernet3"}, {"nic": "eth1", "sw": torb["id"], "port": "Ethernet3"}]},
                         {"name": "vs1", "use": "Workloads", "bond": "", "mode": "active-backup", "stop": True, "nics": []}]
    ways = lambda x: [(w["kind"], w["host"], w.get("extra", ""), w.get("user", "")) for w in x["access"]]  # noqa: E731
    assert ways(c1) == [("ssh", "10.20.0.21", "admin", ""), ("ssh", "10.20.0.21", "nutanix", "")]
    assert ways(cl) == [("web", "vortirgen.lab.test", "", "admin, a local account or user@domain"), ("ssh", "10.20.0.50", "admin", ""), ("ssh", "10.20.0.50", "nutanix", "")]
    assert ways(n1) == [("ssh", "vortirgen-1.lab.test", "root", ""), ("web", "10.20.9.11", "", "ADMIN")]
    assert c1["meta"]["vnics"] == [{"nic": "eth0", "role": "CVM", "ip": "10.20.0.21", "subnet": admin.state()["subnets"][0]["id"], "vs": "vs0"}]
    assert any("Clusters added from Prism pc01 vortirgen added" in x for x in audit())
    # then anna: looking again shows vortirgen as it is
    r = admin.post(f"/api/components/{pc}/prism/clusters")
    got = {x["name"]: x for x in r.json()["clusters"]}
    assert got["Vortirgen"]["state"] == "same", got["Vortirgen"]
    r = admin.post(f"/api/components/{pc}/prism/clusters/add", json={"keys": [ANNA]})
    assert next(x for x in r.json()["clusters"] if x["key"] == ANNA)["done"]
    a1, a2, a2c, anna = el(admin, "anna-1"), el(admin, "anna-2"), el(admin, "anna-2-cvm"), el(admin, "anna")
    assert a2["part"] == anna["id"] and a2c["part"] == anna["id"] and a1["net"][0]["nics"][0]["port"] == "Ethernet1" and anna["ips"] == ["10.10.10.50", "10.10.10.51"]
    g = next(d for d in anna["deps"] if d.get("ids"))
    assert g["need"] == 1 and len(g["ids"]) == 2 and a2c["id"] in g["ids"]
    assert {x["state"] for x in admin.post(f"/api/components/{pc}/prism/clusters").json()["clusters"]} == {"same"}


def test_a_problem_stops_that_cluster_only(admin, fake, monkeypatch):
    """Until 2.5c a name already taken was such a problem: now it comes in under another one (test_2_5c_fit.py)."""
    from itfactory.core import Stop
    from itfactory.routes import clusters

    pc, _ = setup(admin)
    create = clusters.create

    def stops(c, body):
        if body.name == "vortirgen":
            raise Stop(409, "A reason that the form gives.")
        return create(c, body)
    monkeypatch.setattr(clusters, "create", stops)
    r = admin.post(f"/api/components/{pc}/prism/clusters/add", json={"keys": [VORT, ANNA]})
    got = {x["name"]: x for x in r.json()["clusters"]}
    assert got["Vortirgen"]["problem"] == "A reason that the form gives." and not got["Vortirgen"]["done"]
    assert got["anna"]["done"] and el(admin, "anna-2") and not el(admin, "vortirgen") and not el(admin, "tor-b-x")


def test_the_automatic_scan_says_or_adds_only_what_is_new(admin, fake):
    pc, _ = setup(admin)
    prism.run_all()
    prism.run_all()
    said = [x for x in audit() if "Prism has what Components has not" in x]
    assert len(said) == 1 and "anna: node anna-2; cluster Vortirgen (2 nodes)" in said[0]  # once, until it changes
    assert not el(admin, "vortirgen")
    sql("""update element set meta = jsonb_set(meta, '{prism,add}', 'true') where id = :i""", i=pc)  # ticked before 2.5a: its clusters only
    prism.run_all()
    assert el(admin, "vortirgen-2-cvm") and el(admin, "anna-2-cvm")
    a1 = el(admin, "anna-1")
    assert a1["net"][0]["mode"] == "active-backup" and a1["ips"] == ["10.10.10.11"]  # what differs is not changed by itself
    assert any("Prism versions Clusters added from Prism pc01" in x for x in audit())
