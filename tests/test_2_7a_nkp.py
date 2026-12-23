"""2.7a: the page Kubernetes of Applications: the clusters of NKP, their pools and their nodes, read only; the state of the nodes, each minute."""

import datetime as dt

import fakenkp
import pytest
from conftest import DIR, audit
from fakenkp import LAB, TOKEN, Nkp

from itfactory import db, k8s, nkp, prism, red
from itfactory.core import put_setting
from itfactory.tables import Element, SecSource, Setting, Team, now


def read(b, name, host=""):
    r = b.post("/api/security/k8s", json={"name": name, "url": f"https://{host or LAB[name][3]}:6443", "ca": "", "token": TOKEN})
    assert r.status_code == 200, r.text
    return next(x["id"] for x in r.json()["sources"] if x["name"] == name)


@pytest.fixture
def lab(admin, monkeypatch):
    """Security reads nkp-mgmt and nkp-prod; the nodes are VMs of two AHV clusters."""
    fake = Nkp()
    monkeypatch.setattr(k8s, "http", fake)
    with db.session() as s:
        shop = Team(name="Shop", groups=[f"{DIR}|Network"])  # carol is in Network
        s.add(shop)
        for pe in ("cluster-a", "cluster-b"):
            e = Element(name=pe, kind="AHV cluster")
            s.add(e)
            s.flush()
            put_setting(s, prism.vms_key(e), {"at": "x", "vms": [{"n": n, "id": n, "p": "ON", "cpu": 8, "mem": 0, "ips": [ip], "o": "", "pj": v[5], "cats": [], "d": []}
                                                                 for name, v in LAB.items() if v[9] == pe for n, _p, ip in fakenkp.names(name)]})
        s.commit()
        fake.shop = shop.id
    fake.sid = {n: read(admin, n) for n in ("nkp-mgmt", "nkp-prod")}
    return fake


def rows(b):
    return {r["name"]: r for r in b.get("/api/kubernetes").json()["rows"]}


def one(b, name):
    r = b.get("/api/kubernetes/one", params={"ref": rows(b)[name]["id"]})
    assert r.status_code == 200, r.text
    return r.json()


def minute(n=1):
    """The state of the nodes, n minutes from now."""
    return nkp.read_live(now() + dt.timedelta(minutes=n))


# ---------- the list

def test_the_clusters_and_what_needs_someone(admin, lab):
    r = rows(admin)
    assert list(r) == ["nkp-mgmt", "nkp-edge", "nkp-prod", "nkp-staging"]  # the one that manages first
    assert [(x["nkp"], x["k8s"], x["nodes"], x["on"]) for x in r.values()] == [
        ("2.19.0", "1.36.2", [7, 7, 3], ["cluster-a"]), ("2.18.0", "1.35.0", [6, 6, 3], ["cluster-b"]), ("2.18.0", "1.35.0", [9, 9, 3], ["cluster-a"]), ("2.19.0", "1.36.2", [4, 4, 1], ["cluster-b"])]
    assert r["nkp-mgmt"]["boss"] and r["nkp-mgmt"]["manages"] == 3 and r["nkp-prod"]["by"] == "nkp-mgmt" and r["nkp-mgmt"]["by"] == ""
    assert r["nkp-prod"]["st"] == ["info", "2.19.0 is available"] and r["nkp-staging"]["st"] == ["ok", "All good"]
    assert r["nkp-prod"]["comp"] and not r["nkp-edge"]["comp"]  # Security reads it: it is a component; the other one is known by its management cluster only


def test_one_cluster(admin, lab):
    x = one(admin, "nkp-prod")
    assert (x["host"], x["ws"], x["image"], x["pc"], x["cni"], x["ctr"], x["project"], x["bossName"]) == (
        "192.0.2.120", "app-owners", "nkp-rocky-9.8-1.35.0", "pc-a.lab.example", "Cilium", ["k8s-prod"], "k8s-prod", "nkp-mgmt")
    assert x["lb"] == {"ranges": [["192.0.2.121", "192.0.2.130"]], "used": 1, "total": 10} and x["projects"] == [["k8s-prod", 9]]
    assert [(p["name"], p["cp"], p["want"], p["ready"], p["n"], p["cpu"], p["mem"] >> 30, p["disk"] >> 30, p["min"], p["max"], p["use"], p["taints"]) for p in x["pools"]] == [
        ("", True, 3, 3, 3, 4, 16, 80, None, None, [30, 45], []), ("general", False, 4, 4, 4, 8, 32, 120, None, None, [30, 45], []),
        ("batch", False, None, 2, 2, 16, 64, 200, 1, 5, [30, 45], ["workload=batch"])]
    assert [n["name"] for n in x["list"]][:4] == ["nkp-prod-cp-1", "nkp-prod-cp-2", "nkp-prod-cp-3", "nkp-prod-batch-1"] and x["list"][0]["on"] == "cluster-a" and x["list"][0]["vm"] == "nkp-prod-cp-1"
    assert [(n["name"], n["pods"], n["sick"]) for n in x["spaces"] if not n["own"]] == [("payments", 0, 0), ("shop", 3, 1)] and x["read"] == {"own": True, "man": True}


def test_a_cluster_that_only_its_management_cluster_knows(admin, lab):
    x = one(admin, "nkp-edge")
    assert x["read"] == {"own": False, "man": True} and [len(x["list"]), len(x["pools"]), x["spaces"], x["pools"][1]["use"]] == [6, 2, [], None]
    assert admin.post("/api/kubernetes/add", json={"ref": x["id"]}).status_code == 200
    r = rows(admin)["nkp-edge"]
    assert r["comp"] and r["by"] == "nkp-mgmt" and r["nodes"] == [6, 6, 3] and list(rows(admin)).count("nkp-edge") == 1
    with db.session() as s:
        e = s.get(Element, r["id"])
        assert (e.kind, e.ips, e.meta["nkp"]) == ("Kubernetes", ["192.0.2.140"], True) and e.meta["mgmt"] == rows(admin)["nkp-mgmt"]["id"]
    assert admin.post("/api/kubernetes/add", json={"ref": x["id"]}).status_code == 404  # it is there now
    assert any("nkp-edge Kubernetes, managed by nkp-mgmt" in x for x in audit())


def test_before_nkp_2_18_the_cluster_itself_says_it(admin, monkeypatch):
    monkeypatch.setattr(k8s, "http", Nkp(old=True))
    read(admin, "nkp-mgmt")
    assert [(r["nkp"], r["nodes"][0]) for r in rows(admin).values()] == [("2.19.0", 7), ("2.18.0", 6), ("2.18.0", 9), ("2.19.0", 4)]


def test_another_kubernetes_keeps_its_line(admin):
    with db.session() as s:
        s.add(Element(name="k3s", kind="Kubernetes", meta={"vers": [{"product": "Kubernetes", "version": "1.33.1"}]}))
        s.commit()
    r = rows(admin)["k3s"]
    assert (r["k8s"], r["nkp"], r["st"], r["nodes"]) == ("1.33.1", "", ["off", "Not read"], [0, 0, 0])
    assert one(admin, "k3s")["pools"][0]["n"] == 0


# ---------- who sees what

def test_a_team_sees_its_clusters_and_the_namespaces_it_owns(admin, carol, lab):
    i = rows(admin)["nkp-prod"]["id"]
    assert carol.get("/api/kubernetes").status_code == 403 and carol.get("/api/kubernetes/one", params={"ref": i}).status_code == 403  # the menu starts hidden
    give(admin)
    assert carol.get("/api/kubernetes").json()["rows"] == [] and carol.get("/api/kubernetes/one", params={"ref": i}).status_code == 404
    assert admin.put(f"/api/components/{i}", json={"name": "nkp-prod", "kind": "Kubernetes", "team": lab.shop}).status_code == 200
    assert admin.put("/api/map/k8s/team", json={"id": lab.sid["nkp-prod"], "ns": "shop", "team": lab.shop}).status_code == 200
    d = carol.get("/api/kubernetes").json()
    assert [r["name"] for r in d["rows"]] == ["nkp-prod"] and not d["full"] and d["yaml"] == "" and d["rows"][0]["on"] == ["cluster-a"]
    x = one(carol, "nkp-prod")
    assert [n["name"] for n in x["spaces"]] == ["shop"] and x["bossRef"] == "" and x["list"][0]["vm"] == "" and x["list"][0]["on"] == "cluster-a"  # the page of a VM is for its owner and the admins
    assert carol.post("/api/kubernetes/read", json={}).status_code == 403 and carol.post("/api/kubernetes/add", json={"ref": "x"}).status_code == 403


def give(admin):
    """The menu Kubernetes to the users."""
    assert admin.put("/api/menus", json={"lines": {f"{DIR}|users": {"kubernetes": "sees"}}}).status_code == 200


# ---------- each minute

def test_a_node_that_stops_answering_shows_within_the_minute(admin, lab):
    assert minute() == 2
    n = lab.items("nkp-prod", "/api/v1/nodes")
    n[4]["status"]["conditions"][0] |= {"status": "Unknown", "lastTransitionTime": "2026-12-23T09:12:00Z", "message": "Kubelet stopped posting node status."}
    n[5]["spec"]["unschedulable"] = True
    lab.calls.clear()
    assert minute(2) == 2
    assert [p for c, p in lab.calls if c == "nkp-prod"] == ["/api/v1/nodes", "/apis/metrics.k8s.io/v1beta1/nodes", "/api/v1/nodes/nkp-prod-general-2"]
    assert len([1 for c, p in lab.calls if c == "nkp-mgmt"]) == 6
    x = one(admin, "nkp-prod")
    assert x["st"] == ["bad", "1 node not ready"] and x["since"] == "2026-12-23T09:12:00Z" and x["nodes"] == [9, 8, 3]
    assert [t["t"] for t in x["todo"]] == ["1 node not ready", "1 node closed to new pods", "2.19.0 is available"] and "Kubelet stopped" in x["todo"][0]["more"]
    lab.calls.clear()
    minute(3)
    assert "/api/v1/nodes/nkp-prod-general-2" not in [p for _c, p in lab.calls]  # it said why already
    n[4]["status"]["conditions"][0]["status"] = "True"
    n[5]["spec"] = {}
    minute(4)
    assert rows(admin)["nkp-prod"]["st"] == ["info", "2.19.0 is available"]


def test_a_node_that_joins_and_one_that_does_not(admin, lab):
    ms = lab.items("nkp-mgmt", "/apis/cluster.x-k8s.io/v1beta1/machines")
    ms.append(fakenkp.machine("nkp-edge", "nkp-edge-md-0-4", "md-0", "", "Provisioning", "Unknown", "Waiting for a node"))
    next(m for m in ms if m["status"].get("nodeRef", {}).get("name") == "nkp-edge-md-0-1")["status"]["conditions"][0] |= {"status": "False", "message": "Node condition Ready is Unknown"}
    minute()
    x = one(admin, "nkp-edge")
    assert [t["t"] for t in x["todo"]] == ["1 node not ready", "1 node on the way", "2.19.0 is available"] and x["nodes"] == [7, 5, 3]
    assert "Node condition Ready is Unknown" in x["todo"][0]["more"] and next(p for p in x["pools"] if p["name"] == "md-0")["ready"] == 2


def test_an_upgrade_that_runs_then_stops(admin, lab):
    plan = {"metadata": {"name": "nkp-prod-2-19", "namespace": "app-owners", "creationTimestamp": "2026-12-23T08:00:00Z"},
            "spec": {"nkpClusterRef": {"name": "nkp-prod"}, "version": "v2.19.0", "kubernetesVersion": "v1.36.2"},
            "status": {"phase": "InProgress", "steps": [{"name": "validating-inputs", "status": "Succeeded"}, {"name": "upgrading-kubernetes", "status": "InProgress", "message": "Draining nkp-prod-general-1"}]}}
    lab.items("nkp-mgmt", "/apis/upgrade.nkp.nutanix.com/v1alpha1/upgradeplans").append(plan)
    minute()
    x = one(admin, "nkp-prod")
    assert x["st"] == ["info", "Upgrading to 2.19.0"] and x["todo"][0]["more"] == "upgrading kubernetes: Draining nkp-prod-general-1" and [s["name"] for s in x["plan"]["steps"]] == ["validating inputs", "upgrading kubernetes"]
    plan["status"]["phase"] = "Failed"
    minute(2)
    assert one(admin, "nkp-prod")["st"] == ["bad", "The upgrade to 2.19.0 stopped"]
    plan["status"]["phase"] = "Succeeded"
    minute(3)
    assert one(admin, "nkp-prod")["st"] == ["info", "2.19.0 is available"]


def test_a_cluster_that_does_not_answer_keeps_what_it_said_last(admin, lab):
    minute()
    lab.down.add("nkp-prod")
    assert minute(2) == 1
    x = one(admin, "nkp-prod")
    first = x["since"]
    assert x["st"] == ["bad", "It does not answer"] and x["nodes"] == [9, 9, 3] and first
    minute(3)
    assert one(admin, "nkp-prod")["since"] == first  # since when, not the last try
    lab.down.clear()
    minute(4)
    assert one(admin, "nkp-prod")["st"][0] == "info" and one(admin, "nkp-prod")["err"] == ""


def test_two_servers_ask_once_and_a_closed_it_factory_asks_nothing(admin, lab, monkeypatch):
    t = now() + dt.timedelta(minutes=1)
    assert nkp.read_live(t) == 2 and nkp.read_live(t) == 0
    monkeypatch.setattr(red, "closed_all", lambda s: True)
    lab.calls.clear()
    assert minute(5) == 0 and lab.calls == []


def test_an_old_account_is_asked_for_its_new_rights(admin, lab, monkeypatch):
    assert admin.get("/api/kubernetes").json()["again"] == []
    for p in ("/apis/cluster.x-k8s.io/v1beta1/machines",):
        del lab.data["nkp-mgmt"][p]
    assert admin.post("/api/kubernetes/read", json={}).json() == {"ok": True, "bad": []}
    d = admin.get("/api/kubernetes").json()
    assert d["again"] == ["nkp-mgmt"] and "upgradeplans" in d["yaml"] and "poddisruptionbudgets" in d["yaml"] and "secrets" not in d["yaml"]
    assert any("Kubernetes read now nkp-mgmt, nkp-prod" in x for x in audit())


def test_read_now_says_what_did_not_answer(admin, lab):
    lab.down.add("nkp-prod")
    bad = admin.post("/api/kubernetes/read", json={"ref": rows(admin)["nkp-prod"]["id"]}).json()["bad"]
    assert len(bad) == 1 and bad[0].startswith("nkp-prod: ")


def test_what_holds_a_node(admin, lab):
    lab.data["nkp-prod"]["/apis/policy/v1/poddisruptionbudgets"] = [
        {"metadata": {"namespace": "shop", "name": "api"}, "status": {"disruptionsAllowed": 0, "expectedPods": 3}},
        {"metadata": {"namespace": "shop", "name": "web"}, "status": {"disruptionsAllowed": 1, "expectedPods": 2}},
        {"metadata": {"namespace": "shop", "name": "empty"}, "status": {"disruptionsAllowed": 0, "expectedPods": 0}}]
    admin.post("/api/kubernetes/read", json={})
    assert one(admin, "nkp-prod")["held"] == [{"ns": "shop", "name": "api", "pods": 3}]


def test_removed_from_security_nothing_stays(admin, lab):
    minute()
    sid = lab.sid["nkp-prod"]
    assert admin.delete(f"/api/security/k8s/{sid}").status_code == 200
    with db.session() as s:
        assert s.get(Setting, f"nkp_live:{sid}") is None and s.get(SecSource, sid) is None
    assert minute(2) == 1
    x = one(admin, "nkp-prod")  # its component stays, and its management cluster still knows it
    assert x["read"] == {"own": False, "man": True} and x["nodes"] == [9, 9, 3]


def test_a_server_that_gives_a_plain_list(admin, lab, monkeypatch):
    monkeypatch.setattr(fakenkp, "table", lambda nodes: {"kind": "NodeList", "items": nodes})
    assert minute() == 2 and rows(admin)["nkp-prod"]["nodes"] == [9, 9, 3]


def test_the_files_of_nkp_have_their_place_in_the_library():
    from itfactory import library
    got = [library.guess(n) for n in ("nkp_v2.19.0_linux_amd64.tar.gz", "nkp-air-gapped-bundle_v2.19.0_linux_amd64.tar.gz", "nkp-rocky-9.8-release-cis-1.36.2-20261130.qcow2")]
    assert [(g["product"], g.get("version") or "", g["kind"]) for g in got] == [("nkp", "2.19.0", "Program"), ("nkp", "2.19.0", "Bundle"), ("nkp", "", "Disk image")]
    assert not library.PRODUCTS["nkp"].get("open")  # an admin says who sees it, as for the other vendor files
