"""2.5d, the VMs of a cluster on the map of the whole company. Jerem, 18 December 21:25, on angharad with its 53 VMs: "No vms here  ?"."""

import pytest
import test_2_3c_map as m
from itfactory import db
from itfactory.tables import Element


@pytest.fixture
def ids(admin):
    return m.lab()


def focus(b, ref):
    return b.get("/api/map/focus", params={"ref": ref}).json()


def test_a_cluster_shows_the_vms_that_run_on_it(ids, admin):
    d = focus(admin, f"c:{ids['anna']}")
    assert [(x["name"], x["kind"], x["app"], x["power"], x["ref"]) for x in d["on"]] == [
        ("app-01", "VM", "Shop", "ON", f"v:{ids['anna']}:v2"), ("db-01", "VM", "Database", "ON", f"v:{ids['anna']}:v3"),
        ("other-01", "VM", "", "OFF", f"v:{ids['anna']}:v4"), ("web-01", "VM", "Web", "ON", f"v:{ids['anna']}:v1")]
    assert not any({"cats", "on"} & set(x) for x in d["on"])  # thousands of them may come: without the long lists
    assert {x["name"] for x in d["out"]} == {"tor-a", "pc-1"}  # what it needs stays apart
    assert focus(admin, f"c:{ids['vort']}")["on"] == []  # a cluster with no VM read says it
    assert all("on" not in focus(admin, f"c:{ids[n]}") for n in ("tor-a", "pc-1", "shop")) and "on" not in focus(admin, f"v:{ids['anna']}:v1")


def test_a_node_shows_its_own_vms(ids, admin):
    assert [x["name"] for x in focus(admin, f"c:{ids['anna-1']}")["on"]] == ["web-01"]


def test_each_person_sees_their_own_vms_on_it(ids, admin, carol):
    # 2.5e: the cluster of nobody, where she has VMs: these VMs, and no word on the others; one where she has none is refused
    d = focus(carol, f"c:{ids['anna']}")
    assert [x["name"] for x in d["on"]] == ["app-01", "web-01"] and not any(x.get("locked") for x in d["on"]) and "db-01" not in str(d) and d["center"]["details"] == {"kind": "AHV cluster", "vms": 2}
    assert "not for you" in focus(carol, f"c:{ids['vort']}")["error"] and "not for you" in focus(carol, f"c:{ids['tor-a']}")["error"]
    with db.session() as s:
        s.get(Element, ids["anna"]).team = ids["team"]
        s.commit()
    d = focus(carol, f"c:{ids['anna']}")["on"]
    assert [x["name"] for x in d if not x.get("locked")] == ["app-01", "web-01"]
    locked = [x for x in d if x.get("locked")]
    assert sum(x.get("count", 1) for x in locked) == 2 and "db-01" not in str(d) and "other-01" not in str(d)
