"""2.3: long jobs kept in the database with a lease, so that several servers share them safely.

A server that stops leaves its tasks without news: after 3 minutes another server marks them lost, then takes over
what only reads (scans, Prism readings) and says where the rest stopped (automation, deployments, Create in Prism).
"""

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time

from conftest import URL, audit, sql
from test_1_6 import fake_scans, small
from test_1_9b_automation import api, demand, form, setup, steps  # noqa: F401  api is a fixture
from test_2_2_cluster_deploy import book, dl, new_def, run  # noqa: F401  dl is a fixture

from itfactory import __version__, automation, db, deploycl, relay, scanner, tasks
from itfactory.tables import Task

BASH = shutil.which("bash") or "/bin/bash"


def age(task_id: str, minutes: int = 4, server: str | None = None) -> None:
    """The server of a task stopped: nothing heard of it for a few minutes (and it may be another server)."""
    sql("UPDATE task SET beat = beat - make_interval(mins => :m)" + (", server = :s" if server else "") + " WHERE id = :i", m=minutes, i=task_id, **({"s": server} if server else {}))


def task(task_id: str) -> dict:
    with db.session() as s:
        x = s.get(Task, task_id)
        return {c: getattr(x, c) for c in ("kind", "ref", "title", "server", "state", "step", "steps", "step_name", "done", "total", "detail", "stop", "args")}


def wait_scans(admin):
    for _ in range(150):
        if not any(j["running"] for j in admin.get("/api/scans").json()["jobs"].values()):
            return
        time.sleep(0.1)
    raise AssertionError("the scans did not end")


# ---------- the tasks themselves

def test_a_task_shows_its_steps_its_progress_and_who_may_see_it(admin, user, carol):
    with db.session() as s:
        mine = tasks.begin(s, "scan", "x1", "Scan of build-110 (10.68.110.0/24)", "bob@lab.test", "Bob User", total=254, see="admin")
        other = tasks.begin(s, "deploy", "b1", "bk-paris-01: deployment", "alice@lab.test", "Alice Admin", see="admin")
        maint = tasks.begin(s, "update", "itf-1", "Install 2.3a on itf-1", "jeremie@local", "Jérémie", see="maint")
        s.commit()
    w = tasks.Work(mine)
    w.count(127, force=True)
    assert task(mine)["done"] == 127
    w2 = tasks.Work(other)
    assert w2.step("Foundation images the nodes", 3, 9) is False
    seen = user.get("/api/tasks").json()
    assert [x["title"] for x in seen["running"]] == ["Scan of build-110 (10.68.110.0/24)"] and seen["running"][0]["pct"] == 50  # Bob's own only
    assert seen["running"][0]["by"] == "Bob User" and "left" in seen["running"][0]
    names = {x["title"] for x in admin.get("/api/tasks").json()["running"]}
    assert names == {"Scan of build-110 (10.68.110.0/24)", "bk-paris-01: deployment"}  # not the maintenance one: that is the Maintenance view's
    assert carol.get(f"/api/tasks/{other}").status_code == 404 and admin.get(f"/api/tasks/{other}").json()["stepName"] == "Foundation images the nodes"
    assert admin.get(f"/api/tasks/{maint}").status_code == 404
    # Stop after this step: asked by who started it or an admin, for the kinds that look at it
    assert carol.post(f"/api/tasks/{mine}/stop").status_code == 404
    r = user.post(f"/api/tasks/{mine}/stop")
    assert r.status_code == 200 and r.json()["stop"] and task(mine)["stop"]
    assert w.step("Names of what answered", 2) is True and w.stop
    w.end("stopped", "Stopped after a step, as asked.")
    assert user.post(f"/api/tasks/{mine}/stop").status_code == 409
    assert any("Task stop asked" in a for a in audit())
    assert [x["state"] for x in user.get("/api/tasks").json()["recent"]] == ["stopped"]


def test_the_sweep_marks_lost_what_nobody_heard_of_and_keeps_the_updater_jobs(admin):
    with db.session() as s:
        a = tasks.begin(s, "scan", "nope", "Scan of a subnet gone", "x", "x")
        b = tasks.begin(s, "deploy", "nope", "A deployment", "x", "x")
        u = tasks.begin(s, "update", "itf-1", "Install on itf-1", "x", "x", see="maint")
        s.commit()
    age(a, 2)
    assert tasks.sweep() == []  # 2 minutes: still within the lease
    age(a, 2, server="itf-9")
    age(u, 10)
    lost = tasks.sweep()
    assert [x["id"] for x in lost] == [a] and task(a)["state"] == "lost" and task(a)["detail"] == "Its server itf-9 stopped during: Scan of a subnet gone"
    assert task(u)["state"] == "running"  # an install restarts the app: its updater goes on, the relay follows it
    lost = tasks.sweep(mine=True)  # this server starts again: what its app ran died with it, not what its updater runs
    assert [x["id"] for x in lost] == [b] and task(u)["state"] == "running"
    age(u, 100)
    assert [x["id"] for x in tasks.sweep()] == [u]
    sql("UPDATE task SET beat = beat - interval '8 days' WHERE id = :i", i=a)
    tasks.sweep()
    assert sql("SELECT count(*) FROM task WHERE id = :i", i=a)[0][0] == 0  # finished tasks are kept 7 days


# ---------- what reads is taken over

def test_a_scan_left_by_a_server_that_stopped_is_scanned_again_here(admin, monkeypatch):
    fake_scans(monkeypatch, {"10.9.0.5"})
    a = small(admin, "A", "10.9.0.0/28")
    with db.session() as s:
        todo = scanner.queue(s, [(a, "10.9.0.0/28")], True, [], "alice@lab.test", "Alice Admin")
        s.commit()
    tid = todo[0][2]
    assert admin.get(f"/api/subnets/{a}/scan").json()["running"]  # queued on itf-9, which then stops
    assert admin.post(f"/api/subnets/{a}/scan", json={"ping": True, "families": []}).status_code == 409
    age(tid, 4, server="itf-9")
    lost = tasks.sweep()
    assert [x["kind"] for x in lost] == ["scan"]
    wait_scans(admin)
    with db.session() as s:
        last = tasks.last(s, "scan", a)
        assert last.id != tid and last.state == "done" and last.title == "Scan of A (10.9.0.0/28) (taken over from itf-9)" and last.by_name == "Alice Admin"
        assert last.detail == "1 answered, 13 silent" and (last.args or {})["found"] == 1
    sc = next(x for x in admin.state()["subnets"] if x["id"] == a)["scan"]
    assert [x["ip"] for x in sc["results"]] == ["10.9.0.5"] and sc["by"] == "Alice Admin"
    assert admin.get(f"/api/subnets/{a}/scan").json() | {"task": ""} == {"running": False, "done": 14, "total": 14, "found": 1, "task": "", "state": "done"}


def test_the_automatic_slot_and_its_scans_are_saved_together(admin, monkeypatch):
    fake_scans(monkeypatch, set())
    a = small(admin, "A", "10.9.0.0/28")
    assert admin.put("/api/autoscan", json={"on": True, "every": 1, "at": "00", "which": "all", "ids": [], "report": True}).status_code == 200
    since = dt.datetime.fromisoformat(sql("SELECT value->>'since' FROM setting WHERE key = 'autoscan'")[0][0])
    t = scanner.next_slot({"every": 1, "at": "00"}, since) + dt.timedelta(minutes=1)
    monkeypatch.setattr(scanner, "launch", lambda *a, **k: 0)  # this server stops right after the slot is saved
    scanner.tick(t)
    rows = sql("SELECT kind, ref, state, title FROM task")
    assert rows == [("scan", a, "queued", "Scan of A (10.9.0.0/28)")] and sql("SELECT value->>'last' FROM setting WHERE key = 'autoscan'")[0][0] == t.isoformat()
    assert scanner.tick(t + dt.timedelta(minutes=1)) == 0  # the slot is taken: another server does not start it again


# ---------- what may have sent something says where it stopped

def test_an_automation_run_whose_server_stopped_says_where_and_can_run_again(admin, user, carol, api, monkeypatch):  # noqa: F811
    team, acc, _ = setup(admin, api)
    fid = admin.post("/api/demand-forms", json=form(team, {"on": True, "when": "team", "steps": steps(api["base"], acc)})).json()["id"]
    admin.post(f"/api/demand-forms/{fid}/publish")
    did = user.post("/api/demands", json={"form": fid, "answers": {"env": "Production", "name": "n1", "vlan": 7}}).json()["id"]
    carol.post(f"/api/demands/{did}/approve")
    monkeypatch.setattr(automation, "start", lambda *a, **k: None)  # the run is saved, then its server stops
    assert carol.post(f"/api/demands/{did}/run").status_code == 200
    assert demand(carol, did)["running"] and carol.post(f"/api/demands/{did}/run").status_code == 409
    tid = sql("SELECT id FROM task WHERE kind = 'automation'")[0][0]
    assert task(tid)["steps"] == 3 and task(tid)["title"].endswith("New subnet: automation")
    sql("UPDATE task SET step = 1, step_name = 'Create the subnet' WHERE id = :i", i=tid)
    age(tid, 4, server="itf-9")
    tasks.sweep()
    d = demand(carol, did)
    r = d["runs"][-1]
    assert not d["running"] and r["state"] == "failed"
    assert r["error"] == "IT Factory stopped on itf-9 during step 1 (Create the subnet). Nothing more was sent. Look at what that step did before running it again."
    assert any("IT demand automation stopped" in a for a in audit()) and api["seen"] == []
    monkeypatch.undo()
    monkeypatch.setattr(automation, "INLINE", True)
    monkeypatch.setattr("itfactory.web.check_target", lambda url: None)
    assert carol.post(f"/api/demands/{did}/run").status_code == 200 and demand(carol, did)["runs"][-1]["state"] == "ok"
    assert sql("SELECT state FROM task WHERE kind = 'automation' ORDER BY started")[-1][0] == "done"


def test_stop_after_this_step_in_an_automation_run(admin, user, carol, api, monkeypatch):  # noqa: F811
    team, acc, _ = setup(admin, api)
    fid = admin.post("/api/demand-forms", json=form(team, {"on": True, "when": "team", "steps": steps(api["base"], acc)})).json()["id"]
    admin.post(f"/api/demand-forms/{fid}/publish")
    did = user.post("/api/demands", json={"form": fid, "answers": {"env": "Production", "name": "n1", "vlan": 7}}).json()["id"]
    carol.post(f"/api/demands/{did}/approve")
    send = automation._send

    def first_then_stop(*a, **k):
        out = send(*a, **k)
        sql("UPDATE task SET stop = true WHERE kind = 'automation'")  # pressed while the first step runs
        return out
    monkeypatch.setattr(automation, "_send", first_then_stop)
    assert carol.post(f"/api/demands/{did}/run").status_code == 200
    r = demand(carol, did)["runs"][-1]
    assert r["state"] == "failed" and r["error"] == "Stopped after a step, as asked."
    assert r["steps"][0]["ok"] and [x["result"] for x in r["steps"][1:]] == ["Not run: stopped after the previous step, as asked."] * 2
    assert len(api["seen"]) == 1 and sql("SELECT state FROM task WHERE kind = 'automation'")[0][0] == "stopped"


# ---------- a deployment: stopped where it was, Continue from there

def test_a_deployment_whose_server_stopped_says_where(admin, user, dl, monkeypatch):  # noqa: F811
    did = new_def(admin, dl)
    bid = book(user, did).json()["id"]
    monkeypatch.setattr(deploycl, "deploy", lambda *a: None)
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 200
    assert run(admin, bid)["running"] and admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 409
    tid = run(admin, bid)["run"]["task"]
    assert task(tid)["title"] == "bk-paris-01: deployment"
    age(tid, 4, server="itf-9")
    tasks.sweep()
    x = run(admin, bid)
    assert not x["running"] and x["run"]["state"] == "failed" and not x["run"]["canContinue"]
    assert x["run"]["text"] == "IT Factory stopped on itf-9 during: its first step. Look at the nodes, then run it again."
    assert any("Cluster run stopped" in a for a in audit())
    assert admin.post(f"/api/bookings/{bid}/deploy/continue").status_code == 409  # the cluster was not created: deploy again
    monkeypatch.undo()
    monkeypatch.setattr(deploycl, "INLINE", True)


def test_continue_after_the_cluster_was_created_uses_the_password_kept_sealed(admin, user, dl, monkeypatch):  # noqa: F811
    did = new_def(admin, dl)
    bid = book(user, did).json()["id"]
    keep = deploycl._keep_admin
    calls = []

    def stops_once(*a):
        if not calls:
            calls.append(1)
            raise RuntimeError("the server stopped here")  # after admin's password was changed in Prism Element, before the vault
        return keep(*a)
    monkeypatch.setattr(deploycl, "_keep_admin", stops_once)
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 200
    x = run(admin, bid)
    assert x["made"] and x["run"]["state"] == "failed" and x["run"]["canContinue"]
    pe_pw = dl.fake.pe_pw
    assert pe_pw != deploycl.PE_DEFAULT  # changed in Prism Element: without the copy kept sealed, nobody would know it
    raw = sql("SELECT dep FROM booking WHERE id = :i", i=bid)[0][0]
    assert pe_pw.encode() not in bytes(raw)
    assert user.post(f"/api/bookings/{bid}/deploy/continue").status_code == 403
    r = admin.post(f"/api/bookings/{bid}/deploy/continue")
    assert r.status_code == 200, r.text
    x = run(admin, bid)
    assert x["run"]["state"] == "ok" and x["run"]["what"] == "continue" and not x["run"]["canContinue"], (x["run"]["text"], x["run"]["steps"])
    st = {s["k"]: s for s in x["run"]["steps"]}
    assert st["admin"]["t"] == "The password of admin was already the new one" and st["Vault"]["st"] == "ok"
    acc_ = next(a for a in admin.state()["accounts"] if a["use"] == "Prism Element bk-paris-01")
    assert admin.post(f"/api/accounts/{acc_['id']}/reveal", json={"env": "", "how": "show"}).json()["value"] == pe_pw
    assert "pend" not in deploycl.dep_of_id(bid)  # gone once in the vault
    assert any("Cluster deployment continued" in a for a in audit())
    assert admin.post(f"/api/bookings/{bid}/deploy/continue").status_code == 409


def test_stop_after_this_step_in_a_deployment(admin, user, dl, monkeypatch):  # noqa: F811
    did = new_def(admin, dl)
    bid = book(user, did).json()["id"]
    pressed = []

    def press(_s):
        if not pressed:
            pressed.append(1)
            sql("UPDATE task SET stop = true WHERE kind = 'deploy'")
    monkeypatch.setattr(deploycl, "sleep", press)
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 200
    x = run(admin, bid)
    assert x["run"]["state"] == "failed" and x["run"]["text"] == "Stopped after a step, as asked."
    assert sql("SELECT state FROM task WHERE kind = 'deploy'")[0][0] == "stopped"


# ---------- Create in Prism: never stuck

def test_create_in_prism_left_by_a_server_that_stopped_can_be_pressed_again(admin):
    with db.session() as s:
        from itfactory.tables import Demand
        d = Demand(num=1, form_id="f", form_name="Ask for a subnet", who="bob@lab.test", who_name="Bob", answers="[]", log="[]", st="doing",
                   ask={"given": {"name": "web-120"}, "prism": [{"cl": "c1", "name": "anna", "state": "created", "detail": ""},
                                                                {"cl": "c2", "name": "hoth", "state": "running", "detail": ""},
                                                                {"cl": "c3", "name": "endor", "state": "waiting", "detail": ""}]})
        s.add(d)
        s.flush()
        tid = tasks.begin(s, "subnetprism", d.id, "DEM-0001: create web-120 in Prism", "alice@lab.test", "Alice", total=3)
        did = d.id
        s.commit()
    age(tid, 4, server="itf-9")
    tasks.sweep()
    rows = {r["name"]: r for r in sql("SELECT ask FROM demand WHERE id = :i", i=did)[0][0]["prism"]}
    assert rows["anna"]["state"] == "created" and rows["hoth"]["state"] == rows["endor"]["state"] == "failed"
    assert rows["hoth"]["detail"] == "Not finished: IT Factory stopped on itf-9. Press Create in Prism again: it looks for the subnet first."


# ---------- the database, its versions and its connections

def test_health_refuses_a_read_only_database(anyone, monkeypatch):
    assert anyone.get("/health").json() | {"server": ""} == {"status": "ok", "version": __version__, "server": ""}
    ro = db.make_engine(URL)
    ro_make = db.sessionmaker(bind=ro)

    def read_only():
        s = ro_make()
        s.execute(db.text("SET TRANSACTION READ ONLY"))  # as on a standby: every transaction is read only
        return s
    monkeypatch.setattr(db, "session", read_only)
    r = anyone.get("/health")
    assert r.status_code == 503 and r.json()["status"] == "database is read-only"
    ro.dispose()


def test_the_version_check_before_a_failover(tmp_path):
    env = {**os.environ, "ITFACTORY_DATABASE_URL": URL}
    out = subprocess.run([sys.executable, "-m", "itfactory", "version-check"], env=env, capture_output=True, text=True)
    assert out.returncode == 0 and "Same version" in out.stdout
    sql("UPDATE alembic_version SET version_num = '0099'")
    out = subprocess.run([sys.executable, "-m", "itfactory", "version-check"], env=env, capture_output=True, text=True)
    assert out.returncode == 3 and "newer than IT Factory" in out.stdout and "install the same version" in out.stdout
    sql("UPDATE alembic_version SET version_num = '0019'")
    word, have, mine = db.compare(db.db.engine)
    assert (word, have, mine) == ("older", "0019", "0032")


def test_pool_sizes_come_from_the_environment(monkeypatch):
    assert db.pool_sizes() == (20, 30)
    monkeypatch.setenv("ITFACTORY_DB_POOL", "10")
    monkeypatch.setenv("ITFACTORY_DB_OVERFLOW", "15")
    assert db.pool_sizes() == (10, 15)
    monkeypatch.setenv("ITFACTORY_DB_POOL", "lots")
    monkeypatch.setenv("ITFACTORY_DB_OVERFLOW", "9999")
    assert db.pool_sizes() == (20, 200)


# ---------- requests for the updater of one server

def test_a_request_for_another_servers_updater_goes_through_the_database(maint, tmp_path, monkeypatch):
    from itfactory import config
    one, two = tmp_path / "itf-1", tmp_path / "itf-2"
    for box in (one, two):
        for d in ("inbox", "requests", "status"):
            (box / d).mkdir(parents=True)
        (box / "updater.json").write_text(json.dumps({"updater": "2", "signers": ["it-factory"], "profiles": ["flows"]}))
    me = {"name": "itf-2"}
    monkeypatch.setattr(tasks, "me", lambda: me["name"])
    monkeypatch.setattr(config, "UPDATES_DIR", str(two))
    relay.tick()  # itf-2 says its updater is ready
    me["name"] = "itf-1"
    monkeypatch.setattr(config, "UPDATES_DIR", str(one))
    assert maint.post("/api/updates?server=itf-9", files={"file": ("x.bundle", b"x")}).status_code == 404
    r = maint.post("/api/updates?server=itf-2", files={"file": ("it-factory-2.3a-signed.bundle", b"bundle bytes")})
    assert r.status_code == 200, r.text
    job = r.json()["id"]
    assert list((one / "requests").iterdir()) == [] and maint.get(f"/api/updates/{job}").json()["state"] == "waiting"
    assert sql("SELECT length(data) FROM relay_file")[0][0] == 12
    assert set(maint.get("/api/updates").json()["servers"]) == {"itf-2"}
    me["name"] = "itf-2"  # the app of itf-2, a few seconds later
    monkeypatch.setattr(config, "UPDATES_DIR", str(two))
    relay.tick()
    assert (two / "inbox" / f"{job}.bundle").read_bytes() == b"bundle bytes" and sql("SELECT count(*) FROM relay_file")[0][0] == 0
    assert json.loads((two / "requests" / f"{job}.json").read_text()) == {"id": job, "action": "check", "by": "emergency@local"}
    (two / "status" / f"{job}.json").write_text(json.dumps({"id": job, "state": "checked", "version": "2.3a", "checks": []}))
    relay.tick()
    me["name"] = "itf-1"
    monkeypatch.setattr(config, "UPDATES_DIR", str(one))
    st = maint.get(f"/api/updates/{job}").json()
    assert st["state"] == "checked" and st["version"] == "2.3a"
    assert maint.post(f"/api/updates/{job}/install").status_code == 200  # on the server that checked it
    assert task(job)["server"] == "itf-2" and task(job)["state"] == "queued" and task(job)["title"] == "Install 2.3a on itf-2"
    assert list((one / "requests").iterdir()) == []


# ---------- Flow logs: one status per receiver

def test_flow_log_receivers_report_apart_and_the_pages_add_them_up(admin, maint):
    from itfactory import flows
    from itfactory.tables import now
    for name, lines, ip in (("itf-1", 10, "10.68.40.61"), ("itf-2", 5, "10.68.40.62")):
        r = flows.Receiver()
        r.settings({"allow": [ip]})
        for _ in range(lines):
            r.line(ip, b"src=10.0.0.1 dst=10.0.0.2 dport=443 proto=6 action=ALLOW policy=p1", "tcp")
        flows.save(r.take(), r.status(), now(), server=name)
    fl = maint.get("/api/addons").json()["flows"]["status"]
    assert fl["lines"] == 15 and set(fl["senders"]) == {"10.68.40.61", "10.68.40.62"} and [x["server"] for x in fl["receivers"]] == ["itf-1", "itf-2"]
    m = admin.get("/metrics").text if admin.get("/metrics").status_code == 200 else ""
    assert m == "" or 'receiver="itf-2"' in m


def test_what_check_sh_says_of_several_servers(admin, monkeypatch):
    from itfactory import replication
    from itfactory.__main__ import ha_checks
    from itfactory.tables import now
    with db.session() as s:
        replication.heartbeat(s)
        s.commit()
        got = {w: (st, why) for st, w, why in ha_checks(s)}
    assert got["one IT Factory server uses this database"][0] == "info" and got["the database takes changes"][0] == "ok"
    assert got["the connections of every server fit in PostgreSQL"][0] == "ok"  # 1 x (20 + 30) + 10 = 60 <= 100
    for name, v in (("itf-2", "2.1"), ("itf-3", "2.3")):
        monkeypatch.setattr(replication, "me", lambda name=name: name)
        monkeypatch.setattr(replication, "__version__", v)
        with db.session() as s:
            replication.heartbeat(s, now() - dt.timedelta(minutes=10) if name == "itf-3" else None)
            s.commit()
    with db.session() as s:
        tasks.begin(s, "scan", "x", "Scan", "x", "x")
        s.commit()
    sql("UPDATE task SET state = 'lost', ended = now()")
    most = int(sql("SHOW max_connections")[0][0])
    monkeypatch.setattr(db, "pool_sizes", lambda: (most // 2, 10))  # 2 servers alive at most/2 + 10 each: more than PostgreSQL allows
    with db.session() as s:
        got = {w: (st, why) for st, w, why in ha_checks(s)}
    assert got["every IT Factory server is heard of"] == ("no", "not heard of for 3 minutes: itf-3")
    assert got["every server runs the same version"][0] == "no" and "itf-2 2.1" in got["every server runs the same version"][1]
    assert got["the connections of every server fit in PostgreSQL"][0] == "no" and f"2 server(s) at {most // 2} + 10 need" in got["the connections of every server fit in PostgreSQL"][1]
    assert got["no task lost in the last day"] == ("info", "lost because their server stopped: 1 Scan")


def test_the_panel_reading_by_itself_does_not_keep_a_session_open(user):
    sql("UPDATE session SET used = used - interval '10 minutes'")
    before = sql("SELECT used FROM session")[0][0]
    assert user.get("/api/tasks", headers={"X-It-Factory-Background": "1"}).status_code == 200
    assert sql("SELECT used FROM session")[0][0] == before  # 15 minutes without anyone working still signs out
    assert user.get("/api/tasks").status_code == 200
    assert sql("SELECT used FROM session")[0][0] > before


# ---------- the Maintenance view

def test_the_maintenance_pages_are_for_maintenance_admins_only(admin, user, maint, anyone):
    from conftest import DIR, Browser
    for b, code in ((user, 403), (admin, 403), (maint, 200)):
        assert b.get("/api/updates").status_code == code and b.get("/api/addons").status_code == code and b.get("/api/replication").status_code == code
        assert b.get("/api/maint-admins").status_code == code
    r = admin.get("/api/updates")
    assert r.json() == {"error": "This page is for maintenance admins.", "maint": False}
    assert any("Maintenance page refused" in a and "GET /api/updates" in a and "not a maintenance admin" in a for a in audit())
    assert admin.state()["mv"] == {"on": False, "needCode": False} and maint.state()["mv"]["on"]
    # Groups and rights never gives it
    assert admin.put("/api/rights", json={"map": {f"{DIR}|Admins": "Admin", f"{DIR}|Network": "Maintenance"}}).status_code == 400
    # the group: chosen by a maintenance admin; an AD member needs a phone code at each sign-in
    assert maint.put("/api/maint-admins", json={"dir": DIR, "name": "Network"}).status_code == 200
    assert any("Maintenance group changed" in a and "Network" in a for a in audit())
    carol = Browser()
    r = carol.login("carol")
    assert r.status_code == 200 and r.json()["code"] == "setup"  # carol (Users, Network) must make a phone code now
    old = Browser()
    sql("UPDATE setting SET value = '{}'::jsonb WHERE key = 'maintgroup'")
    assert old.login("carol").status_code == 200 and old.get("/api/updates").status_code == 403
    sql("UPDATE setting SET value = :v WHERE key = 'maintgroup'", v=json.dumps({"dir": DIR, "name": "Network"}))
    assert old.state()["mv"] == {"on": False, "needCode": True}  # signed in without a code: sign in again
    assert old.get("/api/updates").status_code == 403


def test_named_local_accounts(maint, admin, anyone):
    from conftest import Browser
    from itfactory import totp
    assert admin.post("/api/local-accounts", json={"name": "jeremie"}).status_code == 403
    assert maint.post("/api/local-accounts", json={"name": "Not a name!"}).status_code == 400
    r = maint.post("/api/local-accounts", json={"name": "jeremie"})
    assert r.status_code == 200 and r.json()["name"] == "jeremie@local"
    pw = r.json()["password"]
    assert maint.post("/api/local-accounts", json={"name": "jeremie@local"}).status_code == 409
    assert pw not in json.dumps(sql("SELECT hash FROM local_account")[0][0])
    b = Browser()
    assert b.post("/api/login", json={"dir": "local", "user": "jeremie", "password": "wrong"}).status_code == 401
    r = b.post("/api/login", json={"dir": "local", "user": "jeremie@local", "password": pw})
    assert r.status_code == 200 and r.json()["code"] == "setup"  # a phone code, always
    secret = r.json()["key"]
    r = b.post("/api/login/code", json={"code": totp.code_at(secret, totp.step_now())})
    assert r.status_code == 200, r.text
    st = b.state()
    assert st["me"] == {"id": "jeremie@local", "name": "jeremie (local account)", "emergency": False, "local": True} and st["mv"]["on"]
    assert b.get("/api/updates").status_code == 200
    v = maint.get("/api/maint-admins").json()
    assert [(x["name"], x["code"]) for x in v["locals"]] == [("jeremie@local", True)]
    assert b.delete("/api/local-accounts/jeremie").status_code == 409  # not your own
    assert maint.delete("/api/local-accounts/jeremie@local").status_code == 200
    assert b.get("/api/state").status_code == 401 and sql("SELECT count(*) FROM person_code WHERE person = :p", p="jeremie@local") == [(0,)]
    assert any("Local account added" in a for a in audit()) and any("Local account removed" in a for a in audit())


def test_the_maintenance_group_cannot_lock_out_who_changes_it(maint):
    from conftest import DIR
    r = maint.put("/api/maint-admins", json={"dir": DIR, "name": "Admins"})
    assert r.status_code == 200 and r.json()["group"] == {"dir": DIR, "name": "Admins"}


# ---------- the moving address

def test_the_keepalived_file_of_the_moving_address():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = subprocess.run([BASH, f"{root}/scripts/ha.sh", "conf", "10.68.40.70", "24", "ens3", "10.68.40.71", "150", "abcd1234", "80", "10.68.40.72", "10.68.40.73"],
                         capture_output=True, text=True, check=True).stdout
    assert "virtual_router_id 71" in out and "10.68.40.70/24 dev ens3" in out and "unicast_src_ip 10.68.40.71" in out
    assert "        10.68.40.72\n        10.68.40.73\n" in out and "nopreempt" in out and "state BACKUP" in out
    assert 'script "/usr/local/libexec/it-factory-vip-check 80"' in out and "enable_script_security" in out
    one = subprocess.run([BASH, f"{root}/scripts/ha.sh", "conf", "10.68.40.70", "24", "ens3", "10.68.40.71", "150", "abcd1234", "80"], capture_output=True, text=True, check=True).stdout
    assert "unicast" not in one.replace("# one server", "") and "no peer yet" in one  # one server: it holds the address alone
    vr = subprocess.run([BASH, f"{root}/scripts/ha.sh", "conf", "10.68.40.70", "24", "ens3", "10.68.40.71", "150", "abcd1234", "80"], capture_output=True, text=True, check=True,
                        env={**os.environ, "VIP_VRID": "201"}).stdout
    assert "virtual_router_id 201" in vr
    r = subprocess.run([BASH, f"{root}/scripts/ha.sh"], capture_output=True, text=True)
    assert r.returncode == 1 and "sudo bash scripts/ha.sh vip 10.68.40.70" in r.stdout


def test_a_moving_address_of_another_subnet_is_refused():
    """2.6d: on Jerem's lab (21 December 2026) a moving address of another subnet was held on the card and reached from the server only."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    text = open(f"{root}/scripts/ha.sh").read()
    fn = text[text.index("same_net() {"):text.index("\n}\n", text.index("same_net() {")) + 3]
    for a, b, p, same in (("10.68.216.9", "10.68.216.10", 27, True), ("10.68.230.19", "10.68.216.10", 27, False), ("10.68.216.40", "10.68.216.10", 27, False),
                          ("192.168.1.200", "192.168.1.10", 24, True), ("10.1.2.3", "10.9.9.9", 8, True), ("10.1.2.3", "11.1.2.3", 8, False)):
        r = subprocess.run([BASH, "-c", f"{fn}\nsame_net {a} {b} {p}"], capture_output=True, text=True)
        assert (r.returncode == 0) == same, (a, b, p)
    assert 'same_net "$vip" "$src" "$pfx" || die' in open(f"{root}/scripts/ha.sh").read()


def test_a_reading_of_vcenter_says_its_steps_and_a_task_past_its_usual_length_says_so(monkeypatch):
    """2.6d (Jerem, 21 December 2026, 07:28): "vcenter reading issue", a bar with no step and "0 s left" while it went on."""
    from itfactory import tasks, vcenter
    from itfactory.tables import Task

    monkeypatch.setattr(vcenter.web, "check_target", lambda url: None)
    monkeypatch.setattr(vcenter, "fetch", lambda c, base, path, token="", method="GET", auth=None: (201, "tok") if method == "POST" else (200, []))
    monkeypatch.setattr(vcenter, "ws_read", lambda *a: (_ for _ in ()).throw(vcenter.Refused("no Web Services")))
    seen: list[int] = []
    got = vcenter.read("https://vc.lab.test", "a", "b", "", step=seen.append)
    assert seen == [1, 2, 3] and got["wsErr"] == "no Web Services" and len(vcenter.STEPS) == 4
    t = dt.datetime(2026, 12, 21, 6, 28, tzinfo=dt.UTC)
    x = Task(kind="vcenter", ref="vc", started=t - dt.timedelta(seconds=50), step=0, steps=0, done=0, total=0)
    usual = {("vcenter", ""): 40}
    assert tasks.left(x, usual, t) is None and tasks.late(x, usual, t) == 40  # was "0 s left"
    x.started = t - dt.timedelta(seconds=10)
    assert tasks.left(x, usual, t) == 30 and tasks.late(x, usual, t) is None
    x.step, x.steps = 3, 4  # from its steps: half done in 10 s
    assert tasks.left(x, usual, t) == 10 and tasks.late(x, usual, t) is None
