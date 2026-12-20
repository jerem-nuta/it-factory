"""2.3: Maintenance, Maintenance admins: who sees the Maintenance view. Only maintenance admins change it.

The Maintenance right is not in Groups and rights: an admin cannot give it to themselves. It comes from one directory
group chosen here (its members give a phone code at each sign-in, whatever General settings say), from the emergency
account, and from named local accounts (jeremie@local), each with a phone code, for when the directory is down.
"""

import re
import secrets

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from ..answer import APIRouter
from .. import directory
from ..core import EMERGENCY, Ctx, Stop, maint, maint_group, put_setting
from ..tables import Directory, LocalAccount, PersonCode, Session
from .sign_in import hasher, open_directory

router = APIRouter(prefix="/api")
NAME = re.compile(r"^[a-z][a-z0-9.-]{1,30}$")
LDAP_TYPES = (directory.AD, directory.LDAP)
EASY = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"


def _last(c: Ctx, person: str) -> str:
    at = c.s.scalar(select(func.max(Session.used)).where(Session.person == person))
    return at.isoformat(timespec="minutes") if at else ""


def view(c: Ctx) -> dict:
    """The group, the directories it may come from, the local accounts."""
    g = maint_group(c.s)
    dirs = [{"id": d.id, "name": d.name} for d in c.s.scalars(select(Directory).order_by(Directory.name)) if d.type in LDAP_TYPES]
    locals_ = [{"name": f"{a.name}@local", "on": a.on, "code": bool((pc := c.s.get(PersonCode, f"{a.name}@local")) and pc.on), "by": a.by, "at": a.at.isoformat(timespec="minutes"),
                "last": _last(c, f"{a.name}@local")} for a in c.s.scalars(select(LocalAccount).order_by(LocalAccount.name))]
    return {"group": g, "dirs": dirs, "locals": locals_, "me": c.me, "emergencyLast": _last(c, EMERGENCY)}


@router.get("/maint-admins")
def get_view(c: Ctx = Depends(maint)):
    """Maintenance admins: GET /api/maint-admins. Maintenance admins only."""
    return view(c)


def _ldap(c: Ctx, dir_id: str) -> Directory:
    d = c.s.get(Directory, dir_id)
    if d is None or d.type not in LDAP_TYPES:
        raise Stop(400, "Choose a directory.")
    return d


@router.get("/maint-admins/groups")
def find_groups(dir: str = "", q: str = "", c: Ctx = Depends(maint)):
    """Find a group in the directory while its name is typed: GET /api/maint-admins/groups. Maintenance admins only.

    2.5c: until 2.5a the page offered only the groups seen in SAML and OpenID sign-ins, so none of an Active Directory
    (Jerem, 18 December 17:14).
    """
    d = _ldap(c, dir[:32])
    opened = open_directory(c.s, d)
    c.s.commit()
    try:
        return {"groups": directory.find_groups(opened, q[:100])}
    except directory.DirectoryProblem as e:
        raise Stop(503, f"{d.name} cannot be read. {e}") from None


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
    d = _ldap(c, body.dir)
    name, unread = body.name.strip(), ""
    try:  # 2.5c: a name with a mistake gave a group nobody is in
        real = directory.group_named(open_directory(c.s, d), name)
        if not real:
            raise Stop(400, f"There is no group named {name} in {d.name}. Choose it in the list.")
        name = real
    except directory.DirectoryProblem:
        unread = f"{d.name} does not answer: the name of the group was not checked."
    old = maint_group(c.s)
    new = {"dir": d.id, "name": name}
    mine = {g.partition("|")[2].lower() for g in c.groups if g.startswith(d.id + "|")}
    if c.row.dir_id != "local" and (c.row.dir_id != d.id or name.lower() not in mine):
        raise Stop(409, f"You are not in {name}: you would no longer be a maintenance admin. Sign in with a local account to choose another group.")
    put_setting(c.s, "maintgroup", new)
    c.audit("Maintenance group changed", f"{d.name}\\{name}", f"before: {old.get('name') or 'none'}" + ("; not checked in the directory" if unread else ""))
    c.s.commit()
    return {**view(c), "unread": unread}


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

