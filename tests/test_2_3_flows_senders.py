"""2.3: Flow logs senders. The refused senders are listed with Allow; the senders can follow the Prism Centrals of Components;
the allowed senders can also be written in the firewall (DOCKER-USER) of each server, through its updater."""

import json
import os
import shutil
import subprocess
import sys

import pytest
from conftest import audit, sql
from itfactory import config, flows, relay, tasks

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASH = shutil.which("bash") or "/bin/bash"
LINE = b"src=10.0.0.1 dst=10.0.0.2 dport=443 proto=6 action=ALLOW policy=p1"


@pytest.fixture
def two(tmp_path, monkeypatch):
    """Two servers whose updaters are ready and whose Flow logs are on; this one is itf-1."""
    me = {"name": "itf-2"}
    monkeypatch.setattr(tasks, "me", lambda: me["name"])
    for name in ("itf-2", "itf-1"):
        box = tmp_path / name
        for d in ("inbox", "requests", "status"):
            (box / d).mkdir(parents=True)
        (box / "updater.json").write_text(json.dumps({"updater": "2", "signers": ["it-factory"], "profiles": ["builtin-db", "flows"]}))
        me["name"] = name
        monkeypatch.setattr(config, "UPDATES_DIR", str(box))
        relay.tick()
    return tmp_path


def said(words):
    return any(words in line for line in audit())


def fw_tasks():
    return sql("SELECT server, state, args->'request'->>'turn', title FROM task WHERE kind = 'addon' ORDER BY server")


# ---------- the receiver

def test_the_refused_senders_are_listed_one_by_one(monkeypatch):
    monkeypatch.setattr(flows, "MAX_REFUSED", 3)
    r = flows.Receiver()
    r.settings({"allow": ["10.68.40.61"]})
    for ip in ("10.68.40.99", "10.68.40.99", "10.68.40.98", "10.68.40.97", "10.68.40.96"):
        r.line(ip, LINE, "tcp")
    st = r.status()
    assert st["others"] == 5 and st["lastOther"] == "10.68.40.96"
    assert {k: v["n"] for k, v in st["refused"].items()} == {"10.68.40.99": 2, "10.68.40.98": 1, "10.68.40.97": 1}  # the fourth: counted only
    r.settings({"allow": ["10.68.40.61", "10.68.40.99"]})  # allowed since: no longer listed
    assert set(r.status()["refused"]) == {"10.68.40.98", "10.68.40.97"}


def test_the_refused_senders_of_each_receiver_add_up():
    a = {"at": "2026-12-16T20:00:00+00:00", "refused": {"10.68.40.99": {"n": 2, "last": "2026-12-16T19:58:00+00:00"}}}
    b = {"at": "2026-12-16T20:00:10+00:00", "refused": {"10.68.40.99": {"n": 3, "last": "2026-12-16T19:59:00+00:00"},
                                                       "10.68.40.98": {"n": 1, "last": "2026-12-16T19:00:00+00:00"}}}
    m = flows.merged({"itf-1": a, "itf-2": b})
    assert m["refused"] == {"10.68.40.99": {"n": 5, "last": "2026-12-16T19:59:00+00:00"}, "10.68.40.98": {"n": 1, "last": "2026-12-16T19:00:00+00:00"}}


# ---------- Keep in step with Components

def test_keep_in_step_with_components(maint, two):
    from itfactory.routes.addons import sync_keep
    a = maint.post("/api/components", json={"name": "pc-workload1", "kind": "Prism Central", "ips": ["10.68.40.53", "10.68.40.54"]})
    assert a.status_code == 200
    body = {"on": True, "tcp": True, "udp": True, "allow": ["10.68.253.59"], "vm": 14, "day": 90, "keep": True, "fw": False}
    v = maint.put("/api/flows-settings", json=body).json()
    assert v["flows"]["cfg"]["allow"] == ["10.68.40.53", "10.68.40.54"] and v["flows"]["cfg"]["keep"] is True  # the typed address is not kept
    assert said("pc-workload1 (10.68.40.54) (kept in step with Components); detail per VM 14 days")
    assert not sync_keep()  # nothing new
    assert maint.post("/api/components", json={"name": "pc-dr", "kind": "Prism Central", "ips": ["10.70.40.53"]}).status_code == 200
    assert sync_keep()
    assert sql("SELECT value->'allow' FROM setting WHERE key = 'flows'")[0][0] == ["10.68.40.53", "10.68.40.54", "10.70.40.53"]
    assert said("Flow logs Flow logs changed  kept in step with Components: from 10.68.40.53, 10.68.40.54, 10.70.40.53")
    assert not sync_keep() and fw_tasks() == []  # the firewall is off: no server asked
    maint.delete(f"/api/components/{a.json()['id']}")
    assert sync_keep() and sql("SELECT value->'allow' FROM setting WHERE key = 'flows'")[0][0] == ["10.70.40.53"]


def test_without_keep_components_change_nothing(maint, two):
    from itfactory.routes.addons import sync_keep
    maint.put("/api/flows-settings", json={"allow": ["10.68.253.59"]})
    maint.post("/api/components", json={"name": "pc-dr", "kind": "Prism Central", "ips": ["10.70.40.53"]})
    assert not sync_keep() and sql("SELECT value->'allow' FROM setting WHERE key = 'flows'")[0][0] == ["10.68.253.59"]


# ---------- the firewall of each server

def test_the_firewall_is_asked_of_each_server_when_it_changes(maint, two):
    from itfactory.routes.addons import sync_keep
    body = {"allow": ["10.68.40.53"], "fw": False}
    maint.put("/api/flows-settings", json=body)
    assert fw_tasks() == []
    v = maint.put("/api/flows-settings", json={**body, "fw": True})
    assert v.status_code == 200, v.text
    assert fw_tasks() == [("itf-1", "running", "firewall", "Flow logs firewall on itf-1"), ("itf-2", "queued", "firewall", "Flow logs firewall on itf-2")]
    job = sql("SELECT id FROM task WHERE server = 'itf-1'")[0][0]
    assert json.loads((two / "itf-1" / "requests" / f"{job}.json").read_text()) == {"id": job, "action": "addon", "addon": "flows", "turn": "firewall",
                                                                                   "by": "emergency@local"}
    assert said("detail per VM 14 days, totals per day 90 days; firewall on, asked to itf-1, itf-2")
    maint.put("/api/flows-settings", json={**body, "fw": True})  # nothing changed: nothing asked
    assert len(fw_tasks()) == 2
    maint.put("/api/flows-settings", json={**body, "allow": ["10.68.40.53", "10.68.40.54"], "fw": True})  # a new sender
    assert len(fw_tasks()) == 4
    maint.put("/api/flows-settings", json={**body, "allow": ["10.68.40.53", "10.68.40.54"], "fw": False})  # off: the rules go
    assert len(fw_tasks()) == 6 and said("firewall off, asked to itf-1, itf-2")
    maint.put("/api/flows-settings", json={**body, "keep": True, "fw": True})
    n = len(fw_tasks())
    maint.post("/api/components", json={"name": "pc-dr", "kind": "Prism Central", "ips": ["10.70.40.53"]})
    assert sync_keep() and len(fw_tasks()) == n + 2  # kept in step: the firewalls follow


def test_a_server_without_flow_logs_is_not_asked(maint, two):
    sql("UPDATE setting SET value = jsonb_set(value, '{profiles}', '[\"builtin-db\"]') WHERE key = 'updater:itf-2'")
    maint.put("/api/flows-settings", json={"allow": ["10.68.40.53"], "fw": True})
    assert [x[0] for x in fw_tasks()] == ["itf-1"]


def test_the_updater_runs_only_the_firewall_part(tmp_path):
    app, up = tmp_path / "app", tmp_path / "updates"
    (app / "scripts").mkdir(parents=True)
    for d in ("inbox", "requests", "status"):
        (up / d).mkdir(parents=True)
    (app / ".env").write_text("COMPOSE_PROFILES=builtin-db,flows\n")
    (app / "scripts" / "setup-flows.sh").write_text('echo "flows $*"\n')
    conf = tmp_path / "updater.conf"
    conf.write_text(f"app_dir={app}\nupdates_dir={up}\nsigners={tmp_path / 'signers'}\nself_update=no\n")
    job = "0123456789abcdef"
    (up / "requests" / f"{job}.json").write_text(json.dumps({"id": job, "action": "addon", "addon": "flows", "turn": "firewall", "by": "emergency@local"}))
    subprocess.run([sys.executable, f"{HERE}/scripts/updater.py"], env={**os.environ, "ITFACTORY_UPDATER_CONF": str(conf)}, check=True)
    st = json.loads((up / "status" / f"{job}.json").read_text())
    assert st["state"] == "done" and st["lines"] == ["flows firewall"]


def test_the_firewall_script_writes_the_rules(tmp_path):
    """setup-flows.sh firewall with stand-in docker, iptables and systemctl: what it would run."""
    app, bin_ = tmp_path / "app", tmp_path / "bin"
    (app / "scripts").mkdir(parents=True)
    bin_.mkdir()
    log = tmp_path / "log"
    script = open(f"{HERE}/scripts/setup-flows.sh").read().replace("/etc/it-factory/flows-allow", str(tmp_path / "allow")) \
        .replace("/etc/systemd/system/", str(tmp_path) + "/")
    (app / "scripts" / "setup-flows.sh").write_text(script)
    (app / ".env").write_text("FLOWS_PORT=6514\n")
    (bin_ / "iptables").write_text(f'#!/bin/bash\necho "iptables $*" >> {log}\n[ "$1" = -D ] && exit 1\nexit 0\n')
    (bin_ / "systemctl").write_text(f'#!/bin/bash\necho "systemctl $*" >> {log}\n')
    (bin_ / "docker").write_text(f'#!/bin/bash\ncat {tmp_path / "said"}\n')
    for f in bin_.iterdir():
        f.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}"}

    def run(said):
        (tmp_path / "said").write_text(said)
        log.write_text("")
        r = subprocess.run([BASH, str(app / "scripts" / "setup-flows.sh"), "firewall"], env=env, capture_output=True, text=True, check=True)
        return r.stdout, log.read_text().splitlines()

    said, ran = run("fw on\n10.68.40.53\n10.68.40.54\n")
    assert "port 6514 takes lines only from 10.68.40.53 10.68.40.54" in said
    assert "iptables -A IT-FACTORY-FLOWS -s 10.68.40.53 -j RETURN" in ran and ran.index("iptables -A IT-FACTORY-FLOWS -j DROP") > \
        ran.index("iptables -A IT-FACTORY-FLOWS -s 10.68.40.54 -j RETURN")
    assert "iptables -I DOCKER-USER -p udp -m conntrack --ctorigdstport 6514 -j IT-FACTORY-FLOWS" in ran
    assert "systemctl enable -q it-factory-flows-firewall.service" in ran
    assert "firewall-again" in (tmp_path / "it-factory-flows-firewall.service").read_text()
    said, ran = run("fw off\n10.68.40.53\n")
    assert "not limited in the firewall" in said and not any(x.startswith("iptables -A") for x in ran) and "iptables -X IT-FACTORY-FLOWS" in ran
    said, ran = run("fw on\n10.68.40.53; rm -rf /\n")  # only addresses become rules
    assert [x for x in ran if "RETURN" in x] == []


def test_the_command_line_gives_the_list_for_the_script(maint, capsys):
    from itfactory.__main__ import main
    maint.put("/api/flows-settings", json={"allow": ["10.68.40.54", "10.68.40.53"], "fw": True})
    sys_argv = sys.argv
    try:
        sys.argv = ["itfactory", "flows-settings", "--addresses"]
        main()
    finally:
        sys.argv = sys_argv
    assert capsys.readouterr().out == "fw on\n10.68.40.54\n10.68.40.53\n"  # in the order given
