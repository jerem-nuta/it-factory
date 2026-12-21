"""2.6e: PostgreSQL made by NDB, from Applications, Databases (samples 1 to 5 of 2.6e). See ndbmake.py.

Who sees the menu Databases makes one for themselves in Lab and Staging, at once. Who manages it (or an admin) also makes one in Production, and
for another person.
"""

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from .. import access, menus, ndbmake
from ..answer import APIRouter
from ..core import Ctx, Stop, get_setting, signed_in
from ..net import Refused
from ..tables import Element, PersonalSecret

router = APIRouter()


class MakeIn(BaseModel):
    """The form, and for one's own login, its user name and password (never kept)."""
    form: dict = Field(default_factory=dict)
    login: str = Field("", max_length=200)
    password: str = Field("", max_length=300)


def _teams(c: Ctx) -> list[str]:
    return [x.name for x in access.teams_of(c.s, c.groups)]


def _form(c: Ctx, f: dict) -> dict:
    f = dict(f)
    boss = menus.manages(c, "databases")
    f["for"] = (f.get("for") or c.me).strip() if boss else c.me  # who manages Databases makes one for someone else
    f["team"] = (f.get("team") or "").strip() if boss or f.get("team") in _teams(c) else ""
    if f.get("tag") == "Production" and not boss:
        raise Stop(403, "In Production, who manages Databases makes it: ask it in IT demands.")
    return f


@router.get("/api/databases/ndbs")
def ndbs(c: Ctx = Depends(signed_in)):
    """GET /api/databases/ndbs: the NDB servers set in Components, with their version."""
    out = []
    for e in c.s.scalars(select(Element).where(Element.meta.op("?")("ndb"))):
        cfg = (e.meta or {}).get("ndb") or {}
        if cfg.get("url"):
            out.append({"id": e.id, "name": e.name, "env": e.env or "", "version": next((x.get("version", "") for x in (e.meta or {}).get("vers") or [] if x.get("product") == "NDB"), "")})
    keys = [{"id": p.id, "name": p.name, "type": p.type} for p in c.s.scalars(select(PersonalSecret).where(PersonalSecret.owner == c.me, PersonalSecret.type.like("SSH key%")))]
    return {"ndbs": sorted(out, key=lambda x: x["name"].lower()), "tags": list(ndbmake.TAGS), "share": ndbmake.SHARE, "kept": ndbmake.KEPT, "keys": keys,
            "teams": _teams(c), "boss": menus.manages(c, "databases"), "me": c.me}


@router.get("/api/databases/choices")
def choices(ndb: str, c: Ctx = Depends(signed_in)):
    """GET /api/databases/choices?ndb=ID: the profiles of PostgreSQL, the service levels and the clusters of that NDB, read now (GET only)."""
    try:
        return ndbmake.choices(c.s, ndb)
    except Refused as x:
        raise Stop(502, str(x)) from None


@router.post("/api/databases/check")
def check(body: MakeIn, c: Ctx = Depends(signed_in)):
    """POST /api/databases/check: the steps, and what stops them. Nothing is written."""
    return ndbmake.check(c.s, c, _form(c, body.form))


@router.post("/api/databases")
def make(body: MakeIn, c: Ctx = Depends(signed_in)):
    """POST /api/databases: make it. Activity: "Database asked", then "Database made" or "Database not made"."""
    tid = ndbmake.start(c.s, c, _form(c, body.form), body.login.strip(), body.password)
    return c.done(task=tid)


@router.get("/api/databases/made")
def made(c: Ctx = Depends(signed_in)):
    """GET /api/databases/made: what IT Factory asked NDB for: mine, or every one for admins."""
    rows = [{"id": k, **{x: v.get(x, "") for x in ("name", "tag", "owner", "by", "state", "why", "at", "done", "ndb")}, "ha": bool(v.get("ha")), "shared": v.get("shared") or {}}
            for k, v in get_setting(c.s, ndbmake.KEY, {}).items() if menus.manages(c, "databases") or c.me in (v.get("owner"), v.get("by"))]
    return {"rows": sorted(rows, key=lambda r: r["at"], reverse=True)}
