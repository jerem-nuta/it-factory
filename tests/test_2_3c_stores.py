"""2.3c: the Storage page and the Backup and replication page, on the lab of tests/test_2_3c_map.py, cut for each person."""

import datetime as dt
import json

import pytest
import test_2_3c_map as m
from itfactory import db, prism
from itfactory.core import get_setting, put_setting
from itfactory.tables import Element

GB = m.GB


@pytest.fixture
def placed(admin):
    ids = m.lab()
    with db.session() as s:
        anna = s.get(Element, ids["anna"])
        meta = dict(anna.meta)
        meta["ext"] = "anna-uuid"
        meta["prot"] = {**meta["prot"], "pdsAt": "x", "pds": [{"name": "pd-db", "on": True, "vms": ["db-01"], "every": "every 4 hours", "to": ["dr-site"]}]}
        anna.meta = meta
        s.add(Element(name="nas-1", kind="Storage", ips=["10.0.0.80"]))
        old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=5)).isoformat()
        rps = get_setting(s, prism.pc_key("rp", ids["pc-1"]))
        rps["rps"]["v2"] = {"at": old, "kind": "CRASH_CONSISTENT", "where": ["anna-uuid"], "n": 9}
        put_setting(s, prism.pc_key("rp", ids["pc-1"]), rps)
        s.commit()
    return ids


def test_storage_for_an_admin_and_for_an_owner(placed, admin, carol):
    st = admin.get("/api/storage").json()
    assert [(x["name"], x["pct"], x["level"], x["vms"]) for x in st["containers"]] == [("ctr-gold", 80, "ok", 2), ("ctr-silver", 10, "ok", 1)]
    anna = next(x for x in st["clusters"] if x["name"] == "anna")
    assert (anna["pct"], anna["level"]) == (90, "warn")
    assert [a["name"] for a in st["arrays"]] == ["nas-1"]
    mine = carol.get("/api/storage").json()
    assert mine["clusters"] == [] and mine["arrays"] == []
    assert [(x["name"], x["vms"], "max" in x) for x in mine["containers"]] == [("ctr-gold", 1, False), ("ctr-silver", 1, False)]
    assert {d["vm"] for x in mine["containers"] for d in x["disks"]} == {"web-01", "app-01"}
    assert "db-01" not in json.dumps(mine)


def test_storage_says_what_manages_each_cluster_and_lists_the_vms_of_a_container(placed, admin, carol, user):
    """2.5d, Jerem, 18 December 19:36 and 19:37: Prism Central, cluster, storage; and the VMs of a storage container or a datastore."""
    from itfactory import vcenter
    with db.session() as s:
        vc = Element(name="vcenter01", kind="vCenter", meta={})
        s.add(vc)
        s.flush()
        dmz = Element(name="dmz", kind="VMware cluster", meta={"vc": vc.id, "vcsrc": {"vc": vc.id, "id": "domain-c8"}, "cap": {"vms": 1}})
        s.add(dmz)
        s.flush()
        dmz_id = dmz.id
        put_setting(s, vcenter.inv_key(vc), {"clusters": [{"id": "domain-c8", "name": "dmz", "ds": [{"name": "vsanDatastore", "type": "vsan", "cap": 100 * GB, "free": 40 * GB, "shared": True, "nas": ""},
                                                                                                 {"name": "iso", "type": "NFS", "cap": 10 * GB, "free": 0, "shared": True, "nas": "10.0.0.80"}]}]})
        put_setting(s, f"vms:{dmz.id}", {"at": "x", "vms": [{"n": "mail-01", "id": "vm-7", "p": "ON", "ips": [], "cats": [], "o": "", "pj": "", "d": [["Hard disk 1", 10 * GB, "vsanDatastore", ""], ["Hard disk 2", 5 * GB, "vsanDatastore", ""]]}]})
        s.commit()
    st = admin.get("/api/storage").json()
    assert [(x["pc"], x["cluster"], x["name"], x["type"], x["pct"]) for x in st["containers"]] == [
        ("pc-1", "anna", "ctr-gold", "", 80), ("pc-1", "anna", "ctr-silver", "", 10), ("vcenter01", "dmz", "iso", "NFS", 100), ("vcenter01", "dmz", "vsanDatastore", "vSAN", 60)]
    cl = {x["name"]: x for x in st["clusters"]}
    assert (cl["anna"]["over"], cl["dmz"]["over"], cl["vort"]["over"]) == ([{"name": "pc-1", "kind": "Prism Central"}], [{"name": "vcenter01", "kind": "vCenter"}], [])
    assert (cl["dmz"]["sto"], cl["dmz"]["used"], cl["dmz"]["pct"], cl["dmz"]["level"]) == (110 * GB, 70 * GB, 64, "ok")

    def vms(b, cl_, name):
        return b.get("/api/storage/vms", params={"cl": cl_, "name": name})
    got = vms(admin, placed["anna"], "ctr-gold").json()
    assert [(x["n"], x["size"], x["ref"]) for x in got["vms"]] == [("db-01", 100 * GB, f"v:{placed['anna']}:v3"), ("web-01", 40 * GB, f"v:{placed['anna']}:v1")]
    (mail,) = vms(admin, dmz_id, "vsanDatastore").json()["vms"]
    assert mail["size"] == 15 * GB and [d["disk"] for d in mail["disks"]] == ["Hard disk 1", "Hard disk 2"]
    assert vms(admin, dmz_id, "iso").json()["vms"] == [] and vms(admin, dmz_id, "nothing").status_code == 404
    # a person: their own VMs, and no word of the others
    assert [x["n"] for x in vms(carol, placed["anna"], "ctr-gold").json()["vms"]] == ["web-01"]
    assert [x["n"] for x in vms(user, placed["anna"], "ctr-gold").json()["vms"]] == ["db-01"]  # bob
    assert vms(carol, dmz_id, "vsanDatastore").status_code == 404 and vms(user, placed["anna"], "ctr-silver").status_code == 404
    assert all(x["pc"] == "" for x in carol.get("/api/storage").json()["containers"])  # pc-1 is not theirs to see


def test_backup_and_replication_for_an_admin_and_for_an_owner(placed, admin, carol):
    b = admin.get("/api/backups").json()
    pol = b["policies"][0]
    assert (pol["name"], pol["rpo"], pol["to"], pol["vms"], pol["met"], pol["state"]) == ("pp-web", "1 hour", ["vort"], 1, 1, "met")
    assert b["domains"] == [{"name": "pd-db", "cluster": "anna", "on": True, "every": "every 4 hours", "to": ["dr-site"], "vms": 1}]
    web = next(v for v in b["vms"] if v["n"] == "web-01")
    assert (web["policies"], web["met"], web["points"]) == (["pp-web"], True, 3)
    app = next(v for v in b["bare"] if v["n"] == "app-01")
    assert app["last"].startswith(str(dt.date.today().year)) and app["where"] == ["anna"]  # a recovery point, but nothing protects it now
    assert {v["n"] for v in b["bare"]} == {"app-01", "other-01"}
    mine = carol.get("/api/backups").json()
    assert [p["name"] for p in mine["policies"]] == ["pp-web"] and mine["domains"] == []
    assert {v["n"] for v in mine["vms"] + mine["bare"]} == {"web-01", "app-01"}
    assert "db-01" not in json.dumps(mine) and "other-01" not in json.dumps(mine)
