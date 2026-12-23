"""2.7b: the container registry inside IT Factory: its files, its accounts, the images of an NKP version, Docker Hub, who may do what."""

import hashlib
import json
import pathlib

import bcrypt
import fakeimages
import httpx
import pytest
from conftest import DIR, audit
from cryptography import x509

from itfactory import config, db, library, menus, nkpcli, pki, registry, web
from itfactory.core import get_setting, put_setting, secret_setting
from itfactory.net import Refused
from itfactory.routes.settings import put_tls
from itfactory.tables import Account, AccountPassword, LibraryFile, SecSource, new_id


@pytest.fixture
def reg(admin, monkeypatch, tmp_path):
    """The registry is on, and played in memory."""
    conf, images, lib = tmp_path / "conf", tmp_path / "registry", tmp_path / "library"
    for d in (conf, images, lib):
        d.mkdir()
    (conf / "on").touch()
    monkeypatch.setattr(config, "REGISTRY_CONF", str(conf))
    monkeypatch.setattr(config, "REGISTRY_DIR", str(images))
    monkeypatch.setattr(config, "LIBRARY_DIR", str(lib))
    monkeypatch.setattr(registry, "WAIT", 0)
    monkeypatch.setattr(nkpcli, "INLINE", True)
    fake = fakeimages.Images(lib / ".nkp" / "2.19.0" / "sent")
    monkeypatch.setattr(registry, "http", fake)
    with db.session() as s:
        put_tls(s, *pki.self_signed("it-factory.test"), False)
        s.flush()
        registry.write(s)
        s.commit()
    fake.conf, fake.lib = conf, lib
    return fake


def keep(data: bytes, name="nkp-air-gapped-bundle_v2.19.0_linux_amd64.tar.gz", kind="Bundle", version="2.19.0") -> str:
    """A file that the library kept."""
    from itfactory import tasks
    with db.session() as s:
        x = LibraryFile(id=new_id(), product="nkp", version=version, kind=kind, platform="", name=name, size=len(data), sha=hashlib.sha256(data).hexdigest(), state="kept", server=tasks.me(), way="upload", by="alice", meta={})
        s.add(x)
        s.flush()
        library.path(x).write_bytes(data)
        s.commit()
        return x.id


def form(b, path, method="post", **f):
    return getattr(b, method)(path, json={"form": f})


def conf(reg) -> dict:
    return json.loads((reg.conf / "config.json").read_text())


# ---------- its files

def test_the_files_of_the_registry(admin, reg):
    assert {p.name for p in reg.conf.iterdir()} == {"on", "cert.pem", "key.pem", "htpasswd", "hub.json", "config.json"}
    assert all(p.stat().st_mode & 0o077 == 0 for p in reg.conf.iterdir() if p.name != "on")
    hashes = dict(x.split(":", 1) for x in (reg.conf / "htpasswd").read_text().splitlines())
    with db.session() as s:
        keys = json.loads(secret_setting(s, "registry"))
        assert set(hashes) == {"registry-pull", "registry-push"} == set(keys) and all(bcrypt.checkpw(keys[u].encode(), h.encode()) for u, h in hashes.items())
        assert keys["registry-pull"] not in json.dumps(get_setting(s, "registry"))  # sealed, never in the setting
        assert not registry.write(s)  # nothing changed: nothing is written again
    c = conf(reg)
    assert "extensions" not in c  # Docker Hub is not asked until somebody says so
    (rule,) = c["http"]["accessControl"]["repositories"].values()
    assert rule == {"policies": [{"users": ["registry-push"], "actions": ["read", "create", "update", "delete"]}, {"users": ["registry-pull"], "actions": ["read"]}], "defaultPolicy": []}


def test_a_renewed_certificate_reaches_the_registry(admin, reg):
    was = (reg.conf / "cert.pem").read_text()
    with db.session() as s:
        put_tls(s, *pki.self_signed("it-factory.test"), False)
        s.commit()
    registry.tick()
    assert (reg.conf / "cert.pem").read_text() != was


def test_during_a_load_the_minute_leaves_its_account(admin, reg):
    with registry.once() as (user, pw):
        registry.tick()
        assert user in (reg.conf / "htpasswd").read_text() and user in json.dumps(conf(reg))
    assert user not in (reg.conf / "htpasswd").read_text() and user not in json.dumps(conf(reg))


def test_the_ca_that_a_node_needs(admin, reg):
    with db.session() as s:
        got = x509.load_pem_x509_certificates(registry.ca_pem(s).encode())
        assert len(got) == 1 and got[0].subject == got[0].issuer
        put_setting(s, "tls", {"cert": LEAF, "own": True}, secret="k")
        with pytest.raises(Refused, match="publish it in Certificates"):
            registry.ca_pem(s)


def _leaf() -> str:
    """A certificate signed by a CA that nobody published."""
    import datetime as dt

    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    k = ec.generate_private_key(ec.SECP256R1())
    name = lambda n: x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, n)])
    t = dt.datetime.now(dt.UTC)
    return pki.pem(x509.CertificateBuilder().subject_name(name("a")).issuer_name(name("some CA")).public_key(k.public_key()).serial_number(1).not_valid_before(t).not_valid_after(t + dt.timedelta(days=9)).sign(k, hashes.SHA256()))


LEAF = _leaf()


# ---------- an NKP version

def test_the_library_and_the_registry_on_one_disk_are_counted_together(admin, reg, monkeypatch):
    i = keep(fakeimages.bundle())
    room = lambda: [(x["t"], x["lv"]) for x in admin.post("/api/library/images/check", json={"form": {"file": i, "to": "own", "parts": []}}).json()["lines"] if x["t"].startswith("Room")]
    monkeypatch.setattr(registry, "same_disk", lambda: False)
    assert room() == [("Room on the disk of the library", "ok"), ("Room on the disk of the registry", "ok")]
    monkeypatch.setattr(registry, "same_disk", lambda: True)
    assert room() == [("Room on the disk of the library and the registry", "ok")]


def test_an_nkp_version_is_loaded_and_read_again(admin, reg):
    i = keep(fakeimages.bundle())
    v = admin.get("/api/library/images").json()
    assert v["on"] and v["address"] == "it-factory.test:5443" and v["versions"] == [] and [x["id"] for x in v["bundles"]] == [i] and v["may"]["boss"]
    ck = form(admin, "/api/library/images/check", file=i, parts=["apps"], to="own").json()
    assert ck["ok"] and ck["parts"] == ["platform", "apps"] and [x["lv"] for x in ck["lines"]] == ["ok"] * 3
    assert form(admin, "/api/library/images/load", file=i, parts=["apps"], to="own", gone=True).status_code == 200
    v = admin.get("/api/library/images").json()
    assert v["load"]["st"] == "done", v["load"]
    assert [(x["st"], x["say"]) for x in v["load"]["steps"]] == [("ok", "2 parts, 3 images"), ("ok", "3 images sent, or there already"), ("ok", "3 images, all there")]
    (x,) = v["versions"]
    assert (x["v"], x["n"], x["ok"], x["parts"], x["used"], x["name"] if "name" in x else x["by"]) == ("2.19.0", 3, True, ["platform", "apps"], [], "Alice Admin")
    assert v["images"] == []  # those of NKP are not listed one by one
    home = reg.lib / ".nkp" / "2.19.0"
    assert {p.name for p in home.iterdir()} == {"nkp", "kubectl", "bootstrap.tar", "sent"} and (home / "bootstrap.tar").read_bytes() == b"bootstrap" and b"FLAGS" in (home / "nkp").read_bytes()
    assert not list((reg.lib / ".nkp").glob("load-*")) and v["bundles"] == []  # the parts and the bundle are gone, the program stays
    user = json.loads((home / "sent").read_text().splitlines()[0])[1]
    assert user.startswith("load-") and user not in (reg.conf / "htpasswd").read_text()  # one account for one load
    a = " ".join(audit())
    assert "NKP images loading" in a and "3 images in The registry of IT Factory, each read again" in a


def test_an_image_that_is_missing_makes_it_not_complete(admin, reg):
    reg.lose = {"library/pause:3.10"}
    i = keep(fakeimages.bundle())
    form(admin, "/api/library/images/load", file=i, parts=[], to="own", gone=True)
    v = admin.get("/api/library/images").json()
    assert v["load"]["st"] == "failed" and "library/pause:3.10" in v["load"]["why"] and v["versions"][0]["ok"] is False and v["bundles"]  # the bundle stays


def test_a_password_never_shows(admin, reg):
    i = keep(fakeimages.bundle(platform=("mesosphere/ok:1", "mesosphere/stops-here:1")))
    form(admin, "/api/library/images/load", file=i, parts=[], to="own")
    st = admin.get("/api/library/images").json()["load"]
    assert st["st"] == "failed" and "refused mesosphere/stops-here:1 with ••••••" in st["why"] and st["steps"][1]["st"] == "bad" and st["n"] == 1


def test_what_stops_a_load(admin, reg):
    assert form(admin, "/api/library/images/check", file="nothing").status_code == 400
    old = keep(fakeimages.bundle("2.18.0"), version="2.18.0")
    ck = form(admin, "/api/library/images/check", file=old).json()
    assert not ck["ok"] and ck["lines"][0]["more"] == "IT Factory writes with 2.19 and later"
    assert form(admin, "/api/library/images/load", file=old).status_code == 409
    reg.read_only = True
    ck = form(admin, "/api/library/images/check", file=keep(fakeimages.bundle())).json()
    assert [x["more"] for x in ck["lines"] if x["lv"] == "bad"] == ["It does not take an image from this account."]
    (reg.conf / "on").unlink()
    assert "The registry is off" in json.dumps(form(admin, "/api/library/images/check", file=keep(fakeimages.bundle(apps=("a/b:1",)))).json())


def test_a_bundle_that_is_not_one(admin, reg):
    i = keep(b"not a tar at all")
    form(admin, "/api/library/images/load", file=i)
    assert "could not be opened whole" in admin.get("/api/library/images").json()["load"]["why"]
    i = keep(fakeimages.tar({"nkp-v2.19.0/nkp": b"x"}, gz=True))
    form(admin, "/api/library/images/load", file=i)
    assert admin.get("/api/library/images").json()["load"]["why"] == "The bundle does not hold: Platform."


def test_an_option_this_version_has_not_is_said_before_anything_runs(admin, reg):
    keep(fakeimages.PROGRAM.replace("to-registry-ca-cert-file ", "").encode(), name="x.tar.gz", kind="Program")
    data = fakeimages.tar({"nkp": fakeimages.PROGRAM.replace("to-registry-ca-cert-file ", "").encode()}, gz=True)
    keep(data, name="nkp_v2.19.1_linux_amd64.tar.gz", kind="Program", version="2.19.1")
    with db.session() as s:
        prog = nkpcli.program(s, "2.19.1")
    with pytest.raises(Refused, match=r"no option --to-registry-ca-cert-file for push bundle. Nothing was run"):
        nkpcli.line(prog, ("push", "bundle"), [("to-registry-ca-cert-file", "x")])
    assert nkpcli.line(prog, ("push", "bundle"), [("bundle", "x"), ("no-such", "y", False)])[1:] == ["push", "bundle", "--bundle=x"]
    with pytest.raises(Refused, match="no command nkp delete all"):
        nkpcli.options(prog, "delete", "all")


def test_the_program_runs_with_nothing_of_it_factory(reg, monkeypatch):
    monkeypatch.setenv("ITFACTORY_SECRET_THING", "x")
    code, out = nkpcli.run(["/usr/bin/env"], {"NUTANIX_USER": "u"})
    assert code == 0 and {x.split("=")[0] for x in out.splitlines()} == {"PATH", "HOME", "TMPDIR", "LANG", "NO_COLOR", "NUTANIX_USER"}
    with pytest.raises(Refused, match="did not end within 1 minute"):
        nkpcli.run(["/bin/sleep", "20"], timeout=1)
    with pytest.raises(Refused, match="not a version"):
        nkpcli.folder("../../etc")


# ---------- the other images

def test_docker_hub(admin, reg, monkeypatch):
    seen = []
    monkeypatch.setattr(registry, "hub_call", lambda h, url, auth: seen.append((url, auth)) or httpx.Response(200 if auth[1] == "good" else 401))
    hub = "/api/admin/library/registry/hub"
    assert form(admin, "/api/library/images/copy", image="nginx:1.29").status_code == 409  # no account yet
    r = form(admin, hub, "put", user="lab-reader", token="bad", registry=True)
    assert r.status_code == 400 and "refused" in r.json()["error"] and not admin.get("/api/admin/library/registry").json()["hub"]["user"]
    assert form(admin, hub, "put", user="lab-reader", token="good", registry=True, clusters=True).json() == {"ok": True, "why": ""}
    assert seen[-1][0].startswith("https://auth.docker.io/token?") and json.loads((reg.conf / "hub.json").read_text()) == {"registry-1.docker.io": {"username": "lab-reader", "password": "good"}}
    sync = conf(reg)["extensions"]["sync"]["registries"][0]
    assert sync["urls"] == ["https://registry-1.docker.io"] and sync["onDemand"] and sync["content"] == [{"prefix": "library/**"}, {"prefix": "mesosphere/**"}, {"prefix": "nutanix/**"}]
    v = admin.get("/api/admin/library/registry").json()
    assert v["hub"]["ok"] and "good" not in json.dumps(v)  # the token never comes back
    assert form(admin, "/api/library/images/copy", image="nginx:1.29").json()["image"] == "library/nginx:1.29"
    (x,) = admin.get("/api/library/images").json()["images"]
    assert (x["name"], x["tags"], x["size"], x["from"], x["used"], x["del"]) == ("library/nginx", ["1.29"], 5_001_000, "Docker Hub", [], True)
    assert form(admin, "/api/library/images/copy", image="library/nothing:1").status_code == 502
    assert form(admin, "/api/library/images/copy", image="somebody/tool:1").status_code == 409  # not a folder of the list
    assert form(admin, hub, "put", user="lab-reader", registry=False).status_code == 200  # the token is kept
    assert "extensions" not in conf(reg) and json.loads((reg.conf / "hub.json").read_text()) == {}
    assert form(admin, hub, "put", user="").status_code == 200 and "hub" not in json.loads(_secret())


def _secret() -> str:
    with db.session() as s:
        return secret_setting(s, "registry")


def give(s_groups: list[dict]):
    with db.session() as s:
        put_setting(s, menus.KEY, {"groups": {f"{DIR}|users": {"library": "sees"}, f"{DIR}|network": {"library": "sees"}}, "asks": []})
        s.commit()


def test_who_may_do_what(admin, user, carol, reg):
    give([])
    assert user.get("/api/library/images").status_code == 403  # the menu alone does not show the images
    rows = [{"group": "Network", "folder": "shop", "del": True}, {"group": "Users", "folder": ""}]
    assert form(admin, "/api/admin/library/registry/rbac", "put", rows=rows).status_code == 200
    c = conf(reg)["http"]["accessControl"]["repositories"]
    assert [p["users"] for p in c["shop/**"]["policies"]] == [["registry-push", "team-shop"], ["registry-pull"]] and c["**"]["policies"][1]["users"] == ["registry-pull", "team-shop"]
    reg.have |= {"shop/web:4.7.0": 1, "shop/web:4.6.2": 1, "other/x:1": 1}
    v = user.get("/api/library/images").json()
    assert v["may"] == {"see": True, "load": False, "copy": False, "folders": [], "del": [], "boss": False} and v["teams"] == [] and v["load"] == {} and v["bundles"] == []
    v = carol.get("/api/library/images").json()
    assert v["teams"] == [{"folder": "shop", "user": "team-shop"}] and {x["name"]: (x["del"], x["from"]) for x in v["images"]} == {"other/x": (False, "Uploaded"), "shop/web": (True, "Uploaded by Network")}
    assert form(user, "/api/library/images/account", folder="shop").status_code == 403
    got = form(carol, "/api/library/images/account", folder="shop").json()
    assert got["user"] == "team-shop" and got["value"] == json.loads(_secret())["team-shop"] and any("Registry password shown" in x for x in audit())
    assert form(carol, "/api/library/images/delete", name="other/x", tag="1").status_code == 403
    assert form(carol, "/api/library/images/delete", name="shop/web", tag="4.6.2").status_code == 200 and "shop/web:4.6.2" in reg.gone
    for path in ("check", "load", "stop", "copy"):
        assert form(carol, f"/api/library/images/{path}").status_code == 403
    assert user.get("/api/admin/library/registry").status_code == 403
    # Docker Hub is never asked for the folder of a team
    assert form(admin, "/api/admin/library/registry/rbac", "put", rows=[{"group": "Network", "folder": "library"}]).status_code == 409
    assert form(admin, "/api/admin/library/registry/rbac", "put", rows=[{"group": "Network", "folder": "../x"}]).status_code == 400
    form(admin, "/api/admin/library/registry/rbac", "put", rows=[])
    assert "team-shop" not in (reg.conf / "htpasswd").read_text() and "team-shop" not in json.loads(_secret())


def used_by_a_cluster(image="", mirror="", nkp="2.19.0"):
    """nkp-prod, read by Security, runs this image and takes its images here."""
    from itfactory import k8sinv
    with db.session() as s:
        src = SecSource(id=new_id(), kind="k8s", ref="", name="nkp-prod", meta={"url": "https://x:6443"})
        s.add(src)
        s.flush()
        put_setting(s, k8sinv.key(src.id), {"pods": [{"image": image}], "nkp": {"clusters": [{"name": "nkp-prod", "nkp": nkp, "mirror": mirror}]}})
        s.commit()


def test_what_a_cluster_uses_is_never_deleted(admin, reg):
    form(admin, "/api/library/images/load", file=keep(fakeimages.bundle()), to="own")
    reg.have |= {"library/nginx:1.29": 1, "library/redis:8.2": 1}
    used_by_a_cluster("nginx:1.29", "https://it-factory.test:5443")
    v = admin.get("/api/library/images").json()
    assert v["used"] == ["nkp-prod"] and v["versions"][0]["used"] == ["nkp-prod"] and {x["name"]: x["used"] for x in v["images"]} == {"library/nginx": ["nkp-prod"], "library/redis": []}
    r = form(admin, "/api/library/images/delete", name="library/nginx", tag="1.29")
    assert r.status_code == 409 and "used by nkp-prod" in r.json()["error"]
    assert form(admin, "/api/library/images/delete", name="library/redis", tag="8.2").status_code == 200
    r = form(admin, "/api/library/images/delete", version="2.19.0")
    assert r.status_code == 409 and "used by nkp-prod" in r.json()["error"]
    assert form(admin, "/api/library/images/delete", name="mesosphere/konvoy", tag="v1").status_code == 409  # it belongs to an NKP version
    r = form(admin, "/api/admin/library/registry/password", name="registry-pull")
    assert r.status_code == 409 and "nkp-prod" in r.json()["error"]
    was = json.loads(_secret())["registry-pull"]
    assert form(admin, "/api/admin/library/registry/password", name="registry-pull", sure=True).status_code == 200 and json.loads(_secret())["registry-pull"] != was


def test_deleting_a_version_keeps_what_another_one_needs(admin, reg):
    form(admin, "/api/library/images/load", file=keep(fakeimages.bundle()), to="own")
    with db.session() as s:
        registry.keep_version(s, "own", "2.19.1", {"images": {"platform": ["library/pause:3.10"]}, "size": 1, "at": "2026-12-23T10:00+00:00", "by": "a", "name": "A", "ok": True})
        s.commit()
    assert form(admin, "/api/library/images/delete", version="2.19.0").status_code == 200
    assert reg.gone >= {"mesosphere/konvoy:v1"} and "library/pause:3.10" not in reg.gone
    assert [x["v"] for x in admin.get("/api/library/images").json()["versions"]] == ["2.19.1"]


def test_another_registry(admin, reg, monkeypatch):
    monkeypatch.setattr(web, "check_target", lambda url: None)
    ids = {}
    with db.session() as s:
        from itfactory import crypto
        for n in ("nkp-push", "nkp-pull"):
            a = Account(id=new_id(), name=n, pw_mode="one")
            s.add(a)
            s.flush()
            s.add(AccountPassword(account_id=a.id, env="", secret=crypto.box().seal("pw", f"account password:{a.id}:")))
            ids[n] = a.id
        s.commit()
    put = lambda **f: form(admin, "/api/admin/library/registry/other", "put", **({"name": "Harbor", "host": "registry-01.lab.example", "project": "nkp", "push": ids["nkp-push"], "pull": ids["nkp-pull"]} | f))
    assert put(host="http://x y").status_code == 400 and put(push="no").status_code == 400
    assert "does not take an image" in put(push=ids["nkp-pull"]).json()["error"]
    i = put().json()["id"]
    assert form(admin, "/api/library/images/load", file=keep(fakeimages.bundle()), to=i).status_code == 200
    v = admin.get("/api/library/images").json()
    assert v["load"]["st"] == "done" and v["versions"][0]["where"] == "Harbor" and "nkp/mesosphere/konvoy:v1" in reg.all()
    assert put(id=i, gone=True).status_code == 200 and admin.get("/api/library/images").json()["versions"] == []


def test_a_registry_that_gives_tokens_stays_on_its_own_host(reg, monkeypatch):
    def http(r, method, url, headers, auth, **kw):
        if "Authorization" in headers:
            return httpx.Response(200)
        if "/token" in url:
            return httpx.Response(200, json={"token": "t"})
        return httpx.Response(401, headers={"www-authenticate": f'Bearer realm="https://{to}/token",service="s"'})
    monkeypatch.setattr(registry, "http", http)
    r, to = registry.Registry("https://harbor.lab.example", "u", "p", ""), "harbor.lab.example"
    assert r.has("a", "1")
    to = "elsewhere.example"
    with pytest.raises(Refused, match="another server for its sign-in"):
        r.has("a", "1")


def test_it_works(admin, reg):
    assert admin.post("/api/admin/library/registry/test").json() == {"ok": True, "why": ""} and admin.get("/api/admin/library/registry").json()["works"]["ok"]
    reg.read_only = True
    assert not admin.post("/api/admin/library/registry/test").json()["ok"]


def test_the_scripts(reg):
    here = pathlib.Path(__file__).resolve().parent.parent
    y = (here / "docker-compose.yml").read_text()
    assert "profiles: [registry]" in y and "/registry:ro,z" in y
    import importlib.util
    spec = importlib.util.spec_from_file_location("updater", here / "scripts" / "updater.py")
    u = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(u)
    assert u.ADDONS[("registry", "on")] == ["bash", "scripts/setup-registry.sh"] and set(u.RUN) == {"look", "nkp-first", "nkp-clean", "hub-login", "hub-logout"}


def test_a_task_counts_the_bytes_of_a_dvd(admin):
    """Jerem, 23 December 2026, 19:59: "DataError" for the DVD of Oracle Linux 10.3, more than 2.1 GB."""
    from itfactory import tasks
    from itfactory.tables import Task
    with db.session() as s:
        t = tasks.begin(s, "library", "x", "Fetch Oracle Linux 10.3", by="alice")
        s.commit()
    tasks.Work(t).count(12_000_000_000, 13_000_000_000, force=True)
    with db.session() as s:
        x = s.get(Task, t)
        assert (x.done, x.total) == (12_000_000_000, 13_000_000_000)
