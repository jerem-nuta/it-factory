"""2.6b: a Prism Central that does not answer its own API is not read as a Prism Element, and the copies of nodes it made are removed.

Jerem, 20 December 2026, 20:43: "Also don't know why the prism central doesn't connected on the cluster and directly on the node". pc-blanchefleur had
six nodes and six CVMs of its own, copies of those of its cluster blanchefleur."""

import pytest
import test_1_9_prism as base
from conftest import audit, sql
from test_2_5a_adds import first, pc  # noqa: F401  the stand-in, by name

from itfactory import db, prism, web
from itfactory.tables import Dependency, Element

BOTH = base.PRISM_CENTRAL | base.PRISM_ELEMENT  # a Prism Central gives the older API too


@pytest.fixture
def central(monkeypatch):
    """A Prism Central whose own API answers what now says: 200, or an error."""
    says = {"v4": 200}

    def fetch(c, base_, path, auth, body=None):
        key = path.split("?")[0]
        if key.startswith("/api/") and says["v4"] != 200:
            return says["v4"], {}
        got = BOTH.get(key)
        return (404, {}) if got is None else (200, {"data": []} if "$page=" in path and "$page=0" not in path else got)
    monkeypatch.setattr(prism, "fetch", fetch)
    monkeypatch.setattr(web, "check_target", lambda url: None)
    monkeypatch.setattr("itfactory.pace.sleep", lambda s: None)
    return says


@pytest.mark.parametrize("st", [404, 500, 503])
def test_a_prism_central_is_never_read_as_a_prism_element(central, st):
    central["v4"] = st
    with pytest.raises(prism.Refused, match=f"Prism Central answered {st} to its first call: nothing was read"):
        prism.read("https://pc01:9440", "a", "b", "", central=True)
    assert prism.read("https://anna:9440", "a", "b", "")["kind"] == "pe"  # a cluster still is


def put(s, *rows):
    s.add_all([Element(**{"meta": {}, "ips": [], "roles": {}, "groups": [], "net": []} | r) for r in rows])
    s.flush()


def test_the_reading_changes_nothing_when_it_does_not_answer(admin, central):
    base.lab()
    acc = base.account(admin)
    r = admin.put("/api/components/pc/prism", json={"url": "https://pc01.lab.test:9440", "acc": acc, "env": "", "on": True, "add": True})
    assert r.status_code == 200, r.text
    n = sql("select count(*) from element")[0][0]
    central["v4"] = 500
    r = admin.post("/api/components/pc/prism/read").json()
    assert r["ok"] is False and "nothing changed" in str(r)
    assert sql("select count(*) from element")[0][0] == n and not sql("select id from element where part = 'pc'")


def lab_with_copies():
    """As his: the cluster with its nodes, and the Prism Central with copies of them, in its group of CVMs."""
    with db.session() as s:
        put(s, {"id": "pc", "name": "pc-blanchefleur", "kind": "Prism Central", "ips": ["10.1.0.5"], "meta": {"platform": "nutanix", "prism": {"url": "https://x:9440"}}},
            {"id": "cl", "name": "blanchefleur", "kind": "AHV cluster", "ips": ["10.1.0.6"]})
        for i in (1, 2, 3):
            put(s, {"id": f"n{i}", "name": f"blanchefleur-{i}", "kind": "Node", "part": "cl", "ips": [f"10.1.1.{i}"], "roles": {f"10.1.1.{i}": "AHV host"}, "meta": {"ext": f"h{i}"}},
                {"id": f"c{i}", "name": f"blanchefleur-{i}-cvm", "kind": "CVM", "part": "cl", "ips": [f"10.1.2.{i}"], "roles": {f"10.1.2.{i}": "CVM"}},
                {"id": f"xn{i}", "name": f"blanchefleur-{i}-pc-blanchefleur", "kind": "Node", "part": "pc", "ips": ["10.1.3.1"] if i == 1 else [], "roles": {"10.1.3.1": "IPMI"} if i == 1 else {}, "meta": {"ext": f"h{i}"}},
                {"id": f"xc{i}", "name": f"blanchefleur-{i}-pc-blanchefleur-cvm", "kind": "CVM", "part": "pc"})
        s.get(Element, "pc").groups = [{"ids": ["xc1", "xc2", "xc3"], "need": 2, "k": "stop"}]
        s.add_all([Dependency(element_id="pc", needs_id="cl", kind="stop"), Dependency(element_id="xc1", needs_id="xn1", kind="stop")])
        s.commit()


def test_the_copies_are_removed_and_the_cluster_keeps_its_nodes(admin, user):
    lab_with_copies()
    assert user.post("/api/components/pc/copies/remove").status_code == 403
    assert admin.post("/api/components/cl/copies/remove").status_code == 400
    r = admin.post("/api/components/pc/copies/remove")
    assert r.status_code == 200 and r.json()["removed"] == 6, r.text
    els = {e["id"]: e for e in admin.state()["elements"]}
    assert sorted(els) == ["c1", "c2", "c3", "cl", "n1", "n2", "n3", "pc"]
    assert sql("select groups, meta ? 'platform' from element where id = 'pc'") == [([], False)] and sql("select needs_id from dependency where element_id = 'pc'") == [("cl",)]
    assert els["n1"]["ips"] == ["10.1.1.1", "10.1.3.1"] and els["n1"]["roles"]["10.1.3.1"] == "IPMI"  # an address only the copy had
    assert any("Copies of nodes removed" in a and "blanchefleur-1-pc-blanchefleur" in a for a in audit())
    assert admin.post("/api/components/pc/copies/remove").status_code == 409




def test_a_cluster_that_answers_as_a_prism_central_becomes_one(admin, pc):  # noqa: F811
    """2.6d (Jerem, 21 December 2026, 07:11): "still issue on pc-blanchefleur seen as a nutanix ahv cluster after the update"."""
    pc["/api/prism/v4.0/config/domain-managers"] = {"data": [{"extId": "pc-uuid-9", "config": {"name": "pc01", "buildInfo": {"version": "pc.7.6.0.10"}}}]}
    i = first(admin)["id"]
    with db.session() as s:
        e = s.get(Element, i)
        e.kind = "AHV cluster"
        s.commit()
    assert sql(f"select meta->'tags' from element where id = '{i}'") == [(["Nutanix", "AOS", "AHV"],)]  # as his
    r = admin.post(f"/api/components/{i}/prism/read").json()
    assert r["ok"] and "pc01: AHV cluster → Prism Central (it answers as a Prism Central)" in r["lines"], r
    assert sql(f"select kind, meta->'tags' from element where id = '{i}'") == [("Prism Central", ["Nutanix", "Prism Central"])]
    assert not sql(f"select name from element where part = '{i}'")  # its clusters keep their own nodes
    assert admin.post(f"/api/components/{i}/prism/read").json()["lines"].count("pc01: AHV cluster → Prism Central (it answers as a Prism Central)") == 0
