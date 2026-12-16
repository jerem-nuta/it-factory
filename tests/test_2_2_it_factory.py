"""2.2: the name IT Factory everywhere: backup files, the label of the keys, the header of requests, the signing key."""

import base64
import os
import pathlib
import shutil

import pytest

from itfactory import crypto


def key():
    return base64.b64decode(crypto.new_key())


def test_backup_files_are_marked_it_factory_and_nothing_else_opens():
    data = crypto.lock(b"content", "a long password")
    assert data.startswith(b"ITFACTORY-BACKUP-1\n") and crypto.unlock(data, "a long password") == b"content"
    with pytest.raises(crypto.WrongPassword):
        crypto.unlock(data, "another password")
    with pytest.raises(ValueError, match="not an IT Factory backup"):
        crypto.unlock(b"SOMETHING-ELSE\n" + data[len(b"ITFACTORY-BACKUP-1\n"):], "a long password")


def test_the_keys_are_derived_with_the_label_it_factory():
    """2.2 is installed new: what was sealed under another label does not open."""
    k = key()
    assert crypto.Box(k).key_id == crypto.Box(k, b"it-factory").key_id
    other = crypto.Box(k, b"another-name").seal("a password", "account:7")
    with pytest.raises(crypto.KeyProblem):
        crypto.Box(k).unseal(other, "account:7")
    assert crypto.Box(k).unseal(crypto.Box(k).seal("a password", "account:7"), "account:7") == "a password"


def test_requests_carry_the_it_factory_header(admin, user):
    """The check against requests sent from other sites reads X-It-Factory."""
    body = {"kind": "password", "name": "x", "value": "y"}
    assert user.post("/api/secrets", json=body, headers={"X-It-Factory": ""}).status_code == 403


@pytest.mark.skipif(not (shutil.which("git") and shutil.which("ssh-keygen")), reason="needs git and ssh-keygen")
def test_a_new_signing_key_is_an_it_factory_one(tmp_path):
    """--new-key makes ~/.ssh/it-factory-release with the git email."""
    import subprocess
    from pathlib import Path
    home, pc = tmp_path / "home", tmp_path / "pc"
    (home / ".ssh").mkdir(parents=True)
    (pc / "scripts").mkdir(parents=True)
    shutil.copyfile(Path(__file__).parents[1] / "scripts" / "sign-update.sh", pc / "scripts" / "sign-update.sh")
    w = shutil.which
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
