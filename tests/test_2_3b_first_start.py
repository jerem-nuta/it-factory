"""2.3b: First start (Jerem, 16 December 15:01): the assistant of a new IT Factory, for admins.

Prism Central is replaced by its answers, as in test_1_9_prism.py: only svc-prism-ro with PW opens it.
"""

from conftest import audit
from sqlalchemy import select
from test_1_9_prism import PW, fake_prism  # noqa: F401  the fixture is used by name
from test_2_5a_adds import VC, vc  # noqa: F401  the same

from itfactory import db, prism
from itfactory.tables import Account, AccountServer, Element, Server

IDS = ["cas", "name", "dns", "directory", "maint", "prism", "vcenter", "ndb", "central", "security", "nkp", "env", "backup", "itops", "extras"]


def step(view: dict, sid: str) -> dict:
    return next(x for x in view["steps"] if x["id"] == sid)


def rows(model, **where):
    with db.session() as s:
        q = select(model)
        for k, v in where.items():
            q = q.where(getattr(model, k) == v)
        return list(s.scalars(q))


def test_the_steps_say_what_is_there_and_only_admins_see_them(admin, user):
    assert user.get("/api/first-start").status_code == 403
    assert user.post("/api/first-start/prism", json={"fqdn": "pc01.lab.test", "login": "a", "password": "b"}).status_code == 403
    v = admin.get("/api/first-start").json()
    assert [x["id"] for x in v["steps"]] == IDS
    assert v["total"] == 8 and not v["finished"] and not v["hidden"]  # vCenters, IT operations, syslog and Flow logs may stay undone
    assert not step(v, "prism")["done"] and step(v, "prism")["now"] == "none yet"
    assert step(v, "env")["now"] == "add a Prism Central first" and step(v, "vcenter")["optional"]
    assert step(v, "maint")["maint"] and not v["maint"]  # alice is an admin, not a maintenance admin
    assert admin.state()["firstStart"] is True and "firstStart" not in user.state()


def test_a_prism_central_is_read_before_anything_is_written(admin, fake_prism, monkeypatch):  # noqa: F811
    body = {"fqdn": "pc01.lab.test", "ip": "10.10.10.40", "region": "DC-North", "env": "Lab", "login": "svc-prism-ro", "password": "wrong-one"}
    r = admin.post("/api/first-start/prism", json=body)
    assert r.status_code == 400 and "did not open with this account" in r.json()["error"]
    assert rows(Element, kind="Prism Central") == [] and rows(Account) == []  # nothing written

    r = admin.post("/api/first-start/prism", json={**body, "password": PW})
    assert r.status_code == 200 and r.json()["ok"], r.text
    pc = rows(Element, kind="Prism Central")[0]
    assert pc.name == "pc01" and pc.fqdns == ["pc01.lab.test"] and pc.ips == ["10.10.10.40"] and pc.env == "Lab"
    assert pc.meta["prism"]["url"] == "https://pc01.lab.test:9440" and pc.meta["prism"]["on"] and pc.meta["region"] == "DC-North"
    acc = rows(Account)[0]
    assert acc.name == "svc-prism-ro" and acc.restricted  # admins only
    srv = rows(Server, f="pc01.lab.test")[0]
    assert [x.server_id for x in rows(AccountServer, account_id=acc.id)] == [srv.id]
    v = r.json()
    assert step(v, "prism")["done"] and step(v, "prism")["list"][0]["state"] == "ok" and step(v, "env")["done"]
    log = "\n".join(audit())
    assert "Account created" in log and "Component added" in log and "Prism reading set" in log and PW not in log

    # a second Prism Central with the same account: the one of the vault is used again
    r2 = admin.post("/api/first-start/prism", json={**body, "fqdn": "pc02.lab.test", "ip": "", "password": PW})
    assert r2.status_code == 200 and r2.json()["ok"], r2.text
    assert len(rows(Account)) == 1 and len(rows(Element, kind="Prism Central")) == 2
    # the same name twice: refused. The user name of the vault with another password: another account, for this Prism Central (2.6h)
    assert admin.post("/api/first-start/prism", json={**body, "password": PW}).status_code == 409
    read = prism.read
    monkeypatch.setattr(prism, "read", lambda url, login, password, *a, **k: read(url, login, PW, *a, **k))
    r = admin.post("/api/first-start/prism", json={**body, "fqdn": "pc03.lab.test", "password": "another-one"})
    assert r.status_code == 200 and sorted((x.name, x.use) for x in rows(Account)) == [("svc-prism-ro", ""), ("svc-prism-ro", "Prism Central pc03")]
    assert admin.post("/api/first-start/prism", json={**body, "fqdn": "-bad name"}).status_code in (400, 422)


def test_a_vcenter_gets_its_account_and_its_row_in_environments(admin, vc):  # noqa: F811
    body = {"fqdn": "vc01.lab.test", "ip": "10.10.10.60", "env": "Production", "login": VC["login"], "password": VC["password"], "add": False}  # opened, then read, since 2.5a
    r = admin.post("/api/first-start/vcenter", json=body)
    assert r.status_code == 200, r.text
    x = rows(Element, kind="vCenter")[0]
    acc = rows(Account)[0]
    srv = rows(Server, f="vc01.lab.test")[0]
    assert x.name == "vc01" and acc.restricted and srv.env == "Production"
    assert [y.server_id for y in rows(AccountServer, account_id=acc.id)] == [srv.id]
    assert step(r.json(), "vcenter")["done"] and VC["password"] not in "\n".join(audit())


def test_environments_rows_for_what_has_none(admin):
    with db.session() as s:
        s.add(Element(id="pc9", name="pc9", kind="Prism Central", fqdns=["pc9.lab.test"], ips=["10.10.10.49"]))
        s.commit()
    assert not step(admin.get("/api/first-start").json(), "env")["done"]
    r = admin.post("/api/first-start/environments")
    assert r.json()["added"] == ["pc9.lab.test"] and step(r.json(), "env")["done"]
    assert admin.post("/api/first-start/environments").json()["added"] == []
    assert any("Listed in Environments" in x for x in audit())


def test_skip_hide_and_show_again(admin):
    v = admin.put("/api/first-start", json={"skip": "dns"}).json()
    assert step(v, "dns")["skipped"] and v["done"] >= 1
    v = admin.put("/api/first-start", json={"unskip": "dns"}).json()
    assert not step(v, "dns")["skipped"]
    assert admin.put("/api/first-start", json={"skip": "nothing-of-that-name"}).status_code == 200
    assert admin.put("/api/first-start", json={"hidden": True}).json()["hidden"]
    assert admin.state()["firstStart"] is False
    admin.put("/api/first-start", json={"hidden": False})
    log = "\n".join(audit())
    assert "First start hidden" in log and "First start shown again" in log
