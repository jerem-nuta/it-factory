"""2.2: Administration, Add-ons. The updater runs only the setup script of an add-on, from its fixed list; the page asks for it,
follows it and logs its end; the setting of Flow logs is changed in the browser."""

import json
import os
import subprocess
import sys

import pytest
from conftest import audit, sql
from itfactory import config, ztf

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---------- the updater, as root on the server

@pytest.fixture
def root(tmp_path):
    """A server: the folder of IT Factory with its .env and two setup scripts that only print, and the shared folder."""
    app, up = tmp_path / "app", tmp_path / "updates"
    (app / "scripts").mkdir(parents=True)
    for d in ("inbox", "requests", "status"):
        (up / d).mkdir(parents=True)
    (app / ".env").write_text("POSTGRES_PASSWORD=never-shown\nCOMPOSE_PROFILES=builtin-db,flows\nFLOWS_ADDRESS=10.68.40.40\nFLOWS_PORT=5514\n"
                              "ZTF_BASE_IMAGE=naboo.emeagso2026.local/it-factory/ztf:2.1.1\nITFACTORY_SECRET_KEY=never-shown-either\n")
    (app / "scripts" / "setup-flows.sh").write_text('echo "flows $*"; echo "pwd $(pwd)"; echo "stdin $(cat | wc -c)"\n')
    (app / "scripts" / "setup-ztf.sh").write_text('echo "building ztf $*"; echo "no route to github.com" >&2; exit 3\n')
    conf = tmp_path / "updater.conf"
    conf.write_text(f"app_dir={app}\nupdates_dir={up}\nsigners={tmp_path / 'signers'}\nself_update=no\n")

    def ask(**req):
        (up / "requests" / f"{req['id']}.json").write_text(json.dumps({"by": "emergency@local", **req}))
        subprocess.run([sys.executable, f"{HERE}/scripts/updater.py"], env={**os.environ, "ITFACTORY_UPDATER_CONF": str(conf)}, check=True)
        return json.loads((up / "status" / f"{req['id']}.json").read_text()) if (up / "status" / f"{req['id']}.json").exists() else None
    ask.up, ask.app = up, app
    return ask


def test_the_updater_runs_the_script_of_the_add_on(root):
    st = root(id="0123456789abcdef", action="addon", addon="flows", turn="off")
    assert st["state"] == "done" and st["rc"] == 0 and st["addon"] == "flows" and st["turn"] == "off" and st["by"] == "emergency@local"
    assert st["startedAt"].endswith("+00:00") and st["endedAt"] >= st["startedAt"]
    assert st["lines"] == ["flows off", f"pwd {root.app}", "stdin 0"]  # in the folder of IT Factory, nothing typed in
    assert not os.listdir(root.up / "requests")
    hello = json.loads((root.up / "updater.json").read_text())
    assert hello["updater"] == "4" and hello["profiles"] == ["builtin-db", "flows"]  # 3: Deployment and recovery (2.3b); 4: NKP and Docker Hub (2.7b)
    assert hello["env"] == {"FLOWS_ADDRESS": "10.68.40.40", "FLOWS_PORT": "5514", "ZTF_BASE_IMAGE": "naboo.emeagso2026.local/it-factory/ztf:2.1.1"}
    assert "never-shown" not in (root.up / "updater.json").read_text()


def test_a_failed_script_says_why(root):
    st = root(id="1123456789abcdef", action="addon", addon="ztf", turn="on")
    assert st["state"] == "failed" and st["rc"] == 3 and st["lines"] == ["building ztf", "no route to github.com"]


def test_nothing_else_is_ever_run(root):
    for i, req in enumerate([{"addon": "monitoring", "turn": "on"}, {"addon": "flows", "turn": "on; rm -rf /"}, {"addon": "../x", "turn": "on"},
                             {"addon": "flows"}, {"addon": ["flows"], "turn": "on"}]):
        assert root(id=str(i) * 16, action="addon", **req) is None
    assert root(id="not-a-job", action="addon", addon="flows", turn="on") is None
    assert not os.listdir(root.up / "status")


# ---------- the page

@pytest.fixture
def box(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "UPDATES_DIR", str(tmp_path))
    monkeypatch.setattr(ztf, "URL", "http://127.0.0.1:9")  # nothing answers: ZTF is not running
    monkeypatch.setattr(ztf, "TOKEN_FILE", str(tmp_path / "ztf.token"))
    for d in ("inbox", "requests", "status"):
        (tmp_path / d).mkdir()
    (tmp_path / "updater.json").write_text(json.dumps({"updater": "2", "signers": [], "app": "/opt/it-factory", "profiles": ["flows"],
                                                       "env": {"FLOWS_ADDRESS": "10.68.40.40", "FLOWS_PORT": "5514"}}))
    return tmp_path


def test_only_admins(user, box):
    assert user.get("/api/addons").status_code == 403
    assert user.post("/api/addons/flows", json={"turn": "on"}).status_code == 403
    assert user.put("/api/flows-settings", json={"allow": []}).status_code == 403
    assert user.get("/api/addons/jobs/0123456789abcdef").status_code == 403


def test_the_page_says_what_runs(maint, box):
    v = maint.get("/api/addons").json()
    assert v["can"] and v["app"] == "/opt/it-factory" and v["busy"] == "" and v["jobs"] == {"flows": None, "ztf": None, "registry": None}
    fl, zt = v["flows"], v["ztf"]
    assert fl["on"] and (fl["address"], fl["port"]) == ("10.68.40.40", "5514") and fl["status"] is None and not fl["reporting"]
    assert fl["cfg"] == {"on": True, "tcp": True, "udp": True, "allow": [], "vm": 14, "day": 90, "keep": False, "fw": False}
    assert not zt["on"] and zt["health"] is None and "does not answer" in zt["why"] and zt["base"] == "" and not zt["token"]


def test_an_older_updater_or_none(maint, box):
    (box / "updater.json").write_text(json.dumps({"updater": "1", "signers": []}))
    v = maint.get("/api/addons").json()
    assert not v["can"] and "older than 2.2" in v["why"]
    assert maint.post("/api/addons/flows", json={"turn": "on"}).status_code == 503
    (box / "updater.json").unlink()
    assert "not installed" in maint.get("/api/addons").json()["why"]


def test_turning_on_then_the_end_goes_to_activity(maint, box):
    r = maint.post("/api/addons/ztf", json={"turn": "on"})
    assert r.status_code == 200
    job = r.json()["id"]
    assert json.loads((box / "requests" / f"{job}.json").read_text()) == {"id": job, "action": "addon", "by": "emergency@local", "addon": "ztf", "turn": "on"}
    assert r.json()["busy"] == "ztf" and r.json()["jobs"]["ztf"]["state"] == "waiting"
    assert maint.post("/api/addons/flows", json={"turn": "off"}).status_code == 409  # one at a time
    assert maint.post("/api/addons/rm", json={"turn": "on"}).status_code == 404 and maint.post("/api/addons/ztf", json={"turn": "up"}).status_code == 404
    # the updater takes it
    (box / "requests" / f"{job}.json").unlink()
    (box / "status" / f"{job}.json").write_text(json.dumps({"id": job, "action": "addon", "addon": "ztf", "turn": "on", "state": "running", "lines": ["Step 1/9"]}))
    assert maint.get(f"/api/addons/jobs/{job}").json()["lines"] == ["Step 1/9"]
    assert not any("Add-on turned" in a for a in audit())
    (box / "status" / f"{job}.json").write_text(json.dumps({"id": job, "action": "addon", "addon": "ztf", "turn": "on", "state": "done", "rc": 0,
                                                            "lines": ["Step 9/9", "ZTF is on.", ""]}))
    assert maint.get(f"/api/addons/jobs/{job}").json()["state"] == "done"
    maint.get("/api/addons")
    a = audit()
    assert sum("Add-on turned on" in x for x in a) == 1 and any("Add-on asked" in x and "turn on" in x for x in a)  # logged once
    assert "emergency@local Add-on turned on ZTF by the updater of the server" in a
    assert maint.post("/api/addons/flows", json={"turn": "off"}).status_code == 200  # free again
    assert maint.get("/api/addons/jobs/0123456789abcdef").status_code == 404 and maint.get("/api/addons/jobs/..%2F..").status_code == 404


def test_a_failure_and_an_updater_that_does_not_pick_it_up(maint, box):
    job = maint.post("/api/addons/flows", json={"turn": "on"}).json()["id"]
    os.utime(box / "requests" / f"{job}.json", (0, 0))  # waiting since long ago
    v = maint.get("/api/addons").json()
    assert v["jobs"]["flows"]["late"] and v["busy"] == ""  # another try is allowed
    (box / "requests" / f"{job}.json").unlink()
    (box / "status" / f"{job}.json").write_text(json.dumps({"id": job, "action": "addon", "addon": "flows", "turn": "on", "state": "failed", "rc": 1,
                                                            "lines": ["No IPv4 address with a default route on this server."]}))
    maint.get("/api/addons")
    assert "emergency@local Add-on not changed Flow logs turning on failed: No IPv4 address with a default route on this server." in audit()


def test_ztf_is_not_turned_off_during_a_job(maint, box, monkeypatch):
    monkeypatch.setattr(ztf, "health", lambda: {"ok": True, "ztf": "ztf 2.1.1", "running": 1})
    r = maint.post("/api/addons/ztf", json={"turn": "off"})
    assert r.status_code == 409 and "A ZTF job is running" in r.json()["error"]
    assert maint.get("/api/addons").json()["ztf"]["health"]["ztf"] == "ztf 2.1.1"


def test_flow_logs_settings(maint, box):
    pc = maint.post("/api/components", json={"name": "pc-workload1", "kind": "Prism Central", "ips": ["10.68.40.53", "10.68.40.54"]})
    assert pc.status_code == 200
    body = {"on": True, "tcp": True, "udp": False, "allow": ["10.68.40.53", "10.68.40.54", " 10.68.253.59", "10.68.40.53"], "vm": 7, "day": 120}
    v = maint.put("/api/flows-settings", json=body).json()
    assert v["flows"]["cfg"] == {"on": True, "tcp": True, "udp": False, "allow": ["10.68.40.53", "10.68.40.54", "10.68.253.59"], "vm": 7, "day": 120,
                                 "keep": False, "fw": False}
    assert v["flows"]["pcs"] == [{"id": pc.json()["id"], "name": "pc-workload1", "ips": ["10.68.40.53", "10.68.40.54"]}]
    assert "emergency@local Flow logs changed  on; TCP; from pc-workload1 (10.68.40.53), pc-workload1 (10.68.40.54), 10.68.253.59; detail per VM 7 days, totals per day 120 days" in audit()
    assert sql("SELECT value->'allow' FROM setting WHERE key = 'flows'")[0][0] == ["10.68.40.53", "10.68.40.54", "10.68.253.59"]
    for wrong, why in [({"allow": ["pc-workload1"]}, "is not an address"), ({"tcp": False, "udp": False}, "TCP, UDP or both"), ({"vm": 0}, "1 to 31"),
                       ({"day": 401}, "7 to 400"), ({"allow": [f"10.0.0.{i}" for i in range(70)]}, "At most 64")]:
        r = maint.put("/api/flows-settings", json={**body, **wrong})
        assert r.status_code == 400 and why in r.json()["error"], wrong


def test_the_health_of_the_receiver(maint, box):
    from itfactory import flows
    r = flows.Receiver()
    r.settings({"allow": ["10.68.40.53"]})
    r.line("10.68.40.53", b"src=10.0.0.1 dst=10.0.0.2 dport=443 proto=6 action=ALLOW policy=p1", "tcp")
    r.line("10.68.40.99", b"x", "tcp")
    sql("INSERT INTO setting (key, value) VALUES ('flows_status', CAST(:v AS jsonb))", v=json.dumps(r.status()))
    fl = maint.get("/api/addons").json()["flows"]
    assert fl["reporting"] and fl["age"] < 60 and fl["status"]["lines"] == 1 and fl["status"]["others"] == 1
    assert fl["status"]["senders"]["10.68.40.53"]["n"] == 1 and fl["size"] >= 0
