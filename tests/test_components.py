"""The dependency map: everyone looks, admins change, and nothing hidden shows through."""

import pytest
from conftest import URL, audit, sql, whole_database
from itfactory import db, dbmove, state


def add(admin, name, needs=(), used=(), **more):
    link = lambda x: {"id": x[0], "k": x[1]} if isinstance(x, tuple) else {"id": x, "k": "stop"}  # noqa: E731
    r = admin.post("/api/components", json={"name": name, "kind": "Application", "needs": [link(x) for x in needs], "used": [link(x) for x in used], **more})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def parts(who):
    return {e["name"]: e for e in who.state()["elements"]}


def links(who):
    s = who.state()["elements"]
    name = {e["id"]: e["name"] for e in s}
    return {e["name"]: {name[d["id"]]: d["k"] for d in e["deps"]} for e in s}


def change(admin, i, **more):
    every = admin.state()["elements"]
    e = next(x for x in every if x["id"] == i)
    more = {"used": [{"id": o["id"], "k": d["k"]} for o in every for d in o["deps"] if d.get("id") == i]} | more  # as the page sends it: both sides
    body = {k: e[k] for k in ("name", "kind", "desc", "env", "fqdns", "ips", "restricted", "all", "part", "net")} | {"needs": [d for d in e["deps"] if "id" in d], "groups": [d for d in e["deps"] if "ids" in d]} | more
    return admin.put(f"/api/components/{i}", json=body)


def test_everyone_sees_the_map_with_its_addresses(admin, user):
    net = add(admin, "Core network", kind="Network", fqdns=["SW01.lab.test", "sw01.lab.test"], ips=["10.0.0.2", "fd00:0:0::1"])
    add(admin, "Cluster", [net], kind="AHV cluster", desc="Production", env="Production", all="limit")
    for who in (admin, user):
        p = parts(who)
        where = {"place": "", "u": None, "uh": 1} if who is admin else {}  # 2.3c: where it is, for admins only; its team for everyone
        assert p["Core network"] | {"id": ""} == {"id": "", "name": "Core network", "kind": "Network", "desc": "", "env": "", "fqdns": ["sw01.lab.test"], "ips": ["10.0.0.2", "fd00::1"], "restricted": False, "all": "", "part": "", "net": [], "access": [], "deps": [],
                                                   "roles": {}, "ranges": [], "nets": [], "meta": {}, "team": ""} | where
        assert p["Cluster"]["desc"] == "Production" and p["Cluster"]["env"] == "Production" and p["Cluster"]["all"] == "limit"
        assert links(who) == {"Core network": {}, "Cluster": {"Core network": "stop"}}


def test_only_admins_change_it(admin, user):
    i = add(admin, "A")
    body = {"name": "B", "kind": "x"}
    assert user.post("/api/components", json=body).status_code == 403 and user.put(f"/api/components/{i}", json=body).status_code == 403 and user.delete(f"/api/components/{i}").status_code == 403
    assert list(parts(admin)) == ["A"]


def test_links_in_both_directions(admin):
    a, b, c = add(admin, "A"), add(admin, "B"), add(admin, "C")
    m = add(admin, "Middle", [a, (b, "limit")], [(c, "limit")])
    assert links(admin) == {"A": {}, "B": {}, "C": {"Middle": "limit"}, "Middle": {"A": "stop", "B": "limit"}}
    assert change(admin, m, needs=[{"id": b, "k": "stop"}], used=[{"id": a, "k": "stop"}]).status_code == 200
    assert links(admin) == {"A": {"Middle": "stop"}, "B": {}, "C": {}, "Middle": {"B": "stop"}}
    assert change(admin, b, needs=[{"id": m, "k": "stop"}]).status_code == 200  # B and Middle: "used" was not sent, so only what B needs is kept
    assert links(admin)["B"] == {"Middle": "stop"}


def test_a_link_to_itself_or_to_nothing_is_ignored(admin):
    i = add(admin, "A")
    assert change(admin, i, needs=[{"id": i, "k": "stop"}, {"id": "0" * 16, "k": "stop"}], used=[{"id": i, "k": "stop"}]).status_code == 200
    assert links(admin) == {"A": {}}


def test_two_that_need_each_other_are_accepted(admin):
    a = add(admin, "A")
    b = add(admin, "B", [a], [a])
    assert links(admin) == {"A": {"B": "stop"}, "B": {"A": "stop"}} and b


@pytest.mark.parametrize("wrong,code", [({"name": "  "}, 400), ({"name": ""}, 400), ({"name": "x" * 81}, 400), ({"fqdns": ["web01"]}, 400), ({"fqdns": ["10.0.0.1"]}, 400), ({"fqdns": ["<b>.lab.test"]}, 400),
                                        ({"ips": ["10.0.0.300"]}, 400), ({"ips": ["web01.lab.test"]}, 400), ({"all": "maybe"}, 400), ({"needs": [{"id": "x", "k": "maybe"}]}, 400), ({"ips": ["10.0.0.1"] * 61}, 400)])
def test_wrong_values_are_refused(admin, wrong, code):
    assert admin.post("/api/components", json={"name": "A", "kind": "x"} | wrong).status_code == code
    assert parts(admin) == {}


def test_an_unknown_environment_is_left_out(admin):
    add(admin, "A", env="Mars")
    assert parts(admin)["A"]["env"] == ""


def test_names_are_unique(admin):
    i = add(admin, "GitLab")
    assert admin.post("/api/components", json={"name": " gitlab ", "kind": "x"}).status_code == 409
    j = add(admin, "Harbor")
    assert change(admin, j, name="GITLAB").status_code == 409 and change(admin, i, name="GITLAB").status_code == 200


def test_what_no_longer_exists(admin):
    assert admin.put("/api/components/" + "0" * 16, json={"name": "A", "kind": "x"}).status_code == 404 and admin.delete("/api/components/" + "0" * 16).status_code == 404


# ---------- hidden components

def test_a_hidden_component_is_never_named_to_a_user(admin, user):
    low = add(admin, "Low")
    secret = add(admin, "Top-Secret-Box", [low], restricted=True, fqdns=["hidden.lab.test"], ips=["10.9.9.9"], desc="Hidden-Text")
    add(admin, "High", [secret])
    i = admin.post("/api/subnets", json={"name": "N", "cidr": "10.1.0.0/24", "els": [secret, low], "ranges": [{"type": "ipam", "from": "10.1.0.5", "to": "10.1.0.9", "el": secret}]}).json()["id"]
    seen = user.get("/api/state").text
    for word in ("Top-Secret-Box", "hidden.lab.test", "10.9.9.9", "Hidden-Text", secret):
        assert word not in seen, word
        assert word in admin.get("/api/state").text
    assert links(user) == {"High": {"Low": "stop"}, "Low": {}}  # what it connects stays connected
    s = user.state()["subnets"][0]
    assert s["id"] == i and s["els"] == [low] and s["ranges"][0]["el"] == ""


def test_hidden_links_keep_their_strength(admin, user):
    a = add(admin, "A")
    h1 = add(admin, "H1", [a], restricted=True)
    h2 = add(admin, "H2", [(h1, "limit")], restricted=True)
    change(admin, h1, needs=[{"id": a, "k": "stop"}, {"id": h2, "k": "stop"}], used=[{"id": h2, "k": "limit"}])  # a loop between two hidden ones
    add(admin, "B", [h2])
    add(admin, "C", [h1, h2])
    assert links(user) == {"A": {}, "B": {"A": "limit"}, "C": {"A": "stop"}}


def test_the_same_rule_on_paper():
    links_ = {"a": {"h": "limit"}, "h": {"b": "stop", "a": "stop"}, "c": {"h": "stop", "b": "limit"}}
    assert state.needs("a", links_, {"h"}) == {"b": "limit"} and state.needs("c", links_, {"h"}) == {"b": "stop", "a": "stop"} and state.needs("a", links_, set()) == {"h": "limit"}


def test_a_manager_cannot_reach_a_hidden_component(admin, user):
    secret, plain = add(admin, "Secret", restricted=True), add(admin, "Plain")
    i = admin.post("/api/subnets", json={"name": "N", "cidr": "10.1.0.0/24", "who": "user", "user": "bob@lab.test", "right": "manage", "els": [plain]}).json()["id"]
    body = {"name": "N", "cidr": "10.1.0.0/24", "els": [plain, secret]}
    assert user.put(f"/api/subnets/{i}", json=body).status_code == 200
    assert admin.state()["subnets"][0]["els"] == [plain]
    assert user.post("/api/elements", json={"name": "secret", "kind": "Other"}).status_code == 403  # nor find out that the name exists
    assert admin.put(f"/api/subnets/{i}", json=body | {"who": "user", "user": "bob@lab.test", "right": "manage"}).status_code == 400
    r = change(admin, plain, restricted=True)
    assert r.status_code == 409 and "N" in r.json()["error"]


# ---------- together with the network

def test_what_subnets_use_is_on_the_map(admin, carol):
    n = admin.post("/api/subnets", json={"name": "N", "cidr": "10.1.0.0/24", "who": "user", "user": "carol@lab.test", "right": "manage"}).json()["id"]
    new = {"name": "Carol's box", "kind": "Application"}
    assert carol.post("/api/elements", json=new).status_code == 403  # only admins add to the map, even for her own subnet
    i = admin.post("/api/elements", json=new).json()["id"]
    assert admin.post("/api/elements", json=new | {"name": " carol's BOX "}).json()["id"] == i and admin.post("/api/elements", json=new | {"name": " "}).status_code == 400
    nowhere = lambda x: {k: v for k, v in x.items() if k not in ("place", "u", "uh")}  # noqa: E731  2.3c: where it is, admins only
    assert parts(carol)["Carol's box"] == nowhere(parts(admin)["Carol's box"]) and parts(admin)["Carol's box"]["id"] == i
    assert carol.put(f"/api/subnets/{n}", json={"name": "N", "cidr": "10.1.0.0/24", "els": [i]}).status_code == 200 and admin.state()["subnets"][0]["els"] == [i]


def test_deleting_cleans_up(admin):
    a = add(admin, "A")
    b = add(admin, "B", [a])
    i = admin.post("/api/subnets", json={"name": "N", "cidr": "10.1.0.0/24", "els": [a, b], "ranges": [{"type": "ipam", "from": "10.1.0.5", "to": "10.1.0.9", "el": a}]}).json()["id"]
    r = admin.delete(f"/api/components/{a}")
    assert r.status_code == 409 and "IPAM" in r.json()["error"] and len(parts(admin)) == 2
    admin.put(f"/api/subnets/{i}", json={"name": "N", "cidr": "10.1.0.0/24", "els": [a, b]})
    assert admin.delete(f"/api/components/{a}").status_code == 200
    s = admin.state()
    assert [e["name"] for e in s["elements"]] == ["B"] and s["elements"][0]["deps"] == [] and s["subnets"][0]["els"] == [b] and sql("SELECT count(*) FROM dependency")[0][0] == 0


# ---------- records, and the database

def test_changes_are_recorded(admin):
    a = add(admin, "A")
    b = add(admin, "B", [(a, "limit")], ips=["10.0.0.1"])
    change(admin, b, needs=[])
    admin.delete(f"/api/components/{b}")
    log = [x for x in audit() if "Component" in x]
    assert log[1] == "alice@lab.test Component added B Application. Addresses: 10.0.0.1. Needs: A (limits). Used by: nothing" and "Component changed B" in log[2] and log[3].startswith("alice@lab.test Component deleted B")


def test_a_backup_holds_the_map(admin):
    a = add(admin, "A", fqdns=["a.lab.test"])
    add(admin, "B", [a])
    before, data = admin.state()["elements"], dbmove.backup(db.db.engine, "a long password")
    admin.delete(f"/api/components/{a}")
    dbmove.restore(db.db.engine, data, "a long password")
    from conftest import _as
    assert _as("alice").state()["elements"] == before


def test_version_1_0_is_upgraded_without_losing_anything(admin):
    """The tables of version 1.0, with content, become those of version 1.1."""
    from alembic import command
    from conftest import erase
    from sqlalchemy import text
    db.db.engine.dispose()
    erase()
    engine = db.make_engine(URL)
    with engine.begin() as c:
        command.upgrade(db._alembic(c), "0001")
        c.execute(text("INSERT INTO element (id, name, kind) VALUES ('e1', 'k8s-prod', 'Kubernetes')"))
    assert db.revision(engine) == "0001"
    db.migrate(engine)
    with engine.connect() as c:
        assert db.revision(engine) == db.newest_revision()
        assert tuple(c.execute(text("SELECT name, kind, descr, env, fqdns, ips, restricted, everything FROM element")).one()) == ("k8s-prod", "Kubernetes", "", "", [], [], False, "")
        assert c.scalar(text("SELECT count(*) FROM dependency")) == 0
    engine.dispose()


def test_nothing_is_left_of_a_deleted_component(admin):
    i = add(admin, "Gone-For-Good", fqdns=["gone.lab.test"])
    admin.delete(f"/api/components/{i}")
    sql("DELETE FROM audit")
    assert "Gone-For-Good" not in whole_database() and "gone.lab.test" not in whole_database()
