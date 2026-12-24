"""2.6g: the Software library: vendor files, sources, ISOs and disk images, checked before they are kept (samples 1 to 3 and 6 of 2.6g).

Jerem, 22 December 2026, 09:12: "prepare a registry to download and store third party tools like oracle , patches, sql iso"; 10:43: MariaDB,
MongoDB and PostgreSQL "sources based deployment"; 11:11 and 11:12: qcow2, Windows Server and Linux ISOs.

A file comes in by parts of PART bytes, each written at its place, so an upload goes on after a cut. Its SHA-256 is computed once it is whole and
compared with the one its vendor or project gives: another one, and nothing is kept. A file kept is never changed: retired (hidden from what is
new, still there for what uses it), then deleted when nothing uses it. The bytes are in config.LIBRARY_DIR, under the id of the row, on the
server that took them. A download is for a person who sees the product, or for a link: one file, some hours, its token kept as a SHA-256 only.
"""

import datetime as dt
import hashlib
import os
import pathlib
import re
import secrets
import shutil
import threading

from sqlalchemy import delete, select, update

from . import config, db, menus, tasks
from .core import Ctx, Stop, get_setting, put_setting, record
from .tables import LibraryFile, LibraryLink, new_id, now

KEY = "library"  # the setting of Administration, Software library
PART = 16 * 1024 * 1024
BIGGEST = 200 * 1024**3  # one file: 200 GB
INLINE = False  # tests: the SHA-256 in the request instead of a thread
SHA = re.compile(r"^[0-9a-f]{64}$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+~()-]{0,199}$")
WORD = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._+()/-]{0,59}$")
# 2.7b (Jerem, 23 December 2026, 20:54): "a different view for the registry : distributions (isos, qcow,ova) with different system (family linux redhat,
# oracle linux, rocky linux, ubuntu, microsoft ), and applications (family based : database (oracle, postgresql, ...) third party apps etc ..."
DISTROS = {"redhat": "Red Hat family", "debian": "Ubuntu", "microsoft": "Microsoft", "lab": "Made in the lab"}
FAMILIES = {"db": "Databases", "part": "Database extensions and high availability", "nutanix": "Nutanix", "cli": "Command line tools", "third": "Third party applications"}
GROUPS = DISTROS | FAMILIES
BUSL = "Business Source License: read what it allows. OpenTofu runs the same files, under an open source licence."
ORACLE, MICROSOFT, REDHAT = "Lab use, under your Oracle agreement.", "Lab use, under your Microsoft agreement.", "Lab use, under your Red Hat subscription."

ORACLES = ("oracle", "oraclegrid")
# label, group, what it is, kinds (the first is proposed), note said before a download, open: every person with the menu sees it from the start
PRODUCTS: dict[str, dict] = {
    "oracle": {
        "label": "Oracle Database",
        "group": "db",
        "about": "Installers, release updates, OPatch, OJVM",
        "kinds": ["Release update", "Installer", "OPatch", "OJVM", "One-off patch"],
        "note": ORACLE,
    },
    # 2.7b (Jerem, 23 December 2026, 21:21): "in oracle you have oracle database and oracle grid infrastructure also"
    "oraclegrid": {
        "label": "Oracle Grid Infrastructure",
        "group": "db",
        "about": "For ASM and RAC: installers, release updates, OPatch",
        "kinds": ["Installer", "Release update", "OPatch", "One-off patch"],
        "note": ORACLE,
    },
    "sqlserver": {"label": "SQL Server", "group": "db", "about": "ISOs and cumulative updates", "kinds": ["ISO", "Cumulative update"], "note": MICROSOFT},
    "windows": {"label": "Windows Server", "group": "microsoft", "about": "ISOs", "kinds": ["ISO", "Disk image", "OVA"], "note": MICROSOFT},
    "virtio": {"label": "Nutanix VirtIO", "group": "nutanix", "about": "The drivers of Windows on AHV", "kinds": ["ISO", "Installer"], "note": ""},
    # 2.7a (Jerem, 23 December 2026, 11:58: "CAN we add the nkp cli directly on the factory ?"): kept here first, run by IT Factory in 2.7b
    "nkp": {
        "label": "Nutanix Kubernetes Platform",
        "group": "nutanix",
        "about": "The program nkp, its bundle without internet, the image of the nodes",
        "kinds": ["Program", "Bundle", "Disk image"],
        "note": "Lab use, under your Nutanix agreement.",
    },
    "postgresql": {"label": "PostgreSQL", "group": "db", "about": "Source archives", "kinds": ["Source"], "note": "", "open": True},
    "mysql": {"label": "MySQL", "group": "db", "about": "Source archives", "kinds": ["Source"], "note": "", "open": True},
    "mariadb": {"label": "MariaDB", "group": "db", "about": "Source archives", "kinds": ["Source"], "note": "", "open": True},
    "mongodb": {"label": "MongoDB", "group": "db", "about": "Its programs, as MongoDB builds them, and source archives", "kinds": ["Program", "Source", "Tools"], "note": "", "open": True},
    "pgvector": {"label": "pgvector", "group": "part", "about": "Vectors for AI", "kinds": ["Source"], "note": "", "open": True},
    "postgis": {"label": "PostGIS", "group": "part", "about": "With GEOS, PROJ and GDAL", "kinds": ["Source"], "note": "", "open": True},
    "patroni": {"label": "Patroni", "group": "part", "about": "With its Python packages", "kinds": ["Python package"], "note": "", "open": True},
    "etcd": {"label": "etcd", "group": "part", "about": "Its official release file", "kinds": ["Release file"], "note": "", "open": True},
    "haproxy": {"label": "HAProxy", "group": "part", "about": "Source archives", "kinds": ["Source"], "note": "", "open": True},
    "keepalived": {"label": "Keepalived", "group": "part", "about": "Source archives", "kinds": ["Source"], "note": "", "open": True},
    "pgbackrest": {"label": "pgBackRest", "group": "part", "about": "Backups to Nutanix Objects", "kinds": ["Source"], "note": "", "open": True},
    "rhel": {"label": "Red Hat Enterprise Linux", "group": "redhat", "about": "Upload only: its site asks for an account", "kinds": ["ISO", "Disk image", "OVA"], "note": REDHAT},
    "rocky": {"label": "Rocky Linux", "group": "redhat", "about": "DVD and minimal ISOs, cloud disk images", "kinds": ["ISO", "Disk image", "OVA"], "note": "", "open": True},
    "oraclelinux": {"label": "Oracle Linux", "group": "redhat", "about": "For Oracle Database", "kinds": ["ISO", "Disk image", "OVA"], "note": "", "open": True},
    "ubuntu": {"label": "Ubuntu Server", "group": "debian", "about": "ISOs, cloud disk images", "kinds": ["ISO", "Disk image", "OVA"], "note": "", "open": True},
    "golden": {"label": "Golden images", "group": "lab", "about": "The images made in the lab", "kinds": ["Disk image", "OVA"], "note": ""},
    # 2.6j, the command line tools of DevOps tools
    "ansible": {"label": "Ansible", "group": "cli", "about": "ansible-core, a Python package", "kinds": ["Python package"], "note": "", "open": True},
    "opentofu": {"label": "OpenTofu", "group": "cli", "about": "Runs Terraform files, open source", "kinds": ["Program"], "note": "", "open": True},
    "terraform": {"label": "Terraform", "group": "cli", "about": "HashiCorp's own program", "kinds": ["Program"], "note": BUSL, "open": True},
    "packer": {"label": "Packer", "group": "cli", "about": "Builds images", "kinds": ["Program"], "note": BUSL, "open": True},
    "kubectl": {"label": "kubectl", "group": "cli", "about": "Kubernetes from the command line", "kinds": ["Program"], "note": "", "open": True},
    "helm": {"label": "Helm", "group": "cli", "about": "Charts of Kubernetes", "kinds": ["Program", "Chart"], "note": "", "open": True},
    "other": {"label": "Other", "group": "third", "about": "Anything else", "kinds": ["File", "ISO", "Disk image", "Source"], "note": ""},
}
IMAGES = (".iso", ".qcow2", ".img", ".raw", ".vmdk")  # what a Prism Central takes
DEFAULTS = {"hours": 6, "keep": 3, "warn": 80, "proxy": "", "products": {}, "apps": {}}


def rules(s) -> dict:
    """The setting: hours of a link, updates kept of each version, the warning of the disk, the proxy, and by product who sees it and its note."""
    r = DEFAULTS | get_setting(s, KEY, {})
    _own(r["apps"])
    return r


OWN = "app-"  # the key of an application that the lab added begins with it


def _own(apps: dict) -> None:
    """2.7b: the applications that the lab added are products like the others, in this process too. They are in the setting, read at each request of the library."""
    for k in [k for k in PRODUCTS if k.startswith(OWN) and k not in apps]:
        PRODUCTS.pop(k, None)
    for k, a in apps.items():
        if k not in PRODUCTS:
            PRODUCTS[k] = {"label": a["label"], "group": a["group"], "about": "Added by the lab", "kinds": ["Installer", "Program", "Source", "Patch", "ISO", "Disk image", "OVA", "File"], "note": ""}


def groups(r: dict) -> dict[str, str]:
    """The families: those of IT Factory, then those the lab typed."""
    return GROUPS | {a["group"]: a["family"] for a in r["apps"].values() if a["group"] not in GROUPS}


def add_app(c: Ctx, f: dict) -> str:
    """An application of the lab, in a family that is there or a new one. Gives its key. Activity: "Library application added"."""
    boss(c)
    name, fam = (" ".join(str(f.get(k) or "").split()) for k in ("label", "family"))
    if not WORD.match(name) or not WORD.match(fam):
        raise Stop(400, "Type a name and a family: letters, digits and spaces, 60 at most.")
    r = rules(c.s)
    if any(p["label"].lower() == name.lower() for p in PRODUCTS.values()):
        raise Stop(409, f"{name} is in the library already.")
    if len(r["apps"]) >= 200:
        raise Stop(400, "200 applications at most.")
    known = groups(r)
    g = next((k for k, x in known.items() if x.lower() == fam.lower() and k not in DISTROS), "") or "f-" + new_id()[:12]
    k = OWN + new_id()[:16]
    put_setting(c.s, KEY, {x: r[x] for x in DEFAULTS} | {"apps": r["apps"] | {k: {"label": name, "group": g, "family": known.get(g, fam)}}})
    c.audit("Library application added", name, known.get(g, fam))
    return k


def drop_app(c: Ctx, k: str) -> None:
    """Take an application of the lab off the list, when it has no file. Activity: "Library application removed"."""
    boss(c)
    r = rules(c.s)
    if k not in r["apps"]:
        raise Stop(404, "This application was not added by the lab.")
    if c.s.scalars(select(LibraryFile.id).where(LibraryFile.product == k, LibraryFile.state != "refused")).first():
        raise Stop(409, "It still has files: retire and delete them first.")
    c.s.execute(delete(LibraryFile).where(LibraryFile.product == k))
    put_setting(c.s, KEY, {x: r[x] for x in DEFAULTS} | {"apps": {x: v for x, v in r["apps"].items() if x != k}})
    c.audit("Library application removed", r["apps"][k]["label"])


def _as(r: dict, product: str) -> str:
    """Grid Infrastructure follows the rights and the note of Oracle Database, where it was until 2.7b, until an admin gives it its own."""
    return "oracle" if product == "oraclegrid" and product not in r["products"] else product


def note(r: dict, product: str) -> str:
    """What is said before a download of this product."""
    return str((r["products"].get(_as(r, product)) or {}).get("note", PRODUCTS[product]["note"]))


def seen_by(r: dict, product: str) -> list[str]:
    """The AD groups that see it ("*": every person with the menu). Who manages the library sees everything."""
    return list((r["products"].get(_as(r, product)) or {}).get("groups", ["*"] if PRODUCTS[product].get("open") else []))


def sees(c: Ctx, product: str, r: dict | None = None) -> bool:
    """Whether this person sees this product."""
    if product not in PRODUCTS:
        return False
    if menus.manages(c, "library"):
        return True
    who = seen_by(r or rules(c.s), product)
    mine = {g.partition("|")[2].lower() for g in c.groups}
    return "*" in who or any(g.lower() in mine for g in who)


def boss(c: Ctx) -> None:
    """Only who manages the library goes on."""
    if not menus.manages(c, "library"):
        raise Stop(403, "Only who manages the Software library can do this.")
    rules(c.s)  # 2.7b: the applications of the lab are known to this process


# ---------- the folder


def folder() -> pathlib.Path:
    """The folder of the files."""
    return pathlib.Path(config.LIBRARY_DIR)


def path(x: LibraryFile) -> pathlib.Path:
    """Where the bytes of a file are: a name made of its id only, never of what a person typed."""
    if not re.fullmatch(r"[0-9a-f]{16,32}", x.id):
        raise Stop(400, "This file has no valid id.")
    return folder() / (x.id + ("" if x.state in ("kept", "retired") else ".part"))


def disk() -> dict:
    """The room of the disk of the library, and what is wrong with the folder, if anything."""
    f = folder()
    if not f.is_dir():
        return {
            "ok": False,
            "why": f"The folder {f} is not there: docker-compose.yml of this version gives it (Kubernetes: library.size in the values of Helm).",
            "total": 0,
            "free": 0,
            "used": 0,
        }
    if not os.access(f, os.W_OK):
        return {
            "ok": False,
            "why": f"IT Factory cannot write in {f}: on the server, sudo chown 10001:10001 on the folder of LIBRARY_DIR (Kubernetes: library.size in the values of Helm).",
            "total": 0,
            "free": 0,
            "used": 0,
        }
    d = shutil.disk_usage(f)
    return {"ok": True, "why": "", "total": d.total, "free": d.free, "used": d.used}


def shared() -> bool:
    """2.7e: whether every server has the same folder (config.LIBRARY_SHARED): a file is then where each of them looks."""
    return config.LIBRARY_SHARED


def here():
    """The files whose bytes this server may read and write: its own, or all of them when the folder is shared. For a query."""
    from sqlalchemy import true

    return true() if shared() else LibraryFile.server == tasks.me()


def mine(x: LibraryFile) -> bool:
    """The same, for one file."""
    return shared() or x.server in ("", tasks.me())


def there(x: LibraryFile) -> str:
    """An empty text when this server holds the file whole, else why not."""
    if not mine(x):
        return f"It is on the server {x.server}."
    p = path(x)
    if p.is_file() and p.stat().st_size == x.size:
        return ""
    if shared() and x.server not in ("", tasks.me()):
        return f"Its bytes are not in the shared folder of the library, as {tasks.me()} sees it: is the folder mounted on this server? {x.server} received it."
    return "Its bytes are not on the disk any more: upload it again."


# ---------- what a file name says

RULES: list[tuple[str, str, str]] = [  # pattern on the name, product, kind
    (r"^p(?P<patch>6880880)_(?P<ver>\d+)_(?P<plat>[A-Za-z0-9-]+)\.zip$", "oracle", "OPatch"),  # 2.7e: the patch 6880880 of My Oracle Support is always OPatch
    (r"^p(?P<patch>\d{7,9})_(?P<ver>\d+)_(?P<plat>[A-Za-z0-9-]+)\.zip$", "oracle", "Release update"),
    (r"^LINUX\.X64_(?P<ver>\d{2})\d*_db_home\.zip$", "oracle", "Installer"),
    (r"^LINUX\.X64_(?P<ver>\d{2})\d*_grid_home\.zip$", "oraclegrid", "Installer"),
    (r"^V982068-01\.zip$", "oraclegrid", "Installer"),  # 2.7b: 19.3, as Oracle Software Delivery Cloud names it; the database is V982063
    (r"^V\d{6,8}-\d\d(?:_\dof\d)?\.zip$", "oracle", "Installer"),
    (r"^SQLServer(?P<ver>20\d\d)-KB(?P<patch>\d+)-x64\.exe$", "sqlserver", "Cumulative update"),
    (r"^(?:enu_)?sql_?server_(?P<ver>20\d\d).*\.iso$", "sqlserver", "ISO"),
    (r"^SQLServer(?P<ver>20\d\d).*\.iso$", "sqlserver", "ISO"),
    (r"^Nutanix-VirtIO-(?P<ver>[\d.]+\d)(?:-[a-z0-9]+)*\.(?:iso|msi)$", "virtio", "ISO"),
    (r"windows_server_(?P<ver>20\d\d).*\.iso$", "windows", "ISO"),
    (r"^nkp[-_]?air[-_]?gapped[-_]bundle_v?(?P<ver>[\d.]+\d)_.*\.tar\.gz$", "nkp", "Bundle"),
    (r"^nkp_v?(?P<ver>[\d.]+\d)_linux_(?P<plat>\w+?)\.tar\.gz$", "nkp", "Program"),
    (r"^nkp-(?:rocky|ubuntu|rhel)-.*\.(?:qcow2|img)$", "nkp", "Disk image"),
    (r"^postgresql-(?P<ver>[\d.]+\d)\.tar\.\w+$", "postgresql", "Source"),
    (r"^mysql-(?:boost-)?(?P<ver>[\d.]+\d)\.tar\.\w+$", "mysql", "Source"),
    (r"^mariadb-(?P<ver>[\d.]+\d)\.tar\.\w+$", "mariadb", "Source"),
    (r"^mongodb-database-tools-.*-(?P<ver>[\d.]+\d)\.\w+$", "mongodb", "Tools"),
    (r"^mongodb-linux-x86_64-\w+-(?P<ver>[\d.]+\d)\.tgz$", "mongodb", "Program"),
    (r"^mongo(?:db-src)?-r?(?P<ver>[\d.]+\d)\.tar\.\w+$", "mongodb", "Source"),
    (r"^pgvector-v?(?P<ver>[\d.]+\d)\.tar\.\w+$", "pgvector", "Source"),
    (r"^(?:postgis|geos|proj|gdal)-v?(?P<ver>[\d.]+\d)\.tar\.\w+$", "postgis", "Source"),
    (r"^etcd-v(?P<ver>[\d.]+\d)-linux-amd64\.tar\.gz$", "etcd", "Release file"),
    (r"^haproxy-(?P<ver>[\d.]+\d)\.tar\.gz$", "haproxy", "Source"),
    (r"^keepalived-(?P<ver>[\d.]+\d)\.tar\.gz$", "keepalived", "Source"),
    (r"^pgbackrest-(?:release-)?(?P<ver>[\d.]+\d)\.tar\.gz$", "pgbackrest", "Source"),
    (r"^patroni-(?P<ver>[\d.]+\d)[-.].*$", "patroni", "Python package"),
    (r"^Rocky-(?P<ver>[\d.]+\d)-x86_64.*\.iso$", "rocky", "ISO"),
    (r"^Rocky-(?P<ver>\d+)-GenericCloud.*\.qcow2$", "rocky", "Disk image"),
    (r"^rhel-(?:baseos-)?(?P<ver>\d+\.\d+).*\.iso$", "rhel", "ISO"),
    (r"^rhel-(?P<ver>\d+\.\d+).*\.(?:qcow2|img)$", "rhel", "Disk image"),
    (r"^rhel-(?P<ver>\d+\.\d+).*\.ova$", "rhel", "OVA"),
    (r"^Rocky-(?P<ver>[\d.]+\d).*\.ova$", "rocky", "OVA"),
    (r"^OL(?P<ver>\d+U\d+)_x86_64.*\.ova$", "oraclelinux", "OVA"),
    (r"^ubuntu-(?P<ver>\d\d\.\d\d)-.*\.ova$", "ubuntu", "OVA"),
    (r"^OracleLinux-R(?P<ver>\d+-U\d+)-.*\.iso$", "oraclelinux", "ISO"),
    (r"^OL(?P<ver>\d+U\d+)_x86_64-kvm.*\.qcow2$", "oraclelinux", "Disk image"),
    (r"^ubuntu-(?P<ver>\d\d\.\d\d[\d.]*)-.*\.iso$", "ubuntu", "ISO"),
    (r"^ubuntu-(?P<ver>\d\d\.\d\d)-.*cloudimg.*\.(?:img|qcow2)$", "ubuntu", "Disk image"),
]


def guess(name: str) -> dict:
    """What the name of a file says: product, version, kind, platform, patch number. The person corrects it."""
    for pat, product, kind in RULES:
        m = re.search(pat, name, re.I)
        if m:
            g = m.groupdict()
            v = g.get("ver") or ("19c" if name.startswith("V982") else "")
            if product in ORACLES:
                v = f"{int(v[:2])}c" if v[:2].isdigit() else v
            if product == "oraclelinux":
                v = v.replace("-", "").replace("U", ".")
            return {"product": product, "version": v, "kind": kind, "platform": (g.get("plat") or "").replace("-", " ").replace("x86 64", "x86-64"), "patch": g.get("patch") or ""}
    return {
        "product": "golden" if name.lower().endswith((".qcow2", ".ova")) else "other",
        "version": "",
        "kind": "OVA" if name.lower().endswith(".ova") else "Disk image" if name.lower().endswith((".qcow2", ".img")) else "ISO" if name.lower().endswith(".iso") else "File",
        "platform": "",
        "patch": "",
    }


# ---------- a file comes in


def begin(c: Ctx, f: dict) -> LibraryFile:
    """A new upload, or the same one that was cut: same person, name, size and SHA-256."""
    boss(c)
    f = dict(f)
    for k in ("patch", "release", "version", "platform"):  # 2.7e (Jerem, 24 December 2026, 14:05): a SHA-256 pasted in another field, such as Patch number
        v = "".join(str(f.get(k) or "").split()).lower()
        if SHA.match(v):
            if str(f.get("sha") or "").strip().lower() not in ("", v):
                raise Stop(400, f"The field {k} holds a SHA-256, and it is not the one of the field SHA-256. Keep one, in the field SHA-256 from its vendor.")
            f |= {k: "", "sha": v}
    name, sha, size = str(f.get("name") or "").strip(), "".join(str(f.get("sha") or "").split()).lower(), int(f.get("size") or 0)
    p = str(f.get("product") or "")
    if p not in PRODUCTS:
        raise Stop(400, "Choose the product.")
    if not NAME.match(name):
        raise Stop(400, "This file name has a space or a character that is refused: letters, digits, . _ - + ~ ( ) only.")
    if not SHA.match(sha):
        raise Stop(400, "Paste the SHA-256 that the vendor or the project gives: 64 characters, 0 to 9 and a to f.")
    if not 0 < size <= BIGGEST:
        raise Stop(400, "The file is empty, or bigger than 200 GB.")
    for k in ("version", "kind", "platform", "release", "patch"):
        v = str(f.get(k) or "").strip()
        if v and (not WORD.match(v) or len(v) > {"kind": 30, "platform": 40}.get(k, 60)):
            more = " A patch number is a number, such as 36866578." if k == "patch" else ""
            raise Stop(400, f"This {k} is too long, or has a character that is refused: {v[:40]}{'…' if len(v) > 40 else ''}.{more}")
    if not str(f.get("version") or "").strip():
        raise Stop(400, "Type the version.")
    same = c.s.scalars(select(LibraryFile).where(LibraryFile.sha == sha, LibraryFile.state.in_(("kept", "retired")))).first()
    if same is not None:
        raise Stop(409, f"This file is in the library already: {same.name}, {PRODUCTS.get(same.product, {}).get('label', same.product)} {same.version}.", file=same.id)
    old = c.s.scalars(
        select(LibraryFile).where(
            LibraryFile.sha == sha, LibraryFile.name == name, LibraryFile.size == size, LibraryFile.state == "part", here(), LibraryFile.way == "upload"
        )
    ).first()
    if old is not None and path(old).is_file():
        return old
    d = disk()
    if not d["ok"]:
        raise Stop(503, d["why"])
    coming = sum(x.size for x in c.s.scalars(select(LibraryFile).where(LibraryFile.state == "part", here())))
    if size + coming > d["free"] - 2 * 1024**3:
        raise Stop(507, f"Not enough room: this file needs {size / 1e9:.1f} GB, and the disk has {d['free'] / 1e9:.1f} GB free ({coming / 1e9:.1f} GB of it for other uploads).")
    x = LibraryFile(
        id=new_id(),
        product=p,
        version=str(f["version"]).strip(),
        kind=str(f.get("kind") or PRODUCTS[p]["kinds"][0]).strip(),
        platform=str(f.get("platform") or "").strip(),
        name=name,
        size=size,
        sha=sha,
        state="part",
        server=tasks.me(),
        way="upload",
        by=c.me,
        meta={"have": [], "sum": str(f.get("sum") or "typed by hand")[:200], "release": str(f.get("release") or "").strip(), "patch": str(f.get("patch") or "").strip()},
    )
    c.s.add(x)
    c.s.flush()
    path(x).touch(mode=0o600)
    c.audit("Library upload started", name, f"{PRODUCTS[p]['label']} {x.version}, {size / 1e9:.2f} GB")
    return x


def parts(size: int) -> int:
    """How many parts a file of this size has."""
    return (size + PART - 1) // PART


def put(c: Ctx, fid: str, n: int, data: bytes) -> LibraryFile:
    """One part, at its place. The same part twice is no error."""
    boss(c)
    x = c.s.scalars(select(LibraryFile).where(LibraryFile.id == fid).with_for_update()).first()
    if x is None or x.state != "part" or x.way != "upload":
        raise Stop(404, "This upload is not open any more.")
    if not mine(x):
        raise Stop(409, f"This upload is on the server {x.server}.")
    total = parts(x.size)
    want = PART if n < total - 1 else x.size - PART * (total - 1)
    if not 0 <= n < total or len(data) != want:
        raise Stop(400, f"Part {n + 1} is not the right size.")
    fd = os.open(path(x), os.O_WRONLY)
    try:
        os.pwrite(fd, data, n * PART)
    finally:
        os.close(fd)
    x.meta = x.meta | {"have": sorted({*x.meta.get("have", []), n})}
    x.changed = now()
    return x


def sha_of(p: pathlib.Path, beat=lambda: None) -> str:
    """The SHA-256 of a file, read by pieces."""
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while piece := f.read(8 * 1024 * 1024):
            h.update(piece)
            beat()
    return h.hexdigest()


def finish(c: Ctx, fid: str) -> str:
    """Every part is there: compute the SHA-256 and compare, in a task. Gives its id."""
    boss(c)
    x = c.s.get(LibraryFile, fid)
    if x is None or x.state != "part":
        raise Stop(404, "This upload is not open any more.")
    miss = parts(x.size) - len(x.meta.get("have", []))
    if miss:
        raise Stop(400, f"{miss} parts are missing.")
    x.state = "checking"  # its name on the disk does not change until it is kept
    tid = tasks.begin(c.s, "library", x.id, f"SHA-256 of {x.name}", by=c.me, ends=True)
    c.s.commit()
    if INLINE:
        compare(tid, x.id)
    else:
        threading.Thread(target=compare, args=(tid, x.id), daemon=True).start()
    return tid


def compare(tid: str, fid: str) -> None:
    """Keep the file when its SHA-256 is the one given; else remove it, and say so."""
    w = tasks.Work(tid)
    try:
        with db.session() as s:
            x = s.get(LibraryFile, fid)
            p, want = path(x), x.sha
        got = sha_of(p, w.beat)
        with db.session() as s:
            x = s.get(LibraryFile, fid)
            label = PRODUCTS.get(x.product, {}).get("label", x.product)
            if got == want:
                keep(s, x)
                record(s, x.by, "", "Library file kept", x.name, f"{label} {x.version}, SHA-256 {got[:16]}…, {x.meta.get('sum', '')}")
            else:
                p.unlink(missing_ok=True)
                s.delete(x)
                s.add(_refused(x, got))
                record(s, x.by, "", "Library file refused", x.name, f"{label} {x.version}: its SHA-256 is {got[:16]}…, not {want[:16]}…. Nothing was kept")
            s.commit()
        w.end(
            "done" if got == want else "failed",
            "The SHA-256 is the one given." if got == want else "The SHA-256 is not the one given: nothing was kept. Download the file again from its vendor.",
        )
    except Exception as e:
        with db.session() as s:
            s.execute(update(LibraryFile).where(LibraryFile.id == fid, LibraryFile.state == "checking").values(state="part"))
            s.commit()
        w.end("failed", f"The file could not be read: {type(e).__name__}. Press Check it again.")


def _refused(x: LibraryFile, got: str) -> LibraryFile:
    """A refused file stays in the list for a week, without its bytes, so that who uploaded it sees why."""
    return LibraryFile(
        id=new_id(),
        product=x.product,
        version=x.version,
        kind=x.kind,
        platform=x.platform,
        name=x.name,
        size=x.size,
        sha=x.sha,
        state="refused",
        server=x.server,
        way=x.way,
        url=x.url,
        by=x.by,
        meta={"got": got},
    )


def keep(s, x: LibraryFile) -> None:
    """The file is right: it takes its place, read only, and older updates of its version retire."""
    was = path(x)
    x.state = "kept"
    os.chmod(was, 0o440)
    os.replace(was, path(x))
    x.changed = now()
    x.meta = {k: v for k, v in x.meta.items() if k != "have"}
    if x.kind in ("Release update", "Cumulative update"):
        most = int(rules(s)["keep"])
        same = [
            y
            for y in s.scalars(
                select(LibraryFile)
                .where(
                    LibraryFile.product == x.product, LibraryFile.version == x.version, LibraryFile.kind == x.kind, LibraryFile.platform == x.platform, LibraryFile.state == "kept"
                )
                .order_by(LibraryFile.at.desc())
            )
        ]
        for y in same[most:]:
            y.state, y.changed = "retired", now()
            record(s, x.by, "", "Library file retired", y.name, f"The last {most} updates of {PRODUCTS[y.product]['label']} {y.version} are kept")


# ---------- a file goes out


def link(c: Ctx, x: LibraryFile, hours: int | None = None, build: str = "") -> tuple[str, dt.datetime]:
    """A link to this file: (its token, until when). Only the SHA-256 of the token is kept."""
    if x.state not in ("kept", "retired"):
        raise Stop(400, "This file is not kept yet.")
    why = there(x)
    if why:
        raise Stop(409, why)
    token = secrets.token_urlsafe(32)
    until = now() + dt.timedelta(hours=min(168, max(1, hours or int(rules(c.s)["hours"]))))
    c.s.add(LibraryLink(id=new_id(), hash=hashlib.sha256(token.encode()).hexdigest(), file=x.id, build=build, until=until, by=c.me))
    return token, until


def opened(s, token: str, ip: str) -> LibraryFile | None:
    """The file of a link that has not ended. Its first use is written in Activity."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{40,60}", token):
        return None
    from . import red

    k = s.scalars(select(LibraryLink).where(LibraryLink.hash == hashlib.sha256(token.encode()).hexdigest())).first()
    if k is None or k.until < now() or red.closed_all(s) or red.closed_menu(s) == "library":
        return None
    x = s.get(LibraryFile, k.file)
    if x is None or x.state not in ("kept", "retired") or there(x):
        return None
    if not k.used:
        record(s, k.by, ip, "Library link used", x.name, f"First use, from {ip}; it ends {k.until:%d %b %H:%M} UTC")
        x.downloads += 1
    k.used += 1
    return x


# ---------- retire, delete, every hour


def used_by(s, x: LibraryFile) -> list[str]:
    """What uses this file: the builds made with it."""
    from .tables import LibraryBuild

    return [f"{b.kit} on {b.system}, {b.at:%d %b %Y}" for b in s.scalars(select(LibraryBuild).where(LibraryBuild.meta.op("?")("files"))) if x.sha in (b.meta.get("files") or [])]


def remove(s, x: LibraryFile) -> None:
    """The row and its bytes."""
    if mine(x) and x.state != "refused":
        path(x).unlink(missing_ok=True)
    for k in s.scalars(select(LibraryLink).where(LibraryLink.file == x.id)):
        s.delete(k)
    s.delete(x)


def tidy(s) -> int:
    """Uploads left for 7 days, refused files after 7 days, and links that ended. Gives how many went."""
    old, n = now() - dt.timedelta(days=7), 0
    for x in s.scalars(select(LibraryFile).where(LibraryFile.state.in_(("part", "refused")), LibraryFile.changed < old, here())):
        remove(s, x)
        n += 1
    for k in s.scalars(select(LibraryLink).where(LibraryLink.until < now() - dt.timedelta(days=1))):
        s.delete(k)
        n += 1
    return n


_told: dict[str, float] = {}


def tick() -> None:
    """Each minute, of which one an hour works: what was left is removed, and a disk that fills up is said once a day (Activity and syslog)."""
    import time

    t = time.monotonic()
    if t - _told.get("tidy", -9e9) < 3600:
        return
    _told["tidy"] = t
    d = disk()
    with db.session() as s:
        tidy(s)
        most = int(rules(s)["warn"])
        if d["ok"] and d["total"] and s.scalars(select(LibraryFile.id).limit(1)).first():
            full = round(100 * (1 - d["free"] / d["total"]))
            if full >= most and t - _told.get("full", -9e9) > 86000:
                _told["full"] = t
                record(s, "IT Factory", "", "Library disk filling up", tasks.me(), f"{full} % used, {d['free'] / 1e9:.0f} GB free: the limit set is {most} %")
        s.commit()


def save(c: Ctx, r: dict) -> None:
    """Administration, Software library: the rules. Activity: "Software library changed"."""
    before = rules(c.s)
    put_setting(c.s, KEY, r | {"apps": before["apps"]})
    c.audit("Software library changed", "", ", ".join(k for k in r if r[k] != before.get(k)) or "nothing")
