"""2.3b: Deployment and recovery, on the server side.

The updater runs scripts/ha.sh from its fixed list only, with arguments it checks one by one; a typed password comes as a
one-shot file that never reaches a status file. The pieces of ha.sh run here with stand-ins for SSH.
"""

import json
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HA = os.path.join(HERE, "scripts", "ha.sh")
BASH, KEYGEN = shutil.which("bash") or "/bin/bash", shutil.which("ssh-keygen") or "ssh-keygen"
FP = "SHA256:" + "q8Jm1Z0tYbZx7cL0dPj3h3Vt5n0QeYkqf9oR2uWlS1c"
STANDIN = """echo "STEPS Checks the host key|Adds the key|Checks it"
echo "STEP 1 Checks the host key"
echo "op $1 args ${*:2}"
echo "job $HA_JOB by $HA_BY"
if [ -f "$HA_SECRETS/$HA_JOB.pw" ]; then echo "password given: $(wc -c < "$HA_SECRETS/$HA_JOB.pw") characters"; fi
echo "STEP 2 Adds the key"
echo "FINGERPRINT %s"
echo 'RESULT {"added": "itf-2"}'
echo "STEP 3 Checks it"
if [ "$1" = remove ]; then echo "itf-2 did not answer" >&2; exit 4; fi
""" % FP


@pytest.fixture
def server(tmp_path):
    """A server: the folder of IT Factory with a stand-in ha.sh that only prints, the shared folder, the one-shot secrets."""
    app, up, sec = tmp_path / "app", tmp_path / "updates", tmp_path / "secrets"
    (app / "scripts").mkdir(parents=True)
    sec.mkdir()
    for d in ("inbox", "requests", "status"):
        (up / d).mkdir(parents=True)
    (app / ".env").write_text("COMPOSE_PROFILES=builtin-db\nITFACTORY_VIP=10.68.40.70\nDB_PASSWORD=never-shown\n")
    (app / "scripts" / "ha.sh").write_text(STANDIN)
    conf = tmp_path / "updater.conf"
    conf.write_text(f"app_dir={app}\nupdates_dir={up}\nsigners={tmp_path / 'signers'}\nself_update=no\n")

    def ask(**req):
        (up / "requests" / f"{req['id']}.json").write_text(json.dumps({"by": "jeremie@local", **req}))
        subprocess.run([sys.executable, f"{HERE}/scripts/updater.py"], env={**os.environ, "ITFACTORY_UPDATER_CONF": str(conf), "ITFACTORY_SECRETS": str(sec)}, check=True)
        f = up / "status" / f"{req['id']}.json"
        return json.loads(f.read_text()) if f.exists() else None
    ask.up, ask.app, ask.sec = up, app, sec
    return ask


def test_the_updater_runs_ha_with_its_steps_and_never_shows_the_password(server):
    job = "0123456789abcdef"
    (server.sec / f"{job}.pw").write_text("S3cret-pw!")
    st = server(id=job, action="ha", op="add", args=["10.68.40.72", "itf-2", "Lyon DC2", FP])
    assert st["state"] == "done" and st["op"] == "add" and st["by"] == "jeremie@local"
    assert [s["state"] for s in st["steps"]] == ["done", "done", "done"] and st["steps"][0]["label"] == "Checks the host key"
    assert st["fingerprint"] == FP and st["result"] == {"added": "itf-2"}
    assert st["lines"] == [f"op add args 10.68.40.72 itf-2 Lyon DC2 {FP}", f"job {job} by jeremie@local", "password given: 10 characters"]
    assert "S3cret-pw!" not in json.dumps(st) and not os.listdir(server.sec)  # the one-shot file is gone, even when ha.sh left it
    hello = json.loads((server.up / "updater.json").read_text())
    assert hello["updater"] == "3" and hello["secrets"] is True and "never-shown" not in json.dumps(hello)


def test_a_failed_op_says_why_and_which_step(server):
    st = server(id="1123456789abcdef", action="ha", op="remove", args=["itf-2"])
    assert st["state"] == "failed" and st["rc"] == 4 and st["error"] == "itf-2 did not answer"
    assert [s["state"] for s in st["steps"]] == ["done", "done", "failed"]


def test_only_the_ops_of_the_list_with_arguments_of_their_kind(server):
    bad = [{"op": "rm", "args": []}, {"op": "add", "args": ["10.68.40.72", "itf-2", "Lyon DC2"]},
           {"op": "add", "args": ["10.68.40.72; reboot", "itf-2", "Lyon DC2", FP]}, {"op": "add", "args": ["10.68.40.72", "ITF 2", "Lyon DC2", FP]},
           {"op": "add", "args": ["10.68.40.72", "itf-2", "Lyon $(reboot)", FP]}, {"op": "hostkey", "args": ["10.68.40.256"]},
           {"op": "remove", "args": ["../itf"]}, {"op": "primary", "args": [["itf-2"]]}, {"op": "drill", "args": ["now"]}, {"op": ["add"], "args": []}]
    for i, req in enumerate(bad):
        assert server(id=f"{i:016x}", action="ha", **req) is None, req
    assert not os.listdir(server.up / "status")


# ---------- the pieces of ha.sh, with stand-ins

def bash(script: str, tmp_path, **env) -> subprocess.CompletedProcess:
    """Source ha.sh for its functions (HA_LIB=1), then run script; its files go in tmp_path."""
    e = {**os.environ, "HA_LIB": "1", "HA_SSHDIR": str(tmp_path / "ssh"), "HA_JSON": str(tmp_path / "ha.json"), "HA_SECRETS": str(tmp_path), **env}
    return subprocess.run([BASH, "-c", f'source "{HA}"; {script}'], cwd=tmp_path, env=e, capture_output=True, text=True)


needs_ssh = pytest.mark.skipif(not shutil.which("ssh-keygen"), reason="needs ssh-keygen")


@pytest.fixture
def host(tmp_path):
    """A host key, and a stand-in ssh-keyscan that gives it."""
    subprocess.run([KEYGEN, "-q", "-t", "ed25519", "-N", "", "-f", str(tmp_path / "hostkey")], check=True)
    pub = (tmp_path / "hostkey.pub").read_text().split()
    stub = tmp_path / "bin"
    stub.mkdir()
    (stub / "ssh-keyscan").write_text(f'#!/bin/sh\necho "# 10.9.9.9:22 SSH-2.0-OpenSSH_9.9"\necho "10.9.9.9 {pub[0]} {pub[1]}"\n')
    (stub / "ssh-keyscan").chmod(0o755)
    fp = subprocess.run([KEYGEN, "-lf", str(tmp_path / "hostkey.pub")], capture_output=True, text=True).stdout.split()[1]
    return {"PATH": f"{stub}:{os.environ['PATH']}"}, fp


@needs_ssh
def test_the_host_key_is_read_then_pinned_only_when_it_is_the_one_trusted(tmp_path, host):
    env, fp = host
    r = subprocess.run([BASH, HA, "hostkey", "10.9.9.9"], env={**os.environ, **env}, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.splitlines()[0] == f"FINGERPRINT {fp}"
    r = bash(f"pin 10.9.9.9 {FP}", tmp_path, **env)
    assert r.returncode == 1 and f"is {fp}, not the one trusted in the page" in r.stderr and not (tmp_path / "ssh" / "known_hosts").exists()
    r = bash(f"pin 10.9.9.9 {fp}", tmp_path, **env)
    assert r.returncode == 0 and (tmp_path / "ssh" / "known_hosts").read_text().startswith("10.9.9.9 ssh-ed25519 ")


def test_a_secret_is_read_once(tmp_path):
    (tmp_path / "j1.pw").write_text("S3cret-pw!")
    r = bash('v=$(secret pw "the password"); [ -f j1.pw ] || echo gone; echo "${#v}"; secret pw "the password"', tmp_path, HA_JOB="j1")
    assert r.stdout.split() == ["gone", "10"] and "The page gave no the password, or it was used already" in r.stderr and r.returncode == 1


def test_the_list_of_servers(tmp_path):
    r = bash("hajson init itf-1 10.68.40.71 'Paris DC1'; hajson add itf-2 10.68.40.72 'Lyon DC2' joining; hajson role itf-2 replica;"
             "hajson get itf-2; hajson others 10.68.40.71; hajson count; hajson drop itf-2; hajson count; hajson init other 1.2.3.4 x; hajson count", tmp_path)
    assert r.stdout.split("\n")[:5] == ["10.68.40.72 replica", "10.68.40.72", "2", "1", "1"], r.stderr
    d = json.loads((tmp_path / "ha.json").read_text())
    assert d["servers"][0]["name"] == "itf-1" and d["servers"][0]["role"] == "primary" and d["servers"][0]["site"] == "Paris DC1"


def test_the_remote_ops_check_their_words_first(tmp_path):
    for args, said in ((["remote-code", "main"], "Not a commit."), (["remote-code", "a" * 40, "file:///etc"], "Not the address of a Git project."),
                       (["remote-addkey", "ssh-rsa AAAA it-factory-servers"], "Not the public part of the servers' key."),
                       (["remote-vip", "10.68.40.70", "high", "10.68.40.71"], "Not an address or a priority."),
                       (["remote-standby", "itf-1"], "Not an address."), (["remote-primary-for", "x"], "Not an address."),
                       (["add", "10.68.40.72", "itf 2", "Lyon", FP], "Give an address, a name, a site and the fingerprint read in the page.")):
        r = subprocess.run([BASH, HA, *args], cwd=tmp_path, env={**os.environ, "HA_SSHDIR": str(tmp_path / "ssh"), "HA_JSON": str(tmp_path / "ha.json")},
                           capture_output=True, text=True, input="")
        assert r.returncode == 1 and said in r.stderr, (args, r.stderr)
    r = subprocess.run([BASH, HA, "remote-ping"], capture_output=True, text=True)
    assert r.stdout.startswith("ok ")


def test_the_new_server_gets_this_script_and_a_sudo_rule_for_it_only():
    text = open(HA).read()
    assert "echo '$HUSER ALL=(root) NOPASSWD: $REMOTE' > /etc/sudoers.d/it-factory.new" in text and "visudo -cf /etc/sudoers.d/it-factory.new" in text
    assert "PasswordAuthentication no" in text and "if ! sshd -t; then rm -f" in text  # turned off only when sshd takes it
    assert 'sudo -S -p \'\' bash -s' in text and "SSH_ASKPASS=" in text  # the password: on standard input and through askpass, never as an argument
