"""2.3c: NDB read into the map and the subnets, against a stand-in NDB (era/v0.9)."""

import json

import pytest
import test_2_3c_map as m
from conftest import audit
from itfactory import db, ndb
from itfactory.tables import Subnet

ANSWERS = {
    "/era/v0.9/clusters": [{"id": "nx-1", "name": "anna"}],
    "/era/v0.9/dbservers": [{"id": "dbs-1", "name": "app-01", "ipAddresses": ["10.120.0.12"], "nxClusterId": "nx-1", "vmClusterName": "app-01", "status": "UP",
                             "databaseType": "postgres_database"}],
    "/era/v0.9/databases": [{"id": "db-1", "name": "orders", "databaseType": "postgres_database", "status": "READY", "timeMachineId": "tm-1",
                             "databaseNodes": [{"dbserverId": "dbs-1"}]}],
    "/era/v0.9/tms": [{"id": "tm-1", "name": "orders_TM", "databaseId": "db-1", "sla": {"name": "Gold"}, "status": "READY"}],
    "/era/v0.9/resources/networks": [{"id": "n-1", "name": "vm-140", "type": "Static", "clusterId": "nx-1", "managed": True,
                                      "ipPools": [{"startIP": "10.140.0.100", "endIP": "10.140.0.150"}],
                                      "properties": [{"name": "VLAN_GATEWAY", "value": "10.140.0.1"}, {"name": "VLAN_SUBNET_MASK", "value": "255.255.255.0"}]}],
}


@pytest.fixture
def ndbs(admin, monkeypatch):
    ids = m.lab()
    seen = []

    def fetch(c, base, path, auth):
        seen.append((base, path))
        path = path.partition("?")[0]  # 2.5d: the lists are asked in full
        return (200, ANSWERS[path]) if path in ANSWERS else (404, {})
    monkeypatch.setattr(ndb, "fetch", fetch)
    acc = admin.post("/api/accounts", json={"name": "itf-ndb-read", "desc": "NDB", "passwords": {"": "Ndb-Passw0rd-1"}}).json()["id"]
    with db.session() as s:
        from itfactory.tables import Element
        x = Element(name="ndb-1", kind="Database service", ips=["10.0.0.70"])
        s.add(x)
        s.add(Subnet(name="db-140", cidr="10.140.0.0/24", vlan="140", gw="10.140.0.1", lo=0, hi=0,
                     ranges=[{"type": "ipam", "el": ids["anna"], "from": "10.140.0.140", "to": "10.140.0.199"}]))
        s.commit()
        ids["ndb-1"] = x.id
    return ids, acc, seen


def test_an_ndb_server_is_read_with_a_read_only_account(ndbs, admin, user):
    ids, acc, seen = ndbs
    assert user.put(f"/api/components/{ids['ndb-1']}/ndb", json={"url": "https://10.0.0.70", "acc": acc}).status_code == 403
    r = admin.put(f"/api/components/{ids['ndb-1']}/ndb", json={"url": "https://10.0.0.70", "acc": acc, "on": True})
    assert r.status_code == 200 and r.json()["ok"] is True, r.text
    assert r.json()["lines"] == ["1 database(s)", "1 DB server(s)", "1 time machine(s)", "1 network(s)", "added: 1 database"]
    assert set(ndb.PATHS.values()) <= {p for b, p in seen} <= set(ndb.PATHS.values()) | {"/era/v0.9/clones"}  # GET only, these six; the clones are not given here
    assert any(" NDB read ndb-1 1 database(s)" in x for x in audit()) and not any("Ndb-Passw0rd-1" in x for x in audit())


def test_ndb_shows_on_the_map_and_on_the_subnets(ndbs, admin, carol):
    ids, acc, seen = ndbs
    assert admin.put(f"/api/components/{ids['ndb-1']}/ndb", json={"url": "https://10.0.0.70", "acc": acc}).status_code == 200
    # app-01 is a VM of carol's team (its project is Network): its database shows in its panel
    f = carol.get("/api/map/focus", params={"ref": f"v:{ids['anna']}:v2"}).json()
    got = f["center"]["details"]["databases"]
    assert [{k: x[k] for k in ("name", "engine", "status", "tm", "sla", "ndb", "ndbId")} for x in got] == [
        {"name": "orders", "engine": "PostgreSQL", "status": "READY", "tm": "orders_TM", "sla": "Gold", "ndb": "ndb-1", "ndbId": ids["ndb-1"]}]
    f = admin.get("/api/map/focus", params={"ref": f"c:{ids['ndb-1']}"}).json()
    assert [(x["name"], x["kind"]) for x in f["out"]] == [("orders", "PostgreSQL")] and f["center"]["details"]["ndb"][0]["name"] == "orders"
    sub = next(x for x in admin.state()["subnets"] if x["name"] == "db-140")
    assert sub["ndb"] == [{"ndb": "ndb-1", "name": "vm-140", "cluster": "anna", "how": "NDB's own IP pool", "pools": [["10.140.0.100", "10.140.0.150"]], "gw": "10.140.0.1"}]
    check = sub["checks"][-1]
    assert check["ok"] is False and "crosses the IPAM pool 10.140.0.140-10.140.0.199" in check["text"]
    from itfactory.routes import freesubnets
    from sqlalchemy import select
    with db.session() as s:
        x = s.scalars(select(Subnet).where(Subnet.name == "db-140")).one()
        assert freesubnets.busy(s, x) == "NDB uses it (ndb-1, vm-140)"  # never offered as free
    assert "orders" not in json.dumps(carol.get("/api/map/focus", params={"ref": f"v:{ids['anna']}:v1"}).json())


def test_forgetting_an_ndb_server(ndbs, admin):
    ids, acc, seen = ndbs
    assert admin.put(f"/api/components/{ids['ndb-1']}/ndb", json={"url": "https://10.0.0.70", "acc": acc}).status_code == 200
    assert admin.delete(f"/api/components/{ids['ndb-1']}/ndb").status_code == 200
    sub = next(x for x in admin.state()["subnets"] if x["name"] == "db-140")
    assert sub["ndb"] == []
