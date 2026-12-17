"""2.3b: scripts/rebuild.sh, scenario 1: IT Factory again on a new VM from the last export in Objects.

It runs here with stand-ins for docker, setup.sh and check.sh: what it asks, what it writes (the master key only), and
that the secret key of the bucket and the CA go to IT Factory on standard input, never on a command line.
"""

import base64
import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASH = shutil.which("bash") or "/bin/bash"
KEY = "q3Vb9mT1xK2pL7wR4zN8cH5jF0sD6gA2eY1uI9oP3aB="
DOCKER = r"""#!/bin/bash
echo "ARGS $*" >> "$LOG"
case "$*" in
  "compose version") echo "Docker Compose version v5";;
  "compose ps --format {{.Health}} app") echo healthy;;
  *"sh -c "*s3-list) echo "STDIN $(cat | tr '\n' '|')" >> "$LOG"
     echo "2026-12-14T02:00:00Z        1200  it-factory/it-factory-2026-12-14.it-factory"
     echo "2026-12-15T02:00:00Z        1300  it-factory/it-factory-2026-12-15.it-factory";;
  *"sh -c "*s3-get*) cat > /dev/null; echo "Saved in /tmp/it-factory-export, 1300 bytes.";;
  *"python -c"*) echo "${CONTENT:-empty}";;
  "compose exec app python -m itfactory restore /tmp/it-factory-export --replace") echo "Restored: 120 rows in 40 tables.";;
esac
exit 0
"""


def setup(tmp_path):
    app, etc, bin_ = tmp_path / "app", tmp_path / "etc", tmp_path / "bin"
    for d in (app / "scripts", bin_):
        d.mkdir(parents=True)
    shutil.copy(os.path.join(HERE, "scripts", "rebuild.sh"), app / "scripts" / "rebuild.sh")
    (app / "docker-compose.yml").write_text("name: it-factory\n")
    (app / ".env.example").write_text("ITFACTORY_HOST=\n")
    (app / "scripts" / "setup.sh").write_text('echo "SETUP $*" >> "$LOG"; cp .env.example .env\n')
    (app / "scripts" / "check.sh").write_text('echo "Everything is fine."\n')
    (bin_ / "docker").write_text(DOCKER)
    (bin_ / "docker").chmod(0o755)
    (tmp_path / "ca.pem").write_text("-----BEGIN CERTIFICATE-----\nMIIBca\n-----END CERTIFICATE-----\n")
    env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "LOG": str(tmp_path / "log"), "ITFACTORY_ETC": str(etc), "REBUILD_ANY_USER": "1",
           "REBUILD_NAME": "it-factory.emeagso2026.local", "REBUILD_VIP": "10.68.40.70", "REBUILD_S3_ENDPOINT": "https://objects.emeagso2026.local",
           "REBUILD_S3_BUCKET": "it-factory-exports", "REBUILD_S3_PREFIX": "it-factory/", "REBUILD_S3_ACCESS": "AK123", "REBUILD_S3_CA": str(tmp_path / "ca.pem")}
    return app, etc, env


def rebuild(app, env, stdin):
    return subprocess.run([BASH, str(app / "scripts" / "rebuild.sh")], env=env, input=stdin, capture_output=True, text=True, timeout=60)


def test_a_new_vm_from_the_last_export(tmp_path):
    app, etc, env = setup(tmp_path)
    r = rebuild(app, env, f"{KEY}\n\nS3-Secret-Key-77\n\n")  # the master key, Enter (no vault key), the secret key, Enter for the newest export
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (etc / "vault").exists() and "No vault key" in r.stdout
    assert (etc / "master.key").read_text() == KEY + "\n" and oct((etc / "master.key").stat().st_mode)[-3:] == "600"
    log = (tmp_path / "log").read_text()
    assert "SETUP it-factory.emeagso2026.local 10.68.40.70" in log and "ARGS compose up -d --build" in log
    assert "S3-Secret-Key-77" not in "".join(x for x in log.splitlines() if x.startswith("ARGS"))  # never on a command line
    assert "STDIN S3-Secret-Key-77|-----BEGIN CERTIFICATE-----|MIIBca|-----END CERTIFICATE-----|" in log  # on standard input
    assert "-e S3_ENDPOINT=https://objects.emeagso2026.local -e S3_BUCKET=it-factory-exports -e S3_PREFIX=it-factory/ -e S3_ACCESS_KEY=AK123 app sh -c" in log
    assert "sh s3-get it-factory/it-factory-2026-12-15.it-factory /tmp/it-factory-export" in log  # the newest
    assert "ARGS compose exec app python -m itfactory restore /tmp/it-factory-export --replace" in log  # its terminal asks the export password
    assert "ARGS compose exec -T app rm -f /tmp/it-factory-export /tmp/s3-ca.pem" in log and "ARGS compose restart app" in log
    assert "IT Factory runs again here with it-factory/it-factory-2026-12-15.it-factory." in r.stdout and KEY not in r.stdout + r.stderr


def test_it_writes_nothing_when_the_key_is_not_one(tmp_path):
    app, etc, env = setup(tmp_path)
    r = rebuild(app, env, "not a key!\n")
    assert r.returncode == 1 and "This is not a master key" in r.stderr and not (etc / "master.key").exists()
    assert "SETUP" not in (tmp_path / "log").read_text()


def test_it_replaces_content_only_when_told(tmp_path):
    app, etc, env = setup(tmp_path)
    r = rebuild(app, {**env, "CONTENT": "content"}, f"{KEY}\n\nS3-Secret-Key-77\n\nno\n")
    assert r.returncode == 1 and "Nothing was replaced." in r.stderr
    assert "restore /tmp/it-factory-export" not in (tmp_path / "log").read_text()
    r = rebuild(app, {**env, "CONTENT": "content", "REBUILD_REPLACE": "replace"}, "\nS3-Secret-Key-77\n\n")  # the key is kept now
    assert r.returncode == 0, r.stderr
    assert "Kept:" in r.stdout and "restore /tmp/it-factory-export --replace" in (tmp_path / "log").read_text()


def test_docker_is_installed_on_the_second_disk_only_when_told(tmp_path):
    app, etc, env = setup(tmp_path)
    (tmp_path / "bin" / "docker").rename(tmp_path / "docker-later")  # docker answers nothing until ha.sh installed it
    (tmp_path / "bin" / "docker").write_text("#!/bin/sh\nexit 1\n")
    (tmp_path / "bin" / "docker").chmod(0o755)
    (app / "scripts" / "ha.sh").write_text(f'echo "HA $*" >> "$LOG"; mv {tmp_path}/docker-later {tmp_path}/bin/docker\n')
    r = rebuild(app, env, "no\n")
    assert r.returncode == 1 and "Nothing was done." in r.stderr and not (etc / "master.key").exists()
    assert not (tmp_path / "log").exists()  # not asked to: no disk formatted
    r = rebuild(app, {**env, "REBUILD_DOCKER": "yes"}, f"{KEY}\n\nS3-Secret-Key-77\n\n")
    assert r.returncode == 0, r.stderr
    log = (tmp_path / "log").read_text().splitlines()
    assert log[0] == "HA remote-docker" and log[1].startswith("SETUP it-factory.emeagso2026.local")  # Docker first, then the rest


def test_the_vault_key_too_when_the_vault_had_its_own(tmp_path):
    """2.4b: the vault key from the break-glass file, beside the master key; a wrong one is refused."""
    app, etc, env = setup(tmp_path)
    vk = base64.b64encode(bytes(range(32))).decode()
    r = rebuild(app, env, f"{KEY}\nnot a vault key\n")
    assert r.returncode == 1 and "This is not a vault key" in r.stderr and not (etc / "vault" / "vault.key").exists()
    r = rebuild(app, env, f"{vk}\nS3-Secret-Key-77\n\n")  # the master key is kept now
    assert r.returncode == 0, r.stdout + r.stderr
    assert (etc / "vault" / "vault.key").read_text() == vk + "\n" and oct((etc / "vault" / "vault.key").stat().st_mode)[-3:] == "400"
    assert vk not in r.stdout + r.stderr
