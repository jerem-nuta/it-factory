"""2.2: Adminbox is now IT Factory. What Adminbox made still opens, and its database shows the new name."""

import base64
import os
import pathlib
import shutil

import pytest

from itfactory import crypto


def key():
    return base64.b64decode(crypto.new_key())


def test_new_backup_files_are_marked_it_factory():
    data = crypto.lock(b"content", "a long password")
    assert data.startswith(b"ITFACTORY-BACKUP-1\n") and crypto.unlock(data, "a long password") == b"content"


def test_a_backup_file_made_by_adminbox_opens(monkeypatch):
    """The same format with the old first line, as Adminbox 2.1 wrote it (lock() of 2.1, line for line)."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    old = b"ADMINBOX-BACKUP-1\n"
    salt, nonce = os.urandom(16), os.urandom(12)
    data = old + salt + nonce + AESGCM(crypto._backup_key("a long password", salt)).encrypt(nonce, b"from adminbox", old)
    assert crypto.unlock(data, "a long password") == b"from adminbox"
    with pytest.raises(crypto.WrongPassword):
        crypto.unlock(data, "another password")
    with pytest.raises(ValueError, match="not an IT Factory backup"):
        crypto.unlock(b"SOMETHING-ELSE\n" + data[len(old):], "a long password")


def test_what_adminbox_sealed_still_opens():
    """The label that derives the keys is still the word adminbox: a new word would leave every sealed value unreadable."""
    k = key()
    sealed_by_adminbox = crypto.Box(k, b"adminbox").seal("svc-backup password", "account:7")
    assert crypto.Box(k).unseal(sealed_by_adminbox, "account:7") == "svc-backup password"
    assert crypto.Box(k).key_id == crypto.Box(k, b"adminbox").key_id != crypto.Box(k, b"itfactory").key_id


def test_an_adminbox_database_shows_the_new_name(admin):
    """Migration 0015: the name Adminbox becomes IT Factory; a name an admin chose is kept."""
    from alembic import command

    from itfactory import core, db
    engine = db.db.engine
    for stored, shown in [("Adminbox", "IT Factory"), ("Lab tools", "Lab tools")]:
        with db.session() as s:
            core.put_setting(s, "general", {**core.general(s), "name": stored})
            s.commit()
        with engine.begin() as c:
            command.downgrade(db._alembic(c), "0014")
        assert db.revision(engine) == "0014"
        db.migrate(engine)
        assert db.revision(engine) == db.newest_revision()
        assert admin.get("/api/public").json()["app"] == shown


def test_requests_carry_the_it_factory_header(admin, user):
    """The check against requests sent from other sites reads X-It-Factory now."""
    body = {"kind": "password", "name": "x", "value": "y"}
    assert user.post("/api/secrets", json=body, headers={"X-It-Factory": ""}).status_code == 403
    assert user.post("/api/secrets", json=body, headers={"X-Adminbox": "1", "X-It-Factory": ""}).status_code == 403


@pytest.mark.skipif(not (shutil.which("git") and shutil.which("ssh-keygen")), reason="needs git and ssh-keygen")
def test_a_new_signing_key_is_an_it_factory_one_even_beside_the_adminbox_key(tmp_path):
    """--new-key makes ~/.ssh/it-factory-release with the git email, even when ~/.ssh/adminbox-release exists."""
    import subprocess
    from pathlib import Path
    home, pc = tmp_path / "home", tmp_path / "pc"
    (home / ".ssh").mkdir(parents=True)
    (pc / "scripts").mkdir(parents=True)
    shutil.copyfile(Path(__file__).parents[1] / "scripts" / "sign-update.sh", pc / "scripts" / "sign-update.sh")
    w = shutil.which
    subprocess.run([w("ssh-keygen"), "-q", "-t", "ed25519", "-N", "", "-C", "old", "-f", str(home / ".ssh" / "adminbox-release")], check=True)
    subprocess.run([w("git"), "init", "-q", str(pc)], check=True)
    subprocess.run([w("git"), "-C", str(pc), "config", "user.email", "jeremie.moreau@nutanix.com"], check=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("ITFACTORY_")} | {"HOME": str(home)}
    run = lambda *a, i="": subprocess.run([w("bash"), "scripts/sign-update.sh", *a], cwd=pc, capture_output=True, text=True, env=env, input=i)  # noqa: E731
    r = run("--new-key", i="\n\n")  # no passphrase, in this test only
    assert r.returncode == 0 and "it-factory-release" in r.stdout, r.stderr
    pub = (home / ".ssh" / "it-factory-release.pub").read_text()
    assert pub.rstrip().endswith("jeremie.moreau@nutanix.com it-factory updates")
    line = run("--server-line").stdout
    assert "jeremie.moreau@nutanix.com namespaces=\"git\" ssh-ed25519 " in line and pub.split()[1] in line
    assert "You already have a signing key" in run("--new-key").stdout


def test_the_image_build_sees_every_file_it_copies():
    """The rename once left "!it-factory" in .dockerignore: the build saw no itfactory folder and stopped."""
    import fnmatch

    root = pathlib.Path(__file__).resolve().parents[1]
    rules = [x.strip() for x in (root / ".dockerignore").read_text().splitlines() if x.strip() and not x.startswith("#")]

    def kept(path: str) -> bool:
        out = True
        for r in rules:
            neg, pat = r.startswith("!"), r.lstrip("!")
            if fnmatch.fnmatch(path, pat) or fnmatch.fnmatch(path, pat.removeprefix("**/")):
                out = neg
        return out

    sources = [w for line in (root / "Dockerfile").read_text().splitlines() if line.startswith("COPY ") and "--from" not in line for w in line.split()[1:-1]]
    assert sources == ["requirements.txt", "itfactory"]
    for src in sources:
        assert (root / src).exists() and kept(src), f"{src} is left out of the build"


def test_docker_keeps_everything_on_the_second_disk_and_waits_for_it():
    """Step 1.0: sdb on /data, Docker in /data/docker, and Docker never starts on an empty folder of the system disk."""
    root = pathlib.Path(__file__).resolve().parents[1]
    guide = (root / "DEPLOYMENT.md").read_text(encoding="utf-8")
    step = guide[guide.index("**1.0 The disk `/data`"):guide.index("**1.3 Give it a name**")]
    assert "LABEL=data /data xfs defaults,noatime,nofail 0 0" in step
    assert '"data-root": "/data/docker"' in step and '"selinux-enabled": true' in step
    assert "RequiresMountsFor=/data" in step and "docker.service.d/it-factory-data.conf" in step
    assert "semanage fcontext -a -e /var/lib/docker /data/docker" in step and "restorecon -R /data/docker" in step
    assert step.index("RequiresMountsFor=/data") < step.index("enable --now docker"), "Docker must wait for /data from its first start"
    tune = (root / "scripts" / "tune-rocky.sh").read_text()
    assert "{{.DockerRootDir}}" in tune and '"data-root"' in tune and "RequiresMountsFor" in tune
    assert "df -BG --output=avail /var/lib/docker" not in tune, "the check must follow Docker's real folder"
