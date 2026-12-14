"""1.8a: the network of the nodes changed in Edit the whole cluster, and the switches a cluster depends on follow its nodes."""
from conftest import audit
from test_1_6 import net_body
from test_1_7 import body_of
from test_clusters import lab, made, nutanix  # noqa: F401  lab is a fixture
from test_components import add, change, parts


def switches(admin, lab, name="ahv-dr"):
    """The switches a cluster depends on: switch id -> stop or limit."""
    return {d["id"]: d["k"] for d in parts(admin)[name]["deps"] if d.get("id") in (lab["sa"], lab["sb"])}


def test_the_cluster_depends_on_the_switches_of_its_nodes(admin, lab):
    d = made(admin, nutanix(lab))
    # each vswitch has a NIC on each switch: the cluster works with limits without one of them
    assert switches(admin, lab) == {lab["sa"]: "limit", lab["sb"]: "limit"}
    assert {"id": lab["dns"], "k": "stop"} in parts(admin)["ahv-dr"]["deps"]  # what was ticked by hand stays
    # Network of the nodes: both NICs on leaf A, so it stops without leaf A, and leaf B is no longer needed
    p = parts(admin)
    b = net_body(lab, p, start=40)
    for layout in b["nodes"].values():
        layout[0]["nics"][1]["sw"] = lab["sa"]
        layout[0]["nics"][1]["port"] = layout[0]["nics"][0]["port"].replace("1/", "1/1")
    assert admin.put(f"/api/clusters/{d['id']}/network", json=b).status_code == 200
    assert switches(admin, lab) == {lab["sa"]: "stop"}
    assert any("ahv-dr" in x and "no longer depends on sw-leaf-b" in x for x in audit())
    # a switch that no node uses is dropped from the cluster, even when ticked in its own form
    cl = parts(admin)["ahv-dr"]
    r = change(admin, cl["id"], needs=[{"id": lab["sb"], "k": "stop"}] + [x for x in cl["deps"] if "id" in x])
    assert r.status_code == 200, r.text
    assert switches(admin, lab) == {lab["sa"]: "stop"}


def test_a_node_changed_alone_moves_the_switches_of_its_cluster(admin, lab):
    made(admin, nutanix(lab))
    leaf_c = add(admin, "sw-leaf-c", kind="Switch")
    n1 = parts(admin)["ahv-dr-n1"]
    net = [{**n1["net"][0], "nics": [{**n1["net"][0]["nics"][0]}, {"nic": "eth1", "sw": leaf_c, "port": "Ethernet1/7"}]}]
    assert change(admin, n1["id"], net=net).status_code == 200
    deps = {d["id"]: d["k"] for d in parts(admin)["ahv-dr"]["deps"] if "id" in d}
    assert deps[lab["sa"]] == "limit" and deps[lab["sb"]] == "limit" and deps[leaf_c] == "limit"  # the other nodes still use leaf B


def test_edit_the_whole_cluster_changes_the_network_of_its_nodes(admin, lab):
    d = made(admin, nutanix(lab))
    b = body_of(admin, lab, d["id"])
    for i, m in enumerate(b["nodes"]):
        m["net"] = [{**m["net"][0], "mode": "balance-slb", "nics": [{"nic": "eth2", "sw": lab["sa"], "port": f"Ethernet1/{50 + i}"}, {"nic": "eth3", "sw": lab["sb"], "port": f"Ethernet1/{60 + i * 2}"}]}]
    r = admin.put(f"/api/clusters/{d['id']}", json=b)
    assert r.status_code == 200, r.text
    n3 = parts(admin)["ahv-dr-n3"]["net"][0]
    assert n3["mode"] == "balance-slb" and [(k["nic"], k["port"]) for k in n3["nics"]] == [("eth2", "Ethernet1/52"), ("eth3", "Ethernet1/64")]
    assert any("ahv-dr-n3: network vs0 balance-slb: eth2 sw-leaf-a Ethernet1/52, eth3 sw-leaf-b Ethernet1/64" in x for x in audit())
    # a port of another component is refused, the cluster's own old ports are free to take again
    add(admin, "esx-1", kind="Node", net=[{"name": "vSwitch0", "use": "", "bond": "", "mode": "Active-backup", "stop": True, "nics": [{"nic": "vmnic0", "sw": lab["sa"], "port": "Ethernet1/90"}]}])
    b["nodes"][2]["net"][0]["nics"][0]["port"] = "Ethernet1/90"
    r = admin.put(f"/api/clusters/{d['id']}", json=b)
    assert r.status_code == 409 and "already used by esx-1" in r.json()["error"]
    b["nodes"][2]["net"][0]["nics"][0]["port"] = "Ethernet1/32"  # its port before this edit
    assert admin.put(f"/api/clusters/{d['id']}", json=b).status_code == 200
