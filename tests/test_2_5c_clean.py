"""2.5c: scripts/clean.sh takes IT Factory off a server and keeps what a new install needs (Jerem, 18 December 15:29: "create a script to clean my vm
keeping git ssh key and so on to be able to redeploy easily"). On a stand-in of jmoitfact-01: a folder for /, and fake docker, systemctl, iptables, ss."""

import os
import pathlib
import shutil
import subprocess

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "clean.sh"
BASH, GIT = shutil.which("bash"), shutil.which("git")
pytestmark = pytest.mark.skipif(not BASH or not GIT, reason="needs bash and git")
NAME, VIP = "jmoitfact-01", "10.68.216.9"
FAKE = {
    "hostname": f'case "$1" in -s) echo {NAME} ;; -I) echo "10.68.216.20 {VIP} 172.17.0.1 " ;; esac',
    "systemctl": 'echo "systemctl $*" >> $T/calls',
    "userdel": 'echo "userdel $*" >> $T/calls; rm -f $T/state/standby-user',
    "id": 'case "$*" in -u) echo 0 ;; it-factory-standby) [ -e $T/state/standby-user ] ;; esac',
    "getent": 'echo "jerem:x:1000:1000::/home/jerem:/bin/bash"',
    "chown": "true",
    "ss": "cat $T/state/ss",
    "iptables": '''S=$T/state
case "$1" in
  -nL) [ "$2" = IT-FACTORY-FLOWS ] && [ -e $S/chain ] ;;
  -S) cat $S/docker-user ;;
  -D) rule="-A ${*:2}"; grep -qxF -- "$rule" $S/docker-user || exit 1; grep -vxF -- "$rule" $S/docker-user > $S/t || true; mv $S/t $S/docker-user ;;
  -F) [ -e $S/chain ] ;;
  -X) if grep -q IT-FACTORY-FLOWS $S/docker-user; then exit 1; fi; rm -f $S/chain ;;
esac''',
    "docker": '''S=$T/state; echo "docker $*" >> $T/calls
[ -e $S/docker-down ] && exit 1
filt() {
  local file=$1 label="" name=""; shift
  while [ $# -gt 0 ]; do case "$1" in --filter) case "$2" in label=*) label=${2##*=} ;; name=*) name=${2#name=} ;; esac; shift 2 ;; *) shift ;; esac; done
  while read -r n p; do
    if [ -n "$label" ] && [ "$p" != "$label" ]; then continue; fi
    if [ -n "$name" ] && ! [[ "$n" =~ $name ]]; then continue; fi
    echo "$n"
  done < "$file"
}
drop() { local file=$1; shift; for n in "$@"; do awk -v n="$n" '$1 != n' "$file" > "$file.t"; mv "$file.t" "$file"; done; }
case "$1" in
  info) if [ "${2:-}" = -f ]; then echo /data/docker; fi ;;
  ps) filt $S/containers "${@:2}" ;;
  rm) drop $S/containers "${@:3}" ;;
  volume) case "$2" in ls) filt $S/volumes "${@:3}" ;; rm) drop $S/volumes "${@:4}" ;; esac ;;
  network) case "$2" in ls) filt $S/networks "${@:3}" ;; rm) drop $S/networks "$3" ;; esac ;;
  images) cat $S/images ;;
  rmi) drop $S/images "${@:3}" ;;
esac'''}


class Server:
    """The server as an install leaves it."""

    def __init__(self, t: pathlib.Path):
        self.t, self.root, self.state = t, t / "root", t / "state"
        for d in (t / "bin", self.state):
            d.mkdir()
        for k, v in FAKE.items():
            (t / "bin" / k).write_text(f"#!{BASH}\nT={t}\n{v}\n")
            (t / "bin" / k).chmod(0o755)
        f = self.file
        f("/opt/it-factory/itfactory/__init__.py", '"""IT Factory."""\n\n__version__ = "2.5c"')
        f("/opt/it-factory/.env", f"ITFACTORY_HOST=it-factory.emeagso2026.local\nDB_PASSWORD=secret-db\nITFACTORY_VIP={VIP}\nBASE_IMAGE=public.ecr.aws/docker/library/python:3.13-slim\nPOSTGRES_IMAGE=")
        f("/opt/it-factory/backups/it-factory-20261218.dump.gz")
        subprocess.run([GIT, "-C", str(self.root / "opt/it-factory"), "init", "-q"], check=True)
        subprocess.run([GIT, "-C", str(self.root / "opt/it-factory"), "remote", "add", "origin", "git@github.com:jerem-nuta/it-factory.git"], check=True)
        for p in ("master.key", "vault/vault.key", "updater.conf", "tuning-backup/daemon.json", "ha/vip"):
            f("/etc/it-factory/" + p)
        f("/etc/it-factory/vip.conf", f"VIP={VIP}\nVIP_PASS=abcdefgh")
        f("/etc/it-factory/update-signers", "admin@emeagso2026.local ssh-ed25519 AAAA")
        f("/etc/keepalived/keepalived.conf", "# Written by IT Factory (scripts/ha.sh)")
        for u in ("it-factory-updater.path", "it-factory-updater.service", "it-factory-logs.path", "it-factory-backup.timer", "it-factory-flows-firewall.service", "other.service"):
            f("/etc/systemd/system/" + u)
        (self.root / "etc/systemd/system/timers.target.wants").mkdir()
        (self.root / "etc/systemd/system/timers.target.wants/it-factory-backup.timer").symlink_to("/etc/systemd/system/it-factory-backup.timer")
        for p in ("/usr/local/sbin/it-factory-updater", "/usr/local/libexec/it-factory-vip-check", "/usr/local/sbin/it-factory-prepare.sh", "/etc/sysctl.d/91-it-factory-vip.conf", "/etc/sysctl.d/90-it-factory-net.conf",
                  "/var/lib/it-factory-updates/updater.json", "/etc/docker/daemon.json", "/root/.ssh/it-factory", "/root/.ssh/it-factory.pub", "/root/.ssh/known_hosts", "/data/docker/x", "/home/jerem/notes.txt"):
            f(p)
        st = {"containers": ["it-factory-app-1 it-factory", "it-factory-db-1 it-factory", "other-thing -"], "volumes": ["it-factory_db18 it-factory", "other_vol -"],
              "networks": ["bridge -", "it-factory_default it-factory"], "images": ["it-factory:local", "it-factory-ztf:2.1.1", "postgres:18", "<none>:<none>"],
              "docker-user": ["-A DOCKER-USER -p udp -m conntrack --ctorigdstport 514 -j IT-FACTORY-FLOWS", "-A DOCKER-USER -j RETURN"], "chain": [], "ss": []}
        for k, v in st.items():
            (self.state / k).write_text("".join(x + "\n" for x in v))

    def file(self, path, text="x"):
        p = self.root / path.lstrip("/")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n")

    def has(self, path):
        return os.path.lexists(self.root / path.lstrip("/"))

    def run(self, *args, answer=NAME, script=SCRIPT):
        env = {"PATH": f"{self.t / 'bin'}:{os.environ['PATH']}", "ITF_CLEAN_ROOT": str(self.root), "SUDO_USER": "jerem", "HOME": str(self.t), "LC_ALL": "C"}
        return subprocess.run([BASH, str(script), *args], input=answer + "\n", capture_output=True, text=True, env=env, timeout=60)

    def snapshot(self):
        return sorted(str(p.relative_to(self.t)) for d in (self.root, self.state) for p in d.rglob("*")) + [(self.state / k).read_text() for k in ("containers", "volumes", "networks", "images", "docker-user")]


@pytest.fixture
def server(tmp_path):
    return Server(tmp_path)


def test_it_removes_it_factory_and_keeps_what_a_new_install_needs(server):
    (server.state / "standby-user").touch()
    r = server.run()
    assert r.returncode == 0, r.stdout + r.stderr
    for gone in ("/opt/it-factory", "/etc/it-factory/master.key", "/etc/it-factory/vault", "/etc/it-factory/vip.conf", "/etc/keepalived/keepalived.conf", "/etc/systemd/system/it-factory-updater.path",
                 "/etc/systemd/system/timers.target.wants/it-factory-backup.timer", "/usr/local/sbin/it-factory-updater", "/var/lib/it-factory-updates", "/etc/sysctl.d/91-it-factory-vip.conf"):
        assert not server.has(gone), gone
    for kept in ("/root/.ssh/it-factory", "/root/.ssh/known_hosts", "/etc/it-factory/update-signers", "/etc/it-factory/tuning-backup/daemon.json", "/etc/docker/daemon.json", "/data/docker/x",
                 "/usr/local/sbin/it-factory-prepare.sh", "/etc/sysctl.d/90-it-factory-net.conf", "/etc/systemd/system/other.service", "/home/jerem/notes.txt"):
        assert server.has(kept), kept
    assert [(server.state / k).read_text() for k in ("containers", "volumes", "networks", "images", "docker-user")] == [
        "other-thing -\n", "other_vol -\n", "bridge -\n", "postgres:18\n<none>:<none>\n", "-A DOCKER-USER -j RETURN\n"]
    assert not (server.state / "chain").exists() and not (server.state / "standby-user").exists()
    calls = (server.t / "calls").read_text()
    assert "systemctl disable --now it-factory-updater.path" in calls and "systemctl disable --now keepalived" in calls and "other.service" not in calls
    # the lines to install it again, with its address, its name and the mirrors: never a secret
    note = (server.root / "home/jerem/it-factory-redeploy.txt").read_text()
    assert "clone git@github.com:jerem-nuta/it-factory.git /opt/it-factory" in note and "sudo git describe --tags" in note and "it-factory.emeagso2026.local" in note and VIP in note
    mirrors = server.root / "root/it-factory-mirrors.env"
    assert mirrors.read_text() == "BASE_IMAGE=public.ecr.aws/docker/library/python:3.13-slim\n" and mirrors.stat().st_mode & 0o777 == 0o600
    assert "secret-db" not in r.stdout + note
    again = server.run()
    assert again.returncode == 0 and again.stdout == f"Nothing of IT Factory is left on {NAME}.\n"


def test_a_dry_run_changes_nothing_and_says_all_of_it(server):
    before = server.snapshot()
    r = server.run("--dry-run")
    assert r.returncode == 0 and server.snapshot() == before
    for said in ("IT Factory 2.5c on jmoitfact-01", "it-factory_db18", "it-factory-ztf:2.1.1", "/opt/it-factory (the code, .env and 1 backup files)", "The firewall chain of Flow logs", "All of /root/.ssh",
                 "Your signing key's public line", "The other images: postgres:18.", "Dry run: nothing was changed."):
        assert said in r.stdout, said


@pytest.mark.parametrize("answer", ["", "yes", "jmoitfact-02"])
def test_another_answer_changes_nothing(server, answer):
    before = server.snapshot()
    r = server.run(answer=answer)
    assert r.returncode == 1 and r.stdout.endswith("Nothing was changed.\n") and server.snapshot() == before


def test_it_stops_when_it_would_cut_its_own_session_or_docker_is_down(server):
    before = server.snapshot()
    (server.state / "ss").write_text(f'0 0 {VIP}:22 10.1.1.1:5555 users:(("sshd",pid=1,fd=4))\n')
    r = server.run()
    assert r.returncode == 1 and f"An SSH session uses the moving address {VIP}" in r.stdout and "(10.68.216.20)" in r.stdout
    (server.state / "ss").write_text("")
    (server.state / "docker-down").touch()
    r = server.run()
    assert r.returncode == 1 and "Docker does not answer" in r.stdout
    (server.state / "docker-down").unlink()
    assert server.snapshot() == before
    assert server.run("--all").returncode == 2


def test_it_goes_on_when_its_own_folder_is_removed(server):
    """As in DEPLOYMENT: from /opt/it-factory."""
    own = server.root / "opt/it-factory/scripts/clean.sh"
    own.parent.mkdir()
    shutil.copy(SCRIPT, own)
    r = server.run(script=own)
    assert r.returncode == 0 and not server.has("/opt/it-factory") and "IT Factory is gone from jmoitfact-01." in r.stdout and r.stdout.rstrip().endswith("it-factory-redeploy.txt.")
