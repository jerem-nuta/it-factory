"""2.6j: an install that ended badly says so in Running tasks (Jerem's picture, 22 December 2026, 18:48: 2.6h still "Running", step 9 of 9)."""

import json
import os
import time

import pytest

from itfactory import config, db, relay, tasks
from itfactory.tables import Task

JOB = "a" * 16


@pytest.fixture
def said(admin, monkeypatch, tmp_path):
    """What the updater wrote of one install that runs here; gives its task after a look."""
    monkeypatch.setattr(config, "UPDATES_DIR", str(tmp_path))
    (tmp_path / "status").mkdir()
    with db.session() as s:
        s.add(Task(id=JOB, kind="update", ref=tasks.me(), server=tasks.me(), see="maint", started=relay.now(), beat=relay.now(), title="Install 2.6h", state="running", by="x", by_name="x", args={}))
        s.commit()

    def look(state, error="", old=0):
        steps = [{"label": f"Step {i}", "state": "done"} for i in range(8)] + [{"label": "Check that it works", "state": "run" if state == "running" else "failed"}]
        f = tmp_path / "status" / f"{JOB}.json"
        f.write_text(json.dumps({"id": JOB, "action": "install", "state": state, "error": error, "steps": steps}))
        os.utime(f, (time.time() - old,) * 2)
        relay.tick()
        with db.session() as s:
            x = s.get(Task, JOB)
            return x.state, x.detail
    return look


def test_every_end_the_updater_writes_ends_the_task(said):
    why = "2.6h did not pass its checks: container app is healthy. 2.6e does not pass its checks either."
    assert said("running") == ("running", "")
    assert said("broken", why) == ("failed", why)


def test_the_page_and_the_task_know_the_same_ends():
    import pathlib
    import re

    root = pathlib.Path(__file__).parent.parent
    wrote = set(re.findall(r'\.end\("(\w+)"', (root / "scripts/updater.py").read_text())) | {"rolledback"}
    assert wrote <= set(relay.END), wrote - set(relay.END)


def test_an_updater_that_was_cut_is_said(said):
    assert said("running", old=60 * 60)[0] == "running"  # a long build is not a fault
    state, why = said("running", old=relay.SILENT + 60)
    assert state == "lost" and "stopped during: Check that it works" in why


# ---------- the updater of a server that is updated with git pull (Jerem's, 22 December 2026, 19:00)


@pytest.fixture
def updater(tmp_path, monkeypatch):
    """scripts/updater.py as a module, on a folder of its own."""
    import importlib.util
    import pathlib

    src = pathlib.Path(__file__).parent.parent / "scripts/updater.py"
    spec = importlib.util.spec_from_file_location("updater_2_6j", src)
    u = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(u)
    (tmp_path / "app/scripts").mkdir(parents=True)
    (tmp_path / "app/scripts/updater.py").write_text("# the one of this version\n")
    monkeypatch.setattr(u, "APP", str(tmp_path / "app"))
    monkeypatch.delenv("IT_FACTORY_FRESH", raising=False)
    return u


def test_after_a_git_pull_the_updater_takes_the_one_of_the_code(updater, tmp_path, monkeypatch):
    old, started, kept = tmp_path / "it-factory-updater", [], []
    old.write_text("# an old one\n")
    monkeypatch.setattr(updater.os.path, "realpath", lambda p: "/usr/local/sbin/it-factory-updater" if p == str(old) else p)
    monkeypatch.setattr(updater, "keep_updater", lambda: (kept.append(1), old.write_text((tmp_path / "app/scripts/updater.py").read_text())))
    monkeypatch.setattr(updater.sys, "argv", ["it-factory-updater", "--logs"])
    updater.fresh(str(old), lambda *a: started.append(a))
    assert kept == [1] and started[0][1][1:] == [str(old), "--logs"] and started[0][2]["IT_FACTORY_FRESH"] == "yes"
    updater.fresh(str(old), lambda *a: started.append(a))
    assert len(started) == 1  # the same file: nothing to do
    old.write_text("# another\n")
    monkeypatch.setenv("IT_FACTORY_FRESH", "yes")
    updater.fresh(str(old), lambda *a: started.append(a))
    assert len(started) == 1  # never twice in a row
    monkeypatch.delenv("IT_FACTORY_FRESH")
    updater.fresh("/opt/it-factory/scripts/updater.py", lambda *a: started.append(a))
    assert len(started) == 1  # only the installed one


def test_a_dns_record_does_not_undo_an_update(updater, monkeypatch):
    import types

    said = 'OK      HTTPS answers, and the database works ({"status":"ok","version":"2.6j"})\n'
    dns = "PROBLEM the name it-factory.lab.test points to the moving address: it gives 192.0.2.9: point it to 192.0.2.19\n"
    out = {"x": said + dns}
    monkeypatch.setattr(updater, "run", lambda *a, **k: types.SimpleNamespace(stdout=out["x"], returncode=1))
    monkeypatch.setitem(updater.C, "wait", 0)
    was = {"HTTPS answers, and the database works", "the name it-factory.lab.test points to the moving address", "container app is healthy"}
    assert updater.works("2.6j", was) == ""
    out["x"] += "PROBLEM container app is healthy: starting\n"
    monkeypatch.setattr(updater.time, "sleep", lambda s: None)
    assert updater.works("2.6j", was) == "container app is healthy: starting"
