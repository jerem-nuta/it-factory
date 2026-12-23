"""2.6e: PostgreSQL made by NDB 2.12, against a stand-in NDB that answers as Jerem's did on 21 December 2026."""

import json

import pytest
from conftest import audit
from sqlalchemy import select
from itfactory import crypto, db, directory, ndbmake, tasks
from itfactory.tables import Account, Element, PersonalSecret

PROFILES = [
    {"id": "sw-16", "name": "PostgreSQL 16", "type": "Software", "engineType": "postgres_database", "topology": "ALL",
     "versions": [{"id": "sw-16-4", "name": "16.4", "published": True, "deprecated": False}, {"id": "sw-16-2", "name": "16.2", "published": True, "deprecated": True}]},
    {"id": "cp-m", "name": "medium", "type": "Compute", "engineType": "Generic", "versions": [{"properties": [{"name": "CPUS", "value": "4"}, {"name": "CORE_PER_CPU", "value": "1"},
                                                                                                         {"name": "MEMORY_SIZE", "value": "16"}]}]},
    {"id": "nw-st", "name": "vlan-db-staging", "type": "Network", "engineType": "postgres_database", "topology": "ALL"},
    {"id": "pa-d", "name": "default", "type": "Database_Parameter", "engineType": "postgres_database"},
    {"id": "ora", "name": "Oracle 19", "type": "Software", "engineType": "oracle_database"},
]


class Ndb:
    """What the stand-in NDB was asked, and how it answers."""

    def __init__(self):
        self.calls, self.op, self.users = [], {"status": "5", "percentageComplete": "100"}, [{"id": "u-carol", "username": "carol"}, {"id": "u-bob", "username": "bob@lab.test"}]
        self.tags, self.super_groups = [{"id": "t-env", "name": "Environment", "entityType": "DATABASE"}], {"g-admins"}
        self.ha, self.no_tms = False, False
        self.groups = [{"id": "g-app", "name": "LAB\\App-Owners-AD"}, {"id": "g-admins", "name": "Domain Admins@lab.test"}]

    def __call__(self, c, base, method, path, auth, body=None):
        self.calls.append((method, path, body, getattr(auth, "_auth_header", "")))
        p = path.removeprefix("/era/v0.9").partition("?")[0]
        if (method, p) == ("GET", "/profiles"):
            return 200, PROFILES
        if (method, p) == ("GET", "/slas"):
            return 200, [{"id": "sla-s", "name": "Silver"}]
        if (method, p) == ("GET", "/clusters"):
            return 200, [{"id": "nx-a", "name": "cluster-a"}, {"id": "nx-b", "name": "cluster-b"}]
        if (method, p) == ("POST", "/databases/provision"):
            return 202, {"name": body["name"], "operationId": "op-1", "entityId": "db-1"}
        if method == "GET" and p.startswith("/operations/"):
            return 200, self.op
        if (method, p) == ("GET", "/databases/db-1"):
            nodes = [{"dbserverId": f"vm-{i}"} for i in (1, 2, 3)] if self.ha else [{"dbserverId": "vm-1"}]
            return 200, {"id": "db-1", "timeMachineId": "tm-1", "databaseNodes": nodes}
        if (method, p) == ("DELETE", "/databases/db-1"):
            return 202, {"operationId": "op-2"}
        if (method, p) == ("GET", "/dbservers"):
            return 200, [{"id": "vm-1", "name": "orders-db"}, {"id": "px-1", "name": "orders-ha_haproxy1"}, {"id": "px-2", "name": "Orders-HA_haproxy2"}, {"id": "other", "name": "x"}]
        if method == "DELETE" and p.startswith("/dbservers/"):
            return 202, {"operationId": "op-3"}
        if (method, p) == ("DELETE", "/tms/tm-1"):
            return (404, {"message": "Not Found"}) if self.no_tms else (200, {})
        if (method, p) == ("POST", "/databases/db-1/update/extend-storage"):
            return 202, {"operationId": "op-4"}
        if (method, p) == ("GET", "/tags"):
            return 200, self.tags
        if (method, p) == ("POST", "/tags"):
            self.tags.append({"id": f"t-{body['name'].lower()}", "name": body["name"]})
            return 200, {"id": f"t-{body['name'].lower()}"}
        if (method, p) == ("PATCH", "/databases/db-1"):
            return 200, {}
        if (method, p) == ("GET", "/users"):
            return 200, self.users
        if (method, p) == ("GET", "/groups"):
            return 200, self.groups
        if (method, p) == ("POST", "/policy/access"):
            if body.get("groupId") in self.super_groups:
                return 500, {"message": "Cannot create access policy for super admin group"}
            return 200, {"id": "pol-1"}
        return 404, {"message": "Not Found"}


AD = ["App-Owners-AD", "Domain Admins", "Network", "VMware-IT"]


@pytest.fixture
def ndb(admin, monkeypatch):
    monkeypatch.setattr(directory, "find_groups", lambda d, q="", limit=20: [{"n": n, "ou": "Groups"} for n in AD if q.lower() in n.lower()][:limit])
    monkeypatch.setattr(directory, "group_named", lambda d, name: next((n for n in AD if n.lower() == name.strip().lower()), ""))
    fake = Ndb()
    monkeypatch.setattr(ndbmake, "call", fake)
    monkeypatch.setattr(ndbmake, "INLINE", True)
    acc = admin.post("/api/accounts", json={"name": "svc-itf-ndb", "desc": "NDB, Super Admin", "passwords": {"": "Ndb-Passw0rd-1"}}).json()["id"]
    with db.session() as s:
        x = Element(name="ndb-01", kind="Database service", ips=["10.0.0.70"], meta={"ndb": {"url": "https://10.0.0.70", "acc": acc, "env": ""},
                                                                                      "vers": [{"product": "NDB", "version": "2.12"}]})
        s.add(x)
        s.commit()
        return fake, x.id


def form(ndb_id, **more):
    return {"ndb": ndb_id, "tag": "Staging", "name": "orders", "db": "orders", "vm": "orders-db", "cluster": "nx-a", "size": 200, "software": "sw-16", "version": "sw-16-4",
            "compute": "cp-m", "network": "nw-st", "params": "pa-d", "sla": "sla-s", "snapshot": "17:00", "desc": "Orders, staging"} | more


def test_the_choices_are_read_with_get_only(ndb, carol):
    fake, nid = ndb
    assert carol.get("/api/databases/ndbs").json()["ndbs"] == [{"id": nid, "name": "ndb-01", "env": "", "version": "2.12"}]
    ch = carol.get("/api/databases/choices", params={"ndb": nid}).json()
    assert [x["name"] for x in ch["software"]] == ["PostgreSQL 16"] and [v["name"] for v in ch["software"][0]["versions"]] == ["16.4", "16.2"]
    assert ch["compute"][0] | {} == {"id": "cp-m", "name": "medium", "topology": "all", "status": "", "vcpu": "4", "cores": "1", "mem": "16"}
    assert [x["name"] for x in ch["network"]] == ["vlan-db-staging"] and [x["name"] for x in ch["clusters"]] == ["cluster-a", "cluster-b"]
    assert {m for m, *_ in fake.calls} == {"GET"}


def test_a_single_vm_with_the_owners_own_login(ndb, carol):
    """Carol asks for it with her own NDB login: NDB records her as its owner; the request is the one Jerem's NDB 2.12 gave."""
    fake, nid = ndb
    plan = carol.post("/api/databases/check", json={"form": form(nid)}).json()
    assert plan["problems"] == [] and plan["own"] and [s["what"] for s in plan["steps"]] == ["Passwords made and saved", "NDB creates the database", "Its progress", "Tags"]
    assert carol.post("/api/databases", json={"form": form(nid)}).status_code == 400  # her NDB password, typed
    r = carol.post("/api/databases", json={"form": form(nid), "login": "carol", "password": "Carol-Ndb-1"})
    assert r.status_code == 200, r.text
    _m, _p, body, header = next(c for c in fake.calls if c[1] == "/era/v0.9/databases/provision")
    assert header == "Basic " + __import__("base64").b64encode(b"carol:Carol-Ndb-1").decode()  # with her own login
    args = {a["name"]: a["value"] for a in body["actionArguments"]}
    assert (body["databaseType"], body["name"], body["nodeCount"], body["clustered"], body["nodes"]) == ("postgres_database", "orders", 1, False,
                                                                                                          [{"properties": [], "vmName": "orders-db", "networkProfileId": "nw-st"}])
    assert (args["database_size"], args["listener_port"], args["db_user"], args["database_names"], args["dbserver_description"]) == ("200", "5432", "postgres", "orders", "Orders, staging")
    assert body["timeMachineInfo"]["name"] == "orders_TM" and body["timeMachineInfo"]["slaId"] == "sla-s" and "quartelySchedule" in body["timeMachineInfo"]["schedule"]
    pw = args["db_password"]
    assert pw[0].isalpha() and not set("^';") & set(pw) and body["vmPassword"] != pw and body["sshPublicKey"].startswith("ssh-ed25519 ")
    with db.session() as s:  # saved before they were sent: in her My secrets, and in the vault for admins
        mine = {p.name: (p.public, crypto.box().unseal(p.secret, f"personal secret:{p.id}")) for p in s.query(PersonalSecret).filter(PersonalSecret.owner == "carol@lab.test")}
    with db.session() as s:
        a = s.scalar(select(Account).where(Account.use == "PostgreSQL orders"))
    assert a.name == "postgres" and a.restricted  # 2.6h: Copy user name gives the user of the database
    assert mine["orders database"] == ("postgres", pw) and mine["orders VM"][1] == body["vmPassword"] and mine["orders SSH key"][0] == body["sshPublicKey"]
    patch = next(c for c in fake.calls if c[0] == "PATCH")
    assert patch[2] == {"tags": [{"tagId": "t-owner", "tagName": "Owner", "value": "carol@lab.test"}, {"tagId": "t-env", "tagName": "Environment", "value": "Staging"}]}
    assert not any(c[1].startswith("/era/v0.9/policy") for c in fake.calls)  # hers in NDB already
    made = carol.get("/api/databases/made").json()["rows"]
    assert [(m["name"], m["state"], m["owner"]) for m in made] == [("orders", "made", "carol@lab.test")]
    assert any("Database made orders Staging, owner carol@lab.test" in x for x in audit()) and not any(pw in x or "Carol-Ndb-1" in x for x in audit())
    assert carol.post("/api/databases/check", json={"form": form(nid)}).json()["problems"] == ["orders is asked already on this NDB."]


def test_high_availability_for_another_person_is_shared_with_them(ndb, admin):
    fake, nid = ndb
    nodes = [{"vm": "orders-ha-1", "cluster": "nx-a", "role": "Primary"}, {"vm": "orders-ha-2", "cluster": "nx-b", "role": "Secondary"},
             {"vm": "orders-ha-3", "cluster": "nx-a", "role": "Secondary"}]
    f = form(nid, ha=True, name="orders-ha", nodes=nodes, **{"for": "carol@lab.test"}, group="app-owners-ad", more={"collate": "C", "ctype": "fr_FR.utf8"})
    plan = admin.post("/api/databases/check", json={"form": f}).json()
    assert not plan["own"] and [s["what"] for s in plan["steps"]][-3:] == ["The owner in NDB", "Shared with the owner", "Shared with the AD group"]
    assert plan["steps"][-1] == {"what": "Shared with the AD group", "how": "App-Owners-AD: VIEW, found in NDB by its name"}  # as AD writes it
    assert admin.post("/api/databases", json={"form": f}).status_code == 200
    _m, _p, body, header = next(c for c in fake.calls if c[1] == "/era/v0.9/databases/provision")
    assert header == "Basic " + __import__("base64").b64encode(b"svc-itf-ndb:Ndb-Passw0rd-1").decode()  # the NDB account of IT Factory
    assert (body["nodeCount"], body["clustered"]) == (5, True)
    assert [(n["vmName"], n["nxClusterId"]) for n in body["nodes"]] == [("orders-ha_haproxy1", "nx-a"), ("orders-ha_haproxy2", "nx-a"), ("orders-ha-1", "nx-a"),
                                                                          ("orders-ha-2", "nx-b"), ("orders-ha-3", "nx-a")]
    assert [p["value"] for p in body["nodes"][2]["properties"] if p["name"] == "role"] == ["Primary"] and "computeProfileId" not in body["nodes"][0]
    assert body["timeMachineInfo"]["slaDetails"] == {"primarySla": {"slaId": "sla-s", "nxClusterIds": ["nx-a", "nx-b"]}} and "slaId" not in body["timeMachineInfo"]
    args = {a["name"]: a["value"] for a in body["actionArguments"]}
    assert (args["proxy_write_port"], args["proxy_read_port"], args["failover_mode"], args["patroni_cluster_name"], args["cluster_name"]) == ("5000", "5001", "Automatic", "patroni", "orders-ha")
    assert (args["lc_collate"], args["lc_ctype"], args["enable_synchronous_mode"], args["provision_virtual_ip"]) == ("C", "fr_FR.utf8", True, True)
    shares = [c[2] for c in fake.calls if c[1] == "/era/v0.9/policy/access"]
    assert shares == [{"entityType": "DATABASE", "entityId": "db-1", "userId": "u-carol", "groupId": None, "accessLevel": "FULL", "description": "IT Factory, for carol@lab.test"},
                      {"entityType": "DATABASE", "entityId": "db-1", "userId": None, "groupId": "g-app", "accessLevel": "VIEW", "description": "IT Factory, for carol@lab.test"}]
    row = admin.get("/api/databases/made").json()["rows"][0]
    assert (row["state"], row["shared"]) == ("made", {"carol@lab.test": "FULL", "App-Owners-AD": "VIEW"})


def test_what_ndb_refuses_is_said_and_kept(ndb, admin, carol):
    fake, nid = ndb
    fake.op = {"status": "4", "percentageComplete": "40", "message": "Failed to create the VM"}
    assert carol.post("/api/databases", json={"form": form(nid, name="bad"), "login": "carol", "password": "x"}).status_code == 200
    row = carol.get("/api/databases/made").json()["rows"][0]
    assert row["state"] == "failed" and "Failed to create the VM" in row["why"]
    with db.session() as s:
        t = tasks.last(s, "ndb-make", row["id"])
        assert t.state == "failed" and "Failed to create the VM" in t.detail
    # for someone NDB does not know: said, nothing shared
    fake.op = {"status": "5"}
    assert admin.post("/api/databases", json={"form": form(nid, name="for-dan", **{"for": "dan"})}).status_code == 200
    row = next(r for r in admin.get("/api/databases/made").json()["rows"] if r["name"] == "for-dan")
    assert row["state"] == "failed" and "dan is not a user of NDB" in row["why"]
    # a Super Admin group sees everything already
    assert admin.post("/api/databases/check", json={"form": form(nid, group="Nobody-Here")}).json()["error"] == "Active Directory has no group Nobody-Here."
    assert admin.post("/api/databases", json={"form": form(nid, name="for-carol", **{"for": "carol@lab.test"}, group="Domain Admins")}).status_code == 200
    row = next(r for r in admin.get("/api/databases/made").json()["rows"] if r["name"] == "for-carol")
    assert row["state"] == "made" and row["shared"]["Domain Admins"] == "sees everything already (Super Admin)"


def test_production_is_made_by_an_admin_and_the_form_is_checked(ndb, carol, user):
    _fake, nid = ndb
    assert carol.post("/api/databases/check", json={"form": form(nid, tag="Production")}).status_code == 403
    p = carol.post("/api/databases/check", json={"form": form(nid, name="1x", size=0, version="", ha=True, nodes=[])}).json()["problems"]
    assert p == ["A name in NDB starts with a letter, then letters, digits, - and _ (63 at most).", "Give the size, in GB.", "Choose its version.",
                 "High availability: three database VMs at least, one of them Primary."]
    assert carol.post("/api/databases/check", json={"form": form(nid, **{"for": "bob"})}).json()["owner"] == "carol@lab.test"  # only an admin, for someone else
    assert json.dumps(ndbmake.SHARE) == '{"Lab": ["FULL", "FULL"], "Staging": ["FULL", "VIEW"], "Production": ["VIEW", "VIEW"]}'


def test_an_ssh_key_of_my_secrets_is_used_and_an_ad_group_not_in_ndb_is_said(ndb, admin, carol):
    fake, nid = ndb
    assert carol.get("/api/databases/groups", params={"q": "net"}).json() == {"groups": [{"n": "Network", "ou": ""}], "all": False}  # her own groups only
    assert carol.get("/api/databases/groups", params={"q": "vm"}).json()["groups"] == []
    assert [g["n"] for g in admin.get("/api/databases/groups", params={"q": "o"}).json()["groups"]] == ["App-Owners-AD", "Domain Admins", "Network"]  # any group of AD
    assert carol.post("/api/databases/check", json={"form": form(nid, group="VMware-IT")}).status_code == 403
    key = carol.post("/api/secrets", json={"name": "carol-laptop", "kind": "ed25519"})
    assert key.status_code == 200, key.text
    got = carol.get("/api/databases/ndbs").json()
    mine = next(k for k in got["keys"] if k["name"] == "carol-laptop")
    assert got["boss"] is False
    f = form(nid, name="keyed", sshKey=mine["id"], group="network")
    assert carol.post("/api/databases/check", json={"form": f}).json()["steps"][-1] == {"what": "Shared with the AD group",
                                                                                      "how": "Network: VIEW, found in NDB by its name"}
    assert carol.post("/api/databases", json={"form": f, "login": "carol", "password": "x"}).status_code == 200
    body = next(c[2] for c in fake.calls if c[1] == "/era/v0.9/databases/provision")
    with db.session() as s:
        assert body["sshPublicKey"] == s.get(PersonalSecret, mine["id"]).public
        assert s.query(PersonalSecret).filter(PersonalSecret.name == "keyed SSH key").count() == 0
    row = carol.get("/api/databases/made").json()["rows"][0]
    assert row["state"] == "made" and row["shared"] == {"Network": "not shared: add the AD group Network in NDB"}



def made(client, nid, **more):
    login = {} if more.pop("boss", False) else {"login": "carol", "password": "Carol-Ndb-1"}
    assert client.post("/api/databases", json={"form": form(nid, **more)} | login).status_code == 200
    return next(r for r in client.get("/api/databases/made").json()["rows"] if r["name"] == more.get("name", "orders"))


def test_a_deleted_database_keeps_its_backups_7_days_in_staging_with_alarms(ndb, admin, carol):
    import datetime as dt

    from itfactory.routes import monitor
    fake, nid = ndb
    r = made(carol, nid)
    today = dt.datetime.now(dt.UTC).date()  # as IT Factory counts, also between midnight here and midnight in UTC
    plan = carol.get(f"/api/databases/{r['id']}/delete").json()
    assert (plan["kept"], plan["until"], plan["login"]) == (7, (today + dt.timedelta(days=7)).isoformat(), True)
    assert [s["what"] for s in plan["steps"]] == ["Read in NDB", "NDB deletes the database", "Its progress", "Its VMs"]
    assert carol.post(f"/api/databases/{r['id']}/delete", json={}).status_code == 400  # her NDB login, typed
    fake.calls.clear()
    assert carol.post(f"/api/databases/{r['id']}/delete", json={"login": "carol", "password": "Carol-Ndb-1"}).status_code == 200
    gone = next(c for c in fake.calls if c[0] == "DELETE" and c[1] == "/era/v0.9/databases/db-1")
    assert gone[2] == {"delete": True, "remove": False, "softRemove": False, "forced": False, "deleteTimeMachine": False, "deleteLogicalCluster": True}  # its backups kept
    assert [c[1] for c in fake.calls if c[0] == "DELETE"] == ["/era/v0.9/databases/db-1", "/era/v0.9/dbservers/vm-1"]
    row = carol.get("/api/databases/made").json()["rows"][0]
    assert (row["state"], row["until"], row["left"]) == ("backups kept", (today + dt.timedelta(days=7)).isoformat(), 7)
    # Keep longer: a later date, 90 days after the delete at most
    assert carol.post(f"/api/databases/{r['id']}/keep", json={"until": (today + dt.timedelta(days=91)).isoformat()}).status_code == 400
    assert carol.post(f"/api/databases/{r['id']}/keep", json={"until": (today + dt.timedelta(days=30)).isoformat()}).json() == {"until": (today + dt.timedelta(days=30)).isoformat()}
    with db.session() as s:
        assert 'itfactory_database_backups_days_left{name="orders",tag="Staging",owner="carol@lab.test"' in monitor.numbers(s)
    end = dt.datetime.combine(today + dt.timedelta(days=30), dt.time(9))
    for days in (5, 3, 3, 2, 1, 1):  # told once from 3 days before, once the day before
        ndbmake.tick(end - dt.timedelta(days=days))
    assert sum("Database backups end soon orders" in x for x in audit()) == 2
    assert not any(c[0] == "DELETE" and "/tms/" in c[1] for c in fake.calls)
    ndbmake.tick(end)  # at the date: its time machine is deleted
    assert ("DELETE", "/era/v0.9/tms/tm-1", {"delete": True, "forced": False}) in [c[:3] for c in fake.calls]
    assert carol.get("/api/databases/made").json()["rows"][0]["state"] == "deleted" and any("Database backups deleted orders at their date" in x for x in audit())


def test_lab_deletes_all_production_is_for_who_manages_and_delete_now(ndb, admin, carol, user):
    fake, nid = ndb
    lab = made(carol, nid, name="labdb", tag="Lab")
    assert carol.post(f"/api/databases/{lab['id']}/delete", json={"login": "carol", "password": "x"}).status_code == 200
    gone = [c[2] for c in fake.calls if c[0] == "DELETE" and c[1] == "/era/v0.9/databases/db-1"]
    assert gone[-1]["deleteTimeMachine"] is True and carol.get("/api/databases/made").json()["rows"][0]["state"] == "deleted"
    prod = made(admin, nid, name="proddb", tag="Production", boss=True, own=False)
    assert carol.get(f"/api/databases/{prod['id']}/delete").status_code == 403  # Production: who manages Databases
    assert user.get(f"/api/databases/{prod["id"]}/delete").status_code == 403
    fake.ha = True
    ha = made(admin, nid, name="orders-ha", boss=True, own=False, **{"for": "carol@lab.test"}, ha=True, nodes=[{"vm": f"orders-ha-{i}", "cluster": "nx-a", "role": "Primary" if i == 1 else "Secondary"} for i in (1, 2, 3)])
    fake.calls.clear()
    r = admin.post(f"/api/databases/{ha["id"]}/delete", json={})
    assert r.status_code == 200, (r.text, ha)  # the NDB account of IT Factory
    assert [c[1] for c in fake.calls if c[0] == "DELETE"][1:] == [f"/era/v0.9/dbservers/{v}" for v in ("vm-1", "vm-2", "vm-3", "px-1", "px-2")]
    fake.no_tms = True  # Delete now, refused by NDB: said, and kept
    r = admin.post(f"/api/databases/{ha['id']}/backups/delete")
    assert r.status_code == 502 and "NDB answered 404" in r.json()["error"]
    row = next(x for x in admin.get("/api/databases/made").json()["rows"] if x["name"] == "orders-ha")
    assert row["state"] == "backups kept" and row["why"].startswith("Backups not deleted")
    fake.no_tms = False
    assert admin.post(f"/api/databases/{ha['id']}/backups/delete").status_code == 200
    assert next(x for x in admin.get("/api/databases/made").json()["rows"] if x["name"] == "orders-ha")["state"] == "deleted"
    assert any("Database backups deleted orders-ha Delete now" in x for x in audit())


def test_more_storage_as_ndb_sends_it(ndb, admin, carol):
    fake, nid = ndb
    r = made(carol, nid)
    assert carol.post(f"/api/databases/{r['id']}/storage", json={"add": 50, "pre": "rm -rf /"}).status_code == 403  # scripts: admins only
    assert carol.post(f"/api/databases/{r['id']}/storage", json={"add": 50}).status_code == 400  # her NDB login
    assert carol.post(f"/api/databases/{r['id']}/storage", json={"add": 50, "login": "carol", "password": "x"}).status_code == 200
    body = next(c[2] for c in fake.calls if c[1] == "/era/v0.9/databases/db-1/update/extend-storage")
    assert body == {"actionArguments": [{"name": "working_dir", "value": "/tmp"}, {"name": "pre_script_cmd", "value": ""}, {"name": "post_script_cmd", "value": ""},
                                        {"name": "data_storage_size", "value": 50}, {"name": "skip_dr_check", "value": "false"}], "applicationType": "postgres_database"}
    assert carol.get("/api/databases/made").json()["rows"][0]["size"] == 250
    assert admin.post(f"/api/databases/{r['id']}/storage", json={"add": 10, "pre": "df -h"}).status_code == 200
    assert carol.get("/api/databases/made").json()["rows"][0]["size"] == 260 and any("Database storage added orders +10 GB" in x for x in audit())


def test_administration_databases_sets_what_is_shared_and_how_long_backups_stay(ndb, admin, carol):
    fake, nid = ndb
    assert carol.get("/api/admin/databases").status_code == 403
    v = admin.get("/api/admin/databases").json()
    assert v["servers"][0]["name"] == "ndb-01" and v["servers"][0]["account"] == "svc-itf-ndb" and v["servers"][0]["version"] == "2.12"
    assert [e["name"] for e in v["engines"] if e["ready"]] == ["PostgreSQL"] and len(v["engines"]) == 6
    r = v["rules"]
    assert r["share"]["Staging"] == ["FULL", "VIEW"] and r["kept"] == {"Lab": 0, "Staging": 7, "Production": 7} and r["longest"]["Production"] == 90
    bad = admin.put("/api/admin/databases", json=r | {"engines": {"oracle_database": True}})
    assert bad.status_code == 400 and bad.json()["error"] == "Oracle is not ready in IT Factory yet."
    assert admin.put("/api/admin/databases", json=r | {"share": r["share"] | {"Lab": ["FULL", "ROOT"]}}).status_code == 400
    new = r | {"share": r["share"] | {"Staging": ["MANAGE", "VIEW"]}, "kept": r["kept"] | {"Staging": 14}, "longest": r["longest"] | {"Staging": 30},
               "maxSize": r["maxSize"] | {"Staging": 150}, "maxAdd": 40}
    assert admin.put("/api/admin/databases", json=new).status_code == 200
    assert any("Databases changed every NDB share, kept, longest, maxSize, maxAdd" in x for x in audit())
    assert carol.post("/api/databases/check", json={"form": form(nid, size=150)}).json()["problems"] == []
    assert carol.post("/api/databases/check", json={"form": form(nid, size=200)}).json()["problems"] == ["In Staging, a database is 150 GB at most."]
    got = carol.get("/api/databases/ndbs").json()
    assert got["share"]["Staging"] == ["MANAGE", "VIEW"] and got["kept"]["Staging"] == 14 and [e["id"] for e in got["engines"] if e["on"]] == ["postgres_database"]
    r2 = made(carol, nid, size=100)
    assert carol.post(f"/api/databases/{r2['id']}/storage", json={"add": 41, "login": "carol", "password": "x"}).json()["error"] == "Give the GB to add, from 1 to 40."
    assert carol.post(f"/api/databases/{r2['id']}/storage", json={"add": 40, "login": "carol", "password": "x"}).status_code == 200
    assert carol.post(f"/api/databases/{r2['id']}/storage", json={"add": 20, "login": "carol", "password": "x"}).json()["error"] == "In Staging, a database is 150 GB at most: 140 GB now."
    assert carol.get(f"/api/databases/{r2['id']}/delete").json()["kept"] == 14
    assert admin.put("/api/admin/databases", json=new | {"engines": {"postgres_database": False}}).status_code == 200
    assert carol.post("/api/databases/check", json={"form": form(nid, name="other", size=100)}).json()["problems"] == ["PostgreSQL is not offered: Administration, Databases."]
