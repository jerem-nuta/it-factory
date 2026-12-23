"""2.7b: what IT Factory writes in NKP: the nodes of a pool, a new pool, an upgrade, a new cluster; the rights, the approval, what is followed."""

import datetime as dt
import json

import fakeimages
import fakenkp
import pytest
from conftest import DIR, audit
from fakenkp import LAB
from fakewrite import WRITER, NkpWrites
from test_2_7b_images import form, keep, reg  # noqa: F401  the registry, played in memory

from itfactory import crypto, db, k8s, libimages, menus, nkp, nkpmake, prism, registry
from itfactory.core import put_setting
from itfactory.tables import Account, AccountPassword, Element, IpAddress, KubeChange, SecSource, Subnet, new_id, now

IMG = "nkp-rocky-9.8-release-cis-1.36.2.qcow2"


def read(b, name):
    from fakenkp import TOKEN
    r = b.post("/api/security/k8s", json={"name": name, "url": f"https://{LAB[name][3]}:6443", "ca": "", "token": TOKEN})
    assert r.status_code == 200, r.text
    return next(x["id"] for x in r.json()["sources"] if x["name"] == name)


@pytest.fixture
def lab(admin, monkeypatch):
    fake = NkpWrites()
    monkeypatch.setattr(k8s, "http", fake)
    monkeypatch.setattr(nkpmake, "INLINE", True)
    monkeypatch.setattr(nkpmake, "_res", {})
    monkeypatch.setattr(libimages, "where", lambda s, i: {"clusters": [], "images": [{"name": IMG, "iso": False}, {"name": "old.qcow2", "iso": False}, {"name": "x.iso", "iso": True}]})
    with db.session() as s:
        pc = Element(name="pc-a", kind="Prism Central", fqdns=["pc-a.lab.example"], meta={"prism": {"url": "https://pc-a.lab.example:9440"}, "vers": [{"product": "Prism Central", "version": "pc.7.6.0.10"}]})
        s.add(pc)
        s.flush()
        fake.pc = pc.id
        for pe in ("cluster-a", "cluster-b"):
            e = Element(name=pe, kind="AHV cluster", meta={"pc": pc.id, "ext": f"ext-{pe}", "cap": {"mem": 2048 * 1024**3, "memUsed": 1000 * 1024**3, "nodes": 4}})
            s.add(e)
            s.flush()
            put_setting(s, prism.vms_key(e), {"at": "x", "vms": [{"n": n, "id": n, "p": "ON", "cpu": 8, "mem": 0, "ips": [ip], "o": "", "pj": v[5], "cats": [], "d": []}
                                                                 for name, v in LAB.items() if v[9] == pe for n, _p, ip in fakenkp.names(name)]})
        a = Account(id=new_id(), name="svc-nkp", pw_mode="one")
        s.add_all([a, Subnet(id="n" * 16, name="Kubernetes nodes", cidr="198.51.100.0/24", lo=3325256704, hi=3325256959, vlan="40", aliases=[{"name": "k8s-nodes", "clname": "cluster-a", "cl": ""}],
                             ranges=[{"type": "ipam", "from": "198.51.100.10", "to": "198.51.100.120", "el": ""}]),
                   Subnet(id="v" * 16, name="Kubernetes VIP", cidr="192.0.2.0/24", lo=3221225984, hi=3221226239)])
        s.flush()
        s.add(AccountPassword(account_id=a.id, env="", secret=crypto.box().seal("pc-secret-pw", f"account password:{a.id}:")))
        fake.acc = a.id
        s.commit()
    fake.sid = {n: read(admin, n) for n in ("nkp-mgmt", "nkp-prod")}
    r = admin.put(f"/api/admin/kubernetes/{fake.sid['nkp-mgmt']}/writer", json={"token": WRITER})
    assert r.status_code == 200, r.text
    return fake


def ref(b, name):
    return next(r["id"] for r in b.get("/api/kubernetes").json()["rows"] if r["name"] == name)


def look(b, kind, **f):
    return b.post("/api/kubernetes/look", json={"kind": kind, "form": f})


def ask(b, kind, why="", **f):
    return b.post("/api/kubernetes/changes", json={"kind": kind, "form": f, "why": why})


def one(b, i):
    r = b.get(f"/api/kubernetes/changes/{i}")
    assert r.status_code == 200, r.text
    return r.json()


def minute(n=2):
    t = now() + dt.timedelta(minutes=n)
    nkp.read_live(t)
    nkpmake.tick(t)


def bad(v):
    return {x["t"]: x["more"] for x in v["lines"] if x["lv"] == "bad"}


# ---------- the nodes of a pool

def test_more_nodes(admin, lab):
    r = ref(admin, "nkp-prod")
    v = look(admin, "nodes", ref=r, pool="general", n=6).json()
    assert v["ok"] and v["title"] == "nkp-prod: pool general to 6 nodes" and lab.wrote == [] and len(lab.dry) == 1
    assert [(x["lv"], x["t"], x["more"]) for x in v["lines"]] == [
        ("ok", "nkp-mgmt says yes", "The change was tried there without writing it (dry run)"), ("ok", "Room on cluster-a", "2 nodes take 16 vCPU and 64 GB; 472 GB of memory stay free with one host lost"),
        ("ok", "Addresses", "85 free in Kubernetes nodes, VLAN 40"), ("ok", "Same project", "The new nodes go in k8s-prod, like the others")]
    assert v["steps"][0]["t"] == "nkp-mgmt: the pool general of nkp-prod goes from 4 to 6 nodes" and v["steps"][1]["t"] == "NKP makes 2 VMs" and v["undo"] == "To go back: 4 nodes again."
    i = ask(admin, "nodes", ref=r, pool="general", n=6).json()["id"]
    ((_m, path, ops),) = lab.wrote
    assert path.endswith("/namespaces/app-owners/nkpclusters/nkp-prod") and [o["op"] for o in ops] == ["test", "test", "replace"]
    assert [(m["name"], m.get("replicas")) for m in lab.topo("nkp-prod")["workers"]["machineDeployments"]] == [("general", 6), ("batch", None)]
    x = one(admin, i)
    assert x["num"] == "K8S-0001" and x["st"] == "running" and [s["st"] for s in x["steps"]] == ["ok", "run", ""]
    assert "runs or waits already" in ask(admin, "nodes", ref=r, pool="general", n=7).json()["error"]
    minute()
    assert one(admin, i)["steps"][1]["say"] == "4 of 4 ready" and one(admin, i)["st"] == "running"
    ms = lab.items("nkp-mgmt", "/apis/cluster.x-k8s.io/v1beta1/machines")
    ms += [fakenkp.machine("nkp-prod", f"nkp-prod-general-{k}", "general", f"198.51.100.{40 + k}", *(("Provisioning",) if k == 6 else ())) for k in (5, 6)]
    minute(4)
    assert one(admin, i)["steps"][1]["say"] == "5 of 6 ready"
    ms[-1] = fakenkp.machine("nkp-prod", "nkp-prod-general-6", "general", "198.51.100.46")
    minute(6)
    x = one(admin, i)
    assert x["st"] == "done" and [s["st"] for s in x["steps"]] == ["ok"] * 3 and any("Kubernetes change done" in a for a in audit())


def test_what_nkp_refuses_stops_it(admin, lab):
    lab.says = "replicas: above the limit of the autoscaler"
    r = ref(admin, "nkp-prod")
    v = look(admin, "nodes", ref=r, pool="general", n=6).json()
    assert not v["ok"] and bad(v) == {"nkp-mgmt says no": "NKP refuses: replicas: above the limit of the autoscaler"}
    assert ask(admin, "nodes", ref=r, pool="general", n=6).status_code == 409 and lab.wrote == []


def test_somebody_changed_it_meanwhile(admin, lab, monkeypatch):
    r = ref(admin, "nkp-prod")
    was, n = nkpmake.patch, []

    def patch(api, path, ops, dry):
        n.append(dry)
        if len(n) == 3:  # after both dry runs, before the write
            lab.topo("nkp-prod")["workers"]["machineDeployments"][0]["replicas"] = 9
        return was(api, path, ops, dry)
    monkeypatch.setattr(nkpmake, "patch", patch)
    i = ask(admin, "nodes", ref=r, pool="general", n=6).json()["id"]
    x = one(admin, i)
    assert x["st"] == "failed" and "test failed" in x["steps"][0]["say"] and lab.topo("nkp-prod")["workers"]["machineDeployments"][0]["replicas"] == 9


def test_the_autoscaler_and_back(admin, lab):
    r = ref(admin, "nkp-prod")
    i = ask(admin, "nodes", ref=r, pool="general", auto=True, min=3, max=8).json()["id"]
    md = lab.topo("nkp-prod")["workers"]["machineDeployments"][0]
    assert "replicas" not in md and md["metadata"]["annotations"] == {nkp.MIN: "3", nkp.MAX: "8"}
    minute()
    assert one(admin, i)["st"] == "done"
    ask(admin, "nodes", ref=r, pool="batch", n=2)
    md = lab.topo("nkp-prod")["workers"]["machineDeployments"][1]
    assert md["replicas"] == 2 and md["metadata"]["annotations"] == {}
    assert look(admin, "nodes", ref=r, pool="general", auto=True, min=9, max=8).status_code == 400


def test_the_control_plane(admin, lab):
    r = ref(admin, "nkp-staging")
    assert look(admin, "nodes", ref=r, pool="", n=2).status_code == 400 and look(admin, "nodes", ref=r, pool="", auto=True).status_code == 400
    assert look(admin, "nodes", ref=r, pool="", n=1).status_code == 409  # it has 1 already
    assert ask(admin, "nodes", ref=r, pool="", n=3).status_code == 200 and lab.topo("nkp-staging")["controlPlane"]["replicas"] == 3


def test_fewer_nodes_look_at_the_pods_that_cannot_stop(admin, lab):
    lab.data["nkp-prod"]["/apis/policy/v1/poddisruptionbudgets"] = [{"metadata": {"namespace": "shop", "name": "orders-db"}, "status": {"disruptionsAllowed": 0, "expectedPods": 1}}]
    admin.post("/api/kubernetes/read", json={"ref": ""})
    r = ref(admin, "nkp-prod")
    assert bad(look(admin, "nodes", ref=r, pool="general", n=2).json()) == {"Pods that cannot stop": "orders-db in shop: the node under them would wait for ever"}
    v = look(admin, "upgrade", ref=r, image=IMG).json()
    assert not v["ok"] and list(bad(v)) == ["orders-db, in shop, cannot stop"]


def test_no_room(admin, lab):
    with db.session() as s:
        e = s.query(Element).filter_by(name="cluster-a").one()
        e.meta = e.meta | {"cap": {"mem": 1100 * 1024**3, "memUsed": 1000 * 1024**3, "nodes": 4}}
        s.commit()
    v = look(admin, "nodes", ref=ref(admin, "nkp-prod"), pool="general", n=8).json()
    assert bad(v) == {"Room on cluster-a": "4 nodes take 32 vCPU and 128 GB; 28 GB of memory are missing"}


# ---------- a new pool

def test_a_new_pool(admin, lab):
    r = ref(admin, "nkp-prod")
    i = ask(admin, "pool", ref=r, name="gpu", like="batch", n=2, cpu=8, mem=48, disk=100, only="workload=gpu").json()["id"]
    md = lab.topo("nkp-prod")["workers"]["machineDeployments"][2]
    w = md["variables"]["overrides"][0]["value"]
    assert (md["name"], md["replicas"], md["class"], md["metadata"]["annotations"]) == ("gpu", 2, "default-worker", {}) and w["taints"] == [{"key": "workload", "value": "gpu", "effect": "NoSchedule"}]
    d = w["nutanix"]["machineDetails"]
    assert (d["vcpuSockets"], d["memorySize"], d["systemDiskSize"], d["project"]["name"], d["image"]["name"]) == (8, "48Gi", "100Gi", "k8s-prod", "nkp-rocky-9.8-1.35.0")
    assert lab.topo("nkp-prod")["workers"]["machineDeployments"][1]["variables"]["overrides"][0]["value"]["nutanix"]["machineDetails"]["memorySize"] == "64Gi"  # the one copied is not touched
    assert one(admin, i)["st"] == "running"
    assert look(admin, "pool", ref=r, name="GPU!", like="batch", n=2, cpu=8, mem=48, disk=100).status_code == 400
    assert look(admin, "pool", ref=r, name="gpu", like="batch", n=2, cpu=8, mem=48, disk=100).status_code == 409


# ---------- an upgrade

def test_an_upgrade(admin, lab):
    r = ref(admin, "nkp-prod")
    ch = admin.get("/api/kubernetes/choices", params={"kind": "upgrade", "ref": r}).json()
    assert ch == {"to": "2.19.0", "k8s": "1.36.2", "images": [IMG, "old.qcow2"], "why": ""}
    v = look(admin, "upgrade", ref=r, image=IMG).json()
    assert v["ok"], v["lines"]
    assert {x["t"]: x["lv"] for x in v["lines"]}["Prism Central 7.6"] == "ok" and v["undo"] == "An upgrade that has started cannot go back to 2.18.0."
    assert bad(look(admin, "upgrade", ref=r, image="gone.qcow2").json()) == {"Image of the nodes": "gone.qcow2 is not in pc-a"}
    i = ask(admin, "upgrade", ref=r, image=IMG).json()["id"]
    ((_m, path, plan),) = lab.wrote
    assert path == "/apis/upgrade.nkp.nutanix.com/v1alpha1/namespaces/app-owners/upgradeplans" and plan["metadata"]["name"] == "nkp-prod-v1.36.2-v2.19.0"
    assert plan["spec"] == {"nkpClusterRef": {"name": "nkp-prod", "namespace": "app-owners"}, "version": "v2.19.0", "kubernetesVersion": "v1.36.2", "controlPlaneImage": IMG, "workerImages": {"general": IMG, "batch": IMG}}
    plan["status"] = {"phase": "UpgradingPlatformApplications", "steps": [{"name": "validating-inputs", "state": "Completed"}, {"name": "upgrading-platform-applications", "state": "Running"}]}
    minute()
    x = one(admin, i)
    assert [s["st"] for s in x["steps"]] == ["ok", "run", "", "", ""] and "upgrading platform applications" in x["steps"][1]["say"]
    plan["status"] = {"phase": "UpgradingKubernetes", "steps": [{"name": "upgrading-kubernetes", "state": "Running"}]}
    ms = lab.machines("nkp-prod")
    for m in [m for m in ms if "cluster.x-k8s.io/control-plane" in m["metadata"]["labels"]]:
        m["spec"]["version"] = "v1.36.2"
    minute(4)
    assert [s["st"] for s in one(admin, i)["steps"]] == ["ok", "ok", "ok", "run", ""] and "3 of 9 nodes on the new version" in one(admin, i)["steps"][3]["say"]
    plan["status"]["phase"] = "Upgraded"
    minute(6)
    assert one(admin, i)["st"] == "done"


def test_an_upgrade_that_stops(admin, lab):
    i = ask(admin, "upgrade", ref=ref(admin, "nkp-prod"), image=IMG).json()["id"]
    lab.wrote[0][2]["status"] = {"phase": "Failed", "steps": [{"name": "upgrading-kubernetes", "state": "Failed", "message": "a machine does not drain"}]}
    minute()
    x = one(admin, i)
    assert x["st"] == "failed" and "a machine does not drain" in json.dumps(x["steps"])


def test_what_cannot_be_upgraded(admin, lab):
    assert "not upgraded from here" in look(admin, "upgrade", ref=ref(admin, "nkp-mgmt"), image=IMG).json()["error"]
    assert "nothing to upgrade to" in look(admin, "upgrade", ref=ref(admin, "nkp-staging"), image=IMG).json()["error"]


def test_at_a_time_that_is_chosen(admin, lab, monkeypatch):
    r = ref(admin, "nkp-prod")
    at = now() + dt.timedelta(hours=2)
    i = ask(admin, "upgrade", ref=r, image=IMG, when=at.isoformat()).json()["id"]
    assert one(admin, i)["st"] == "planned" and lab.wrote == []
    minute()
    assert lab.wrote == []
    # an update of IT Factory that waits holds it, and refuses a new one (21:19): a restart would cut the writing
    with monkeypatch.context() as m:
        m.setattr(nkpmake.tasks, "update_on", lambda s: type("X", (), {"state": "queued"})())
        nkpmake.tick(at + dt.timedelta(minutes=1))
        assert one(admin, i)["st"] == "planned" and lab.wrote == []
        r = ask(admin, "nodes", ref=ref(admin, "nkp-staging"), pool="md-0", n=5)
        assert r.status_code == 409 and "about to be updated" in r.json()["error"]
    nkpmake.tick(at + dt.timedelta(minutes=1))
    assert one(admin, i)["st"] == "running" and len(lab.wrote) == 1
    assert ask(admin, "upgrade", ref=ref(admin, "nkp-edge"), image=IMG, when="2020-01-01T00:00:00Z").status_code == 400


# ---------- nothing is written before 2.19

def test_an_older_management_cluster_is_only_read(admin, lab):
    lab.topo("nkp-mgmt")["class"] = "nkp-nutanix-v2.18.0"
    for x in lab.items("nkp-mgmt", "/apis/cluster.x-k8s.io/v1beta1/clusters"):
        if x["metadata"]["name"] == "nkp-mgmt":
            x["spec"]["topology"]["class"] = "nkp-nutanix-v2.18.0"
    minute()
    r = ref(admin, "nkp-prod")
    assert "writes from 2.19" in look(admin, "nodes", ref=r, pool="general", n=6).json()["error"]
    can = admin.get("/api/kubernetes/one", params={"ref": r}).json()["can"]
    assert can == {"nodes": False, "upgrade": False, "why": "Reading only: IT Factory writes from NKP 2.19."}


# ---------- the account that writes

def test_the_account_that_writes(admin, user, lab):
    at = f"/api/admin/kubernetes/{lab.sid['nkp-mgmt']}/writer"
    lab.too_much = True
    r = admin.put(at, json={"token": WRITER})
    assert r.status_code == 409 and "It may get secrets: that is too much." in r.json()["error"]
    lab.too_much, lab.lacks = False, {"upgradeplans"}
    assert "It may not create upgradeplans." in admin.put(at, json={"token": WRITER}).json()["error"]
    lab.lacks = set()
    v = admin.get("/api/admin/kubernetes").json()
    assert WRITER not in json.dumps(v) and v["bosses"][0]["writer"].endswith("itfactory-writer") and v["bosses"][0]["clusters"] == ["nkp-edge", "nkp-mgmt", "nkp-prod", "nkp-staging"]
    assert "delete" not in v["yaml"] and "resources: [secrets, configmaps]\n  verbs: [create]" in v["yaml"]
    assert user.get("/api/admin/kubernetes").status_code == 403 and user.put(at, json={"token": ""}).status_code == 403
    admin.put(at, json={"token": ""})
    assert "no account that writes" in look(admin, "nodes", ref=ref(admin, "nkp-prod"), pool="general", n=6).json()["error"]


# ---------- the rights and the approval

def rights(b, lab, rows, **approve):
    r = b.put("/api/admin/kubernetes", json={"rows": {lab.sid["nkp-mgmt"]: rows}, "approve": approve})
    return r


def sees_menu():
    with db.session() as s:
        put_setting(s, menus.KEY, {"groups": {f"{DIR}|users": {"kubernetes": "sees"}, f"{DIR}|network": {"kubernetes": "sees"}}, "asks": []})
        s.commit()


def test_the_rights_of_a_group(admin, user, carol, lab):
    sees_menu()
    assert carol.get("/api/kubernetes").json()["rows"] == []
    assert rights(admin, lab, [{"group": "Network", "cluster": "nkp-prod", "may": ["nodes"]}]).status_code == 200
    rows = carol.get("/api/kubernetes").json()["rows"]
    assert [r["name"] for r in rows] == ["nkp-prod"] and user.get("/api/kubernetes").json()["rows"] == []
    r = rows[0]["id"]
    can = carol.get("/api/kubernetes/one", params={"ref": r}).json()["can"]
    assert can == {"nodes": True, "upgrade": False, "why": ""}
    assert look(carol, "nodes", ref=r, pool="general", n=6).json()["ok"]
    assert look(carol, "upgrade", ref=r, image=IMG).status_code == 403 and look(user, "nodes", ref=r, pool="general", n=6).status_code == 404
    assert look(carol, "nodes", ref=ref(admin, "nkp-staging"), pool="md-0", n=5).status_code == 404
    i = ask(carol, "nodes", ref=r, pool="general", n=6).json()["id"]
    assert one(carol, i)["st"] == "running" and user.get(f"/api/kubernetes/changes/{i}").status_code == 404
    assert carol.get("/api/kubernetes/choices", params={"kind": "cluster"}).status_code == 403
    assert look(carol, "first").status_code in (400, 403)


def test_another_person_approves(admin, carol, user, lab):
    from conftest import _as
    sees_menu()
    with db.session() as s:
        s.query(Element).filter_by(name="nkp-prod").one().env = "Production"
        s.commit()
    r = rights(admin, lab, [{"group": "Network", "cluster": "", "may": ["nodes"]}], Production=True)
    assert r.status_code == 409 and "Nobody else could approve" in r.json()["error"]
    adam = _as("adam")
    assert rights(admin, lab, [{"group": "Network", "cluster": "", "may": ["nodes", "approve"]}], Production=True).status_code == 200
    r = ref(carol, "nkp-prod")
    assert look(carol, "nodes", ref=r, pool="general", n=6).json()["gate"]
    assert ask(carol, "nodes", ref=r, pool="general", n=6).status_code == 400  # say why
    i = ask(carol, "nodes", "The CPU is above 80 %", ref=r, pool="general", n=6).json()["id"]
    assert lab.wrote == [] and one(carol, i)["st"] == "wait"
    act = lambda b, what, **k: b.post(f"/api/kubernetes/changes/{i}/{what}", json=k)
    assert act(carol, "approve").status_code == 403 and act(user, "approve").status_code == 404  # not one's own; not somebody without the right
    assert rights(admin, lab, [], Production=False).status_code == 409  # a change waits
    v = one(adam, i)
    assert v["answer"] and v["why"] == "The CPU is above 80 %"
    assert act(adam, "approve").status_code == 200 and len(lab.wrote) == 1 and one(carol, i)["by"] == "Adam Admin"
    j = ask(carol, "nodes", "Another one", ref=ref(carol, "nkp-staging"), pool="md-0", n=4).json()["id"]  # no environment: nobody asks
    assert one(carol, j)["st"] == "running"


def test_a_refusal_writes_nothing(admin, carol, lab):
    from conftest import _as
    adam = _as("adam")
    rights(admin, lab, [], **{"No environment": True})
    i = ask(admin, "nodes", "I want more", ref=ref(admin, "nkp-prod"), pool="general", n=6).json()["id"]
    assert adam.post(f"/api/kubernetes/changes/{i}/refuse", json={}).status_code == 400
    assert adam.post(f"/api/kubernetes/changes/{i}/refuse", json={"reason": "Not this week"}).status_code == 200
    x = one(admin, i)
    assert (x["st"], x["reason"]) == ("refused", "Not this week") and lab.wrote == []
    i = ask(admin, "nodes", "I want more", ref=ref(admin, "nkp-prod"), pool="general", n=6).json()["id"]
    assert admin.post(f"/api/kubernetes/changes/{i}/cancel", json={}).status_code == 200 and one(admin, i)["st"] == "cancelled"
    assert adam.post(f"/api/kubernetes/changes/{i}/approve", json={}).status_code == 409


# ---------- a new cluster

@pytest.fixture
def ready(admin, lab, reg):  # noqa: F811
    form(admin, "/api/library/images/load", file=keep(fakeimages.bundle()), to="own", parts=["apps"])
    assert admin.get("/api/library/images").json()["load"]["st"] == "done"
    lab.reg = reg
    return lab


def new(lab, **more) -> dict:
    return {"boss": lab.sid["nkp-mgmt"], "name": "nkp-shop", "ws": "app-owners", "env": "Staging", "pc": lab.pc, "acc": lab.acc, "pe": "cluster-b", "subnet": "k8s-nodes", "image": IMG, "project": "k8s-stg",
            "ctr": "k8s-stg", "api": "192.0.2.180", "lbFrom": "192.0.2.181", "lbTo": "192.0.2.185", "cp": 3, "cpCpu": 4, "cpMem": 16, "cpDisk": 80, "workers": 3, "wCpu": 8, "wMem": 32, "wDisk": 80,
            "pods": "10.244.0.0/16", "services": "10.96.0.0/12", "from": "own"} | more


def test_what_the_form_offers(admin, ready):
    v = admin.get("/api/kubernetes/choices", params={"kind": "cluster"}).json()
    (b,) = v["bosses"]
    assert (b["name"], b["nkp"], b["ok"], b["writer"], b["ws"]) == ("nkp-mgmt", "2.19.0", True, True, ["app-owners", "default", "platform"])
    k = next(x for x in b["like"] if x["name"] == "nkp-prod")
    assert (k["pe"], k["subnet"], k["project"], k["ctr"], k["cp"], k["cpMem"], k["workers"], k["wMem"], k["wDisk"]) == ("cluster-a", "k8s-nodes", "k8s-prod", "k8s-prod", 3, 16, 4, 32, 120)
    assert v["registry"] == {"on": True, "address": "it-factory.test:5443", "versions": {"2.19.0": True}} and v["programs"] == ["2.19.0"] and [c["name"] for c in v["pcs"][0]["clusters"]] == ["cluster-a", "cluster-b"]


def test_a_new_cluster(admin, ready):
    v = look(admin, "cluster", **new(ready)).json()
    assert v["ok"], v["lines"]
    said = {x["t"]: x["more"] for x in v["lines"]}
    assert said["nkp says yes"].startswith("2 objects") and said["Images of NKP 2.19.0"].startswith("3 images in the registry of IT Factory")
    assert "pc-secret-pw" not in json.dumps(v) and "(hidden)" in v["objects"] and "--cluster-name nkp-shop" in v["cmd"] and "--registry-mirror-password ••••••" in v["cmd"] and "/library" not in v["cmd"]
    assert ready.wrote == [] and [x[1].rsplit("/", 1)[1] for x in ready.dry] == ["secrets", "nkpclusters"]
    i = ask(admin, "cluster", **new(ready)).json()["id"]
    x = one(admin, i)
    assert x["st"] == "running", x
    assert [p for _m, p, _b in ready.wrote] == ["/api/v1/namespaces/app-owners/secrets", "/apis/clusters.nkp.nutanix.com/v1alpha1/namespaces/app-owners/nkpclusters"]
    assert ready.wrote[0][2]["stringData"]["credentials"] == "pc-secret-pw"  # NKP needs it; it is in no page and no table
    with db.session() as s:
        assert "pc-secret-pw" not in json.dumps([s.get(KubeChange, i).form, s.get(KubeChange, i).info, s.get(KubeChange, i).steps])
        assert {(a.ip, a.fn) for a in s.query(IpAddress)} == {("192.0.2.180", "API of nkp-shop"), *((f"192.0.2.18{n}", "Load balancer of nkp-shop") for n in range(1, 6))}
    made = {"metadata": {"name": "nkp-shop", "namespace": "app-owners"}, "spec": {"controlPlaneEndpoint": {"host": "192.0.2.180"}, "topology": fakenkp.topology("nkp-staging")}, "status": {"phase": "Provisioned"}}
    ready.items("nkp-mgmt", "/apis/cluster.x-k8s.io/v1beta1/clusters").append(made)
    minute()
    assert one(admin, i)["steps"][1]["say"] == "0 of 6 nodes ready"
    for n in range(6):
        m = fakenkp.machine("nkp-staging", f"nkp-shop-{n}", "cp" if n < 3 else "md-0", f"198.51.100.{90 + n}")
        m["metadata"]["namespace"], m["spec"]["clusterName"] = "app-owners", "nkp-shop"
        ready.items("nkp-mgmt", "/apis/cluster.x-k8s.io/v1beta1/machines").append(m)
    minute(4)
    assert one(admin, i)["st"] == "done"
    with db.session() as s:
        e = s.query(Element).filter_by(name="nkp-shop").one()
        assert (e.kind, e.env, e.ips) == ("Kubernetes", "Staging", ["192.0.2.180"])


def test_what_stops_a_new_cluster(admin, ready):
    t = lambda **k: look(admin, "cluster", **new(ready, **k))
    assert "192.0.2.120 is taken" not in json.dumps(t().json())
    with db.session() as s:
        s.add(IpAddress(subnet_id="v" * 16, ip="192.0.2.183", fqdn="web.lab.example", owner="alice"))
        s.commit()
    assert bad(t().json()) == {"Its addresses": "192.0.2.183 is taken: web.lab.example"}
    assert "They cross Kubernetes VIP" in bad(t(services="192.0.0.0/16").json())["Pod and service networks"]
    assert "198.51.100.50 is in a range" in bad(t(api="198.51.100.50", lbFrom="198.51.100.200", lbTo="198.51.100.201").json())["Not given to somebody else"]
    assert bad(t(image="none.qcow2", lbFrom="192.0.2.190", lbTo="192.0.2.191").json()) == {"Image of the nodes": "none.qcow2 is not in pc-a"}
    for k in ({"name": "--x"}, {"pe": "--insecure"}, {"cp": 2}, {"api": "x"}, {"lbTo": "192.0.2.100"}, {"wMem": 1}, {"ssh": "rm -rf"}, {"acc": "none"}, {"ws": "../x"}, {"from": "inside"}, {"pods": "10.0.0.1/8"}):
        assert t(**k).status_code == 400, k
    with db.session() as s:
        registry.keep_version(s, "own", "2.19.0", None)
        s.commit()
    assert "load them first" in bad(t(lbFrom="192.0.2.190", lbTo="192.0.2.191").json())["Images of NKP 2.19.0"]


def test_prism_central_refuses_the_account(admin, ready):
    with db.session() as s:
        s.get(AccountPassword, (ready.acc, "")).secret = crypto.box().seal("wrong", f"account password:{ready.acc}:")
        s.commit()
    v = look(admin, "cluster", **new(ready)).json()
    assert bad(v)["The program nkp"] == "nkp says no: Error: Prism Central refused the password ••••••"


def test_a_cluster_that_is_refused_gives_its_addresses_back(admin, ready, monkeypatch):
    was, n = nkpmake.create, []

    def create(api, path, obj, dry):
        n.append(dry)
        return (403, {"message": "admission webhook \"x\" denied the request: no licence"}) if not dry else was(api, path, obj, dry)
    monkeypatch.setattr(nkpmake, "create", create)
    x = one(admin, ask(admin, "cluster", **new(ready)).json()["id"])
    assert x["st"] == "failed" and x["steps"][0]["say"] == "NKP refuses: no licence"
    with db.session() as s:
        assert s.query(IpAddress).count() == 0


def test_a_group_uses_only_the_accounts_it_sees(admin, carol, ready):
    sees_menu()
    rights(admin, ready, [{"group": "Network", "cluster": "", "may": ["new"]}])
    with db.session() as s:
        s.get(Account, ready.acc).restricted = True
        s.commit()
    assert carol.get("/api/kubernetes/choices", params={"kind": "cluster"}).json()["accounts"] == []
    assert look(carol, "cluster", **new(ready)).status_code == 400  # not an account of hers
    assert ready.sid and SecSource
