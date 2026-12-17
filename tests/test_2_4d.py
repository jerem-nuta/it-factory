"""2.4d: Kubernetes inside the Dependency map (Jerem, 17 December 19:05 and 19:25): the nodes of a cluster for admins and the Security
right (the VM and AHV host behind each node, the switch ports, usage, storage, network), its namespaces and the lines between them,
and one namespace with its pods, for the team that owns it. The cluster is the stand-in API server of test_2_4c, with nodes, metrics,
volumes and storage classes, its nodes VMs of an AHV cluster that Prism Central read."""

import copy

import pytest
from conftest import DIR, audit
from test_2_4c import TOKEN, Stand, cluster

from itfactory import db, k8s, prism
from itfactory.core import get_setting, put_setting
from itfactory.tables import Element, Team

GiB = 1024 ** 3
NODES = [("cp-1", "10.68.41.10", "cp", "10.42.0.0/24", "anna-1"), ("worker-1", "10.68.41.11", "", "10.42.3.0/24", "anna-1"),
         ("worker-2", "10.68.41.12", "", "10.42.4.0/24", "anna-2"), ("worker-3", "10.68.41.13", "", "10.42.5.0/24", "anna-3")]


def node(name, ip, role, cidr):
    labels = {"kubernetes.io/hostname": name} | ({"node-role.kubernetes.io/control-plane": ""} if role == "cp" else {})
    return {"metadata": {"name": name, "labels": labels}, "spec": {"podCIDR": cidr},
            "status": {"addresses": [{"type": "InternalIP", "address": ip}, {"type": "Hostname", "address": name}],
                       "conditions": [{"type": "Ready", "status": "True"}, {"type": "MemoryPressure", "status": "False"}],
                       "allocatable": {"cpu": "8", "memory": "32Gi", "pods": "110"},
                       "nodeInfo": {"kubeletVersion": "v1.31.4", "osImage": "Ubuntu 22.04.5 LTS", "containerRuntimeVersion": "containerd://1.7.22"}}}


def full_cluster() -> dict:
    """The cluster of 2.4c, its pods placed on nodes with their requests, and what 2.4d reads."""
    d = copy.deepcopy(cluster())
    places = ["worker-1", "worker-2", "worker-3"]
    for i, p in enumerate(d["/api/v1/pods"]):
        p["spec"] = {"nodeName": places[i % 3], "containers": [{"name": "c", "image": f"naboo.lab.test/shop/{p['metadata']['name'].split('-')[0]}:1.0",
                                                                 "resources": {"requests": {"cpu": "250m", "memory": "256Mi"}}}]}
        p["status"]["containerStatuses"] = [{"restartCount": 1 if i == 0 else 0}]
    d["/api/v1/namespaces"][2]["metadata"]["labels"]["team"] = "payments"  # payments: owned by its label
    d["/api/v1/services"][0]["spec"]["selector"] = {"app": "api"}
    d["/api/v1/nodes"] = [node(*n[:4]) for n in NODES]
    d["/apis/metrics.k8s.io/v1beta1/nodes"] = [{"metadata": {"name": "cp-1"}, "usage": {"cpu": "900m", "memory": "6Gi"}},
                                                {"metadata": {"name": "worker-1"}, "usage": {"cpu": "3100m", "memory": "19Gi"}},
                                                {"metadata": {"name": "worker-2"}, "usage": {"cpu": "2900m", "memory": "22Gi"}},
                                                {"metadata": {"name": "worker-3"}, "usage": {"cpu": "6900m", "memory": "29Gi"}}]
    d["/apis/metrics.k8s.io/v1beta1/pods"] = [{"metadata": {"namespace": "shop", "name": "api-5d8f9c7b4-0"},
                                               "containers": [{"name": "c", "usage": {"cpu": "120m", "memory": "210Mi"}}]}]
    d["/apis/storage.k8s.io/v1/storageclasses"] = [
        {"metadata": {"name": "nutanix-volume", "annotations": {"storageclass.kubernetes.io/is-default-class": "true"}}, "provisioner": "csi.nutanix.com", "reclaimPolicy": "Delete"},
        {"metadata": {"name": "nutanix-files"}, "provisioner": "csi.nutanix.com", "reclaimPolicy": "Retain"}]
    d["/apis/storage.k8s.io/v1/csidrivers"] = [{"metadata": {"name": "csi.nutanix.com"}}]
    d["/api/v1/persistentvolumes"] = [{"metadata": {"name": f"pv-{i}"}, "spec": {"storageClassName": "nutanix-volume", "capacity": {"storage": "10Gi"}}} for i in range(2)]
    d["/api/v1/persistentvolumeclaims"] = [{"metadata": {"namespace": "shop", "name": "data-redis-0"}, "spec": {"storageClassName": "nutanix-volume"},
                                            "status": {"phase": "Pending"}}]
    d["/apis/apps/v1/daemonsets"] = [{"metadata": {"namespace": "kube-system", "name": "cilium"},
                                      "spec": {"template": {"spec": {"containers": [{"image": "quay.io/cilium/cilium:v1.16.3@sha256:0a1b"}]}}}}]
    d["/api/v1/pods"].append({"metadata": {"namespace": "kube-system", "name": "cilium-x7k2p", "labels": {"k8s-app": "cilium"},
                                           "ownerReferences": [{"kind": "DaemonSet", "name": "cilium"}]},
                              "spec": {"nodeName": "worker-2", "containers": [{"name": "agent", "image": "quay.io/cilium/cilium:v1.16.3"}]},
                              "status": {"phase": "Running", "podIP": "10.68.41.12"}})  # its agent on worker-2 only
    d["/api/v1/services"] = d["/api/v1/services"] + [
        {"metadata": {"namespace": "shop", "name": "web"}, "spec": {"type": "LoadBalancer", "selector": {"app": "web"}, "clusterIP": "10.96.5.5",
                                                                     "ports": [{"port": 80, "protocol": "TCP"}]},
         "status": {"loadBalancer": {"ingress": [{"ip": "10.68.41.201"}]}}},
        {"metadata": {"namespace": "default", "name": "kubernetes"}, "spec": {"clusterIP": "10.96.0.1", "ports": [{"port": 443}]}}]
    return d


@pytest.fixture
def lab_k8s(admin, monkeypatch):
    """Prism Central pc-1 (Paris · DC1) with the AHV cluster anna: three hosts plugged into tor-a, and the VMs of the cluster's nodes."""
    stand = Stand(data=full_cluster())
    monkeypatch.setattr(k8s, "http", stand)
    with db.session() as s:
        shop = Team(name="Shop", groups=[f"{DIR}|Network"])  # carol is in Network
        pay = Team(name="Payments", groups=[f"{DIR}|Something else"])
        pc = Element(name="pc-1", kind="Prism Central", meta={"region": "Paris · DC1"}, ips=["10.68.40.53"])
        s.add_all([shop, pay, pc])
        s.flush()
        anna = Element(name="anna", kind="AHV cluster", meta={"pc": pc.id})
        tor = Element(name="tor-a", kind="Switch")
        s.add_all([anna, tor])
        s.flush()
        for i in (1, 2, 3):
            s.add(Element(name=f"anna-{i}", kind="Node", part=anna.id,
                          net=[{"name": "vs0", "mode": "active-backup", "nics": [{"nic": "eth2", "sw": tor.id, "port": f"Ethernet1/{8 + i}"}]}]))
        put_setting(s, prism.vms_key(anna), {"at": "x", "vms": [
            {"n": f"nkp-prod-{n}", "id": f"k{i}", "p": "ON", "cpu": 8, "mem": 32 * GiB, "ips": [ip], "o": "", "pj": "", "cats": [], "d": [], "host": host}
            for i, (n, ip, _r, _c, host) in enumerate(NODES)]})
        s.commit()
        ids = {"shop": shop.id, "pay": pay.id, "anna": anna.id}
    assert admin.post("/api/subnets", json={"name": "lab-lb", "cidr": "10.68.41.192/26", "envs": [], "who": "all"}).status_code == 200
    r = admin.post("/api/security/k8s", json={"name": "nkp-prod", "url": "https://nkp-prod-api.lab.test:6443", "ca": "", "token": TOKEN})
    assert r.status_code == 200, r.text
    ids["sid"] = next(x["id"] for x in r.json()["sources"] if x["kind"] == "k8s")
    return ids


def test_the_yaml_and_test_it_say_what_2_4d_reads(admin, lab_k8s):
    y = admin.get("/api/security/sources").json()["k8s"]["yaml"]
    assert "nodes, persistentvolumes, persistentvolumeclaims" in y and "metrics.k8s.io" in y and "storageclasses, csidrivers" in y
    assert "secrets" not in y and "configmaps" not in y and "create" not in y
    t = admin.post("/api/security/k8s/test", json={"url": "https://nkp-prod-api.lab.test:6443", "token": TOKEN}).json()
    assert t["ok"] and t["more"] == {"nodes": True, "pvs": True, "classes": True, "node_metrics": True}


def test_the_nodes_view_for_admins(admin, user, lab_k8s):
    v = admin.get("/api/map/k8s", params={"id": lab_k8s["sid"], "view": "nodes"}).json()
    nodes = {n["name"]: n for n in v["nodes"]}
    assert list(nodes) == ["cp-1", "worker-1", "worker-2", "worker-3"] and nodes["cp-1"]["role"] == "control plane" and nodes["worker-1"]["role"] == "worker"
    w2 = nodes["worker-2"]
    assert w2["vm"]["name"] == "nkp-prod-worker-2" and w2["vm"]["on"] == "anna" and w2["host"]["name"] == "anna-2"
    assert [(p["nic"], p["to"], p["port"]) for p in w2["ports"]] == [("eth2", "tor-a", "Ethernet1/10")]
    assert w2["cpu"]["pct"] == 36 and w2["mem"]["pct"] == 69 and w2["kubelet"] == "1.31.4" and w2["cidrs"] == ["10.42.4.0/24"]
    assert nodes["worker-3"]["needs"] == ["CPU at 86 %", "Memory at 91 %"] and not w2["needs"]
    assert sum(n["pods"][0] for n in v["nodes"]) == 8 and w2["cpu"]["req"] == pytest.approx(0.5)
    assert w2["agent"] == "ready" and nodes["worker-1"]["agent"] == ""  # the Cilium agent: on worker-2 only
    assert [h["name"] for h in v["hosts"]] == ["anna-1", "anna-2", "anna-3"] and next(h for h in v["hosts"] if h["name"] == "anna-1")["nodes"] == ["cp-1", "worker-1"]
    assert v["cni"] == {"name": "Cilium", "version": "1.16.3", "ds": "cilium"} and v["drivers"] == ["csi.nutanix.com"] and v["kube"] == "10.96.0.1"
    vol = next(c for c in v["classes"] if c["name"] == "nutanix-volume")
    assert vol["default"] and vol["volumes"] == 2 and vol["bytes"] == 20 * GiB and vol["pending"] == 1 and v["pending"][0]["name"] == "data-redis-0"
    assert v["lb"] == [{"ns": "shop", "name": "web", "ip": "10.68.41.201", "subnet": {"cidr": "10.68.41.192/26", "name": "lab-lb"}}]
    assert v["needs"] == 2 and [p["name"] for p in v["site"]["path"]] == ["Paris", "Paris · DC1"]
    # users: never the nodes
    assert user.get("/api/map/k8s", params={"id": lab_k8s["sid"], "view": "nodes"}).status_code == 404


def test_the_namespaces_and_the_lines_between_them(admin, lab_k8s):
    v = admin.get("/api/map/k8s", params={"id": lab_k8s["sid"]}).json()
    ns = {b["key"]: b for b in v["namespaces"]}
    assert ns["ns:shop"]["workloads"] == 2 and ns["ns:shop"]["pods"] == 4 and not ns["ns:shop"]["openIn"] and not ns["ns:shop"]["openOut"]
    assert ns["ns:payments"]["openIn"] and ns["ns:payments"]["team"] == "Payments" and ns["ns:kube-system"]["team"] == "the cluster itself"
    lines = {(x["a"], x["b"]): x for x in v["lines"]}
    assert lines[("ns:monitoring", "ns:shop")]["ports"] == ["TCP 9090"] and lines[("ns:monitoring", "ns:shop")]["policies"] == ["allow-prometheus"]
    pol = admin.get(f"/api/security/policies/{lines[('ns:monitoring', 'ns:shop')]['pids'][0]}").json()  # each line opens its policy in Security
    assert pol["name"] == "allow-prometheus"
    # admins give each namespace to a team: what decides it now
    assert ns["ns:payments"]["teamFrom"] == "label" and ns["ns:payments"]["label"] == "payments" and ns["ns:shop"]["teamFrom"] == ""
    assert "teamFrom" not in ns["ns:kube-system"]
    from itfactory.k8sinv import team_word  # a label value has no space: team=app-developers is the team App developers
    assert team_word("App developers") == team_word("app-developers") == team_word("APP_Developers") == "app developers"
    assert lines[("allns", "ns:shop")]["state"] == "wide" and lines[("ns:shop", "ns:kube-system")]["ports"] == ["UDP 53"]
    assert lines[("ns:shop", "net:10.68.40.0/24")]["ports"] == ["TCP 5432"] and lines[("any", "ns:payments")]["state"] == "open"
    assert ("ns:shop", "ns:shop") not in lines  # inside a namespace: when it is opened
    assert any(o["key"] == "net:10.68.40.0/24" for o in v["outside"]) and v["needs"] >= 2


def test_a_team_sees_its_namespaces(admin, carol, lab_k8s):
    sid = lab_k8s["sid"]
    assert carol.get("/api/map/k8s", params={"id": sid}).status_code == 404  # no namespace of hers yet
    assert carol.put("/api/map/k8s/team", json={"id": sid, "ns": "shop", "team": lab_k8s["shop"]}).status_code == 403
    assert admin.put("/api/map/k8s/team", json={"id": sid, "ns": "nope", "team": lab_k8s["shop"]}).status_code == 404
    assert admin.put("/api/map/k8s/team", json={"id": sid, "ns": "shop", "team": lab_k8s["shop"]}).status_code == 200
    assert any("Namespace given to a team nkp-prod / shop" in x for x in audit())
    v = carol.get("/api/map/k8s", params={"id": sid}).json()
    boxes = {b["key"]: b for b in v["namespaces"]}
    assert "ns:shop" in boxes and "ns:payments" not in boxes and "ns:monitoring" not in boxes
    assert any(b["locked"] and b["team"] == "another team" for b in boxes.values())  # monitoring, no team: locked
    assert all("ns:payments" not in (x["a"], x["b"]) for x in v["lines"])
    # her namespace opened: its workloads, pods and Services, the lines between pods, what is left
    p = carol.get("/api/map/k8s", params={"id": sid, "ns": "shop"}).json()
    wl = {w["name"]: w for w in p["workloads"]}
    assert set(wl) == {"api", "web"} and wl["api"]["count"] == 3 and wl["api"]["services"] == ["api · TCP 8080"] and wl["web"]["services"] == ["web · TCP 80"]
    pod0 = next(x for x in wl["api"]["pods"] if x["name"] == "api-5d8f9c7b4-0")
    assert pod0["ip"] == "10.42.0.10" and pod0["node"] == "worker-1" and pod0["restarts"] == 1 and pod0["use"] == [0.12, 210 * 1024 * 1024]
    assert pod0["host"] == "anna-1" and wl["api"]["policies"] == 5 and wl["web"]["policies"] == 1  # default-deny selects web too
    assert all("teamFrom" not in b for b in v["namespaces"])  # a user: no team to give
    keys = {w["key"]: w["name"] for w in p["workloads"]}
    lines = {(x["a"], x["b"]) for x in p["lines"]}
    web, api = next(k_ for k_, n in keys.items() if n == "web"), next(k_ for k_, n in keys.items() if n == "api")
    assert (web, api) in lines and p["rest"]["openIn"] is False and "default-deny" in p["rest"]["in"] and p["rest"]["openOut"] is False
    locked = [e for e in p["ends"] if e.get("locked")]
    assert locked and all(e["kind"] == "Pods" for e in locked)  # prometheus of monitoring: no team of hers
    assert carol.get("/api/map/k8s", params={"id": sid, "ns": "payments"}).status_code == 404
    # in Security too: her team's pods, not the others
    found = [x["name"] for x in carol.get("/api/security/find?q=a").json()["items"]]
    assert "api" in found and "pay" not in found
    # taken back: the label team= decides again, and shop has none
    assert admin.put("/api/map/k8s/team", json={"id": sid, "ns": "shop", "team": ""}).status_code == 200
    assert carol.get("/api/map/k8s", params={"id": sid}).status_code == 404


def test_the_cluster_on_its_site_and_in_go_to(admin, carol, lab_k8s):
    sid = lab_k8s["sid"]
    site = admin.get("/api/map/site", params={"id": "vs:Paris · DC1", "view": "logical"}).json()
    k = site["k8s"]
    assert [(x["name"], x["nodes"], x["on"], x["cni"]) for x in k] == [("nkp-prod", 4, ["anna"], "Cilium")] and k[0]["needs"] == 1
    assert k[0]["refs"] == [f"c:{lab_k8s['anna']}"]  # the line to the AHV cluster its nodes run on
    hits = admin.get("/api/map/find?q=nkp").json()["hits"]
    assert any(h["level"] == "k8s" and h["id"] == sid and h["view"] == "nodes" for h in hits)
    # a user whose team owns a namespace: the site opens, the cluster shows, Go to finds the namespace
    assert carol.get("/api/map/site", params={"id": "vs:Paris · DC1", "view": "logical"}).status_code == 404
    admin.put("/api/map/k8s/team", json={"id": sid, "ns": "shop", "team": lab_k8s["shop"]})
    site = carol.get("/api/map/site", params={"id": "vs:Paris · DC1", "view": "logical"}).json()
    assert [x["name"] for x in site["k8s"]] == ["nkp-prod"] and site["k8s"][0]["full"] is False
    hits = carol.get("/api/map/find?q=shop").json()["hits"]
    assert any(h["level"] == "k8s" and h.get("ns") == "shop" for h in hits) and not any(h.get("ns") == "payments" for h in carol.get("/api/map/find?q=pay").json()["hits"])


def test_removing_the_cluster_forgets_its_inventory(admin, lab_k8s):
    sid = lab_k8s["sid"]
    admin.put("/api/map/k8s/team", json={"id": sid, "ns": "shop", "team": lab_k8s["shop"]})
    with db.session() as s:
        assert get_setting(s, f"k8s:{sid}", None) and get_setting(s, f"k8s_teams:{sid}", None)
    assert admin.delete(f"/api/security/k8s/{sid}").status_code == 200
    with db.session() as s:
        assert not get_setting(s, f"k8s:{sid}") and not get_setting(s, f"k8s_teams:{sid}")
    assert admin.get("/api/map/k8s", params={"id": sid}).status_code == 404


def test_a_cluster_without_metrics_server(admin, lab_k8s, monkeypatch):
    stand = k8s.http
    for path in ("/apis/metrics.k8s.io/v1beta1/nodes", "/apis/metrics.k8s.io/v1beta1/pods"):
        stand.data.pop(path)
    with db.session() as s:
        from itfactory.tables import SecSource
        src = s.get(SecSource, lab_k8s["sid"])
        k8s.read(s, src)
        s.commit()
    v = admin.get("/api/map/k8s", params={"id": lab_k8s["sid"], "view": "nodes"}).json()
    assert all(n["cpu"]["used"] is None and n["cpu"]["pct"] is None for n in v["nodes"]) and v["read"]["node_metrics"] is False and v["read"]["nodes"] is True
