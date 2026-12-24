"""2.7d: a file of Nutanix, fetched by the server with the link that the Nutanix portal gives (sample 14 of demo-2.7d).

Jerem, 24 December 2026, 09:33: "The load in the registry is done through a magic lînk provided by Nutanix. There are nkp cli for each versions and
other bundles". The portal gives, for each file, an address on download.nutanix.com that ends with a signature good for some hours. That link is a
key: whoever has it downloads the file. So it stays in memory for the time of the download; the row of the file keeps the address without what
follows the question mark, and Activity the name of the file. Nothing but download.nutanix.com is called, over HTTPS, through the proxy of the
library. As for Oracle (liboracle.py), the bytes come in through libfetch.run().
"""

import datetime as dt
import re
import threading
from urllib.parse import parse_qs, unquote, urlsplit

from sqlalchemy import select

from . import libfetch, library, tasks
from .core import Ctx, Stop
from .tables import LibraryFile, new_id, now

SITE = "download.nutanix.com"
DOMAIN = "nutanix.com"
LINK = re.compile(r"^https://download\.nutanix\.com/[A-Za-z0-9._~/%+-]{1,600}\?[A-Za-z0-9._~%+&=-]{10,6000}$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{2,199}$")


def read(link: str) -> dict:
    """What a link says without calling anything: {"name", "plain", "until", "product", "version", "kind", "platform"}. Else a refusal that never repeats the link."""
    link = "".join(str(link or "").split())
    if not LINK.match(link):
        raise Stop(400, f"Paste the whole link that the Nutanix portal gives for one file: it begins with https://{SITE}/ and has a question mark in it.")
    u = urlsplit(link)
    name = unquote(u.path.rsplit("/", 1)[-1])
    if not NAME.match(name):
        raise Stop(400, "This link names no file.")
    until = ""
    ends = (parse_qs(u.query).get("Expires") or [""])[0]
    if ends.isdigit():
        end = dt.datetime.fromtimestamp(int(ends), dt.UTC)
        if end < now():
            raise Stop(400, f"This link ended on {end:%d %B at %H:%M} UTC. Take a new one on the Nutanix portal.")
        until = end.isoformat(timespec="minutes")
    g = library.guess(name)
    return {"name": name, "plain": f"https://{SITE}{u.path}", "until": until, "product": g["product"], "version": g["version"], "kind": g["kind"], "platform": g["platform"]}


def look(s, link: str) -> dict:
    """The same, with what the library has already. Nothing is called, nothing is kept."""
    got = read(link)
    have = s.scalars(select(LibraryFile.id).where(LibraryFile.name == got["name"], LibraryFile.state.in_(("kept", "part", "checking")))).first()
    d = library.disk()
    return got | {"have": bool(have), "label": library.PRODUCTS.get(got["product"], {}).get("label", ""), "disk": d["why"] if not d["ok"] else ""}


def start(c: Ctx, f: dict) -> str:
    """Fetch the file. Gives its task. The link goes to the thread that downloads, and nowhere else."""
    library.boss(c)
    link = "".join(str(f.get("link") or "").split())
    got = read(link)
    product = str(f.get("product") or got["product"])
    version, sha = str(f.get("version") or got["version"]).strip(), str(f.get("sha") or "").strip().lower()
    kind = str(f.get("kind") or got["kind"])
    if product not in library.PRODUCTS or kind not in (library.PRODUCTS[product].get("kinds") or [kind]):
        raise Stop(400, "Choose what this file is: its product and its kind.")
    if not library.WORD.match(version):
        raise Stop(400, f"Type the version of {got['name']}, such as 2.19.0.")
    if sha and not library.SHA.match(sha):
        raise Stop(400, "The SHA-256 has 64 characters, 0 to 9 and a to f.")
    d = library.disk()
    if not d["ok"]:
        raise Stop(503, d["why"])
    if c.s.scalars(select(LibraryFile.id).where(LibraryFile.name == got["name"], LibraryFile.state.in_(("kept", "part", "checking")))).first():
        raise Stop(409, f"{got['name']} is in the library already, or on its way.")
    row = LibraryFile(
        id=new_id(), product=product, version=version, kind=kind, platform=got["platform"] or "Linux x86-64", name=got["name"], size=0, sha=sha, state="part", server=tasks.me(), way="fetch",
        url=got["plain"], by=c.me, meta={"sums": ""},
    )  # fmt: skip
    c.s.add(row)
    c.s.flush()
    c.audit("Library fetch started", f"{library.PRODUCTS[product]['label']} {version}", f"{got['name']}, from {SITE}, with a link of the Nutanix portal")
    tid = tasks.begin(c.s, "library", row.id, f"Fetch {got['name']} from Nutanix", by=c.me, by_name=c.name)
    c.s.commit()
    job = (tid, row.id, (link, "", DOMAIN))
    if libfetch.INLINE:
        libfetch.run(*job)
    else:
        threading.Thread(target=libfetch.run, args=job, daemon=True).start()
    return tid
