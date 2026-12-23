"""2.6g: the Software library: uploads by parts, SHA-256, rights by product, links, project sites, images of Prism Central."""

import hashlib
import io
import pathlib

import fakepc
import httpx
import pytest
from conftest import _as, audit, sql
from fakepc import P1
from itfactory import config, db, itops, libfetch, libimages, library
from itfactory.tables import LibraryFile

PART = 1000


@pytest.fixture(autouse=True)
def folder(monkeypatch):
    """An empty folder of the library, small parts, and every task in its request."""
    f = pathlib.Path(config.LIBRARY_DIR)
    f.mkdir(exist_ok=True)
    for x in f.iterdir():
        x.chmod(0o600)
        x.unlink()
    monkeypatch.setattr(library, "PART", PART)
    for m in (library, libfetch, libimages):
        monkeypatch.setattr(m, "INLINE", True)
    return f


def give(admin, level, group="Users"):
    """The level of the menu for a group."""
    key = next(g["key"] for g in admin.state()["menus"]["groups"] if g["name"] == group)
    r = admin.put("/api/menus", json={"lines": {key: {"library": level}}})
    assert r.status_code == 200, r.text


def send(b, data, name="p36866578_190000_Linux-x86-64.zip", sha="", ok=200, **more):
    """An upload, whole."""
    form = {"product": "oracle", "version": "19c", "name": name, "size": len(data), "sha": sha or hashlib.sha256(data).hexdigest(), "kind": "Release update"} | more
    r = b.post("/api/library/files", json={"form": form})
    if r.status_code != 200:
        assert r.status_code == ok, r.text
        return r
    fid = r.json()["id"]
    for i in range(r.json()["parts"]):
        if i not in r.json()["have"]:
            p = b.post(f"/api/library/files/{fid}/parts/{i}", files={"part": ("part", io.BytesIO(data[i * PART:(i + 1) * PART]))})
            assert p.status_code == 200, p.text
    r = b.post(f"/api/library/files/{fid}/done")
    assert r.status_code == ok, r.text
    return r


def files(b):
    return b.get("/api/library").json()["files"]


def test_the_name_of_a_file_says_what_it_is():
    for name, product, version, kind in (("p36866578_190000_Linux-x86-64.zip", "oracle", "19c", "Release update"), ("LINUX.X64_193000_db_home.zip", "oracle", "19c", "Installer"),
                                         ("SQLServer2022-KB5041321-x64.exe", "sqlserver", "2022", "Cumulative update"), ("Nutanix-VirtIO-1.2.4.iso", "virtio", "1.2.4", "ISO"),
                                         ("en-us_windows_server_2025_x64_dvd.iso", "windows", "2025", "ISO"), ("postgresql-18.6.tar.bz2", "postgresql", "18.6", "Source"),
                                         ("etcd-v3.6.14-linux-amd64.tar.gz", "etcd", "3.6.14", "Release file"), ("haproxy-3.4.6.tar.gz", "haproxy", "3.4.6", "Source"), ("mongodb-linux-x86_64-rhel93-8.0.34.tgz", "mongodb", "8.0.34", "Program"), ("OL10U1_x86_64-kvm-b291.qcow2", "oraclelinux", "10.1", "Disk image"),
                                         ("Rocky-9.7-x86_64-dvd.iso", "rocky", "9.7", "ISO"), ("OracleLinux-R9-U7-x86_64-dvd.iso", "oraclelinux", "9.7", "ISO"),
                                         ("ubuntu-24.04.5-live-server-amd64.iso", "ubuntu", "24.04.5", "ISO"), ("rocky97-build-v3.qcow2", "golden", "", "Disk image"), ("notes.txt", "other", "", "File")):
        g = library.guess(name)
        assert (g["product"], g["version"], g["kind"]) == (product, version, kind), name
    assert library.guess("p36866578_190000_Linux-x86-64.zip")["patch"] == "36866578"


def test_an_upload_by_parts_goes_on_after_a_cut_and_is_kept_only_when_its_sum_is_right(admin, folder):
    data = bytes(range(256)) * 13  # 3328 bytes: 4 parts, the last one shorter
    form = {"product": "oracle", "version": "19c", "name": "patch.zip", "size": len(data), "sha": hashlib.sha256(data).hexdigest()}
    r = admin.post("/api/library/files", json={"form": form}).json()
    fid = r["id"]
    assert (r["parts"], r["have"]) == (4, [])
    part = lambda n, d: admin.post(f"/api/library/files/{fid}/parts/{n}", files={"part": ("p", io.BytesIO(d))})  # noqa: E731
    assert part(3, data[3000:]).status_code == 200  # in any order
    assert part(0, data[:1000]).status_code == 200
    assert part(1, data[1000:1999]).status_code == 400, "a part that is not whole"
    assert part(4, b"x").status_code == 400
    assert admin.post(f"/api/library/files/{fid}/done").json()["error"] == "2 parts are missing."
    again = admin.post("/api/library/files", json={"form": form}).json()  # the page was closed, then opened again
    assert (again["id"], again["have"]) == (fid, [0, 3])
    part(1, data[1000:2000]), part(2, data[2000:3000])
    assert admin.post(f"/api/library/files/{fid}/done").status_code == 200
    x = next(f for f in files(admin) if f["id"] == fid)
    assert (x["state"], x["size"]) == ("kept", len(data))
    assert (folder / fid).read_bytes() == data and oct((folder / fid).stat().st_mode)[-3:] == "440"
    r = admin.post("/api/library/files", json={"form": form | {"name": "other.zip"}})
    assert r.status_code == 409 and "in the library already" in r.json()["error"]
    # a file that is not the one of its vendor: nothing is kept, and who uploaded it sees why
    send(admin, b"changed on the way", name="bad.zip", sha="0" * 64)
    bad = next(f for f in files(admin) if f["name"] == "bad.zip")
    assert bad["state"] == "refused" and "not the one given" in bad["why"]
    assert len(list(folder.iterdir())) == 1
    log = "\n".join(audit())
    assert "Library file kept patch.zip" in log and "Library file refused bad.zip" in log


def test_what_an_upload_refuses(admin, folder, monkeypatch):
    for more, said in (({"product": "nothing"}, "Choose the product"), ({"name": "../../etc/passwd"}, "refused"), ({"sha": "abc"}, "SHA-256"), ({"size": 0}, "empty"), ({"version": ""}, "Type the version"),
                       ({"platform": "a;b"}, "refused")):
        form = {"product": "oracle", "version": "19c", "name": "a.zip", "size": 10, "sha": "a" * 64} | more
        r = admin.post("/api/library/files", json={"form": form})
        assert r.status_code == 400 and said in r.json()["error"], (more, r.text)
    monkeypatch.setattr(library, "disk", lambda: {"ok": True, "why": "", "total": 100, "free": 3 * 1024**3, "used": 0})
    r = admin.post("/api/library/files", json={"form": {"product": "oracle", "version": "19c", "name": "a.zip", "size": 5 * 1024**3, "sha": "a" * 64}})
    assert r.status_code == 507 and "Not enough room" in r.json()["error"]


def test_who_sees_what(admin, user, carol):
    assert user.get("/api/library").status_code == 403, "hidden until an admin gives it"
    give(admin, "sees")
    send(admin, b"oracle" * 300)
    send(admin, b"postgres" * 300, name="postgresql-18.6.tar.bz2", product="postgresql", version="18.6", kind="Source")
    mine = user.get("/api/library").json()
    assert not mine["manage"] and [f["product"] for f in mine["files"]] == ["postgresql"]
    assert "oracle" not in [p["key"] for p in mine["products"]] and "total" not in mine["disk"]
    oracle = next(f["id"] for f in files(admin) if f["product"] == "oracle")
    assert user.post(f"/api/library/files/{oracle}/link", json={}).status_code == 404
    for path, body in (("files", {}), (f"files/{oracle}/retire", {}), (f"files/{oracle}/delete", {}), ("fetch", {}), ("guess", {}), ("hostkey", {}), ("check", {}), ("builds", {}), ("copy", {}), ("address", {})):
        assert user.post(f"/api/library/{path}", json={"form": body}).status_code in (403, 404), path
    # Oracle for one more group of AD: Network (carol)
    rules = admin.get("/api/admin/library").json()
    products = {p["key"]: {"groups": p["groups"] + (["Network"] if p["key"] == "oracle" else []), "note": p["note"]} for p in rules["products"]}
    assert admin.put("/api/admin/library", json={"hours": 12, "keep": 3, "warn": 80, "proxy": "", "products": products}).status_code == 200
    assert "oracle" in [f["product"] for f in files(_as("carol"))] and "oracle" not in [f["product"] for f in files(user)]
    assert user.get("/api/admin/library").status_code == 403
    give(admin, "manages")
    assert _as("bob").get("/api/admin/library").status_code == 200 and "oracle" in [f["product"] for f in files(_as("bob"))]


def test_a_link_opens_one_file_and_ends(admin, anyone):
    data = b"0123456789" * 200
    send(admin, data)
    fid = files(admin)[0]["id"]
    r = admin.post(f"/api/library/files/{fid}/link", json={"form": {"hours": 2}}).json()
    path = r["url"].removeprefix("https://it-factory.test")
    token = path.rsplit("/", 1)[1]
    got = anyone.get(path)
    assert got.status_code == 200 and got.content == data and 'filename="p36866578_190000_Linux-x86-64.zip"' in got.headers["content-disposition"]
    assert anyone.head(path).headers["content-length"] == str(len(data))
    piece = anyone.get(path, headers={"Range": "bytes=10-19"})
    assert piece.status_code == 206 and piece.content == b"0123456789"
    assert token not in str(sql("SELECT hash, file, by FROM library_link")) and token not in "\n".join(audit())
    assert hashlib.sha256(data).hexdigest() in r["curl"]
    assert anyone.get(path[:-1] + ("a" if path[-1] != "a" else "b")).status_code == 404
    sql("UPDATE library_link SET until = now() - interval '1 minute'")
    assert anyone.get(path).status_code == 404
    assert sum("Library link used" in x for x in audit()) == 1, "written once, at its first use"
    with db.session() as s:
        sql("UPDATE library_link SET until = now() - interval '2 days'")
        assert library.tidy(s) == 1


def test_retire_then_delete_by_two_people(admin, user):
    give(admin, "manages")
    send(admin, b"a" * 500)
    fid = files(admin)[0]["id"]
    do = lambda b, what, **f: b.post(f"/api/library/files/{fid}/{what}", json={"form": f})  # noqa: E731
    assert do(admin, "delete").status_code == 400, "retired first"
    assert do(admin, "retire").status_code == 200
    assert do(admin, "delete").json()["asked"] and do(admin, "delete").status_code == 403, "not the same person"
    bob = _as("bob")
    assert do(bob, "delete", no=True).status_code == 200 and not files(admin)[0]["ask"]
    do(admin, "delete")
    assert do(bob, "delete").json()["deleted"] and files(admin) == [] and not list(pathlib.Path(config.LIBRARY_DIR).iterdir())


def test_only_the_last_updates_stay_in_front(admin):
    for i in range(5):
        send(admin, bytes([i]) * 900, name=f"p3686657{i}_190000_Linux-x86-64.zip")
    st = {f["name"]: f["state"] for f in files(admin)}
    assert [st[f"p3686657{i}_190000_Linux-x86-64.zip"] for i in range(5)] == ["retired", "retired", "kept", "kept", "kept"]


# ---------- the project sites

def internet(pages, log=None):
    """A pretended Internet: address -> bytes, or (status, headers, bytes)."""
    def answer(request):
        if log is not None:
            log.append(str(request.url))
        got = pages.get(str(request.url), (404, {}, b""))
        status, headers, body = got if isinstance(got, tuple) else (200, {}, got)
        return httpx.Response(status, headers=headers, content=body)
    return lambda s: httpx.Client(transport=httpx.MockTransport(answer))


def fetch(admin, **f):
    return admin.post("/api/library/fetch", json={"form": f})


def test_a_source_comes_from_its_project_with_its_sum(admin, monkeypatch):
    src, log = b"postgres source" * 200, []
    url = "https://ftp.postgresql.org/pub/source/v18.6/postgresql-18.6.tar.bz2"
    sha = hashlib.sha256(src).hexdigest()
    monkeypatch.setattr(libfetch, "CLIENT", internet({url: src, url + ".sha256": f"{sha}  postgresql-18.6.tar.bz2\n".encode()}, log))
    a = admin.post("/api/library/address", json={"form": {"product": "postgresql", "version": "18.6"}}).json()
    assert a["url"] == url and a["sums"] == url + ".sha256" and log == [], "shown before anything is called"
    assert fetch(admin, product="postgresql", version="18.6").status_code == 200
    x = files(admin)[0]
    assert (x["state"], x["name"], x["sha"], x["sum"], x["first"]) == ("kept", "postgresql-18.6.tar.bz2", sha, "published on ftp.postgresql.org", False)
    # another sum: refused, nothing on the disk
    monkeypatch.setattr(libfetch, "CLIENT", internet({url.replace("18.6", "18.5"): src + b"!", url.replace("18.6", "18.5") + ".sha256": b"0" * 64}))
    fetch(admin, product="postgresql", version="18.5")
    bad = next(f for f in files(admin) if f["version"] == "18.5")
    assert bad["state"] == "refused" and "nothing was kept" in bad["why"] and len(list(pathlib.Path(config.LIBRARY_DIR).iterdir())) == 1
    fetch(admin, product="postgresql", version="18.99")
    assert "answered 404" in next(f for f in files(admin) if f["version"] == "18.99")["why"]


def test_redirects_stay_on_the_known_sites(admin, monkeypatch):
    v = b"pgvector" * 100
    a = "https://github.com/pgvector/pgvector/archive/refs/tags/v0.8.1.tar.gz"
    b = "https://codeload.github.com/pgvector/pgvector/tar.gz/refs/tags/v0.8.1"
    monkeypatch.setattr(libfetch, "CLIENT", internet({a: (302, {"location": b}, b""), b: (200, {"content-disposition": "attachment; filename=pgvector-0.8.1.tar.gz"}, v)}))
    fetch(admin, product="pgvector", version="0.8.1")
    x = files(admin)[0]
    assert x["name"] == "pgvector-0.8.1.tar.gz" and x["first"] and "as first seen" in x["sum"], "a project that publishes no SHA-256"
    monkeypatch.setattr(libfetch, "CLIENT", internet({a.replace("0.8.1", "0.8.2"): (302, {"location": "https://evil.example/x.tar.gz"}, b""), "https://evil.example/x.tar.gz": v}))
    fetch(admin, product="pgvector", version="0.8.2")
    assert "not one of the project sites" in next(f for f in files(admin) if f["version"] == "0.8.2")["why"]
    assert fetch(admin, product="postgresql", version="18.6", url="https://evil.example/x").status_code == 400
    assert fetch(admin, product="oracle", version="19").status_code == 400, "vendor files are uploaded only"
    assert fetch(admin, product="postgresql", version="18.6/../../x").status_code == 400


def test_patroni_from_pypi_and_the_lists_of_sums(admin, monkeypatch):
    w = b"wheel" * 50
    sha = hashlib.sha256(w).hexdigest()
    doc = f'{{"urls": [{{"packagetype": "bdist_wheel", "url": "https://files.pythonhosted.org/p/patroni-4.1.5-py3-none-any.whl", "digests": {{"sha256": "{sha}"}}}}]}}'
    monkeypatch.setattr(libfetch, "CLIENT", internet({"https://pypi.org/pypi/patroni/4.1.5/json": doc.encode(), "https://files.pythonhosted.org/p/patroni-4.1.5-py3-none-any.whl": w}))
    fetch(admin, product="patroni", version="4.1.5")
    assert (files(admin)[0]["name"], files(admin)[0]["state"]) == ("patroni-4.1.5-py3-none-any.whl", "kept")
    a, b = "a" * 64, "b" * 64
    assert libfetch.sum_in(f"{a}  one.iso\n{b} *two.iso\n", "two.iso") == b
    assert libfetch.sum_in(f"# Rocky\nSHA256 (Rocky-9.7-x86_64-dvd.iso) = {a}\nSHA256 (Rocky-9.7-x86_64-dvd.iso.manifest) = {b}\n", "Rocky-9.7-x86_64-dvd.iso") == a
    assert libfetch.sum_in(f"{a}  one.iso\n{b}  two.iso\n", "three.iso") == "", "never the sum of another file"


# ---------- Prism Central

@pytest.fixture
def pcs(admin, monkeypatch):
    monkeypatch.setattr(itops, "INLINE", True)
    w = fakepc.Prisms().install(monkeypatch)
    w.ids = fakepc.lab(admin)
    w.a = w.pcs[P1]
    assert admin.put("/api/itops/settings", json={"acc": w.ids["write"], "approve": {}}).status_code == 200
    w.calls.clear()
    return w


def test_an_image_goes_to_prism_central_from_a_link(admin, anyone, pcs):
    data = b"qcow2" * 400
    send(admin, data, name="rocky97-build-v3.qcow2", product="golden", version="rocky97-build v3", kind="Disk image")
    fid = files(admin)[0]["id"]
    pc = next(p for p in admin.get("/api/library/prisms").json()["prisms"] if p["name"] == "pc-anna")
    there = admin.get(f"/api/library/prisms/{pc['id']}").json()
    assert "anna" in [k["name"] for k in there["clusters"]] and there["images"] == []
    ask = lambda **f: admin.post(f"/api/library/files/{fid}/prism", json={"form": {"pc": pc["id"], "name": "rocky97-build-v3", "clusters": [there["clusters"][0]["id"]]} | f})  # noqa: E731
    assert ask(clusters=[]).status_code == 400 and ask(clusters=["nope"]).status_code == 400 and pcs.calls == []
    assert ask().status_code == 200
    (name, method, path, body), = pcs.calls
    assert (name, method, path) == ("pc-anna", "POST", "vmm/content/images")
    assert body["type"] == "DISK_IMAGE" and body["checksum"]["hexDigest"] == hashlib.sha256(data).hexdigest()
    assert anyone.get(body["source"]["url"].removeprefix("https://it-factory.test")).content == data, "the link that Prism Central was given"
    assert files(admin)[0]["on"][0]["pc"] == "pc-anna"
    assert ask().status_code == 409, "a name that is there"
    assert any("Image on Prism Central rocky97-build-v3" in x for x in audit())
    pcs.fail["POST images"] = "The certificate of the source is not trusted"
    ask(name="again")
    assert any("Image refused by Prism Central again" in x and "must trust the CA of IT Factory" in x for x in audit())


def test_an_image_of_prism_central_comes_into_the_library(admin, pcs, monkeypatch):
    data = b"image made there" * 100
    pcs.a.put("images", {"extId": fakepc.u("img"), "name": "ubuntu2404 build v1", "type": "DISK_IMAGE", "sizeBytes": len(data), "checksum": {"hexDigest": hashlib.sha256(data).hexdigest()}})
    pc = next(p for p in admin.get("/api/library/prisms").json()["prisms"] if p["name"] == "pc-anna")
    monkeypatch.setattr(libimages, "STREAM", lambda ext: iter([data[:700], data[700:]]))
    go = lambda: admin.post("/api/library/copy", json={"form": {"pc": pc["id"], "image": fakepc.u("img"), "product": "golden", "version": "ubuntu2404 v1"}})  # noqa: E731
    assert go().status_code == 200
    x = files(admin)[0]
    assert (x["name"], x["state"], x["from"], x["sum"]) == ("ubuntu2404-build-v1.qcow2", "kept", "pc-anna", "kept by pc-anna")
    assert go().status_code == 409 and pcs.calls == [], "nothing is written there"


def test_the_red_button_closes_the_links_too(admin, anyone, monkeypatch):
    send(admin, b"z" * 400)
    path = admin.post(f"/api/library/files/{files(admin)[0]['id']}/link", json={}).json()["url"].removeprefix("https://it-factory.test")
    from itfactory import red
    monkeypatch.setattr(red, "closed_menu", lambda s: "library")
    assert anyone.get(path).status_code == 404
    monkeypatch.undo()
    monkeypatch.setattr(red, "closed_all", lambda s: True)
    assert anyone.get(path).status_code == 404


def test_files_of_the_folder_follow_their_rows(admin):
    send(admin, b"b" * 300)
    with db.session() as s:
        x = s.query(LibraryFile).one()
        library.path(x).chmod(0o600)
        library.path(x).write_bytes(b"cut")
        assert "not on the disk" in library.there(x)
    assert files(admin)[0]["missing"]
    assert admin.post(f"/api/library/files/{files(admin)[0]['id']}/link", json={}).status_code == 409
