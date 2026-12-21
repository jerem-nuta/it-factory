"""2.5e: the Management view and the Application view (Jerem, 18 December 13:50; the sample validated the same day at 21:52).

Each database of NDB, each AppType and each Kubernetes cluster that is read is a component; each type has its view; a cluster opens on its CVMs,
a CVM on its host. The lab of test_2_5d_ndb.py: anna with four VMs, an NDB with four databases and a clone."""

import pytest
from itfactory import apps, db, ndb, prism
from itfactory.core import now, put_setting
from itfactory.tables import Dependency, Element, Team
from sqlalchemy import select
from test_2_5d_ndb import ANSWERS, lab  # noqa: F401

from conftest import audit


def said(action):
    """The lines of Activity with this action, without who did it."""
    return [x.split(f" {action} ", 1)[1] for x in audit() if f" {action} " in x]


def els(names=None):
    with db.session() as s:
        out = {e.name: {"kind": e.kind, "env": e.env, "team": s.get(Team, e.team).name if e.team else "", "src": (e.meta or {}).get("src") or {}, "id": e.id, "descr": e.descr,
                        "needs": sorted((s.get(Element, d.needs_id).name, d.kind) for d in s.scalars(select(Dependency).where(Dependency.element_id == e.id))), "groups": e.groups}
               for e in s.scalars(select(Element))}
    return {k: v for k, v in out.items() if v["src"]} if names is None else {k: out.get(k) for k in names}


def read(b, lab):  # noqa: F811
    r = b.post(f"/api/components/{lab['ndb']}/ndb/read").json()
    assert r["ok"], r
    return r["lines"]


@pytest.fixture
def answers(lab, monkeypatch):  # noqa: F811
    """What NDB answers, to change in a test."""
    mine = {k: [dict(x) for x in v] for k, v in ANSWERS.items()}
    monkeypatch.setattr(ndb, "fetch", lambda c, base, path, auth: (200, mine[next(k for k, p in ndb.PATHS.items() if p.partition("?")[0] == path.partition("?")[0])]))
    return mine


# ---------- what the reading of an NDB adds

def test_each_database_of_ndb_is_a_component(lab, admin):  # noqa: F811
    got = els()
    assert {k: v["kind"] for k, v in got.items()} == {"orders": "PostgreSQL", "HRPRD": "Oracle database", "lostdb": "MariaDB", "nowhere": "MongoDB", "orders-test": "PostgreSQL"}
    assert got["orders"]["descr"] == "PostgreSQL, high availability, deployed by ndb-1" and got["orders-test"]["descr"] == "PostgreSQL, a clone of orders, deployed by ndb-1"
    # on anna, as its DB servers; app-01 is in the project Network and other-01 in none, so it has no team, HRPRD neither (its project is not a team)
    assert got["orders"]["needs"] == [("anna", "stop")] and got["orders"]["team"] == "" and got["lostdb"]["needs"] == [] and got["orders"]["groups"] == []
    assert said("Databases added from NDB") == ["ndb-1 orders, HRPRD, lostdb, nowhere, orders-test"]
    assert read(admin, lab)[-1] == "0 network(s)" and els() == got  # nothing new at the second reading


def test_what_an_admin_deletes_or_writes_stays(lab, admin, answers):  # noqa: F811
    e = els()
    assert admin.delete(f"/api/components/{e['nowhere']['id']}").status_code == 200
    body = {"name": "HR production", "kind": "Oracle database", "env": "Production", "needs": [{"id": lab["anna"], "k": "limit"}]}
    assert admin.put(f"/api/components/{e['HRPRD']['id']}", json=body).status_code == 200
    answers["databases"][0]["name"], answers["databases"][1]["name"] = "orders-2026", "HRPRD2"  # both renamed in NDB
    assert read(admin, lab)[-1] == "0 network(s)"
    e = els()
    assert sorted(e) == ["HR production", "lostdb", "orders-2026", "orders-test"]  # the name an admin gave stays, the deleted one does not come back
    assert e["HR production"]["env"] == "Production" and e["HR production"]["needs"] == [("anna", "limit")]
    assert said("Databases renamed in NDB") == ["ndb-1 orders is orders-2026 now"]


def test_one_that_is_gone_is_said_and_stays(lab, admin, answers):  # noqa: F811
    answers["databases"] = [x for x in answers["databases"] if x["id"] != "db-3"]
    assert read(admin, lab)[-1] == "gone: lostdb" and "lostdb" in els()
    v = admin.get("/api/components/views").json()["els"][els()["lostdb"]["id"]]
    assert v["a"] == "Not in ndb-1 any more" and v["st"] == ["warn", "Gone"]
    assert read(admin, lab)[-1] == "0 network(s)"  # said once
    answers["databases"] = []
    answers["clones"] = None  # a part that NDB does not give says nothing of what is gone


def test_the_name_is_taken(lab, admin, answers):  # noqa: F811
    answers["databases"].append({"id": "db-9", "name": "Anna", "type": "sqlserver_database", "status": "READY", "databaseNodes": [{"dbserverId": "dbs-1"}, {"dbserverId": "dbs-2"}]})
    answers["databases"].append({"id": "db-8", "name": "SALES", "type": "oracle_database", "status": "READY", "databaseNodes": [{"dbserverId": "dbs-1"}, {"dbserverId": "dbs-2"}]})
    assert read(admin, lab)[-1] == "added: 2 databases"
    e = els()
    assert e["Anna (ndb-1)"]["kind"] == "SQL Server" and "Always On" in e["Anna (ndb-1)"]["descr"] and e["SALES"]["kind"] == "Oracle RAC"


def test_its_team_its_environment_and_its_clusters_follow_the_readings(lab, admin, answers):  # noqa: F811
    with db.session() as s:
        vms = prism.get_setting(s, prism.vms_key(lab["anna"]), {})
        for v in vms["vms"]:
            if v["n"] in ("app-01", "other-01"):
                v["pj"], v["cats"] = "Network", ["Environment: Staging"]
        put_setting(s, prism.vms_key(lab["anna"]), {"at": "x", "vms": [v for v in vms["vms"] if v["n"] != "other-01"]})
        put_setting(s, prism.vms_key(lab["vort"]), {"at": "x", "vms": [v for v in vms["vms"] if v["n"] == "other-01"]})
        s.commit()
    answers["dbservers"][2]["nxClusterId"] = None  # dbs-3, other-01: the only VM of that name
    read(admin, lab)
    e = els()["orders"]
    assert (e["team"], e["env"]) == ("Network", "Staging") and e["needs"] == []  # one of the two clusters is enough: a group says it, once
    assert e["groups"] == [{"ids": sorted([lab["anna"], lab["vort"]]), "need": 1, "k": "stop"}]  # it stops when both stop
    f = admin.get("/api/map/focus", params={"ref": f"c:{lab['vort']}"}).json()  # the map of the cluster names it
    assert [(x["name"], x["port"]) for x in f["in"] if x["kind"] == "PostgreSQL"] == [("orders", "needs it, works with limits without")]


def test_a_reading_kept_by_2_5d(lab, admin):  # noqa: F811
    """After the update, before NDB is read again: every page opens with what 2.5d kept, and a reading of the Prism Central adds the databases."""
    new = {"databases": ("ver", "made", "own", "from", "fresh"), "clones": ("ver", "made", "own", "from", "fresh"), "dbservers": ("era", "ver"), "clusters": ("status",)}
    with db.session() as s:
        for e in s.scalars(select(Element)).all():
            if (e.meta or {}).get("src"):
                s.delete(e)
        kept = prism.get_setting(s, ndb.key(lab["ndb"]), {})
        put_setting(s, ndb.key(lab["ndb"]), kept | {k: [{a: b for a, b in x.items() if a not in gone} for x in kept[k]] for k, gone in new.items()})
        put_setting(s, f"adds:{lab['ndb']}", {})
        s.commit()
    v = admin.get("/api/components/views").json()["els"][lab["ndb"]]
    assert v["a"] == "5 databases deployed"
    d = admin.get(f"/api/components/{lab['ndb']}/ndb").json()
    assert len(d["servers"]) == 4 and [x["name"] for x in d["dbs"]] == ["HRPRD", "lostdb", "nowhere", "orders", "orders-test"] and not any(x["id"] for x in d["dbs"])
    assert admin.get("/api/map/focus", params={"ref": f"c:{lab['ndb']}"}).status_code == 200
    assert admin.get("/api/map/apps").json()["dbs"] == []
    with db.session() as s:
        assert apps.from_vms(s, s.scalar(select(Element).where(Element.name == "pc-1")), True, "automatic scan") == ["Added: 2 applications by AppType: Database, Web"]
        s.commit()
    e = {k: x for k, x in els().items() if x["src"].get("ndb")}
    assert sorted(e) == ["HRPRD", "lostdb", "nowhere", "orders", "orders-test"] and e["orders"]["needs"] == [("anna", "stop")]
    assert all(admin.get("/api/map/focus", params={"ref": f"c:{x['id']}"}).status_code == 200 for x in els().values())


def test_an_ndb_set_to_add_nothing(lab, admin, answers):  # noqa: F811
    cfg = admin.state()
    acc = next(e for e in cfg["elements"] if e["id"] == lab["ndb"])["meta"]["ndb"]["acc"]
    answers["databases"].append({"id": "db-9", "name": "ledger", "type": "mysql_database", "databaseNodes": []})
    r = admin.put(f"/api/components/{lab['ndb']}/ndb", json={"url": "https://10.0.0.70", "acc": acc, "on": False, "add": False}).json()
    assert r["lines"][-1] == "0 network(s)" and "ledger" not in els()


def test_a_user_sees_the_databases_of_their_teams(lab, admin, user, carol):  # noqa: F811
    e = els()
    names = lambda b: {x["name"] for x in b.state()["elements"]}  # noqa: E731
    assert not names(user) & set(e) and not names(carol) & set(e) and set(e) <= names(admin)
    with db.session() as s:
        s.get(Element, e["orders"]["id"]).team = lab["team"]
        s.commit()
    assert names(carol) & set(e) == {"orders"} and not names(user) & set(e)
    assert carol.get("/api/map/focus", params={"ref": f"c:{e['HRPRD']['id']}"}).status_code == 404
    b = carol.get("/api/map/apps").json()
    assert [(g["name"], [x["name"] for x in g["rows"]]) for g in b["dbs"]] == [("PostgreSQL", ["orders"])] and "by" not in b["dbs"][0]["rows"][0]
    assert user.get("/api/components/views").status_code == 403


# ---------- the words of the two views

def test_the_words_of_the_two_views(lab, admin):  # noqa: F811
    e, v = els(), admin.get("/api/components/views").json()
    x = v["els"][e["orders"]["id"]]
    assert (x["as"], x["a"], x["by"]["name"], x["b"], x["up"]) == ("PostgreSQL, high availability · 2 servers", "Deployed by", "ndb-1", "Used by nobody yet", "")
    assert [(r["name"], r["as"], r["a"], r["m"], r["st"]) for r in x["rows"]] == [("other-01", "DB server · VM", "On anna", "10.120.0.99", ["grey", "Off"]),
                                                                                  ("app-01", "DB server · VM", "On anna", "10.120.0.12", ["ok", "Running"])]
    assert v["els"][e["orders-test"]["id"]]["as"] == "PostgreSQL · a clone of orders"
    lost = v["els"][e["lostdb"]["id"]]["rows"]
    assert [(r["name"], r["a"], r["m"], r.get("vm")) for r in lost] == [("lost-01", "No VM found", "10.77.0.1", None)]
    x = v["els"][lab["ndb"]]
    assert (x["as"], x["a"], x["b"]) == ("NDB", "5 databases deployed", "Its VMs are not known") and x["st"][:2] == ["ok", "Read"]
    x = v["els"][lab["pc-1"]]
    assert (x["as"], x["a"]) == ("Prism Central", "Manages anna")
    assert v["els"][lab["anna"]]["up"] == lab["pc-1"] and v["els"][lab["vort"]]["up"] == "" and v["els"][lab["anna-1"]]["up"] == lab["anna"]  # a node with no CVM here
    assert v["els"][lab["shop"]]["as"] == "1 VM" and v["els"][lab["shop"]]["b"] == "From the category AppType: Shop"


@pytest.mark.parametrize(("eng", "said", "version"), [
    ("Oracle", "19c", "19.0.0.0"), ("Oracle", "11g", "11.2.0.4.0"), ("Oracle", "21c", "21.3.0.0.0"), ("Oracle", "23ai", "23.9.0.25.07"), ("Oracle", "26ai", "23.26.1.0.0"),
    ("SQL Server", "2022", "16.0.4165.4"), ("SQL Server", "2019", "SQL Server 2019"), ("SQL Server", "", "99.1"), ("PostgreSQL", "18", "18.1"), ("PostgreSQL", "9.6", "9.6.24"),
    ("MySQL", "8.4", "8.4.3"), ("MariaDB", "11.4", "11.4.2-MariaDB"), ("MongoDB", "8.0", "8.0.4"), ("Oracle", "", ""), ("Oracle", "", "not known")])
def test_a_version_as_people_say_it(eng, said, version):
    assert ndb.release(eng, version) == said


def test_the_version_the_day_and_the_clones_of_a_database(lab, admin, answers):  # noqa: F811
    """As the sample answers of Nutanix's Ansible collection have them: properties, dateCreated, eraCreated, metadata.lastRefreshTimestamp."""
    year = now().year
    answers["databases"][0] |= {"properties": [{"name": "db_parameter_profile_id", "value": "a1b2"}, {"name": "version", "value": "18.1"}], "dateCreated": f"{year}-03-04 08:30:00", "eraCreated": True}
    answers["databases"][1] |= {"dateCreated": f"{year - 1}-11-20 16:02:00", "eraCreated": False}  # registered, and its version is the one of its DB server
    answers["dbservers"][1] |= {"properties": [{"name": "application_version", "value": "19.0.0.0"}]}
    answers["clones"][0] |= {"parentDatabaseId": None, "parentTimeMachineId": "tm-1", "metadata": {"lastRefreshTimestamp": f"{year}-12-17 02:00:11"}}
    read(admin, lab)
    e, v = els(), admin.get("/api/components/views").json()["els"]
    words = {k: (v[x["id"]]["as"], v[x["id"]]["a"], v[x["id"]]["b"]) for k, x in e.items()}
    assert words["orders"] == ("PostgreSQL 18, high availability · 2 servers", "Deployed by", "Used by nobody yet")
    assert words["HRPRD"] == ("Oracle 19c · 1 server", "Registered in", "Used by nobody yet")
    assert words["orders-test"] == ("PostgreSQL · a clone of orders", "Deployed by", "Refreshed on 17 December")
    vers = {x["name"]: (x["meta"] or {}).get("vers") for x in admin.state()["elements"]}
    assert vers["orders"] == [{"product": "PostgreSQL", "version": "18.1"}] and vers["HRPRD"] == [{"product": "Oracle Database", "version": "19.0.0.0"}] and not vers["lostdb"]
    why = {k: admin.get("/api/map/focus", params={"ref": f"c:{e[k]['id']}"}).json() for k in ("orders", "HRPRD")}
    assert why["orders"]["over"][0]["why"] == "deployed it on 4 March" and why["HRPRD"]["over"][0]["why"] == "it is registered there"
    d = why["HRPRD"]["app"]["db"]
    assert (d["form"], d["own"], d["made"], d["fresh"]) == ("Oracle 19c", False, f"20 November {year - 1}", "")
    assert [(x["name"], x["engine"]) for x in admin.get(f"/api/components/{lab['ndb']}/ndb").json()["dbs"]][0] == ("HRPRD", "Oracle 19c · 1 server")


def test_a_cluster_opens_on_its_cvms_and_a_cvm_on_its_host(lab, admin):  # noqa: F811
    with db.session() as s:
        cvm = Element(name="anna-1-cvm", kind="CVM", part=lab["anna"], ips=["10.0.0.21"])
        vc = Element(name="vcenter", kind="vCenter")
        s.add_all([cvm, vc])
        s.flush()
        s.add(Dependency(element_id=cvm.id, needs_id=lab["anna-1"], kind="stop"))
        esx = Element(name="angharad", kind="Nutanix ESXi cluster", meta={"pc": lab["pc-1"], "vc": vc.id})
        dmz = Element(name="vsphere-dmz", kind="VMware cluster", meta={"vc": vc.id})
        s.add_all([esx, dmz])
        s.flush()
        s.add_all([Element(name="esx-dmz-1", kind="ESXi host", part=dmz.id, ips=["10.0.0.91"]), Element(name="angharad-1", kind="ESXi host", part=esx.id),
                   Element(name="angharad-1-cvm", kind="CVM", part=esx.id)])
        s.commit()
        ids = {x.name: x.id for x in s.scalars(select(Element))}
    v = admin.get("/api/components/views").json()["els"]
    assert v[ids["anna-1-cvm"]]["up"] == ids["anna"] and v[ids["anna-1"]]["up"] == ids["anna-1-cvm"] and v[ids["anna-1"]]["as"] == "The host it runs on"
    assert v[ids["angharad"]]["up"] == ids["pc-1"] and v[ids["angharad"]]["as"] == "ESXi on Nutanix · 1 node"
    assert v[ids["angharad"]]["a"] == "1 CVM, one on each ESXi host" and v[ids["angharad"]]["b"] == "Its ESXi is managed by vcenter"
    assert v[ids["vsphere-dmz"]]["up"] == ids["vcenter"] and v[ids["vsphere-dmz"]]["a"] == "No CVM: it opens on its 1 host" and v[ids["esx-dmz-1"]]["up"] == ids["vsphere-dmz"]
    assert v[ids["vcenter"]]["a"] == "Manages the ESXi of angharad, and vsphere-dmz" and v[ids["pc-1"]]["a"] == "Manages angharad and anna"


# ---------- the view of a type

def test_an_admin_moves_a_type(lab, admin):  # noqa: F811
    save = lambda **x: admin.put("/api/names/type/items", json=x)  # noqa: E731
    assert "views" not in admin.state()["names"]["type"]
    assert save(orig="Directory", name="Directory", view="application").status_code == 200
    assert admin.state()["names"]["type"]["views"] == {"Directory": "application"}
    assert save(orig="Directory", name="LDAP server").status_code == 200  # renamed: it stays in its view
    assert admin.state()["names"]["type"]["views"] == {"LDAP server": "application"}
    assert save(orig="LDAP server", name="LDAP server", view="management").status_code == 200
    assert save(orig="MySQL", name="MySQL", view="management").status_code == 200
    assert admin.state()["names"]["type"]["views"] == {"MySQL": "management"}
    assert save(orig="MySQL", name="MySQL databases", view="").status_code == 200
    assert save(orig="PostgreSQL", name="Postgres").status_code == 200
    assert admin.state()["names"]["type"]["views"] == {"Postgres": "application"}  # a name of its own is in Management unless it is said
    assert save(orig="", name="Mainframe", view="other").status_code == 400
    assert said("Type moved") == ["Directory to the Application view", "LDAP server to the Management view", "MySQL to the Management view"]


def test_the_new_types_join_a_list_saved_before(admin):
    """A list that New cluster, a switch fabric or an admin saved on 2.5d: NSX Manager and the databases join it once, beside what is there."""
    with db.session() as s:
        put_setting(s, "names.type", {"items": ["Prism Central", "vCenter", "postgresql", "Other"], "map": {"vCenter": "Managers", "Prism Central": "Managers"}, "mains": ["Managers"], "icons": {}})
        s.commit()
    names = lambda: admin.state()["names"]["type"]  # noqa: E731
    t = names()
    assert "had" not in t and t["map"]["NSX Manager"] == "Managers" and t["map"]["Oracle RAC"] == "Databases" and t["mains"] == ["Managers", "Databases"]
    assert "PostgreSQL" not in t["items"] and t["items"].count("MySQL") == 1
    assert t["map"]["Security Central"] == "Managers"  # 2.6c: beside the Prism Central
    assert admin.delete("/api/names/type/items/MongoDB").status_code == 200
    assert admin.put("/api/names/type/items", json={"orig": "MySQL", "name": "MySQL 8", "main": "Databases"}).status_code == 200
    assert not {"MongoDB", "MySQL"} & set(names()["items"]) and "MySQL 8" in names()["items"]  # deleted or renamed: the usual one stays away
    assert admin.put("/api/names/type/mains", json={"orig": "Databases", "name": "Data"}).status_code == 200
    assert names()["map"]["SQL Server"] == "Data" and names()["mains"] == ["Managers", "Data"]


# ---------- how an NDB is built

def vms(lab, rows):  # noqa: F811
    with db.session() as s:
        kept = prism.get_setting(s, prism.vms_key(lab["anna"]), {})
        more = [{"n": name, "id": name, "p": p, "ips": ips, "cats": [], "d": [], "host": "anna-1"} for name, p, *ips in rows]
        put_setting(s, prism.vms_key(lab["anna"]), {"at": "x", "vms": [v for v in kept["vms"] if v["id"].startswith("v")] + more})
        s.commit()


def form(admin, lab):  # noqa: F811
    f = admin.get(f"/api/components/{lab['ndb']}/ndb").json()["form"]
    return f["name"], {r["id"]: [v["n"] for v in r["vms"]] for r in f["roles"]}, [x["id"] for x in f["start"]], f["vip"]


def test_the_form_of_an_ndb_is_found(lab, admin):  # noqa: F811
    assert form(admin, lab) == ("", {}, [], "")
    vms(lab, [("era-server", "ON", "10.0.0.70")])  # the VM that has its address
    assert form(admin, lab)[:3] == ("Multi-cluster", {"server": ["era-server"]}, ["server", "agent"])  # two clusters are registered in this NDB
    vms(lab, [("era-server", "ON", "10.0.0.70"), ("NDBAgent-anna", "ON", "10.0.0.75")])
    assert form(admin, lab)[:2] == ("Multi-cluster", {"server": ["era-server"], "agent": ["NDBAgent-anna"]})
    ha = [("NDB-haproxy-1", "ON", "10.0.0.71"), ("NDB-haproxy-2", "ON", "10.0.0.72"), *((f"NDB-api-{i}", "ON", f"10.0.0.8{i}") for i in (1, 2, 3)),
          *((f"NDB-repo-{i}", "ON" if i < 3 else "OFF", f"10.0.0.9{i}") for i in (1, 2, 3)), ("NDBAgent-anna", "ON", "10.0.0.75")]
    vms(lab, ha)  # no VM has the address of the NDB for itself: HAProxy holds it
    name, roles, start, vip = form(admin, lab)
    assert name == "High availability" and {k: len(v) for k, v in roles.items()} == {"proxy": 2, "api": 3, "repo": 3, "agent": 1} and vip == "10.0.0.70"
    assert start == ["repo", "proxy", "api", "agent"]  # the other way round of the stop in the guide of NDB 2.5
    v = admin.get("/api/components/views").json()["els"][lab["ndb"]]
    assert (v["as"], v["b"], len(v["rows"])) == ("NDB · High availability", "8 VMs, and an agent on anna", 9)
    assert [r["st"][1] for r in v["rows"] if r["name"].startswith("NDB-repo")] == ["Running", "Running", "Off"]


def test_an_admin_says_how_an_ndb_is_built(lab, admin, user):  # noqa: F811
    vms(lab, [("dbmgmt-1", "ON", "10.0.0.91"), ("dbmgmt-2", "ON", "10.0.0.92")])
    ref = lambda name: f"v:{lab['anna']}:{name}"  # noqa: E731
    put = lambda b=admin, **x: b.put(f"/api/components/{lab['ndb']}/ndb/form", json=x)  # noqa: E731
    assert put(user, form="single", vms={"server": [ref("dbmgmt-1")]}).status_code == 403
    assert put(form="single", vms={}).json()["error"] == "Choose at least one VM that is not an agent."
    assert put(form="ha", vms={"api": [ref("dbmgmt-1")], "repo": [ref("dbmgmt-1")]}).json()["error"] == "A VM has one role only."
    assert put(form="ha", vms={"api": [ref("dbmgmt-1")], "repo": [ref("dbmgmt-2")], "server": [ref("v1")]}).status_code == 200
    f = admin.get(f"/api/components/{lab['ndb']}/ndb").json()["form"]
    assert f["by"] == "admin" and f["auto"]["form"] == "" and {r["id"]: [v["n"] for v in r["vms"]] for r in f["roles"]} == {"proxy": [], "api": ["dbmgmt-1"], "repo": ["dbmgmt-2"]}
    read(admin, lab)
    assert admin.get(f"/api/components/{lab['ndb']}/ndb").json()["form"]["by"] == "admin"  # a reading keeps it
    assert put(form="").status_code == 200 and admin.get(f"/api/components/{lab['ndb']}/ndb").json()["form"]["by"] == ""
    assert said("Form of NDB set") == ["ndb-1 High availability: API nodes: dbmgmt-1; Repository: dbmgmt-2", "ndb-1 as IT Factory finds it"]


def test_the_page_of_an_ndb_lists_what_it_deployed(lab, admin, answers):  # noqa: F811
    answers["dbservers"][0]["eraVersion"], answers["dbservers"][1]["eraVersion"] = "2.9", "2.10.1"
    read(admin, lab)
    d = admin.get(f"/api/components/{lab['ndb']}/ndb").json()["dbs"]
    e = els()
    assert [(x["name"], x["engine"], x["servers"], x["on"], x["id"]) for x in d][3] == ("orders", "PostgreSQL, high availability · 2 servers", ["other-01", "app-01"], ["anna"], e["orders"]["id"])
    assert next(x for x in admin.state()["elements"] if x["id"] == lab["ndb"])["meta"]["vers"] == [{"product": "NDB", "version": "2.10.1"}]
    assert next(x["on"] for x in d if x["name"] == "lostdb") == ["EraCluster-B"]  # no VM found: the cluster that NDB names
    admin.delete(f"/api/components/{e['HRPRD']['id']}")
    assert [(x["name"], x["id"], x["servers"]) for x in admin.get(f"/api/components/{lab['ndb']}/ndb").json()["dbs"]][0] == ("HRPRD", "", ["db-01"])


# ---------- the map

def test_focus_in_the_application_view(lab, admin):  # noqa: F811
    e = els()
    admin.put(f"/api/components/{lab['shop']}", json={"name": "shop", "kind": "Application", "needs": [{"id": e["orders"]["id"], "k": "stop"}]})
    f = admin.get("/api/map/focus", params={"ref": f"c:{e['orders']['id']}"}).json()
    a = f["app"]
    assert f["center"]["view"] == "application" and [x["name"] for x in a["on"]] == ["anna"] and a["partsName"] == "DB servers" and [x["name"] for x in a["parts"]] == ["app-01", "other-01"]
    assert [(x["name"], x["why"]) for x in f["over"]] == [("ndb-1", "deployed it"), ("pc-1", "manages anna")]
    assert not {"ndb-1", "pc-1"} & {x.get("name") for x in f["in"] + f["out"]}  # it goes on when they stop: never among what it needs
    assert a["db"]["inside"] == ["shopdb"] and a["db"]["tm"] == "orders_TM" and a["db"]["sla"] == "Gold"
    assert [(x["cpu"], x["mem"] >> 30) for x in a["parts"]] == [(2, 4), (1, 1)]
    # who needs it: shop says it, and the traffic of the last day says web-01 (app-01 and other-01 are its DB servers)
    assert {(x["name"], bool(x.get("flow"))) for x in a["users"]} >= {("shop", False)}
    assert next(x["vms"] for x in a["users"] if x["name"] == "shop") == 1
    f = admin.get("/api/map/focus", params={"ref": f"c:{lab['shop']}"}).json()["app"]
    assert f["partsName"] == "Its VMs" and [x["name"] for x in f["parts"]] == ["app-01"] and [x["name"] for x in f["needs"]] == ["orders"]
    assert "app" not in admin.get("/api/map/focus", params={"ref": f"c:{lab['anna']}"}).json()
    b = admin.get("/api/map/apps").json()
    assert [(g["name"], len(g["rows"])) for g in b["dbs"]] == [("MariaDB", 1), ("MongoDB", 1), ("Oracle", 1), ("PostgreSQL", 2)] and [x["name"] for x in b["apps"]] == ["shop"]
    # Go to: by its own name its component is found once, by any other of its names too; carol, who does not see it, gets the VM
    found = admin.get("/api/map/find", params={"q": "orders"}).json()["hits"]
    assert [(x["kind"], x["name"]) for x in found if x["ref"].startswith("c:")] == [("PostgreSQL", "orders"), ("PostgreSQL", "orders-test")]
    assert [(x["name"], x["ref"]) for x in admin.get("/api/map/find", params={"q": "shopdb"}).json()["hits"]] == [("shopdb", f"c:{e['orders']['id']}")]


def test_focus_for_a_user(lab, admin, carol, user):  # noqa: F811
    """The clusters where they have VMs, by name and with their VMs; nothing of the cluster itself, and no cluster twice."""
    e = els()
    with db.session() as s:
        s.get(Element, e["orders"]["id"]).team = lab["team"]
        s.commit()
    f = carol.get("/api/map/focus", params={"ref": f"c:{e['orders']['id']}"}).json()
    a = f["app"]
    assert a["on"] == [{"ref": f"c:{lab['anna']}", "name": "anna", "kind": "AHV cluster", "vms": 2, "health": "ok"}] and a["needs"] == [] and f["over"] == []
    assert [(x.get("name"), x.get("locked", False)) for x in a["parts"]] == [("app-01", False), (None, True)]  # other-01 is of somebody else
    f = carol.get("/api/map/focus", params={"ref": f"c:{lab['anna']}"}).json()  # a click on it opens it
    assert f["center"]["details"] == {"kind": "AHV cluster", "vms": 2} and "sto" not in f["center"] and f["out"] == [] and f["below"] == []
    assert [x["name"] for x in f["in"]] == ["orders"] and [x["name"] for x in f["on"]] == ["app-01", "web-01"]
    assert carol.get("/api/map/focus", params={"ref": f"c:{lab['vort']}"}).status_code == 404  # no VM of hers there
    assert [x["name"] for x in user.get("/api/map/focus", params={"ref": f"c:{lab['anna']}"}).json()["on"]] == ["db-01"]


def test_an_application_needs_the_databases_its_vms_talk_to(lab, admin):  # noqa: F811
    with db.session() as s:
        web = Element(name="Web", kind="Application")
        s.add(web)
        s.commit()
        wid = web.id
    a = admin.get("/api/map/focus", params={"ref": f"c:{wid}"}).json()["app"]  # web-01 talks to db-01, TCP 5432: HRPRD and the clone are there
    assert [(x["name"], x["ports"], x["flow"]) for x in a["needs"]] == [("HRPRD", ["TCP 5432"], True), ("orders-test", ["TCP 5432"], True)]
    assert admin.put(f"/api/components/{wid}", json={"name": "Web", "kind": "Application", "needs": [{"id": els()["HRPRD"]["id"], "k": "limit"}]}).status_code == 200
    a = admin.get("/api/map/focus", params={"ref": f"c:{wid}"}).json()["app"]
    assert [(x["name"], x["port"], x["ports"]) for x in a["needs"] if x["name"] == "HRPRD"] == [("HRPRD", "works with limits without it", ["TCP 5432"])]  # once


def test_focus_on_an_ndb(lab, admin):  # noqa: F811
    vms(lab, [("ndb-haproxy-1", "ON", "10.0.0.71"), ("ndb-api-1", "ON", "10.0.0.81"), ("ndb-repo-1", "ON", "10.0.0.91"), ("ndb-agent-1", "ON", "10.0.0.75")])
    f = admin.get("/api/map/focus", params={"ref": f"c:{lab['ndb']}"}).json()
    assert {r["name"]: [x["name"] for x in r["boxes"]] for r in f["built"]} == {"HAProxy": ["ndb-haproxy-1"], "API nodes": ["ndb-api-1"], "Repository": ["ndb-repo-1"], "Agents": ["ndb-agent-1"]}
    assert {x["port"] for x in f["out"]} == {"deployed by it"} and f["center"]["view"] == "management"


def test_an_admin_gives_a_database_its_team(lab, admin, carol):  # noqa: F811
    e = els()["orders"]
    body = {"name": "orders", "kind": "PostgreSQL", "needs": [{"id": lab["anna"], "k": "stop"}]}
    assert admin.put(f"/api/components/{e['id']}", json=body | {"team": "nobody"}).status_code == 400
    assert admin.put(f"/api/components/{e['id']}", json=body | {"team": lab["team"]}).status_code == 200
    assert els()["orders"]["team"] == "Network" and any("Team: Network" in x for x in audit()) and carol.get("/api/map/focus", params={"ref": f"c:{e['id']}"}).status_code == 200
    assert admin.put(f"/api/components/{e['id']}", json=body).status_code == 200 and els()["orders"]["team"] == "Network"  # a page that does not say it keeps it
    assert admin.put(f"/api/components/{e['id']}", json=body | {"team": ""}).status_code == 200 and els()["orders"]["team"] == ""


def test_the_vms_of_two_ndbs_are_not_mixed(lab, admin):  # noqa: F811
    """Jerem, 18 December 19:54: "we should be able to add several ndb environment"."""
    with db.session() as s:
        two = Element(name="ndb-lab", kind="Database service", ips=["10.0.0.79"], meta={"ndb": {"url": "https://10.0.0.79"}})
        s.add(two)
        s.flush()
        lab2 = two.id
        s.commit()
    ha = [("ndb-haproxy-1", "ON", "10.0.0.71"), *((f"ndb-api-{i}", "ON", f"10.0.0.8{i}") for i in (1, 2, 3)), *((f"ndb-repo-{i}", "ON", f"10.0.0.9{i}") for i in (1, 2, 3)), ("ndb-agent-1", "ON", "10.0.0.75")]
    vms(lab, [*ha, ("ndblab", "ON", "10.0.0.79"), ("ndb-lab-agent-1", "ON", "10.0.0.76")])
    name, roles, *_ = form(admin, lab)
    assert name == "High availability" and roles["agent"] == ["ndb-agent-1"] and "ndblab" not in str(roles)
    f = admin.get(f"/api/components/{lab2}/ndb").json()["form"]  # one VM has its address: it is the server, whatever the names of the others
    assert f["name"] == "Multi-cluster" and f["roles"][0]["id"] == "server" and [v["n"] for v in f["roles"][0]["vms"]] == ["ndblab"]
    assert f["auto"]["words"].startswith("Multi-cluster: ndblab has its address")
    # an admin gives ndb-agent-1 to the second one: the first has it no more
    ref = lambda n: f"v:{lab['anna']}:{n}"  # noqa: E731
    assert admin.put(f"/api/components/{lab2}/ndb/form", json={"form": "multi", "vms": {"server": [ref("ndblab")], "agent": [ref("ndb-agent-1")]}}).status_code == 200
    assert "agent" not in form(admin, lab)[1]


def test_a_state_is_grey_with_its_day_once_its_reading_is_old(lab, admin):  # noqa: F811
    vms(lab, [("era-server", "ON", "10.0.0.70")])
    old = "2026-12-01T10:00:00+00:00"
    with db.session() as s:
        k = prism.vms_key(lab["anna"])
        put_setting(s, k, prism.get_setting(s, k, {}) | {"at": old})
        s.commit()
    v = admin.get("/api/components/views").json()["els"][lab["ndb"]]
    assert v["rows"][0]["st"] == ["grey", "Running", old] and v["st"][1] == "Read"  # what ran on 1 December may not run now
