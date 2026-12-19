"""2.5e: several servers, as they behave on real ones (checks/docker: real Docker, SSH, Keepalived and PostgreSQL, tried for the first time on 19 December).

Each test keeps one thing that stopped Add a server, Make it the primary, Add two servers or a failover.
"""

import datetime as dt
import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest
from conftest import sql
from test_2_3b_ha3 import sh

from itfactory import __main__ as cli
from itfactory import config, db, relay, replication, tasks
from itfactory.core import put_setting
from itfactory.tables import Task, now

HERE = pathlib.Path(__file__).resolve().parent.parent
GIT, BASH = shutil.which("git") or "git", shutil.which("bash") or "/bin/bash"
KEYED = "AAAAC3NzaC1lZDI1NTE5AAAAIFakeHostKeyOfATestServer0000000000000000000000"


def stub(tmp_path, name, body):
    """A stand-in program, first on the PATH of ha.sh."""
    b = tmp_path / "bin"
    b.mkdir(exist_ok=True)
    (b / name).write_text("#!/bin/sh\n" + body)
    (b / name).chmod(0o755)


# ---------- the moving address

ADDR = ('case "$*" in *"route get 10.0.0.10"*) echo "local 10.0.0.10 dev lo src 10.0.0.11 uid 0";; *"route get"*) echo "10.0.0.12 dev ens3 src 10.0.0.11 uid 0";;'
        ' *"show dev ens3"*|*"addr show"*) echo "1: lo    inet 127.0.0.1/8 scope host lo"; echo "2: ens3    inet 10.0.0.11/23 brd 10.0.1.255 scope global ens3";'
        ' echo "2: ens3    inet 10.0.0.10/23 scope global secondary ens3";; esac\n')


def test_the_server_that_holds_the_address_knows_its_interface(tmp_path):
    """It reaches it through lo: Keepalived refused "interface lo", so nothing could be added to a server in use."""
    stub(tmp_path, "ip", ADDR)
    r = sh("where 10.0.0.10; where 10.0.0.12", tmp_path)
    assert r.stdout.split("\n")[:2] == ["ens3 10.0.0.11 23", "ens3 10.0.0.11 23"], r.stderr


def test_settings_that_keepalived_refuses_do_not_take_the_place_of_the_good_ones(tmp_path):
    stub(tmp_path, "ip", ADDR)
    stub(tmp_path, "id", 'echo 0\n')
    stub(tmp_path, "keepalived", 'exit 1\n')
    (tmp_path / ".env").write_text("ITFACTORY_VIP=10.0.0.10\n")
    (tmp_path / "conf").write_text("the good one")
    (tmp_path / "vip.conf").write_text("VIP_PASS=12345678\n")
    r = sh('CONF=$PWD/conf; SECRET=$PWD/vip.conf; CHECK=$PWD/check; check_script() { :; }; HA_PEERS=10.0.0.12 vip 10.0.0.10', tmp_path)
    assert r.returncode == 1 and "goes on with its settings of before" in r.stderr, r.stderr
    assert (tmp_path / "conf").read_text() == "the good one" and (tmp_path / "vip.conf").read_text() == "VIP_PASS=12345678\n"
    assert "unicast_peer" in (tmp_path / "conf.new").read_text() and "interface ens3" in (tmp_path / "conf.new").read_text()


# ---------- the settings, and the code that goes to the others

@pytest.mark.parametrize("script", ["replica.sh", "standby.sh", "ha.sh", "backup.sh", "restore.sh", "vault-key.sh"])
def test_a_setting_that_is_not_there_is_empty_and_stops_nothing(script, tmp_path):
    """POSTGRES_IMAGE is not in .env by default: replica.sh stopped at its first line, without a word."""
    line = next(x for x in (HERE / "scripts" / script).read_text().splitlines() if x.startswith(("get() {", "env_of() {")))
    (tmp_path / ".env").write_text("A=1\n")
    name = line.split("(")[0]
    r = subprocess.run([BASH, "-c", f"set -euo pipefail; {line}\nx=$({name} NOPE); y=$({name} A); echo \"[$x][$y]\""], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout == "[][1]\n", (script, r.stderr)


def test_a_server_installed_from_the_full_package_gives_no_address(tmp_path):
    subprocess.run([GIT, "init", "-q", "-b", "main", str(tmp_path)], check=True)
    subprocess.run([GIT, "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    for origin, given in (("/root/it-factory-2.5e-full.bundle", 2), ("git@github.com:jerem-nuta/it-factory.git", 3)):
        subprocess.run([GIT, "-C", str(tmp_path), "config", "remote.origin.url", origin], check=True)
        r = sh('on() { cat > /dev/null; shift; echo "$# $*"; }; send_code 10.0.0.12', tmp_path)
        n, op, commit, *rest = r.stdout.split()
        assert (int(n), op, len(commit)) == (given, "remote-code", 40) and rest == ([origin] if given == 3 else []), r.stderr


def test_the_image_is_built_on_a_server_that_waits(tmp_path):
    """replica.sh puts IT Factory in the profile "promoted" there: docker compose build alone built nothing, and said it did."""
    text = (HERE / "scripts" / "ha.sh").read_text()
    part = text[text.index("\nr_build() {"):text.index("\nr_vip() {")]
    assert "docker compose --profile promoted build -q" in part and "docker image inspect" in part
    assert "profiles: [promoted]" in (HERE / "scripts" / "replica.sh").read_text()


def test_the_script_of_the_other_servers_goes_with_the_code():
    text = (HERE / "scripts" / "ha.sh").read_text()
    part = text[text.index("\nr_code() {"):text.index("\nr_secrets() {")]
    assert 'install -m 755 -o root -g root /opt/it-factory/scripts/ha.sh "$REMOTE.new"' in part and 'mv -f "$REMOTE.new" "$REMOTE"' in part


def test_installing_the_updater_starts_nothing_on_a_server_that_waits():
    last = [x for x in (HERE / "scripts" / "install-updater.sh").read_text().splitlines() if "docker compose up" in x]
    assert last == ['if [ -n "$(docker compose ps -q app 2>/dev/null)" ]; then docker compose up -d >/dev/null; fi']


@pytest.mark.parametrize(("was", "now"), [("builtin-db,promoted", "builtin-db"), ("builtin-db", "builtin-db"), ("promoted,builtin-db,flows", "builtin-db,flows")])
def test_a_server_that_follows_again_waits_again(was, now, tmp_path):
    """It was the primary once: the profile that starts IT Factory there goes when it follows again."""
    lines = (HERE / "scripts" / "replica.sh").read_text().splitlines()
    take = [x for x in lines if x.startswith(("get() {", "set_env() {"))] + [x.strip() for x in lines if x.strip().startswith('set_env COMPOSE_PROFILES "$(get COMPOSE_PROFILES')]
    assert len(take) == 3
    (tmp_path / ".env").write_text(f"A=1\nCOMPOSE_PROFILES={was}\n")
    r = subprocess.run([BASH, "-c", "set -euo pipefail\n" + "\n".join(take)], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 0 and (tmp_path / ".env").read_text() == f"A=1\nCOMPOSE_PROFILES={now}\n", r.stderr


def test_patroni_loads_in_the_order_of_its_image():
    """patroni.ha before patroni.postgresql goes in a circle (4.1.6): the image of the three servers could not be built."""
    line = next(x for x in (HERE / "addons" / "patroni" / "Dockerfile").read_text().splitlines() if "import ssl" in x)
    assert line.index("patroni.postgresql") < line.index("patroni.ha")


# ---------- whichever server is the primary manages the others

def test_the_old_primary_gets_the_certificate_of_the_new_one(tmp_path):
    (tmp_path / ".env").write_text("DB_PASSWORD=db-pass\nITFACTORY_VIP=10.0.0.10\n")
    (tmp_path / "ssh").mkdir()
    (tmp_path / "ssh" / "known_hosts").write_text(f"10.0.0.12 ssh-ed25519 {KEYED}\n")
    r = sh('REPL=$PWD/repl; mkdir repl; echo primary > repl/role; on() { echo "on $*" >> calls; case "$2" in remote-primary-for) echo Q0VSVA==; echo repl-pass;; esac; };'
           ' r_standby() { local x; x=$(cat); printf "standby of %s\\n%s\\n" "$1" "$x" >> calls; }; vip() { echo "vip $* join=$HA_JOIN prio=$HA_PRIORITY peers=$HA_PEERS" >> calls; };'
           ' hajson init itf-1 10.0.0.11 A; hajson add itf-2 10.0.0.12 B replica; follow itf-2 10.0.0.12 10.0.0.11 10.0.0.10; hajson get itf-1; hajson get itf-2', tmp_path)
    assert r.returncode == 0 and r.stdout.split() == ["10.0.0.11", "replica", "10.0.0.12", "primary"], r.stderr
    calls = (tmp_path / "calls").read_text()
    assert "standby of 10.0.0.12\nQ0VSVA==\nrepl-pass\ndb-pass\n" in calls and not (tmp_path / "repl" / "role").exists()
    assert "vip 10.0.0.10 join=1 prio=100 peers=10.0.0.12" in calls and "on 10.0.0.12 remote-vip 10.0.0.10 150 10.0.0.11" in calls
    assert calls.index("on 10.0.0.12 remote-known") < calls.index("on 10.0.0.12 remote-list")


def test_the_host_keys_of_the_servers_are_host_keys(tmp_path):
    good = f"10.0.0.11 ssh-ed25519 {KEYED}\n10.0.0.12 ssh-ed25519 {KEYED}\n"
    r = sh(f"r_known <<< '{good.strip()}'", tmp_path)
    assert r.returncode == 0 and (tmp_path / "ssh" / "known_hosts").read_text() == good, r.stderr
    r = sh("r_known <<< '* ssh-ed25519 AAAA'", tmp_path)
    assert r.returncode == 1 and "Not a list of host keys." in r.stderr and (tmp_path / "ssh" / "known_hosts").read_text() == good
    assert sorted(x.name for x in (tmp_path / "ssh").iterdir()) == ["known_hosts"]


def test_after_a_failover_the_list_says_who_takes_changes(tmp_path):
    r = sh("hajson init itf-1 10.0.0.11 A; hajson add itf-2 10.0.0.12 B replica; hajson promoted 172.17.0.1 10.0.0.12; hajson get itf-1; hajson get itf-2; hajson primary;"
           " hajson promoted 10.9.9.9; hajson primary", tmp_path)
    assert r.stdout.split("\n")[:4] == ["10.0.0.11 down", "10.0.0.12 primary", "10.0.0.12", "10.0.0.12"], r.stderr
    assert "bash scripts/ha.sh promoted || true" in (HERE / "scripts" / "standby.sh").read_text()


def test_a_server_that_did_not_finish_joining_starts_again(maint, tmp_path, monkeypatch):
    """Add a server stopped halfway: the page offered nothing more, neither Remove nor Add again."""
    from itfactory.routes import ha
    for d in ("inbox", "requests", "status"):
        (tmp_path / d).mkdir()
    monkeypatch.setattr(config, "UPDATES_DIR", str(tmp_path))
    monkeypatch.setattr(config, "SECRETS_DIR", str(tmp_path))
    half = {"servers": [{"name": "itf-1", "ip": "10.0.0.11", "role": "primary"}, {"name": "itf-2", "ip": "10.0.0.12", "role": "joining"}]}
    (tmp_path / "updater.json").write_text(json.dumps({"updater": "3", "secrets": True, "vip": {"address": "10.0.0.10", "here": True}, "ha": half}))
    with db.session() as s:
        put_setting(s, ha.KEY, {"pub": "ssh-ed25519 AAAA it-factory-servers"})
        s.commit()
    body = {"ip": "10.0.0.12", "name": "itf-2", "site": "B", "fp": "SHA256:" + "A" * 43, "password": "x"}
    r = maint.post("/api/ha/servers", json={**body, "name": "itf-9", "ip": "10.0.0.19"})
    assert r.status_code == 409 and r.json()["error"] == "itf-2 did not finish joining. Remove it first, then add a server."
    assert maint.post("/api/ha/servers", json=body).status_code == 200
    assert "canRemove: !x.alone && x.role !== 'primary' &&" in (HERE / "frontend" / "src" / "app.js").read_text()
    text = (HERE / "scripts" / "ha.sh").read_text()
    part = text[text.index("\nadd() {"):text.index("\napp_cert() {")]
    assert part.index('== *" joining" ]]; then hajson drop "$name"') < part.index('[ "$(hajson count)" -lt 2 ]')


# ---------- the end of the change is said by the page of the new primary

JOB = "0123456789abcdef"


def test_the_end_of_the_change_goes_to_the_new_primary(tmp_path):
    (tmp_path / "up" / "status").mkdir(parents=True)
    (tmp_path / "up" / "status" / f"{JOB}.json").write_text(json.dumps({"id": JOB, "state": "done"}))
    (tmp_path / ".env").write_text("ITFACTORY_VIP=10.0.0.10\n")
    base = ('where() { echo "eth0 10.0.0.11 24"; }; on() { echo "on $*" >> calls; cat >> calls; }; hajson init itf-1 10.0.0.11 A; hajson add itf-2 10.0.0.12 B replica;')
    env = {"ITFACTORY_UPDATES": str(tmp_path / "up")}
    r = sh(base + f" job_end {JOB}", tmp_path, **env)  # still the primary: its own page says it
    assert r.returncode == 0 and not (tmp_path / "calls").exists(), r.stderr
    r = sh(base + f" hajson role itf-1 replica; hajson role itf-2 primary; job_end {JOB}; job_end ../../etc/passwd", tmp_path, **env)
    assert r.returncode == 0 and (tmp_path / "calls").read_text().startswith(f'on 10.0.0.12 remote-job-end {JOB}\n{{"id"'), r.stderr
    (tmp_path / "up2" / "status").mkdir(parents=True)
    r = sh(f"r_job_end {JOB} < up/status/{JOB}.json", tmp_path, ITFACTORY_UPDATES=str(tmp_path / "up2"))
    assert r.returncode == 0 and json.loads((tmp_path / "up2" / "status" / f"{JOB}.json").read_text())["state"] == "done", r.stderr
    r = sh(f"r_job_end fedcba9876543210 < up/status/{JOB}.json", tmp_path, ITFACTORY_UPDATES=str(tmp_path / "up2"))  # another job's end
    assert r.returncode != 0 and sorted(x.name for x in (tmp_path / "up2" / "status").iterdir() if not x.name.startswith(".")) == [f"{JOB}.json"]


def test_a_task_of_the_server_that_stopped_ends_here(maint, tmp_path, monkeypatch):
    for d in ("inbox", "requests", "status"):
        (tmp_path / d).mkdir()
    (tmp_path / "updater.json").write_text(json.dumps({"updater": "3"}))
    monkeypatch.setattr(config, "UPDATES_DIR", str(tmp_path))
    with db.session() as s:
        for job, state in ((JOB, "running"), ("a" * 16, "lost"), ("b" * 16, "running")):
            s.add(Task(id=job, kind="ha", title="Make itf-2 the primary", server="itf-1", state=state, args={"op": "primary"}, started=now(), beat=now()))
        s.commit()
    for job in (JOB, "a" * 16):
        (tmp_path / "status" / f"{job}.json").write_text(json.dumps({"id": job, "state": "done", "result": {"primary": "itf-2"}, "steps": [{"label": "x", "state": "done"}], "lines": []}))
    (tmp_path / "status" / f"{'b' * 16}.json").write_text(json.dumps({"id": "b" * 16, "state": "running", "lines": []}))
    assert tasks.me() != "itf-1"
    relay.tick()
    assert dict(sql("SELECT id, state FROM task WHERE title = 'Make itf-2 the primary'")) == {JOB: "done", "a" * 16: "done", "b" * 16: "running"}


def test_a_job_of_the_updater_goes_on_while_it_factory_restarts(maint):
    """Add a server, Remove and Make it the primary restart IT Factory: at its start, what the updater still runs is not lost."""
    assert tasks.RELAY == relay.KINDS
    with db.session() as s:
        for i, kind in enumerate(relay.KINDS):
            s.add(Task(id=str(i) * 16, kind=kind, title="Runs in the updater", server=tasks.me(), state="running", args={}, started=now(), beat=now()))
        s.commit()
    tasks.sweep(mine=True)
    assert {x for (x,) in sql("SELECT state FROM task WHERE title = 'Runs in the updater'")} == {"running"}


# ---------- what the updater tells the page

def updater(tmp_path, ha_sh, *args, request=None):
    app, up = tmp_path / "app", tmp_path / "updates"
    (app / "scripts").mkdir(parents=True, exist_ok=True)
    (tmp_path / "secrets").mkdir(exist_ok=True)
    for d in ("inbox", "requests", "status"):
        (up / d).mkdir(parents=True, exist_ok=True)
    (app / ".env").write_text("COMPOSE_PROFILES=builtin-db\n")
    (app / "scripts" / "ha.sh").write_text(ha_sh)
    (tmp_path / "updater.conf").write_text(f"app_dir={app}\nupdates_dir={up}\nsigners={tmp_path / 'signers'}\nself_update=no\n")
    if request:
        (up / "requests" / f"{JOB}.json").write_text(json.dumps({"id": JOB, "action": "ha", "by": "jeremie@local", **request}))
    subprocess.run([sys.executable, str(HERE / "scripts" / "updater.py"), *args],
                   env={**os.environ, "ITFACTORY_UPDATER_CONF": str(tmp_path / "updater.conf"), "ITFACTORY_SECRETS": str(tmp_path / "secrets")}, check=True)
    return up


def test_hello_only_says_hello(tmp_path):
    up = updater(tmp_path, "exit 1\n", "--hello", request={"op": "primary", "args": ["itf-2"]})
    assert json.loads((up / "updater.json").read_text())["profiles"] == ["builtin-db"] and (up / "requests" / f"{JOB}.json").exists()


def test_every_step_of_a_long_list_is_shown(tmp_path):
    labels = [f"Step number {i} of this change, with the words that say what it does" for i in range(1, 12)]
    up = updater(tmp_path, f"echo 'STEPS {'|'.join(labels)}'\necho 'STEP 11 x'\n", request={"op": "primary", "args": ["itf-2"]})
    st = json.loads((up / "status" / f"{JOB}.json").read_text())
    assert [x["label"] for x in st["steps"]] == labels and st["state"] == "done" and all(x["state"] == "done" for x in st["steps"])


def test_a_failure_without_a_word_says_where_it_stopped(tmp_path):
    up = updater(tmp_path, "echo 'The last thing it said'\necho 'STOPPED itf-2, scripts/ha.sh, line 12' >&2\necho 'STOPPED itf-1, scripts/ha.sh, line 34' >&2\nexit 1\n",
                 request={"op": "primary", "args": ["itf-2"]})
    st = json.loads((up / "status" / f"{JOB}.json").read_text())
    assert st["state"] == "failed" and st["error"] == "The last thing it said (It stopped on itf-2, scripts/ha.sh, line 12.)"
    text = (HERE / "scripts" / "ha.sh").read_text()
    assert text.index("HA_LIB:-}\" = 1 ] && return 0") < text.index("trap '[ \"$BASH_SUBSHELL\" -gt 0 ]")  # not when its functions are only read


def test_the_end_of_a_change_of_primary_is_handed_over(tmp_path):
    up = updater(tmp_path, f"echo \"$*\" >> {tmp_path}/ops\n", request={"op": "primary", "args": ["itf-2"]})
    assert (tmp_path / "ops").read_text().splitlines() == ["primary itf-2", f"job-end {JOB}"] and json.loads((up / "status" / f"{JOB}.json").read_text())["state"] == "done"


# ---------- a server that waits for a failover is not a problem

def test_with_two_servers_the_one_that_waits_is_no_problem(maint, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "UPDATES_DIR", str(tmp_path))
    old = (now() - dt.timedelta(minutes=20)).isoformat(timespec="seconds")
    two = {"servers": [{"name": "itf-1", "ip": "10.0.0.11", "role": "replica"}, {"name": "itf-2", "ip": "10.0.0.12", "role": "primary"}]}

    def said(ha):
        (tmp_path / "updater.json").write_text(json.dumps({"updater": "3", "ha": ha}))
        with db.session() as s:
            put_setting(s, "copies", {"itf-1": {"v": "2.5e", "seen": old}, replication.me(): {"v": "2.5e", "seen": now().isoformat(timespec="seconds")}})
            s.commit()
            return {what: (st, why) for st, what, why in cli.ha_checks(s)}, {x["name"]: x["waits"] for x in replication.copies(s)}

    c, waits = said(two)
    assert waits == {"itf-1": True, replication.me(): False} and c["itf-1 follows: IT Factory is stopped there until a failover"][0] == "info"
    assert "every IT Factory server is heard of" not in c and c["the connections of every server fit in PostgreSQL"][0] == "ok"
    c, waits = said({**two, "mode": "patroni"})  # three servers: IT Factory runs on each one
    assert not any(waits.values()) and c["every IT Factory server is heard of"] == ("no", "not heard of for 3 minutes: itf-1")


def test_an_old_primary_is_added_again_after_a_failover(tmp_path):
    """replica.sh refuses to run on a server that says it is the primary: the other one has the work now, and asks for it."""
    (tmp_path / "repl").mkdir()
    (tmp_path / "repl" / "role").write_text("primary\n")
    r = sh(f'REPL={tmp_path}/repl; cd() {{ :; }}; bash() {{ echo "$* with $REPLICA_A" >> {tmp_path}/calls; }}; printf "QQ==\\npw\\ndbpw\\n" | r_standby 10.0.0.12', tmp_path)
    assert r.returncode == 0, r.stderr
    assert not (tmp_path / "repl" / "role").exists() and (tmp_path / "calls").read_text() == "scripts/replica.sh standby with 10.0.0.12\n"


# ---------- three servers: the address moves while they change

THREE = ('need_root() { :; }; ha3() { true; }; get() { echo 10.0.0.10; }; where() { echo "eth0 10.0.0.12 24"; }; pl_who() { echo itf-2; }; etcd_exec() { echo "a1, started, itf-1, x"; };'
         ' on() { echo "on $*" >> calls; }; vip() { echo "vip $* join=${HA_JOIN:-} peers=$HA_PEERS" >> calls; }; ha_reconf() { echo reconf >> calls; }; switch_all() { echo switch >> calls; };'
         ' sync_list() { echo list >> calls; }; ha_unfirewall() { :; }; [ -s "$HAJSON" ] || { hajson init itf-1 10.0.0.11 A; hajson add itf-2 10.0.0.12 B replica; hajson add itf-3 10.0.0.13 C replica; };')


def test_a_server_that_leaves_stops_before_the_others_start_again(tmp_path):
    """IT Factory starts again on each one: the moving address went to the server that was leaving, and the removal stopped halfway."""
    (tmp_path / "ssh").mkdir()
    (tmp_path / "ssh" / "known_hosts").write_text(f"10.0.0.11 ssh-ed25519 {KEYED}\n")
    r = sh(THREE + "held() { true; }; remove itf-1", tmp_path)
    calls = (tmp_path / "calls").read_text().splitlines()
    assert r.returncode == 0 and 'RESULT {"removed": "itf-1"}' in r.stdout, r.stdout + r.stderr
    assert calls[:2] == ["on 10.0.0.11 remote-ha-stop", "on 10.0.0.11 remote-leave"] and calls.index("switch") > 1
    assert "vip 10.0.0.10 join= peers=10.0.0.13" in calls and "on 10.0.0.13 remote-vip 10.0.0.10 100 10.0.0.12" in calls


@pytest.mark.parametrize(("held", "ping", "join"), [("true", "true", ""), ("false", "true", "1"), ("false", "false", "")])
def test_the_address_may_be_on_another_server_by_then(tmp_path, held, ping, join):
    """vip asks for a free address: another server that holds it is not a reason to stop. With nobody on it, this server takes it."""
    r = sh(THREE + f"held() {{ {held}; }}; ping() {{ {ping}; }}; vip_all", tmp_path)
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "calls").read_text().splitlines()[0] == f"vip 10.0.0.10 join={join} peers=10.0.0.11 10.0.0.13"
