"""2.6j: the versions to choose in the Software library (Jerem, 22 December 2026, 19:03 to 19:08). The sites are pretended; their pages have the shape read that day."""

import json
import pathlib

import pytest
from test_2_6g_library import files, internet

from itfactory import config, libfetch, libversions

GIT = "https://github.com/{}.git/info/refs?service=git-upload-pack"


def refs(*tags):
    return ("001e# service=git-upload-pack\n0000" + "".join(f"003f{'a' * 40} refs/tags/{t}\n0042{'b' * 40} refs/tags/{t}^{{}}\n" for t in tags) + "0000").encode()


@pytest.fixture(autouse=True)
def nothing_kept():
    libversions._kept.clear()


def ask(b, product, what=""):
    return b.get(f"/api/library/versions/{product}?what={what}")


def test_postgresql_the_major_versions_ndb_lists_first_then_the_minor_ones(admin, monkeypatch):
    log = []
    page = "".join(f'<a href="v{v}/">v{v}/</a>' for v in ("9.6.24", "16.16", "17.11", "17.12", "18.0", "18.4", "18.6", "18.7", "19.0", "19beta1", "19rc2"))
    monkeypatch.setattr(libfetch, "CLIENT", internet({"https://ftp.postgresql.org/pub/source/": page.encode()}, log))
    r = ask(admin, "postgresql").json()
    assert [(m["v"], m["listed"], m["best"]) for m in r["majors"]] == [("18", True, "18.6"), ("17", True, "17.11"), ("19", False, "19.0"), ("16", False, "16.16")]
    m18 = {x["v"]: x for x in r["majors"][0]["minors"]}
    assert list(m18) == ["18.7", "18.6", "18.4", "18.0"] and (m18["18.7"]["ndb"], m18["18.6"]["ndb"]) == ("one VM", "yes")
    assert m18["18.7"]["on"] == ["Rocky Linux 9.7: one VM", "Ubuntu 24.04: one VM"] and "Rocky Linux 9.7" in m18["18.6"]["set"] and not m18["18.7"]["set"]
    assert r["ndb"] == "2.12" and "version 16" in r["note"] and m18["18.6"]["on"][0] == "Rocky Linux 9.7: one VM, high availability" and r["majors"][3]["minors"][0]["ndb"] == "ask" and r["err"] == ""
    ask(admin, "postgresql")
    assert len(log) == 1  # kept an hour


def test_mysql_mariadb_and_the_modules(admin, monkeypatch):
    monkeypatch.setattr(libfetch, "CLIENT", internet({
        GIT.format("mysql/mysql-server"): refs("mysql-8.0.43", "mysql-8.0.45", "mysql-8.4.5", "mysql-8.4.10", "mysql-9.7.4", "mysql-9.7.4.1", "mysql-cluster-9.7.4", "mysql-8.4.0-release"),
        GIT.format("MariaDB/server"): refs("mariadb-10.11.20", "mariadb-11.8.4", "mariadb-11.8.10", "tokumx-1.4.0"),
        GIT.format("pgvector/pgvector"): refs("v0.8.1", "v0.8.7", "v1.0.0"),
        GIT.format("OSGeo/gdal"): refs("v3.12.0", "v3.13.4", "v3.13.4RC1"),
        GIT.format("pgbackrest/pgbackrest"): refs("release/2.55", "release/2.59.0", "release/2.59.3", "release/2.60.2"),
        "https://pypi.org/pypi/patroni/json": json.dumps({"releases": {"4.1.5": [{"yanked": False}], "4.1.6": [{"yanked": True}], "5.0.0": [{}], "5.0.0b1": [{}], "4.0.5": [{}], "4.0.6": []}}).encode()}))
    r = ask(admin, "mysql").json()
    assert [(m["v"], m["best"]) for m in r["majors"]] == [("8.4", "8.4.5"), ("8.0", "8.0.43"), ("9.7", "9.7.4")]
    assert [x["v"] for x in r["majors"][0]["minors"]] == ["8.4.10", "8.4.5"]
    assert [(m["v"], m["best"]) for m in ask(admin, "mariadb").json()["majors"]] == [("11.8", "11.8.4"), ("10.11", "10.11.20")]
    r = ask(admin, "pgvector").json()  # NDB qualifies it elsewhere: said, and the one of the build sets is chosen
    assert (r["majors"][0]["v"], r["majors"][0]["best"], r["majors"][0]["listed"]) == ("0.8", "0.8.1", False) and "RHEL 10.2" in r["note"]
    r = ask(admin, "postgis", "GDAL").json()
    assert [(m["v"], m["best"]) for m in r["majors"]] == [("3.12", "3.12.0"), ("3.13", "3.13.4")]
    r = ask(admin, "pgbackrest").json()
    assert {x["v"]: x["ndb"] for m in r["majors"] for x in m["minors"]} == {"2.59.3": "no", "2.59.0": "yes", "2.60.2": "no", "2.55": "no"}
    assert [x["v"] for m in ask(admin, "patroni").json()["majors"] for x in m["minors"]] == ["4.1.5", "4.0.5", "5.0.0"]


def test_the_systems_and_the_command_line_tools(admin, monkeypatch):
    base = "https://dl.k8s.io/release/"
    monkeypatch.setattr(libfetch, "CLIENT", internet({
        "https://download.rockylinux.org/pub/rocky/": b'<a href="9/">9/</a><a href="9.7/">9.7/</a><a href="9.9/">9.9/</a><a href="10.3/">10.3/</a>',
        "https://releases.ubuntu.com/": b'<a href="24.04.4/">24.04.4/</a><a href="24.04.5.1/">x</a><a href="24.04/">24.04/</a><a href="26.10/">26.10/</a>',
        "https://yum.oracle.com/oracle-linux-isos.html": b'<a href="https://yum.oracle.com/ISOS/OracleLinux/OL9/u7/x86_64/OracleLinux-R9-U7-x86_64-dvd.iso">',
        base + "stable.txt": b"v1.36.2", **{f"{base}stable-1.{n}.txt": f"v1.{n}.{n - 30}\n".encode() for n in range(32, 37)},
        "https://www.haproxy.org/download/": b'<a href="2.8/">2.8/</a><a href="3.4/">3.4/</a>',
        "https://www.haproxy.org/download/2.8/src/": b"haproxy-2.8.9.tar.gz haproxy-2.8.30.tar.gz haproxy-2.8.9.tar.gz.sha256", "https://www.haproxy.org/download/3.4/src/": b"haproxy-3.4.6.tar.gz haproxy-3.4.9.tar.gz"}))
    r = ask(admin, "rocky", "DVD ISO").json()
    assert [(m["v"], m["best"], m["listed"]) for m in r["majors"]] == [("9", "9.7", True), ("10", "10.3", False)]
    assert [x["v"] for m in ask(admin, "ubuntu").json()["majors"] for x in m["minors"]] == ["24.04.5.1", "24.04.4", "26.10"]
    assert ask(admin, "oraclelinux").json()["majors"][0]["best"] == "9.7"
    r = ask(admin, "kubectl").json()
    assert [m["best"] for m in r["majors"]] == ["1.36.6", "1.35.5", "1.34.4", "1.33.3", "1.32.2"] and r["ndb"] == "" and r["majors"][0]["minors"][0]["ndb"] == ""
    assert [(m["v"], m["best"]) for m in ask(admin, "haproxy").json()["majors"]] == [("3.4", "3.4.6"), ("2.8", "2.8.9")]


def test_a_site_that_does_not_answer_leaves_what_ndb_lists(admin, monkeypatch):
    monkeypatch.setattr(libfetch, "CLIENT", internet({}))
    r = ask(admin, "postgresql").json()
    assert "ftp.postgresql.org" in r["err"] and [m["v"] for m in r["majors"]] == ["18", "17"] and r["majors"][0]["best"] == "18.6"
    r = ask(admin, "terraform").json()
    assert r["majors"] == [] and "github.com" in r["err"]
    monkeypatch.setattr(libfetch, "CLIENT", internet({"https://www.haproxy.org/download/": (302, {"location": "http://www.haproxy.org/download/"}, b"")}))
    r = ask(admin, "haproxy").json()
    assert "without HTTPS" in r["err"] and {x["v"] for m in r["majors"] for x in m["minors"]} == {"3.4.6", "2.9.16", "2.8.9"}


def test_only_for_who_manages_the_library(admin, user):
    from test_2_6d_menus import lines

    assert ask(user, "postgresql").status_code == 403
    lines(admin, "Users", library="sees")
    assert ask(user, "postgresql").status_code == 403 and ask(admin, "oracle").status_code == 400


def test_every_product_that_is_fetched_has_its_versions(admin):
    names = {n for k, xs in libfetch.KNOWN.items() for n in {libversions._name(k, what) for what, _, _ in xs}}
    assert names == set(libversions.LISTS) and set(libversions.pins()) <= names and len(libversions.pins()) == 11
    from urllib.parse import urlsplit
    assert all(urlsplit(w).hostname in libfetch.SITES for how, w, _ in libversions.LISTS.values() if how not in ("git", "pypi"))


def test_a_version_that_moved_to_the_archive_is_found_there(admin, monkeypatch):
    """Rocky Linux 9.7 since 9.9 is out, and MySQL 8.4.5, the one NDB lists."""
    import hashlib

    pathlib.Path(config.LIBRARY_DIR).mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(libfetch, "INLINE", True)
    iso, tar = b"rocky" * 100, b"mysql" * 100
    vault, name = "https://dl.rockylinux.org/vault/rocky/9.7/isos/x86_64/", "Rocky-9.7-x86_64-dvd.iso"
    monkeypatch.setattr(libfetch, "CLIENT", internet({vault + name: iso, vault + "CHECKSUM": f"SHA256 ({name}) = {hashlib.sha256(iso).hexdigest()}\n".encode(),
                                                     "https://cdn.mysql.com/archives/mysql-8.4/mysql-8.4.5.tar.gz": tar}))
    for f in ({"product": "rocky", "what": "DVD ISO", "version": "9.7"}, {"product": "mysql", "version": "8.4.5"}):
        assert admin.post("/api/library/fetch", json={"form": f}).status_code == 200
    got = {f["name"]: (f["state"], f["sum"]) for f in files(admin)}
    assert got[name] == ("kept", "published on download.rockylinux.org") and got["mysql-8.4.5.tar.gz"][0] == "kept"
