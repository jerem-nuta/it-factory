"""2.6h: several accounts with the same user name (Jerem, 22 December 2026, 17:20): the user name and what the account opens."""

import pytest
from conftest import Browser, audit, sql
from sqlalchemy.exc import IntegrityError
from test_1_9_prism import PW, fake_prism  # noqa: F401  the fixture is used by name
from test_2_3b_first_start import rows

from itfactory import accfor, db, dbmove, prism
from itfactory.tables import Account, Element


def add(admin, use, pw, name="admin", **more):
    return admin.post("/api/accounts", json={"name": name, "use": use, "desc": "Local administrator", "passwords": {"": pw}, **more})


def accounts(b) -> dict[str, dict]:
    return {x["use"]: x for x in b.state()["accounts"]}


def test_admin_three_times_each_with_its_password(admin, user):
    for use, pw in (("Prism Central pc-2", "Pc2-Passw0rd"), ("AWX", "Awx-Passw0rd"), ("Prism Central pc-1", "Pc1-Passw0rd")):
        assert add(admin, use, pw).status_code == 200
    got = [(x["name"], x["use"]) for x in user.state()["accounts"]]
    assert got == [("admin", "AWX"), ("admin", "Prism Central pc-1"), ("admin", "Prism Central pc-2")]  # sorted, and one user name
    for use, pw in (("AWX", "Awx-Passw0rd"), ("Prism Central pc-1", "Pc1-Passw0rd")):
        assert user.post(f"/api/accounts/{accounts(user)[use]['id']}/reveal", json={"how": "show"}).json() == {"value": pw}
    assert [x for x in audit() if "Password shown" in x] == ["bob@lab.test Password shown admin · AWX ", "bob@lab.test Password shown admin · Prism Central pc-1 "]


def test_the_same_twice_is_refused_and_says_what_to_do(admin):
    assert add(admin, "", "One-Passw0rd").status_code == 200
    r = add(admin, "", "Two-Passw0rd")
    assert r.status_code == 409 and "Say what this one opens" in r.json()["error"]
    assert add(admin, "AWX", "Two-Passw0rd").status_code == 200
    r = add(admin, "  awx ", "Three-Passw0rd")  # whatever the capitals and the spaces
    assert r.status_code == 409 and r.json()["error"] == "admin · AWX is in the vault already."
    one = accounts(admin)[""]
    r = admin.put(f"/api/accounts/{one['id']}", json={"name": "admin", "use": "AWX"})
    assert r.status_code == 409 and accounts(admin)[""]["id"] == one["id"]
    assert admin.put(f"/api/accounts/{one['id']}", json={"name": "admin", "use": "vCenter vc-1"}).status_code == 200
    assert admin.put(f"/api/accounts/{one['id']}", json={"name": "root"}).status_code == 200  # a script that does not know the field: it stays
    assert [(x["name"], x["use"]) for x in admin.state()["accounts"]] == [("admin", "AWX"), ("root", "vCenter vc-1")]


def test_the_database_refuses_two_as_well(admin):
    add(admin, "AWX", "One-Passw0rd")
    with db.session() as s, pytest.raises(IntegrityError):
        s.add(Account(name="admin", use="AWX"))
        s.flush()


def test_who_must_ask_reads_which_one(admin, user):
    add(admin, "Prism Central pc-1", "Pc1-Passw0rd", approval={"by": "", "max": 4})
    add(admin, "Prism Central pc-2", "Pc2-Passw0rd")
    i = accounts(user)["Prism Central pc-1"]["id"]
    assert user.post("/api/asks", json={"account": i, "why": "An update", "hours": 1}).status_code == 200
    ask = admin.state()["asks"][0]
    assert ask["acc"] == "admin · Prism Central pc-1" and admin.post(f"/api/asks/{ask['id']}/approve").status_code == 200
    assert any("Access approved admin · Prism Central pc-1" in x for x in audit())


def test_first_start_keeps_an_admin_for_each_prism_central(admin, fake_prism, monkeypatch):  # noqa: F811
    used, read = [], prism.read
    monkeypatch.setattr(prism, "read", lambda url, login, password, *a, **k: used.append((url.split("//")[1].split(".")[0], login, password)) or read(url, "svc-prism-ro", PW, *a, **k))
    body = {"ip": "", "env": "Lab", "login": "admin", "add": False}
    for pc, pw in (("pc01", "One-Passw0rd"), ("pc02", "Two-Passw0rd"), ("pc03", "Two-Passw0rd")):
        r = admin.post("/api/first-start/prism", json={**body, "fqdn": f"{pc}.lab.test", "password": pw})
        assert r.status_code == 200, r.text
    got = {x["use"]: x for x in admin.state()["accounts"]}
    assert set(got) == {"Prism Central pc01", "Prism Central pc02", "Prism Central pc03"} and {x["name"] for x in got.values()} == {"admin"}  # the same password is not the same account
    assert {("pc01", "admin", "One-Passw0rd"), ("pc02", "admin", "Two-Passw0rd")} <= set(used)  # it signs in as admin, with the password of this one
    for pc in ("pc01", "pc02"):
        x = rows(Element, name=pc)[0]
        assert x.meta["prism"]["acc"] == got[f"Prism Central {pc}"]["id"]
        with db.session() as s:
            assert prism.credentials(s, x.meta["prism"]) == ("admin", {"pc01": "One-Passw0rd", "pc02": "Two-Passw0rd"}[pc])
    # the same user name, kept for this Prism Central already with another password: said, nothing written
    add(admin, "Prism Central pc04", "Four-Passw0rd")
    r = admin.post("/api/first-start/prism", json={**body, "fqdn": "pc04.lab.test", "password": "Other-Passw0rd"})
    assert r.status_code == 409 and "admin · Prism Central pc04 is in the vault already, with another password" in r.json()["error"]
    assert rows(Element, name="pc04") == []


def test_the_reading_of_a_component_says_what_its_admin_opens(admin, fake_prism):  # noqa: F811
    def comp(name):
        r = admin.post("/api/components", json={"name": name, "kind": "Prism Central", "fqdns": [f"{name}.lab.test"], "ips": []})
        return r.json()["id"]

    def read(cid, acc):
        return admin.put(f"/api/components/{cid}/prism", json={"url": "https://pc-1.lab.test:9440", "acc": acc, "env": "", "on": False}).status_code

    one, two = comp("pc-1"), comp("pc-2")
    a = add(admin, "", PW).json()["id"]
    svc = add(admin, "", PW, name="svc-prism-ro").json()["id"]
    assert read(one, a) == 200 and accounts(admin)["Prism Central pc-1"]["id"] == a
    assert read(two, a) == 200 and accounts(admin)["Prism Central pc-1"]["id"] == a  # filled once: what an admin wrote or kept stays
    assert read(two, svc) == 200 and accounts(admin)[""]["id"] == svc  # a service account reads several: nothing is written
    # the component gets another name: the account follows
    body = {"name": "pc-north", "kind": "Prism Central", "fqdns": ["pc-1.lab.test"], "ips": []}
    assert admin.put(f"/api/components/{one}", json=body).status_code == 200
    assert accounts(admin)["Prism Central pc-north"]["id"] == a
    assert any("Account changed admin · Prism Central pc-north what it is for, renamed with its component (was Prism Central pc-1)" in x for x in audit())


def test_an_admin_that_reads_two_is_left_as_it_is(admin, fake_prism):  # noqa: F811
    a = add(admin, "", PW).json()["id"]
    with db.session() as s:
        s.add_all([Element(name=n, kind="Prism Central", meta={"prism": {"url": f"https://{n}.lab.test:9440", "acc": a, "env": ""}}) for n in ("pc-1", "pc-2")])
        s.commit()
    x = rows(Element, name="pc-1")[0]
    admin.put(f"/api/components/{x.id}/prism", json={"url": "https://pc-1.lab.test:9440", "acc": a, "env": "", "on": False})
    assert accounts(admin)[""]["id"] == a


def test_what_it_opens_in_words():
    assert accfor.words("Database service", "ndb-01") == "NDB ndb-01" and accfor.words("Prism Central", "pc-1") == "Prism Central pc-1"
    assert accfor.clean("  AWX \n one ") == "AWX one"
    for own in ("admin", "Administrator", "root", "administrator@vsphere.local"):
        assert accfor.OWN.search(own)
    for shared in ("svc-itf-ro@lab.test", "admin-pc1", "admin@lab.test", "sysadmin"):
        assert not accfor.OWN.search(shared)


def test_two_databases_with_the_same_name(admin):
    add(admin, "PostgreSQL orders", "One-Passw0rd", name="postgres")
    with db.session() as s:
        assert accfor.free(s, "postgres", "PostgreSQL shop", "ndb-01") == "PostgreSQL shop"
        assert accfor.free(s, "postgres", "PostgreSQL orders", "ndb-02") == "PostgreSQL orders, ndb-02"


def test_a_backup_of_2_6g_comes_back(maint, admin):
    from test_database import as_made_by, without

    add(admin, "", "One-Passw0rd")
    data = dbmove.backup(db.db.engine, "a long password")
    old = as_made_by(data, version="2.6g", revision="0029", content=lambda c: {k: v for k, v in c.items() if k not in ("devops_tool", "app_icon", "project_note", "dns_change", "account_place", "kube_change", "nkp_machine")} | {"account": without(c["account"], "use")})
    dbmove.restore(db.db.engine, old, "a long password")
    b = Browser()  # everyone signs in again after a restore
    assert b.login("alice").status_code == 200 and [(x["name"], x["use"]) for x in b.state()["accounts"]] == [("admin", "")]
    assert add(b, "AWX", "Two-Passw0rd").status_code == 200  # the user name alone is unique no more
    names = [r[0] for r in sql("SELECT conname FROM pg_constraint WHERE conrelid = 'account'::regclass AND contype = 'u'")]
    assert names == ["uq_account_name_use"]
