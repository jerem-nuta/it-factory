"""2.6g: files of the Software library fetched from the sites of their own projects, through the proxy of the lab, only when a person presses Fetch.

Vendor files (Oracle, SQL Server, Windows Server, VirtIO) are never fetched: they ask for an account and an agreement. The address of a version is
proposed from the site of its project and shown before anything leaves the lab; only the sites below are called. The file is compared with the
SHA-256 published beside it. A project that publishes none: the one pasted by the person, or "as first seen", said so in the list.
"""

import datetime as dt
import re
import threading
from urllib.parse import urljoin, urlsplit

import httpx
from sqlalchemy import select

from . import db, library, tasks, web
from .core import Ctx, Stop, record
from .net import Refused
from .tables import LibraryFile, new_id

SITES = {  # the only names called; a redirect elsewhere is refused
    "ftp.postgresql.org": "PostgreSQL",
    "cdn.mysql.com": "MySQL",
    "dev.mysql.com": "MySQL",
    "archive.mariadb.org": "MariaDB",
    "hasky.mariadb.org": "MariaDB: its archive sends there",  # 2.7b (Jerem, 20:05)
    "fastdl.mongodb.org": "MongoDB",
    "github.com": "etcd, pgvector, pgBackRest, OpenTofu",
    "codeload.github.com": "GitHub's archives",
    "objects.githubusercontent.com": "GitHub's files",
    "release-assets.githubusercontent.com": "GitHub's files",
    "download.osgeo.org": "PostGIS, GEOS, PROJ, GDAL",
    "pypi.org": "Patroni, Ansible",
    "files.pythonhosted.org": "Patroni, Ansible",
    "www.haproxy.org": "HAProxy",
    "raw.githubusercontent.com": "HAProxy, its versions",
    "www.keepalived.org": "Keepalived",
    "download.rockylinux.org": "Rocky Linux",
    "dl.rockylinux.org": "Rocky Linux",
    "yum.oracle.com": "Oracle Linux",
    "linux.oracle.com": "Oracle Linux",
    "releases.ubuntu.com": "Ubuntu",
    "cloud-images.ubuntu.com": "Ubuntu",
    "releases.hashicorp.com": "Terraform, Packer",  # 2.6j
    "dl.k8s.io": "kubectl",
    "cdn.dl.k8s.io": "kubectl",
    "get.helm.sh": "Helm",
}
# product: [(what, address, where its SHA-256 is)]. {v} the version, {m} its first two numbers, {a} its first number
OL_IMAGES = "https://yum.oracle.com/oracle-linux-templates.html"  # the images and their SHA-256; the number of the build is in the name of each file
OL_SUMS = "https://linux.oracle.com/security/gpg/checksum/OracleLinux-R{a}-U{b}-Server-x86_64.checksum"
KNOWN: dict[str, list[tuple[str, str, str]]] = {
    "postgresql": [("Source", "https://ftp.postgresql.org/pub/source/v{v}/postgresql-{v}.tar.bz2", "{url}.sha256")],
    "mysql": [("Source", "https://cdn.mysql.com/Downloads/MySQL-{m}/mysql-{v}.tar.gz", "")],
    "mariadb": [("Source", "https://archive.mariadb.org/mariadb-{v}/source/mariadb-{v}.tar.gz", "https://archive.mariadb.org/mariadb-{v}/source/sha256sums.txt")],
    "mongodb": [  # 2.7b (Jerem, 20:04: a 403): MongoDB puts no source archive on fastdl.mongodb.org any more (SERVER-92955). Its programs are what a golden image takes
        ("Program, Rocky Linux 9", "https://fastdl.mongodb.org/linux/mongodb-linux-x86_64-rhel93-{v}.tgz", "{url}.sha256"),
        ("Program, Ubuntu 24.04", "https://fastdl.mongodb.org/linux/mongodb-linux-x86_64-ubuntu2404-{v}.tgz", "{url}.sha256"),
        ("Source", "https://github.com/mongodb/mongo/archive/refs/tags/r{v}.tar.gz", ""),
    ],
    "pgvector": [("Source", "https://github.com/pgvector/pgvector/archive/refs/tags/v{v}.tar.gz", "")],
    "postgis": [
        ("PostGIS", "https://download.osgeo.org/postgis/source/postgis-{v}.tar.gz", ""),
        ("GEOS", "https://download.osgeo.org/geos/geos-{v}.tar.bz2", ""),
        ("PROJ", "https://download.osgeo.org/proj/proj-{v}.tar.gz", ""),
        ("GDAL", "https://download.osgeo.org/gdal/{v}/gdal-{v}.tar.xz", ""),
    ],
    "patroni": [("Python package", "pypi:patroni", "pypi")],
    "etcd": [
        ("Release file", "https://github.com/etcd-io/etcd/releases/download/v{v}/etcd-v{v}-linux-amd64.tar.gz", "https://github.com/etcd-io/etcd/releases/download/v{v}/SHA256SUMS")
    ],
    "haproxy": [("Source", "https://www.haproxy.org/download/{m}/src/haproxy-{v}.tar.gz", "{url}.sha256")],
    "keepalived": [("Source", "https://www.keepalived.org/software/keepalived-{v}.tar.gz", "")],
    "pgbackrest": [("Source", "https://github.com/pgbackrest/pgbackrest/archive/release/{v}.tar.gz", "")],
    # 2.6j, the command line tools
    "ansible": [("Python package", "pypi:ansible-core", "pypi")],
    "opentofu": [
        (
            "Program",
            "https://github.com/opentofu/opentofu/releases/download/v{v}/tofu_{v}_linux_amd64.zip",
            "https://github.com/opentofu/opentofu/releases/download/v{v}/tofu_{v}_SHA256SUMS",
        )
    ],
    "terraform": [("Program", "https://releases.hashicorp.com/terraform/{v}/terraform_{v}_linux_amd64.zip", "https://releases.hashicorp.com/terraform/{v}/terraform_{v}_SHA256SUMS")],
    "packer": [("Program", "https://releases.hashicorp.com/packer/{v}/packer_{v}_linux_amd64.zip", "https://releases.hashicorp.com/packer/{v}/packer_{v}_SHA256SUMS")],
    "kubectl": [("Program", "https://dl.k8s.io/release/v{v}/bin/linux/amd64/kubectl", "{url}.sha256")],
    "helm": [("Program", "https://get.helm.sh/helm-v{v}-linux-amd64.tar.gz", "{url}.sha256sum")],
    "rocky": [
        ("DVD ISO", "https://download.rockylinux.org/pub/rocky/{v}/isos/x86_64/Rocky-{v}-x86_64-dvd.iso", "https://download.rockylinux.org/pub/rocky/{v}/isos/x86_64/CHECKSUM"),
        # 2.7b (Jerem, 23 December 2026, 20:01): "You can use maybe minimal install also and not dvd no ?"
        ("Minimal ISO", "https://download.rockylinux.org/pub/rocky/{v}/isos/x86_64/Rocky-{v}-x86_64-minimal.iso", "https://download.rockylinux.org/pub/rocky/{v}/isos/x86_64/CHECKSUM"),
        ("Cloud disk image", "https://download.rockylinux.org/pub/rocky/{a}/images/x86_64/Rocky-{a}-GenericCloud-Base.latest.x86_64.qcow2", "{url}.CHECKSUM"),
    ],
    "oraclelinux": [
        ("Cloud disk image", "oracle:OL{a}U{b}_x86_64-kvm", OL_IMAGES),  # 2.7b (Jerem, 20:03): "you didn't provide oracle linux release qcow image"
        ("DVD ISO", "https://yum.oracle.com/ISOS/OracleLinux/OL{a}/u{b}/x86_64/OracleLinux-R{a}-U{b}-x86_64-dvd.iso", OL_SUMS),
        ("Boot ISO", "https://yum.oracle.com/ISOS/OracleLinux/OL{a}/u{b}/x86_64/OracleLinux-R{a}-U{b}-x86_64-boot.iso", OL_SUMS),  # its packages come from the network
    ],
    "ubuntu": [
        ("Server ISO", "https://releases.ubuntu.com/{v}/ubuntu-{v}-live-server-amd64.iso", "https://releases.ubuntu.com/{v}/SHA256SUMS"),
        (
            "Cloud disk image",
            "https://cloud-images.ubuntu.com/releases/{m}/release/ubuntu-{m}-server-cloudimg-amd64.img",
            "https://cloud-images.ubuntu.com/releases/{m}/release/SHA256SUMS",
        ),
    ],
}
VERSION = re.compile(r"^\d{1,4}(\.\d{1,4}){0,3}$")
# 2.6j (Jerem, 22 December 2026, 19:03: "18" for PostgreSQL, and a 404): a version as each project writes it. A shorter one has no file.
LIKE = {
    "nkp": "2.19.0", "postgresql": "18.6", "mysql": "8.4.5", "mariadb": "11.8.4", "mongodb": "8.0.34", "pgvector": "0.8.1", "postgis": "3.6.1", "patroni": "4.1.5",
    "etcd": "3.6.14", "haproxy": "3.4.6", "keepalived": "2.4.3", "pgbackrest": "2.59.0", "ansible": "2.20.1", "opentofu": "1.11.2", "terraform": "1.14.3",
    "packer": "1.14.3", "kubectl": "1.35.0", "helm": "4.0.4", "rocky": "9.7", "oraclelinux": "9.6", "ubuntu": "24.04",
}
MOVED = (  # a version that is not the newest goes to the archive of its project: the same path there
    ("https://download.rockylinux.org/pub/rocky/", "https://dl.rockylinux.org/vault/rocky/"),
    ("https://cdn.mysql.com/Downloads/MySQL-", "https://cdn.mysql.com/archives/mysql-"),
)
INLINE = False  # tests
CLIENT = None  # tests: a client of a pretended Internet


def address(product: str, what: str, version: str) -> dict:
    """The address of this version on the site of its project, and where its SHA-256 is. Nothing is called."""
    if product not in KNOWN:
        raise Stop(400, "This product is uploaded only: its vendor asks for an account and an agreement.")
    if not VERSION.match(version):
        raise Stop(400, f"Type the version, such as {LIKE.get(product, '18.6')}.")
    n = version.split(".")
    if len(n) < (2 if product == "pgbackrest" else len(LIKE[product].split("."))):  # pgBackRest: 2.55, then 2.56.0
        raise Stop(400, f"Type the full version, such as {LIKE[product]}: {library.PRODUCTS[product]['label']} has no file called only {version}.")
    words = {"v": version, "a": n[0], "b": n[1] if len(n) > 1 else "0", "m": ".".join(n[:2])}
    for label, url, sums in KNOWN[product]:
        if label == what or len(KNOWN[product]) == 1:
            url = url.format(**words)
            return {"what": label, "url": url, "sums": sums.format(**words, url=url) if sums else ""}
    raise Stop(400, "Choose the file.")


def allowed(url: str, also: str = "") -> str:
    """An address of one of the sites, over HTTPS; else a refusal. also: the domain of a vendor, for the download of a person who signed in there."""
    u = urlsplit(url)
    host = (u.hostname or "").lower()
    known = host in SITES or host.endswith(".mariadb.org") or bool(also and host.endswith("." + also))  # its archive sends to one of its own servers, and the name of that one changes
    if u.scheme == "http" and known:
        raise Refused(f"{u.hostname} sends to an address without HTTPS, so nothing was read. Download the file on your PC, compare its SHA-256, then use Upload.")
    if u.scheme != "https" or u.username or (u.port or 443) != 443 or not known:
        raise Refused(f"{u.hostname or url[:60]} is not one of the project sites of the library.")
    return url


def client(s) -> httpx.Client:
    """Calls to the project sites go through the proxy set in Administration, Software library."""
    if CLIENT is not None:
        return CLIENT(s)
    proxy = library.rules(s)["proxy"]
    return httpx.Client(
        verify=web.tls(web.published_cas(s)),
        timeout=httpx.Timeout(30, read=120),
        follow_redirects=False,
        trust_env=False,
        proxy=proxy or None,
        headers={"User-Agent": "IT-Factory-library"},
    )


def _open(cl: httpx.Client, url: str, also: str = "", auth: str = "") -> httpx.Response:
    """A streamed answer, its redirects followed one by one, each on a known site. auth goes to the first site only, never to where it sends."""
    first = urlsplit(url).hostname
    for _ in range(6):
        h = {"Authorization": auth} if auth and urlsplit(url).hostname == first else {}
        r = cl.send(cl.build_request("GET", allowed(url, also), headers=h), stream=True)
        if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
            url = urljoin(url, r.headers["location"])
            r.close()
            continue
        if r.status_code != 200:
            r.close()
            old = next((b + url[len(a):] for a, b in MOVED if url.startswith(a)), "")
            if r.status_code in (403, 404) and old:
                url = old
                continue
            raise Refused(f"{urlsplit(url).hostname} answered {r.status_code} for {urlsplit(url).path[-120:]}: this version may not exist, or its address changed.")
        return r
    raise Refused("Too many redirections.")


def _text(cl: httpx.Client, url: str, most: int = 3_000_000) -> str:
    r = _open(cl, url)
    try:
        got = b""
        for piece in r.iter_bytes():
            got += piece
            if len(got) > most:
                raise Refused(f"{urlsplit(url).path[-80:]} is too big to be a list of SHA-256.")
        return got.decode(errors="replace")
    finally:
        r.close()


def sum_in(text: str, name: str) -> str:
    """The SHA-256 of a file in what its project publishes: "sum  name", "sum *name", "SHA256 (name) = sum", or the sum alone."""
    for line in text.splitlines():
        m = re.search(r"\b([0-9a-fA-F]{64})\b", line)
        if m and re.search(rf"(^|[\s*(/]){re.escape(name)}($|[\s)])", line):
            return m.group(1).lower()
    every = re.findall(r"\b[0-9a-fA-F]{64}\b", text)
    return every[0].lower() if len(every) == 1 else ""


def _kind(product: str, what: str) -> str:
    """The kind of file, in the words of the library."""
    if what.startswith("Program,"):
        return "Program"
    return what if what in library.PRODUCTS[product]["kinds"] else "ISO" if "ISO" in what else "Disk image" if "image" in what else "Source"


def start(c: Ctx, f: dict) -> str:
    """Fetch one file. Gives the id of the task."""
    library.boss(c)
    p, what, v = str(f.get("product") or ""), str(f.get("what") or ""), str(f.get("version") or "").strip()
    a = address(p, what, v)
    url, sha = str(f.get("url") or a["url"]).strip(), str(f.get("sha") or "").strip().lower()
    if sha and not library.SHA.match(sha):
        raise Stop(400, "A SHA-256 has 64 characters, 0 to 9 and a to f.")
    if not url.startswith(("pypi:", "oracle:")):
        try:
            allowed(url)
        except Refused as e:
            raise Stop(400, str(e)) from None
    d = library.disk()
    if not d["ok"]:
        raise Stop(503, d["why"])
    x = LibraryFile(
        id=new_id(),
        product=p,
        version=v,
        kind=_kind(p, a["what"]),
        platform="",
        name=(url.removeprefix("oracle:") if url.startswith("oracle:") else url.rsplit("/", 1)[-1] or p)[:200],
        size=0,
        sha=sha,
        state="part",
        server=tasks.me(),
        way="fetch",
        url=url,
        by=c.me,
        meta={"sums": a["sums"] if url == a["url"] else ""},
    )
    c.s.add(x)
    c.s.flush()
    c.audit("Library fetch started", f"{library.PRODUCTS[p]['label']} {v}", url)
    tid = tasks.begin(c.s, "library", x.id, f"Fetch {library.PRODUCTS[p]['label']} {v}", by=c.me, by_name=c.name)
    c.s.commit()
    if INLINE:
        run(tid, x.id)
    else:
        threading.Thread(target=run, args=(tid, x.id), daemon=True).start()
    return tid


def _name(url: str, version: str, product: str, head: httpx.Headers) -> str:
    """The name of the file: the one its site gives, or that of the address. GitHub's archives are called v0.8.1.tar.gz: the product goes before."""
    m = re.search(r'filename="?([^";]+)"?', head.get("content-disposition", ""))
    name = m.group(1) if m else urlsplit(url).path.rsplit("/", 1)[-1]
    name = name.split("/")[-1]
    if re.match(r"^v?\d", name):
        name = f"{product}-{name}"
    return name if library.NAME.match(name) else f"{product}-{version}"


def run(tid: str, fid: str, vendor: tuple[str, str, str] | None = None) -> None:
    """The fetch: the SHA-256 published first, then the file, compared as it comes in.

    vendor (2.7b): (address, authorization, domain) of a download that a person was given by Oracle. They stay in memory: the row keeps the plain address.
    """
    w = tasks.Work(tid)
    with db.session() as s:
        x = s.get(LibraryFile, fid)
        cl = client(s)
        s.expunge(x)
    url, want, why, p = x.url, x.sha, "given by who fetched it" if x.sha else "", library.path(x)
    among: set[str] = set()  # Oracle: the SHA-256 its page gives for its images, the one of this file must be there
    try:
        with cl:
            if url.startswith("pypi:"):
                import json

                doc = json.loads(_text(cl, f"https://pypi.org/pypi/{url[5:]}/{x.version}/json"))
                one = next((u for u in doc.get("urls", []) if u.get("packagetype") == "bdist_wheel"), None) or next(iter(doc.get("urls", [])), None)
                if not one:
                    raise Refused("PyPI has no file for this version.")
                url, want, why = one["url"], one["digests"]["sha256"], "published on pypi.org"
            elif url.startswith("oracle:"):
                page = _text(cl, OL_IMAGES)
                m = re.search(rf"https://yum\.oracle\.com/templates/OracleLinux/[\w/]+/{re.escape(url[7:])}-b\d+\.qcow2", page)
                if not m:
                    raise Refused(f"Oracle has no disk image of version {x.version} now: see the versions of the list.")
                url = m[0]
                among = {v.lower() for v in re.findall(r"\b[0-9a-fA-F]{64}\b", page)}
                if not want and not among:
                    raise Refused("The page of Oracle gives no SHA-256 any more: nothing was fetched.")
                why = why or "published on yum.oracle.com"
            elif not want and x.meta.get("sums"):
                one = urlsplit(url).path.rsplit("/", 1)[-1]
                try:
                    said = _text(cl, x.meta["sums"])
                    want = sum_in(said, one) if one in said or x.product != "oraclelinux" else ""
                except Refused:
                    if x.product != "oraclelinux":
                        raise
                if not want and x.product != "oraclelinux":  # Oracle does not have this file for every release: then it is kept as first seen, and the list says so
                    raise Refused(f"{urlsplit(x.meta['sums']).path[-100:]} does not hold the SHA-256 of this file.")
                why = f"published on {urlsplit(x.meta['sums']).hostname}" if want else ""
            r = _open(cl, *(vendor[0], vendor[2], vendor[1]) if vendor else (url,))
            try:
                name, total = x.name if vendor else _name(url, x.version, x.product, r.headers), int(r.headers.get("content-length") or 0)
                if vendor and "html" in r.headers.get("content-type", ""):
                    raise Refused("Oracle answered with a page, not with the file: the token or the script has ended. Take new ones on its site.")
                room = library.disk()["free"] - 2 * 1024**3
                if total > min(room, library.BIGGEST):
                    raise Refused(f"Not enough room: this file needs {total / 1e9:.1f} GB.")
                import hashlib

                h, n = hashlib.sha256(), 0
                with open(p, "wb") as out:
                    for piece in r.iter_bytes(1 << 20):
                        h.update(piece)
                        out.write(piece)
                        n += len(piece)
                        if n > min(room, library.BIGGEST):
                            raise Refused("Not enough room on the disk of the library.")
                        w.count(n, total or None)
                        if w.stop:
                            raise Refused("Stopped.")
            finally:
                r.close()
        got = h.hexdigest()
        if total and n != total:
            raise Refused("The file came cut: press Fetch again.")
        if (want and got != want) or (among and not want and got not in among):
            raise Refused(f"Its SHA-256 is not the one {why}: nothing was kept. Do not use this file.")
        with db.session() as s:
            same = s.scalars(select(LibraryFile).where(LibraryFile.sha == got, LibraryFile.state.in_(("kept", "retired")))).first()
            if same is not None:
                raise Refused(f"This file is in the library already: {same.name}.")
            x = s.get(LibraryFile, fid)
            x.name, x.size, x.sha, x.url = name, n, got, url
            no = "not compared with the SHA-256 of its page" if vendor else "this project publishes no SHA-256"
            seen = f"as first seen on {urlsplit(url).hostname}, {dt.date.today():%-d %B %Y}: {no}"
            x.meta = {"sum": why or seen} | ({} if want or among else {"first": True})
            library.keep(s, x)
            record(s, x.by, "", "Library file kept", name, f"{library.PRODUCTS[x.product]['label']} {x.version}, SHA-256 {got[:16]}… {x.meta['sum']}")
            s.commit()
        w.end("done", f"{name} is kept.")
    except Exception as e:
        said = str(e) if isinstance(e, Refused) else web.why(e) if isinstance(e, httpx.HTTPError) else f"{type(e).__name__}"
        p.unlink(missing_ok=True)
        with db.session() as s:
            x = s.get(LibraryFile, fid)
            if x is not None:
                x.state, x.meta = "refused", {"why": said[:300]}
                record(s, x.by, "", "Library fetch failed", f"{library.PRODUCTS[x.product]['label']} {x.version}", said[:300])
            s.commit()
        w.end("failed", said[:300])
