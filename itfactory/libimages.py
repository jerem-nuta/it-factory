"""2.6g: ISOs and disk images between the Software library and the Prism Centrals (sample 5 of 2.6g).

Jerem, 22 December 2026, 11:11: "Also push qcow files"; 11:12: "Windows server , Linux isos".

Add: Prism Central copies the file itself, from a link of the library for this file only, and compares its SHA-256 (POST
/api/vmm/v4.0/content/images). Copy: an image made there comes into the library (GET /api/vmm/v4.0/content/images/{id}/file). Both with the
account that writes of IT operations, both in Activity. Nothing is written in a Prism Central before a person presses Run it.
"""

import datetime as dt
import hashlib
import re
import threading

import httpx
from sqlalchemy import select

from . import config, db, dr, itops, library, prismdr, prismwrite, tasks, web
from .core import Ctx, Stop, record
from .net import Refused
from .tables import Element, LibraryFile, new_id

IMAGES = "/api/vmm/v4.0/content/images"
CATEGORY = "NKPImage"  # 2.7d (Jerem, 24 December 2026, 09:22: "Using a tag ? Maybe or catégories"): its value is the version of NKP
WHY = "The node images of NKP, by version. Put by IT Factory."
DISK = (".qcow2", ".img", ".raw", ".vmdk")
INLINE = False  # tests
STREAM = None  # tests: gives the bytes of an image of a pretended Prism Central


def prisms(s) -> list[dict]:
    """The Prism Centrals that have an address for their readings."""
    return [
        {"id": e.id, "name": e.name}
        for e in s.scalars(select(Element).where(Element.kind == "Prism Central").order_by(Element.name))
        if ((e.meta or {}).get("prism") or {}).get("url")
    ]


def where(s, pc_id: str) -> dict:
    """The clusters and the images of a Prism Central, read now."""
    try:
        with itops.writer(s, pc_id) as get:
            st, ans, _ = get("GET", "/api/clustermgmt/v4.0/config/clusters?$page=0&$limit=100")
            if st != 200:
                raise Refused(prismwrite.why(st, ans, "read its clusters"))
            clusters = [
                {"id": str(x.get("extId")), "name": str(x.get("name"))}
                for x in ans.get("data") or []
                if "PRISM_CENTRAL" not in str((x.get("config") or {}).get("clusterFunction") or "")
            ]
            images, page = [], 0
            while page < 20:
                st, ans, _ = get("GET", f"{IMAGES}?$page={page}&$limit=100")
                if st != 200:
                    raise Refused(prismwrite.why(st, ans, "read its images"))
                rows = ans.get("data") or []
                images += [
                    {
                        "id": str(x.get("extId")),
                        "name": str(x.get("name") or ""),
                        "iso": x.get("type") == "ISO_IMAGE",
                        "size": int(x.get("sizeBytes") or 0),
                        "sha": str((x.get("checksum") or {}).get("hexDigest") or "") if len(str((x.get("checksum") or {}).get("hexDigest") or "")) == 64 else "",
                    }
                    for x in rows
                ]
                page += 1
                if len(rows) < 100:
                    break
    except Refused as e:
        raise Stop(502, str(e)) from None
    except httpx.HTTPError as e:
        raise Stop(502, web.why(e)) from None
    return {"clusters": sorted(clusters, key=lambda x: x["name"].lower()), "images": sorted(images, key=lambda x: x["name"].lower())}


def base() -> str:
    """The address of this IT Factory, as a VM or a Prism Central calls it."""
    return f"https://{config.HOST}{'' if config.HTTPS_PORT == '443' else ':' + config.HTTPS_PORT}"


def add(c: Ctx, x: LibraryFile, f: dict) -> str:
    """The file becomes an image of a Prism Central. Gives the id of the task."""
    library.boss(c)
    if not x.name.lower().endswith(library.IMAGES):
        raise Stop(400, "Prism Central takes an ISO or a disk image (qcow2, img, raw, vmdk).")
    pc = c.s.get(Element, str(f.get("pc") or ""))
    name, clusters = str(f.get("name") or "").strip(), [str(i) for i in f.get("clusters") or []]
    if pc is None or not any(p["id"] == pc.id for p in prisms(c.s)):
        raise Stop(400, "Choose the Prism Central.")
    if not 1 <= len(name) <= 200:
        raise Stop(400, "Type the name of the image.")
    if not clusters:
        raise Stop(400, "Choose one cluster at least.")
    there = where(c.s, pc.id)
    if any(i["name"].lower() == name.lower() for i in there["images"]):
        raise Stop(409, f"{pc.name} has an image called {name} already.")
    known = {k["id"]: k["name"] for k in there["clusters"]}
    if any(k not in known for k in clusters):
        raise Stop(400, "A cluster is not on this Prism Central.")
    token, until = library.link(c, x, 6)
    doc = {
        "name": name,
        "description": str(f.get("description") or "")[:1000],
        "type": "ISO_IMAGE" if x.name.lower().endswith(".iso") else "DISK_IMAGE",
        "checksum": {"$objectType": "vmm.v4.content.ImageSha256Checksum", "hexDigest": x.sha},
        "source": {"$objectType": "vmm.v4.content.UrlSource", "url": f"{base()}/library/f/{token}"},
        "clusterLocationExtIds": clusters,
    }
    cat = nkp_of(x)  # 2.7d: a node image of NKP gets the category that says its version
    more = f", with the category {CATEGORY}: {cat}" if cat else ""
    c.audit("Image sent to Prism Central", name, f"{x.name} to {pc.name}, on {', '.join(known[k] for k in clusters)}, from a link that ends {until:%d %b %H:%M} UTC{more}")
    tid = tasks.begin(c.s, "library", x.id, f"{name} to {pc.name}", by=c.me, by_name=c.name, total=100)
    c.s.commit()
    args = (tid, x.id, pc.id, pc.name, doc, c.me, cat)
    if INLINE:
        _add(*args)
    else:
        threading.Thread(target=_add, args=args, daemon=True).start()
    return tid


def _add(tid: str, fid: str, pc_id: str, pc: str, doc: dict, who: str, cat: str = "") -> None:
    w = tasks.Work(tid)
    try:
        with db.session() as s, itops.writer(s, pc_id) as get:
            made = prismdr.ensure_category(get, CATEGORY, cat, WHY) if cat else {"state": "exists", "ext": ""}
            if made["state"] == "failed":
                st, ans, r = 0, {}, made
            else:
                if cat:
                    doc = doc | {"categoryExtIds": [made.get("ext") or prismdr.find_category(get, CATEGORY, cat)]}
                st, ans = prismdr._send(get, "POST", IMAGES, doc, {})
                r = (
                    prismwrite.follow(get, ans, wait=6 * 3600, tell=lambda pct: w.count(pct, 100))
                    if 200 <= st < 300
                    else {"state": "failed", "detail": prismwrite.why(st, ans, "add this image")}
                )
        good = r["state"] != "failed"
        said = (
            f"{doc['name']} is on {pc}."
            if good
            else r["detail"] + " If it speaks of a certificate or a download: this Prism Central must trust the CA of IT Factory, and reach " + base() + "."
        )
        with db.session() as s:
            if good:
                x = s.get(LibraryFile, fid)
                x.meta = x.meta | {
                    "on": [
                        *[o for o in x.meta.get("on", []) if (o["pc"], o["name"]) != (pc, doc["name"])],
                        {"pc": pc, "name": doc["name"], "at": dt.datetime.now(dt.UTC).isoformat()[:16]},
                    ]
                }
            record(s, who, "", "Image on Prism Central" if good else "Image refused by Prism Central", doc["name"], said[:600])
            s.commit()
        w.end("done" if good else "failed", said[:500])
    except Exception as e:
        w.end("failed", str(e)[:300] if isinstance(e, Refused) else web.why(e) if isinstance(e, httpx.HTTPError) else type(e).__name__)


def nkp_of(x: LibraryFile) -> str:
    """The version of NKP a file is a node image of, or nothing."""
    return x.version if x.product == "nkp" and x.kind == "Disk image" and re.fullmatch(r"\d+\.\d+\.\d+", x.version or "") else ""


def add_many(c: Ctx, f: dict) -> dict:
    """2.7d (Jerem, 24 December 2026, 10:01 and 10:06): several files to several Prism Centrals and their clusters, in one go.

    f: {"files": [ids], "targets": [{"pc": id, "clusters": [extIds]}]}. Each image keeps the name of its file. Everything is checked before the first
    one starts; an image that a Prism Central has already under that name is left as it is, and said. Gives {"tasks": [...], "skipped": [...]}.
    """
    library.boss(c)
    ids, targets = [str(i) for i in f.get("files") or []], [t for t in f.get("targets") or [] if isinstance(t, dict)]
    if not ids or not targets:
        raise Stop(400, "Choose one file and one Prism Central at least.")
    if len(ids) * len(targets) > 40:
        raise Stop(400, "40 images at most in one go: send them in two times.")
    files = []
    for i in ids:
        x = c.s.get(LibraryFile, i)
        if x is None or x.state != "kept" or not x.name.lower().endswith(library.IMAGES) or library.there(x):
            raise Stop(400, f"{x.name if x else 'A file'} cannot be sent: it is not kept on this server, or it is not an ISO or a disk image.")
        files.append(x)
    seen = {}
    for t in targets:
        pc = c.s.get(Element, str(t.get("pc") or ""))
        if pc is None or not any(p["id"] == pc.id for p in prisms(c.s)) or not t.get("clusters"):
            raise Stop(400, "Choose the Prism Central, and one of its clusters at least.")
        seen[pc.id] = (pc, where(c.s, pc.id))
        if any(str(k) not in {k["id"] for k in seen[pc.id][1]["clusters"]} for k in t["clusters"]):
            raise Stop(400, f"A cluster is not on {pc.name}.")
    tasks_, skipped = [], []
    for x in files:
        for t in targets:
            pc, there = seen[str(t["pc"])]
            if any(i["name"].lower() == x.name.lower() for i in there["images"]):
                skipped.append({"file": x.name, "pc": pc.name, "why": "It has an image of this name already"})
                continue
            tasks_.append(add(c, x, {"pc": pc.id, "name": x.name, "clusters": t["clusters"], "description": str(f.get("description") or "")}))
    return {"tasks": tasks_, "skipped": skipped}


def mark(c: Ctx, f: dict) -> dict:
    """Put the category NKPImage: <version> on an image that a Prism Central has already (sample 13). f: {"pc", "image": its name, "version"}."""
    library.boss(c)
    pc, name, version = c.s.get(Element, str(f.get("pc") or "")), str(f.get("image") or ""), str(f.get("version") or "")
    if pc is None or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise Stop(400, "Choose the Prism Central, and the version of NKP this image is made for, such as 2.19.0.")
    try:
        with itops.writer(c.s, pc.id) as get:
            ext = next((i["id"] for i in where(c.s, pc.id)["images"] if i["name"] == name and not i["iso"]), "")
            if not ext:
                raise Stop(404, f"{name} is not a disk image of {pc.name} any more.")
            made = prismdr.ensure_category(get, CATEGORY, version, WHY)
            if made["state"] == "failed":
                raise Refused(made["detail"])
            cat = made.get("ext") or prismdr.find_category(get, CATEGORY, version)
            st, ans, _ = get("GET", f"/api/prism/v4.0/config/categories?$filter=key eq '{CATEGORY}'&$limit=100")
            every = {str(x.get("extId")) for x in (ans.get("data") or [] if st == 200 else [])}

            def edit(doc):
                have = [str(i) for i in doc.get("categoryExtIds") or []]
                if cat in have:
                    return False
                doc["categoryExtIds"] = [i for i in have if i not in every] + [cat]  # one version on an image
                return None

            r = prismwrite.change(get, "image", ext, edit, f"put the category on {name}")
    except Refused as e:
        raise Stop(502, str(e)) from None
    except httpx.HTTPError as e:
        raise Stop(502, web.why(e)) from None
    if r["state"] == "failed":
        raise Stop(502, r["detail"])
    c.audit("Category put on an image", name, f"{CATEGORY}: {version}, on {pc.name}")
    return {"ok": True, "was": r["state"] == "exists"}


def copy(c: Ctx, f: dict) -> str:
    """An image of a Prism Central comes into the library. Gives the id of the task."""
    library.boss(c)
    pc = c.s.get(Element, str(f.get("pc") or ""))
    p, v = str(f.get("product") or ""), str(f.get("version") or "").strip()
    if pc is None or p not in library.PRODUCTS:
        raise Stop(400, "Choose the Prism Central and the product.")
    if not library.WORD.match(v):
        raise Stop(400, "Type the version.")
    i = next((i for i in where(c.s, pc.id)["images"] if i["id"] == str(f.get("image") or "")), None)
    if i is None:
        raise Stop(404, f"This image is not on {pc.name} any more.")
    d = library.disk()
    if not d["ok"] or i["size"] > d["free"] - 2 * 1024**3:
        raise Stop(507, d["why"] or f"Not enough room: this image needs {i['size'] / 1e9:.1f} GB, and {d['free'] / 1e9:.1f} GB are free.")
    if i["sha"] and c.s.scalars(select(LibraryFile).where(LibraryFile.sha == i["sha"], LibraryFile.state.in_(("kept", "retired")))).first():
        raise Stop(409, "This image is in the library already: same SHA-256.")
    ext = ".iso" if i["iso"] else ".qcow2"
    name = "".join(ch if ch.isalnum() or ch in "._+~()-" else "-" for ch in i["name"]).lstrip("._+~()-")[:180] or "image"
    x = LibraryFile(
        id=new_id(),
        product=p,
        version=v,
        kind="ISO" if i["iso"] else "Disk image",
        platform="",
        name=name if name.lower().endswith(library.IMAGES) else name + ext,
        size=i["size"],
        sha=i["sha"],
        state="part",
        server=tasks.me(),
        way="prism",
        url="",
        by=c.me,
        meta={"from": pc.name, "sum": f"kept by {pc.name}" if i["sha"] else f"as first seen on {pc.name}: it kept none"} | ({} if i["sha"] else {"first": True}),
    )
    c.s.add(x)
    c.s.flush()
    c.audit("Image copied from Prism Central", i["name"], f"From {pc.name} to the library, {i['size'] / 1e9:.1f} GB")
    tid = tasks.begin(c.s, "library", x.id, f"{i['name']} from {pc.name}", by=c.me, by_name=c.name, total=i["size"])
    c.s.commit()
    args = (tid, x.id, pc.id, i["id"])
    if INLINE:
        _copy(*args)
    else:
        threading.Thread(target=_copy, args=args, daemon=True).start()
    return tid


def _bytes(s, pc_id: str, ext: str):
    """The bytes of an image, as this Prism Central sends them."""
    if STREAM is not None:
        yield from STREAM(ext)
        return
    pc = s.get(Element, pc_id)
    url = pc.meta["prism"]["url"].rstrip("/")
    login, password = dr._account(s, {"acc": itops.account(s), "env": "", "name": "Software library"})
    web.check_target(url)
    with itops.writer(s, pc_id) as get:
        number = get.of("vmm")
    with web.client(web.published_cas(s), timeout=120) as cl, cl.stream("GET", f"{url}/api/vmm/{number}/content/images/{ext}/file", auth=httpx.BasicAuth(login, password)) as r:
        if r.status_code != 200:
            raise Refused(f"Prism Central answered {r.status_code} when asked for the file of this image.")
        yield from r.iter_bytes(1 << 20)


def _copy(tid: str, fid: str, pc_id: str, ext: str) -> None:
    w = tasks.Work(tid)
    p = None
    try:
        h, n = hashlib.sha256(), 0
        with db.session() as s:
            x = s.get(LibraryFile, fid)
            p, want, name = library.path(x), x.sha, x.name
            with open(p, "wb") as out:
                for piece in _bytes(s, pc_id, ext):
                    h.update(piece)
                    out.write(piece)
                    n += len(piece)
                    w.count(n)
                    if w.stop:
                        raise Refused("Stopped.")
        got = h.hexdigest()
        if want and got != want:
            raise Refused("Its SHA-256 is not the one Prism Central has: nothing was kept.")
        if not n:
            raise Refused("Prism Central sent an empty file.")
        with db.session() as s:
            x = s.get(LibraryFile, fid)
            x.sha, x.size = got, n
            library.keep(s, x)
            record(s, x.by, "", "Library file kept", name, f"From {x.meta['from']}, SHA-256 {got[:16]}…")
            s.commit()
        w.end("done", f"{name} is kept.")
    except Exception as e:
        said = str(e) if isinstance(e, Refused) else web.why(e) if isinstance(e, httpx.HTTPError) else type(e).__name__
        if p is not None:
            p.unlink(missing_ok=True)
        with db.session() as s:
            x = s.get(LibraryFile, fid)
            if x is not None:
                x.state, x.meta = "refused", {"why": said[:300]}
            s.commit()
        w.end("failed", said[:300])
