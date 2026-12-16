"""2.3b: Maintenance, Logs: one zip of the logs, secrets masked, for maintenance admins only.

scripts/logs.py runs here with stand-ins for docker, journalctl and ha.sh; the logs service (updater.py --logs) runs it
from a request as the page leaves it; the page hands the zip over and writes each download in Activity.
"""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import zipfile

import pytest
from conftest import audit

from itfactory import config, relay

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGS, HA = os.path.join(HERE, "scripts", "logs.py"), os.path.join(HERE, "scripts", "ha.sh")
BASH = shutil.which("bash") or "/bin/bash"
DBPW = "4f9a8c7d6e5b4a3f2e1d0c9b8a7f6e5d4c3b2a1f0e9d8c7b"
SECRETS = ["SuperSecret123", "Hunter2", "abcdefghijklmnopqrstuvwxyz012345", "abc123def456", "b3BlbnNzaC1rZXktdjEAAAAABG5vbmU", "eyJhbGciOiJIUzI1NiJ9",
           DBPW, "Vrrp-Pass-77", "NexusPass987", "ztf-token-0123456789abcdef"]
DOCKER = r"""#!/bin/bash
case "$*" in
  "compose ps -a -q") echo 0123456789abcdef0123;;
  "compose ps -a --services") printf 'app\ndb\n';;
  "compose ps -q --status running db") [ -n "$HA3" ] || echo 0123456789abcdef0124;;
  "compose --profile ha3 ps -q --status running pg") [ -z "$HA3" ] || echo 0123456789abcdef0125;;
  compose\ --profile\ ha3\ exec\ -T\ pg\ patronictl*) echo "| itf1 | 10.68.40.71 | Leader | running | 3 |"; echo "patronictl ${*:6}";;
  compose\ --profile\ ha3\ exec\ -T\ etcd\ etcdctl*) echo "https://10.68.40.71:2379 is healthy (etcdctl ${*:7})";;
  compose\ --profile\ ha3\ exec\ -T\ pg\ psql*) echo " standby | t (Patroni replica: ${*:6:4})";;
  compose\ logs*app)
    echo "2026-12-16T15:00:00Z INFO sign-in alice ok"
    echo "2026-12-16T15:00:01Z ERROR connect postgresql://itfactory:SuperSecret123@db:5432/itfactory failed"
    echo 'body {"username": "bob", "password": "Hunter2 with spaces", "remember": true}'
    echo "header Authorization: Bearer abcdefghijklmnopqrstuvwxyz012345"
    echo "query /api/x?token=abc123def456&next=1"
    echo "-----BEGIN OPENSSH PRIVATE KEY-----"
    echo "b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW"
    echo "-----END OPENSSH PRIVATE KEY-----"
    echo "jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJhbGljZSJ9.c2lnbmF0dXJlc2lnbmF0dXJl"
    echo "the database password %s in a line"
    echo "Wrong password for alice";;
  compose\ logs*db) echo "LOG: database system is ready to accept connections";;
  "compose ps -a") echo "it-factory-app-1  Up 2 hours (healthy)";;
  inspect*) echo "/it-factory-app-1  state=running  health=healthy  restarts=0";;
  compose\ exec*) echo " standby | f";;
  *) echo "docker stand-in: $*";;
esac
""" % DBPW
JOURNAL = """#!/bin/bash
echo "journal $*"
echo "2026-12-16T15:00:00+0100 itf1 keepalived[1]: auth_pass Vrrp-Pass-77 sent"
"""


@pytest.fixture
def host(tmp_path):
    """A server: the folder of IT Factory, /etc/it-factory, the shared folder, stand-ins for docker and journalctl."""
    app, etc, up, bin_ = tmp_path / "app", tmp_path / "etc", tmp_path / "updates", tmp_path / "bin"
    for d in (app / "itfactory", app / "scripts", etc / "addons", up / "status", bin_):
        d.mkdir(parents=True)
    (app / "itfactory" / "__init__.py").write_text('__version__ = "2.3b"\n')
    (app / ".env").write_text(f"ITFACTORY_HOST=itfactory.myhomelab.local\nDB_PASSWORD={DBPW}\nITFACTORY_COPY_NAME=itf1\n"
                              "PIP_INDEX_URL=https://nexus-user:NexusPass987@nexus.myhomelab.local/simple\n")
    (etc / "vip.conf").write_text("VIP=10.68.40.70\nVIP_PASS=Vrrp-Pass-77\n")
    (etc / "addons" / "ztf.token").write_text("ztf-token-0123456789abcdef\n")
    (etc / "master.key").write_text("the-master-key-never-read")
    shutil.copy(LOGS, app / "scripts" / "logs.py")
    for name, text in (("docker", DOCKER), ("journalctl", JOURNAL)):
        (bin_ / name).write_text(text)
        (bin_ / name).chmod(0o755)
    host.env = {**os.environ, "ITFACTORY_APP": str(app), "ITFACTORY_ETC": str(etc), "ITFACTORY_UPDATES_DIR": str(up), "HA_JSON": str(etc / "ha.json"),
                "PATH": f"{bin_}:{os.environ['PATH']}", "ITFACTORY_LOGS_ANY_USER": "1"}
    host.app, host.etc, host.up, host.tmp = app, etc, up, tmp_path
    return host


def run(host, *args, script=LOGS):
    return subprocess.run([sys.executable, script, *args], env=host.env, capture_output=True, text=True, timeout=120)


def read(path) -> dict:
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n).decode() for n in z.namelist()}


def test_masking():
    spec = importlib.util.spec_from_file_location("logs_script", LOGS)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    for before, after in (("DB_PASSWORD=abc", "DB_PASSWORD=***"), ("VIP_PASS=zz12", "VIP_PASS=***"), ('"Token": "a b c"', '"Token": "***"'),
                          ("secret: 'q r'", "secret: '***'"), ("x?api_key=K1&y=2", "x?api_key=***&y=2"), ("auth_pass Vrrp1", "auth_pass ***"),
                          ("Authorization: Basic dXNlcjpwYXNz", "Authorization: Basic ***"), ("smb://bob:pw@host/x", "smb://bob:***@host/x"),
                          ("a -----BEGIN RSA PRIVATE KEY-----\nMIIE\n-----END RSA PRIVATE KEY----- b", "a [a private key was removed] b"),
                          ("MIIE\n-----END PRIVATE KEY-----\nnext", "[the end of a private key was removed]\nnext"),
                          ("Wrong password for alice", "Wrong password for alice"), ("bypass=2", "bypass=2"), ("password:", "password:")):
        assert m.mask(before, []) == after, before
    assert m.mask("it is Vrrp-Pass-77 here", ["Vrrp-Pass-77"]) == "it is *** here"


def test_this_server_in_one_zip_every_secret_masked(host):
    r = run(host, "--out", str(host.tmp / "out.zip"), "--progress", "--by", "Jérémie Moreau")
    assert r.returncode == 0, r.stderr
    lines = r.stdout.splitlines()
    assert lines[0] == "STEPS The summary of the server|The containers and their logs|The logs of the system|The settings, the servers and the updates|The database|Close the zip"
    assert [x for x in lines if x.startswith("STEP ")][-1] == "STEP 6 Close the zip"
    result = json.loads(lines[-1].removeprefix("RESULT "))
    assert result["file"].startswith("it-factory-logs-itf1-") and result["servers"] == ["itf1 (this one)"] and result["missed"] == []
    files = read(host.tmp / "out.zip")
    top = result["file"].removesuffix(".zip")
    for name in ("README.txt", "itf1/summary.txt", "itf1/containers/status.txt", "itf1/containers/app.log", "itf1/containers/db.log", "itf1/system/errors.log",
                 "itf1/system/keepalived.txt", "itf1/it-factory/env.txt", "itf1/it-factory/updates.txt", "itf1/database/state.txt"):
        assert f"{top}/{name}" in files, name
    everything = "\n".join(files.values())
    assert not [s for s in SECRETS if s in everything] and "the-master-key-never-read" not in everything
    app_log = files[f"{top}/itf1/containers/app.log"]
    assert "postgresql://itfactory:***@db" in app_log and '"password": "***"' in app_log and "[a private key was removed]" in app_log
    assert "Wrong password for alice" in app_log  # words around a secret stay: only values go
    assert "DB_PASSWORD=***" in files[f"{top}/itf1/it-factory/env.txt"] and "Asked by Jérémie Moreau" in files[f"{top}/README.txt"]
    assert "Version:          2.3b" in files[f"{top}/itf1/summary.txt"]


def test_every_server_one_folder_each_and_the_lost_one_said(host):
    (host.etc / "ha.json").write_text(json.dumps({"servers": [{"name": "itf1", "ip": "10.0.0.1", "role": "primary"}, {"name": "itf2", "ip": "10.0.0.2", "role": "replica"},
                                                              {"name": "itf3", "ip": "10.0.0.9", "role": "replica"}]}))
    other = host.tmp / "app2"
    (other / "itfactory").mkdir(parents=True)
    (other / "itfactory" / "__init__.py").write_text('__version__ = "2.3b"\n')
    (other / ".env").write_text(f"ITFACTORY_COPY_NAME=itf2\nDB_PASSWORD={DBPW}\n")
    (host.app / "scripts" / "ha.sh").write_text(f"""#!/bin/bash
[ "$1" = logs-of ] || exit 0
[ "$2" = 10.0.0.9 ] && {{ echo "ssh: connect to host 10.0.0.9 port 22: No route to host" >&2; exit 255; }}
ITFACTORY_APP={other} exec {sys.executable} {LOGS} --since "$3" --stdout
""")
    r = run(host, "--all", "--since", "1h", "--out", str(host.tmp / "all.zip"), "--progress")
    assert r.returncode == 0, r.stderr
    result = json.loads(r.stdout.splitlines()[-1].removeprefix("RESULT "))
    assert result["file"].startswith("it-factory-logs-all-") and result["servers"] == ["itf1 (this one)", "itf2"]
    assert result["missed"] == ["itf3 (10.0.0.9): ssh: connect to host 10.0.0.9 port 22: No route to host"]
    files = read(host.tmp / "all.zip")
    top = result["file"].removesuffix(".zip")
    assert f"{top}/itf1/summary.txt" in files and f"{top}/itf2/summary.txt" in files and f"{top}/itf2/containers/app.log" in files
    assert "itf3 (10.0.0.9): ssh: connect" in files[f"{top}/README.txt"] and DBPW not in "\n".join(files.values())


def test_from_the_shell_it_needs_root_and_a_known_period(host):
    env = {**host.env}
    env.pop("ITFACTORY_LOGS_ANY_USER")
    if os.geteuid() != 0:
        r = subprocess.run([sys.executable, LOGS], env=env, capture_output=True, text=True)
        assert r.returncode == 1 and "Run it with sudo" in r.stderr
    r = run(host, "--since", "2d")
    assert r.returncode == 2 and "invalid choice" in r.stderr


def test_ha_sh_checks_its_words_before_reaching_a_server(tmp_path):
    env = {**os.environ, "HA_SSHDIR": str(tmp_path / "ssh"), "HA_JSON": str(tmp_path / "ha.json")}
    for args, said in ((["logs-of", "10.0.0.256", "24h"], "Not an address."), (["logs-of", "10.0.0.2", "2d"], "The period is 1h, 24h or 7d."),
                       (["logs-of", "10.0.0.2", "24h"], "This server has no servers' key"), (["remote-logs", "1d"], "The period is 1h, 24h or 7d.")):
        r = subprocess.run([BASH, HA, *args], cwd=tmp_path, env=env, capture_output=True, text=True, input="")
        assert r.returncode == 1 and said in r.stderr, (args, r.stderr)


# ---------- the logs service: updater.py --logs

@pytest.fixture
def service(host):
    (host.up / "logs" / "requests").mkdir(parents=True)
    conf = host.tmp / "updater.conf"
    conf.write_text(f"app_dir={host.app}\nupdates_dir={host.up}\nsigners={host.tmp / 'signers'}\nself_update=no\n")

    def ask(**req):
        (host.up / "logs" / "requests" / f"{req['id']}.json").write_text(json.dumps({"by": "Jérémie Moreau", **req}))
        subprocess.run([sys.executable, f"{HERE}/scripts/updater.py", "--logs"], env={**host.env, "ITFACTORY_UPDATER_CONF": str(conf)}, check=True, timeout=180)
        f = host.up / "status" / f"{req['id']}.json"
        return json.loads(f.read_text()) if f.exists() else None
    ask.host = host
    return ask


def test_the_logs_service_makes_the_zip_for_it_factory_only(service):
    up = service.host.up
    st = service(id="0123456789abcdef", action="logs", since="24h", which="this")
    assert st["state"] == "done" and st["action"] == "logs" and st["by"] == "Jérémie Moreau", st
    assert [s["state"] for s in st["steps"]] == ["done"] * 6 and st["file"].startswith("it-factory-logs-itf1-") and st["size"] > 1000
    z = up / "logs" / "0123456789abcdef.zip"
    assert z.is_file() and z.stat().st_mode & 0o777 == 0o640 and not (up / "logs" / "0123456789abcdef.zip.part").exists()
    assert not [s for s in SECRETS if s in "\n".join(read(z).values())]
    assert not os.listdir(up / "logs" / "requests")


def test_the_logs_service_takes_only_its_own_requests_and_keeps_a_day(service):
    up = service.host.up
    for i, req in enumerate(({"action": "logs", "since": "2d", "which": "this"}, {"action": "logs", "since": "24h", "which": "these"},
                             {"action": "ha", "op": "add", "since": "24h", "which": "this"}, {"action": "logs", "since": ["24h"], "which": "this"})):
        assert service(id=f"{i:016x}", **req) is None, req
    assert service(id="0123456789ABCDEF", action="logs", since="24h", which="this") is None
    old = up / "logs" / "aaaaaaaaaaaaaaaa.zip"
    old.write_bytes(b"PK")
    os.utime(old, (1, 1))  # made long ago
    service(id="1123456789abcdef", action="logs", since="1h", which="this")
    assert not old.exists() and (up / "logs" / "1123456789abcdef.zip").exists()


# ---------- the page

@pytest.fixture
def box(tmp_path, monkeypatch):
    up = tmp_path / "updates"
    for d in ("inbox", "requests", "status", "logs/requests"):
        (up / d).mkdir(parents=True)
    monkeypatch.setattr(config, "UPDATES_DIR", str(up))
    (up / "updater.json").write_text(json.dumps({"updater": "3", "app": "/opt/it-factory", "ha": {}}))
    box.up = up
    return box


def finish(box, job, zip_bytes=b"PK\x05\x06" + b"\0" * 18, **more):
    """The logs service took the request and made the zip."""
    (box.up / "logs" / "requests" / f"{job}.json").unlink(missing_ok=True)
    name = "it-factory-logs-itf1-20261216-1612.zip"
    (box.up / "logs" / f"{job}.zip").write_bytes(zip_bytes)
    (box.up / "status" / f"{job}.json").write_text(json.dumps({"id": job, "action": "logs", "state": "done", "file": name, "size": len(zip_bytes),
                                                               "steps": [], "lines": [], "result": {"file": name, "missed": []}, **more}))
    relay.tick()


def test_only_maintenance_admins(admin, user, box):
    for b in (admin, user):
        assert b.get("/api/logs").status_code == 403
        assert b.post("/api/logs", json={"since": "24h", "which": "this"}).status_code == 403
        assert b.get("/api/logs/0123456789abcdef/zip").status_code == 403


def test_a_zip_asked_made_and_taken(maint, box):
    v = maint.get("/api/logs").json()
    assert v["ready"] and v["jobs"] == [] and v["app"] == "/opt/it-factory" and v["keepHours"] == 24
    assert maint.post("/api/logs", json={"since": "2d", "which": "this"}).status_code == 400
    assert maint.post("/api/logs", json={"since": "24h", "which": "all"}).status_code == 409  # one server
    r = maint.post("/api/logs", json={"since": "24h", "which": "this"})
    assert r.status_code == 200, r.text
    job = r.json()["id"]
    req = json.loads((box.up / "logs" / "requests" / f"{job}.json").read_text())
    assert req == {"id": job, "action": "logs", "since": "24h", "which": "this", "by": req["by"]} and not os.listdir(box.up / "requests")
    assert r.json()["jobs"][0]["state"] == "running"
    assert maint.post("/api/logs", json={"since": "1h", "which": "this"}).status_code == 409  # one at a time
    finish(box, job)
    j = maint.get("/api/logs").json()["jobs"][0]
    assert j["state"] == "done" and j["ready"] and j["file"] == "it-factory-logs-itf1-20261216-1612.zip" and j["since"] == "24h"
    z = maint.get(f"/api/logs/{job}/zip")
    assert z.status_code == 200 and z.content.startswith(b"PK") and z.headers["content-type"] == "application/zip"
    assert 'filename="it-factory-logs-itf1-20261216-1612.zip"' in z.headers["content-disposition"]
    said = audit()
    assert any(" Logs asked this server the last 24 hours" in x for x in said)
    assert any(" Logs downloaded it-factory-logs-itf1-20261216-1612.zip 1 KB" in x for x in said)
    (box.up / "logs" / f"{job}.zip").unlink()  # a day later
    assert maint.get(f"/api/logs/{job}/zip").status_code == 404
    assert not maint.get("/api/logs").json()["jobs"][0]["ready"]


def test_no_other_file_and_no_service_yet(maint, box):
    for bad in ("..%2F..%2Fetc%2Fpasswd", "0123456789ABCDEF", "0123456789abcdef"):
        assert maint.get(f"/api/logs/{bad}/zip").status_code == 404
    shutil.rmtree(box.up / "logs")
    v = maint.get("/api/logs").json()
    assert not v["ready"] and "install-updater.sh" in v["why"]
    assert maint.post("/api/logs", json={"since": "24h", "which": "this"}).status_code == 503


def test_every_server_when_there_are_several(maint, box):
    (box.up / "updater.json").write_text(json.dumps({"updater": "3", "ha": {"servers": [{"name": "itf1", "ip": "10.68.40.71", "role": "primary"},
                                                                                       {"name": "itf2", "ip": "10.68.40.72", "role": "replica"}]}}))
    r = maint.post("/api/logs", json={"since": "7d", "which": "all"})
    assert r.status_code == 200, r.text
    assert json.loads((box.up / "logs" / "requests" / f"{r.json()['id']}.json").read_text())["which"] == "all"
    assert [x["name"] for x in r.json()["servers"]] == ["itf1", "itf2"]


def test_with_three_servers_the_zip_has_what_patroni_and_etcd_say(host):
    host.env["HA3"] = "1"
    r = run(host, "--out", str(host.tmp / "out.zip"))
    assert r.returncode == 0, r.stderr
    files = read(host.tmp / "out.zip")
    get = lambda end: next(v for k, v in files.items() if k.endswith(end))  # noqa: E731
    assert "Patroni replica: pg psql -U postgres" in get("database/state.txt")  # the pg container here, as the superuser of its container
    p = get("database/patroni.txt")
    assert "| itf1 | 10.68.40.71 | Leader | running | 3 |" in p and "patronictl list -e" in p and "patronictl history" in p
    e = get("database/etcd.txt")
    assert "endpoint status --cluster -w table" in e and "endpoint health --cluster" in e and "member list -w table" in e
    assert "patroni.txt, etcd.txt" in get("README.txt")
