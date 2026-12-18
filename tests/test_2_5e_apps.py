"""2.5e: the applications, from the AppType of the VMs, and the Kubernetes clusters that Security reads, as components.

On the two stand-in Prism Centrals of fakepc.py, and on the cluster nkp-prod of test_2_4d.py."""

import fakepc
import pytest
from fakepc import u
from itfactory import db, k8s, prism
from itfactory.tables import Dependency, Element, Place, Team
from sqlalchemy import select
from test_2_4d import TOKEN, full_cluster, lab_k8s  # noqa: F401
from test_2_4c import Stand

from conftest import audit


def said(action):
    return [x.split(f" {action} ", 1)[1] for x in audit() if f" {action} " in x]


def made(key):
    with db.session() as s:
        names = {e.id: e.name for e in s.scalars(select(Element))}
        teams = {t.id: t.name for t in s.scalars(select(Team))}
        return {e.name: {"id": e.id, "kind": e.kind, "env": e.env, "team": teams.get(e.team, ""), "descr": e.descr, "meta": e.meta or {},
                         "needs": sorted((names[d.needs_id], d.kind) for d in s.scalars(select(Dependency).where(Dependency.element_id == e.id)))}
                for e in s.scalars(select(Element)) if key in ((e.meta or {}).get("src") or {})}


@pytest.fixture
def pcs(admin, monkeypatch):
    """The two Prism Centrals, read once as those set before 2.5a are: nothing is added by themselves."""
    with db.session() as s:
        s.add(Team(name="Payroll", groups=[]))
        s.commit()
    w = fakepc.Prisms().install(monkeypatch)
    return w, fakepc.lab(admin)


def again(ids, *names, **prism_meta):
    """Read some Prism Centrals again, with Add what the readings find on."""
    out = []
    with db.session() as s:
        for n in names:
            e = s.get(Element, ids[n])
            e.meta = {**e.meta, "prism": {**e.meta["prism"], "add": True, "nets": True, **prism_meta}}
            s.flush()
            out += prism.run_one(s, e, "test")
            s.commit()
    return out


# ---------- the applications

def test_an_application_for_each_apptype(admin, pcs):
    w, ids = pcs
    assert made("app") == {}  # the readings that add nothing add no application
    lines = again(ids, "pc-anna")
    a = made("app")
    # Web and CRM; Unclassified and Default say nothing, Old is on no VM
    assert set(a) == {"Web", "CRM"} and "Added: 2 applications by AppType: CRM, Web" in lines
    assert a["Web"]["kind"] == "Application" and a["Web"]["env"] == "Production" and a["Web"]["needs"] == [("anna", "stop")] and a["Web"]["descr"] == "The VMs with the category AppType: Web"
    assert said("Applications added") == ["pc-anna From the category AppType of their VMs: CRM, Web"]
    v = admin.get("/api/components/views").json()["els"][a["Web"]["id"]]
    assert (v["as"], v["a"], v["b"], v["st"]) == ("4 VMs", "No team yet", "From the category AppType: Web", ["info", "Production"]) and [r["name"] for r in v["rows"]][:2] == ["web-01", "web-02"]
    assert admin.delete(f"/api/components/{a['CRM']['id']}").status_code == 200
    again(ids, "pc-anna")
    assert set(made("app")) == {"Web"}  # what an admin deletes is not added again
    for name in ("web-01", "web-02", "web-old-01", "web-old-02"):
        vm = w.pcs[fakepc.P1].named("vms", name)
        vm["categories"] = [c for c in vm["categories"] if c["extId"] != w.pcs[fakepc.P1].cat("AppType: Web")]
        w.pcs[fakepc.P1].put("vms", vm)
    again(ids, "pc-anna")
    v = admin.get("/api/components/views").json()["els"][a["Web"]["id"]]
    assert v["st"] == ["warn", "Gone"] and v["b"] == "No VM has the category AppType: Web any more"


def test_an_application_that_a_person_made_is_that_one(admin, pcs):
    _w, ids = pcs
    with db.session() as s:
        s.add(Element(name="web", kind="Application", descr="By hand"))
        s.add(Element(name="crm", kind="Server"))
        s.commit()
    again(ids, "pc-anna")
    a = made("app")
    assert set(a) == {"CRM (application)"}  # another component has the name; web is the one of the person
    rows = {x["name"]: x for x in admin.get("/api/business").json()["apps"]} if admin.get("/api/business").status_code == 200 else {}
    assert not rows or rows["CRM"]["vms"] == 3  # one line in the Business view, under the name the VMs have
    with db.session() as s:
        web = s.scalar(select(Element).where(Element.name == "web"))
        assert "src" not in (web.meta or {})
        eid = web.id
    v = admin.get("/api/components/views").json()["els"][eid]
    assert v["as"] == "4 VMs" and v["b"] == "From the category AppType: Web"


def test_its_team_is_the_project_of_its_vms(admin, pcs):
    w, ids = pcs
    a = w.pcs[fakepc.P1]
    a.put("cats", {"extId": u("pc-anna AppType: Pay"), "key": "AppType", "value": "Pay", "type": "USER"})
    for name in ("pay-app-01", "pay-db-01"):
        vm = a.named("vms", name)
        vm["categories"].append({"extId": a.cat("AppType: Pay")})
        a.put("vms", vm)
    again(ids, "pc-anna")
    assert made("app")["Pay"]["team"] == "Payroll"


# ---------- what Prism Central says of its nodes

def test_the_state_of_a_cluster_its_nodes_and_its_cvms(admin, pcs):
    w, ids = pcs
    a = w.pcs[fakepc.P1]
    with db.session() as s:
        for i in (1, 2, 3):
            s.add(Element(name=f"anna-{i}", kind="Node", part=ids["anna"], ips=[f"10.68.40.1{i}"]))
            s.add(Element(name=f"anna-{i}-cvm", kind="CVM", part=ids["anna"], ips=[f"10.68.40.2{i}"]))
        s.commit()
    ip = lambda x: {"ipv4": {"value": x, "prefixLength": 32}}  # noqa: E731
    cl = a.named("clusters", "anna")
    cl["config"]["isAvailable"] = True
    a.put("clusters", cl)
    for i, more, cvm in ((1, {"acropolisConnectionState": "CONNECTED", "state": "ACROPOLIS_NORMAL"}, False), (2, {"acropolisConnectionState": "CONNECTED", "state": "ENTERED_MAINTENANCE_MODE"}, True),
                         (3, {"acropolisConnectionState": "DISCONNECTED", "state": "ACROPOLIS_NORMAL"}, False)):
        h = next(x for x in a.db["hosts"].values() if x["hostName"] == f"anna-{i}")
        h["hypervisor"] |= more | {"externalAddress": ip(f"10.68.40.1{i}")}
        h["nodeStatus"] = "NORMAL"
        h["controllerVm"] = {"externalAddress": ip(f"10.68.40.2{i}"), "isInMaintenanceMode": cvm}
    again(ids, "pc-anna")
    with db.session() as s:
        run = {e.name: (e.meta or {}).get("run") for e in s.scalars(select(Element)) if e.name.startswith("anna")}
    assert run["anna-1"] == ["ok", "Running"] and run["anna-2"] == ["warn", "In maintenance"] and run["anna-3"] == ["bad", "Disconnected"]
    assert run["anna-1-cvm"] == ["ok", "In service"] and run["anna-2-cvm"] == ["warn", "In maintenance"] and run["anna-3-cvm"] == ["bad", "Disconnected"]
    assert run["anna"] == ["warn", "2 nodes to look at"]
    cl = a.named("clusters", "anna")
    cl["config"]["isAvailable"] = False
    a.put("clusters", cl)
    again(ids, "pc-anna")
    with db.session() as s:
        assert s.get(Element, ids["anna"]).meta["run"] == ["bad", "Not reachable"]
        assert "run" not in s.get(Element, ids["angharad"]).meta  # Prism Central says nothing of it: nothing is said


# ---------- the Kubernetes clusters

def capi(*rows):
    return [{"metadata": {"name": n, "namespace": "default"}, "spec": {"controlPlaneEndpoint": {"host": h, "port": 6443}}, "status": {"phase": "Provisioned"}} for n, h in rows]


def test_a_kubernetes_cluster_is_a_component(admin, carol, lab_k8s):  # noqa: F811
    k = made("k8s")["nkp-prod"]
    assert k["kind"] == "Kubernetes" and k["needs"] == [("anna", "stop")] and said("Component added") == ["nkp-prod Kubernetes, read in Security"]
    v = admin.get("/api/components/views").json()
    x = v["els"][k["id"]]
    assert k["meta"]["vers"] == [{"product": "Kubernetes", "version": x["as"].rsplit(" · ", 1)[1]}] and k["meta"]["vby"] == {"Kubernetes": "Security"}  # in Versions in use too
    assert x["as"].startswith("Kubernetes cluster · ") and x["b"].endswith("on anna") and x["st"] == ["ok", "Running"] and all(r["as"] == "Node · VM" for r in x["rows"]) and x["rows"]
    ns = {n["name"]: n for n in v["ns"]}
    assert "kube-system" not in ns and ns["shop"]["a"] == "On nkp-prod" and ns["shop"]["b"] == "Part of no application yet" and ns["shop"]["as"].startswith("Namespace · ")
    with db.session() as s:
        s.add(Element(name="Shop", kind="Application"))
        s.commit()
    v = admin.get("/api/components/views").json()
    assert next(n for n in v["ns"] if n["name"] == "shop")["b"] == "Part of Shop"  # by its own name
    assert carol.get("/api/map/apps").json()["ns"] == []
    assert admin.put("/api/map/k8s/team", json={"id": lab_k8s["sid"], "ns": "shop", "team": lab_k8s["shop"]}).status_code == 200
    b = carol.get("/api/map/apps").json()  # her team owns the namespace shop
    assert [n["name"] for n in b["ns"]] == ["shop"] and b["admin"] is False


def test_a_management_cluster_and_those_it_deployed(admin, lab_k8s, monkeypatch):  # noqa: F811
    d = full_cluster()
    d["/apis/cluster.x-k8s.io/v1beta1/clusters"] = capi(("nkp-mgmt", "nkp-mgmt-api.lab.test"), ("nkp-prod", "nkp-prod-api.lab.test"), ("nkp-dev", "10.9.9.9"), ("edge-1", "10.9.9.10"), ("new-1", ""))
    monkeypatch.setattr(k8s, "http", Stand(data=d))
    with db.session() as s:
        s.add(Element(name="nkp-dev", kind="Kubernetes"))
        s.commit()
    assert admin.post("/api/security/k8s", json={"name": "nkp-mgmt", "url": "https://nkp-mgmt-api.lab.test:6443", "ca": "", "token": TOKEN}).status_code == 200
    k = made("k8s")
    v = admin.get("/api/components/views").json()["els"]
    boss = k["nkp-mgmt"]["id"]
    assert v[boss]["as"].startswith("Kubernetes management cluster") and v[k["nkp-prod"]["id"]]["up"] == boss
    assert v[boss]["a"] == "Manages nkp-dev, nkp-prod, edge-1 (not in Security yet) and new-1 (not in Security yet)"  # itself is not one of them
    assert tags("nkp-mgmt") == [] and v[boss]["as"] == "Kubernetes management cluster · 1.31.4"
    f = admin.get("/api/map/focus", params={"ref": f"c:{k['nkp-prod']['id']}"}).json()
    assert [(x["name"], x["why"]) for x in f["over"]] == [("nkp-mgmt", "manages it")]
    # an admin says that nothing manages it: a reading does not put it back
    body = {"name": "nkp-prod", "kind": "Kubernetes", "mgmt": ""}
    assert admin.put(f"/api/components/{k['nkp-prod']['id']}", json=body).status_code == 200
    sid = next(x["id"] for x in admin.get("/api/security/sources").json()["sources"] if x["name"] == "nkp-mgmt")
    assert admin.post(f"/api/security/sources/{sid}/read").status_code == 200
    assert admin.get("/api/components/views").json()["els"][k["nkp-prod"]["id"]]["up"] == ""
    assert admin.put(f"/api/components/{boss}", json={"name": "nkp-mgmt", "kind": "Kubernetes", "mgmt": boss}).status_code == 400


def tags(name):
    with db.session() as s:
        return (s.scalar(select(Element).where(Element.name == name)).meta or {}).get("tags") or []


def test_a_cluster_of_nkp_and_the_namespaces_of_its_platform(admin, carol, lab_k8s, monkeypatch):  # noqa: F811
    """Its Flux says it (kommander-flux, on the management cluster and on each one it manages). The namespaces of the platform are no application."""
    d = full_cluster()
    d["/api/v1/namespaces"] += [{"metadata": {"name": n, "labels": {}}} for n in ("kommander", "kommander-flux", "caren-system", "cert-manager", "default", "web")]
    d["/apis/cluster.x-k8s.io/v1beta1/clusters"] = capi(("nkp-prod", "nkp-prod-api.lab.test"))
    monkeypatch.setattr(k8s, "http", Stand(data=d))
    sid = lab_k8s["sid"]
    assert admin.post(f"/api/security/sources/{sid}/read").status_code == 200
    e = made("k8s")["nkp-prod"]
    v = admin.get("/api/components/views").json()
    assert v["els"][e["id"]]["as"] == "NKP management cluster · 1.31.4" and tags("nkp-prod") == ["Nutanix", "NKP"]
    seen = {n["name"] for n in v["ns"]}
    assert "web" in seen and "shop" in seen and not seen & {"kommander", "kommander-flux", "caren-system", "cert-manager", "default", "kube-system"}
    assert admin.put("/api/map/k8s/team", json={"id": sid, "ns": "cert-manager", "team": lab_k8s["shop"]}).status_code == 200  # one that a team owns is shown
    assert "cert-manager" in {n["name"] for n in admin.get("/api/components/views").json()["ns"]}


def test_a_database_added_by_hand(admin):
    pg = {"name": "wiki", "kind": "PostgreSQL", "vers": [{"product": "PostgreSQL", "version": "16.4"}]}
    srv = admin.post("/api/components", json={"name": "wiki-01", "kind": "Server"}).json()["id"]
    wiki = admin.post("/api/components", json=pg | {"needs": [{"id": srv, "k": "stop"}]}).json()["id"]
    rac = admin.post("/api/components", json={"name": "erp", "kind": "Oracle RAC", "vers": [{"product": "Oracle Database", "version": "19.22"}]}).json()["id"]
    v = admin.get("/api/components/views").json()["els"]
    assert (v[wiki]["as"], v[wiki]["a"], v[wiki]["b"]) == ("PostgreSQL 16", "Not deployed by NDB", "Added by hand, on wiki-01")
    assert (v[rac]["as"], v[rac]["b"]) == ("Oracle 19c, RAC", "Added by hand")
    assert admin.post("/api/components", json={"name": "Wiki app", "kind": "Application", "needs": [{"id": wiki, "k": "stop"}]}).status_code == 200
    assert admin.get("/api/components/views").json()["els"][wiki]["b"] == "Used by Wiki app"


def test_one_that_an_admin_made_is_that_one(admin, monkeypatch):
    monkeypatch.setattr(k8s, "http", Stand(data=full_cluster()))
    with db.session() as s:
        s.add(Element(name="prod cluster", kind="Kubernetes", fqdns=["nkp-prod-api.lab.test"]))
        s.commit()
    assert admin.post("/api/security/k8s", json={"name": "nkp-prod", "url": "https://nkp-prod-api.lab.test:6443", "ca": "", "token": TOKEN}).status_code == 200
    assert made("k8s") == {}
    with db.session() as s:
        e = s.scalar(select(Element).where(Element.kind == "Kubernetes"))
        sid = e.meta["k8s"]
        assert e.name == "prod cluster" and sid
    assert admin.delete(f"/api/security/k8s/{sid}").status_code == 200
    with db.session() as s:
        assert "k8s" not in s.scalar(select(Element).where(Element.kind == "Kubernetes")).meta
        assert s.scalar(select(Place.id)) is None
