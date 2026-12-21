"""2.6c: First start adds NDB, Nutanix Central, Flow Security Central and the NKP clusters.

Jerem, 20 December 2026, 21:49: "For the init task can we add also ndb, Nutanix central, flow security central and nkp clusters ?"
NDB is replaced by its answers, as in test_2_5d_ndb.py: only itf-ndb-read with its password opens it.
"""

import httpx
import pytest
import test_2_5d_ndb as n25
from conftest import audit
from sqlalchemy import select

from itfactory import db, ndb, web
from itfactory.tables import Account, Dependency, Element, SecSource, Server

NDB_PW = "Ndb-Passw0rd-1"


def step(v, sid):
    return next(x for x in v["steps"] if x["id"] == sid)


@pytest.fixture
def fake_ndb(monkeypatch):
    seen = []

    def fetch(c, base, path, auth):
        seen.append(base + path)
        if auth._auth_header != httpx.BasicAuth("itf-ndb-read", NDB_PW)._auth_header:
            return 401, {}
        plain = path.partition("?")[0]
        return 200, n25.ANSWERS[next(k for k, p in ndb.PATHS.items() if p.partition("?")[0] == plain)]

    monkeypatch.setattr(ndb, "fetch", fetch)
    monkeypatch.setattr(web, "check_target", lambda url: None)
    return seen


def test_an_ndb_is_read_before_anything_is_written(admin, user, fake_ndb):
    body = {"fqdn": "ndb01.lab.test", "ip": "10.0.0.70", "env": "Production", "login": "itf-ndb-read", "password": "wrong", "add": True}
    assert user.post("/api/first-start/ndb", json=body).status_code == 403
    r = admin.post("/api/first-start/ndb", json=body)
    assert r.status_code == 400 and "did not open with this account: NDB refused" in r.json()["error"] and "wrong" not in r.text
    with db.session() as s:
        assert not s.scalars(select(Element).where(Element.kind == "Database service")).all() and not s.scalars(select(Account)).all()
    assert all(u.startswith("https://ndb01.lab.test/") for u in fake_ndb)
    r = admin.post("/api/first-start/ndb", json={**body, "password": NDB_PW})
    assert r.status_code == 200 and r.json()["ok"], r.text
    assert "4 database(s)" in r.json()["lines"]
    v = admin.get("/api/first-start").json()
    s1 = step(v, "ndb")
    assert s1["done"] and s1["optional"] and s1["list"][0]["name"] == "ndb01" and s1["list"][0]["state"] == "ok"
    with db.session() as s:
        x = s.scalar(select(Element).where(Element.name == "ndb01"))
        assert x.kind == "Database service" and x.env == "Production" and x.meta["ndb"]["url"] == "https://ndb01.lab.test" and x.meta["ndb"]["add"]
        assert s.scalar(select(Server).where(Server.f == "ndb01.lab.test")) is not None  # its row in Environments
        a = s.scalar(select(Account).where(Account.name == "itf-ndb-read"))
        assert a.restricted and x.meta["ndb"]["acc"] == a.id
    log = "\n".join(audit())
    assert "NDB reading set ndb01" in log and NDB_PW not in log
    assert admin.post("/api/first-start/ndb", json={**body, "password": NDB_PW}).status_code == 409  # the same name again


def test_nutanix_central_runs_on_a_prism_central_and_manages_the_others(admin, user):
    body = {"fqdn": "nc01.lab.test", "ip": "10.0.0.80", "env": "Production", "on": ""}
    assert user.post("/api/first-start/central", json=body).status_code == 403
    assert "Choose the Prism Central" in admin.post("/api/first-start/central", json=body).json()["error"]
    with db.session() as s:
        s.add_all([Element(id="pa", name="pc-a", kind="Prism Central"), Element(id="pb", name="pc-b", kind="Prism Central"), Element(id="w", name="web", kind="Server")])
        s.commit()
    assert admin.post("/api/first-start/central", json={**body, "on": "w"}).status_code == 400  # a server is not a Prism Central
    assert admin.post("/api/first-start/central", json={**body, "fqdn": "not a name", "on": "pa"}).status_code == 400
    r = admin.post("/api/first-start/central", json={**body, "on": "pa"})
    assert r.status_code == 200 and r.json()["lines"] == ["nc01 is on pc-a, and manages pc-b"], r.text
    with db.session() as s:
        nc = s.scalar(select(Element).where(Element.name == "nc01"))
        assert nc.kind == "Nutanix Central" and nc.env == "Production" and nc.fqdns == ["nc01.lab.test"]
        deps = {(d.element_id, d.needs_id): d.kind for d in s.scalars(select(Dependency))}
        assert deps == {(nc.id, "pa"): "stop", ("pb", nc.id): "limit"}
    assert step(admin.get("/api/first-start").json(), "central")["done"]
    assert "Nutanix Central added nc01 on pc-a, manages pc-b" in "\n".join(audit())


def test_flow_security_central_is_added_not_read(admin, user):
    body = {"fqdn": "fsc01.lab.test", "ip": "", "env": "Lab"}
    assert user.post("/api/first-start/security", json=body).status_code == 403
    assert admin.post("/api/first-start/security", json={**body, "ip": "10.0.0"}).status_code == 400
    assert admin.post("/api/first-start/security", json={**body, "env": "Mars"}).status_code == 400
    r = admin.post("/api/first-start/security", json=body)
    assert r.status_code == 200 and "does not read it yet" in r.json()["lines"][0], r.text
    s1 = step(r.json(), "security")
    assert s1["done"] and s1["list"][0]["name"] == "fsc01" and s1["list"][0]["words"] == "in Components and Environments"
    with db.session() as s:
        x = s.scalar(select(Element).where(Element.name == "fsc01"))
        assert x.kind == "Security Central" and x.env == "Lab" and not (x.meta or {}).get("prism")
    names = admin.state()["names"]["type"]
    assert names["map"]["Security Central"] == "Management"


def test_the_nkp_clusters_step_opens_security(admin):
    s1 = step(admin.get("/api/first-start").json(), "nkp")
    assert s1["page"] == "Security" and s1["optional"] and not s1["done"] and s1["now"] == "none yet"
    with db.session() as s:
        s.add(SecSource(kind="k8s", name="nkp-mgmt"))
        s.commit()
    s1 = step(admin.get("/api/first-start").json(), "nkp")
    assert s1["done"] and s1["now"] == "nkp-mgmt"
    v = admin.get("/api/first-start").json()
    assert v["total"] == 8  # the four steps of 2.6c are optional: not counted
