"""2.5d, NDB: every name, and the VM each DB server is (Jerem, 18 December 20:35: "vmname can be see on ndb as well as database name, database
name in ndb and so on and it can have a match on the vm in the nutanix based cluster").

The answers have the shape of nutanix/sdks/v3/era of Nutanix's Terraform provider. The lab is the one of the map: anna with four VMs."""

import pytest
import test_2_3c_map as m
from itfactory import db, ndb, prism
from itfactory.core import put_setting
from itfactory.tables import Element

USER_DB, OWN_DB = {"secureInfo": None, "info": {"created_by": "user"}}, {"secureInfo": None, "info": {"created_by": "system"}}
ANSWERS = {
    "clusters": [{"id": "nx-1", "name": "anna"}, {"id": "nx-2", "name": "EraCluster-B"}],
    "dbservers": [
        {"id": "dbs-1", "name": "pg-shop", "vmClusterName": "app-01", "vmClusterUuid": "V2", "ipAddresses": ["10.77.0.9"], "nxClusterId": "nx-1", "status": "UP", "databaseType": "postgres_database"},
        {"id": "dbs-2", "name": "ora-hr", "vmClusterName": "gone", "vmClusterUuid": None, "ipAddresses": ["10.120.0.150"], "nxClusterId": "nx-1", "status": "UP", "databaseType": "oracle_database"},
        {"id": "dbs-3", "name": "pg-shop-2", "vmClusterName": "OTHER-01", "ipAddresses": [], "nxClusterId": "nx-1", "status": "DOWN", "databaseType": "postgres_database"},
        {"id": "dbs-4", "name": "lost-01", "vmClusterName": "lost-01", "vmClusterUuid": "nobody", "ipAddresses": ["10.77.0.1"], "nxClusterId": "nx-2", "status": "UP", "databaseType": None},
        {"id": "dbs-5", "name": "a placeholder", "placeholder": True}],
    "databases": [
        {"id": "db-1", "name": "orders", "databaseName": "ordersdb", "type": "postgres_database", "status": "READY", "timeMachineId": "tm-1", "clustered": True,
         "databaseNodes": [{"dbserverId": "dbs-3", "primary": False}, {"dbserverId": "dbs-1", "primary": True}],
         "linkedDatabases": [{"name": "shopdb", "databaseName": "shopdb", "info": USER_DB}, {"name": "template1", "databaseName": "template1", "info": OWN_DB}, {"name": "postgres", "info": None}]},
        {"id": "db-2", "name": "HRPRD", "databaseName": "HRPRD", "type": "oracle_database", "status": "READY", "databaseNodes": [{"dbserverId": "dbs-2"}]},
        {"id": "db-3", "name": "lostdb", "type": "mariadb_database", "status": "READY", "databaseNodes": [{"dbserverId": "dbs-4"}]},
        {"id": "db-4", "name": "nowhere", "type": "mongodb_database", "status": "CREATING", "databaseNodes": None}],
    "clones": [{"id": "cl-1", "name": "orders-test", "databaseName": "ordersdb", "type": "postgres_database", "status": "READY", "clone": True, "parentDatabaseId": "db-1",
                "databaseNodes": [{"dbserverId": "dbs-2", "primary": True}]}],
    "tms": [{"id": "tm-1", "name": "orders_TM", "databaseId": "db-1", "sla": {"name": "Gold"}, "status": "READY"}],
    "networks": [],
}


@pytest.fixture
def lab(admin, monkeypatch):
    ids, seen = m.lab(), []

    def fetch(c, base, path, auth):
        plain = path.partition("?")[0]
        seen.append(path)
        return 200, ANSWERS[next(k for k, p in ndb.PATHS.items() if p.partition("?")[0] == plain)]

    monkeypatch.setattr(ndb, "fetch", fetch)
    acc = admin.post("/api/accounts", json={"name": "itf-ndb-read", "desc": "NDB", "passwords": {"": "Ndb-Passw0rd-1"}}).json()["id"]
    with db.session() as s:
        x = Element(name="ndb-1", kind="Database service", ips=["10.0.0.70"])
        s.add(x)
        s.commit()
        ids["ndb"] = x.id
    r = admin.put(f"/api/components/{ids['ndb']}/ndb", json={"url": "https://10.0.0.70", "acc": acc, "on": False})
    assert r.json()["lines"] == ["4 database(s)", "1 clone(s)", "4 DB server(s)", "1 time machine(s)", "0 network(s)", "added: 5 databases"], r.text
    return ids | {"seen": seen}


def hits(b, q):
    return [(x["kind"], x["name"], x["ref"], x["where"]) for x in b.get("/api/map/find", params={"q": q}).json()["hits"] if x["kind"] in ("Database", "Clone", "DB server")]


def test_a_vm_says_its_databases_with_every_name(lab, admin):
    v = admin.get(f"/api/clusters/{lab['anna']}/vms/v2").json()
    assert v["dbservers"] == [{"name": "pg-shop", "ndb": "ndb-1", "ndbId": lab["ndb"], "status": "UP", "engine": "PostgreSQL", "how": "its UUID"}]
    assert v["databases"] == [{"id": "db-1", "name": "orders", "db": "ordersdb", "inside": ["shopdb"], "engine": "PostgreSQL", "ver": "", "status": "READY", "tm": "orders_TM", "sla": "Gold", "ndb": "ndb-1",
                               "ndbId": lab["ndb"], "server": "pg-shop", "role": "primary", "nodes": 2, "clone": ""}]
    f = admin.get("/api/map/focus", params={"ref": f"v:{lab['anna']}:v3"}).json()["center"]["details"]
    assert [(x["name"], x["db"], x["clone"], x["role"]) for x in f["databases"]] == [("HRPRD", "", "", ""), ("orders-test", "ordersdb", "orders", "")] and f["dbservers"][0]["how"] == "its address"
    v = admin.get(f"/api/clusters/{lab['anna']}/vms/v4").json()
    assert v["dbservers"][0]["how"] == "its name" and v["databases"][0]["role"] == "replica"
    assert admin.get(f"/api/clusters/{lab['anna']}/vms/v1").json()["dbservers"] == []


def test_the_page_of_an_ndb_server_says_what_has_no_vm(lab, admin, user):
    d = admin.get(f"/api/components/{lab['ndb']}/ndb").json()
    assert [(x["name"], (x["vm"] or {}).get("n"), [y["name"] for y in x["dbs"]]) for x in d["servers"]] == [
        ("lost-01", None, ["lostdb"]), ("ora-hr", "db-01", ["HRPRD", "orders-test"]), ("pg-shop", "app-01", ["orders"]), ("pg-shop-2", "other-01", ["orders"])]
    assert d["noVm"] == 1 and d["loose"] == [{"name": "nowhere", "engine": "MongoDB"}] and d["servers"][0]["cluster"] == "EraCluster-B"
    assert user.get(f"/api/components/{lab['ndb']}/ndb").status_code == 403
    f = admin.get("/api/map/focus", params={"ref": f"c:{lab['ndb']}"}).json()
    # 2.5e: the databases it deployed, each a component of the Application view, in place of their DB servers
    assert [(x["name"], x["kind"], x["port"]) for x in f["out"]] == [("HRPRD", "Oracle database", "deployed by it"), ("lostdb", "MariaDB", "deployed by it"), ("nowhere", "MongoDB", "deployed by it"),
                                                                     ("orders", "PostgreSQL", "deployed by it"), ("orders-test", "PostgreSQL", "deployed by it")]
    assert [(x["name"], x["on"]) for x in f["center"]["details"]["ndb"]] == [("HRPRD", ["db-01"]), ("lostdb", ["lost-01"]), ("orders", ["app-01", "other-01"]), ("orders-test", ["db-01"])]


def test_go_to_finds_a_vm_by_the_name_of_a_database(lab, admin, carol, user):
    app, dbv, c = f"v:{lab['anna']}:v2", f"v:{lab['anna']}:v3", {x["name"]: f"c:{x['id']}" for x in admin.state()["elements"]}
    # 2.5e: for who sees the component of the database, any of its names finds it; by its own name it is found once
    assert hits(admin, "shopdb") == [("Database", "shopdb", c["orders"], "PostgreSQL · in orders · on app-01, anna and 1 more")]
    assert hits(admin, "ORDERSDB") == [("Database", "ordersdb", c["orders"], "PostgreSQL · in orders · on app-01, anna and 1 more"),
                                       ("Clone", "ordersdb", c["orders-test"], "PostgreSQL · in orders-test · on db-01, anna")]
    assert ("DB server", "pg-shop", app, "on app-01, anna, NDB ndb-1") in hits(admin, "pg-shop")
    for name, kind in (("lostdb", "MariaDB"), ("nowhere", "MongoDB")):
        found = admin.get("/api/map/find", params={"q": name}).json()["hits"]
        assert [(x["kind"], x["name"], x["ref"]) for x in found] == [(kind, name, c[name])] and hits(admin, name) == []
    # each person: the databases of their own VMs, and no word on the others. app-01 is in the project of carol's team, db-01 is bob's
    assert hits(carol, "shopdb")[0][2] == app and hits(carol, "hrprd") == [] and hits(carol, "lostdb") == []
    assert hits(user, "hrprd")[0][2] == dbv and hits(user, "shopdb") == []
    assert user.get(f"/api/clusters/{lab['anna']}/vms/v2").json()["databases"] == [] and user.get(f"/api/clusters/{lab['anna']}/vms/v3").json()["databases"][0]["name"] == "HRPRD"
    assert carol.get(f"/api/clusters/{lab['anna']}/vms/v2").json()["databases"][0]["name"] == "orders"


def test_two_vms_of_the_same_name(lab, admin):
    """The cluster that NDB names decides; with a name of its own for the cluster, nothing is guessed."""
    with db.session() as s:
        put_setting(s, prism.vms_key(s.get(Element, lab["vort"])), {"at": "x", "vms": [{"n": "other-01", "id": "w4", "p": "ON", "ips": [], "cats": [], "d": []}]})
        s.commit()
        x = s.get(Element, lab["ndb"])
        assert next(r for r in _table(s, x) if r["id"] == "dbs-3")["vm"]["clName"] == "anna"
        kept = prism.get_setting(s, ndb.key(x), {})
        next(r for r in kept["dbservers"] if r["id"] == "dbs-3")["cluster"] = "EraCluster-B"
        put_setting(s, ndb.key(x), kept)
        s.commit()
        assert next(r for r in _table(s, x) if r["id"] == "dbs-3")["vm"] is None
        kept = prism.get_setting(s, ndb.key(x), {})
        next(r for r in kept["dbservers"] if r["id"] == "dbs-3")["cluster"] = "vort"
        put_setting(s, ndb.key(x), kept)
        s.commit()
        assert next(r for r in _table(s, x) if r["id"] == "dbs-3")["vm"]["clName"] == "vort"


def _table(s, x):
    from sqlalchemy import select
    vms = [(f"v:{e.id}:{v['id']}", e, v) for e in s.scalars(select(Element)) for v in prism.get_setting(s, prism.vms_key(e), {"vms": []})["vms"]]
    return ndb.Index(s, vms).table(x)


def test_an_ndb_that_does_not_take_the_long_question(lab, admin, monkeypatch):
    """The full list is asked first; refused, the plain one."""
    seen = []

    def fetch(c, base, path, auth):
        seen.append(path)
        if "?" in path:
            return 400, {}
        return (404, {}) if path.endswith("/clones") else (200, {"entities": ANSWERS["databases"]} if path.endswith("/databases") else [])

    monkeypatch.setattr(ndb, "fetch", fetch)
    assert admin.post(f"/api/components/{lab['ndb']}/ndb/read").json()["lines"][0] == "4 database(s)"
    assert "/era/v0.9/databases" in seen and any(p.startswith("/era/v0.9/databases?detailed=true") for p in seen)
    with db.session() as s:
        assert [x["name"] for x in prism.get_setting(s, ndb.key(lab["ndb"]), {})["clones"]] == ["orders-test"]  # not given this time: what was read before stays
