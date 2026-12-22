"""2.6e: PostgreSQL made by NDB, from Applications, Databases (samples 1 to 5 of 2.6e). See ndbmake.py.

Who sees the menu Databases makes one for themselves in Lab and Staging, at once. Who manages it (or an admin) also makes one in Production, and
for another person. It is shared with an AD group: any group of AD for who manages Databases, else one of the person's own AD groups.
"""

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from .. import directory, menus, ndbmake
from ..answer import APIRouter
from ..core import Ctx, Stop, admin, get_setting, put_setting, signed_in
from ..net import Refused
from ..tables import Directory, Element, PersonalSecret
from .sign_in import open_directory

LDAP_TYPES = (directory.AD, directory.LDAP)

router = APIRouter()


class MakeIn(BaseModel):
    """The form, and for one's own login, its user name and password (never kept)."""
    form: dict = Field(default_factory=dict)
    login: str = Field("", max_length=200)
    password: str = Field("", max_length=300)


def _mine(c: Ctx) -> list[str]:
    """The AD groups this person is in, as their sign-in gave them."""
    return sorted({g.partition("|")[2] for g in c.groups if g.partition("|")[2]}, key=str.lower)


def _ad(c: Ctx) -> Directory | None:
    """The directory of this person, else the first LDAP or AD directory."""
    d = c.s.get(Directory, getattr(c.row, "dir_id", "") or "")
    if d is not None and d.type in LDAP_TYPES:
        return d
    return next(iter(c.s.scalars(select(Directory).where(Directory.type.in_(LDAP_TYPES)).order_by(Directory.name))), None)


def _group(c: Ctx, name: str, boss: bool) -> str:
    """The AD group as the directory writes it. Not who manages Databases: only one of their own groups."""
    name = name.strip()
    if not name:
        return ""
    if not boss:
        own = {g.lower(): g for g in _mine(c)}
        if name.lower() not in own:
            raise Stop(403, f"You can share only with an AD group you are in: {name} is not one of yours.")
        return own[name.lower()]
    d = _ad(c)
    if d is None:
        raise Stop(400, "No Active Directory is set in Settings.")
    try:
        found = directory.group_named(open_directory(c.s, d), name)
    except directory.DirectoryProblem as e:
        raise Stop(503, f"{d.name} cannot be read. {e}") from None
    if not found:
        raise Stop(400, f"Active Directory has no group {name}.")
    return found


def _form(c: Ctx, f: dict) -> dict:
    f = dict(f)
    boss = menus.manages(c, "databases")
    f["for"] = (f.get("for") or c.me).strip() if boss else c.me  # who manages Databases makes one for someone else
    f["group"] = _group(c, str(f.get("group") or ""), boss)
    f.pop("team", None)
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
    r = ndbmake.rules(c.s)
    engines = [{"id": k, "name": v["name"], "ready": v["ready"], "on": bool(r["engines"].get(k)) and v["ready"]} for k, v in ndbmake.ENGINES.items()]
    return {"ndbs": sorted(out, key=lambda x: x["name"].lower()), "tags": list(ndbmake.TAGS), "share": r["share"], "kept": r["kept"], "keys": keys,
            "engines": engines, "snapshot": r["snapshot"], "maxSize": r["maxSize"],
            "boss": menus.manages(c, "databases"), "me": c.me}


@router.get("/api/databases/groups")
def groups(q: str = "", c: Ctx = Depends(signed_in)):
    """GET /api/databases/groups?q=: the AD groups to share with, while the name is typed.

    Who manages Databases: any group of AD (20 names, never their members). Anyone else: the AD groups they are in.
    """
    q = q.strip()[:100]
    if not menus.manages(c, "databases"):
        return {"groups": [{"n": g, "ou": ""} for g in _mine(c) if q.lower() in g.lower()][:20], "all": False}
    d = _ad(c)
    if d is None:
        return {"groups": [], "all": True, "why": "No Active Directory is set in Settings."}
    opened = open_directory(c.s, d)
    c.s.commit()
    try:
        return {"groups": directory.find_groups(opened, q), "all": True}
    except directory.DirectoryProblem as e:
        raise Stop(503, f"{d.name} cannot be read. {e}") from None


@router.get("/api/databases/choices")
def choices(ndb: str, engine: str = ndbmake.ENGINE, c: Ctx = Depends(signed_in)):
    """GET /api/databases/choices?ndb=ID: the profiles of PostgreSQL, the service levels and the clusters of that NDB, read now (GET only)."""
    try:
        return ndbmake.choices(c.s, ndb, engine)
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
    boss = menus.manages(c, "databases")
    rows = [{"id": k, **{x: v.get(x, "") for x in ("name", "tag", "owner", "by", "state", "why", "at", "done", "ndb", "until", "deleted")}, "ha": bool(v.get("ha")),
             "shared": v.get("shared") or {}, "size": int((v.get("form") or {}).get("size") or 0) + int(v.get("added") or 0),
             "left": ndbmake.days_left(v) if v.get("state") == "backups kept" else None,
             "mine": boss or (c.me in (v.get("owner"), v.get("by")) and v.get("tag") != "Production")}
            for k, v in get_setting(c.s, ndbmake.KEY, {}).items() if menus.manages(c, "databases") or c.me in (v.get("owner"), v.get("by"))]
    return {"rows": sorted(rows, key=lambda r: r["at"], reverse=True), "boss": boss}



class LoginIn(BaseModel):
    """One's own NDB login, typed for this operation and never kept. Who manages Databases works with the NDB account of IT Factory."""
    login: str = Field("", max_length=200)
    password: str = Field("", max_length=300)


class StorageIn(LoginIn):
    """The GB to add, and for admins the commands run on the VM before and after."""
    add: int = Field(..., ge=1, le=16384)
    pre: str = Field("", max_length=500)
    post: str = Field("", max_length=500)


class KeepIn(BaseModel):
    """The new date of the end of its backups (YYYY-MM-DD)."""
    until: str = Field(..., max_length=10)


def _change(c: Ctx, did: str) -> tuple[dict, bool]:
    boss = menus.manages(c, "databases")
    x = ndbmake.row(c.s, did)
    ndbmake.may_change(c, x, boss)
    return x, boss


@router.get("/api/databases/{did}/delete")
def delete_check(did: str, c: Ctx = Depends(signed_in)):
    """GET /api/databases/{did}/delete: what Delete does, and until when its backups stay. Nothing is written."""
    x, boss = _change(c, did)
    return ndbmake.delete_plan(c.s, x) | {"login": not boss}


@router.post("/api/databases/{did}/delete")
def delete(did: str, body: LoginIn, c: Ctx = Depends(signed_in)):
    """POST /api/databases/{did}/delete. Activity: "Database delete asked", then "Database deleted" or "Database not deleted"."""
    x, boss = _change(c, did)
    return c.done(task=ndbmake.delete_start(c.s, c, did, ndbmake._login(c, x, boss, body.login.strip(), body.password)))


@router.post("/api/databases/{did}/keep")
def keep(did: str, body: KeepIn, c: Ctx = Depends(signed_in)):
    """POST /api/databases/{did}/keep: Keep longer, its backups until a later date. Activity: "Database backups kept longer"."""
    _change(c, did)
    x = ndbmake.keep_longer(c.s, c, did, body.until)
    return {"until": x["until"]}


@router.post("/api/databases/{did}/backups/delete")
def backups_delete(did: str, c: Ctx = Depends(signed_in)):
    """POST /api/databases/{did}/backups/delete: Delete now, the backups of a deleted database. Activity: "Database backups deleted"."""
    x, _boss = _change(c, did)
    if x.get("state") != "backups kept":
        raise Stop(400, "Its backups are not kept now.")
    try:
        ndbmake.forget_backups(c.s, did, c.me)
    except Refused as why:
        raise Stop(502, str(why)) from None
    return c.done()


@router.post("/api/databases/{did}/storage")
def add_storage(did: str, body: StorageIn, c: Ctx = Depends(signed_in)):
    """POST /api/databases/{did}/storage: more GB for it. The scripts before and after run on its VM: admins only."""
    x, boss = _change(c, did)
    if (body.pre or body.post) and not c.is_admin:
        raise Stop(403, "The scripts before and after run on the database VM: admins only.")
    auth = ndbmake._login(c, x, boss, body.login.strip(), body.password)
    return c.done(task=ndbmake.storage(c.s, c, did, body.add, auth, body.pre.strip(), body.post.strip()))


# ---------- Administration, Databases (sample 7 of 2.6e)

class RulesIn(BaseModel):
    """The rules of every NDB: what is shared, by tag; how long the backups of a deleted database stay; the engines offered; sizes."""
    share: dict = Field(default_factory=dict)
    kept: dict = Field(default_factory=dict)
    longest: dict = Field(default_factory=dict)
    engines: dict = Field(default_factory=dict)
    maxSize: dict = Field(default_factory=dict)
    maxAdd: int = 0
    snapshot: str = Field("17:00", max_length=5)


@router.get("/api/admin/databases")
def admin_view(c: Ctx = Depends(admin)):
    """GET /api/admin/databases: the NDB servers and how IT Factory works with them, the rules, the engines. Admins."""
    from ..tables import Account
    servers = []
    for e in c.s.scalars(select(Element).where(Element.meta.op("?")("ndb"))):
        cfg = (e.meta or {}).get("ndb") or {}
        acc = c.s.get(Account, cfg.get("acc") or "") if cfg.get("acc") else None
        servers.append({"id": e.id, "name": e.name, "env": e.env or "", "url": bool(cfg.get("url")), "account": acc.label if acc else "",
                        "version": next((x.get("version", "") for x in (e.meta or {}).get("vers") or [] if x.get("product") == "NDB"), "")})
    made = list(get_setting(c.s, ndbmake.KEY, {}).values())
    return {"servers": sorted(servers, key=lambda x: x["name"].lower()), "rules": ndbmake.rules(c.s), "defaults": ndbmake.DEFAULTS, "tags": list(ndbmake.TAGS),
            "levels": list(ndbmake.LEVELS), "engines": [{"id": k, **v} for k, v in ndbmake.ENGINES.items()],
            "counts": {s: sum(x.get("state") == s for x in made) for s in ("made", "backups kept", "deleted", "failed")}}


@router.put("/api/admin/databases")
def admin_save(body: RulesIn, c: Ctx = Depends(admin)):
    """PUT /api/admin/databases: the rules. Activity: "Databases changed", with what changed."""
    r = body.model_dump()
    bad = ndbmake.check_rules(r)
    if bad:
        raise Stop(400, bad[0], problems=bad)
    before = ndbmake.rules(c.s)
    put_setting(c.s, ndbmake.RULES, r)
    said = [k for k in r if r[k] != before.get(k)]
    c.audit("Databases changed", "every NDB", ", ".join(said) or "nothing")
    return c.done(rules=ndbmake.rules(c.s))