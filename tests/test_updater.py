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


def test_a_damaged_file_says_why_and_what_to_compare(lab, tmp_path):
    """2.6g (Jerem, 22 December 2026, 16:02): "index-pack died" alone said nothing: Git gives the reason on the lines before."""
    import hashlib
    whole = lab.sign("1.0f").read_bytes()
    bad = tmp_path / "bad.bundle"
    at = whole.index(b"PACK") + 40
    for data in (whole[:-30], whole[:at] + bytes([whole[at] ^ 0xFF]) + whole[at + 1:]):  # cut at its end, then one byte changed
        bad.write_bytes(data)
        st = lab.ask("check", bad)
        assert st["state"] == "refused" and labels(st)[:2] == [(True, "It is an IT Factory update"), (False, "This server cannot unpack the file")], st
        said = st["checks"][1]["detail"]
        assert "fatal:" in said and "index-pack died" in said and hashlib.sha256(data).hexdigest() in said and f"{len(data)} bytes" in said, said
    assert lab.head() == lab.at("1.0e")
    assert lab.ask("check", lab.sign("1.0f"))["state"] == "checked", "the right file, just after"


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


def test_a_version_without_restore_to_any_minute_does_not_keep_postgresql_archiving(lab, tmp_path):
    """2.5f: back to 2.5e with it on, PostgreSQL would keep every change for a program that is not set any more, and fill the disk."""
    (lab.pc / "scripts").mkdir()
    (lab.pc / "scripts" / "pitr.sh").write_text(f'echo "pitr $*" >> {lab.log}\n')
    for v in ("1.0h", "1.0i"):
        commit(lab.pc, v)
    with open(tmp_path / "updater.conf", "a") as f:
        f.write(f"\npitr={tmp_path / 'repo.env'}\n")
    (tmp_path / "repo.env").write_text("ENDPOINT=objects.lab.test\n")  # it is on
    for v, prev in (("1.0h", "1.0e"), ("1.0i", "1.0h")):
        lab.ask("check", lab.sign(v, prev=prev))
        assert lab.ask("install")["state"] == "done"
    lab.log.write_text("")
    assert lab.ask("back")["state"] == "done" and lab.head() == lab.at("1.0h") and "pitr" not in lab.log.read_text()  # 1.0h has it: it goes on
    lab.log.write_text("")
    assert lab.ask("back")["state"] == "done" and lab.head() == lab.at("1.0e")
    said = lab.log.read_text().splitlines()
    assert said.index("pitr off") < said.index("compose build app") and said.count("pitr off") == 1


def test_an_update_that_fails_its_checks_goes_back_by_itself(lab):
    (lab.fake / "broken-1.0f").write_text("")
    st = lab.ask("install", lab.sign("1.0f"))
    assert st["state"] == "rolledback", st
    assert "did not pass its checks" in st["error"] and lab.head() == lab.at("1.0e")
    assert [s["state"] for s in st["steps"]][5] == "failed" and st["steps"][-1]["state"] == "done"
    assert f"restore {st['backup']} --yes" in lab.log.read_text()
    assert not os.path.exists(lab.up / "history.json")


def checks(lab, before, after):
    """check.sh of the stand-in server: what it says on 1.0e, then on the new version."""
    (lab.fake / "check.sh").write_text('v=$(sed -n \'s/.*"\\(.*\\)"/\\1/p\' itfactory/__init__.py)\n'
                                       'echo "OK      HTTPS answers, and the database works ({\\"status\\":\\"ok\\",\\"version\\":\\"$v\\"})"\n'
                                       f'if [ "$v" = 1.0e ]; then printf "{before}"; else printf "{after}"; fi\nexit 1\n')


def test_what_was_wrong_before_does_not_undo_an_update(lab):
    """2.5e, on a real server: with a name that is not in the DNS yet, every update from the page went back after two minutes, and said broken."""
    dns = "PROBLEM the name itf.lab.test points to the moving address: it gives nothing: point it to 10.0.0.10\\n"
    checks(lab, dns + "OK      container app is healthy\\n", dns + "OK      container app is healthy\\nPROBLEM a check that this version adds: not yet\\n")
    st = lab.ask("install", lab.sign("1.0f"))
    assert st["state"] == "done" and lab.head() == lab.at("1.0f"), st


def test_what_worked_and_stopped_undoes_it_and_is_named(lab):
    checks(lab, "OK      nothing is shown without signing in\\n", "PROBLEM nothing is shown without signing in: 200\\n")
    st = lab.ask("install", lab.sign("1.0f"))
    assert st["state"] == "rolledback" and lab.head() == lab.at("1.0e"), st
    assert st["error"] == "1.0f did not pass its checks: nothing is shown without signing in: 200. Going back to 1.0e."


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


def test_sign_the_file_received_in_one_command(tmp_path):
    """2.5a: scripts/sign-update.sh FILE.update: the version comes out of the file, the files of the folder are not touched, and the
    signed file works from 2.2 on."""
    made, pc, keys, inbox = tmp_path / "made", tmp_path / "pc", tmp_path / "keys", tmp_path / "Downloads"
    for d in (made, keys, inbox):
        d.mkdir()
    sh(made, "git", "init", "-q", "-b", "main")
    for v in ("2.1", "2.2", "2.4e"):
        commit(made, v)
    sh(tmp_path, "git", "clone", "-q", str(made), str(pc))  # the PC, on 2.4e
    for v in ("2.5a", "2.5b"):
        commit(made, v)
        sh(made, "git", "bundle", "create", str(inbox / f"it-factory-{v}.update"), "main", f"v{v}", "^v2.2")
    (pc / "scripts").mkdir()
    shutil.copyfile(f"{HERE}/scripts/sign-update.sh", pc / "scripts" / "sign-update.sh")
    (pc / "README.md").write_text("changed by hand, not committed\n")
    sh(keys, "ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "k", "-f", str(keys / "k"))
    env = {"ITFACTORY_SIGNING_KEY": str(keys / "k"), "GIT_COMMITTER_NAME": "J", "GIT_COMMITTER_EMAIL": "j@j"}
    run = lambda *a, cwd=pc: subprocess.run([shutil.which("bash"), str(pc / "scripts" / "sign-update.sh"), *a], cwd=cwd, capture_output=True, text=True, env={**os.environ, **env})  # noqa: E731
    was = sh(pc, "git", "rev-parse", "HEAD")
    r = run(str(inbox / "it-factory-2.5a.update"))
    assert r.returncode == 0 and "for a server on 2.2, or on any version after it" in r.stdout, r.stderr
    assert "git push origin 'v2.5a^{commit}:refs/heads/main' v2.5a release-2.5a" in r.stdout and "git merge --ff-only v2.5a" in r.stdout
    signed = inbox / "it-factory-2.5a-signed.bundle"
    assert signed.exists() and sh(pc, "git", "rev-parse", "HEAD") == was and (pc / "README.md").read_text().startswith("changed by hand")
    for v, ok_ in (("2.1", False), ("2.2", True), ("2.4e", True)):  # one file for every server since 2.2
        sh(tmp_path, "git", "clone", "-q", "--single-branch", "--no-tags", "-b", f"v{v}", made.as_uri(), str(tmp_path / v))
        assert (subprocess.run([shutil.which("git"), "bundle", "verify", str(signed)], cwd=tmp_path / v, capture_output=True).returncode == 0) is ok_, v
    assert run("it-factory-2.5a.update", cwd=inbox).returncode == 0, "signed again, from the folder of the file"
    # the next one, without 2.5a merged
    assert run(str(inbox / "it-factory-2.5b.update")).returncode == 0 and (inbox / "it-factory-2.5b-signed.bundle").exists()
    # what is refused, and nothing is signed
    (inbox / "broken.update").write_bytes((inbox / "it-factory-2.5b.update").read_bytes()[:-400])
    (inbox / "text.update").write_text("hello")
    commit(made, "2.6")
    sh(made, "git", "bundle", "create", str(inbox / "far.update"), "main", "v2.6", "^v2.5b")
    sh(pc, "git", "tag", "-d", "v2.5b", "release-2.5b")
    sh(pc, "git", "gc", "-q", "--prune=now")
    sh(made, "git", "tag", "-f", "v2.5a", "v2.5b")
    sh(made, "git", "bundle", "create", str(inbox / "again.update"), "main", "v2.5a", "^v2.2")
    for name, says in (("text.update", "is not the .update file of one version"), ("far.update", "continues from a version your folder does not have"), ("none.update", "There is no file"),
                       ("again.update", "a version is never written twice")):
        r = run(str(inbox / name))
        assert r.returncode == 1 and says in r.stderr and "Nothing was signed" in r.stderr, (name, r.stdout, r.stderr)
    r = run(str(inbox / "broken.update"))
    assert r.returncode == 1 and "is damaged: download it again" in r.stderr and not sh(pc, "git", "tag", "-l", "release-2.5b")
    r = run("2.9")
    assert r.returncode == 1 and "no version 2.9. Give the file" in r.stderr


def test_the_file_received_is_not_signed_yet(lab, tmp_path):
    """2.5a: the .update file uploaded as it is: the page says what to do with it."""
    plain = tmp_path / "it-factory-1.0f.update"
    sh(lab.pc, "git", "bundle", "create", str(plain), "main", "v1.0f", "^v1.0e")
    st = lab.ask("check", plain)
    assert st["state"] == "refused" and labels(st)[0] == (False, "This is 1.0f, not signed yet") and "scripts/sign-update.sh it-factory-1.0f.update" in st["checks"][0]["detail"]
    assert labels(st)[1][0] is None and lab.head() == lab.at("1.0e")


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
