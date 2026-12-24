"""2.7d: the machines for nkp. The machine is pretended, but nkpkit/box.py runs for real on it, as it would there: only SSH and sudo are played."""

import http.server
import json
import os
import pathlib
import shlex
import shutil
import ssl
import subprocess
import sys
import tarfile
import threading
import time

import fakeimages
import pytest
from conftest import audit
from test_2_7b_first import DOCKER, first, server  # noqa: F401
from test_2_7b_images import form, keep, reg  # noqa: F401
from test_2_7b_nkp import ask, bad, lab, look, new, one, ready  # noqa: F401

from itfactory import buildvm, db, libimages, nkpbox, nkpcli, nkpfirst, pki, registry
from itfactory.net import Refused
from itfactory.tables import NkpMachine

BOX = pathlib.Path(nkpbox.BOX)
FP = "SHA256:good"


class Machine:
    """A Linux VM: its folders, a pretended docker, and what was asked of it."""

    def __init__(self, tmp: pathlib.Path):
        self.tmp, self.home, self.asked, self.down = tmp, tmp / "m" / "it-factory-nkp", [], False
        (tmp / "m" / "bin").mkdir(parents=True)
        d = tmp / "m" / "bin" / "docker"
        d.write_text(DOCKER)
        d.chmod(0o755)
        (tmp / "m" / "meminfo").write_text("MemTotal: 16000000 kB\nMemAvailable: 12000000 kB\n")
        self.env = {"PATH": f"{tmp / 'm' / 'bin'}:{os.environ['PATH']}", "FAKE": str(tmp / "m"), "NKP_BOX_HOME": str(self.home), "NKP_BOX_RUN": str(tmp / "m" / "run"),
                    "NKP_BOX_SUDOERS": str(tmp / "m" / "sudoers"), "NKP_MEMINFO": str(tmp / "m" / "meminfo"), "NKP_BOX_PLAIN": "1"}

    def box(self, args: list[str], data: bytes, script: bool = False) -> tuple[int, str, str]:
        r = subprocess.run([sys.executable, "-" if script else str(self.home / "box.py"), *args], input=data, capture_output=True, env=self.env, timeout=60)
        return r.returncode, r.stdout.decode(), r.stderr.decode()

    def wait(self) -> None:
        """Until no job runs there."""
        for _ in range(200):
            if not any(p.read_text().startswith("running") for p in (self.home / "jobs").glob("*.state")):
                return
            time.sleep(0.05)
        raise AssertionError("the job did not end")


def vm_for(m: Machine):
    class Vm:
        def __init__(self, host, port, user, fp, password="", key=""):
            if m.down:
                raise Refused(f"{host} cannot be reached over SSH: TimeoutError.")
            if fp != FP:
                raise Refused(f"The SSH key of {host} is not the one that was accepted. Stopped: nothing was sent.")
            if password:
                assert user == "sysadmin"
                if password != "r1ght-Pass":
                    raise Refused(f"{host} refused the user {user}, or its password.")
            else:  # only the key that IT Factory made, and only for its own user
                pub = (m.home / "key.pub").read_text().split()[1]
                assert user == "itfactory-nkp" and buildvm.private_key(key).get_base64() == pub
            self.user, self.pw = user, password

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def become_root(self):
            return "with its password"

        def run(self, command, data=b"", timeout=60, most=0):
            data = data if isinstance(data, bytes) else b"".join(data)
            if "SSH_CONNECTION" in command:
                return 0, "192.0.2.10 50022 192.0.2.60 22\n", ""
            assert command.startswith("sudo -n /var/lib/it-factory-nkp/box.py ") and not self.pw
            m.asked.append(command.split("box.py ", 1)[1])
            return m.box(shlex.split(m.asked[-1]), data)

        def root(self, command, data=b"", timeout=60):
            assert self.pw
            if command.startswith("python3 - look"):
                return m.box(shlex.split(command)[2:], data, True)
            assert "box.py install itfactory-nkp 192.0.2.10" in command
            m.home.mkdir(parents=True)
            with tarfile.open(fileobj=__import__("io").BytesIO(data)) as t:
                t.extractall(m.home, filter="data")
            for d in ("programs", "jobs"):
                (m.home / d).mkdir()
            return 0, "user|ready\nready\n", ""

    return Vm


@pytest.fixture
def machine(admin, tmp_path, monkeypatch):
    m = Machine(tmp_path)
    monkeypatch.setattr(nkpbox, "VM", vm_for(m))
    monkeypatch.setattr(nkpbox, "KEY", lambda host, port: {"type": "ed25519", "fp": FP})
    monkeypatch.setattr(nkpbox, "INLINE", True)
    monkeypatch.setattr(buildvm, "target", lambda host, port: None)
    return m


SIGN = {"name": "nkp-tools-01", "host": "192.0.2.60", "user": "sysadmin", "password": "r1ght-Pass", "fp": FP}


def add(admin, lab, **more):  # noqa: F811
    r = form(admin, "/api/admin/nkp-machines", **(SIGN | {"pcs": [lab.pc], "version": "2.19.0"} | more))
    assert r.status_code == 200, r.text
    return r.json()["id"]


def rows(admin) -> list[dict]:
    return admin.get("/api/admin/nkp-machines").json()["rows"]


# ---------- add a machine

def test_a_look_writes_nothing(admin, user, ready, machine):  # noqa: F811
    assert form(admin, "/api/admin/nkp-machines/key", host="192.0.2.60").json()["fp"] == FP
    v = form(admin, "/api/admin/nkp-machines/look", **SIGN, pcs=[ready.pc]).json()
    said = {x["t"]: x["lv"] for x in v["lines"]}
    assert said[next(k for k in said if "vCPU" in k)] == "ok" and said["Docker"] == "ok" and v["versions"] == ["2.19.0"] and not v["kit"]
    assert [k for k, lv in said.items() if lv == "bad"] == [k for k in said if k.startswith("It does not reach")] and not machine.home.exists()  # nothing answers at these sample addresses
    assert form(admin, "/api/admin/nkp-machines/look", **(SIGN | {"password": "wrong"})).json()["error"] == "192.0.2.60 refused the user sysadmin, or its password."
    assert form(admin, "/api/admin/nkp-machines/look", **(SIGN | {"fp": ""})).status_code == 400
    assert form(user, "/api/admin/nkp-machines/look", **SIGN).status_code == 403 and user.get("/api/admin/nkp-machines").status_code == 403


def test_set_it_up(admin, ready, machine):  # noqa: F811
    assert admin.get("/api/admin/nkp-machines").json()["server"]  # none yet: nkp still runs where 2.7b ran it
    i = add(admin, ready)
    (r,) = rows(admin)
    assert (r["st"], r["versions"], [s["st"] for s in r["steps"]], r["tool"], r["busy"]) == ("ready", ["2.19.0"], ["ok"] * 4, "docker", False), r
    assert r["steps"][0]["say"] == "itfactory-nkp, from 192.0.2.10 only" and "options for a new cluster" in r["steps"][3]["say"]
    want = [nkpfirst.sha(p) for p in nkpfirst.files("2.19.0").values()]
    assert [nkpfirst.sha(machine.home / "programs" / "2.19.0" / n) for n in nkpbox.NAMES] == want
    assert (machine.home / "programs" / "2.19.0" / "nkp").stat().st_mode & 0o777 == 0o500 and "BEGIN CERTIFICATE" in (machine.home / "ca.pem").read_text()
    with db.session() as s:
        m = s.get(NkpMachine, i)
        assert m.user == "itfactory-nkp" and "PRIVATE KEY" in m.key and "r1ght-Pass" not in json.dumps([m.meta, m.host, m.name])
        raw = s.connection().exec_driver_sql("SELECT key FROM nkp_machine").scalar()
        assert b"PRIVATE KEY" not in bytes(raw)  # sealed in the database
    assert any("NKP machine added nkp-tools-01" in x for x in audit()) and any("NKP machine ready" in x for x in audit()) and not admin.get("/api/admin/nkp-machines").json()["server"]
    assert form(admin, "/api/admin/nkp-machines", **(SIGN | {"version": "2.19.0"})).status_code == 409


def test_a_set_up_that_stops(admin, ready, machine, monkeypatch):  # noqa: F811
    monkeypatch.setattr(nkpbox, "send", lambda *a, **k: (_ for _ in ()).throw(Refused("kubectl did not come whole")))
    add(admin, ready)
    (r,) = rows(admin)
    assert (r["st"], r["why"], [s["st"] for s in r["steps"]]) == ("failed", "kubectl did not come whole", ["ok", "ok", "bad", ""])
    assert form(admin, f"/api/admin/nkp-machines/{r['id']}/leave").status_code == 200 and rows(admin) == []


def test_what_box_refuses(machine, admin, ready):  # noqa: F811
    add(admin, ready)
    ask_ = lambda words, body: machine.box(words, json.dumps(body).encode())  # noqa: E731
    assert ask_(["exec", "2.19.0"], {"words": ["get", "kubeconfig"], "help": True})[2].strip() == "This command is not one that IT Factory tries."
    assert ask_(["exec", "2.19.0"], {"words": ["create", "cluster", "nutanix"], "options": {"cluster-name": "x"}})[2].strip() == "Only a trial with --dry-run is run this way."
    assert ask_(["exec", "2.19.0"], {"words": ["create", "cluster", "nutanix"], "options": {"dry-run": "true", "cluster-name": "x; rm -rf /"}})[2].strip() == "The option cluster-name is refused."
    assert ask_(["exec", "2.19.0"], {"words": ["create", "cluster", "nutanix"], "options": {"dry-run": "true", "kubeconfig": "/etc/shadow"}})[2].strip() == "The option kubeconfig is refused."
    assert ask_(["exec", "2.18.0"], {"words": ["push", "bundle"], "help": True})[2].strip() == "The program nkp 2.18.0 is not on this machine."
    assert machine.box(["put", "2.19.0", "nkp", "0" * 64], b"another program")[2].startswith("nkp did not come whole") and machine.box(["put", "2.19.0", "sh", "0" * 64], b"x")[0] == 1
    assert machine.box(["start", "first", "../../x"], b"{}")[2].strip() == "This is not a job." and machine.box(["shell"], b"")[0] == 1


# ---------- what runs there

def test_a_trial_runs_on_the_machine(admin, ready, machine, monkeypatch):  # noqa: F811
    add(admin, ready)
    monkeypatch.setattr(nkpcli, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("nkp ran on the server of IT Factory")))
    v = look(admin, "cluster", **new(ready)).json()
    said = {x["t"]: x["more"] for x in v["lines"]}
    assert v["ok"], v["lines"]
    assert "Tried on nkp-tools-01" in said and "nkp says yes" in said and v["cmd"].startswith("nkp create cluster nutanix") and "pc-secret-pw" not in json.dumps(v) and "--registry-mirror-cacert ./mirror.pem" in v["cmd"]
    assert machine.asked[-1] == "exec 2.19.0"
    assert not list((machine.tmp / "m" / "run").glob("try-*"))  # the files of a trial, with its passwords, are gone
    assert look(admin, "cluster", **new(ready, box="nope")).json()["error"] == "This machine for nkp is not ready for this Prism Central."


def test_the_first_cluster_is_made_there(admin, server, machine, monkeypatch):  # noqa: F811
    from itfactory import k8s

    add(admin, server)
    v = look(admin, "first", **first(server)).json()
    assert v["ok"], v["lines"]
    assert [s["t"] for s in v["steps"]][:2] == ["nkp-tools-01 is checked", "A small cluster starts on nkp-tools-01"] and not v["allow"]
    i = ask(admin, "first", **first(server)).json()["id"]
    assert not list((server.u / "requests").iterdir())  # nothing is asked of the updater of this server
    (r,) = rows(admin)
    assert r["busy"] and r["job"] == "First cluster of NKP: nkp-one"
    again = look(admin, "first", **(first(server) | {"name": "nkp-two", "api": "192.0.2.190", "lbFrom": "192.0.2.191", "lbTo": "192.0.2.195"})).json()
    assert "nkp-tools-01 is busy now" in {x["t"] for x in again["lines"]}
    machine.wait()
    assert not list((machine.tmp / "m" / "run").glob("*.json"))  # the request, with its passwords, was read and removed
    log = (machine.home / "jobs").glob("*.log").__next__().read_text()
    assert "pc-secret-pw" not in log and "Signed in with ••••••" in log and "STEP 6" in log
    monkeypatch.setattr(k8s, "read", lambda s, src: [])
    nkpfirst.tick()
    x = one(admin, i)
    assert x["st"] == "done" and [s["st"] for s in x["steps"]] == ["ok"] * 7 and "dash-pw" not in json.dumps(x), x
    (r,) = rows(admin)
    assert not r["busy"] and r["ran"][0]["t"] == "First cluster of NKP: nkp-one" and r["ran"][0]["ok"] and not list((machine.home / "jobs").glob("*.out"))
    docker = [json.loads(x) for x in (machine.tmp / "m" / "docker.log").read_text().splitlines()]
    assert ["network", "create", "kind", "--driver", "bridge", "--subnet", "172.30.0.0/16"] in docker and any(d[:2] == ["load", "-q"] for d in docker)


def test_an_install_that_fails_there(admin, server, machine):  # noqa: F811
    add(admin, server)
    i = ask(admin, "first", **(first(server) | {"name": "nkp-broken"})).json()["id"]
    machine.wait()
    nkpfirst.tick()
    x = one(admin, i)
    bad_ = next(s for s in x["steps"] if s["st"] == "bad")
    assert x["st"] == "failed" and "machines did not become ready" in bad_["say"] and x["clean"] and not rows(admin)[0]["busy"], x
    (machine.tmp / "m" / "small").touch()  # the small cluster is still there
    assert admin.post(f"/api/kubernetes/changes/{i}/clean", json={}).status_code == 200 and not (machine.tmp / "m" / "small").exists() and not one(admin, i)["clean"]


def test_a_job_that_hangs_is_stopped_from_the_page(admin, user, server, machine):  # noqa: F811
    mid = add(admin, server)
    stop = lambda b=admin: b.post(f"/api/admin/nkp-machines/{mid}/stop", json={"form": {}})  # noqa: E731
    assert stop().status_code == 409 and "runs no job" in stop().json()["error"]
    i = ask(admin, "first", **(first(server) | {"name": "nkp-hangs"})).json()["id"]
    for _ in range(100):  # nkp runs, and waits for ever
        if "Installing kommander" in "".join(p.read_text() for p in (machine.home / "jobs").glob("*.log")):
            break
        time.sleep(0.1)
    assert rows(admin)[0]["busy"] and user.post(f"/api/admin/nkp-machines/{mid}/stop", json={"form": {}}).status_code in (403, 404)
    assert stop().status_code == 200, stop().text
    machine.wait()
    nkpfirst.tick()
    x = one(admin, i)
    assert x["st"] == "failed" and "Stopped, as asked" in json.dumps(x) and not rows(admin)[0]["busy"], x
    assert any("NKP job stopped on a machine" in a and "First cluster of NKP: nkp-hangs" in a for a in audit())


def test_the_machine_does_not_answer(admin, server, machine):  # noqa: F811
    add(admin, server)
    i = ask(admin, "first", **first(server)).json()["id"]
    machine.down = True
    nkpfirst.tick()
    assert one(admin, i)["st"] == "running"  # the job goes on there: nothing is called failed
    machine.down = False
    machine.wait()


# ---------- the images of a version, sent from the machine

@pytest.fixture
def https(tmp_path, monkeypatch):
    """The library, as the machine reaches it: HTTPS with a certificate of its own."""
    cert, key, _ = pki.self_signed("localhost")
    (tmp_path / "c.pem").write_text(cert)
    (tmp_path / "k.pem").write_text(key)
    served = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            data = served.get(self.path.rsplit("/", 1)[-1])
            self.send_response(200 if data else 404)
            self.send_header("Content-Length", str(len(data or b"")))
            self.end_headers()
            self.wfile.write(data or b"")

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(tmp_path / "c.pem", tmp_path / "k.pem")
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(libimages, "base", lambda: f"https://localhost:{srv.server_address[1]}")
    monkeypatch.setattr(registry, "ca_pem", lambda s: cert)
    yield served
    srv.shutdown()


def test_a_version_is_loaded_from_the_machine(admin, ready, machine, https, monkeypatch):  # noqa: F811
    from itfactory import library

    add(admin, ready)
    data = fakeimages.bundle()
    fid = keep(data, name="nkp-air-gapped-bundle_v2.19.0_again.tar.gz")
    real = library.link

    def link(c, x, hours=None, build=""):
        token, until = real(c, x, hours, build)
        https[token] = data
        return token, until
    monkeypatch.setattr(library, "link", link)
    monkeypatch.setattr(nkpcli, "PAUSE", 0.05)
    monkeypatch.setattr(nkpcli, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("nkp ran on the server of IT Factory")))
    registry.http.sent = machine.home / "programs" / "2.19.0" / "sent"
    ck = form(admin, "/api/library/images/check", file=fid, parts=["apps"], to="own").json()
    assert ck["ok"] and ck["lines"][-1]["t"] == "Sent from nkp-tools-01", ck
    assert form(admin, "/api/library/images/load", file=fid, parts=["apps"], to="own").status_code == 200
    v = admin.get("/api/library/images").json()["load"]
    assert v["st"] == "done" and [s["st"] for s in v["steps"]] == ["ok"] * 3 and v["all"] == 3, v
    sent = [json.loads(x) for x in registry.http.sent.read_text().splitlines()]
    assert len(sent) == 3 and {x[0] for x in sent} == {"https://it-factory.test:5443"} and all(x[1].startswith("load-") for x in sent)
    (r,) = rows(admin)
    assert not r["busy"] and r["ran"][0]["say"] == "3 images sent" and not list((machine.home / "jobs").glob("*/"))


# ---------- several machines

def test_one_job_at_a_time_and_which_machine(admin, ready, machine):  # noqa: F811
    a = add(admin, ready)
    with db.session() as s:
        assert nkpbox.pick(s, ready.pc).id == a and nkpbox.pick(s, "another-pc") is None and nkpbox.pick(s, ready.pc, "nope") is None
        m = nkpbox.take(s, a, "j1", "First cluster nkp-a")
        s.commit()
        with pytest.raises(Refused, match="nkp-tools-01 is busy: First cluster nkp-a"):
            nkpbox.take(s, a, "j2", "Another")
        assert nkpbox.pick(s, ready.pc, free_only=True) is None
        nkpbox.free(s, a, "j2")
        assert nkpbox.busy(m)
        nkpbox.free(s, a, "j1", "Made")
        s.commit()
        assert not nkpbox.busy(s.get(NkpMachine, a))


def test_look_again_clean_and_take_it_away(admin, ready, machine):  # noqa: F811
    i = add(admin, ready)
    assert form(admin, f"/api/admin/nkp-machines/{i}/look").status_code == 200 and rows(admin)[0]["seen"]
    assert form(admin, f"/api/admin/nkp-machines/{i}/drop", version="2.19.0").status_code == 200 and rows(admin)[0]["versions"] == []
    assert form(admin, f"/api/admin/nkp-machines/{i}/version", version="2.19.0").status_code == 200 and rows(admin)[0]["versions"] == ["2.19.0"]
    assert form(admin, f"/api/admin/nkp-machines/{i}/clean").status_code == 200 and any("NKP machine cleaned" in x for x in audit())
    machine.down = True
    assert form(admin, f"/api/admin/nkp-machines/{i}/look").status_code == 502
    nkpbox.refresh(i)
    assert rows(admin)[0]["st"] == "lost"
    machine.down = False
    assert form(admin, f"/api/admin/nkp-machines/{i}/leave").status_code == 200 and rows(admin) == [] and not machine.home.exists()
    assert any("NKP machine taken away" in x and "removed there" in x for x in audit())


@pytest.mark.skipif(os.geteuid() != 0 or not shutil.which("useradd"), reason="needs root and useradd")
def test_the_install_for_real(tmp_path):
    """box.py install on this machine itself: a user, its key good from one address only, the sudo rule for box.py alone."""
    home, user = tmp_path / "it-factory-nkp", "itf-nkp-trial"
    home.mkdir()
    shutil.copy(BOX, home / "box.py")
    _, pub = nkpbox._key()
    (home / "key.pub").write_text(pub + "\n")
    env = {"PATH": os.environ["PATH"], "NKP_BOX_HOME": str(home), "NKP_BOX_SUDOERS": str(tmp_path / "rule")}
    if not shutil.which("docker") and not shutil.which("podman"):
        (tmp_path / "bin").mkdir()
        (tmp_path / "bin" / "podman").write_text("#!/bin/sh\necho podman version 5.4.0\n")
        (tmp_path / "bin" / "podman").chmod(0o755)
        env["PATH"] = f"{tmp_path / 'bin'}:{env['PATH']}"
    try:
        r = subprocess.run([sys.executable, str(home / "box.py"), "install", user, "192.0.2.10,192.0.2.11"], capture_output=True, text=True, env=env, timeout=120)
        assert r.returncode == 0 and r.stdout.splitlines()[-1] == "ready", r.stdout + r.stderr
        keys = pathlib.Path(f"/home/{user}/.ssh/authorized_keys")
        assert keys.read_text() == f'from="192.0.2.10,192.0.2.11",restrict {pub} it-factory\n' and keys.stat().st_mode & 0o777 == 0o600 and keys.owner() == user
        assert (tmp_path / "rule").read_text().splitlines()[0] == f"{user} ALL=(root) NOPASSWD: {home}/box.py" and (tmp_path / "rule").stat().st_mode & 0o777 == 0o440
        bad_ = subprocess.run([sys.executable, str(home / "box.py"), "install", "root; id", "192.0.2.10"], capture_output=True, text=True, env=env, timeout=30)
        assert bad_.returncode == 1 and bad_.stderr.strip() == "This request is refused."
    finally:
        subprocess.run(["userdel", "-r", user], capture_output=True)  # noqa: S607
