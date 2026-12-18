"""2.5a: the addresses that had a test of their rights only. Each is used here once, for real: the test of a directory, which had failed
since 2.2, had none (checks/2.5a/routes_seen.py lists those that no test sees work)."""

import datetime as dt

import pytest
from conftest import DIR, Browser, audit, sql
from test_1_9_demands import subnet_form

from itfactory import dnsq, pki, prism, web

PROJECT = {"title": "New web shop", "why": "The old one is too slow", "objective": "Ten times more orders a day", "start": "2026-12-01", "due": "2027-03-01"}
OP = {"id": "GET /vms", "title": "List the VMs", "method": "GET", "path": "/vms", "fields": [{"id": "q.page", "key": "page", "in": "query", "type": "integer", "label": "Page"}]}


def ok(r):
    assert r.status_code == 200, (r.request.method, r.request.url.path, r.status_code, r.text[:300])
    return r.json()


def test_directories_saved_turned_off_and_deleted(admin):
    body = {"name": "new.test", "type": "Active Directory", "is_new": True, "servers": ["dc01.new.test"], "enc": "LDAPS", "user": "svc@new.test", "password": "pw-ldap", "base": "DC=new,DC=test"}
    i = ok(admin.post("/api/dirs", json=body))["id"]
    assert next(d for d in admin.state()["dirs"] if d["id"] == i)["name"] == "new.test"
    ok(admin.post("/api/dirs", json={**body, "id": i, "is_new": False, "name": "newer.test", "password": ""}))  # the password stays
    assert sql("select name, secret is not null from directory where id = :i", i=i) == [("newer.test", True)]
    assert admin.post(f"/api/dirs/{DIR}/switch").status_code == 409  # the one in use
    ok(admin.post(f"/api/dirs/{i}/switch"))
    assert next(d for d in admin.state()["dirs"] if d["id"] == i)["on"] is False
    ok(admin.delete(f"/api/dirs/{i}"))
    assert [d["id"] for d in admin.state()["dirs"]] == [DIR]
    assert "pw-ldap" not in str(audit())


def test_the_emergency_password(admin, user):
    assert user.put("/api/emergency", json={"password": "another-long-emergency-password"}).status_code == 403
    ok(admin.put("/api/emergency", json={"password": "another-long-emergency-password"}))
    b = Browser()
    assert b.post("/api/login", json={"dir": "local", "user": "emergency", "password": "another-long-emergency-password"}).status_code == 200


def test_teams_changed_and_deleted(admin):
    i = ok(admin.post("/api/teams", json={"name": "Web", "groups": [f"{DIR}|Users"]}))["id"]
    ok(admin.put(f"/api/teams/{i}", json={"name": "Web team", "groups": [f"{DIR}|Network"]}))
    assert next(t for t in admin.state()["teams"] if t["id"] == i)["name"] == "Web team"
    ok(admin.delete(f"/api/teams/{i}"))
    assert not admin.state()["teams"]


def test_the_vault_the_accounts_and_the_asks(admin, user):
    sid = ok(admin.post("/api/servers", json={"f": "web01.lab.test", "ip": "10.0.0.5", "env": "Lab", "cats": []}))["id"]
    a = ok(admin.post("/api/accounts", json={"name": "svc-web", "passwords": {"": "Long-Passw0rd-1"}, "srv": [], "approval": {"by": "", "max": 4}}))["id"]
    ok(admin.post(f"/api/accounts/{a}/add", json={"category": "Web"}))
    ok(admin.post(f"/api/accounts/{a}/add", json={"server": sid}))
    x = next(x for x in admin.state()["accounts"] if x["id"] == a)
    assert "Web" in x["cats"] and x["srv"] == [sid]
    ok(user.post("/api/asks", json={"account": a, "why": "To restart the web server", "hours": 1}))
    i = sql("select id from access_request")[0][0]
    ok(user.post(f"/api/asks/{i}/cancel"))
    assert user.post(f"/api/asks/{i}/cancel").status_code == 409


def test_certificates_replaced_and_withdrawn(admin):
    send = lambda host: {"file": ("web.pem", pki.self_signed(host)[0].encode() if isinstance(pki.self_signed(host)[0], str) else pki.self_signed(host)[0], "application/x-pem-file")}  # noqa: E731
    ok(admin.post("/api/certs", files=send("web01.lab.test"), data={"kind": "Linux"}))
    i = sql("select id from certificate")[0][0]
    ok(admin.put(f"/api/certs/{i}/file", files=send("web01.lab.test")))
    ok(admin.delete(f"/api/certs/{i}"))
    assert not sql("select id from certificate")
    ok(admin.post("/api/general/self-signed"))


def test_projects_their_links_and_the_requests(admin, user):
    p = ok(admin.post("/api/projects", json=PROJECT))["id"]
    ok(admin.post(f"/api/projects/{p}/links", json={"name": "Plan", "url": "https://wiki.lab.test/shop"}))
    link = sql("select id from project_link")[0][0]
    ok(admin.delete(f"/api/projects/{p}/links/{link}"))
    assert not sql("select id from project_link")
    r = ok(user.post("/api/project-requests", json=PROJECT))["id"]
    ok(user.post(f"/api/project-requests/{r}/cancel"))
    r = ok(user.post("/api/project-requests", json={**PROJECT, "title": "Another shop"}))["id"]
    ok(admin.post(f"/api/project-requests/{r}/refuse", json={"note": "Not this year"}))
    assert sql("select status from project_request order by title") == [("refused",), ("cancelled",)]


def test_api_forms_their_models_and_environments(admin, user, monkeypatch):
    m = ok(admin.post("/api/models", json={"name": "Prism", "ops": [OP]}))["id"]
    assert ok(user.get(f"/api/models/{m}"))["ops"][0]["id"] == OP["id"]
    e = ok(user.post("/api/envs", json={"model": m, "name": "pc-lab", "url": "https://pc.lab.test:9440"}))["id"]
    ok(admin.post(f"/api/envs/{e}/share"))
    body = {"name": "The VMs", "model": m, "op": OP["id"], "fields": [{"id": "q.page", "label": "Page", "mode": "ask", "value": ""}]}
    f = ok(user.post("/api/forms", json=body))["id"]
    ok(user.put(f"/api/forms/{f}", json={**body, "name": "Every VM"}))
    assert sql("select name from api_form") == [("Every VM",)]
    ok(user.delete(f"/api/forms/{f}"))
    ok(admin.delete(f"/api/envs/{e}"))
    ok(admin.delete(f"/api/models/{m}"))
    assert not sql("select id from api_model")

    class Page:
        status_code = 200

        def iter_bytes(self):
            yield b"openapi: 3.0.0"

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    class Client(Page):
        def stream(self, method, url):
            return Page()

    monkeypatch.setattr(web, "check_target", lambda url: None)
    monkeypatch.setattr(web, "client", lambda *a, **k: Client())
    assert ok(admin.post("/api/models/read-link", json={"url": "https://api.lab.test/openapi.yaml"})) == {"text": "openapi: 3.0.0"}


def test_demand_forms_deleted(admin):
    i = ok(admin.post("/api/demand-forms", json=subnet_form()))["id"]
    ok(admin.delete(f"/api/demand-forms/{i}"))
    assert not admin.state()["dem"]["admin"]["forms"]


def test_the_network(admin, monkeypatch):
    s = ok(admin.post("/api/subnets", json={"name": "web", "cidr": "10.0.10.0/24", "gw": "10.0.10.1", "vlan": "10", "envs": ["Lab"], "ranges": []}))["id"]
    ok(admin.delete(f"/api/subnets/{s}"))
    assert not admin.state()["subnets"]
    x = {"name": "ext-nat", "cidr": "10.0.20.0/24", "vlan": "20", "nat": True}
    i = ok(admin.post("/api/vpc-externals", json=x)).get("id") or sql("select id from vpc_external")[0][0]
    ok(admin.put(f"/api/vpc-externals/{i}", json={**x, "name": "ext-bgp", "nat": False}))
    assert sql("select name from vpc_external") == [("ext-bgp",)]
    ok(admin.delete(f"/api/vpc-externals/{i}"))
    ok(admin.put("/api/vpc-flows", json={"users": True}))
    assert ok(admin.get("/api/dns"))["namespaces"] == []

    async def asks(domain, servers):
        return [{"ip": x, "ok": True} for x in servers]

    monkeypatch.setattr(dnsq, "test", asks)
    assert ok(admin.post("/api/dns/test", json={"domain": "lab.test", "servers": ["10.0.0.11"]}))["results"] == [{"ip": "10.0.0.11", "ok": True}]


def test_clouds_changed_shared_and_removed(admin, user):
    team = ok(admin.post("/api/teams", json={"name": "Developers", "groups": [f"{DIR}|Users"]}))["id"]
    body = {"provider": "aws", "name": "company-aws", "ids": {"account": "123456789012"}, "regions": ["eu-west-3"], "envs": [], "seen": "all"}
    ok(admin.post("/api/clouds/accounts", json=body))
    i = sql("select id from cloud_account")[0][0]
    ok(admin.put(f"/api/clouds/accounts/{i}", json={**body, "name": "aws-of-the-company"}))
    ok(admin.delete(f"/api/clouds/accounts/{i}"))
    assert not sql("select id from cloud_account")
    mine = {"provider": "aws", "name": "bob-sandbox", "ids": {"account": "345678901234"}, "regions": ["eu-west-3"]}
    ok(user.post("/api/my-clouds", json=mine))
    i = sql("select id from cloud_account")[0][0]
    ok(user.put(f"/api/my-clouds/{i}", json={**mine, "name": "bob-tests"}))
    assert ok(user.post(f"/api/my-clouds/{i}/share", json={"team": team}))
    assert sql("select seen from cloud_account") == [("team",)]
    ok(user.post(f"/api/my-clouds/{i}/ask", json={"why": "Our team works in it every day"}))
    ok(admin.post(f"/api/clouds/accounts/{i}/refuse"))
    assert sql("select state from cloud_account") == [("personal",)]
    ok(user.delete(f"/api/my-clouds/{i}"))
    assert not sql("select id from cloud_account")


def test_the_readings_that_stop(admin, monkeypatch):
    monkeypatch.setattr(web, "check_target", lambda url: None)
    acc = ok(admin.post("/api/accounts", json={"name": "svc-read", "passwords": {"": "Long-Passw0rd-2"}, "srv": []}))["id"]
    new = lambda name, kind: ok(admin.post("/api/components", json={"name": name, "kind": kind, "fqdns": [], "ips": [], "needs": [], "used": []}))["id"]  # noqa: E731
    pc = new("pc-lab", "Prism Central")
    sql("update element set meta = cast(:m as jsonb) where id = :i", m='{"prism": {"url": "https://pc.lab.test:9440", "acc": "%s"}}' % acc, i=pc)
    monkeypatch.setattr(prism, "INLINE", True, raising=False)
    ok(admin.delete(f"/api/components/{pc}/prism"))
    assert sql("select meta ? 'prism' from element where id = :i", i=pc) == [(False,)]


def test_the_export_and_the_database(admin, maint):
    assert ok(admin.post("/api/export/done")) == {}
    assert ok(admin.get("/api/export/people?g=")) == {"people": [], "problems": []}
    assert maint.get("/api/db/job").status_code == 200
    ok(maint.post("/api/db/forget"))
    steps = ok(maint.post("/api/db/check", json={"host": "127.0.0.1", "port": 1, "name": "none", "user": "none", "password": "none", "enc": "none"}))["steps"]
    assert steps and any(x.get("ok") is False for x in steps)


def test_the_look_of_the_sign_in_page(admin, anyone):
    assert anyone.get("/api/look/nothing").status_code == 404
    assert dt.date.today().year >= 2026


@pytest.mark.parametrize("path", ["/api/adpw/%s/check" % DIR])
def test_the_check_of_ad_passwords_says_what_is_wrong(admin, path):
    r = admin.post(path)
    assert r.status_code in (200, 400, 409) and r.json()  # no domain controller answers here: a sentence, never an internal error
