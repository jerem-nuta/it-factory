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
