"""2.3: Maintenance, Maintenance admins: who sees the Maintenance view. Only maintenance admins change it.

The Maintenance right is not in Groups and rights: an admin cannot give it to themselves. It comes from one directory
group chosen here (its members give a phone code at each sign-in, whatever General settings say), from the emergency
account, and from named local accounts (jeremie@local), each with a phone code, for when the directory is down.
"""

import re
import secrets

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from ..core import EMERGENCY, Ctx, Stop, maint, maint_group, put_setting
from ..tables import Directory, LocalAccount, PersonCode, Session
from .sign_in import hasher

router = APIRouter(prefix="/api")
NAME = re.compile(r"^[a-z][a-z0-9.-]{1,30}$")
EASY = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"


def _last(c: Ctx, person: str) -> str:
    at = c.s.scalar(select(func.max(Session.used)).where(Session.person == person))
    return at.isoformat(timespec="minutes") if at else ""


def view(c: Ctx) -> dict:
    """The group, the directories it may come from, the local accounts."""
    g = maint_group(c.s)
    dirs = [{"id": d.id, "name": d.name, "groups": sorted(d.config.get("seen", []))[:300]} for d in c.s.scalars(select(Directory).order_by(Directory.name)) if d.type in ("Active Directory", "LDAP")]
    locals_ = [{"name": f"{a.name}@local", "on": a.on, "code": bool((pc := c.s.get(PersonCode, f"{a.name}@local")) and pc.on), "by": a.by, "at": a.at.isoformat(timespec="minutes"),
                "last": _last(c, f"{a.name}@local")} for a in c.s.scalars(select(LocalAccount).order_by(LocalAccount.name))]
    return {"group": g, "dirs": dirs, "locals": locals_, "me": c.me, "emergencyLast": _last(c, EMERGENCY)}


@router.get("/maint-admins")
def get_view(c: Ctx = Depends(maint)):
    """Maintenance admins: GET /api/maint-admins. Maintenance admins only."""
    return view(c)


class GroupIn(BaseModel):
    """What the browser sends to PUT /api/maint-admins: the directory and the group."""
    dir: str = Field(max_length=32)
    name: str = Field(min_length=1, max_length=256)


@router.put("/maint-admins")
def set_group(body: GroupIn, c: Ctx = Depends(maint)):
    """Choose the group of maintenance admins: PUT /api/maint-admins. Maintenance admins only.

    Whoever changes it must still be a maintenance admin after it (a local account, or in the new group).
    Activity: "Maintenance group changed".
    """
    d = c.s.get(Directory, body.dir)
    if d is None or d.type not in ("Active Directory", "LDAP"):
        raise Stop(400, "Choose a directory.")
    name = body.name.strip()
    old = maint_group(c.s)
    new = {"dir": d.id, "name": name}
    mine = {g.partition("|")[2].lower() for g in c.groups if g.startswith(d.id + "|")}
    if c.row.dir_id != "local" and (c.row.dir_id != d.id or name.lower() not in mine):
        raise Stop(409, f"You are not in {name}: you would no longer be a maintenance admin. Sign in with a local account to choose another group.")
    put_setting(c.s, "maintgroup", new)
    c.audit("Maintenance group changed", f"{d.name}\\{name}", f"before: {old.get('name') or 'none'}")
    c.s.commit()
    return view(c)


class LocalIn(BaseModel):
    """What the browser sends to POST /api/local-accounts."""
    name: str = Field(min_length=2, max_length=40)


@router.post("/local-accounts")
def add_local(body: LocalIn, c: Ctx = Depends(maint)):
    """A named local account: POST /api/local-accounts. Maintenance admins only.

    The password is made here and shown once; a phone code is set at its first sign-in. Activity: "Local account added".
    """
    name = body.name.strip().lower().removesuffix("@local")
    if not NAME.match(name) or name == "emergency":
        raise Stop(400, "A name of letters, digits, dot and dash, such as jeremie: it signs in as jeremie@local.")
    if c.s.get(LocalAccount, name):
        raise Stop(409, f"{name}@local exists already.")
    pw = "-".join("".join(secrets.choice(EASY) for _ in range(6)) for _ in range(4))  # 4 groups of 6, no look-alike letters: about 140 bits
    c.s.add(LocalAccount(name=name, hash=hasher.hash(pw), on=True, by=c.me))
    c.audit("Local account added", f"{name}@local", "maintenance admin; phone code at the first sign-in")
    c.s.commit()
    return {"name": f"{name}@local", "password": pw, **view(c)}


@router.delete("/local-accounts/{name}")
def remove_local(name: str, c: Ctx = Depends(maint)):
    """Remove a named local account: DELETE /api/local-accounts/{name}. Maintenance admins only; not your own.

    Its sessions end and its phone code goes. Activity: "Local account removed".
    """
    bare = name.lower().removesuffix("@local")
    a = c.s.get(LocalAccount, bare)
    if a is None:
        raise Stop(404, "There is no such local account.")
    if c.me == f"{bare}@local":
        raise Stop(409, "You cannot remove the account you are signed in with.")
    c.s.delete(a)
    c.s.execute(Session.__table__.delete().where(Session.person == f"{bare}@local"))
    pc = c.s.get(PersonCode, f"{bare}@local")
    if pc:
        c.s.delete(pc)
    c.audit("Local account removed", f"{bare}@local", "")
    c.s.commit()
    return view(c)

