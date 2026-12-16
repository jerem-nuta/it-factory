"""1.0f: scripts/updater.py, with real Git and real SSH signatures. Docker, the backup and the checks are played by small scripts."""

import json
import os
import shutil
import subprocess
import sys

import pytest

pytestmark = pytest.mark.skipif(not (shutil.which("git") and shutil.which("ssh-keygen")), reason="needs git and ssh-keygen")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sh(cwd, *cmd, env=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env={**os.environ, **(env or {})})
    assert r.returncode == 0, (cmd, r.stderr)
    return r.stdout.strip()


def commit(repo, ver):
    os.makedirs(f"{repo}/itfactory", exist_ok=True)
    with open(f"{repo}/itfactory/__init__.py", "w") as f:
        f.write(f'__version__ = "{ver}"\n')
    with open(f"{repo}/README.md", "w") as f:
        f.write(f"| Version | What is new |\n|---|---|\n| {ver} | Something new in {ver}. Another thing. |\n")
    sh(repo, "git", "add", "-A")
    sh(repo, "git", "-c", "user.name=T", "-c", "user.email=t@t", "commit", "-qm", ver)
    sh(repo, "git", "tag", f"v{ver}")


@pytest.fixture
def lab(tmp_path):
    pc, app, up, keys = tmp_path / "pc", tmp_path / "app", tmp_path / "updates", tmp_path / "keys"
    for d in (pc, keys, up):
        d.mkdir()
    sh(pc, "git", "init", "-q", "-b", "main")
    commit(pc, "1.0e")
    sh(tmp_path, "git", "clone", "-q", str(pc), str(app))
    for v in ("1.0f", "1.0g"):
        commit(pc, v)
    for k in ("good", "bad"):
        sh(keys, "ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", k, "-f", str(keys / k))
    pub = (keys / "good.pub").read_text().split()
    (keys / "signers").write_text(f'jerem@dev01 namespaces="git" {pub[0]} {pub[1]}\n')
    (app / "backups").mkdir()
    fake = tmp_path / "fake"
    fake.mkdir()
    (fake / "log").write_text("")
    log = fake / "log"
    (fake / "compose.sh").write_text(f'echo "compose $*" >> {log}\n')
    (fake / "backup.sh").write_text(f'n=$(ls backups | wc -l); touch backups/it-factory-2026-12-12-08000$n.dump; echo "backup" >> {log}\n')
    (fake / "restore.sh").write_text(f'echo "restore $*" >> {log}\n')
    (fake / "check.sh").write_text(f'v=$(sed -n \'s/.*"\\(.*\\)"/\\1/p\' itfactory/__init__.py); [ -f {fake}/broken-$v ] && exit 1; echo \'OK HTTPS ({{"status":"ok","version":"\'$v\'"}})\'\n')
    conf = tmp_path / "updater.conf"
    conf.write_text("\n".join([f"app_dir={app}", f"updates_dir={up}", f"signers={keys / 'signers'}", f'compose=["bash", "{fake}/compose.sh"]',
                               f'backup=["bash", "{fake}/backup.sh"]', f'restore=["bash", "{fake}/restore.sh"]', f'check=["bash", "{fake}/check.sh"]', "wait=0", "self_update=no"]))
    for d in ("inbox", "requests", "status"):
        (up / d).mkdir()

    class Lab:
        pass
    L = Lab()
    L.pc, L.app, L.up, L.keys, L.fake, L.log = pc, app, up, keys, fake, log

    def sign(ver, key="good", prev=None, signed=True):
        tag = f"release-{ver}"
        if signed:
            sh(pc, "git", "-c", "gpg.format=ssh", "-c", "gpg.ssh.program=ssh-keygen", "-c", f"user.signingkey={keys / key}.pub", "-c", "user.name=J", "-c", "user.email=j@j", "tag", "-f", "-s", tag, "-m", f"IT Factory {ver}", f"v{ver}")
        else:
            sh(pc, "git", "-c", "user.name=J", "-c", "user.email=j@j", "tag", "-f", "-a", tag, "-m", f"IT Factory {ver}", f"v{ver}")
        out = tmp_path / f"{ver}-{key}-{signed}.bundle"
        sh(pc, "git", "bundle", "create", str(out), tag, f"^v{prev or {'1.0f': '1.0e', '1.0g': '1.0f'}[ver]}")
        return out

    def ask(action, bundle=None, job="0123456789abcdef"):
        if bundle:
            shutil.copyfile(bundle, up / "inbox" / f"{job}.bundle")
        (up / "requests" / f"{job}.json").write_text(json.dumps({"id": job, "action": action, "by": "jerem@lab"}))
        subprocess.run([sys.executable, f"{HERE}/scripts/updater.py"], env={**os.environ, "ITFACTORY_UPDATER_CONF": str(conf)}, check=True)
        return json.loads((up / "status" / f"{job}.json").read_text())

    L.sign, L.ask = sign, ask
    L.head = lambda: sh(app, "git", "rev-parse", "HEAD")  # noqa: E731
    L.at = lambda v: sh(pc, "git", "rev-parse", f"v{v}^{{commit}}")  # noqa: E731
    return L


def labels(st):
    return [(c["ok"], c["label"]) for c in st["checks"]]


def test_a_signed_update_passes_the_four_checks(lab):
    st = lab.ask("check", lab.sign("1.0f"))
    assert st["state"] == "checked", st
    assert labels(st) == [(True, "It is an IT Factory update"), (True, "It continues from 1.0e, the version in use"), (True, "Signed by an allowed key"), (True, "Version 1.0f")]
    assert st["signer"] == "jerem@dev01" and st["news"] == ["Something new in 1.0f", "Another thing"]
    assert lab.head() == lab.at("1.0e")  # a check changes nothing
    hello = json.loads((lab.up / "updater.json").read_text())
    assert hello["signers"][0].startswith("jerem@dev01 (SHA256:")


@pytest.mark.parametrize("case", ["unsigned", "other key", "skips", "not a bundle"])
def test_what_is_refused(lab, case, tmp_path):
    if case == "not a bundle":
        bad = tmp_path / "x.bundle"
        bad.write_text("hello")
        st = lab.ask("check", bad)
        assert labels(st)[0] == (False, "It is not an IT Factory update")
    elif case == "skips":
        st = lab.ask("check", lab.sign("1.0g"))
        assert labels(st)[1] == (False, "It needs an earlier update first")
    else:
        st = lab.ask("check", lab.sign("1.0f", key="bad") if case == "other key" else lab.sign("1.0f", signed=False))
        assert labels(st)[2] == (False, "Not signed by an allowed key") and labels(st)[3][0] is None
    assert st["state"] == "refused" and lab.head() == lab.at("1.0e")


def test_install_then_go_back(lab):
    st = lab.ask("install", lab.sign("1.0f"))
    assert st["state"] == "done", st
    assert [s["state"] for s in st["steps"]] == ["done"] * 6 and st["backup"].startswith("backups/it-factory-")
    assert lab.head() == lab.at("1.0f")
    assert "compose build app" in lab.log.read_text() and "compose up -d" in lab.log.read_text()
    hist = json.loads((lab.up / "history.json").read_text())
    assert hist[0]["ver"] == "1.0f" and hist[0]["by"] == "jerem@lab" and hist[0]["prev"] == lab.at("1.0e")
    # the next one goes on from there
    assert lab.ask("check", lab.sign("1.0g"), job="00000000000000aa")["state"] == "checked"
    # back to 1.0e, with the backup made just before 1.0f
    st = lab.ask("back", job="1111111111111111")
    assert st["state"] == "done", st
    assert lab.head() == lab.at("1.0e") and f"restore {hist[0]['backup']} --yes" in lab.log.read_text()
    assert json.loads((lab.up / "history.json").read_text()) == [] and json.loads((lab.up / "gone.json").read_text())[0]["ver"] == "1.0f"


def test_an_update_that_fails_its_checks_goes_back_by_itself(lab):
    (lab.fake / "broken-1.0f").write_text("")
    st = lab.ask("install", lab.sign("1.0f"))
    assert st["state"] == "rolledback", st
    assert "did not pass its checks" in st["error"] and lab.head() == lab.at("1.0e")
    assert [s["state"] for s in st["steps"]][5] == "failed" and st["steps"][-1]["state"] == "done"
    assert f"restore {st['backup']} --yes" in lab.log.read_text()
    assert not os.path.exists(lab.up / "history.json")


def test_requests_with_strange_names_are_ignored(lab):
    (lab.up / "requests" / "x.json").write_text(json.dumps({"id": "../../etc/passwd", "action": "install"}))
    lab.ask("check", lab.sign("1.0f"))
    assert os.listdir(lab.up / "requests") == [] and sorted(os.listdir(lab.up / "status")) == ["0123456789abcdef.json"]


def test_one_file_skips_versions(lab):
    """2.0a: a bundle made from an older version installs on that version and on any version after it."""
    st = lab.ask("check", lab.sign("1.0g", prev="1.0e"))
    assert st["state"] == "checked" and labels(st)[1] == (True, "It continues from 1.0e, the version in use"), st
    assert lab.ask("install", lab.sign("1.0g", prev="1.0e"), job="00000000000000bb")["state"] == "done"
    assert lab.head() == lab.at("1.0g")


def test_sign_update_from(tmp_path):
    """2.0a: scripts/sign-update.sh VERSION --from OLDER, on a copy of the PC folder."""
    pc, keys, out = tmp_path / "pc", tmp_path / "keys", tmp_path / "out"
    for d in (pc, keys):
        d.mkdir()
    sh(pc, "git", "init", "-q", "-b", "main")
    for v in ("1.8a", "1.9", "1.9b", "2.0a"):
        commit(pc, v)
    (pc / "scripts").mkdir()
    shutil.copyfile(f"{HERE}/scripts/sign-update.sh", pc / "scripts" / "sign-update.sh")
    sh(keys, "ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "k", "-f", str(keys / "k"))
    env = {"ITFACTORY_SIGNING_KEY": str(keys / "k"), "ITFACTORY_OUT": str(out), "GIT_COMMITTER_NAME": "J", "GIT_COMMITTER_EMAIL": "j@j"}
    run = lambda *a: subprocess.run([shutil.which("bash"), "scripts/sign-update.sh", *a], cwd=pc, capture_output=True, text=True, env={**os.environ, **env})  # noqa: E731
    r = run("2.0a", "--from", "1.8a")
    assert r.returncode == 0 and "for a server on 1.8a, or on any version after it" in r.stdout, r.stderr
    heads = sh(pc, "git", "bundle", "list-heads", str(out / "it-factory-2.0a-signed.bundle"))
    assert "refs/tags/release-2.0a" in heads
    for v in ("1.8a", "1.9b"):  # a server on 1.8a or on 1.9b has what the file needs
        sh(tmp_path, "git", "clone", "-q", "-b", f"v{v}", str(pc), str(tmp_path / v))
        sh(tmp_path / v, "git", "bundle", "verify", str(out / "it-factory-2.0a-signed.bundle"))
    assert "(for a server on 1.9b" in run("2.0a").stdout  # without --from: the version just before
    for bad, says in ((("--from", "2.0a"), "does not come before"), (("--from", "1.7"), "no version 1.7"), (("--from",), "Give the version"), (("--since", "1.8a"), "Unknown option")):
        r = run("2.0a", *bad)
        assert r.returncode == 1 and says in r.stderr, (bad, r.stderr)


def test_the_other_servers_take_each_new_version_one_at_a_time(lab, tmp_path):
    """2.3b: this server first (the backup, the new tables, its checks), then each other server; one that fails keeps its version."""
    ha = lab.fake / "ha.sh"
    ha.write_text(f'''echo "ha $*" >> {lab.log}
case "$1" in
  others) printf 'itf-2 10.0.0.12\\nitf-3 10.0.0.13\\n';;
  update-one) if [ "$2" = 10.0.0.13 ]; then echo "itf-3 did not start $3, so it went back to its own version." >&2; exit 1; fi;;
esac
''')
    with open(tmp_path / "updater.conf", "a") as f:
        f.write(f'\nha=["bash", "{ha}"]\n')
    st = lab.ask("install", lab.sign("1.0f"))
    assert st["state"] == "done", st
    assert [(s["label"], s["state"]) for s in st["steps"][6:]] == [("Bring 1.0f to itf-2", "done"), ("Bring 1.0f to itf-3", "failed")]
    assert st["kept"] == [{"name": "itf-3", "why": "itf-3 did not start 1.0f, so it went back to its own version."}]
    log = lab.log.read_text()
    assert log.index("compose up -d") < log.index("ha update-one 10.0.0.12 1.0f") < log.index("ha update-one 10.0.0.13 1.0f")
    st = lab.ask("back", job="1111111111111111")  # back to 1.0e: the others follow too
    assert st["state"] == "done", st
    assert "ha update-one 10.0.0.12 1.0e" in lab.log.read_text() and st["steps"][-2]["label"] == "Bring 1.0e to itf-2"
