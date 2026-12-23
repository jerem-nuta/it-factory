"""2.7b: the first cluster of NKP, from the server of IT Factory: the request to the updater, the script that root runs, what IT Factory does after."""

import importlib.util
import json
import os
import pathlib
import subprocess
import sys

import fakeimages
import pytest
from conftest import audit
from test_2_7b_images import form, keep, reg  # noqa: F401
from test_2_7b_nkp import IMG, ask, bad, lab, look, new, one  # noqa: F401

from itfactory import config, crypto, db, k8s, nkpfirst, nkpmake, registry
from itfactory.core import put_setting
from itfactory.tables import Account, AccountPassword, Element, IpAddress, SecSource

HERE = pathlib.Path(__file__).resolve().parent.parent


def module(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


DOCKER = r'''#!/usr/bin/env python3
import json, os, sys
a, log = sys.argv[1:], os.environ["FAKE"] + "/docker.log"
open(log, "a").write(json.dumps(a) + "\n")
left = os.environ["FAKE"] + "/small"
if a[0] == "ps":
    print("konvoy-capi-bootstrapper-control-plane konvoy-capi-bootstrapper\nmine kind-of-mine" if os.path.exists(left) else "mine kind-of-mine")
elif a[0] == "rm":
    os.path.exists(left) and os.remove(left)
elif a[:2] == ["info", "--format"]:
    print(os.environ["FAKE"])
elif a[:2] == ["network", "inspect"]:
    sys.exit(1)
'''


@pytest.fixture
def box(tmp_path, monkeypatch):
    """A server for the script: a pretended docker, its files, its list of what root allowed."""
    (tmp_path / "bin").mkdir()
    d = tmp_path / "bin" / "docker"
    d.write_text(DOCKER)
    d.chmod(0o755)
    (tmp_path / "meminfo").write_text("MemTotal: 16000000 kB\nMemAvailable: 12000000 kB\n")
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:{os.environ['PATH']}")
    for k, v in {"FAKE": str(tmp_path), "NKP_ALLOWED": str(tmp_path / "allowed"), "NKP_WORK": str(tmp_path / "it-factory-nkp"), "NKP_MEMINFO": str(tmp_path / "meminfo"), "RUN_FILE": str(tmp_path / "job.json"),
                 "RUN_OUT": str(tmp_path / "job.out")}.items():
        monkeypatch.setenv(k, v)
    f = tmp_path / "files"
    f.mkdir()
    (f / "nkp").write_text(fakeimages.PROGRAM)
    (f / "kubectl").write_text("k")
    (f / "bootstrap.tar").write_text("b")
    return tmp_path


def job(box, **more) -> dict:
    return {"version": "2.19.0", "files": str(box / "files"), "net": "172.30.0.0/16", "ca": "CA PEM", "mirror_ca": "MIRROR PEM", "ssh": "",
            "options": {"cluster-name": "nkp-mgmt", "endpoint": "https://pc-a.lab.example:9440", "control-plane-endpoint-ip": "192.0.2.100", "airgapped": "true", "registry-mirror-url": "https://it-factory.test:5443",
                        "registry-mirror-username": "registry-pull", "worker-replicas": "4"},
            "secret": {"pc_user": "svc", "pc_password": "pc-secret-pw", "mirror_password": "mirror-pw"}} | more


def run(box, j=None, *args):
    if j is not None:
        (box / "job.json").write_text(json.dumps(j))
    r = subprocess.run([sys.executable, str(HERE / "scripts" / "nkp_first.py"), *args], capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout + r.stderr


def allow(box, **other):
    s = {x: nkpfirst.sha(box / "files" / x) for x in ("nkp", "kubectl", "bootstrap.tar")} | other
    (box / "allowed").write_text(f"2.19.0 {s['nkp']} {s['kubectl']} {s['bootstrap.tar']}\n")


# ---------- the script that root runs

def test_the_script(box):
    allow(box)
    code, out = run(box, job(box))
    assert code == 0, out
    assert [x for x in out.splitlines() if x.startswith("STEP ")] == [f"STEP {i} {t}" for i, t in enumerate(module("nkp_first").STEPS, 1)]
    assert "pc-secret-pw" not in out and "mirror-pw" not in out and "Signed in with ••••••" in out
    got = json.loads((box / "job.out").read_text())
    assert got["name"] == "nkp-mgmt" and "192.0.2.100" in got["kubeconfig"] and (got["user"], got["password"], got["url"]) == ("boss_name", "dash-pw", "https://192.0.2.101/dkp/kommander/dashboard")
    assert (box / "job.out").stat().st_mode & 0o077 == 0 and not (box / "it-factory-nkp").exists()  # its files and the passwords are gone
    log = [json.loads(x) for x in (box / "docker.log").read_text().splitlines()]
    assert ["load", "-q", "-i", str(box / "it-factory-nkp" / "bootstrap.tar")] in log and any(x[:3] == ["network", "create", "kind"] and "172.30.0.0/16" in x for x in log)


def test_only_what_root_allowed_runs(box):
    assert "not allowed on this server yet" in run(box, job(box))[1]
    allow(box, nkp="0" * 64)
    code, out = run(box, job(box))
    assert code == 1 and "nkp is not the file that was allowed" in out and "docker load" not in out
    allow(box)
    (box / "files" / "nkp").unlink()
    (box / "files" / "nkp").symlink_to("/bin/true")
    assert run(box, job(box))[0] == 1  # a link is not followed


@pytest.mark.parametrize("opts", [{"cluster-name": "--evil"}, {"kubeconfig": "/etc/x"}, {"endpoint": "http://x"}, {"control-plane-endpoint-ip": "1.2.3.4 --insecure"}, {"worker-replicas": "-1"}, {"airgapped": "false"},
                                  {"control-plane-subnets": "-x"}, {"kind-cluster-image": "x"}])
def test_an_option_that_is_not_of_the_list_is_refused(box, opts):
    allow(box)
    j = job(box)
    j["options"] |= opts
    code, out = run(box, j)
    assert code == 1 and "is refused" in out and not (box / "docker.log").exists()


def test_a_failed_install_leaves_the_small_cluster_until_clean_up(box):
    allow(box)
    j = job(box)
    j["options"]["cluster-name"] = "nkp-broken"
    code, out = run(box, j)
    assert code == 1 and "nkp stopped: Error: machines did not become ready" in out and not (box / "job.out").exists()
    (box / "small").touch()
    assert "Clean up first" in run(box, job(box))[1]
    code, out = run(box, None, "clean")
    assert code == 0 and "Removed: konvoy-capi-bootstrapper-control-plane" in out
    log = [json.loads(x) for x in (box / "docker.log").read_text().splitlines()]
    assert [x for x in log if x[0] == "rm"] == [["rm", "-f", "-v", "konvoy-capi-bootstrapper-control-plane"]]  # nobody else's containers


def test_not_enough_memory(box):
    allow(box)
    (box / "meminfo").write_text("MemAvailable: 4000000 kB\n")
    assert "3.8 GB of memory are free, and 8 are needed" in run(box, job(box))[1]


# ---------- the updater

def test_the_updater_runs_only_its_list(box, monkeypatch):
    u = module("updater")
    for d in ("requests", "status", "inbox", "logs"):
        (box / "u" / d).mkdir(parents=True)
    (box / "sec").mkdir()
    monkeypatch.setattr(u, "U", str(box / "u"))
    monkeypatch.setattr(u, "SECRETS", str(box / "sec"))
    monkeypatch.setattr(u, "APP", str(HERE))
    monkeypatch.setattr(u, "fresh", lambda: None)
    monkeypatch.setattr(u, "hello", lambda: None)
    monkeypatch.setattr(sys, "argv", ["updater"])
    allow(box)
    req = lambda i, **k: (box / "u" / "requests" / f"{i}.json").write_text(json.dumps({"id": i, "by": "alice", **k}))
    a, b, c = "a" * 16, "b" * 16, "c" * 16
    (box / "sec" / f"{a}.json").write_text(json.dumps(job(box)))
    req(a, action="run", op="nkp-first")
    req(b, action="run", op="rm -rf")
    req(c, action="run", op="nkp-first")
    u.main()
    st = json.loads((box / "u" / "status" / f"{a}.json").read_text())
    assert st["state"] == "done" and [s["state"] for s in st["steps"]] == ["done"] * 6 and "pw" not in json.dumps(st)
    assert not (box / "sec" / f"{a}.json").exists() and (box / "sec" / f"{a}.out").exists()
    assert not (box / "u" / "status" / f"{b}.json").exists()
    assert json.loads((box / "u" / "status" / f"{c}.json").read_text())["error"] == "The request is not there any more: ask again."


# ---------- IT Factory

@pytest.fixture
def server(admin, lab, reg, tmp_path, monkeypatch):  # noqa: F811
    """This server has its updater, and the bundle of 2.19 was loaded."""
    form(admin, "/api/library/images/load", file=keep(fakeimages.bundle()), to="own", parts=["apps"])
    u, sec = tmp_path / "upd", tmp_path / "sec"
    for d in ("inbox", "requests", "status"):
        (u / d).mkdir(parents=True)
    sec.mkdir()
    monkeypatch.setattr(config, "UPDATES_DIR", str(u))
    monkeypatch.setattr(config, "SECRETS_DIR", str(sec))
    want = [nkpfirst.sha(p) for p in nkpfirst.files("2.19.0").values()]
    lab.hello = {"updater": "4", "app": "/opt/it-factory", "runs": ["hub-login", "look", "nkp-clean", "nkp-first"], "server": {"mem": 10 * 1024**3, "disk": 64 * 10**9, "nets": ["172.17.0.0/16", "172.30.4.0/24"], "library": "/srv/lib", "nkp": []}}
    (u / "updater.json").write_text(json.dumps(lab.hello))
    lab.u, lab.sec, lab.want, lab.kube = u, sec, want, []

    def call(k, method, path, body=None):
        lab.kube.append((method, path, k["token"]))
        if method == "GET":
            return 200, {"data": {"token": __import__("base64").b64encode(b"new-writer" if "write" in path else b"new-reader").decode()}}
        return 201, {}
    monkeypatch.setattr(nkpfirst, "call", call)
    monkeypatch.setattr(nkpfirst, "PAUSE", 0)
    return lab


def first(lab, **more):  # noqa: F811
    f = new(lab, name="nkp-one", version="2.19.0", host="nkp.lab.example", **more)
    f.pop("boss")
    f.pop("ws")
    return f


def allowed(lab):  # noqa: F811
    lab.hello["server"]["nkp"] = [["2.19.0", *lab.want]]
    (lab.u / "updater.json").write_text(json.dumps(lab.hello))


def test_the_page_gives_the_line_to_paste(admin, server):
    v = look(admin, "first", **first(server)).json()
    assert list(bad(v)) == ["Program nkp 2.19.0"] and v["allow"] == f"cd /opt/it-factory && sudo bash scripts/nkp-allow.sh 2.19.0 {' '.join(server.want)}"
    allowed(server)
    v = look(admin, "first", **first(server)).json()
    said = {x["t"]: x["more"] for x in v["lines"]}
    assert v["ok"], v["lines"]
    assert said["Its network"].startswith("The small cluster uses 172.29.0.0/16") and v["cmd"].endswith("--self-managed") and "pc-secret-pw" not in json.dumps(v) and len(v["steps"]) == 7


def test_the_first_cluster(admin, server, monkeypatch):
    allowed(server)
    i = ask(admin, "first", **first(server)).json()["id"]
    (req,) = (server.u / "requests").iterdir()
    r = json.loads(req.read_text())
    assert (r["action"], r["op"]) == ("run", "nkp-first") and "pw" not in req.read_text()
    jobf = server.sec / f"{r['id']}.json"
    j = json.loads(jobf.read_text())
    assert jobf.stat().st_mode & 0o077 == 0 and j["secret"]["pc_password"] == "pc-secret-pw" and j["files"] == "/srv/lib/.nkp/2.19.0" and j["net"] == "172.29.0.0/16" and "BEGIN CERTIFICATE" in j["mirror_ca"]
    m = module("nkp_first")
    assert m.options(j) and j["options"]["registry-mirror-url"] == "https://it-factory.test:5443" and "timeout" in j["options"]  # the script takes every option IT Factory sends
    st = {"id": r["id"], "action": "run", "state": "running", "lines": ["one"], "steps": [{"label": x, "state": s} for x, s in zip(m.STEPS, ["done", "run", "", "", "", ""], strict=True)]}
    (server.u / "status" / f"{r['id']}.json").write_text(json.dumps(st))
    nkpfirst.tick()
    x = one(admin, i)
    assert [s["st"] for s in x["steps"]] == ["ok", "run", "", "", "", "", ""] and x["lines"] == ["one"]
    st |= {"state": "done", "steps": [{"label": x, "state": "done"} for x in m.STEPS]}
    (server.u / "status" / f"{r['id']}.json").write_text(json.dumps(st))
    out = server.sec / f"{r['id']}.out"
    out.write_text(json.dumps({"name": "nkp-one", "kubeconfig": "clusters: [{cluster: {server: 'https://192.0.2.180:6443'}}]\nusers: [{user: {token: adm}}]\n", "user": "boss", "password": "dash-pw", "url": "https://192.0.2.181/dkp"}))
    monkeypatch.setattr(k8s, "read", lambda s, src: [])
    nkpfirst.tick()
    x = one(admin, i)
    assert x["st"] == "done" and x["made"]["todo"][0] == "In the DNS: nkp.lab.example to 192.0.2.181" and not out.exists() and "dash-pw" not in json.dumps(x)
    with db.session() as s:
        src = s.query(SecSource).filter_by(name="nkp-one").one()
        tok = lambda a: crypto.box().unseal(s.get(AccountPassword, (a, "")).secret, f"account password:{a}:")
        assert (tok(src.meta["account"]), tok(src.meta["writer"])) == ("new-reader", "new-writer")
        accs = {a.label: a.restricted for a in s.query(Account)}
        assert accs["kubernetes-admin · Kubernetes nkp-one"] and accs["boss · NKP dashboard nkp-one"]
        assert s.query(Element).filter_by(name="nkp-one").one().kind == "Kubernetes" and s.query(IpAddress).count() == 6
    assert {t for _m, _p, t in server.kube} == {"adm"}
    book = admin.get(f"/api/kubernetes/changes/{i}/runbook").text
    assert book.startswith("# nkp-one: the first cluster of NKP") and "--self-managed" in book and "pc-secret-pw" not in book and "In the DNS" in book


def test_an_install_that_fails(admin, server):
    allowed(server)
    i = ask(admin, "first", **first(server)).json()["id"]
    (req,) = (server.u / "requests").iterdir()
    r = json.loads(req.read_text())
    req.unlink()
    (server.u / "status" / f"{r['id']}.json").write_text(json.dumps({"id": r["id"], "state": "failed", "error": "nkp stopped: no address", "lines": [], "steps": [{"label": "a", "state": "done"}, {"label": "b", "state": "failed"}]}))
    nkpfirst.tick()
    x = one(admin, i)
    assert x["st"] == "failed" and x["steps"][1]["st"] == "bad" and x["steps"][1]["say"] == "nkp stopped: no address" and x["clean"]
    assert admin.post(f"/api/kubernetes/changes/{i}/clean", json={}).status_code == 200
    (req,) = (server.u / "requests").iterdir()
    assert json.loads(req.read_text())["op"] == "nkp-clean" and not one(admin, i)["clean"]
    assert any("Kubernetes install cleaned up" in a for a in audit())


def test_this_server_signs_in_to_docker_hub(admin, server, monkeypatch):
    import httpx
    monkeypatch.setattr(registry, "hub_call", lambda h, url, auth: httpx.Response(200))
    assert form(admin, "/api/admin/library/registry/hub", "put", user="lab-reader", token="tok", server=True).json()["why"] == ""
    (req,) = (server.u / "requests").iterdir()
    r = json.loads(req.read_text())
    assert r["op"] == "hub-login" and "tok" not in req.read_text() and (server.sec / f"{r['id']}.json").read_text() == "lab-reader\ntok\n"


def test_only_an_admin(admin, server, carol):
    with db.session() as s:
        put_setting(s, nkpmake.KEY, {"rows": {}, "approve": {}})
        s.commit()
    assert look(carol, "first", **first(server)).status_code == 403 and IMG
