"""2.7b: the Software library in views, the applications of the lab, and the downloads of Oracle (Jerem, 23 December 2026, 20:38 to 20:56)."""

import base64
import hashlib

import pytest
from conftest import audit, sql
from test_2_6g_library import files, internet

from itfactory import config, libfetch, library
from itfactory.net import Refused

TOKEN = "test-token." + "a" * 60


@pytest.fixture(autouse=True)
def lib(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBRARY_DIR", str(tmp_path))
    monkeypatch.setattr(libfetch, "INLINE", True)


def test_two_views_and_every_product_in_one(admin):
    got = admin.get("/api/library").json()
    where = {p["key"]: p["group"] for p in got["products"]}
    assert got["distros"] == ["redhat", "debian", "microsoft", "lab"] and set(where.values()) <= set(got["groups"])
    assert [k for k, g in where.items() if g == "redhat"] == ["rhel", "rocky", "oraclelinux"] and where["windows"] == "microsoft" and where["ubuntu"] == "debian"
    assert {k for k, g in where.items() if g == "db"} == {"oracle", "oraclegrid", "sqlserver", "postgresql", "mysql", "mariadb", "mongodb"}
    assert all("OVA" in p["kinds"] for p in got["products"] if p["group"] in got["distros"])
    for name, product, version, kind in (("rhel-9.7-x86_64-dvd.iso", "rhel", "9.7", "ISO"), ("rhel-10.1-x86_64-kvm.qcow2", "rhel", "10.1", "Disk image"), ("OL9U8_x86_64-olvm-b293.ova", "oraclelinux", "9.8", "OVA"),
                                         ("my-image.ova", "golden", "", "OVA"), ("V982063-01.zip", "oracle", "19c", "Installer"), ("V982068-01.zip", "oraclegrid", "19c", "Installer"), ("LINUX.X64_193000_grid_home.zip", "oraclegrid", "19c", "Installer"), ("V980853-01_1of2.zip", "oracle", "", "Installer")):
        g = library.guess(name)
        assert (g["product"], g["version"], g["kind"]) == (product, version, kind), name


def test_an_application_of_the_lab_in_its_family(admin, user):
    add = lambda b, **f: b.post("/api/library/apps", json={"form": f})
    k = add(admin, label="Keycloak", family="Identity").json()["key"]
    got = admin.get("/api/library").json()
    p = next(p for p in got["products"] if p["key"] == k)
    assert (p["label"], got["groups"][p["group"]], p["own"], p["who"]) == ("Keycloak", "Identity", True, []) and p["group"] not in got["distros"]
    k2 = add(admin, label="Splunk", family="third party applications").json()["key"]
    assert next(p for p in admin.get("/api/library").json()["products"] if p["key"] == k2)["group"] == "third", "a family that is there is taken, whatever its capitals"
    assert add(admin, label="keycloak", family="x").status_code == 409 and add(admin, label="<b>", family="x").status_code == 400 and add(user, label="A", family="B").status_code in (403, 404)
    assert add(admin, label="Distro", family="Ubuntu").status_code == 200
    # the rules of Administration keep them
    r = admin.get("/api/admin/library").json()
    assert "Keycloak" in {p["label"] for p in r["products"]}
    body = {"hours": 6, "keep": 3, "warn": 80, "proxy": "", "products": {k: {"groups": ["*"], "note": "ask first"}}}
    assert admin.put("/api/admin/library", json=body).status_code == 200
    p = next(p for p in admin.get("/api/library").json()["products"] if p["key"] == k)
    assert (p["who"], p["note"]) == (["*"], "ask first")
    b = admin.post("/api/library/files", json={"form": {"product": k, "version": "26.4", "kind": "Installer", "name": "keycloak.zip", "size": 10, "sha": "a" * 64}})
    assert b.status_code == 200 and admin.delete(f"/api/library/apps/{k}").status_code == 409, "it has a file"
    assert admin.delete(f"/api/library/apps/{k2}").status_code == 200 and admin.delete("/api/library/apps/oracle").status_code == 404
    assert "Splunk" not in {p["label"] for p in admin.get("/api/library").json()["products"]} and "Library application removed" in str(audit())


def script(*names, host="edelivery.oracle.com"):
    """As Oracle writes it, with a person who does not exist."""
    who = base64.b64encode(b"fileId=1&emailAddress=somebody@lab.example&ipAddress=192.0.2.7").decode().rstrip("=")
    line = lambda n: f'download_file "{n}" "https://{host}/osdc/softwareDownload?fileName={n}&token={who}"'
    return "#!/bin/sh\nACCESS_TOKEN=\"\"\ndownload_file() {\n   FILE=\"$1\"\n}\n" + "\n".join(map(line, names)) + "\nwait\nrm -rf /tmp/never-run\n", who


def test_the_script_of_oracle_is_read_and_its_files_fetched(admin, monkeypatch):
    s, who = script("V982063-01.zip", "V982068-01.zip", "V980853-01_1of2.zip")
    look = admin.post("/api/library/oracle/look", json={"form": {"script": s}}).json()["files"]
    assert [x["product"] for x in look] == ["oracle", "oraclegrid", "oracle"]
    assert [(x["name"], x["what"], x["version"], x["have"]) for x in look] == [("V982063-01.zip", "Oracle Database 19.3, Linux x86-64", "19c", False), ("V982068-01.zip", "Grid Infrastructure 19.3, Linux x86-64", "19c", False), ("V980853-01_1of2.zip", "", "", False)]
    a = "https://edelivery.oracle.com/osdc/softwareDownload?fileName={}&token=" + who
    far, db_, seen = "https://download-cdn.oracle.com/db.zip?x=1", b"PK database", []
    inner = internet({a.format("V982063-01.zip"): (302, {"location": far}, b""), far: db_, a.format("V982068-01.zip"): (200, {"content-type": "text/html; charset=UTF-8"}, b"<html>sign in")})

    def client(x):
        cl = inner(x)
        cl.event_hooks = {"request": [lambda r: seen.append((r.url.host, r.headers.get("authorization")))]}
        return cl
    monkeypatch.setattr(libfetch, "CLIENT", client)
    want = [{"name": "V982063-01.zip", "version": "19c", "sha": hashlib.sha256(db_).hexdigest()}, {"name": "V982068-01.zip", "version": "19c", "product": "oraclegrid"}]
    r = admin.post("/api/library/oracle", json={"form": {"script": s, "token": TOKEN, "files": want}})
    assert r.status_code == 200 and len(r.json()["tasks"]) == 2
    got = {f["name"]: f for f in files(admin)}
    assert got["V982063-01.zip"]["state"] == "kept" and got["V982063-01.zip"]["sum"] == "given by who fetched it" and not got["V982063-01.zip"]["first"]
    assert got["V982068-01.zip"]["state"] == "refused" and "the token or the script has ended" in got["V982068-01.zip"]["why"]
    assert got["V982063-01.zip"]["product"] == "oracle" and got["V982068-01.zip"]["product"] == "oraclegrid"
    assert seen == [("edelivery.oracle.com", "Bearer " + TOKEN), ("download-cdn.oracle.com", None), ("edelivery.oracle.com", "Bearer " + TOKEN)], "the token goes to the first site only"
    # neither the token nor the personal address is anywhere in the database
    for (t,) in sql("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"):
        rows = str(sql(f'SELECT * FROM "{t}"'))
        assert TOKEN not in rows and who not in rows and "somebody@lab.example" not in rows, t
    assert "somebody" not in str(audit()) and "Library fetch started" in str(audit()) and got["V982063-01.zip"]["url"].endswith("fileName=V982063-01.zip")


def test_what_is_refused_of_oracle(admin, user, monkeypatch):
    s, who = script("V982063-01.zip")
    go = lambda b=admin, **f: b.post("/api/library/oracle", json={"form": {"script": s, "token": TOKEN, "files": [{"name": "V982063-01.zip", "version": "19c"}]} | f})
    look = lambda x, b=admin: b.post("/api/library/oracle/look", json={"form": {"script": x}})
    assert look("hello").status_code == 400 and look(script("a.zip", host="evil.example")[0]).status_code == 400 and look(s.replace("fileName=V982063", "fileName=other")).status_code == 400
    assert look(s, user).status_code in (403, 404) and go(user).status_code in (403, 404)
    assert go(token="short").status_code == 400 and go(token="a b\nc" * 9 + "\x00").status_code == 400 and go(files=[]).status_code == 400
    assert go(files=[{"name": "V1.zip", "version": "19c"}]).status_code == 400 and go(files=[{"name": "V982063-01.zip", "version": ""}]).status_code == 400
    a = "https://edelivery.oracle.com/osdc/softwareDownload?fileName=V982063-01.zip&token=" + who
    monkeypatch.setattr(libfetch, "CLIENT", internet({a: (302, {"location": "https://evil.example/x"}, b"")}))
    assert go().status_code == 200
    f = files(admin)[0]
    assert f["state"] == "refused" and "evil.example is not one of the project sites" in f["why"] and who not in f["why"]
    for bad in ("http://x.oracle.com/a", "https://oracle.com.evil.example/a", "https://notoracle.com/a"):
        with pytest.raises(Refused):
            libfetch.allowed(bad, "oracle.com")
    with pytest.raises(Refused):
        libfetch.allowed("https://x.oracle.com/a")


def test_a_project_takes_scripts_and_yaml(admin):
    """Jerem, 23 December 2026, 21:03: "add the possibility to upload .sh files or .yaml on project"."""
    admin.post("/api/projects", json={"title": "NKP", "why": "Lab", "objective": "A cluster", "start": "2026-12-01", "due": "2027-01-30"})
    pid = str(sql("SELECT id FROM project LIMIT 1")[0][0])
    up = lambda name, data: admin.post(f"/api/projects/{pid}/files", files={"file": (name, data)})
    for name, data in (("install.sh", b"#!/bin/bash\necho hello\n"), ("deploy.yaml", b"kind: Pod\n"), ("values.YML", b"a: 1\n")):
        assert up(name, data).status_code == 200, name
    r = up("bad.yaml", b"user: bob\npassword: Sample-Pass-77\n")
    assert r.status_code == 400 and r.json()["error"].startswith("Line 2") and "Sample-Pass-77" not in r.text
    assert up("binary.sh", b"\xff\xfe\x00").status_code == 400 and up("tool.exe", b"MZ").status_code == 400


def test_grid_infrastructure_follows_oracle_database_until_it_has_its_own_rights(admin):
    """Jerem, 23 December 2026, 21:21: "in oracle you have oracle database and oracle grid infrastructure also"."""
    r = {"products": {"oracle": {"groups": ["DBA"], "note": "Ask first"}}}
    assert library.seen_by(r, "oraclegrid") == ["DBA"] and library.note(r, "oraclegrid") == "Ask first"
    r["products"]["oraclegrid"] = {"groups": [], "note": ""}
    assert library.seen_by(r, "oraclegrid") == [] and library.seen_by(r, "oracle") == ["DBA"]
    ks = {p["label"]: p["group"] for p in admin.get("/api/library").json()["products"]}
    assert ks["Oracle Database"] == ks["Oracle Grid Infrastructure"] == "db"
