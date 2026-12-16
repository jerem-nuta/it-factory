"""2.3b: Deployment and recovery, the page side.

Maintenance admins only; each action is a request for the updater of this server, from its fixed list; a typed password
and the servers' key cross over as one-shot files and are kept nowhere else; the end of each op goes to Activity once.
"""

import json

import pytest
from conftest import audit, sql

from itfactory import config, relay
from itfactory.routes import ha

FP = "SHA256:" + "q8Jm1Z0tYbZx7cL0dPj3h3Vt5n0QeYkqf9oR2uWlS1c"
TWO = {"servers": [{"name": "itf-1", "ip": "10.68.40.71", "site": "Paris DC1", "role": "primary", "added": "2026-12-16T18:00:00+00:00"},
                   {"name": "itf-2", "ip": "10.68.40.72", "site": "Lyon DC2", "role": "replica", "added": "2026-12-17T09:00:00+00:00"}]}


@pytest.fixture
def box(tmp_path, monkeypatch):
    up, sec = tmp_path / "updates", tmp_path / "secrets"
    for d in ("inbox", "requests", "status"):
        (up / d).mkdir(parents=True)
    sec.mkdir()
    monkeypatch.setattr(config, "UPDATES_DIR", str(up))
    monkeypatch.setattr(config, "SECRETS_DIR", str(sec))
    box.hello = lambda **more: (up / "updater.json").write_text(json.dumps({"updater": "3", "signers": [], "app": "/opt/it-factory", "profiles": [],
                                                                             "secrets": True, "vip": {"address": "10.68.40.70", "here": True}, "ha": {}, **more}))
    box.hello()
    box.up, box.sec = up, sec
    return box


def request(box, job):
    return json.loads((box.up / "requests" / f"{job}.json").read_text())


def finish(box, job, state="done", **more):
    """The updater took the request and ended it; the relay copies its end into the task."""
    (box.up / "requests" / f"{job}.json").unlink(missing_ok=True)
    (box.up / "status" / f"{job}.json").write_text(json.dumps({"id": job, "action": "ha", "state": state, "lines": [], **more}))
    relay.tick()


def make_key(maint, box):
    job = maint.post("/api/ha/key").json()["id"]
    finish(box, job)
    return job


def test_only_maintenance_admins(admin, user, box):
    for b in (admin, user):
        assert b.get("/api/ha").status_code == 403
        assert b.post("/api/ha/key").status_code == 403
        assert b.post("/api/ha/servers", json={"ip": "10.68.40.72", "name": "itf-2", "site": "", "fp": FP, "password": "x"}).status_code == 403


def test_one_server_today_and_an_older_updater(maint, box):
    v = maint.get("/api/ha").json()
    assert v["ready"] and v["scenario"] == 1 and v["key"] is None and v["vip"] == {"address": "10.68.40.70", "here": True}
    assert len(v["servers"]) == 1 and v["servers"][0]["role"] == "primary" and v["servers"][0]["alone"]
    box.hello(updater="2")
    v = maint.get("/api/ha").json()
    assert not v["ready"] and "older than 2.3b" in v["why"]
    assert maint.post("/api/ha/key").status_code == 503


def test_the_servers_key_is_sealed_and_installed_by_the_updater(maint, box):
    r = maint.post("/api/ha/key")
    assert r.status_code == 200, r.text
    job = r.json()["id"]
    private = (box.sec / f"{job}.key").read_text()
    assert "BEGIN OPENSSH PRIVATE KEY" in private and (box.sec / f"{job}.key").stat().st_mode & 0o777 == 0o600
    assert request(box, job) == {"id": job, "action": "ha", "op": "key-install", "args": [], "by": "emergency@local"}
    assert r.json()["newKey"] and r.json()["key"] is None
    assert not any("PRIVATE" in str(v) for (v,) in sql("SELECT value::text FROM setting WHERE key LIKE 'ha_%'"))  # sealed, not in the value
    finish(box, job)
    v = maint.get("/api/ha").json()
    assert v["key"]["fp"].startswith("SHA256:") and v["key"]["pub"].endswith(" it-factory-servers") and not v["newKey"]
    shown = maint.post("/api/ha/key/show").json()
    assert shown["private"] == private
    a = audit()
    assert sum("Servers' key installed" in x for x in a) == 1 and any("Servers' key made" in x for x in a) and any("Servers' key shown" in x for x in a)
    assert all("PRIVATE" not in x for x in a)


def test_adding_a_server_uses_the_password_once(maint, box):
    body = {"ip": "10.68.40.72", "name": "itf-2", "site": "Lyon DC2", "fp": FP, "password": "S3cret-pw!"}
    assert "Make the servers' key first" in maint.post("/api/ha/servers", json=body).json()["error"]
    make_key(maint, box)
    r = maint.post("/api/ha/hostkey", json={"ip": "10.68.40.72"})
    hk = r.json()["id"]
    assert request(box, hk)["op"] == "hostkey" and request(box, hk)["args"] == ["10.68.40.72"]
    finish(box, hk, fingerprint=FP, lines=["On the console of the VM: ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub"])
    assert maint.get(f"/api/ha/jobs/{hk}").json()["fingerprint"] == FP

    for bad, said in (({"ip": "10.68.40.300"}, "not an IPv4 address"), ({"name": "ITF 2"}, "small letters"), ({"site": "Lyon; reboot"}, "The site"),
                      ({"fp": "SHA256:short"}, "Read its host key first")):
        r = maint.post("/api/ha/servers", json={**body, **bad})
        assert r.status_code == 400 and said in r.json()["error"], (bad, r.text)
    r = maint.post("/api/ha/servers", json=body)
    assert r.status_code == 200, r.text
    job = r.json()["id"]
    assert (box.sec / f"{job}.pw").read_text() == "S3cret-pw!"
    assert request(box, job) == {"id": job, "action": "ha", "op": "add", "args": ["10.68.40.72", "itf-2", "Lyon DC2", FP], "by": "emergency@local"}
    assert r.json()["running"]["title"] == "Add itf-2 (10.68.40.72)"
    assert maint.post("/api/ha/servers", json={**body, "name": "itf-3", "ip": "10.68.40.73"}).status_code == 409  # one change at a time
    assert maint.post("/api/ha/hostkey", json={"ip": "10.68.40.73"}).status_code == 200  # reading a host key may go on
    for (row,) in sql("SELECT concat(value::text, secret::text) FROM setting UNION ALL SELECT args::text FROM task"):
        assert "S3cret-pw!" not in str(row)
    finish(box, job, result={"added": "itf-2"})
    maint.get("/api/ha")
    a = audit()
    assert "emergency@local Server being added itf-2 10.68.40.72, Lyon DC2" in a and sum("Server added itf-2 10.68.40.72, Lyon DC2" in x for x in a) == 1
    assert all("S3cret-pw!" not in x for x in a)


def test_make_it_the_primary_and_remove(maint, box):
    make_key(maint, box)
    box.hello(ha=TWO)
    v = maint.get("/api/ha").json()
    assert v["scenario"] == 2 and [x["name"] for x in v["servers"]] == ["itf-1", "itf-2"]
    assert maint.post("/api/ha/servers", json={"ip": "10.68.40.73", "name": "itf-3", "site": "", "fp": FP, "password": "x"}).status_code == 409
    assert maint.post("/api/ha/servers/itf-1/primary").status_code == 409  # the primary already
    assert maint.post("/api/ha/servers/itf-9/primary").status_code == 404
    job = maint.post("/api/ha/servers/itf-2/primary").json()["id"]
    assert request(box, job)["op"] == "primary" and request(box, job)["args"] == ["itf-2"]
    finish(box, job, result={"primary": "itf-2"})
    assert maint.post("/api/ha/servers/itf-1/remove", json={"confirm": "itf-1"}).status_code == 409  # the primary
    assert maint.post("/api/ha/servers/itf-2/remove", json={"confirm": "itf"}).status_code == 400
    job = maint.post("/api/ha/servers/itf-2/remove", json={"confirm": "itf-2"}).json()["id"]
    finish(box, job, state="failed", error="itf-2 did not answer")
    maint.get("/api/ha")
    a = audit()
    assert any("Primary changed itf-2" in x for x in a) and any("Server not removed itf-2 itf-2 did not answer" in x for x in a)
    assert maint.get("/api/ha/jobs/0123456789abcdef").status_code == 404


def two(ip2="10.68.40.72", ip3="10.68.40.73", **more):
    return {"servers": [{"ip": ip2, "name": "itf-2", "site": "Lyon DC2", "fp": FP}, {"ip": ip3, "name": "itf-3", "site": "Witness", "fp": FP}],
            "password": "S3cret-pw!", **more}


def test_add_two_servers_from_one(maint, box):
    assert maint.post("/api/ha/servers/two", json=two()).status_code == 409  # the servers' key first
    make_key(maint, box)
    maint.get("/api/ha")
    assert maint.post("/api/ha/servers/two", json=two(ip3="10.68.40.72")).status_code == 400  # an address each
    assert maint.post("/api/ha/servers/two", json={**two(), "servers": [two()["servers"][0], {**two()["servers"][1], "fp": "x"}]}).status_code == 400
    r = maint.post("/api/ha/servers/two", json=two(password2="Other-pw!"))
    assert r.status_code == 200, r.text
    job = r.json()["id"]
    assert request(box, job) == {"id": job, "action": "ha", "op": "add-two", "by": "emergency@local",
                                 "args": ["10.68.40.72", "itf-2", "Lyon DC2", FP, "10.68.40.73", "itf-3", "Witness", FP]}
    assert (box.sec / f"{job}.pw").read_text() == "S3cret-pw!" and (box.sec / f"{job}.pw2").read_text() == "Other-pw!"
    assert (box.sec / f"{job}.pw2").stat().st_mode & 0o777 == 0o600
    assert "S3cret-pw!" not in json.dumps(request(box, job)) and not sql("SELECT 1 FROM setting WHERE value::text LIKE '%S3cret%' OR value::text LIKE '%Other-pw%'")
    assert "emergency@local Servers being added itf-2, itf-3 10.68.40.72, Lyon DC2; 10.68.40.73, Witness" in audit()
    assert maint.post("/api/ha/servers/two", json=two()).status_code == 409  # one op at a time
    finish(box, job, state="failed", error="itf-3 did not copy the database within 15 minutes.")
    maint.get("/api/ha")
    assert [x for x in audit() if " Two servers not added " in x][-1].endswith(
        "Two servers not added itf-2, itf-3 10.68.40.72, Lyon DC2; 10.68.40.73, Witness itf-3 did not copy the database within 15 minutes.")
    # a second try: the two that try left as "joining" are the ones added again; a real replica is refused
    box.hello(ha={"servers": [TWO["servers"][0], {**TWO["servers"][1], "name": "itf-2", "role": "joining"}]})
    r = maint.post("/api/ha/servers/two", json=two())
    assert r.status_code == 200, r.text
    assert not (box.sec / f"{r.json()['id']}.pw2").exists()  # the same password for both
    finish(box, r.json()["id"])
    box.hello(ha=TWO)
    r = maint.post("/api/ha/servers/two", json=two())
    assert r.status_code == 409 and "remove the replica first" in r.json()["error"]


def test_three_servers_show_the_roles_patroni_gives_now(maint, box):
    """Under Patroni the leader is the server IT Factory's connection reaches; here, the test database at 127.0.0.1."""
    make_key(maint, box)
    maint.get("/api/ha")
    three = {"mode": "patroni", "servers": [{"name": "itf-1", "ip": "10.68.40.71", "site": "A", "role": "primary"},
                                            {"name": "itf-2", "ip": "127.0.0.1", "site": "B", "role": "replica"},
                                            {"name": "itf-3", "ip": "10.68.40.73", "site": "C", "role": "replica"}]}
    box.hello(ha=three)
    v = maint.get("/api/ha").json()
    assert v["scenario"] == 3 and [(x["name"], x["role"]) for x in v["servers"]] == [("itf-1", "down"), ("itf-2", "primary"), ("itf-3", "down")]
    r = maint.post("/api/ha/servers/itf-3/primary")
    assert r.status_code == 409 and "Only the synchronous standby" in r.json()["error"]
    assert maint.post("/api/ha/servers/itf-2/remove", json={"confirm": "itf-2"}).status_code == 409  # it leads now
    assert maint.post("/api/ha/servers/two", json=two()).status_code == 409  # three servers already
    r = maint.post("/api/ha/servers/itf-1/remove", json={"confirm": "itf-1"})  # lost: removed, then one added on another site
    assert r.status_code == 200, r.text
    finish(box, r.json()["id"])
    box.hello(ha={**three, "servers": three["servers"][1:]})
    r = maint.post("/api/ha/servers", json={"ip": "10.68.40.74", "name": "itf-4", "site": "D", "fp": FP, "password": "pw"})
    assert r.status_code == 200 and request(box, r.json()["id"])["op"] == "add"


def test_every_server_to_your_postgresql_from_the_database_page(maint, box, monkeypatch):
    """With several servers, Maintenance, Database moves them all through the updater; the address goes as a one-shot file."""
    from itfactory import dbmove
    make_key(maint, box)
    maint.get("/api/ha")
    body = {"host": "pg-lab.emeagso2026.local", "port": 5432, "name": "itfactory", "user": "itfactory", "password": "Pg-Secret-9", "enc": "any"}
    assert maint.post("/api/ha/external", json=body).status_code == 409  # one server: Move everything, as before
    box.hello(ha=TWO)
    monkeypatch.setattr(dbmove, "check", lambda dsn, enc: [{"t": "Reach the server", "s": "No", "ok": False}])
    assert maint.post("/api/ha/external", json=body).status_code == 400
    monkeypatch.setattr(dbmove, "check", lambda dsn, enc: [{"t": "Reach the server", "s": "Done", "ok": True}])
    r = maint.post("/api/ha/external", json=body)
    assert r.status_code == 200, r.text
    job = r.json()["id"]
    assert request(box, job) == {"id": job, "action": "ha", "op": "to-external", "args": [], "by": "emergency@local"}
    assert (box.sec / f"{job}.dsn").read_text() == "postgresql://itfactory:Pg-Secret-9@pg-lab.emeagso2026.local:5432/itfactory?sslmode=require"
    assert "emergency@local Database move asked, every server pg-lab.emeagso2026.local:5432/itfactory " in audit()
    finish(box, job)
    box.hello(ha={**TWO, "mode": "external", "servers": [{**x, "role": "app"} for x in TWO["servers"]]})
    v = maint.get("/api/ha").json()
    assert v["scenario"] == 4 and {x["role"] for x in v["servers"]} == {"app"}
    assert sum(" Every server moved to your PostgreSQL" in x for x in audit()) == 1
    assert maint.post("/api/ha/external", json=body).status_code == 409  # done already
    # On your PostgreSQL, another server is installed by hand (DEPLOYMENT.md, 5.5), and the one that runs the page stays
    r = maint.post("/api/ha/servers", json={"ip": "10.68.40.73", "name": "itf-3", "site": "", "fp": FP, "password": "x"})
    assert r.status_code == 409 and "5.5" in r.json()["error"]
    two = {"servers": [{"ip": "10.68.40.73", "name": "itf-3", "fp": FP}, {"ip": "10.68.40.74", "name": "itf-4", "fp": FP}], "password": "x"}
    assert maint.post("/api/ha/servers/two", json=two).status_code == 409
    monkeypatch.setattr(ha.tasks, "me", lambda: "itf-2")
    r = maint.post("/api/ha/servers/itf-2/remove", json={"confirm": "itf-2"})
    assert r.status_code == 409 and "runs this page" in r.json()["error"]
    assert maint.post("/api/ha/servers/itf-1/remove", json={"confirm": "itf-1"}).status_code == 200
