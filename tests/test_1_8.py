"""1.8: AHV networking (OVS bond modes, trunk network cards) and the versions each component runs."""
from conftest import audit
from test_1_6 import net_body
from test_clusters import lab, made, nutanix, vs  # noqa: F401  lab is a fixture
from test_components import add, change, parts
from test_network import subnet


def test_ahv_bond_modes_are_accepted(admin, lab):
    body = nutanix(lab)
    for i, n in enumerate(body["nodes"]):
        n["net"] = vs(lab, "vs0", i)
        n["net"][0].update(mode="balance-tcp with LACP", bond="br0-up")
    d = made(admin, body)
    p = parts(admin)
    assert p["ahv-dr-n1"]["net"][0]["mode"] == "balance-tcp with LACP" and p["ahv-dr-n1"]["net"][0]["bond"] == "br0-up"
    b = net_body(lab, p, start=40)
    for layout in b["nodes"].values():
        layout[0]["mode"] = "balance-slb"
    r = admin.put(f"/api/clusters/{d['id']}/network", json=b)
    assert r.status_code == 200, r.text
    assert parts(admin)["ahv-dr-n2"]["net"][0]["mode"] == "balance-slb"
    bad = admin.post("/api/components", json={"name": "odd-host", "kind": "Server", "net": [{"name": "vs0", "mode": "balance-who", "nics": []}]})
    assert bad.status_code == 400 and "Unknown bond mode" in bad.json()["error"]


def test_a_trunk_card_carries_other_subnets(admin, user):
    mgmt = subnet(admin)
    storage = subnet(admin, name="Storage", cidr="10.40.0.0/24", gw="10.40.0.1", vlan="40", ranges=[])
    backup = subnet(admin, name="Backup", cidr="10.50.0.0/24", gw="10.50.0.1", vlan="50", ranges=[])
    vm = add(admin, "fw-vm", kind="Virtual machine", ips=["10.1.0.60"])
    trunk = {"nic": "eth0", "ip": "10.1.0.60", "subnet": mgmt, "vmode": "trunk", "tagged": [storage, backup, storage, mgmt], "vlans": [300, 200, 300]}
    r = change(admin, vm, vnics=[trunk])
    assert r.status_code == 200, r.text
    card = parts(user)["fw-vm"]["meta"]["vnics"][0]
    # its own subnet stays untagged, a subnet ticked twice counts once, the VLANs are sorted
    assert card["vmode"] == "trunk" and card["tagged"] == [storage, backup] and card["vlans"] == [200, 300]
    for bad, word in (({"tagged": ["0" * 16]}, "no longer exists"), ({"tagged": [], "vlans": [4095]}, "1 to 4094"), ({"tagged": [mgmt], "vlans": []}, "at least one other")):
        r = change(admin, vm, vnics=[{**trunk, **bad}])
        assert r.status_code == 400 and word in r.json()["error"], (bad, r.text)
    # an access card keeps nothing of a trunk
    assert change(admin, vm, vnics=[{**trunk, "vmode": "access"}]).status_code == 200
    card = parts(admin)["fw-vm"]["meta"]["vnics"][0]
    assert "vmode" not in card and "tagged" not in card and "vlans" not in card


def test_versions_of_a_component(admin, user):
    pc = add(admin, "pc-main", kind="Prism Central", ips=["10.1.0.45"])
    vers = [{"product": "Prism Central", "version": "pc.2024.3.1"}, {"product": "NCC", "version": "5.1.1"}]
    assert user.put(f"/api/components/{pc}", json={"name": "pc-main", "vers": vers}).status_code == 403
    r = change(admin, pc, vers=vers)
    assert r.status_code == 200, r.text
    assert parts(user)["pc-main"]["meta"]["vers"] == vers
    assert change(admin, pc, desc="Main Prism Central").status_code == 200  # without vers: they stay
    assert parts(admin)["pc-main"]["meta"]["vers"] == vers
    for bad, word in (([vers[0], {"product": "prism central", "version": "pc.2024.3"}], "twice"), ([{"product": "AOS", "version": "7.0; rm -rf"}], "is not a version")):
        r = change(admin, pc, vers=bad)
        assert r.status_code == 400 and word in r.json()["error"], (bad, r.text)
    assert change(admin, pc, vers=[{"product": "ESXi", "version": "8.0 U3d"}]).status_code == 200
    assert parts(admin)["pc-main"]["meta"]["vers"] == [{"product": "ESXi", "version": "8.0 U3d"}]
    assert change(admin, pc, vers=[]).status_code == 200
    assert "vers" not in parts(admin)["pc-main"]["meta"]
    assert any("pc-main" in x and "Versions: ESXi 8.0 U3d" in x for x in audit())
