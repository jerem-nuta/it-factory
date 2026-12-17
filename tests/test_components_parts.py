"""Clusters and their parts, groups a component needs some of, and the network of a node: vswitches, bonds, NICs and switch ports."""

import pytest
from conftest import audit
from itfactory import db, dbmove
from test_components import add, change, parts


def vs(name, *legs, stop=True, mode="Active-backup"):
    return {"name": name, "use": "Management and CVM", "bond": "br0-up", "mode": mode, "stop": stop, "nics": [{"nic": f"eth{i}", "sw": sw, "port": port} for i, (sw, port) in enumerate(legs)]}


@pytest.fixture
def lab(admin):
    """Two switches, a cluster that needs 2 of its 3 CVMs, each CVM on its node, each node bonded to both switches, and an application on the cluster."""
    sa, sb = add(admin, "sw-leaf-a", kind="Switch"), add(admin, "sw-leaf-b", kind="Switch")
    cl = add(admin, "ahv-prod")
    nodes = [add(admin, f"ahv-p{i}", part=cl, net=[vs("vs0", (sa, f"Ethernet1/{i}"), (sb, f"Ethernet1/{i}"))]) for i in (1, 2, 3)]
    cvms = [add(admin, f"cvm-p{i}", [n], part=cl) for i, n in enumerate(nodes, 1)]
    change(admin, cl, groups=[{"ids": cvms, "need": 2, "k": "stop"}])
    app = add(admin, "k8s-prod", [cl])
    return {"sa": sa, "sb": sb, "cl": cl, "nodes": nodes, "cvms": cvms, "app": app}


def test_parts_groups_and_network_are_kept(admin, user, lab):
    for who in (admin, user):
        p = parts(who)
        # 1.8a: with the switches its nodes use, each one with limits since every node has a NIC on both
        assert p["ahv-prod"]["deps"] == [{"id": lab["sa"], "k": "limit"}, {"id": lab["sb"], "k": "limit"}, {"ids": lab["cvms"], "need": 2, "k": "stop"}] or \
            sorted(p["ahv-prod"]["deps"], key=str) == sorted([{"id": lab["sa"], "k": "limit"}, {"id": lab["sb"], "k": "limit"}, {"ids": lab["cvms"], "need": 2, "k": "stop"}], key=str)
        assert p["cvm-p1"]["part"] == p["ahv-p1"]["part"] == lab["cl"] and p["k8s-prod"]["part"] == ""
        assert p["ahv-p2"]["net"] == [vs("vs0", (lab["sa"], "Ethernet1/2"), (lab["sb"], "Ethernet1/2"))]
    log = [x for x in audit() if "Component changed ahv-prod" in x][0]
    assert "Needs 2 of: cvm-p1, cvm-p2, cvm-p3." in log
    log = [x for x in audit() if "Component added ahv-p1" in x][0]
    assert "Part of: ahv-prod. vs0, Active-backup: eth0 to sw-leaf-a Ethernet1/1, eth1 to sw-leaf-b Ethernet1/1." in log


def test_what_does_not_exist_is_left_out_and_need_is_kept_in_range(admin, lab):
    change(admin, lab["cl"], groups=[{"ids": lab["cvms"][:2] + ["nope", lab["cvms"][0], lab["cl"]], "need": 5, "k": "limit"}, {"ids": ["nope"], "need": 1}],
           net=[vs("vs0", (lab["sa"], "Ethernet1/9"), ("nope", "Ethernet1/9"), (lab["cl"], "x"))])
    p = parts(admin)["ahv-prod"]
    assert [d for d in p["deps"] if "ids" in d] == [{"ids": lab["cvms"][:2], "need": 2, "k": "limit"}]
    assert [n["sw"] for n in p["net"][0]["nics"]] == [lab["sa"]]


@pytest.mark.parametrize("more, words", [
    ({"part": "nope"}, "does not exist"),
    ({"net": [vs("vs0", mode="Round robin")]}, "Unknown bond mode"),
    ({"net": [vs("vs0"), vs("vs0")]}, "same name"),
    ({"groups": [{"ids": [], "need": 0}]}, ""),
])
def test_wrong_values_are_refused(admin, lab, more, words):
    r = change(admin, lab["app"], **more)
    assert r.status_code in (400, 422) and words in r.text


def test_one_level_of_parts_only(admin, lab):
    r = change(admin, lab["app"], part=lab["nodes"][0])
    assert r.status_code == 400 and "ahv-p1 is itself part of another component" in r.text
    r = change(admin, lab["cl"], part=lab["app"])
    assert r.status_code == 400 and "Other components are part of this one" in r.text
    r = change(admin, lab["cl"], part=lab["cl"])
    assert r.status_code == 400  # not itself


def test_deleting_a_member_or_a_switch_cleans_up(admin, lab):
    admin.delete(f"/api/components/{lab['cvms'][2]}")
    admin.delete(f"/api/components/{lab['sb']}")
    p = parts(admin)
    assert sorted(p["ahv-prod"]["deps"], key=str) == sorted([{"id": lab["sa"], "k": "stop"}, {"ids": lab["cvms"][:2], "need": 2, "k": "stop"}], key=str)  # leaf B is gone: leaf A alone
    assert [n["sw"] for n in p["ahv-p1"]["net"][0]["nics"]] == [lab["sa"]]
    admin.delete(f"/api/components/{lab['cvms'][1]}")
    assert [d for d in parts(admin)["ahv-prod"]["deps"] if "ids" in d] == [{"ids": lab["cvms"][:1], "need": 1, "k": "stop"}]  # never more than what is left
    admin.delete(f"/api/components/{lab['cl']}")
    assert parts(admin)["ahv-p1"]["part"] == "" and parts(admin)["cvm-p1"]["part"] == ""


def test_a_hidden_cluster_keeps_its_rule_for_users(admin, user, lab):
    change(admin, lab["cl"], restricted=True)
    seen = user.get("/api/state").text
    assert "ahv-prod" not in seen and lab["cl"] not in seen
    p = parts(user)
    assert p["cvm-p1"]["part"] == ""  # it belongs to something hidden
    assert [d for d in p["k8s-prod"]["deps"] if "ids" in d] == [{"ids": lab["cvms"], "need": 2, "k": "stop"}]  # what it needs through the hidden cluster


def test_a_hidden_node_passes_its_network_on(admin, user, lab):
    change(admin, lab["nodes"][0], restricted=True)
    change(admin, lab["sb"], restricted=True)
    p = parts(user)
    assert p["cvm-p1"]["deps"] == [{"ids": [lab["sa"]], "need": 1, "k": "stop"}]  # its node is hidden: the CVM needs the node's switch
    assert [n["sw"] for n in p["ahv-p2"]["net"][0]["nics"]] == [lab["sa"]]
    assert lab["sb"] not in user.get("/api/state").text


def test_a_backup_and_a_copy_hold_them(admin, lab):
    before, data = admin.state()["elements"], dbmove.backup(db.db.engine, "a long password")
    admin.delete(f"/api/components/{lab['cl']}")
    dbmove.restore(db.db.engine, data, "a long password")
    from conftest import _as
    assert _as("alice").state()["elements"] == before


def test_version_1_0b_is_upgraded_without_losing_anything(admin):
    """A 1.0b database (revision 0005) with a map gets the new columns, empty, and keeps its links."""
    from alembic import command
    from conftest import URL, erase
    from sqlalchemy import text
    db.db.engine.dispose()
    erase()
    engine = db.make_engine(URL)
    with engine.begin() as c:
        command.upgrade(db._alembic(c), "0005")
        c.execute(text("INSERT INTO element (id, name, kind, descr, env, fqdns, ips, restricted, everything) VALUES ('e1', 'ahv-prod', 'AHV cluster', '', '', '[]', '[]', false, ''), ('e2', 'k8s-prod', 'Kubernetes', '', '', '[]', '[]', false, '')"))
        c.execute(text("INSERT INTO dependency (element_id, needs_id, kind) VALUES ('e2', 'e1', 'stop')"))
    db.migrate(engine)
    with engine.connect() as c:
        assert db.revision(engine) == db.newest_revision() == "0022"
        assert [tuple(r) for r in c.execute(text("SELECT name, part, groups, net FROM element ORDER BY name"))] == [("ahv-prod", None, [], []), ("k8s-prod", None, [], [])]
        assert c.scalar(text("SELECT count(*) FROM dependency")) == 1
    engine.dispose()
