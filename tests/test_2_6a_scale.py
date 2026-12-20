"""2.6a: many VMs, subnets and Prism Centrals: what is read once, what is kept in memory, what is read at the same time."""

import threading
import time

import pytest
from conftest import audit, sql
from sqlalchemy import event, select

from itfactory import db, memo, pace, prism, state, tasks, vmlists
from itfactory.core import get_setting, put_setting, settings_at_once
from itfactory.tables import Element, IpAddress, Subnet


def vm(n, **kw):
    return {"n": n, "id": f"id-{n}", "p": "ON", "h": "AHV", "cpu": 2, "mem": 1 << 30, "ips": [], "o": "", "pj": "", "subs": [], "cats": [], "host": "", "nics": [], "d": []} | kw


def cluster(s, name, vms):
    e = Element(name=name, kind="AHV cluster", env="Production", ips=[])
    s.add(e)
    s.flush()
    put_setting(s, prism.vms_key(e), {"at": "2026-12-20T10:00+00:00", "pc": "pc-1", "cluster": name, "vms": vms})
    return e.id


class Queries:
    """What PostgreSQL is asked while a block runs."""

    def __enter__(self):
        self.said = []
        event.listen(db.db.engine, "before_cursor_execute", self._one)
        return self

    def __exit__(self, *_):
        event.remove(db.db.engine, "before_cursor_execute", self._one)

    def _one(self, _c, _cur, statement, *_):
        self.said.append(statement)

    def lists(self):
        """The readings of whole VM lists."""
        return [q for q in self.said if "setting.value" in q and "xmin" in q]


def test_state_does_not_read_more_with_more_subnets(admin):
    """2.5g read every component twice for each subnet: 300 subnets took 5.7 seconds."""
    def asked():
        with Queries() as q:
            assert admin.get("/api/state").status_code == 200
        return len(q.said)
    with db.session() as s:
        s.add(Element(name="ndb-1", kind="NDB", meta={"ndb": {"url": "https://ndb.lab.test"}}))
        s.add(Subnet(name="net-0", cidr="10.9.0.0/24", lo=168361984, hi=168362239, gw="10.9.0.1", vlan="10", who="all"))
        s.commit()
    before = asked()  # the subnets are made here, and made again after the change below
    with db.session() as s:
        for i in range(1, 60):
            lo = 168361984 + 256 * i
            s.add(Subnet(name=f"net-{i}", cidr=f"10.9.{i}.0/24", lo=lo, hi=lo + 255, gw=f"10.9.{i}.1", vlan=str(10 + i), who="all"))
        s.commit()
    assert asked() <= before
    assert len(admin.state()["subnets"]) == 60


def test_the_lists_are_read_once_until_a_reading_changes_them(admin):
    with db.session() as s:
        a, b = cluster(s, "anna", [vm("web-1")]), cluster(s, "bertha", [vm("db-1")])
        s.commit()
    with Queries() as q:
        assert [v["n"] for v in admin.get("/api/vms/find?q=-1").json()["vms"]] == ["db-1", "web-1"]
        admin.get("/api/map/world")
        admin.get("/api/backups")
    assert len(q.lists()) == 1
    with db.session() as s:
        put_setting(s, prism.vms_key(a), {"at": "2026-12-20T16:00+00:00", "vms": [vm("web-1"), vm("web-2")]})
        s.commit()
    with Queries() as q:
        assert [v["n"] for v in admin.get("/api/vms/find?q=web").json()["vms"]] == ["web-1", "web-2"]
        assert len(admin.get(f"/api/clusters/{b}/vms").json()["vms"]) == 1
    assert len(q.lists()) == 1
    sql("DELETE FROM setting WHERE key = :k", k=f"vms:{a}")
    assert admin.get("/api/vms/find?q=web").json()["vms"] == []
    with db.session() as s:
        assert set(vmlists.every(s)) == {b} == set(vmlists._kept)


def test_what_is_not_saved_yet_is_seen_by_its_own_session_only():
    with db.session() as s:
        a = cluster(s, "anna", [vm("web-1")])
        s.commit()
    with db.session() as mine, db.session() as other:
        assert len(vmlists.one(other, a).vms) == 1
        put_setting(mine, prism.vms_key(a), {"at": "x", "vms": [vm("web-1"), vm("web-2")]})
        assert [v["n"] for v in vmlists.one(mine, a).vms] == ["web-1", "web-2"]
        assert len(vmlists.one(other, a).vms) == 1
        mine.rollback()
        assert len(vmlists.one(mine, a).vms) == 1 == len(vmlists.one(other, a).vms)
    with db.session() as s:
        assert vmlists.one(s, "nothing").vms == [] and vmlists.one(s, "nothing").at == ""


def test_the_reference_of_a_vm(admin):
    with db.session() as s:
        a = cluster(s, "anna", [vm("web-1"), vm("old") | {"id": ""}])
        s.commit()
        assert [r for r, _v in vmlists.one(s, a).rows] == [f"v:{a}:id-web-1", f"v:{a}:old"]


@pytest.mark.parametrize("who", ["admin", "user"])
def test_nothing_read_yet(who, request):
    b = request.getfixturevalue(who)
    for path in ("/api/map/world", "/api/backups", "/api/dr", "/api/storage", "/api/vms/find?q=a"):
        assert b.get(path).status_code == 200, path


# ---------- a reading: several calls at a time, several Prism Centrals at a time

class Slow:
    """A source whose calls overlap: how many at the most, at the same time."""

    def __init__(self, total=0, busy=()):
        self.total, self.busy, self.now, self.most, self.n, self.lock = total, set(busy), 0, 0, 0, threading.Lock()

    def __call__(self, path, body=None):
        with self.lock:
            self.n, self.now = self.n + 1, self.now + 1
            n, self.most = self.n, max(self.most, self.now)
        time.sleep(0.01)
        with self.lock:
            self.now -= 1
        if n in self.busy:
            return 429, {}
        if "$page=" not in path:
            return 200, {}
        page = int(path.split("$page=")[1].split("&")[0])
        rows = [{"extId": f"x{i}"} for i in range(page * 100, min(self.total, page * 100 + 100))]
        return 200, {"data": rows, "metadata": {"totalAvailableResults": self.total}}


@pytest.mark.parametrize("at", [1, 2, 4, 8])
def test_a_long_list_is_read_several_pages_at_a_time(at):
    src = Slow(2043)
    get = pace.Calls(src, at=at)
    rows = prism._pages(get, "/list")
    assert [r["extId"] for r in rows] == [f"x{i}" for i in range(2043)]  # whole, once each, in order
    assert src.n == 21 and src.most == at and get.lists["/list"] == {"n": 2043, "of": 2043, "cut": ""}


def test_a_list_cut_in_its_middle_is_said_cut():
    src = Slow(900)
    get = pace.Calls(lambda p, b=None: (403, {}) if "$page=5&" in p else src(p, b), at=4)
    assert len(prism._pages(get, "/list")) == 500
    assert get.lists["/list"]["cut"] == "Prism Central answered 403" and get.lists["/list"]["of"] == 900


def test_half_as_many_calls_when_it_is_busy_then_up_again(monkeypatch):
    monkeypatch.setattr(pace, "sleep", lambda s: None)
    src = Slow(busy={3, 4})
    get = pace.Calls(src, at=8)
    assert get.many(lambda i: get(f"/{i}")[0], range(200)) == [200] * 200
    assert get.again == 2 and get.low in (2, 4) and get.room > get.low and src.most <= 8
    alone = pace.Calls(Slow(busy={1, 2}), at=1)
    assert alone("/a")[0] == 200 and alone.low == alone.room == 1


def test_the_lists_of_a_prism_central_share_its_calls():
    w = Slow(250)
    prism.inventory(pace.Calls(w, at=6), ["c1"])
    assert 1 < w.most <= 6
    w = Slow(250)
    prism.inventory(pace.Calls(w, at=1), ["c1"])
    assert w.most == 1


def test_several_sources_at_a_time_and_one_that_fails(monkeypatch):
    monkeypatch.setattr(tasks, "BEAT", 0.05)
    said, done, now_, most, lock = [], [], [0], [0], threading.Lock()
    monkeypatch.setattr(tasks, "beat_all", lambda ids: said.append(list(ids)))

    def run(t, i):
        with lock:
            now_[0] += 1
            most[0] = max(most[0], now_[0])
        time.sleep(0.15)
        with lock:
            now_[0] -= 1
            done.append(i)
        if i == 2:
            raise RuntimeError("this one fails")
    tasks.side_by_side([(f"t{i}", i) for i in range(8)], run, "test-reading")
    tasks.side_by_side([], run, "nothing")
    end = time.monotonic() + 5
    while len(done) < 8 and time.monotonic() < end:
        time.sleep(0.02)
    assert sorted(done) == list(range(8)) and most[0] == tasks.SOURCES
    assert ["t5", "t6", "t7"] in said  # those that wait are said alive


def test_one_reading_writes_at_a_time():
    order = []
    with db.session() as a:
        tasks.alone(a)

        def other():
            with db.session() as b:
                tasks.alone(b)
                order.append("other")
        t = threading.Thread(target=other)
        t.start()
        time.sleep(0.2)
        order.append("first")
        a.commit()
        t.join(5)
    assert order == ["first", "other"]


def test_calls_at_a_time_is_chosen_on_the_prism(admin, monkeypatch):
    asked = []
    monkeypatch.setattr(prism, "read", lambda *a, **kw: asked.append(kw["at"]) or {"kind": "pc", "clusters": [], "hosts": [], "entities": [], "lists": {}, "took": 14.2, "calls": 231,
                                                                                 "again": 3, "at": kw["at"], "low": 2})
    acc = admin.post("/api/accounts", json={"name": "svc-prism-ro", "desc": "", "passwords": {"": "Prism-Passw0rd"}}).json()["id"]
    pc = admin.post("/api/components", json={"name": "pc-1", "kind": "Prism Central", "env": "Production"}).json()["id"]
    body = {"url": "https://pc-1.lab.test:9440", "acc": acc, "env": "", "on": True, "add": False}
    assert admin.put(f"/api/components/{pc}/prism", json=body).json()["ok"] is True
    assert admin.put(f"/api/components/{pc}/prism", json=body | {"atOnce": 8}).json()["ok"] is True
    assert admin.put(f"/api/components/{pc}/prism", json=body).json()["ok"] is True  # not said: as it was
    assert asked == [4, 8, 8]
    assert admin.put(f"/api/components/{pc}/prism", json=body | {"atOnce": 5}).status_code == 400
    meta = next(e for e in admin.state()["elements"] if e["id"] == pc)["meta"]["prism"]
    assert meta["atOnce"] == 8 and meta["did"] == {"took": 14.2, "calls": 231, "again": 3, "at": 8, "low": 2}
    assert any("8 calls at a time" in line for line in audit())


# ---------- Network, VMs, All clusters: 200 at a time

def big():
    net = {"name": "prod-web", "vlan": "121", "cidr": "10.9.1.0/24", "type": "VLAN"}
    other = {"name": "prod-db", "vlan": "122", "cidr": "10.9.2.0/24", "type": "VLAN"}
    with db.session() as s:
        a = cluster(s, "anna", [vm(f"web-{i:03d}", ips=[f"10.9.1.{i % 250}"], subs=[net], pj="ERP", o="claire@lab.test", ost=["Linux", "Rocky Linux 10"]) for i in range(250)])
        b = cluster(s, "bertha", [vm("db-001", ips=["10.9.2.4"], subs=[net, other], p="OFF"), vm("Web-000", pj="CRM")])
        c = cluster(s, "hidden", [vm("secret-1")])
        s.get(Element, c).restricted = True
        s.commit()
    return a, b


def test_all_clusters_by_pages(admin, user):
    _a, b = big()
    d = admin.get("/api/vms").json()
    assert (d["every"], d["found"], d["rows"], d["page"], d["pages"], d["clusters"]) == (253, 253, 253, 1, 2, 3)
    assert d["sources"] == ["pc-1"] and d["oldest"] == "2026-12-20T10:00+00:00" and d["on"] == 252 and d["groups"] == []
    assert len(d["vms"]) == 200 and d["vms"][0]["n"] == "db-001" and d["vms"][0]["subs"] == ["prod-web (VLAN 121)", "prod-db (VLAN 122)"]
    last = admin.get("/api/vms?page=99").json()  # past the end: the last page
    assert last["page"] == 2 and len(last["vms"]) == 53 and not {x["n"] for x in d["vms"]} & {x["n"] for x in last["vms"]} - {"web-000"}
    u = user.get("/api/vms?q=secret").json()  # a cluster for admins only is not counted, nor found
    assert (u["every"], u["found"], u["vms"]) == (252, 0, [])
    assert admin.get("/api/vms?q=secret").json()["found"] == 1
    assert admin.get(f"/api/clusters/{b}/vms/{d['vms'][0]['id']}").status_code == 200  # each one opens


@pytest.mark.parametrize(("q", "n"), [("10.9.2.", 1), ("ERP", 250), ("claire", 250), ("rocky", 250), ("prod-db", 1), ("WEB-000", 2), ("nothing like it", 0)])
def test_all_clusters_search(admin, q, n):
    big()
    assert admin.get("/api/vms", params={"q": q}).json()["found"] == n


def test_all_clusters_by_group(admin):
    big()
    d = admin.get("/api/vms?by=subnet").json()
    assert d["found"] == 253 and d["rows"] == 254  # db-001 is in its two subnets
    assert d["vms"][0]["g"] == "prod-db (VLAN 122)"
    assert d["groups"][0] == {"name": "prod-db (VLAN 122)", "n": 1, "on": 0, "cidr": "10.9.2.0/24"}
    assert d["groups"][1] == {"name": "prod-web (VLAN 121)", "n": 251, "on": 250, "cidr": "10.9.1.0/24"}
    assert [g["name"] for g in admin.get("/api/vms?by=subnet&page=2").json()["groups"]] == ["prod-web (VLAN 121)", "No subnet"]  # no subnet last
    assert [g["name"] for g in admin.get("/api/vms?by=project&q=web-000").json()["groups"]] == ["CRM", "ERP"]
    assert admin.get("/api/vms?by=colour").status_code == 400


def test_all_clusters_before_any_reading(user, anyone):
    d = user.get("/api/vms").json()
    assert d["every"] == 0 and d["vms"] == [] and d["pages"] == 1 and d["oldest"] == ""
    assert anyone.get("/api/vms").status_code == 401


# ---------- made once for everyone who sees the same (memo.py)

def made(monkeypatch):
    """How many times the components and the subnets are made."""
    n = {"components": 0, "subnets": 0}
    for name in n:
        f = getattr(state, "_" + name)
        monkeypatch.setattr(state, "_" + name, lambda *a, f=f, name=name: n.__setitem__(name, n[name] + 1) or f(*a))
    return n


def net_(s, i, **kw):
    lo = 168361984 + 256 * i
    s.add(Subnet(**{"name": f"net-{i}", "cidr": f"10.9.{i}.0/24", "lo": lo, "hi": lo + 255, "gw": f"10.9.{i}.1", "vlan": str(10 + i), "who": "all", "right": "take"} | kw))


def test_made_once_then_again_after_a_change(admin, user, carol, monkeypatch):
    with db.session() as s:
        for i in range(3):
            net_(s, i)
        s.add(Element(name="sw-1", kind="Switch"))
        s.commit()
    n = made(monkeypatch)
    for b in (admin, user, carol, admin, user, carol):
        st = b.state()
        assert len(st["subnets"]) == 3 and [e["name"] for e in st["elements"]] == ["sw-1"]
    assert n == {"components": 2, "subnets": 1}  # an admin sees the place of a component: not the same answer
    assert {x["my"] for x in admin.state()["subnets"]} == {"manage"} and {x["my"] for x in user.state()["subnets"]} == {"take"}
    sid = user.state()["subnets"][0]["id"]
    with db.session() as s:
        s.add(IpAddress(subnet_id=sid, ip="10.9.0.20", host="web-1", fqdn="", fn="", owner=""))
        s.commit()
    assert [i["host"] for i in user.state()["subnets"][0]["ips"]] == ["web-1"]
    sql("UPDATE element SET name = 'sw-2'")
    assert [e["name"] for e in user.state()["elements"]] == ["sw-2"] == [e["name"] for e in admin.state()["elements"]]
    sql("DELETE FROM element")
    assert user.state()["elements"] == []


def test_each_person_keeps_their_own_subnets_and_components(admin, user, carol):
    from conftest import DIR
    with db.session() as s:
        net_(s, 0)
        net_(s, 1, who="user", person="bob@lab.test", right="manage")
        net_(s, 2, who="group", groups=[f"{DIR}|Network"])
        e = Element(name="hidden-sw", kind="Switch", restricted=True)
        s.add_all([e, Element(name="sw-1", kind="Switch")])
        s.commit()
    see = lambda b: sorted((x["name"], x["my"]) for x in b.state()["subnets"])  # noqa: E731
    for _ in range(2):
        assert see(admin) == [("net-0", "manage"), ("net-1", "manage"), ("net-2", "manage")]
        assert see(user) == [("net-0", "take"), ("net-1", "manage")]
        assert see(carol) == [("net-0", "take"), ("net-2", "take")]
        assert [e["name"] for e in admin.state()["elements"]] == ["hidden-sw", "sw-1"]
        assert [e["name"] for e in user.state()["elements"]] == ["sw-1"] == [e["name"] for e in carol.state()["elements"]]
    sql("UPDATE element SET restricted = false")
    assert len(user.state()["elements"]) == 2


def test_a_change_not_saved_is_not_given_to_the_others():
    with db.session() as a, db.session() as b:
        say = lambda s: memo.once(s, "test", "k", ("element",), lambda: sorted(s.scalars(select(Element.name))))  # noqa: E731
        assert say(a) == say(b) == []
        a.add(Element(name="sw-1", kind="Switch"))
        assert say(a) == ["sw-1"] and say(b) == []
        a.rollback()
        assert say(a) == [] == say(b)
        a.add(Element(name="sw-2", kind="Switch"))
        a.commit()
        b.rollback()
        assert say(b) == ["sw-2"]


def test_not_too_many_are_kept():
    with db.session() as s:
        for i in range(memo.MOST + 20):
            memo.once(s, "many", i, ("element",), lambda i=i: [i])
        assert len(memo._made["many"]) == memo.MOST


def test_settings_in_one_question(admin):
    with Queries() as q:
        admin.get("/api/state")
    assert sum("FROM setting" in x and "setting.key =" in x for x in q.said) == 0
    with db.session() as s, settings_at_once(s):
        assert get_setting(s, "not-there", {"a": 1}) == {"a": 1}
        put_setting(s, "not-there", {"b": 2})
        assert get_setting(s, "not-there", {"a": 1}) == {"a": 1, "b": 2}


# ---------- the answers, written in their own thread (answer.py)

def test_an_answer_is_what_fastapi_would_write():
    import datetime as dt
    import json

    from fastapi.encoders import jsonable_encoder

    from itfactory import answer
    x = {"a": [1, 2.5, None, True, "é ☃"], "when": dt.datetime(2026, 12, 20, 18, 0, tzinfo=dt.timezone.utc), "set": {3}, "t": (1, 2), 5: "five"}
    assert json.loads(answer.write(x).body) == json.loads(json.dumps(jsonable_encoder(x)))
    assert answer.write({(1, 2): "a key JSON has not"}) is None and answer.write([float("nan")]) is None


def test_signing_in_still_sets_its_cookie(anyone):
    r = anyone.login("bob")
    assert "httponly" in r.headers["set-cookie"].lower() and r.headers["content-type"].startswith("application/json")
    out = anyone.post("/api/logout")
    assert "max-age=0" in out.headers["set-cookie"].lower() or "expires" in out.headers["set-cookie"].lower()


@pytest.mark.parametrize("data", [b"[]", b"{}", b'{"a": [1]}', b"null", b"12", '"x"', b"[ ]"])
def test_json_columns(data):
    import json
    assert db.from_json(data) == json.loads(data)
    assert db.from_json(b"[]") is not db.from_json(b"[]")  # each row its own: one is changed, not the others
