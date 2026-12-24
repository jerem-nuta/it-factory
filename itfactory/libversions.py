"""2.6j: which versions there are of what the Software library fetches, and which ones NDB lists.

Jerem, 22 December 2026, 19:06: "propose something like major versions available AND supported by ndb then choose the minor version ?", and at 19:08
"for pgvector modules and so on too". The versions are read on the site of the project, when a person who manages the library chooses the product;
they are kept an hour in memory. What NDB lists comes from its compatibility pages (NDB 2.12), and never from a guess: a product it does not speak
of says so. A site that cannot be read leaves the versions NDB lists, and the field to type one.
"""

import json
import re
import threading
import time
from urllib.parse import urlsplit

import httpx

from . import buildsets, libfetch, library, web
from .core import Ctx, Stop
from .net import Refused

N3 = r"(\d+\.\d+\.\d+)"
# product, or product/file: how its versions are read ("git": the tags of its repository; "page": a list of files), where, and what one looks like
LISTS: dict[str, tuple[str, str, str]] = {
    "postgresql": ("page", "https://ftp.postgresql.org/pub/source/", r"\bv(\d+\.\d+)/"),
    "mysql": ("git", "mysql/mysql-server", "mysql-" + N3),
    "mariadb": ("git", "MariaDB/server", "mariadb-" + N3),
    "mongodb": ("git", "mongodb/mongo", "r" + N3),
    "pgvector": ("git", "pgvector/pgvector", "v" + N3),
    "postgis/PostGIS": ("git", "postgis/postgis", N3),
    "postgis/GEOS": ("git", "libgeos/geos", N3),
    "postgis/PROJ": ("git", "OSGeo/PROJ", N3),
    "postgis/GDAL": ("git", "OSGeo/gdal", "v" + N3),
    "patroni": ("pypi", "patroni", N3),
    "etcd": ("git", "etcd-io/etcd", "v" + N3),
    "haproxy": ("haproxy", "https://raw.githubusercontent.com/docker-library/haproxy/master/versions.json", N3),
    "keepalived": ("git", "acassen/keepalived", "v" + N3),
    "pgbackrest": ("git", "pgbackrest/pgbackrest", r"release/(\d+\.\d+(?:\.\d+)?)"),
    "ansible": ("pypi", "ansible-core", N3),
    "opentofu": ("git", "opentofu/opentofu", "v" + N3),
    "terraform": ("git", "hashicorp/terraform", "v" + N3),
    "packer": ("git", "hashicorp/packer", "v" + N3),
    "kubectl": ("kubectl", "https://dl.k8s.io/release/", r"^v(\d+\.\d+\.\d+)"),
    "helm": ("git", "helm/helm", "v" + N3),
    "rocky": ("page", "https://download.rockylinux.org/pub/rocky/", r"\b(\d+\.\d+)/"),
    "oraclelinux": ("page", "https://yum.oracle.com/oracle-linux-isos.html", r"OracleLinux-R(\d+)-U(\d+)-x86_64-dvd\.iso"),
    "oraclelinux/Cloud disk image": ("page", "https://yum.oracle.com/oracle-linux-templates.html", r"/OL(\d+)U(\d+)_x86_64-kvm-b\d+\.qcow2"),
    "ubuntu": ("page", "https://releases.ubuntu.com/", r"\b(\d\d\.\d\d(?:\.\d+)*)/"),
}
ONE = ("postgresql", "rocky", "oraclelinux")  # their major version is one number: 18, 9
R97, U24 = "Rocky Linux 9.7", "Ubuntu 24.04"
VM, HA = "one VM", "high availability"
# What the compatibility pages of NDB 2.12 list for the systems of the build sets (adminbox/NUTANIX-GUIDES.md): from, to, system, for what
NDB: dict[str, list[tuple[str, str, str, str]]] = {
    "postgresql": [("18.0", "18.7", R97, VM), ("18.0", "18.6", R97, HA), ("18.0", "18.7", U24, VM), ("18.0", "18.6", U24, HA), ("17.0", "17.12", R97, VM), ("17.2", "17.11", R97, HA)],
    "mysql": [("8.4.5", "8.4.5", R97, ""), ("8.0.36", "8.0.43", R97, ""), ("8.0.36", "8.0.45", U24, "")],
    "mariadb": [("10.11.0", "10.11.999", R97, VM), ("11.8.4", "11.8.4", U24, VM)],
    "mongodb": [("8.0.0", "8.0.34", R97, ""), ("7.0.0", "7.0.45", R97, ""), ("6.0.4", "6.0.27", R97, "")],
    "patroni": [("4.1.5", "4.1.5", R97, ""), ("4.0.5", "4.0.5", R97, ""), ("4.1.5", "4.1.5", U24, ""), ("4.0.5", "4.0.5", U24, "")],
    "etcd": [("3.6.14", "3.6.14", R97, ""), ("3.5.12", "3.5.12", R97, ""), ("3.6.14", "3.6.14", U24, ""), ("3.5.12", "3.5.12", U24, "")],
    "haproxy": [("3.4.6", "3.4.6", R97, ""), ("2.8.9", "2.8.9", R97, ""), ("2.9.16", "2.9.16", U24, "")],
    "keepalived": [("2.4.3", "2.4.3", R97, ""), ("2.2.8", "2.2.8", R97, ""), ("2.2.8", "2.2.8", U24, "")],
    "pgbackrest": [("2.56", "2.59", R97, ""), ("2.56", "2.59", U24, "")],
    "rocky": [("9.7", "9.7", "", "")],
    "ubuntu": [("24.04", "24.04.99", "", "")],
}
NOTES = {
    "postgresql": "NDB lists version 16 too, on Rocky Linux: its exact numbers are in the release notes.",
    "mysql": "On Ubuntu 24.04, NDB lists 8.0 only.",
    "mongodb": "NDB lists it on Rocky Linux 9.7, not on Ubuntu 24.04. MongoDB warns of 8.0.0 to 8.0.36: some queries with $or give too few documents (SERVER-131802), corrected in 8.0.37.",
    "haproxy": "The newest of each branch, and those NDB names. For another one, type its number.",
    "pgvector": "NDB qualifies pgvector with PostgreSQL 17 and 18 on RHEL 10.2 only: it works on Rocky Linux and Ubuntu, without the word of Nutanix.",
    "postgis": "NDB qualifies PostGIS with PostgreSQL 17 and 18 on RHEL 10.2 only: it works on Rocky Linux and Ubuntu, without the word of Nutanix.",
}
SOME = {"postgresql": ("16",)}  # listed too, but its exact numbers are not in the pages Jerem sent
SILENT = ("ansible", "opentofu", "terraform", "packer", "kubectl", "helm", "oraclelinux", "nkp")  # not parts of what NDB makes: nothing is said of it
PINNED = {  # where the script of the build sets says each version
    "postgresql": r"^postgres\s+\S+\s+REL_(\d+_\d+)\s",
    "pgvector": r"^pgvector\s+\S+\s+v(\S+)",
    "pgbackrest": r"^pgbackrest\s+\S+\s+release/(\S+)",
    "postgis/PostGIS": r"^postgis\s+\S+\s+(\d\S+)",
    "postgis/GEOS": r"^geos\s+\S+\s+(\d\S+)",
    "postgis/PROJ": r"^proj\s+\S+\s+(\d\S+)",
    "postgis/GDAL": r"^gdal\s+\S+\s+v(\d\S+)",
    "etcd": r"^ETCD=(\S+)",
    "patroni": r"^PATRONI=(\S+)",
}
KEEP = 3600  # seconds
MOST = 4_000_000  # bytes of a list
_kept: dict[str, tuple[float, list[str]]] = {}
_lock = threading.Lock()


def num(v: str) -> tuple[int, ...]:
    """A version, to compare it. 2.59.0 is 2.59."""
    n = [int(x) for x in v.split(".")]
    while len(n) > 2 and not n[-1]:
        n.pop()
    return tuple(n)


def major(product: str, v: str) -> str:
    """The major version it belongs to: 18 of 18.6, 8.4 of 8.4.5."""
    return ".".join(v.split(".")[: 1 if product in ONE else 2])


def _name(product: str, what: str) -> str:
    return f"{product}/{what}" if f"{product}/{what}" in LISTS else product


def pins() -> dict[str, dict[str, list[str]]]:
    """The versions the build sets use: {product or product/file: {version: [systems]}}."""
    out: dict[str, dict[str, list[str]]] = {}
    for kit in ("pg18-ha", "pg17-ha"):  # 2.7e: the script has words in place of its versions, and 17 has its own
        text = buildsets.script(kit, "rocky97")
        for k, pat in PINNED.items():
            if m := re.search(pat, text, re.M):
                out.setdefault(k, {}).setdefault(m[1].replace("_", "."), [y["label"] for y in buildsets.SYSTEMS.values()])
    for y in buildsets.SYSTEMS.values():
        for k in ("haproxy", "keepalived"):
            out.setdefault(k, {}).setdefault(y[k], []).append(y["label"])
    for system, y in buildsets.SYSTEMS.items():  # 2.7e: what NDB lists with PostgreSQL 17 in high availability, where it differs
        hap, keep, _ = buildsets.ha_of("pg17-ha", system)
        for k, v in (("haproxy", hap), ("keepalived", keep)):
            if y["label"] not in out[k].setdefault(v, []):
                out[k][v].append(y["label"])
    for k in buildsets.MORE:  # 2.6k
        for system, y in buildsets.SYSTEMS.items():
            out.setdefault(k, {}).setdefault(buildsets.version(k, system), []).append(y["label"])
    return out


def read(cl: httpx.Client, name: str) -> list[str]:
    """The versions on the site of the project, newest first. No test version: only plain numbers."""
    how, where, pat = LISTS[name]
    get = lambda url, most=MOST: libfetch._text(cl, url, most)  # noqa: E731
    if how == "git":
        got = re.findall(rf"refs/tags/{pat}$", get(f"https://github.com/{where}.git/info/refs?service=git-upload-pack"), re.M)
    elif how == "pypi":
        doc = json.loads(get(f"https://pypi.org/pypi/{where}/json"))
        got = [v for v, files in doc.get("releases", {}).items() if re.fullmatch(pat, v) and any(not f.get("yanked") for f in files)]
    elif how == "haproxy":
        # 2.7b (Jerem, 23 December 2026, 19:54: "www.haproxy.org: It does not answer. I think you should use https://git.haproxy.org"): the lists of files of
        # www.haproxy.org send to an address without HTTPS, and git.haproxy.org first checks that a browser asks. The official image of HAProxy keeps the newest
        # version of each branch in this file; those NDB lists are added. The archive itself still comes from www.haproxy.org, over HTTPS.
        got = [x["version"] for x in json.loads(get(where)).values() if isinstance(x, dict) and re.fullmatch(pat, str(x.get("version")))]
        got += [v for lo, hi, _, _ in NDB["haproxy"] for v in (lo, hi)] if got else []
    elif how == "kubectl":
        a, b = num(re.findall(pat, get(where + "stable.txt", 1000))[0])[:2]
        got = [v for n in range(b, b - 5, -1) for v in re.findall(pat, get(f"{where}stable-{a}.{n}.txt", 1000))]
    else:
        got = [v if isinstance(v, str) else ".".join(v) for v in re.findall(pat, get(where))]
        if name == "ubuntu":  # the folder 24.04 holds only 24.04.5
            got = [v for v in got if v.count(".") > 1 or not any(x.startswith(v + ".") for x in got)]
    return sorted(set(got), key=num, reverse=True)


def there(s, name: str) -> tuple[list[str], str]:
    """The versions, and why there are none."""
    with _lock:
        at, got = _kept.get(name, (0.0, []))
    if got and time.monotonic() - at < KEEP:
        return got, ""
    how, where, _ = LISTS[name]
    host = {"git": "github.com", "pypi": "pypi.org"}.get(how) or urlsplit(where).hostname
    try:
        with libfetch.client(s) as cl:
            got = read(cl, name)
    except (httpx.HTTPError, Refused, ValueError, LookupError) as e:
        return [], f"The versions could not be read on {host}: {web.why(e) if isinstance(e, httpx.HTTPError) else str(e) if isinstance(e, Refused) else 'its answer is not a list of versions'}"
    if not got:
        return [], f"{host} gave no list of versions."
    with _lock:
        _kept[name] = (time.monotonic(), got)
    return got, ""


def listed(product: str, v: str) -> list[str]:
    """Where NDB lists this version: ["Rocky Linux 9.7: one VM, high availability", ...]."""
    n, on = num(v), {}
    for lo, hi, system, what in NDB.get(product, []):
        if num(lo) <= n <= num(hi):
            on.setdefault(system or "yes", []).append(what)
    return [f"{y}: {', '.join(w)}" if any(w) else y for y, w in on.items()]


def _says(product: str, v: str) -> str:
    """The word beside a version, in the list."""
    if product in SILENT:
        return ""
    m, rows = major(product, v), NDB.get(product, [])
    if m in SOME.get(product, ()):
        return "ask"
    if not any(major(product, lo) == m or major(product, hi) == m for lo, hi, _, _ in rows):
        return "no"
    # 2.7b (Jerem, 23 December 2026, 20:12): "I mean 8.0 is ok so 8.0.* also", "it is the same for most packages"
    got = listed(product, v)
    every = any(w == HA for lo, _, _, w in rows if major(product, lo) == m)
    return "yes" if got and (not every or any(HA in x for x in got)) else "major"


def tested(product: str, m: str) -> str:
    """The newest version of a major one that the pages of NDB name: 8.0.34 of 8.0."""
    top = [hi for _, hi, _, _ in NDB.get(product, []) if major(product, hi) == m and num(hi)[-1] not in (99, 999)]
    return max(top, key=num, default="")


def versions(c: Ctx, product: str, what: str) -> dict:
    """The major versions, the ones NDB lists first, each with its minor versions; the one proposed is the newest."""
    library.boss(c)
    if product not in libfetch.KNOWN:
        raise Stop(400, "This product is uploaded only: its vendor asks for an account and an agreement.")
    name = _name(product, what)
    got, err = there(c.s, name)
    ends = [v for lo, hi, _, _ in NDB.get(product, []) for v in (lo, hi) if num(v)[-1] not in (99, 999) and v.count(".") == libfetch.LIKE[product].count(".")]
    mine = pins().get(name, {})
    if not got:  # the site does not answer: what NDB lists and what the build sets use, else the field to type
        got = sorted({*ends, *mine}, key=num, reverse=True)
    majors: dict[str, list[dict]] = {}
    for v in got:
        majors.setdefault(major(product, v), []).append({"v": v, "ndb": _says(product, v), "on": listed(product, v), "set": mine.get(v, [])})
    out = []
    for m, xs in majors.items():
        fine = [x for x in xs if x["ndb"] in ("yes", "major")]  # the newest one; for a product NDB does not speak of, the one of the build set
        if product in ("rocky", "ubuntu"):  # the systems: the build sets are made on the one NDB names
            fine = [x for x in fine if x["ndb"] == "yes"] or fine
        best = max(fine or xs, key=lambda x: (not fine and bool(x["set"]) and not NDB.get(product), num(x["v"])))
        out.append({"v": m, "listed": bool(fine), "best": best["v"], "tested": tested(product, m), "minors": xs})
    out.sort(key=lambda x: (x["listed"], num(x["v"])), reverse=True)
    if not NDB.get(product) and mine:  # NDB says nothing of it: the version of the build set is the one to choose
        out.sort(key=lambda x: any(y["set"] for y in x["minors"]), reverse=True)
    return {"majors": out[:40], "ndb": "" if product in SILENT else buildsets.NDB, "note": NOTES.get(product, ""), "err": err}


def links(s, say=print) -> int:
    """2.7b: ask each project site for the first bytes of one file of each kind, and of its SHA-256. Nothing is kept. Gives how many do not answer.

    Jerem, 23 December 2026, 19:54 to 20:05: four addresses that had changed, found one by one. On the server: python -m itfactory library-links
    """
    bad, mine = 0, pins()
    for product, kinds in libfetch.KNOWN.items():
        for what, _, _ in kinds:
            name = _name(product, what)
            got, why = there(s, name)
            v = next(iter(mine.get(name, {})), "") or next((hi for _, hi, _, _ in NDB.get(product, []) if hi in got), "") or (got[0] if got else libfetch.LIKE[product])
            label = f"{library.PRODUCTS[product]['label']}, {what}, {v}"
            try:
                a = libfetch.address(product, what, v)
                todo = [f"https://pypi.org/pypi/{a['url'][5:]}/{v}/json"] if a["url"].startswith("pypi:") else [libfetch.OL_IMAGES] if a["url"].startswith("oracle:") else [a["url"], a["sums"]]
                with libfetch.client(s) as cl:
                    for u in filter(None, todo):
                        libfetch._open(cl, u).close()
            except (Refused, Stop, httpx.HTTPError) as e:
                why = why or (web.why(e) if isinstance(e, httpx.HTTPError) else str(e))
                say(f"NO    {label}: {web.why(e) if isinstance(e, httpx.HTTPError) else e}")
                bad += 1
                continue
            say(f"{'list?' if why else 'ok   '} {label}{': ' + why if why else ''}")
            bad += bool(why)
    return bad
