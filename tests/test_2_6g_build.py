"""2.6g: the build sets and the build over SSH, against a pretended VM that answers as buildkit/ctl.sh does. The real thing: checks/2.6g/trial_build.py."""

import re
import shutil
import subprocess

import pytest
from conftest import audit, sql
from itfactory import buildsets, buildvm, db, library, tasks
from itfactory.net import Refused
from itfactory.tables import LibraryBuild

LOOK = """os|ubuntu|24.04|Ubuntu 24.04.5 LTS
name|build-vm
cpu|4
memory|8413470720
free|58719424512
gcc|13.3.0
python|Python 3.12.3
disk|sda|42949672960|system
disk|sdb|42949672960|empty
disk|sdz|42949672960|used
---
== The VM
  OK    Ubuntu 24.04.5 LTS
  LOOK  something to look at
== The disks
  OK    software: /dev/sdb
Ready. Nothing was changed.
"""


class FakeVm:
    """What the VM holds: ctl.sh, its state, and what it was asked."""
    said: list = []
    world: dict = {}

    def __init__(self, host, port, user, fp, password="", key=""):
        w = FakeVm.world
        if w.get("down"):
            w["down"] -= 1
            raise Refused(f"{host} cannot be reached over SSH: TimeoutError.")
        if fp != "SHA256:good":
            raise Refused(f"The SSH key of {host} is not the one that was accepted. Stopped: nothing was sent.")
        if password and password != "r1ght-Pass":
            raise Refused(f"{host} refused the user {user}, or its password.")
        if not password and not w.get("installed"):
            raise Refused(f"{host} refused the user {user}, or its key.")
        self.user, self.cl, self.gen = user, self, w["boot"]

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def become_root(self):
        return "with its password"

    def run(self, command, data=b"", timeout=60, most=0):
        return 0, "ubuntu|24.04|Ubuntu 24.04.5 LTS\n", ""

    def root(self, command, data=b"", timeout=60):
        FakeVm.said.append(command)
        if "bash -s look" in command:
            assert data.startswith(b"#!/usr/bin/env bash") and "PROXY=http://proxy.lab.example:3128" in command
            return 0, LOOK, ""
        if "test -e" in command and "echo yes" in command:
            return 0, "", ""
        assert "ctl.sh first builder" in command
        FakeVm.world["installed"], FakeVm.world["tar"] = True, data
        return 0, "ready\n", ""

    def ctl(self, words, data=b"", timeout=60):
        w = FakeVm.world
        if self.gen != w["boot"]:
            raise Refused("The connection to the VM was cut: EOFError.")
        FakeVm.said.append("ctl " + words)
        do, *rest = words.split()
        if do == "run":
            w.update(run=words, code=None, n=0)
            if "from" in words:
                w["fail"] = ""
            return "started"
        if do == "status":
            w["n"] = w.get("n", 0) + 1
            steps, tests = w["steps"], "validate" in w.get("run", "")
            done = steps if tests else steps[:w["n"]]
            if w.get("fail") and not tests and w["fail"] in done:
                done = steps[:steps.index(w["fail"])]
                w["code"] = 1
            elif len(done) == len(steps) and w.get("run"):
                w["code"] = w.get("tests", 0) if tests else 0
            out = "".join(f"== {s}, 10:00:0{i % 10}\n  OK    {s} is good\n   done in {i} s\n\n" for i, s in enumerate(done)) + ("  KO    the compiler said no\n" if w["code"] == 1 and not tests else "")
            frm = int(rest[0])
            body = out.encode()[frm:].decode()
            return f"boot|{w['boot']}\nunit|{'inactive' if w['code'] is not None else 'active'}\ncode|{'' if w['code'] is None else w['code']}\n" + "".join(f"done|{s}|{i}\n" for i, s in enumerate(done)) + f"size|{len(out)}\nlog|{steps[len(done)] if len(done) < len(steps) else 'clean'}\ntail|CC file.o\n---\n" + body
        if do == "reboot":
            w["boot"] = w.get("boot", 1) + 1
            w["down"] = 2  # two calls fail while it restarts
        if do == "get" and rest[0] == "after.out":
            return "== The final tests of pg18, 2026-12-22 10:30, up 1 minute\n  OK    PostgreSQL: 18.6\n" + ("  KO    something listens on 5432\n" if w.get("tests") else "ALL GOOD: 9 groups of tests\n")
        if do == "get":
            return "== The VM\n  OK    Ubuntu 24.04.5 LTS\nReady. Nothing was changed.\n\n== disks, 10:00:00\n  OK    /opt/pgsql\n   done in 0 s\n\n== geo, 10:00:03\n  OK    GEOS: 3.14.1\n   done in 3 s\n"
        if do == "end":
            w["installed"] = False
        return "ok"


@pytest.fixture
def vm(admin, monkeypatch):
    """A VM to build pg18 on, and a page that has read its key."""
    text = buildsets.script("pg18", "ubuntu2404")
    FakeVm.said, FakeVm.world = [], {"boot": 1, "code": None, "steps": [s["k"] for s in buildsets.steps(text)]}
    monkeypatch.setattr(buildvm, "Vm", FakeVm)
    monkeypatch.setattr(buildvm, "INLINE", True)
    monkeypatch.setattr(buildvm.time, "sleep", lambda s: None)
    monkeypatch.setattr(buildvm, "target", lambda h, p: None)
    return FakeVm


FORM = {"host": "pg-build-01.lab.example", "port": 22, "user": "builder", "password": "r1ght-Pass", "fp": "SHA256:good", "kit": "pg18", "aim": "image", "proxy": "http://proxy.lab.example:3128"}
GO = FORM | {"system": "ubuntu2404", "os": "Ubuntu 24.04.5 LTS", "cpu": 4, "layout": "named", "software": ["sdb"], "data": [], "logs": [], "format": True}


def build(admin, ok=200, **more):
    r = admin.post("/api/library/builds", json={"form": GO | more})
    assert r.status_code == ok, r.text
    return admin.get(f"/api/library/builds/{r.json()['id']}").json() if ok == 200 else r.json()["error"]


# ---------- the sets

@pytest.mark.parametrize("system", list(buildsets.SYSTEMS))
@pytest.mark.parametrize("kit", list(buildsets.KITS))
def test_each_set_has_its_script_on_each_system(kit, system, tmp_path):
    text = buildsets.script(kit, system)
    assert not re.search(r"@[A-Z_]{2,}@", text) and f"SET={kit}; SYSTEM=" in text and buildsets.SYSTEMS[system]["label"] in text
    assert ("do_patroni" in text) == (kit in ("pg18-ha", "pg17-ha")) and ("do_server" in text) == buildsets.KITS[kit]["server"]
    p = tmp_path / buildsets.file(kit, system)
    p.write_text(text)
    assert subprocess.run([shutil.which("bash"), "-n", str(p)], capture_output=True).returncode == 0
    if check := shutil.which("shellcheck"):
        r = subprocess.run([check, "-S", "warning", str(p), str(buildsets.HERE / "ctl.sh")], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout
    names = [s["k"] for s in buildsets.steps(text)]
    line = re.search(r"^steps\(\)\{.*?\n?.*$", text, re.M).group(0)
    assert names[0] == "disks" and names[-2:] == ["off", "clean"] and all(n in line or n in text for n in names)
    for s in buildsets.steps(text):
        assert buildsets.body(text, "do_" + s["k"]) and buildsets.body(text, "ok_" + s["k"]), s["k"]
        assert "HA only" not in s["why"] or kit in ("pg18-ha", "pg17-ha")


def test_what_ndb_says_warns_and_never_blocks(admin):
    assert buildsets.SAYS[("pg18-ha", "rocky97")][0] and not buildsets.SAYS[("pg18-ha", "rocky10")][0]
    r = admin.get("/api/library/sets/pg18-ha/rocky10").json()
    assert not r["listed"] and "for tests" not in r["script"].lower()[:200] and "HAPROXY:-3.4.6" in r["script"]
    assert "HAPROXY:-2.9.16" in admin.get("/api/library/sets/pg18-ha/ubuntu2404").json()["script"], "what NDB 2.12 lists for Ubuntu"
    assert admin.get("/api/library/sets/pg18-ha/windows").status_code == 404


# ---------- the VM

def test_the_check_reads_and_writes_nothing(admin, vm):
    r = admin.post("/api/library/check", json={"form": FORM | {"layout": "auto"}})
    assert r.status_code == 200, r.text
    c = r.json()
    assert (c["system"], c["hostname"], c["cpu"], c["ready"], c["listed"]) == ("ubuntu2404", "build-vm", 4, True, True)
    assert c["plan"] == {"software": ["sdb"], "data": [], "logs": []} and [d["use"] for d in c["disks"]] == ["system", "empty", "used"]
    assert [x["s"] for x in c["lines"]] == ["ok", "look", "ok"]
    assert not vm.world.get("installed") and not any(x.startswith("ctl") for x in vm.said)
    assert "r1ght-Pass" not in " ".join(vm.said) + "\n".join(audit())
    bad = admin.post("/api/library/check", json={"form": FORM | {"fp": "SHA256:other"}})
    assert bad.status_code == 502 and "not the one that was accepted" in bad.json()["error"]


def test_what_a_build_refuses(admin, vm):
    for more, said in (({"kit": "oracle"}, "Choose the set"), ({"user": "a;b"}, "Type the user"), ({"password": ""}, "Type the password"), ({"fp": ""}, "Accept the SSH key"), ({"format": False}, "may be formatted"),
                       ({"software": []}, "one disk for the software"), ({"software": ["sdb; rm"]}, "refused"), ({"data": ["sdb"], "logs": ["sdc"]}, "twice"), ({"data": ["sdc"]}, "or for none"),
                       ({"proxy": "http://me:secret@proxy:3128"}, "without a user"), ({"layout": "auto"}, "not named"), ({"system": "windows"}, "Check the VM first"), ({"sources": "0" * 16}, "not in the library")):
        assert said in build(admin, 400, **more), more
    assert vm.said == [] and sql("SELECT count(*) FROM library_build")[0][0] == 0


def test_a_build_to_its_end(admin, vm):
    b = build(admin)
    assert (b["state"], b["phase"], b["why"], b["key"]) == ("good", "done", "", False), b
    asked = [x.removeprefix("ctl ").split()[0] for x in vm.said if x.startswith("ctl ") and "status" not in x]
    assert asked == ["forget", "run", "reboot", "run", "get", "get", "end"], "in this order"
    assert "ctl run run.out all" in vm.said and "ctl run after.out validate" in vm.said
    text = vm.world["tar"].decode(errors="replace")
    assert "SOFTWARE_DISK=sdb" in text and "CONFIRM=FORMAT" in text and "FOR=image" in text and "restrict" in text and "PRIVATE KEY" not in text
    assert [s["sec"] is not None for s in b["steps"]] == [True] * len(b["steps"])
    # the two files, made from this build
    md, sh = (admin.get(f"/api/library/builds/{b['id']}/files/{w}") for w in ("md", "sh"))
    assert sh.text == buildsets.script("pg18", "ubuntu2404") and 'filename="pg18-ubuntu2404.sh"' in sh.headers["content-disposition"]
    for part in ("## 2. Get on the server", "## 4. The same, step by step", "ALL GOOD: 9 groups of tests", "GEOS: 3.14.1", "register-on", "sudo bash pg18-ubuntu2404.sh only geo", "HA only"):
        assert (part in md.text) == (part != "HA only"), part
    import hashlib
    assert hashlib.sha256(sh.content).hexdigest() in md.text
    kept = str(sql("SELECT meta FROM library_build")[0][0])
    assert "r1ght-Pass" not in kept and "'key'" not in kept, "the key of the build is deleted with its end"
    log = "\n".join(audit())
    assert "Build started pg18 on pg-build-01.lab.example" in log and "1 disks formatted: sdb" in log and "Build good" in log
    assert sql("SELECT state FROM task WHERE kind='build'")[0][0] == "done"


def test_a_step_that_fails_leaves_the_vm_and_goes_on_from_there(admin, vm):
    vm.world["fail"] = "geo"
    b = build(admin)
    assert (b["state"], b["cur"], b["key"]) == ("failed", "geo", True) and "GEOS, PROJ and GDAL. the compiler said no" in b["why"]
    assert vm.world["installed"], "the VM is left as it is"
    assert admin.post(f"/api/library/builds/{b['id']}/again").status_code == 200
    assert "ctl run run.out from geo" in vm.said
    assert admin.get(f"/api/library/builds/{b['id']}").json()["state"] == "good"


def test_the_final_tests_that_fail_say_which(admin, vm):
    vm.world["tests"] = 1
    b = build(admin)
    assert b["state"] == "failed" and "something listens on 5432" in b["why"] and b["phase"] == "tests"
    r = admin.post(f"/api/library/builds/{b['id']}/leave")
    assert r.status_code == 200 and not vm.world["installed"] and vm.said[-1] == "ctl end"
    b = admin.get(f"/api/library/builds/{b['id']}").json()
    assert not b["key"] and admin.post(f"/api/library/builds/{b['id']}/again").status_code == 400


def test_a_server_that_stopped_gives_its_build_to_another(admin, vm, monkeypatch):
    monkeypatch.setattr(buildvm, "_go", lambda bid: None)  # this server stops right after the start
    b = build(admin)
    assert b["state"] == "running"
    monkeypatch.undo()
    for k, v in (("Vm", FakeVm), ("INLINE", True), ("target", lambda h, p: None)):
        monkeypatch.setattr(buildvm, k, v)
    monkeypatch.setattr(buildvm.time, "sleep", lambda s: None)
    sql("UPDATE task SET beat = now() - interval '10 minutes'")
    lost = tasks.sweep()
    assert [x["kind"] for x in lost] == ["build"] and admin.get(f"/api/library/builds/{b['id']}").json()["state"] == "good"


def test_stop(admin, vm, monkeypatch):
    monkeypatch.setattr(buildvm, "_go", lambda bid: None)
    b = build(admin)
    assert build(admin, 409).endswith("already.")
    assert admin.post(f"/api/library/builds/{b['id']}/stop").status_code == 200
    buildvm.follow(b["id"])
    b = admin.get(f"/api/library/builds/{b['id']}").json()
    assert b["state"] == "stopped" and "ctl stop" in vm.said and b["key"]


def test_a_user_reads_a_build_but_makes_none(admin, user, vm):
    b = build(admin)
    key = next(g["key"] for g in admin.state()["menus"]["groups"] if g["name"] == "Users")
    admin.put("/api/menus", json={"lines": {key: {"library": "sees"}}})
    assert user.get(f"/api/library/builds/{b['id']}").json()["runbook"]
    for what in ("stop", "again", "leave"):
        assert user.post(f"/api/library/builds/{b['id']}/{what}").status_code == 403
    assert user.post("/api/library/builds", json={"form": GO}).status_code == 403


def test_a_vm_is_never_this_server():
    for host in ("127.0.0.1", "localhost", "169.254.169.254", "bad host", "a;b"):
        with pytest.raises(Exception, match="VM|DNS"):
            buildvm.target(host, 22)


def test_the_master_key_seals_the_key_of_a_build(admin, vm, monkeypatch):
    monkeypatch.setattr(buildvm, "_go", lambda bid: None)
    b = build(admin)
    with db.session() as s:
        x = s.get(LibraryBuild, b["id"])
        assert "PRIVATE KEY" not in str(x.meta) and x.meta["key"]
    assert library.GROUPS
