"""1.6: replace components with a cluster from a scan, the network of the nodes, how to access the parts, SCP, scans of every subnet and automatic scans."""
import datetime as dt
import time

from conftest import audit, sql
from test_clusters import lab, made, nutanix  # noqa: F401  lab is a fixture
from test_components import add, change, parts


def by_hand(admin, lab):
    """What someone added by hand before the cluster existed: the cluster, a node and a CVM, with an application that needs the cluster."""
    cl = add(admin, "ahv-dr", kind="AHV cluster", ips=["10.1.0.110"])
    n1 = add(admin, "ahv-dr-n1", kind="Node", ips=["10.1.0.111"], part=cl,
             net=[{"name": "vs0", "use": "", "bond": "", "mode": "Active-backup", "stop": True, "nics": [{"nic": "eth0", "sw": lab["sa"], "port": "Ethernet1/30"}]}])
    cvm = add(admin, "ahv-dr-cvm1", kind="CVM", ips=["10.1.0.114"], part=cl, needs=[n1])
    app = add(admin, "billing", needs=[cl, cvm])
    return {"cl": cl, "n1": n1, "cvm": cvm, "app": app}


def test_replace_needs_the_name_and_keeps_what_pointed_to_the_old_ones(admin, lab):
    old = by_hand(admin, lab)
    body = nutanix(lab, replace=[old["cl"], old["n1"], old["cvm"]])
    r = admin.post("/api/clusters", json=body)
    assert r.status_code == 400 and "Type ahv-dr to confirm" in r.json()["error"]
    assert admin.post("/api/clusters", json={**body, "confirm": "AHV-DR"}).status_code == 400
    d = made(admin, {**body, "confirm": "ahv-dr"})
    p = parts(admin)
    assert p["ahv-dr"]["id"] == d["id"] != old["cl"] and old["n1"] not in {e["id"] for e in p.values()}
    assert p["ahv-dr-n1"]["part"] == d["id"] and p["ahv-dr-n1"]["net"][0]["nics"][0]["port"] == "Ethernet1/30"  # the old node's port is free for the new one
    name = {e["id"]: n for n, e in p.items()}
    assert {name[x["id"]] for x in p["billing"]["deps"]} == {"ahv-dr", "ahv-dr-cvm1"}  # the application now needs the new cluster and the new CVM
    assert any("Components replaced ahv-dr" in x and "3 replaced" in x for x in audit())


def test_replace_refuses_a_component_that_is_gone(admin, lab):
    old = by_hand(admin, lab)
    r = admin.post("/api/clusters", json=nutanix(lab, replace=[old["cl"], "0" * 16], confirm="ahv-dr"))
    assert r.status_code == 409 and "no longer exists" in r.json()["error"]
    assert old["cl"] in {e["id"] for e in admin.state()["elements"]}


def test_without_replace_the_names_still_clash(admin, lab):
    by_hand(admin, lab)
    assert admin.post("/api/clusters", json=nutanix(lab)).status_code in (400, 409)


def net_body(lab, p, mode="LACP (802.3ad)", start=30, sw="sa"):
    nodes = {p[f"ahv-dr-n{i}"]["id"]: [{"name": "vs0", "use": "Management and CVM", "bond": "br0-up", "mode": mode, "stop": True,
                                       "nics": [{"nic": "eth0", "sw": lab[sw], "port": f"Ethernet1/{start + i}"}, {"nic": "eth1", "sw": lab["sb"], "port": f"Ethernet1/{start + i}"}]}]
             for i in (1, 2, 3)}
    return {"nodes": nodes}


def test_the_network_of_the_nodes_is_saved_and_checked(admin, user, lab):
    d = made(admin, nutanix(lab))
    p = parts(admin)
    url = f"/api/clusters/{d['id']}/network"
    assert user.put(url, json=net_body(lab, p)).status_code == 403
    r = admin.put(url, json=net_body(lab, p, start=40))
    assert r.status_code == 200 and r.json()["changes"] > 0, r.text
    p = parts(admin)
    assert p["ahv-dr-n2"]["net"][0]["mode"] == "LACP (802.3ad)" and p["ahv-dr-n2"]["net"][0]["nics"][0]["port"] == "Ethernet1/42"
    assert any("Cluster network changed ahv-dr" in x and "Ethernet1/42" in x for x in audit())
    # the same port twice in one save, or a port another component uses
    b = net_body(lab, p, start=40)
    first = list(b["nodes"])[0]
    b["nodes"][first][0]["nics"][1]["port"] = "Ethernet1/42"
    r = admin.put(url, json=b)
    assert r.status_code == 409 and "Ethernet1/42" in r.json()["error"]
    other = add(admin, "backup-srv", kind="Server",
                net=[{"name": "bond0", "use": "", "bond": "", "mode": "Active-backup", "stop": False, "nics": [{"nic": "eth0", "sw": lab["sa"], "port": "Ethernet1/60"}]}])
    b = net_body(lab, p, start=40)
    b["nodes"][first][0]["nics"][0]["port"] = "ethernet1/60"
    r = admin.put(url, json=b)
    assert r.status_code == 409 and "backup-srv" in r.json()["error"]
    assert other
    assert admin.put(url, json={"nodes": {other: []}}).status_code == 400  # not a part of this cluster
    b = net_body(lab, p)
    b["nodes"][first][0]["mode"] = "Teaming"
    assert admin.put(url, json=b).status_code == 400


def test_a_single_component_cannot_take_a_used_port(admin, lab):
    made(admin, nutanix(lab))
    one = lambda port: [{"name": "bond0", "use": "", "bond": "", "mode": "Active-backup", "stop": False, "nics": [{"nic": "eth0", "sw": lab["sa"], "port": port}]}]  # noqa: E731
    i = add(admin, "backup-srv", kind="Server")
    r = change(admin, i, net=one("Ethernet1/31"))
    assert r.status_code == 409 and "ahv-dr-n2" in r.json()["error"]
    assert change(admin, i, net=one("Ethernet1/48")).status_code == 200


def test_the_cvm_layout_is_checked(admin, lab):
    d = made(admin, nutanix(lab))
    p = parts(admin)
    s = {x["name"]: x["id"] for x in admin.state()["subnets"]}
    url = f"/api/clusters/{d['id']}/network"
    cvms = lambda vs="vs0", sub="Servers", ip=None: {p[f"ahv-dr-cvm{i}"]["id"]: [{"nic": "eth0", "role": "CVM", "ip": ip or f"10.1.0.{113 + i}", "subnet": s[sub], "vs": vs}]  # noqa: E731
                                                       for i in (1, 2, 3)}
    r = admin.put(url, json={"cvms": cvms()})
    assert r.status_code == 200, r.text
    assert parts(admin)["ahv-dr-cvm2"]["meta"]["vnics"] == [{"nic": "eth0", "role": "CVM", "ip": "10.1.0.115", "subnet": s["Servers"], "vs": "vs0"}]
    for bad, word in ((cvms(vs="vs1"), "vs1 is not on ahv-dr-n1"), (cvms(sub="Storage"), "is not in Storage"), (cvms(ip="10.1.0.99"), "not one of its addresses")):
        r = admin.put(url, json={"cvms": bad})
        assert r.status_code == 400 and word in r.json()["error"], r.text


def test_how_to_access_the_parts_and_scp(admin, user, lab):
    d = made(admin, nutanix(lab))
    p = parts(admin)
    body = {"parts": {p[f"ahv-dr-cvm{i}"]["id"]: [{"kind": "web", "label": "Prism", "host": f"10.1.0.{113 + i}", "port": 9440},
                                                  {"kind": "scp", "host": f"10.1.0.{113 + i}", "port": 22, "extra": "nutanix"}] for i in (1, 2, 3)}
            | {p[f"ahv-dr-n{i}"]["id"]: [{"kind": "ssh", "host": f"10.1.0.{110 + i}", "extra": "root"}] for i in (1, 2, 3)}}
    url = f"/api/clusters/{d['id']}/access"
    assert user.put(url, json=body).status_code == 403
    assert admin.put(url, json=body).status_code == 200
    seen = parts(user)
    pick = lambda w: {k: w.get(k) for k in ("kind", "host", "port", "extra")}  # noqa: E731
    assert pick(seen["ahv-dr-cvm3"]["access"][1]) == {"kind": "scp", "host": "10.1.0.116", "port": 22, "extra": "nutanix"}
    assert [pick(w) for w in seen["ahv-dr-n1"]["access"]] == [{"kind": "ssh", "host": "10.1.0.111", "port": None, "extra": "root"}]
    assert any("How to access its parts changed ahv-dr" in x and "every CVM: Prism, scp" in x for x in audit())
    r = admin.put(url, json={"parts": {d["id"]: []}})
    assert r.status_code == 400 and "not part of" in r.json()["error"]
    r = admin.put(url, json={"parts": {p["ahv-dr-n1"]["id"]: [{"kind": "scp", "host": "a b"}]}})
    assert r.status_code == 400 and "access 1" in r.json()["error"]


def fake_scans(monkeypatch, answers):
    from itfactory import scanner

    async def no_port(ip, port, gate):
        return False

    async def no_name(ip):
        return ""
    monkeypatch.setattr(scanner, "_port", no_port)
    monkeypatch.setattr(scanner, "_name", no_name)
    monkeypatch.setattr(scanner, "ping", lambda ip, timeout=1.0: ip in answers)


def small(admin, name, cidr):
    return admin.post("/api/subnets", json={"name": name, "cidr": cidr, "gw": "", "vlan": "", "who": "all", "groups": [], "user": "", "right": "take",
                                           "envs": [], "els": [], "ranges": []}).json()["id"]


def wait(admin):
    for _ in range(100):
        if not any(j["running"] for j in admin.get("/api/scans").json()["jobs"].values()):
            return
        time.sleep(0.1)


def test_scan_every_subnet(admin, user, monkeypatch):
    fake_scans(monkeypatch, {"10.9.0.5", "10.9.1.6"})
    a, b = small(admin, "A", "10.9.0.0/28"), small(admin, "B", "10.9.1.0/28")
    small(admin, "Big", "10.8.0.0/20")
    assert user.post("/api/scans").status_code == 403 and user.get("/api/scans").status_code == 403
    r = admin.post("/api/scans")
    assert r.status_code == 200 and set(r.json()["ids"]) == {a, b}  # the /20 is too big
    wait(admin)
    sc = {x["id"]: x["scan"] for x in admin.state()["subnets"]}
    assert [x["ip"] for x in sc[a]["results"]] == ["10.9.0.5"] and [x["ip"] for x in sc[b]["results"]] == ["10.9.1.6"]
    assert any("Scan of every subnet started" in x for x in audit())


def test_automatic_scans_are_saved_and_due_on_their_slots(admin, user, monkeypatch):
    from itfactory import db, scanner
    a = small(admin, "A", "10.9.0.0/28")
    small(admin, "B", "10.9.1.0/28")
    good = {"on": True, "every": 6, "at": "02", "which": "some", "ids": [a], "report": True}
    assert user.put("/api/autoscan", json=good).status_code == 403
    assert admin.put("/api/autoscan", json={**good, "ids": []}).status_code == 400
    assert admin.put("/api/autoscan", json={**good, "every": 0}).status_code == 400
    assert admin.put("/api/autoscan", json={**good, "at": "24"}).status_code == 400
    r = admin.put("/api/autoscan", json=good)
    assert r.status_code == 200 and r.json()["state"]["autoscan"]["on"] and r.json()["state"]["autoscan"]["next"]
    assert "autoscan" not in user.state()
    since = dt.datetime.fromisoformat(sql("SELECT value->>'since' FROM setting WHERE key = 'autoscan'")[0][0])
    tz = since.astimezone().tzinfo
    first = scanner.next_slot({"every": 6, "at": "02"}, since)
    assert first.hour in (2, 8, 14, 20) and first > since
    with db.session() as s:
        assert scanner.due(s, first - dt.timedelta(minutes=1)) == []  # turned on after the last slot: nothing yet
        s.commit()
    with db.session() as s:
        assert [x for x, _ in scanner.due(s, first + dt.timedelta(minutes=1))] == [a]
        s.commit()
    with db.session() as s:
        assert scanner.due(s, first + dt.timedelta(minutes=2)) == []  # once per slot
        s.commit()
    with db.session() as s:
        assert len(scanner.due(s, first + dt.timedelta(hours=6, minutes=1))) == 1
        s.commit()
    assert tz is not None
    admin.put("/api/autoscan", json={**good, "on": False})
    with db.session() as s:
        assert scanner.due(s, first + dt.timedelta(days=3)) == []
        s.commit()
    assert any("Automatic scans changed" in x and "turned off" in x for x in audit())


def test_automatic_scans_report_what_changed(admin, monkeypatch):
    from itfactory import scanner
    a = small(admin, "A", "10.9.0.0/28")
    assert admin.put("/api/autoscan", json={"on": True, "every": 1, "at": "00", "which": "all", "ids": [], "report": True}).status_code == 200
    since = dt.datetime.fromisoformat(sql("SELECT value->>'since' FROM setting WHERE key = 'autoscan'")[0][0])
    t = scanner.next_slot({"every": 1, "at": "00"}, since) + dt.timedelta(minutes=1)
    fake_scans(monkeypatch, {"10.9.0.5", "10.9.0.6"})
    assert scanner.tick(t) == 1
    wait(admin)
    fake_scans(monkeypatch, {"10.9.0.6", "10.9.0.7"})
    assert scanner.tick(t + dt.timedelta(hours=1)) == 1
    wait(admin)
    log = audit()
    assert any("Address answers" in x and "10.9.0.7" in x for x in log) and any("Address silent" in x and "10.9.0.5" in x for x in log)
    assert next(x for x in admin.state()["subnets"] if x["id"] == a)["scan"]["by"] == "Automatic scan"
