"""1.0f: Administration, Updates, the IT Factory side. The updater itself is tested in test_updater.py."""

import json
import os

import pytest
from conftest import audit
from itfactory import __version__, config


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
