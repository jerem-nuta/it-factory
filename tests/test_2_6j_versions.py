"""2.6j: the versions to choose in the Software library (Jerem, 22 December 2026, 19:03 to 19:08). The sites are pretended; their pages have the shape read that day."""

import json
import pathlib

import pytest
from sqlalchemy import select
from test_2_6g_library import files, internet

from itfactory import config, db, libfetch, libversions
from itfactory.net import Refused
from itfactory.tables import LibraryFile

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
    assert [(m["v"], m["listed"], m["best"]) for m in r["majors"]] == [("18", True, "18.7"), ("17", True, "17.12"), ("19", False, "19.0"), ("16", False, "16.16")]
    m18 = {x["v"]: x for x in r["majors"][0]["minors"]}
    assert list(m18) == ["18.7", "18.6", "18.4", "18.0"] and (m18["18.7"]["ndb"], m18["18.6"]["ndb"]) == ("major", "yes")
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
    assert [(m["v"], m["best"]) for m in r["majors"]] == [("8.4", "8.4.10"), ("8.0", "8.0.45"), ("9.7", "9.7.4")]
    assert [x["v"] for x in r["majors"][0]["minors"]] == ["8.4.10", "8.4.5"]
    assert [(m["v"], m["best"]) for m in ask(admin, "mariadb").json()["majors"]] == [("11.8", "11.8.10"), ("10.11", "10.11.20")]
    r = ask(admin, "pgvector").json()  # NDB qualifies it elsewhere: said, and the one of the build sets is chosen
    assert (r["majors"][0]["v"], r["majors"][0]["best"], r["majors"][0]["listed"]) == ("0.8", "0.8.1", False) and "RHEL 10.2" in r["note"]
    r = ask(admin, "postgis", "GDAL").json()
    assert [(m["v"], m["best"]) for m in r["majors"]] == [("3.12", "3.12.0"), ("3.13", "3.13.4")]
    r = ask(admin, "pgbackrest").json()
    assert {x["v"]: x["ndb"] for m in r["majors"] for x in m["minors"]} == {"2.59.3": "major", "2.59.0": "yes", "2.60.2": "no", "2.55": "no"}
    assert [x["v"] for m in ask(admin, "patroni").json()["majors"] for x in m["minors"]] == ["4.1.5", "4.0.5", "5.0.0"]


VJ = "https://raw.githubusercontent.com/docker-library/haproxy/master/versions.json"


def test_the_systems_and_the_command_line_tools(admin, monkeypatch):
    base = "https://dl.k8s.io/release/"
    monkeypatch.setattr(libfetch, "CLIENT", internet({
        "https://download.rockylinux.org/pub/rocky/": b'<a href="9/">9/</a><a href="9.7/">9.7/</a><a href="9.9/">9.9/</a><a href="10.3/">10.3/</a>',
        "https://releases.ubuntu.com/": b'<a href="24.04.4/">24.04.4/</a><a href="24.04.5.1/">x</a><a href="24.04/">24.04/</a><a href="26.10/">26.10/</a>',
        "https://yum.oracle.com/oracle-linux-isos.html": b'<a href="https://yum.oracle.com/ISOS/OracleLinux/OL9/u7/x86_64/OracleLinux-R9-U7-x86_64-dvd.iso">',
        base + "stable.txt": b"v1.36.2", **{f"{base}stable-1.{n}.txt": f"v1.{n}.{n - 30}\n".encode() for n in range(32, 37)},
        VJ: b'{"2.8": {"version": "2.8.35"}, "3.4": {"version": "3.4.10"}, "3.5": {"version": "3.5.1"}, "3.6": {"version": "3.6-dev1"}, "3.7": null}'}))
    r = ask(admin, "rocky", "DVD ISO").json()
    assert [(m["v"], m["best"], m["listed"]) for m in r["majors"]] == [("9", "9.7", True), ("10", "10.3", False)]
    assert [x["v"] for m in ask(admin, "ubuntu").json()["majors"] for x in m["minors"]] == ["24.04.5.1", "24.04.4", "26.10"]
    assert ask(admin, "oraclelinux").json()["majors"][0]["best"] == "9.7"
    r = ask(admin, "kubectl").json()
    assert [m["best"] for m in r["majors"]] == ["1.36.6", "1.35.5", "1.34.4", "1.33.3", "1.32.2"] and r["ndb"] == "" and r["majors"][0]["minors"][0]["ndb"] == ""
    assert [(m["v"], m["best"]) for m in ask(admin, "haproxy").json()["majors"]] == [("3.4", "3.4.10"), ("2.9", "2.9.16"), ("2.8", "2.8.35"), ("3.5", "3.5.1")]


def test_a_site_that_does_not_answer_leaves_what_ndb_lists(admin, monkeypatch):
    monkeypatch.setattr(libfetch, "CLIENT", internet({}))
    r = ask(admin, "postgresql").json()
    assert "ftp.postgresql.org" in r["err"] and [m["v"] for m in r["majors"]] == ["18", "17"] and r["majors"][0]["best"] == "18.7"
    r = ask(admin, "terraform").json()
    assert r["majors"] == [] and "github.com" in r["err"]
    monkeypatch.setattr(libfetch, "CLIENT", internet({VJ: (302, {"location": "http://www.haproxy.org/download/"}, b"")}))
    r = ask(admin, "haproxy").json()
    assert "without HTTPS" in r["err"] and {x["v"] for m in r["majors"] for x in m["minors"]} == {"3.4.6", "2.9.16", "2.8.9"}


def test_only_for_who_manages_the_library(admin, user):
    from test_2_6d_menus import lines

    assert ask(user, "postgresql").status_code == 403
    lines(admin, "Users", library="sees")
    assert ask(user, "postgresql").status_code == 403 and ask(admin, "oracle").status_code == 400


def test_every_product_that_is_fetched_has_its_versions(admin):
    names = {n for k, xs in libfetch.KNOWN.items() for n in {libversions._name(k, what) for what, _, _ in xs}}
    assert names == set(libversions.LISTS) and set(libversions.pins()) <= names and len(libversions.pins()) == 14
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


def test_the_smaller_isos():
    """Jerem, 23 December 2026, 20:01: "You can use maybe minimal install also and not dvd no ?\""""
    assert libfetch.address("rocky", "Minimal ISO", "9.7")["url"] == "https://download.rockylinux.org/pub/rocky/9.7/isos/x86_64/Rocky-9.7-x86_64-minimal.iso"
    assert libfetch.address("oraclelinux", "Boot ISO", "10.3")["url"] == "https://yum.oracle.com/ISOS/OracleLinux/OL10/u3/x86_64/OracleLinux-R10-U3-x86_64-boot.iso"


def test_the_disk_image_and_the_isos_of_oracle_linux(admin, monkeypatch):
    """Jerem, 23 December 2026, 20:03: "you didn't provide oracle linux release qcow image\"."""
    import hashlib

    good, at = b"qcow2 of Oracle" * 9, "https://yum.oracle.com/templates/OracleLinux/OL10/u1/x86_64/OL10U1_x86_64-kvm-b291.qcow2"
    page = f'<a href="{at}">x</a><a href="{at.replace("10", "9").replace("U1", "U8").replace("u1", "u8")}">y</a><tt>{"1" * 64}</tt><tt>{hashlib.sha256(good).hexdigest()}</tt>'.encode()
    monkeypatch.setattr(libfetch, "INLINE", True)
    pages = {libfetch.OL_IMAGES: page, at: good}
    monkeypatch.setattr(libfetch, "CLIENT", internet(pages))
    r = ask(admin, "oraclelinux", "Cloud disk image").json()
    assert [m["best"] for m in r["majors"]] == ["10.1", "9.8"]
    get = lambda what, v: admin.post("/api/library/fetch", json={"form": {"product": "oraclelinux", "what": what, "version": v}})
    
    def last():
        with db.session() as s:
            return s.scalars(select(LibraryFile).order_by(LibraryFile.at.desc())).first()

    assert get("Cloud disk image", "10.1").status_code == 200
    x = last()
    assert (x.name, x.kind, x.state, x.url, x.meta["sum"]) == ("OL10U1_x86_64-kvm-b291.qcow2", "Disk image", "kept", at, "published on yum.oracle.com") and "first" not in x.meta
    get("Cloud disk image", "10.9")
    assert last().state == "refused" and "no disk image of version 10.9" in last().meta["why"]
    pages[at] = b"changed on the way"
    get("Cloud disk image", "10.1")
    assert last().state == "refused" and "nothing was kept" in last().meta["why"]
    iso = libfetch.address("oraclelinux", "DVD ISO", "10.3")
    pages |= {iso["url"]: b"iso", iso["sums"]: f"{hashlib.sha256(b'iso').hexdigest()}  OracleLinux-R10-U3-x86_64-dvd.iso".encode()}
    get("DVD ISO", "10.3")
    assert last().state == "kept" and last().meta["sum"] == "published on linux.oracle.com"
    boot = libfetch.address("oraclelinux", "Boot ISO", "10.3")
    pages[boot["url"]] = b"boot"
    get("Boot ISO", "10.3")
    assert last().state == "kept" and last().meta["first"]


def test_mongodb_and_the_other_server_of_mariadb():
    """Jerem, 23 December 2026, 20:04 and 20:05: a 403 of fastdl.mongodb.org, and "hasky.mariadb.org is not one of the project sites"."""
    a = libfetch.address("mongodb", "Program, Rocky Linux 9", "8.0.34")
    assert a["url"] == "https://fastdl.mongodb.org/linux/mongodb-linux-x86_64-rhel93-8.0.34.tgz" and a["sums"] == a["url"] + ".sha256"
    assert libfetch.allowed("https://hasky.mariadb.org/x") and libfetch.allowed("https://archive.mariadb.org/x")
    for bad in ("http://hasky.mariadb.org/x", "https://evilmariadb.org/x", "https://mariadb.org.evil.test/x", "https://a@hasky.mariadb.org/x"):
        with pytest.raises(Refused):
            libfetch.allowed(bad)


def test_a_listed_major_version_makes_every_minor_one_fine():
    """Jerem, 23 December 2026, 20:12: "8.0 is ok so 8.0.* also", "it is the same for most packages"."""
    says = libversions._says
    for product, v in (("mongodb", "8.0.38"), ("mysql", "8.4.10"), ("mysql", "8.4.3"), ("haproxy", "3.4.10"), ("etcd", "3.6.20"), ("postgresql", "18.9"), ("patroni", "4.1.6"), ("mariadb", "11.8.10"), ("keepalived", "2.4.9")):
        assert says(product, v) == "major", (product, v)
    assert (says("mongodb", "8.0.34"), says("mongodb", "8.2.1"), says("haproxy", "3.5.1"), says("postgresql", "19.0"), says("pgvector", "0.8.1"), says("terraform", "1.14.3")) == ("yes", "no", "no", "no", "no", "")
    assert (libversions.tested("mongodb", "8.0"), libversions.tested("mariadb", "10.11"), libversions.tested("haproxy", "3.5")) == ("8.0.34", "", "")
