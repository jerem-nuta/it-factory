"""2.6g: Applications, Software library, and its rules in Administration (samples 1 to 9 of 2.6g).

See library.py, libfetch.py, libimages.py, buildsets.py and buildvm.py.

Who sees the menu sees the products open to everyone, and those given to one of their AD groups. Who manages it uploads, fetches, retires,
copies to Prism Central and builds. Deleting a kept file takes two of them. A download goes through a link that ends.
"""

import re

from fastapi import Depends, File, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from .. import buildsets, buildvm, config, directory, libfetch, libimages, libnutanix, liboracle, library, libversions, menus, registry
from ..answer import APIRouter
from ..core import Ctx, Stop, admin, signed_in
from ..db import session
from ..tables import LibraryBuild, LibraryFile
from . import databases
from .sign_in import open_directory

router = APIRouter()


class FormIn(BaseModel):
    """A form of the library: its fields are checked one by one where they are used."""

    form: dict = Field(default_factory=dict)


class Rules(BaseModel):
    """Administration, Software library."""

    hours: int = Field(6, ge=1, le=168)
    keep: int = Field(3, ge=1, le=50)
    warn: int = Field(80, ge=50, le=95)
    proxy: str = Field("", max_length=200)
    products: dict[str, dict] = Field(default_factory=dict)


def _seen(c: Ctx) -> None:
    if not menus.sees(c, "library"):
        raise Stop(403, "Your groups do not see the Software library.")


def _ok(c: Ctx, **more) -> dict:
    """Save. The pages of the library read the library again, not the whole state."""
    c.s.commit()
    return {"ok": True, **more}


def _file(c: Ctx, file_id: str) -> LibraryFile:
    """A file this person may see."""
    _seen(c)
    x = c.s.get(LibraryFile, file_id)
    if x is None or not library.sees(c, x.product):
        raise Stop(404, "This file is not in the library.")
    return x


def _build(c: Ctx, build_id: str) -> LibraryBuild:
    _seen(c)
    x = c.s.get(LibraryBuild, build_id)
    if x is None or not library.sees(c, buildsets.KITS[x.kit]["product"]):
        raise Stop(404, "This build is not here any more.")
    return x


def file_view(s, x: LibraryFile, boss: bool) -> dict:
    """One line of a product."""
    m = x.meta
    out = {
        "id": x.id,
        "product": x.product,
        "version": x.version,
        "kind": x.kind,
        "platform": x.platform,
        "name": x.name,
        "size": x.size,
        "sha": x.sha,
        "state": x.state,
        "way": x.way,
        "by": x.by,
        "at": x.at.isoformat(),
        "downloads": x.downloads,
        "sum": m.get("sum", ""),
        "first": bool(m.get("first")),
        "release": m.get("release", ""),
        "patch": m.get("patch", ""),
        "from": m.get("from", ""),
        "on": m.get("on", []),
        "missing": library.there(x) if x.state in ("kept", "retired") else "",
        "image": x.name.lower().endswith(library.IMAGES),
    }
    if boss:
        out |= {
            "url": x.url,
            "have": len(m.get("have", [])),
            "parts": library.parts(x.size),
            "why": m.get("why") or (f"Its SHA-256 is {m['got'][:16]}…, not the one given." if m.get("got") else ""),
            "ask": m.get("ask"),
            "used": library.used_by(s, x) if x.state in ("kept", "retired") else [],
        }
    return out


def build_view(x: LibraryBuild, whole: bool = False) -> dict:
    """A build: its steps and where it is; whole: its log and its files too."""
    m = x.meta
    out = {
        "id": x.id,
        "kit": x.kit,
        "engine": buildsets.KITS[x.kit]["engine"],
        "system": x.system,
        "label": buildsets.SYSTEMS.get(x.system, {}).get("label", x.system),
        "vm": x.vm,
        "state": x.state,
        "at": x.at.isoformat(),
        "end": x.done.isoformat() if x.done else "",
        "by": x.by,
        "byName": m.get("byName", ""),
        "for": m.get("for", "image"),
        "phase": m.get("phase", ""),
        "why": m.get("why", ""),
        "seconds": sum(m.get("done", {}).values()),
        "key": bool(m.get("key")),
        "file": buildsets.file(x.kit, x.system),
    }
    if whole:
        out |= {
            "steps": [{"k": s["k"], "t": s["t"], "why": s["why"], "sec": m.get("done", {}).get(s["k"])} for s in m.get("steps", [])],
            "cur": m.get("cur", ""),
            "since": (m.get("since") or {}).get(m.get("cur", "")),
            "tail": m.get("tail", []),
            "log": x.log[-6000:],
            "disks": m.get("disks", {}),
            "os": m.get("os", ""),
            "cpu": m.get("cpu", 0),
            "fp": m.get("fp", ""),
            "user": m.get("user", ""),
            "after": m.get("after", ""),
            "packed": m.get("packed", ""),
            "packWhy": m.get("packWhy", ""),
            "script": x.script if x.state != "running" else "",
            "runbook": x.runbook,
        }
    return out


@router.get("/api/library")
def look(c: Ctx = Depends(signed_in)):
    """The library: the products this person sees, their files, the build sets and their last builds."""
    _seen(c)
    r, boss = library.rules(c.s), menus.manages(c, "library")
    seen = [k for k in list(library.PRODUCTS) if library.sees(c, k, r)]
    states = ("kept", "retired", "part", "checking", "refused") if boss else ("kept",)
    files = [file_view(c.s, x, boss) for x in c.s.scalars(select(LibraryFile).where(LibraryFile.product.in_(seen), LibraryFile.state.in_(states)).order_by(LibraryFile.at.desc()))]
    sets = [k for k, v in buildsets.KITS.items() if v["product"] in seen]
    builds = [build_view(x) for x in c.s.scalars(select(LibraryBuild).where(LibraryBuild.kit.in_(sets)).order_by(LibraryBuild.at.desc()).limit(60))]
    d = library.disk()
    return {
        "manage": boss,
        "images": registry.may(c)["see"],  # 2.7b: the tab Container images
        "hours": r["hours"],
        "warn": r["warn"],
        "disk": d if boss or not d["ok"] else {k: d[k] for k in ("ok", "why")},
        "groups": library.groups(r),
        "distros": list(library.DISTROS),  # 2.7b: the families of the view Distributions; the others are applications
        "products": [
            {
                "key": k,
                "label": p["label"],
                "group": p["group"],
                "about": p["about"],
                "kinds": p["kinds"],
                "note": library.note(r, k),
                "who": library.seen_by(r, k),
                "fetch": [w for w, _, _ in libfetch.KNOWN.get(k, [])],
                "like": libfetch.LIKE.get(k, ""),
                "own": k.startswith(library.OWN),
            }
            for k, p in list(library.PRODUCTS.items())
            if k in seen
        ],
        "files": files,
        "builds": builds,
        "ndb": buildsets.NDB,
        "sets": [
            {
                "key": k,
                "label": v["label"],
                "profile": v["profile"],
                "holds": v["holds"],
                "note": v["note"],
                "systems": [
                    {"key": y, "label": z["label"], "ver": buildsets.version(k, y), "listed": buildsets.SAYS[(k, y)][0], "says": buildsets.SAYS[(k, y)][1]} for y, z in buildsets.SYSTEMS.items()
                ],
            }
            for k, v in buildsets.KITS.items()
            if k in sets
        ],
    }


@router.post("/api/library/apps")
def add_app(body: FormIn, c: Ctx = Depends(signed_in)):
    """Add an application of the lab to the library: POST /api/library/apps. Activity: "Library application added"."""
    return _ok(c, key=library.add_app(c, body.form))


@router.delete("/api/library/apps/{key}")
def drop_app(key: str, c: Ctx = Depends(signed_in)):
    """Take it off, when it has no file: DELETE /api/library/apps/{key}. Activity: "Library application removed"."""
    library.drop_app(c, key)
    return _ok(c)


# ---------- the downloads of Oracle (2.7b)


@router.post("/api/library/oracle/look")
def oracle_look(body: FormIn, c: Ctx = Depends(signed_in)):
    """The files that the script of Oracle names: POST /api/library/oracle/look. Nothing is called, nothing is kept."""
    library.boss(c)
    return {"files": liboracle.look(c.s, str(body.form.get("script") or ""))}


@router.post("/api/library/oracle")
def oracle_fetch(body: FormIn, c: Ctx = Depends(signed_in)):
    """Fetch the files chosen, with the access token of the person: POST /api/library/oracle. The script and the token stay in memory only."""
    return _ok(c, tasks=liboracle.start(c, body.form))


# ---------- upload


@router.post("/api/library/nutanix/look")
def nutanix_look(body: FormIn, c: Ctx = Depends(signed_in)):
    """What a link of the Nutanix portal says: POST /api/library/nutanix/look. Nothing is called, nothing is kept."""
    library.boss(c)
    return libnutanix.look(c.s, str(body.form.get("link") or ""))


@router.post("/api/library/nutanix")
def nutanix_fetch(body: FormIn, c: Ctx = Depends(signed_in)):
    """Fetch one file with the link of the person: POST /api/library/nutanix. The link stays in memory only. Activity: "Library fetch started"."""
    return {"ok": True, "task": libnutanix.start(c, body.form)}


@router.get("/api/library/inbox")
def inbox(c: Ctx = Depends(signed_in)):
    """2.7e: the files brought to the server with scp, waiting in the folder inbox of the library: GET /api/library/inbox. Who manages the library."""
    from .. import libinbox

    return libinbox.rows(c)


@router.post("/api/library/inbox")
def inbox_take(body: FormIn, c: Ctx = Depends(signed_in)):
    """Take one of them into the library, its SHA-256 compared: POST /api/library/inbox. Activity: "Library file taken from the inbox"."""
    from .. import libinbox

    return {"ok": True, "task": libinbox.take(c, body.form)}


@router.post("/api/library/guess")
def guess(body: FormIn, c: Ctx = Depends(signed_in)):
    """What the name of a file says of it."""
    library.boss(c)
    return library.guess(str(body.form.get("name") or "")[:200])


@router.post("/api/library/files")
def begin(body: FormIn, c: Ctx = Depends(signed_in)):
    """A new upload, or one that was cut: the parts it has already."""
    x = library.begin(c, body.form)
    return _ok(c, id=x.id, have=x.meta.get("have", []), part=library.PART, parts=library.parts(x.size))


@router.post("/api/library/files/{file_id}/parts/{n}")
def part(file_id: str, n: int, part: UploadFile = File(), c: Ctx = Depends(signed_in)):
    """One part of 16 MB, at its place."""
    x = library.put(c, file_id, n, part.file.read(library.PART + 1))
    c.s.commit()
    return {"ok": True, "have": len(x.meta["have"])}


@router.post("/api/library/files/{file_id}/done")
def finish(file_id: str, c: Ctx = Depends(signed_in)):
    """Every part is there: its SHA-256 is computed and compared."""
    return {"ok": True, "task": library.finish(c, file_id)}


# ---------- what is done with a file


@router.post("/api/library/files/{file_id}/link")
def link(file_id: str, body: FormIn, c: Ctx = Depends(signed_in)):
    """A link to this file, for this file only. The licence note is given with it."""
    x = _file(c, file_id)
    if x.state == "retired" and not menus.manages(c, "library"):
        raise Stop(404, "This file is not in the library.")
    hours = int(body.form.get("hours") or 0) or None
    token, until = library.link(c, x, hours)
    c.audit("Library link made", x.name, f"{library.PRODUCTS[x.product]['label']} {x.version}, until {until:%d %b %H:%M} UTC")
    url = f"{libimages.base()}/library/f/{token}"
    return _ok(
        c,
        url=url,
        until=until.isoformat(),
        curl=f"curl -fSo {x.name} '{url}'\necho '{x.sha}  {x.name}' | sha256sum -c",
        cloudinit=f"  - [bash, -c, \"curl -fsSo /opt/src/{x.name} '{url}' && echo '{x.sha}  /opt/src/{x.name}' | sha256sum -c\"]",
    )


@router.post("/api/library/files/{file_id}/retire")
def retire(file_id: str, body: FormIn, c: Ctx = Depends(signed_in)):
    """Retire: hidden from who only sees the library, kept for what uses it. Or bring it back."""
    library.boss(c)
    x = _file(c, file_id)
    on = bool(body.form.get("on", True))
    if x.state != ("kept" if on else "retired"):
        raise Stop(400, "This file is not in the state that this button changes.")
    x.state, x.changed = ("retired" if on else "kept"), library.now()
    x.meta = {k: v for k, v in x.meta.items() if k != "ask"}
    c.audit("Library file retired" if on else "Library file back", x.name)
    return _ok(c)


@router.post("/api/library/files/{file_id}/delete")
def delete(file_id: str, body: FormIn, c: Ctx = Depends(signed_in)):
    """Delete. An upload that did not end: at once. A file that was kept: retired first, used by nothing, asked by one person and approved by another."""
    library.boss(c)
    x = _file(c, file_id)
    label = f"{library.PRODUCTS[x.product]['label']} {x.version}"
    if x.state in ("part", "refused"):
        library.remove(c.s, x)
        c.audit("Library upload removed", x.name, label)
        return _ok(c, deleted=True)
    if x.state != "retired":
        raise Stop(400, "Retire this file first: what uses it goes on, and nobody new takes it.")
    used = library.used_by(c.s, x)
    if used:
        raise Stop(409, f"This file is used by {', '.join(used[:3])}{' and more' if len(used) > 3 else ''}.")
    ask = x.meta.get("ask")
    if body.form.get("no"):
        x.meta = {k: v for k, v in x.meta.items() if k != "ask"}
        c.audit("Library deletion refused", x.name, f"Asked by {ask['by'] if ask else 'nobody'}")
        return _ok(c)
    if not ask:
        x.meta = x.meta | {"ask": {"by": c.me, "name": c.name}}
        c.audit("Library deletion asked", x.name, label)
        return _ok(c, asked=True)
    if ask["by"] == c.me:
        raise Stop(403, "Another person who manages the library approves this deletion.")
    library.remove(c.s, x)
    c.audit("Library file deleted", x.name, f"{label}, {x.size / 1e9:.2f} GB, asked by {ask['name']}")
    return _ok(c, deleted=True)


# ---------- the project sites, and Prism Central


@router.get("/api/library/versions/{product}")
def product_versions(product: str, what: str = "", c: Ctx = Depends(signed_in)):
    """2.6j: the versions there are on the site of the project, by major version, and the ones NDB lists. For who manages the library."""
    return libversions.versions(c, product, what)


@router.post("/api/library/address")
def address(body: FormIn, c: Ctx = Depends(signed_in)):
    """The address of a version on the site of its project, before anything is called."""
    library.boss(c)
    f = body.form
    return libfetch.address(str(f.get("product") or ""), str(f.get("what") or ""), str(f.get("version") or "").strip()) | {"proxy": library.rules(c.s)["proxy"]}


@router.post("/api/library/fetch")
def fetch(body: FormIn, c: Ctx = Depends(signed_in)):
    """Fetch it, through the proxy of the lab."""
    return {"ok": True, "task": libfetch.start(c, body.form)}


@router.get("/api/library/prisms")
def prisms(c: Ctx = Depends(signed_in)):
    """The Prism Centrals that can be called."""
    library.boss(c)
    return {"prisms": libimages.prisms(c.s)}


@router.get("/api/library/prisms/{pc_id}")
def prism(pc_id: str, c: Ctx = Depends(signed_in)):
    """The clusters and the images of one Prism Central, read now."""
    library.boss(c)
    return libimages.where(c.s, pc_id)


@router.post("/api/library/prism")
def to_prisms(body: FormIn, c: Ctx = Depends(signed_in)):
    """Several files to several Prism Centrals and their clusters: POST /api/library/prism. Activity: "Image sent to Prism Central", once for each."""
    return {"ok": True} | libimages.add_many(c, body.form)


@router.post("/api/library/prism/category")
def prism_category(body: FormIn, c: Ctx = Depends(signed_in)):
    """Put the category NKPImage on an image of a Prism Central: POST /api/library/prism/category. Activity: "Category put on an image"."""
    got = libimages.mark(c, body.form)
    c.s.commit()
    return got


@router.post("/api/library/files/{file_id}/prism")
def to_prism(file_id: str, body: FormIn, c: Ctx = Depends(signed_in)):
    """Add this ISO or disk image to a Prism Central."""
    library.boss(c)
    x = _file(c, file_id)
    if x.state != "kept":
        raise Stop(400, "This file is not kept yet, or it is retired.")
    return {"ok": True, "task": libimages.add(c, x, body.form)}


@router.post("/api/library/copy")
def from_prism(body: FormIn, c: Ctx = Depends(signed_in)):
    """Copy an image of a Prism Central into the library."""
    return {"ok": True, "task": libimages.copy(c, body.form)}


# ---------- the build sets


@router.get("/api/library/sets/{kit}/{system}")
def kit(kit: str, system: str, c: Ctx = Depends(signed_in)):
    """A build set on a system: its steps, its script, and what NDB says of it."""
    _seen(c)
    if (kit, system) not in buildsets.SAYS or not library.sees(c, buildsets.KITS[kit]["product"]):
        raise Stop(404, "There is no such set.")
    text = buildsets.script(kit, system)
    packs = [
        {"id": x.id, "name": x.name, "at": x.at.isoformat(), "size": x.size}
        for x in c.s.scalars(select(LibraryFile).where(LibraryFile.kind == "Source pack", LibraryFile.state == "kept").order_by(LibraryFile.at.desc()))
        if x.platform == buildsets.SYSTEMS[system]["label"] and x.name.startswith(f"sources-{kit}-{system}-") and not library.there(x)
    ]
    return {
        "kit": kit,
        "system": system,
        "label": buildsets.SYSTEMS[system]["label"],
        **{k: buildsets.KITS[kit][k] for k in ("engine", "profile", "home", "data", "logs", "server", "time")},
        "name": buildsets.KITS[kit]["label"],
        "listed": buildsets.SAYS[(kit, system)][0],
        "says": buildsets.says(kit, system),
        "file": buildsets.file(kit, system),
        "script": text,
        "steps": [x | {"cmd": buildsets.body(text, "do_" + x["k"])} for x in buildsets.steps(text)],
        "packs": packs,
        "proxy": library.rules(c.s)["proxy"] if menus.manages(c, "library") else "",
        "manage": menus.manages(c, "library"),
    }


@router.post("/api/library/hostkey")
def hostkey(body: FormIn, c: Ctx = Depends(signed_in)):
    """The SSH key a VM shows. No user and no password is sent."""
    library.boss(c)
    return buildvm.host_key(str(body.form.get("host") or "").strip(), int(body.form.get("port") or 22))


@router.post("/api/library/check")
def check(body: FormIn, c: Ctx = Depends(signed_in)):
    """Read the VM: its system, its disks, its network. Nothing is written on it."""
    library.boss(c)
    out = buildvm.check(body.form)
    c.audit("Build VM read", str(body.form.get("host") or "")[:200], f"{out['os']}, {len(out['disks'])} disks, {'ready' if out['ready'] else 'not ready'}")
    c.s.commit()
    return out


@router.post("/api/library/builds")
def build(body: FormIn, c: Ctx = Depends(signed_in)):
    """Build a set on the VM. The password is used once here, and never kept."""
    return {"ok": True, "id": buildvm.start(c, body.form)}


@router.get("/api/library/builds/{build_id}")
def one_build(build_id: str, c: Ctx = Depends(signed_in)):
    """A build: its steps, its log, and once it is good its runbook and its script."""
    return build_view(_build(c, build_id), True) | {"manage": menus.manages(c, "library")}


@router.post("/api/library/builds/{build_id}/{what}")
def act(build_id: str, what: str, c: Ctx = Depends(signed_in)):
    """Stop, Go on from the step, or Leave this VM."""
    x = _build(c, build_id)
    do = {"stop": buildvm.stop, "again": buildvm.again, "leave": buildvm.leave}.get(what)
    if do is None:
        raise Stop(404, "There is no such button.")
    do(c, x)
    return _ok(c)


@router.get("/api/library/builds/{build_id}/files/{what}")
def build_file(build_id: str, what: str, c: Ctx = Depends(signed_in)):
    """The runbook (.md), the script (.sh) or the log of a build."""
    x = _build(c, build_id)
    base = buildsets.file(x.kit, x.system).removesuffix(".sh")
    name, text = {"md": (base + ".md", x.runbook), "sh": (base + ".sh", x.script), "log": (base + ".log", x.log)}.get(what, ("", ""))
    if not text:
        raise Stop(404, "This build has no such file.")
    c.audit("Build file downloaded", name, x.vm)
    c.s.commit()
    return PlainTextResponse(text, headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


# ---------- Administration, Software library


@router.get("/api/admin/library")
def rules(c: Ctx = Depends(admin)):
    """The rules: the folder and its room, who sees what, the project sites, the links."""
    r = library.rules(c.s)
    return {
        "disk": library.disk(),
        "folder": str(library.folder()),
        "hours": r["hours"],
        "keep": r["keep"],
        "warn": r["warn"],
        "proxy": r["proxy"],
        "ndb": buildsets.NDB,
        "sites": [{"host": h, "for": w} for h, w in libfetch.SITES.items()],
        "products": [{"key": k, "label": p["label"], "group": p["group"], "groups": library.seen_by(r, k), "note": library.note(r, k)} for k, p in list(library.PRODUCTS.items())],
    }


@router.put("/api/admin/library")
def set_rules(body: Rules, c: Ctx = Depends(admin)):
    """Save the rules."""
    if body.proxy and not buildvm.PROXY.match(body.proxy.strip()):
        raise Stop(400, "The proxy is written http://name:port, without a user or a password.")
    clean = {}
    for k, v in body.products.items():
        if k not in library.PRODUCTS:
            raise Stop(400, f"There is no product {k[:40]}.")
        gs = list(dict.fromkeys(str(g).strip()[:200] for g in v.get("groups") or [] if str(g).strip()))
        clean[k] = {"groups": ["*"] if "*" in gs else gs, "note": str(v.get("note") or "").strip()[:300]}
    library.save(c, {"hours": body.hours, "keep": body.keep, "warn": body.warn, "proxy": body.proxy.strip(), "products": clean})
    return _ok(c)


@router.get("/api/admin/library/groups")
def groups(q: str = "", c: Ctx = Depends(admin)):
    """The AD groups whose name holds q, while it is typed (20 names, never their members)."""
    return ad_groups(c, q)


def ad_groups(c: Ctx, q: str) -> dict:
    """The same for the pages of another menu (2.6j: who sees a DevOps tool)."""
    d = databases._ad(c)
    if d is None:
        return {"groups": [], "all": True, "why": "No Active Directory is set in Settings."}
    opened = open_directory(c.s, d)
    c.s.commit()
    try:
        return {"groups": directory.find_groups(opened, q.strip()[:100]), "all": True}
    except directory.DirectoryProblem as e:
        raise Stop(503, f"{d.name} cannot be read. {e}") from None


# ---------- the links


@router.api_route("/library/f/{token}", methods=["GET", "HEAD"], include_in_schema=False)
def take(token: str, request: Request):
    """The file of a link that has not ended: for a person, a VM or a Prism Central. It takes a part of it too (Range)."""
    with session() as s:
        x = library.opened(s, token, request.client.host if request.client else "") if not config.READONLY else None
        if x is None:
            return JSONResponse({"error": "This link has ended, or it was never made. Make a new one in Applications, Software library."}, status_code=404, headers={"Cache-Control": "no-store"})
        p, name, sha = library.path(x), x.name, x.sha
        s.commit()
    kind = "application/octet-stream"
    return FileResponse(
        p,
        media_type=kind,
        headers={"Content-Disposition": f'attachment; filename="{re.sub(chr(34), "", name)}"', "X-SHA256": sha, "Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )
