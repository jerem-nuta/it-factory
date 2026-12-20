"""2.6a: many VMs, subnets and Prism Centrals: what is read once, what is kept in memory, what is read at the same time."""

import pytest
from conftest import sql
from sqlalchemy import event

from itfactory import db, prism, vmlists
from itfactory.core import put_setting
from itfactory.tables import Element, Subnet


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
    asked()
    before = asked()
    with db.session() as s:
        for i in range(1, 60):
            lo = 168361984 + 256 * i
            s.add(Subnet(name=f"net-{i}", cidr=f"10.9.{i}.0/24", lo=lo, hi=lo + 255, gw=f"10.9.{i}.1", vlan=str(10 + i), who="all"))
        s.commit()
    assert asked() == before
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
