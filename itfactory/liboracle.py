"""The downloads of Oracle (2.7b): the files that a person may take, fetched by the server.

Jerem, 23 December 2026, 20:38: "for oracle, i can grab a file which authorize the download". Oracle Software Delivery Cloud gives, after its sign-in and its
agreement, a script (wget.sh) and an access token that ends after one hour. The script is read, never run: one line names one file,

    download_file "V982063-01.zip" "https://edelivery.oracle.com/osdc/softwareDownload?fileName=V982063-01.zip&token=..."

- The addresses are personal: their token holds the user name, the e-mail and the IP address of the person. Neither they nor the access token are written
  anywhere: not in the database, not in Activity, not in a log. The row of a file keeps the address without its token.
- Only edelivery.oracle.com is called, over HTTPS, and only sites of oracle.com are followed from there. The access token goes to the first one alone.
- The SHA-256 of a file is on Oracle's page: typed here, it is compared. Without it, the file is kept as first seen, and the list says so.
"""

import logging
import re
import threading
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import select

from . import libfetch, library, tasks
from .core import Ctx, Stop
from .tables import LibraryFile, new_id

logging.getLogger("httpx").setLevel(logging.WARNING)  # at INFO it writes each address, and these ones are personal
SITE = "edelivery.oracle.com"
LINE = re.compile(r'^\s*download_file\s+"([^"\s]{1,200})"\s+"(https://[^"\s]{1,4000})"\s*$', re.M)
WHAT = {"V982063-01.zip": "Oracle Database 19.3, Linux x86-64", "V982068-01.zip": "Grid Infrastructure 19.3, Linux x86-64"}
BEARER = re.compile(r"^[A-Za-z0-9_.~+/=-]{20,8000}$")
MOST = 60


def read(script: str) -> dict[str, str]:
    """{name of the file: its address}. The script is a text here, nothing more."""
    if len(script) > 500_000:
        raise Stop(400, "This is not the script of Oracle: it is too big.")
    out = {}
    for name, url in LINE.findall(script):
        u = urlsplit(url)
        if u.hostname != SITE or u.username or (u.port or 443) != 443 or not library.NAME.match(name) or parse_qs(u.query).get("fileName") != [name]:
            raise Stop(400, f"A line of this script does not name a file of {SITE}: nothing was read from it.")
        out[name] = url
    if not out:
        raise Stop(400, "This script names no file. Give the wget.sh of Oracle Software Delivery Cloud, whole.")
    if len(out) > MOST:
        raise Stop(400, f"More than {MOST} files: make a smaller cart.")
    return out


def look(s, script: str) -> list[dict]:
    """The files of the script, with what their names say, and those the library has already."""
    have = {x for (x,) in s.execute(select(LibraryFile.name).where(LibraryFile.product.in_(library.ORACLES), LibraryFile.state.in_(("kept", "retired"))))}
    out = []
    for name in read(script):
        g = library.guess(name)
        product = g["product"] if g["product"] in library.ORACLES else "oracle"
        out.append({"name": name, "what": WHAT.get(name, ""), "product": product, "version": g["version"], "kind": g["kind"], "have": name in have})
    return out


def start(c: Ctx, f: dict) -> list[str]:
    """Fetch the files chosen, one after the other. Gives their tasks."""
    library.boss(c)
    urls, token = read(str(f.get("script") or "")), "".join(str(f.get("token") or "").split())
    if not BEARER.match(token):
        raise Stop(400, "Paste the access token that Oracle's page gives beside the script.")
    want = [x for x in f.get("files") or [] if isinstance(x, dict)]
    if not want:
        raise Stop(400, "Choose at least one file.")
    d = library.disk()
    if not d["ok"]:
        raise Stop(503, d["why"])
    jobs = []
    for x in want:
        name, version, sha = str(x.get("name") or ""), str(x.get("version") or "").strip(), str(x.get("sha") or "").strip().lower()
        if name not in urls:
            raise Stop(400, "This file is not in the script.")
        if (product := str(x.get("product") or "oracle")) not in library.ORACLES:
            raise Stop(400, "Choose Oracle Database or Oracle Grid Infrastructure.")
        if not library.WORD.match(version):
            raise Stop(400, f"Type the version of {name}, such as 19c.")
        if sha and not library.SHA.match(sha):
            raise Stop(400, f"The SHA-256 of {name} has 64 characters, 0 to 9 and a to f.")
        if c.s.scalars(select(LibraryFile.id).where(LibraryFile.product.in_(library.ORACLES), LibraryFile.name == name, LibraryFile.state.in_(("kept", "part", "checking")))).first():
            raise Stop(409, f"{name} is in the library already, or on its way.")
        row = LibraryFile(
            id=new_id(), product=product, version=version, kind="Installer", platform="Linux x86-64", name=name, size=0, sha=sha, state="part", server=tasks.me(), way="fetch",
            url=f"https://{SITE}/osdc/softwareDownload?fileName={name}", by=c.me, meta={"sums": ""},
        )  # fmt: skip
        c.s.add(row)
        c.s.flush()
        c.audit("Library fetch started", f"{library.PRODUCTS[product]['label']} {version}", f"{name}, from {SITE}")
        jobs.append((tasks.begin(c.s, "library", row.id, f"Fetch {name} from Oracle", by=c.me, by_name=c.name), row.id, (urls[name], f"Bearer {token}", "oracle.com")))
    c.s.commit()
    if libfetch.INLINE:
        _all(jobs)
    else:
        threading.Thread(target=_all, args=(jobs,), daemon=True).start()
    return [j[0] for j in jobs]


def _all(jobs: list) -> None:
    """One after the other: a cart is often tens of GB. Those that wait for their turn say that they are alive."""
    waiting, stop = [tasks.Work(t) for t, _, _ in jobs], threading.Event()

    def alive():
        while not stop.wait(20):
            for w in list(waiting):
                w.beat()

    threading.Thread(target=alive, daemon=True).start()
    try:
        for job in jobs:
            waiting.pop(0)
            libfetch.run(*job)
    finally:
        stop.set()
