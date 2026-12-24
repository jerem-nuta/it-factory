"""2.2: AD passwords, from the interface (Jerem, 16 December).

Four parts, each turned on by an admin in Administration, Directories, Passwords (setting `adpw`):
- a banner before the AD password ends (`msDS-UserPasswordExpiryTimeComputed`, read at each sign-in);
- an expired password changed at sign-in (routes/sign_in.py, POST /api/login/new-password);
- My AD password, under each person's name: a change, AD checks the current password;
- a reset by IT demand and the rotation of vault accounts (routes/adreset.py, routes/rotation.py), with an account that has the
  Reset Password right on the OUs listed here, never on members of protected groups.

The first three need no new right in AD: a change is everyone's right, so IT Factory's read-only account sends it.
"""

import datetime as dt
import re

from fastapi import Depends
from ldap3.core.exceptions import LDAPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from ..answer import APIRouter
from .. import adpw, automation, crypto, directory, net, sso
from ..core import EMERGENCY, Ctx, Stop, admin, client_ip, failed, get_setting, put_setting, signed_in, succeeded, wait_before
from ..tables import Account, Directory, Person, Session, Team
from . import demands

router = APIRouter(prefix="/api")

ADPW = {"warn": 14, "banner": False, "expired": False, "mine": False, "reset": False, "rot": False,
        "approve": True, "team": "", "time": "1 working hour", "dirs": {}}  # dirs: {directory id: {"acc": vault account id, "ous": [DN]}}
OU = re.compile(r"^(OU|CN)=[^,]+(,\s*(OU|CN|DC)=[^,]+)*$", re.I)


def cfg(s) -> dict:
    """The settings of AD passwords, with their defaults: everything off until an admin turns it on."""
    return get_setting(s, "adpw", ADPW)


def remember_end(s, person: str, ends: str | None) -> None:
    """At each sign-in through AD: when this person's password ends, for the banner."""
    if person == EMERGENCY:
        return
    p = s.get(Person, person)
    if p is None:
        p = Person(id=person)
        s.add(p)
    prefs = dict(p.prefs or {})
    if prefs.get("adEnds") != ends:
        prefs["adEnds"] = ends
        p.prefs = prefs


def _open(s, dir_id: str) -> directory.Directory:
    from .sign_in import open_directory
    d = s.get(Directory, dir_id)
    if d is None or not d.on or d.type != directory.AD:
        raise Stop(404, "This directory is not an Active Directory that is turned on.")
    return open_directory(s, d)


def change_now(conf: directory.Directory, dn: str, old: str, new: str) -> None:
    """A change with the current password: AD checks it. Raises adpw.Refused with a message for the person."""
    try:
        with directory.service(conf) as conn:
            rules = adpw.policy(conn, conf)
    except directory.DirectoryProblem:
        rules = None
    adpw.change(conf, dn, old, new, rules)


def reset_login(s, d: directory.Directory, dirs: dict) -> tuple[str, str]:
    """The account that resets passwords in this directory, opened from the vault: its name to sign in with, and its password."""
    acc = (dirs.get(d.id) or {}).get("acc", "")
    if not acc:
        raise Stop(409, f"No account that resets passwords is set for {d.name}: Administration, Directories, Passwords.")
    try:
        name, password = automation._account(s, {"acc": acc, "env": "", "name": "AD passwords"})
    except net.Refused as e:
        raise Stop(409, str(e)) from None
    return (name if "@" in name or "\\" in name else f"{name}@{d.name}"), password


def view(c: Ctx) -> dict:
    """What the pages need: the banner and My AD password for this person; for admins, the settings and the directories."""
    s, x = c.s, cfg(c.s)
    d = s.get(Directory, c.row.dir_id) if c.row.dir_id and c.row.dir_id != "local" else None
    ad = d is not None and d.type == directory.AD
    p = s.get(Person, c.me) if ad else None
    ends = (p.prefs or {}).get("adEnds") if p else None
    out = {"ad": ad, "banner": bool(x.get("banner")) and ad, "warn": int(x.get("warn") or 14), "ends": ends, "mine": bool(x.get("mine")) and ad,
           "reset": bool(x.get("reset")), "rot": bool(x.get("rot")), "dir": d.name if d else ""}
    team = s.get(Team, x.get("team", "")) if x.get("team") else None
    if out["reset"]:  # 2.7e: the card of the form in IT demands, for everyone
        out |= {"resetTeam": team.name if team else "", "resetApprove": bool(x.get("approve", True)), "resetTime": x.get("time") or ""}
    if c.is_admin:
        dirs = [{"id": y.id, "name": y.name, "base": ",".join("DC=" + part for part in y.name.split(".")), "acc": (x.get("dirs", {}).get(y.id) or {}).get("acc", ""),
                 "ous": (x.get("dirs", {}).get(y.id) or {}).get("ous", [])}
                for y in s.scalars(select(Directory).order_by(Directory.name)) if y.type == directory.AD]
        out |= {"cfg": {k: x.get(k) for k in ("warn", "banner", "expired", "mine", "reset", "rot", "approve", "time")} | {"team": team.id if team else "",
                                                                                                                  "teamName": team.name if team else ""},
                "dirs": dirs}
    return out


# ---------- admins: the settings and the check

class DirIn(BaseModel):
    """One directory in PUT /api/adpw."""
    acc: str = Field("", max_length=32)
    ous: list[str] = Field(default_factory=list, max_length=20)


class AdpwIn(BaseModel):
    """What the browser sends to PUT /api/adpw."""
    warn: int = Field(14, ge=1, le=60)
    banner: bool = False
    expired: bool = False
    mine: bool = False
    reset: bool = False
    rot: bool = False
    approve: bool = True
    team: str = Field("", max_length=32)
    time: str = Field("", max_length=40)
    dirs: dict[str, DirIn] = Field(default_factory=dict, max_length=10)


@router.put("/adpw")
def save(body: AdpwIn, c: Ctx = Depends(admin)):
    """AD passwords: what IT Factory may do, the account that resets and its OUs. Admins only.

    Activity: "AD passwords changed".
    """
    s = c.s
    if body.team and s.get(Team, body.team) is None:
        raise Stop(400, "This team does not exist any more.")
    if body.reset and body.approve and not demands._managers_exist(c):
        raise Stop(409, "No group has the Manager right: nobody could approve a reset. Give it to a group in Groups and rights, or untick A manager approves first.")
    dirs = {}
    for dir_id, x in body.dirs.items():
        d = s.get(Directory, dir_id)
        if d is None or d.type != directory.AD:
            raise Stop(400, "Passwords are for Active Directory directories only.")
        base = ",".join("DC=" + part for part in d.name.split("."))
        ous = []
        for ou in x.ous:
            ou = re.sub(r"\s*,\s*", ",", ou.strip())
            if not ou:
                continue
            if not OU.match(ou) or not adpw.norm_dn(ou).endswith(base.lower()):
                raise Stop(400, f"{ou}: write the OU as a DN of {d.name}, such as OU=Service Accounts,{base}.")
            if adpw.norm_dn(ou) not in [adpw.norm_dn(o) for o in ous]:
                ous.append(ou)
        if x.acc:
            a = s.get(Account, x.acc)
            if a is None:
                raise Stop(400, "This vault account does not exist any more.")
            if a.approval:
                raise Stop(400, f"{a.label} needs an approval to open: IT Factory cannot use it by itself. Choose an account without approval.")
        dirs[dir_id] = {"acc": x.acc, "ous": ous}
    if (body.reset or body.rot) and not any(v["acc"] and v["ous"] for v in dirs.values()):
        raise Stop(400, "Resets and rotation need the account that resets and at least one OU.")
    put_setting(s, "adpw", {"warn": body.warn, "banner": body.banner, "expired": body.expired, "mine": body.mine, "reset": body.reset, "rot": body.rot,
                            "approve": body.approve, "team": body.team, "time": body.time.strip(), "dirs": dirs})
    on = [w for w, v in (("banner", body.banner), ("expired at sign-in", body.expired), ("My AD password", body.mine), ("resets", body.reset), ("rotation", body.rot)) if v]
    c.audit("AD passwords changed", "Directories", ", ".join(on) or "everything off")
    return c.done()


@router.post("/adpw/{dir_id}/check")
def check(dir_id: str, c: Ctx = Depends(admin)):
    """Check AD passwords on one directory: LDAPS, the expiry dates, the rules, the PDC emulator, the reset account and its rights.

    Read only: nothing is changed in AD. The rights are read from each OU's permissions. Admins only.
    """
    s = c.s
    conf = _open(s, dir_id)
    x = cfg(s)
    dcfg = (x.get("dirs") or {}).get(dir_id) or {}
    acc = s.get(Account, dcfg.get("acc", "")) if dcfg.get("acc") else None
    s.commit()
    lines, ous, rules = [], [], {}
    try:
        with directory.service(conf) as conn:
            lines.append({"ok": True, "t": f"LDAPS to {conn.itfactory_server[0]}, its certificate trusted"})
            rules = adpw.policy(conn, conf)
            lines.append({"ok": True, "t": "The rules: " + "; ".join(adpw.rules_text(rules)).lower()})
            first = adpw.pdc(conn, conf)
            lines.append({"ok": bool(first), "t": f"The PDC emulator is {first[0]}: resets go there first" if first else
                          "The PDC emulator is not among the servers of this directory: resets go to the first one that answers"})
            if acc is not None:
                r = adpw.rights(conn, conf, acc.name, dcfg.get("ous", []))
                if not r["found"]:
                    lines.append({"ok": False, "t": f"{acc.name} is not in {conf.name}"})
                for o in r.get("ous", []):
                    ok = o["exists"] and o["reset"] and o["last"] and o["lock"]
                    missing = [w for w, v in (("Reset Password", o["reset"]), ("pwdLastSet", o["last"]), ("lockoutTime", o["lock"])) if not v]
                    ous.append({"ou": o["ou"], "ok": ok, "t": "Right given" if ok else ("This OU does not exist" if not o["exists"] else "Missing: " + ", ".join(missing)),
                                "cmd": "" if ok or not o["exists"] else adpw.dsacls(o["ou"], acc.name, conf.name)})
    except directory.DirectoryProblem as e:
        lines.append({"ok": False, "t": str(e)})
    except LDAPException as e:  # 2.5c: a search base that is not there, or a read the account may not do, ended in a 500
        lines.append({"ok": False, "t": f"The directory refused a read ({type(e).__name__.removeprefix('LDAP').removesuffix('Result')}): check the search base "
                                        f"({conf.base}) and the service account of {conf.name}, in Directories"})
    if acc is not None:
        try:
            login, password = reset_login(s, conf, x.get("dirs") or {})
            with directory.service(conf, user=login, password=password):
                lines.append({"ok": True, "t": f"{acc.name} signs in"})
        except (Stop, directory.DirectoryProblem) as e:
            lines.append({"ok": False, "t": getattr(e, "message", None) or str(e)})
    else:
        lines.append({"ok": None, "t": "No account that resets passwords: resets and rotation stay off"})
    return {"lines": lines, "ous": ous, "rules": adpw.rules_text(rules) if rules else []}


# ---------- My AD password

class MineIn(BaseModel):
    """What the browser sends to POST /api/me/ad-password."""
    old: str = Field(min_length=1, max_length=256)
    new: str = Field(min_length=1, max_length=256)
    others: bool = True  # sign out of IT Factory everywhere else


@router.get("/me/ad-password")
def mine_info(c: Ctx = Depends(signed_in)):
    """My AD password: when it ends, when it was changed, and the domain's rules. Anyone who signed in through AD."""
    if not cfg(c.s).get("mine"):
        raise Stop(404, "My AD password is not turned on.")
    conf = _open(c.s, c.row.dir_id)
    login = c.me.rpartition("@")[0]
    c.s.commit()
    try:
        with directory.service(conf) as conn:
            entry = directory.find_person(conn, conf, login)
            if entry is None:
                raise Stop(404, "Your account is not found in the directory.")
            rules = adpw.policy(conn, conf)
            last = entry["attributes"].get("pwdLastSet")
    except directory.DirectoryProblem:
        raise Stop(503, f"{conf.name} cannot be reached at the moment.") from None
    ends = directory.password_ends(entry)
    last = directory.filetime(last)
    last_text = last.isoformat(timespec="seconds") if last else ""
    again = ""
    if rules.get("minAge") and last:
        when = last + dt.timedelta(days=rules["minAge"])
        again = when.isoformat(timespec="seconds") if when > dt.datetime.now(dt.UTC) else ""
    remember_end(c.s, c.me, ends)
    c.s.commit()
    return {"ends": ends, "last": last_text, "again": again, "rules": adpw.rules_text(rules, login), "policy": rules, "dir": conf.name}


@router.post("/me/ad-password")
def mine_change(body: MineIn, c: Ctx = Depends(signed_in)):
    """Change my AD password: AD checks the current one. Anyone who signed in through AD, when an admin turned it on.

    A wrong current password counts as a wrong password (the pause after five). Activity: "AD password changed",
    never the password.
    """
    s = c.s
    if not cfg(s).get("mine"):
        raise Stop(404, "My AD password is not turned on.")
    conf = _open(s, c.row.dir_id)
    login, ip = c.me.rpartition("@")[0], client_ip(c.request)
    key = f"{c.row.dir_id}|{login}"
    wait = wait_before(s, key, ip)
    if wait:
        raise Stop(429, f"Too many wrong passwords. Try again in {wait} minute{'s' if wait > 1 else ''}.")
    s.commit()
    try:
        with directory.service(conf) as conn:
            entry = directory.find_person(conn, conf, login)
            rules = adpw.policy(conn, conf)
        if entry is None:
            raise Stop(404, "Your account is not found in the directory.")
        adpw.change(conf, entry["dn"], body.old, body.new, rules)
    except adpw.Refused as e:
        if e.wrong:
            failed(s, key, ip)
        c.audit("AD password not changed", conf.name, "the current password was not right" if e.wrong else "refused by AD")
        s.commit()
        raise Stop(400, str(e)) from None
    except directory.DirectoryProblem:
        raise Stop(503, f"{conf.name} cannot be reached at the moment. Nothing was changed.") from None
    succeeded(s, key)
    with directory.service(conf) as conn:
        again = directory.find_person(conn, conf, login)
    ends = directory.password_ends(again) if again else None
    remember_end(s, c.me, ends)
    closed = 0
    if body.others:
        closed = s.execute(delete(Session).where(Session.person == c.me, Session.token != c.row.token)).rowcount or 0
    c.audit("AD password changed", conf.name, f"signed out of {closed} other session{'s' if closed != 1 else ''}" if body.others else "")
    return c.done(ends=ends, closed=closed)


__all__ = ["ADPW", "adpw", "cfg", "change_now", "crypto", "remember_end", "reset_login", "sso", "view"]
