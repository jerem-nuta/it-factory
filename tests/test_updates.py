"""1.0f: Administration, Updates, the IT Factory side. The updater itself is tested in test_updater.py."""

import json
import os

import pytest
from conftest import audit, sql
from itfactory import __version__, automation, config, db, relay, tasks


@pytest.fixture
def box(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "UPDATES_DIR", str(tmp_path))
    return tmp_path


def updater_here(box):
    for d in ("inbox", "requests", "status"):
        os.makedirs(box / d, exist_ok=True)
    (box / "updater.json").write_text(json.dumps({"updater": "1", "signers": ["jerem@dev01 (SHA256:abc)"]}))


def test_without_the_updater_nothing_can_be_sent(maint, box):
    st = maint.get("/api/updates").json()
    assert st["ready"] is False and st["version"] == __version__
    assert maint.post("/api/updates", files={"file": ("a.bundle", b"x")}).status_code == 503


def test_only_admins(user, box):
    updater_here(box)
    assert user.get("/api/updates").status_code == 403
    assert user.post("/api/updates", files={"file": ("a.bundle", b"x")}).status_code == 403


def test_upload_check_install_back(maint, box):
    updater_here(box)
    st = maint.get("/api/updates").json()
    assert st["ready"] and st["signers"] == ["jerem@dev01 (SHA256:abc)"] and st["history"] == []
    job = maint.post("/api/updates", files={"file": ("it-factory-1.0g-signed.bundle", b"bundle bytes")}).json()["id"]
    assert (box / "inbox" / f"{job}.bundle").read_bytes() == b"bundle bytes"
    assert json.loads((box / "requests" / f"{job}.json").read_text()) == {"id": job, "action": "check", "by": "emergency@local"}
    assert maint.get(f"/api/updates/{job}").json()["state"] == "waiting"
    assert maint.post(f"/api/updates/{job}/install").status_code == 409  # not checked yet
    (box / "status" / f"{job}.json").write_text(json.dumps({"id": job, "state": "checked", "version": "1.0g"}))
    assert maint.post(f"/api/updates/{job}/install").status_code == 200
    assert json.loads((box / "requests" / f"{job}.json").read_text())["action"] == "install"
    assert any("Update asked" in a for a in audit())
    assert maint.post("/api/updates/back").status_code == 409  # nothing installed through the page yet
    (box / "history.json").write_text(json.dumps([{"ver": "1.0g", "prev": "x", "backup": "backups/b.dump"}]))
    back = maint.post("/api/updates/back").json()["id"]
    assert json.loads((box / "requests" / f"{back}.json").read_text())["action"] == "back"
    assert maint.get("/api/updates/../../etc").status_code == 404 and maint.get("/api/updates/zz").status_code == 404


def test_a_file_cut_on_its_way_is_refused(maint, box):
    """2.6g (Jerem, 22 December 2026, 16:04): 62,978,223 bytes came, and the end was missing."""
    updater_here(box)
    r = maint.post("/api/updates?size=20", files={"file": ("it-factory-2.6f-signed.bundle", b"x" * 12)})
    assert r.status_code == 400 and r.json()["error"] == "The file came cut: 12 of 20 bytes. Choose it again."
    assert maint.post("/api/updates?size=12", files={"file": ("it-factory-2.6f-signed.bundle", b"x" * 12)}).status_code == 200


def test_the_page_says_how_many_other_servers_follow(maint, box):
    """2.3b: with the servers of Deployment and recovery, each new version goes to the others after this one."""
    updater_here(box)
    assert maint.get("/api/updates").json()["others"] == 0
    servers = [{"name": "itf-1", "ip": "10.0.0.11", "role": "primary"}, {"name": "itf-2", "ip": "10.0.0.12", "role": "replica"},
               {"name": "itf-3", "ip": "10.0.0.13", "role": "joining"}]
    (box / "updater.json").write_text(json.dumps({"updater": "3", "signers": [], "ha": {"servers": servers}}))
    assert maint.get("/api/updates").json()["others"] == 1  # one joining does not take updates yet


# ---------- 2.7b: an update waits for the end of what runs (Jerem, 23 December 2026, 21:19: "add to queue to avoid kill a task running")


@pytest.fixture
def checked(maint, box):
    updater_here(box)
    job = maint.post("/api/updates", files={"file": ("it-factory-2.7f-signed.bundle", b"bundle bytes")}).json()["id"]
    (box / "status" / f"{job}.json").write_text(json.dumps({"id": job, "state": "checked", "version": "2.7f"}))
    relay.tick()
    (box / "requests" / f"{job}.json").unlink()
    return job


def work(kind="library", title="Fetch PostgreSQL 18.6", **more):
    with db.session() as s:
        t = tasks.begin(s, kind, "x", title, "x", "x", **more)
        s.commit()
    return t


def asked(box, job):
    p = box / "requests" / f"{job}.json"
    return json.loads(p.read_text())["action"] if p.exists() else None


def state(job):
    return sql("SELECT state FROM task WHERE id = :i", i=job)[0][0]


def test_an_update_waits_for_the_end_of_what_runs(maint, admin, box, checked):
    t = work()
    r = maint.post(f"/api/updates/{checked}/install").json()
    assert [b["title"] for b in r["busy"]] == ["Fetch PostgreSQL 18.6"] and asked(box, checked) is None, "nothing begins before the choice"
    assert maint.post(f"/api/updates/{checked}/install?when=end").json()["queued"] is True and state(checked) == "queued"
    relay.tick()
    st = maint.get(f"/api/updates/{checked}").json()
    assert (st["state"], st["action"], st["version"], len(st["busy"])) == ("queued", "install", "2.7f", 1) and asked(box, checked) is None
    assert maint.get("/api/updates").json()["waits"]["id"] == checked, "the page opened again finds it"
    # nothing long starts meanwhile; what ends an upload does, and so does a reading
    with pytest.raises(Exception, match="about to be updated"):
        work("automation", "DEM-0001")
    with pytest.raises(Exception, match="about to be updated"):
        work()
    end, scan = work(title="SHA-256 of a.iso", ends=True), work("scan", "Scan")
    tasks.Work(t).end("done")
    relay.tick()
    assert asked(box, checked) is None, "the file that came in is still compared"
    tasks.Work(end).end("done")
    relay.tick()
    assert asked(box, checked) == "install" and state(checked) == "running" and state(scan) == "running"
    # until the updater takes it, its file still has the answer of the check: that is not the end of the install
    relay.tick()
    assert state(checked) == "running"
    with pytest.raises(Exception, match="it restarts soon"):
        work()
    (box / "status" / f"{checked}.json").write_text(json.dumps({"id": checked, "action": "install", "state": "done", "version": "2.7f"}))
    relay.tick()
    assert state(checked) == "done" and work()
    said = "\n".join(audit())
    assert "Update waits 2.7f for the end of: Fetch PostgreSQL 18.6" in said


def test_a_wait_taken_back_or_cut_short(maint, user, box, checked):
    work()
    maint.post(f"/api/updates/{checked}/install?when=end")
    assert maint.post(f"/api/updates/{checked}/install?when=end").status_code == 409
    assert user.post(f"/api/updates/{checked}/cancel").status_code == 403
    assert maint.post(f"/api/updates/{checked}/cancel").status_code == 200 and maint.post(f"/api/updates/{checked}/cancel").status_code == 409
    assert maint.get(f"/api/updates/{checked}").json()["state"] == "checked" and maint.get("/api/updates").json()["waits"] is None and work(title="B")
    maint.post(f"/api/updates/{checked}/install?when=end")
    assert maint.post(f"/api/updates/{checked}/install?when=now").json()["queued"] is False
    assert asked(box, checked) == "install" and any("cutting: Fetch PostgreSQL 18.6, B" in a for a in audit())


def test_a_wait_gives_up_after_twelve_hours_and_nothing_running_means_no_wait(maint, box, checked, monkeypatch):
    t = work()
    maint.post(f"/api/updates/{checked}/install?when=end")
    monkeypatch.setattr(relay, "PATIENCE", relay.dt.timedelta(seconds=-1))
    relay.tick()
    st = maint.get(f"/api/updates/{checked}").json()
    assert st["state"] == "failed" and "this still runs: Fetch PostgreSQL 18.6" in st["error"] and asked(box, checked) is None and work(title="B")
    assert any("Update not installed" in a for a in audit())
    sql("UPDATE task SET state = 'done' WHERE kind = 'library'")
    (box / "status" / f"{checked}.json").write_text(json.dumps({"id": checked, "state": "checked", "version": "2.7f"}))
    job = maint.post("/api/updates", files={"file": ("again.bundle", b"x")}).json()["id"]
    (box / "status" / f"{job}.json").write_text(json.dumps({"id": job, "state": "checked", "version": "2.7f"}))
    assert t and maint.post(f"/api/updates/{job}/install?when=end").json()["queued"] is False and asked(box, job) == "install"


def test_every_kind_of_work_is_known():
    """A new kind of task: say whether a restart would cut it (tasks.WHOLE), or here why not."""
    import pathlib
    import re
    text = "\n".join(p.read_text() for p in pathlib.Path(automation.__file__).parent.rglob("*.py"))
    kinds = set(re.findall(r"tasks\.begin\((?:c\.)?s, \"([a-z0-9-]+)\"", text))
    again = {"prism", "vcenter", "scan", "s3", "nsx", "ndb"}  # readings and exports: made again by themselves
    inside = {"build"}  # goes on inside its VM, followed again after the restart
    assert kinds - tasks.WHOLE - again - inside == set() and len(kinds) > 10
