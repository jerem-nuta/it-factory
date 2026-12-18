"""2.4f: the moving address is set on a new server.

ha.sh wrote a VRRP password of 12 characters (2.3a to 2.4e); Keepalived takes 8 at most, and `keepalived -t` refused the file,
so `setup.sh NAME ADDRESS` stopped with "Keepalived refused /etc/keepalived/keepalived.conf" on Jerem's first server. The real
Keepalived is used when it is installed (it is in the workspace; the test container and CI skip that test).
"""

import os
import shutil
import subprocess

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HA = os.path.join(HERE, "scripts", "ha.sh")
BASH = shutil.which("bash") or "/bin/bash"


def ha(script: str, tmp_path) -> subprocess.CompletedProcess:
    env = {**os.environ, "HA_LIB": "1", "HA_SSHDIR": str(tmp_path / "ssh"), "HA_JSON": str(tmp_path / "ha.json"), "HA_SECRETS": str(tmp_path)}
    return subprocess.run([BASH, "-c", f'source "{HA}"; {script}'], cwd=tmp_path, env=env, capture_output=True, text=True)


def test_the_vrrp_password_has_eight_characters_at_most(tmp_path):
    r = ha("vrrp_pass; vrrp_pass 0123456789ab; vrrp_pass Ch4ngeMe; vrrp_pass ''", tmp_path)
    new, cut, kept, empty = r.stdout.split()
    assert len(new) == 8 and all(c in "0123456789abcdef" for c in new)
    assert (cut, kept) == ("01234567", "Ch4ngeMe")  # a password of 2.3a to 2.4e keeps its first 8: every server cuts it the same way
    assert len(empty) == 8 and empty != new
    assert 'pass=$(vrrp_pass "${VIP_PASS:-}")' in open(HA, encoding="utf-8").read()


def _card() -> tuple[str, str] | None:
    """A network card of this machine that is not the loopback, with its address: Keepalived refuses lo."""
    ip = shutil.which("ip")
    out = subprocess.run([ip, "-o", "-4", "addr", "show", "scope", "global"], capture_output=True, text=True).stdout if ip else ""
    for line in out.splitlines():
        parts = line.split()
        if len(parts) > 3 and parts[2] == "inet":
            return parts[1], parts[3].split("/")[0]
    return None


@pytest.mark.skipif(not shutil.which("keepalived") or os.geteuid() != 0 or not _card(), reason="needs Keepalived, a network card, run as root")
def test_keepalived_takes_the_file_ha_writes(tmp_path):
    dev, src = _card()

    def check(pw: str) -> subprocess.CompletedProcess:
        f = tmp_path / f"k{len(pw)}.conf"
        r = ha(f'CHECK="{tmp_path}/libexec/vip-check"; check_script; conf 10.68.216.9 27 {dev} {src} 150 "{pw}" 80 > "{f}"', tmp_path)
        assert r.returncode == 0, r.stderr
        return subprocess.run([shutil.which("keepalived"), "-t", "-f", str(f)], capture_output=True, text=True)

    r = ha("vrrp_pass", tmp_path)
    assert check(r.stdout.strip()).returncode == 0  # what 2.4f writes
    old = check("0123456789ab")  # what 2.3a to 2.4e wrote
    assert old.returncode != 0 and "Truncating auth_pass to 8 characters" in old.stdout + old.stderr
