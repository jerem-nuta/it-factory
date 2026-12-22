"""2.6j: Applications, DevOps tools, and the icons (devops.py, icons.py). The menu itself is checked in core.signed_in, as every menu."""

from fastapi import Depends, File, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from .. import devops, icons, library, menus
from ..answer import APIRouter
from ..core import Ctx, Stop, admin, put_setting, signed_in
from ..tables import AppIcon, DevopsTool, LibraryFile

router = APIRouter()


class ToolIn(BaseModel):
    """The form of a tool: its fields are checked one by one in devops.fill."""

    form: dict = Field(default_factory=dict)


class EveryIn(BaseModel):
    """Minutes between two readings by themselves."""

    every: int = Field(5, ge=1, le=120)


def _cli(c: Ctx) -> list[dict]:
    """The command line tools: the files of the library this person sees, with the newest of each."""
    if not menus.sees(c, "library"):
        return []
    r = library.rules(c.s)
    mine = [k for k in devops.CLI if library.sees(c, k, r)]
    files: dict[str, list[str]] = {}
    for k, v in c.s.execute(select(LibraryFile.product, LibraryFile.version).where(LibraryFile.product.in_(mine), LibraryFile.state == "kept").order_by(LibraryFile.at.desc())):
        files.setdefault(k, []).append(v)
    return [{"key": k, "label": library.PRODUCTS[k]["label"], "about": library.PRODUCTS[k]["about"], "files": len(files.get(k, [])), "ver": (files.get(k) or [""])[0]} for k in mine]


@router.get("/api/devops")
def tools(c: Ctx = Depends(signed_in)):
    """The tools this person sees, what a tool may be, and the command line tools of the library."""
    rows = [x for x in c.s.scalars(select(DevopsTool).order_by(func.lower(DevopsTool.name))) if x.key in devops.TOOLS and devops.sees(c, x)]
    return {
        "manage": menus.manages(c, "devops"),
        "every": devops.every(c.s),
        "groups": devops.GROUPS,
        "kinds": [{"key": k, "label": t["label"], "group": t["group"], "about": t["about"], "reads": bool(t["probe"]), "adds": t["adds"]} for k, t in devops.TOOLS.items()],
        "tools": [devops.view(c, x) for x in rows],
        "cli": _cli(c),
    }


@router.get("/api/devops/{tool_id}")
def tool(tool_id: str, c: Ctx = Depends(signed_in)):
    """One tool, with its lists (the job templates and the last jobs of AWX)."""
    return devops.view(c, devops.of(c, tool_id), whole=True)


@router.post("/api/devops")
def add(body: ToolIn, c: Ctx = Depends(signed_in)):
    """Add a tool, and read it at once. Activity: "Tool added"."""
    x = devops.add(c, body.form)
    c.s.commit()
    return devops.view(c, x, whole=True)


@router.put("/api/devops/{tool_id}")
def change(tool_id: str, body: ToolIn, c: Ctx = Depends(signed_in)):
    """Change a tool. Activity: "Tool changed"."""
    x = devops.of(c, tool_id)
    devops.change(c, x, body.form)
    c.s.commit()
    return devops.view(c, x, whole=True)


@router.delete("/api/devops/{tool_id}")
def remove(tool_id: str, c: Ctx = Depends(signed_in)):
    """Take a tool out of the list. Activity: "Tool removed"."""
    devops.remove(c, devops.of(c, tool_id))
    c.s.commit()
    return {"ok": True}


@router.post("/api/devops/{tool_id}/read")
def read(tool_id: str, c: Ctx = Depends(signed_in)):
    """Read now: for everyone who sees the tool."""
    x = devops.of(c, tool_id)
    if devops.TOOLS[x.key]["probe"]:
        devops.read(c.s, x)
        c.s.commit()
    return devops.view(c, x, whole=True)


@router.put("/api/devops-every")
def every(body: EveryIn, c: Ctx = Depends(admin)):
    """How often the tools are read by themselves. Activity: "DevOps tools changed"."""
    put_setting(c.s, devops.KEY, {"every": body.every})
    c.audit("DevOps tools changed", "", f"read every {body.every} minutes")
    c.s.commit()
    return {"ok": True}


@router.get("/api/devops-groups")
def groups(q: str = "", c: Ctx = Depends(signed_in)):
    """The AD groups whose name holds q, for who manages the menu: who sees one tool."""
    from .library import ad_groups

    devops.boss(c)
    return ad_groups(c, q)


# ---------- the icons


@router.get("/api/icons")
def list_icons(c: Ctx = Depends(signed_in)):
    """What may have an icon, and what has one. For who may change them."""
    icons.may(c)
    there = {k: (h, n, w) for k, h, n, w in c.s.execute(select(AppIcon.key, AppIcon.hash, AppIcon.name, AppIcon.changed))}
    out = [{"key": k, "label": x["label"], "group": x["group"]} for k, x in icons.keys().items()]
    out += [{"key": f"tool-{x.id}", "label": x.name, "group": "One tool"} for x in c.s.scalars(select(DevopsTool).where(DevopsTool.key == "other").order_by(func.lower(DevopsTool.name)))]
    for x in out:
        h, n, w = there.get(x["key"], ("", "", None))
        x |= {"hash": h, "file": n, "at": w.isoformat(timespec="seconds") if w else ""}
    return {"icons": out, "side": icons.SIDE}


@router.get("/api/icon/{key}")
def icon(key: str, v: str = "", c: Ctx = Depends(signed_in)):
    """The picture, for anyone signed in. Its address changes with it, so browsers may keep it."""
    x = c.s.get(AppIcon, key)
    if x is None:
        raise Stop(404, "Nothing here.")
    cache = "private, max-age=31536000, immutable" if v == x.hash else "no-cache"
    return Response(x.data, media_type="image/png", headers={"Cache-Control": cache, "Content-Disposition": "inline", "X-Content-Type-Options": "nosniff",
                                                             "Content-Security-Policy": "default-src 'none'; sandbox"})


@router.post("/api/icon/{key}")
def put_icon(key: str, file: UploadFile = File(), c: Ctx = Depends(signed_in)):
    """Choose an icon. Activity: "Icon changed"."""
    h = icons.put(c, key, file.file.read(icons.MOST + 1), file.filename or "")
    c.s.commit()
    return {"ok": True, "hash": h}


@router.delete("/api/icon/{key}")
def drop_icon(key: str, c: Ctx = Depends(signed_in)):
    """Back to the initials. Activity: "Icon removed"."""
    icons.drop(c, key)
    c.s.commit()
    return {"ok": True}
