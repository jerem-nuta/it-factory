"""1.7: Edit the whole cluster: the New cluster form on a cluster that exists, with nodes added or removed."""
import copy

from conftest import audit, sql
from test_clusters import lab, made, nutanix  # noqa: F401  lab is a fixture
from test_components import add, parts


def body_of(admin, lab, cid):
    """What the page sends: the creation body, each part with its id."""
    p = parts(admin)
    b = nutanix(lab)
    for i, m in enumerate(b["nodes"]):
        m["id"] = p[f"ahv-dr-n{i + 1}"]["id"]
    for i, m in enumerate(b["ctls"]):
        m["id"] = p[f"ahv-dr-cvm{i + 1}"]["id"]
    b["servers"] = []  # the page asks only for the new parts to be added in Environments
    return b


def test_edit_renames_changes_addresses_and_keeps_what_depends_on_it(admin, user, lab):
    d = made(admin, nutanix(lab))
    app = add(admin, "billing", needs=[d["id"]])
    p0 = parts(admin)
    b = body_of(admin, lab, d["id"])
    b["nodes"][1]["name"] = "ahv-dr-n22"
    b["ctls"][0]["ips"][0]["ip"] = "10.1.0.120"
    b["need"] = 1
    url = f"/api/clusters/{d['id']}"
    assert user.put(url, json=b).status_code == 403
    r = admin.put(url, json=b)
    assert r.status_code == 200, r.text
    p = parts(admin)
    assert p["ahv-dr-n22"]["id"] == p0["ahv-dr-n2"]["id"] and "ahv-dr-n2" not in p  # the same component, renamed
    assert p["ahv-dr-n22"]["fqdns"] == ["ahv-dr-n22.lab.test"] and p["ahv-dr-n22"]["net"][0]["nics"][0]["port"] == "Ethernet1/31"
    assert p["ahv-dr-cvm1"]["ips"][0] == "10.1.0.120" and p["ahv-dr-cvm1"]["roles"]["10.1.0.120"] == "CVM"
    assert {"id": d["id"], "k": "stop"} in p["billing"]["deps"] and app
    assert next(g for g in p["ahv-dr"]["deps"] if "ids" in g)["need"] == 1
    ips = {ip: (host, fn) for ip, host, fn in sql("SELECT ip, host, fn FROM ip_address")}
    assert "10.1.0.114" not in ips and ips["10.1.0.120"] == ("ahv-dr-cvm1", "CVM, ahv-dr") and ips["10.1.0.112"][0] == "ahv-dr-n22"
    servers = {x["f"] for x in admin.state()["servers"]}
    assert "ahv-dr-n22.lab.test" in servers and "ahv-dr-n2.lab.test" not in servers
    log = [x for x in audit() if "Cluster changed ahv-dr" in x][0]
    assert "ahv-dr-n2 renamed ahv-dr-n22" in log and "ahv-dr-cvm1 CVM: 10.1.0.114 → 10.1.0.120" in log and "needs 1 of 3" in log


def test_add_and_remove_nodes(admin, lab):
    d = made(admin, nutanix(lab))
    p0 = parts(admin)
    b = body_of(admin, lab, d["id"])
    # remove the third node and its CVM, add a fourth one
    del b["nodes"][2], b["ctls"][2]
    new_node = copy.deepcopy(nutanix(lab)["nodes"][2])
    new_node.update(name="ahv-dr-n4", ips=[{"role": "AHV host", "ip": "10.1.0.130"}])
    new_node["net"][0]["nics"] = [{"nic": "eth0", "sw": lab["sa"], "port": "Ethernet1/40"}, {"nic": "eth1", "sw": lab["sb"], "port": "Ethernet1/40"}]
    b["nodes"].append(new_node)
    b["ctls"].append({"name": "ahv-dr-cvm4", "kind": "CVM", "on": 2, "ips": [{"role": "CVM", "ip": "10.1.0.131"}]})
    b["servers"] = ["ahv-dr-n4", "ahv-dr-cvm4"]
    url = f"/api/clusters/{d['id']}"
    r = admin.put(url, json=b)
    assert r.status_code == 400 and "Type ahv-dr to confirm that ahv-dr-cvm3, ahv-dr-n3 are removed" in r.json()["error"]
    r = admin.put(url, json={**b, "confirm": "ahv-dr"})
    assert r.status_code == 200, r.text
    p = parts(admin)
    assert "ahv-dr-n3" not in p and "ahv-dr-cvm3" not in p and p["ahv-dr-n4"]["part"] == d["id"]
    assert {"id": p["ahv-dr-n4"]["id"], "k": "stop"} in p["ahv-dr-cvm4"]["deps"]
    assert next(g for g in p["ahv-dr"]["deps"] if "ids" in g)["ids"] == [p0["ahv-dr-cvm1"]["id"], p0["ahv-dr-cvm2"]["id"], p["ahv-dr-cvm4"]["id"]]
    ips = {ip for (ip,) in sql("SELECT ip FROM ip_address")}
    assert "10.1.0.113" not in ips and "10.1.0.116" not in ips and {"10.1.0.130", "10.1.0.131"} <= ips
    servers = {x["f"] for x in admin.state()["servers"]}
    assert "ahv-dr-n4.lab.test" in servers
    log = [x for x in audit() if "Cluster changed ahv-dr" in x][0]
    assert "ahv-dr-cvm3 removed" in log and "ahv-dr-n4 added" in log


def test_edit_checks_like_new_cluster(admin, lab):
    d = made(admin, nutanix(lab))
    other = add(admin, "backup-srv", kind="Server", ips=["10.1.0.150"],
                net=[{"name": "bond0", "use": "", "bond": "", "mode": "Active-backup", "stop": False, "nics": [{"nic": "eth0", "sw": lab["sa"], "port": "Ethernet1/60"}]}])
    url = f"/api/clusters/{d['id']}"
    b = body_of(admin, lab, d["id"])
    b["nodes"][0]["ips"][0]["ip"] = "10.1.0.150"
    r = admin.put(url, json=b)
    assert r.status_code == 409 and "already on backup-srv" in r.json()["error"]
    b = body_of(admin, lab, d["id"])
    b["nodes"][0]["net"][0]["nics"][0]["port"] = "Ethernet1/60"
    r = admin.put(url, json=b)
    assert r.status_code == 409 and "backup-srv" in r.json()["error"]
    b = body_of(admin, lab, d["id"])
    b["nodes"][0]["name"] = "backup-srv"
    assert admin.put(url, json=b).status_code == 409
    b = body_of(admin, lab, d["id"])
    b["nodes"][0]["id"] = other  # not a part of this cluster
    assert admin.put(url, json=b).status_code == 409
    b = body_of(admin, lab, d["id"])
    b["deps"] = [b["nodes"][0]["id"]]
    assert admin.put(url, json=b).status_code == 400
    # nothing changed: its own addresses, ports and names are not in its way
    r = admin.put(url, json=body_of(admin, lab, d["id"]))
    assert r.status_code == 200 and r.json()["changes"] == 0, r.text
    assert admin.put("/api/clusters/" + "0" * 16, json=body_of(admin, lab, d["id"])).status_code == 404


def test_the_cvm_layout_follows_a_new_address(admin, lab):
    d = made(admin, nutanix(lab))
    p = parts(admin)
    s = {x["name"]: x["id"] for x in admin.state()["subnets"]}
    cvms = {p[f"ahv-dr-cvm{i}"]["id"]: [{"nic": "eth0", "role": "CVM", "ip": f"10.1.0.{113 + i}", "subnet": s["Servers"], "vs": "vs0"}] for i in (1, 2, 3)}
    assert admin.put(f"/api/clusters/{d['id']}/network", json={"cvms": cvms}).status_code == 200
    b = body_of(admin, lab, d["id"])
    b["ctls"][1]["ips"][0]["ip"] = "10.1.0.121"
    assert admin.put(f"/api/clusters/{d['id']}", json=b).status_code == 200
    assert parts(admin)["ahv-dr-cvm2"]["meta"]["vnics"][0]["ip"] == "10.1.0.121"


def test_text_size_and_font_for_each_person(admin, user):
    assert user.put("/api/me/prefs", json={"text": {"font": "atkinson", "size": 125}}).status_code == 200
    assert user.state()["prefs"]["text"] == {"font": "atkinson", "size": 125}
    assert "text" not in (admin.state()["prefs"] or {})  # others are not changed
    assert user.put("/api/me/prefs", json={"projects": "h"}).status_code == 200  # Projects keeps working, the text stays
    assert user.state()["prefs"] == {"projects": "h", "text": {"font": "atkinson", "size": 125}}
    for bad in ({"font": "comic", "size": 100}, {"font": "onest", "size": 300}, {"font": "onest", "size": 110}):
        assert user.put("/api/me/prefs", json={"text": bad}).status_code == 400
    assert user.put("/api/me/prefs", json={"text": None}).status_code == 200
    assert user.state()["prefs"] == {"projects": "h"}
    assert user.put("/api/text-default", json={"font": "system", "size": 112}).status_code == 403
    assert admin.put("/api/text-default", json={"font": "system", "size": 112}).status_code == 200
    assert user.state()["textDef"] == {"font": "system", "size": 112}
    assert any("Default text changed" in x and "system, 112 %" in x for x in audit())


def test_network_cards_of_a_virtual_machine(admin, user):
    from test_network import subnet
    from test_components import change
    sid = subnet(admin)
    other = subnet(admin, name="Storage", cidr="10.40.0.0/24", gw="10.40.0.1", vlan="40", ranges=[])
    pc = add(admin, "pc-workloads", kind="Prism Central", ips=["10.1.0.43", "10.40.0.43"])
    cards = [{"nic": "eth0", "ip": "10.1.0.43", "subnet": sid}, {"nic": "eth1", "ip": "10.40.0.43", "subnet": other}]
    assert change(admin, pc, vnics=cards).status_code == 200
    seen = parts(user)["pc-workloads"]["meta"]["vnics"]
    assert [(x["nic"], x["subnet"], x["ip"]) for x in seen] == [("eth0", sid, "10.1.0.43"), ("eth1", other, "10.40.0.43")]
    for bad, word in (([{"nic": "eth0", "ip": "10.1.0.43", "subnet": other}], "is not in Storage"), ([{"nic": "eth0", "ip": "10.1.0.99", "subnet": sid}], "not one of its addresses"),
                      ([{"nic": "eth0", "subnet": sid}, {"nic": "ETH0", "subnet": sid}], "twice"), ([{"nic": "eth0", "subnet": "0" * 16}], "no longer exists")):
        r = change(admin, pc, vnics=bad)
        assert r.status_code == 400 and word in r.json()["error"], (bad, r.text)
    assert change(admin, pc, desc="Workloads").status_code == 200  # without vnics: the cards stay
    assert len(parts(admin)["pc-workloads"]["meta"]["vnics"]) == 2
    assert change(admin, pc, vnics=[]).status_code == 200
    assert "vnics" not in parts(admin)["pc-workloads"]["meta"]


def test_column_widths_for_each_person(admin, user):
    key = "Network#0:Subnet|Used on|For|Free|"
    assert user.put("/api/me/prefs", json={"cols": {"key": key, "widths": [200, 180, 220, 120, 160]}}).status_code == 200
    assert user.state()["prefs"]["cols"] == {key: [200, 180, 220, 120, 160]}
    assert "cols" not in (admin.state()["prefs"] or {})
    assert user.put("/api/me/prefs", json={"cols": {"key": key, "widths": [10, 3000]}}).status_code == 400
    assert user.put("/api/me/prefs", json={"cols": {"key": key, "widths": []}}).status_code == 200
    assert user.state()["prefs"]["cols"] == {}


def test_remove_an_account_from_a_server(admin, user):
    sid = admin.post("/api/servers", json={"f": "pc01.lab.test", "ip": "10.1.0.43", "env": "Production", "cats": []}).json()["id"]
    r = admin.post("/api/accounts", json={"name": "svc-unlink", "desc": "", "cats": [], "restricted": False, "pwMode": "one", "password": "Unlink-Me-123!", "srv": [sid]})
    assert r.status_code == 200, r.text
    aid = next(a for a in admin.state()["accounts"] if a["name"] == "svc-unlink")["id"]
    assert next(a for a in admin.state()["accounts"] if a["id"] == aid)["srv"] == [sid]
    assert user.delete(f"/api/accounts/{aid}/servers/{sid}").status_code == 403
    assert admin.delete(f"/api/accounts/{aid}/servers/{sid}").status_code == 200
    s = admin.state()
    assert next(a for a in s["accounts"] if a["id"] == aid)["srv"] == [] and any(x["id"] == sid for x in s["servers"])  # only the link goes
    assert any("Account changed svc-unlink server pc01.lab.test removed" in x for x in audit())


def test_a_web_page_has_a_user(admin, user):
    from test_components import change
    i = add(admin, "pc-workloads", kind="Prism Central", ips=["10.1.0.43"])
    ways = [{"kind": "web", "label": "Prism Central", "host": "10.1.0.43", "port": 9440, "extra": "", "user": "admin"},
            {"kind": "ssh", "host": "10.1.0.43", "extra": "nutanix", "user": "ignored"}]
    assert change(admin, i, access=ways).status_code == 200
    seen = parts(user)["pc-workloads"]["access"]
    assert seen[0]["user"] == "admin" and seen[0]["extra"] == "" and "user" not in seen[1]
    r = change(admin, i, access=[{"kind": "web", "host": "10.1.0.43", "user": 'ad"min'}])
    assert r.status_code == 400 and "quotes" in r.json()["error"]
