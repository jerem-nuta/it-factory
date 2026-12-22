"""New cluster (1.1): a cluster, its nodes and controllers in one go, with what each address is for."""

import pytest
from conftest import audit, sql
from itfactory import db
from test_components import add, change, parts
from test_network import subnet, take


@pytest.fixture
def lab(admin):
    """Two switches, a server subnet (reserved .2–.9, DHCP .200–.250), a storage subnet, a hypervisor cluster and DNS."""
    return {"sa": add(admin, "sw-leaf-a", kind="Switch"), "sb": add(admin, "sw-leaf-b", kind="Switch"), "srv": subnet(admin),
            "sto": subnet(admin, name="Storage", cidr="10.40.0.0/24", gw="10.40.0.1", vlan="40", ranges=[]),
            "ahv": add(admin, "ahv-prod", kind="AHV cluster"), "dns": add(admin, "DNS", kind="DNS service")}


def vs(lab, name, i, port=30):
    return [{"name": name, "use": "Management and CVM", "bond": name + "-up", "mode": "Active-backup", "stop": True,
             "nics": [{"nic": "eth0", "sw": lab["sa"], "port": f"Ethernet1/{port + i}"}, {"nic": "eth1", "sw": lab["sb"], "port": f"Ethernet1/{port + i}"}]}]


def nutanix(lab, **more):
    body = {"platform": "nutanix", "name": "ahv-dr", "kind": "AHV cluster", "domain": "lab.test", "env": "Production", "need": 2, "deps": [lab["dns"]],
            "ips": [{"role": "Cluster virtual IP", "ip": "10.1.0.110"}, {"role": "Data services IP", "ip": "10.40.0.90"}],
            "nodes": [{"name": f"ahv-dr-n{i + 1}", "kind": "Node", "ips": [{"role": "AHV host", "ip": f"10.1.0.{111 + i}"}, {"role": "IPMI", "ip": f"172.16.10.{91 + i}"}], "net": vs(lab, "vs0", i)} for i in range(3)],
            "ctls": [{"name": f"ahv-dr-cvm{i + 1}", "kind": "CVM", "on": i, "ips": [{"role": "CVM", "ip": f"10.1.0.{114 + i}"}, {"role": "Backplane", "ip": f"10.40.0.{91 + i}"}]} for i in range(3)],
            "servers": ["ahv-dr", "ahv-dr-n1", "ahv-dr-n2", "ahv-dr-n3", "ahv-dr-cvm1", "ahv-dr-cvm2", "ahv-dr-cvm3"], "cats": ["Virtualization"]}
    return {**body, **more}


def k8s(lab, **more):
    body = {"platform": "k8s", "name": "k8s-lab", "kind": "Kubernetes", "domain": "lab.test", "env": "Production", "cp": 3, "need": 2, "wneed": 1, "runs_on": lab["ahv"],
            "ips": [{"role": "API server VIP", "ip": "10.1.0.40"}, {"role": "Ingress (public IP)", "ip": "10.1.0.50"}],
            "nodes": [{"name": f"k8s-lab-cp{i + 1}", "kind": "Control plane", "ips": [{"role": "Node IP", "ip": f"10.1.0.{41 + i}"}]} for i in range(3)]
                   + [{"name": f"k8s-lab-w{i + 1}", "kind": "Worker", "ips": [{"role": "Node IP", "ip": f"10.1.0.{44 + i}"}]} for i in range(2)],
            "pool": {"from": "10.1.0.60", "to": "10.1.0.79"}, "nets": [{"role": "Pod network", "cidr": "10.244.0.0/16"}, {"role": "Service network", "cidr": "10.96.0.0/12"}],
            "meta": {"dist": "nkp", "cni": "Cilium"}, "servers": ["k8s-lab", "k8s-lab-cp1", "k8s-lab-w1"], "cats": ["Kubernetes"]}
    return {**body, **more}


def made(admin, body):
    r = admin.post("/api/clusters", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_a_nutanix_cluster_with_its_nodes_and_cvms(admin, user, lab):
    d = made(admin, nutanix(lab))
    assert d["taken"] == 11 and d["servers"] == 7  # the IPMI addresses are in no subnet
    p = parts(admin)
    cl = p["ahv-dr"]
    assert cl["kind"] == "AHV cluster" and cl["fqdns"] == ["ahv-dr.lab.test"] and cl["ips"] == ["10.1.0.110", "10.40.0.90"] and cl["env"] == "Production"
    assert cl["roles"] == {"10.1.0.110": "Cluster virtual IP", "10.40.0.90": "Data services IP"} and cl["meta"] == {"platform": "nutanix", "tags": ["Nutanix", "AOS", "AHV"], "tagged": ["Nutanix", "AOS", "AHV"]}
    cvms = [p[f"ahv-dr-cvm{i}"]["id"] for i in (1, 2, 3)]
    assert {"ids": cvms, "need": 2, "k": "stop"} in cl["deps"] and {"id": lab["dns"], "k": "stop"} in cl["deps"]
    n2, c2 = p["ahv-dr-n2"], p["ahv-dr-cvm2"]
    assert n2["part"] == c2["part"] == d["id"] and n2["roles"] == {"10.1.0.112": "AHV host", "172.16.10.92": "IPMI"}
    assert n2["net"][0]["nics"][1] == {"nic": "eth1", "sw": lab["sb"], "port": "Ethernet1/31"}
    assert {"id": n2["id"], "k": "stop"} in c2["deps"] and c2["roles"] == {"10.1.0.115": "CVM", "10.40.0.92": "Backplane"}
    s = {x["name"]: x for x in admin.state()["subnets"]}
    srv = {i["ip"]: i for i in s["Servers"]["ips"]}
    assert srv["10.1.0.110"]["fn"] == "Cluster virtual IP, ahv-dr" and srv["10.1.0.115"]["host"] == "ahv-dr-cvm2" and srv["10.1.0.115"]["fqdn"] == "ahv-dr-cvm2.lab.test"
    assert d["id"] in s["Servers"]["els"] and d["id"] in s["Storage"]["els"]
    servers = {x["f"]: x for x in admin.state()["servers"]}
    assert servers["ahv-dr.lab.test"]["ip"] == "10.1.0.110" and servers["ahv-dr-n1.lab.test"]["cats"] == ["Virtualization", "Nutanix", "AHV"] and len(servers) == 7
    names = admin.state()["names"]["type"]
    assert names["map"]["AHV cluster"] == "Clusters" and names["map"]["CVM"] == "Compute"
    assert parts(user)["ahv-dr"]["roles"]["10.1.0.110"] == "Cluster virtual IP"
    log = [x for x in audit() if "Cluster created ahv-dr" in x][0]
    assert "AHV cluster, 3 nodes, 3 controllers" in log and "10.1.0.110 Cluster virtual IP" in log and "Needs 2 of 3" in log and "11 addresses taken, 7 added in Environments" in log


def test_kubernetes_control_plane_workers_pool_and_networks(admin, lab):
    d = made(admin, k8s(lab))
    p = parts(admin)
    cl = p["k8s-lab"]
    cps, ws = [p[f"k8s-lab-cp{i}"]["id"] for i in (1, 2, 3)], [p[f"k8s-lab-w{i}"]["id"] for i in (1, 2)]
    assert {"ids": cps, "need": 2, "k": "stop"} in cl["deps"] and {"ids": ws, "need": 1, "k": "stop"} in cl["deps"]
    assert cl["ranges"] == [{"role": "Load balancer pool", "from": "10.1.0.60", "to": "10.1.0.79"}]
    assert cl["nets"] == [{"role": "Pod network", "cidr": "10.244.0.0/16"}, {"role": "Service network", "cidr": "10.96.0.0/12"}]
    assert cl["meta"] == {"platform": "k8s", "dist": "nkp", "cni": "Cilium"}
    assert all({"id": lab["ahv"], "k": "stop"} in p[n]["deps"] for n in ("k8s-lab-cp1", "k8s-lab-w2")) and p["k8s-lab-w1"]["kind"] == "Worker" and p["k8s-lab-w1"]["net"] == []
    srv = next(x for x in admin.state()["subnets"] if x["name"] == "Servers")
    pool = [r for r in srv["ranges"] if r["type"] == "ipam"]
    assert pool == [{"id": pool[0]["id"], "type": "ipam", "from": "10.1.0.60", "to": "10.1.0.79", "note": "Load balancer pool", "el": d["id"]}]
    assert sorted(x["f"] for x in admin.state()["servers"]) == ["k8s-lab-cp1.lab.test", "k8s-lab-w1.lab.test", "k8s-lab.lab.test"]
    # an address in the pool is refused afterwards, and the cluster cannot be deleted while its range is there
    r = admin.post("/api/clusters", json=k8s(lab, name="k8s-two", nodes=[{"name": "k8s-two-cp1", "kind": "Control plane", "ips": [{"role": "Node IP", "ip": "10.1.0.65"}]}],
                                             cp=1, ips=[], pool=None, nets=[], servers=[]))
    assert r.status_code == 409 and "in the load balancer pool of k8s-lab" in r.json()["error"]
    assert admin.delete(f"/api/components/{d['id']}").status_code == 409


def test_one_node_like_minikube(admin, lab):
    made(admin, k8s(lab, name="mk", cp=1, need=1, nodes=[{"name": "mk-cp1", "kind": "Control plane", "ips": [{"role": "Node IP", "ip": "10.1.0.130"}]}],
                    ips=[], pool=None, servers=[], nets=[{"role": "Pod network", "cidr": "10.245.0.0/16"}]))
    cl = parts(admin)["mk"]
    assert [g for g in cl["deps"] if "ids" in g] == [{"ids": [parts(admin)["mk-cp1"]["id"]], "need": 1, "k": "stop"}]


@pytest.mark.parametrize("change_, code, words", [
    (lambda b, lab: {"name": "ahv-prod"}, 409, "A component is already called ahv-prod."),
    (lambda b, lab: {"nodes": b["nodes"][:2] + [{**b["nodes"][2], "name": "ahv-dr-n1"}]}, 400, "ahv-dr-n1 is used twice."),
    (lambda b, lab: {"name": "ahv dr"}, 400, "is not a short name"),
    (lambda b, lab: {"ips": [{"role": "Cluster virtual IP", "ip": "10.1.0.111"}]}, 400, "10.1.0.111 is used twice."),
    (lambda b, lab: {"ips": [{"role": "Cluster virtual IP", "ip": "10.1.0.205"}]}, 409, "10.1.0.205 is in the DHCP range of Servers."),
    (lambda b, lab: {"ips": [{"role": "Cluster virtual IP", "ip": "10.1.0.5"}]}, 409, "is in a reserved range of Servers (Switches)."),
    (lambda b, lab: {"ips": [{"role": "Cluster virtual IP", "ip": "10.1.0.1"}]}, 409, "is the gateway of Servers."),
    (lambda b, lab: {"ips": [{"role": "Cluster virtual IP", "ip": "10.1.0.255"}]}, 409, "is the broadcast address of Servers."),
    (lambda b, lab: {"ips": [{"role": "Cluster virtual IP", "ip": "10.1.0.300"}]}, 400, "is not an IPv4 address."),
    (lambda b, lab: {"ips": [{"role": "", "ip": "10.1.0.120"}]}, 400, "say what 10.1.0.120 is for."),
    (lambda b, lab: {"nodes": [{**b["nodes"][0], "ips": [{"role": "AHV host", "ip": ""}]}] + b["nodes"][1:]}, 400, "its AHV host address is needed."),
    (lambda b, lab: {"ctls": b["ctls"][:2]}, 400, "Give one controller for each node."),
    (lambda b, lab: {"nodes": [{**b["nodes"][0], "net": vs(lab, "vs0", 1)}] + b["nodes"][1:]}, 400, "Ethernet1/31 on sw-leaf-a is used twice"),
    (lambda b, lab: {"deps": ["nope"]}, 400, "does not exist any more."),
    (lambda b, lab: {"servers": ["ahv-prod"]}, 400, "Only the cluster and its parts"),
    (lambda b, lab: {"env": "Moon"}, 400, "Unknown environment"),
])
def test_what_is_refused_creates_nothing(admin, lab, change_, code, words):
    body = nutanix(lab)
    r = admin.post("/api/clusters", json={**body, **change_(body, lab)})
    assert r.status_code == code and words in r.json()["error"], r.text
    assert "ahv-dr" not in parts(admin) and not sql("SELECT ip FROM ip_address") and not admin.state()["servers"]


def test_what_is_already_there(admin, lab):
    take(admin, lab["srv"], "10.1.0.112", fqdn="old.lab.test")
    r = admin.post("/api/clusters", json=nutanix(lab))
    assert r.status_code == 409 and "10.1.0.112 is taken in Servers by" in r.json()["error"]
    sql("DELETE FROM ip_address")
    add(admin, "old", ips=["10.1.0.114"])
    r = admin.post("/api/clusters", json=nutanix(lab))
    assert r.status_code == 409 and "10.1.0.114 is already on old" in r.json()["error"]
    add(admin, "ahv-p1", kind="Node", net=vs(lab, "vs0", 0))
    r = admin.post("/api/clusters", json=nutanix(lab, ctls=[{**x, "ips": [{"role": "CVM", "ip": f"10.1.0.{124 + i}"}]} for i, x in enumerate(nutanix(lab)["ctls"])]))
    assert r.status_code == 409 and "Ethernet1/30 on sw-leaf-a is already used by ahv-p1 (eth0)" in r.json()["error"]


def test_take_over_an_address_taken_under_another_name(admin, lab):
    """1.5a: an address taken in a subnet under another name, such as a scan that named the CVM after its node,
    is given to the new component only when the admin chose to take it over; not one on a component, nor a gateway."""
    from conftest import audit
    take(admin, lab["srv"], "10.1.0.112", fqdn="old.lab.test")
    assert admin.post("/api/clusters", json={**nutanix(lab), "takeover": ["10.1.0.113"]}).status_code == 409  # another address
    r = admin.post("/api/clusters", json={**nutanix(lab), "takeover": ["10.1.0.112"]})
    assert r.status_code == 200, r.text
    rec = {i["ip"]: i for i in next(x for x in admin.state()["subnets"] if x["id"] == lab["srv"])["ips"]}
    assert rec["10.1.0.112"]["host"] != "old" and rec["10.1.0.112"]["fn"].endswith("ahv-dr")
    assert any("Address taken over 10.1.0.112 in Servers was old, now part of ahv-dr" in a for a in audit())


def test_take_over_never_takes_a_component_address(admin, lab):
    add(admin, "old", ips=["10.1.0.114"])
    r = admin.post("/api/clusters", json={**nutanix(lab), "takeover": ["10.1.0.114", "10.1.0.1"]})
    assert r.status_code == 409 and "10.1.0.114 is already on old" in r.json()["error"]
    r = admin.post("/api/clusters", json={**nutanix(lab, ips=[{"role": "Cluster virtual IP", "ip": "10.1.0.1"}]), "takeover": ["10.1.0.1"]})
    assert r.status_code == 409 and "gateway" in r.json()["error"]


@pytest.mark.parametrize("change_, words", [
    ({"pool": {"from": "10.1.0.79", "to": "10.1.0.60"}}, "the first address is after the last one"),
    ({"pool": {"from": "10.1.0.252", "to": "10.1.1.5"}}, "both ends must be in the same subnet"),
    ({"pool": {"from": "10.1.0.190", "to": "10.1.0.210"}}, "it overlaps the DHCP range of Servers"),
    ({"pool": {"from": "10.1.0.45", "to": "10.1.0.70"}}, "is in the load balancer pool of this cluster"),
    ({"nets": [{"role": "Pod network", "cidr": "10.1.0.0/16"}]}, "Pod network: it overlaps Servers, 10.1.0.0/24."),
    ({"nets": [{"role": "Pod network", "cidr": "10.96.0.0/16"}, {"role": "Service network", "cidr": "10.96.0.0/12"}]}, "it overlaps another network of this cluster"),
    ({"nets": [{"role": "Pod network", "cidr": "banana"}]}, "is not a network"),
    ({"cp": 2}, "Kubernetes needs 1, 3 or 5 control-plane nodes."),
    ({"runs_on": "nope"}, "does not exist any more."),
])
def test_kubernetes_refusals(admin, lab, change_, words):
    r = admin.post("/api/clusters", json=k8s(lab, **change_))
    assert r.status_code in (400, 409) and words in r.json()["error"], r.text
    assert "k8s-lab" not in parts(admin)


def test_only_admins(user, carol, lab):
    assert user.post("/api/clusters", json=nutanix(lab)).status_code == 403
    assert carol.post("/api/clusters", json=nutanix(lab)).status_code == 403


def test_roles_follow_the_addresses_when_a_part_is_edited(admin, lab):
    made(admin, nutanix(lab))
    n1 = parts(admin)["ahv-dr-n1"]
    assert change(admin, n1["id"], ips=["10.1.0.111"]).status_code == 200
    assert parts(admin)["ahv-dr-n1"]["roles"] == {"10.1.0.111": "AHV host"}


def test_an_existing_server_is_kept(admin, lab):
    admin.post("/api/servers", json={"f": "ahv-dr-n1.lab.test", "ip": "10.1.0.99", "env": "Lab", "cats": ["Old"]})
    d = made(admin, nutanix(lab))
    assert d["servers"] == 6
    old = next(x for x in admin.state()["servers"] if x["f"] == "ahv-dr-n1.lab.test")
    assert old["ip"] == "10.1.0.99" and old["env"] == "Lab" and old["cats"] == ["Old", "Nutanix", "AHV"]  # 2.5c: the categories of the node are added


def test_version_1_0f_is_upgraded(admin):
    """A 1.0f database (revision 0006) gets the new columns, empty."""
    from alembic import command
    from conftest import URL, erase
    from sqlalchemy import text
    db.db.engine.dispose()
    erase()
    engine = db.make_engine(URL)
    with engine.begin() as c:
        command.upgrade(db._alembic(c), "0006")
        c.execute(text("INSERT INTO element (id, name, kind, descr, env, fqdns, ips, restricted, everything, groups, net) VALUES ('e1', 'ahv-prod', 'AHV cluster', '', '', '[]', '[\"10.1.0.45\"]', false, '', '[]', '[]')"))
    db.migrate(engine)
    with engine.connect() as c:
        assert db.revision(engine) == db.newest_revision() == "0030"
        assert [tuple(r) for r in c.execute(text("SELECT name, roles, ranges, nets, meta FROM element"))] == [("ahv-prod", {}, [], [], {})]
    engine.dispose()
