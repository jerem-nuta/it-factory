"""2.2: the ZTF container. Its job server (addons/ztf/jobs.py) with a stand-in ztf command, and the client of IT Factory."""

import importlib.util
import pathlib
import threading
import time

import pytest

from itfactory import ztf

ROOT = pathlib.Path(__file__).resolve().parent.parent
FAKE = """#!/usr/bin/env python3
# Stands in for ztf 2.1.1: init makes the state file; plan, apply, refresh and destroy print what they got.
import sys, time
a = sys.argv[1:]
if a[0] == "--version":
    print("ztf, version 2.1.1"); sys.exit(0)
def opt(name):
    return a[a.index(name) + 1]
if a[0] == "init":
    open(opt("-s"), "w").write("domains: {}\\n"); sys.exit(0)
text = open(opt("-i")).read()
print("ztf", a[0], "state", opt("-s"), "approve" if "--auto-approve" in a else "ask")
print("variables:", open(opt("--var-file")).read().strip().replace("\\n", " "))
if "SLOW" in text:
    time.sleep(30)
if "FAIL" in text:
    print("Error: Foundation Central refused the cluster"); sys.exit(2)
print("Apply complete" if a[0] == "apply" else "Done")
"""
INPUT = "clusters:\n  bk-paris-01:\n    admin_password: '{var.pe_admin}'\n    ipmi: '{var.ipmi}'\n"
SECRETS = {"pe_admin": "Pe-Admin-2026!", "ipmi": "Ipmi-Secret-77"}


@pytest.fixture
def server(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("ztf_jobs", ROOT / "addons" / "ztf" / "jobs.py")
    jobs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(jobs)
    fake = tmp_path / "ztf"
    fake.write_text(FAKE)
    fake.chmod(0o755)
    (tmp_path / "token").write_text("a-long-random-token\n")
    for d in ("state", "work"):
        (tmp_path / d).mkdir()
    jobs.TOKEN_FILE, jobs.STATE, jobs.WORK, jobs.ZTF = str(tmp_path / "token"), str(tmp_path / "state"), str(tmp_path / "work"), str(fake)
    jobs.VERSION = jobs.ztf_version()
    httpd = jobs.ThreadingHTTPServer(("127.0.0.1", 0), jobs.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setattr(ztf, "URL", f"http://127.0.0.1:{httpd.server_address[1]}")
    monkeypatch.setattr(ztf, "TOKEN_FILE", str(tmp_path / "token"))
    yield tmp_path
    httpd.shutdown()


def wait(job_id: str) -> dict:
    for _ in range(100):
        j = ztf.job(job_id)
        if j["state"] not in ("queued", "running"):
            return j
        time.sleep(0.1)
    raise AssertionError("the job did not end")


def test_health_needs_no_token_but_jobs_do(server):
    assert ztf.health() == {"ok": True, "ztf": "ztf, version 2.1.1", "running": 0}
    (server / "wrong").write_text("another-token")
    ztf.TOKEN_FILE = str(server / "wrong")  # put back by monkeypatch
    with pytest.raises(ztf.ZtfError, match="token"):
        ztf.job("00000000-0000-0000-0000-000000000000")


def test_apply_runs_with_the_passwords_masked_and_leaves_nothing_behind(server):
    j = ztf.submit("bk-paris-01", "apply", INPUT, "", SECRETS)
    assert j["state"] in ("queued", "running", "ok")
    j = wait(j["id"])
    assert j["state"] == "ok" and j["rc"] == 0
    lines = ztf.log(j["id"])["lines"]
    text = "\n".join(lines)
    assert "ztf apply" in text and "approve" in text and "Apply complete" in text
    assert "Pe-Admin-2026!" not in text and "Ipmi-Secret-77" not in text and text.count("••••••") == 2
    assert (server / "state" / "bk-paris-01" / "state.yml").exists()  # kept for destroy at the end of the booking
    assert list((server / "work").iterdir()) == []  # input.yml and the variables file are gone


def test_a_failed_apply_says_why(server):
    j = wait(ztf.submit("bk-paris-01", "apply", INPUT + "# FAIL\n", "", SECRETS)["id"])
    assert j["state"] == "failed" and j["rc"] == 2
    assert "Foundation Central refused" in ztf.log(j["id"])["lines"][-1]


@pytest.mark.parametrize(("cluster", "action", "text", "secrets", "why"), [
    ("bk-paris-01", "apply", INPUT, {"pe_admin": "x1234"}, "No value for ipmi"),
    ("bk-paris-01", "apply", INPUT + "  note: Pe-Admin-2026!\n", SECRETS, "A password is written in the files"),
    ("../etc", "apply", INPUT, SECRETS, "cluster:"),
    ("bk-paris-01", "apply", "", SECRETS, "input:"),
])
def test_jobs_that_are_refused(server, cluster, action, text, secrets, why):
    with pytest.raises(ztf.ZtfError, match=why):
        ztf.submit(cluster, action, text, "", secrets)
    with pytest.raises(ztf.ZtfError, match="plan, refresh, apply or destroy"):
        ztf.submit("bk-paris-01", "delete", INPUT, "", SECRETS)


def test_one_job_at_a_time_for_a_cluster_and_stop(server):
    slow = ztf.submit("bk-paris-01", "apply", INPUT + "# SLOW\n", "", SECRETS)
    with pytest.raises(ztf.ZtfError, match="one at a time per cluster"):
        ztf.submit("bk-paris-01", "destroy", INPUT, "", SECRETS)
    other = wait(ztf.submit("bk-fra-01", "plan", INPUT, "", SECRETS)["id"])  # another cluster goes on
    assert other["state"] == "ok"
    for _ in range(50):
        if ztf.job(slow["id"])["state"] == "running":
            break
        time.sleep(0.1)
    ztf.stop(slow["id"])
    assert wait(slow["id"])["state"] == "stopped"


def test_without_the_container(monkeypatch, tmp_path):
    monkeypatch.setattr(ztf, "TOKEN_FILE", str(tmp_path / "missing"))
    with pytest.raises(ztf.ZtfError, match="setup-ztf.sh"):
        ztf.job("x")
    (tmp_path / "t").write_text("t")
    monkeypatch.setattr(ztf, "TOKEN_FILE", str(tmp_path / "t"))
    monkeypatch.setattr(ztf, "URL", "http://127.0.0.1:9")
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")  # a proxy in the environment is never used for the container next door
    with pytest.raises(ztf.ZtfError, match="does not answer"):
        ztf.health()


def test_2_3_the_state_of_a_cluster_is_kept_in_the_database_and_sent_back(server, admin):
    """A job on another server goes on from the state kept in the database, not from its own empty volume."""
    j = wait(ztf.submit("bk-paris-01", "apply", INPUT, "", SECRETS)["id"])
    assert j["state"] == "ok"
    (server / "state" / "bk-paris-01" / "state.yml").write_text("domains: {bk-paris-01: created}\n")
    assert ztf.keep("bk-paris-01") and ztf.load("bk-paris-01") == "domains: {bk-paris-01: created}\n"
    from conftest import sql
    raw = sql("SELECT value::text, secret FROM setting WHERE key = 'ztf_state:bk-paris-01'")[0]
    assert "created" not in raw[0] and b"created" not in bytes(raw[1])  # sealed
    import shutil
    shutil.rmtree(server / "state" / "bk-paris-01")  # the volume of another server: empty
    j = wait(ztf.submit("bk-paris-01", "destroy", INPUT, "", SECRETS, ztf.load("bk-paris-01"))["id"])
    assert j["state"] == "ok"
    assert (server / "state" / "bk-paris-01" / "state.yml").read_text() == "domains: {bk-paris-01: created}\n"
    with pytest.raises(ztf.ZtfError, match="state:"):
        ztf.submit("bk-paris-01", "plan", INPUT, "", SECRETS, "x" * (600 << 10))
    ztf.forget("bk-paris-01")
    assert ztf.load("bk-paris-01") == "" and ztf.state_of("bk-paris-01") == ""
