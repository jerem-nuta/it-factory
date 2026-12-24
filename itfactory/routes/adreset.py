"""2.7e: Reset an AD password, a built-in form of IT demands (Jerem, 16 December 2026; "add password part 2", 24 December, 11:46).

Written for 2.2 and parked on the branch park/ad-reset; brought to 2.7e with what changed since: several vault accounts can
have the same user name (2.6h), the steps are shown before anything is written in Active Directory, and the new password is
shown one time only.

For an account the person cannot sign in with: their admin account, a test account, a service account they look
after. Only accounts in the OUs an admin listed (Administration, Directories, AD passwords), never a member of a
protected group. A manager approves (never their own demand), the team presses Reset, IT Factory makes the password
and resets it on the PDC emulator with the account that has the Reset Password right. The new password is shown once
to the person who asked, within 24 hours, then removed; or it goes into the vault account of the same name, where nobody sees it.
"""

import datetime as dt
import json

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .. import adpw, crypto, directory
from ..core import Ctx, Stop, now, signed_in
from ..tables import Account, AccountPassword, Demand, Directory, Team
from . import adpasswords, demands

router = APIRouter(prefix="/api")
FORM_ID, FORM_NAME = "adreset", "Reset an AD password"
KEEP = dt.timedelta(hours=24)


def _dirs(s) -> list[tuple[Directory, dict]]:
    x = adpasswords.cfg(s)
    out = []
    for dir_id, conf in (x.get("dirs") or {}).items():
        d = s.get(Directory, dir_id)
        if d is not None and d.on and d.type == directory.AD and conf.get("ous") and conf.get("acc"):
            out.append((d, conf))
    return out


def _vault_for(s, name: str) -> Account | None:
    """The vault account of the same name, kept with one password for every server: the new password can go there."""
    for n in dict.fromkeys([name, name.lower()]):  # the name is encrypted: compared whole, not in small letters
        rows = s.scalars(select(Account).where(Account.name == n)).all()
        if len(rows) > 1:  # 2.6h: the same user name for several systems: only the one kept for none of them is the AD account
            rows = [a for a in rows if not a.use]
        if len(rows) == 1:
            return rows[0] if rows[0].pw_mode == "one" else None
    return None


def _look(s, conf: directory.Directory, ous: list[str], dn: str) -> dict:
    """Can this account be reset here? Its name, its OU, and why not."""
    with directory.service(conf) as conn:
        acc = adpw.find_account(conn, conf, dn)
        if acc is None:
            return {"ok": False, "why": "Not found in the directory"}
        name = str(acc["attributes"].get("sAMAccountName") or "")
        if isinstance(acc["attributes"].get("sAMAccountName"), list):
            name = acc["attributes"]["sAMAccountName"][0]
        ou = adpw.in_ous(acc["dn"], ous)
        why = "" if ou else "Not in an OU allowed for resets"
        if not why:
            prot = adpw.protected(conn, acc["dn"])
            why = f"In {prot}, a protected group: reset it in AD by hand" if prot else ""
        locked = adpw._num(acc["attributes"].get("lockoutTime")) > 0 if "lockoutTime" in acc["attributes"] else False
    return {"ok": not why, "why": why, "dn": acc["dn"], "name": name, "ou": adpw.ou_label(acc["dn"]), "locked": locked}


@router.get("/adpw/accounts")
def search(q: str = "", c: Ctx = Depends(signed_in)):
    """The accounts a reset may be asked for, found by name: in the allowed OUs, and the others greyed with the reason.

    Anyone signed in, when an admin turned resets on. At most 20, from 2 letters.
    """
    s = c.s
    if not adpasswords.cfg(s).get("reset"):
        raise Stop(404, "Reset an AD password is not offered.")
    q = q.strip()
    if len(q) < 2:
        return {"list": []}
    from .sign_in import open_directory
    out = []
    dirs = [(open_directory(s, d), conf) for d, conf in _dirs(s)]
    s.commit()
    safe = adpw.escape_filter_chars(q)
    for conf, dc in dirs:
        try:
            with directory.service(conf) as conn:
                conn.search(conf.base, f"(&(objectCategory=person)(objectClass=user)(|(sAMAccountName=*{safe}*)(cn=*{safe}*)))", adpw.SUBTREE,
                            attributes=["sAMAccountName", "cn"], size_limit=20)
                found = [r for r in conn.response or [] if r.get("type") == "searchResEntry"][:20]
                for r in found:
                    name = r["attributes"].get("sAMAccountName")
                    name = name[0] if isinstance(name, list) else str(name or "")
                    ou = adpw.in_ous(r["dn"], dc.get("ous", []))
                    why = "" if ou else "Not in an OU allowed for resets"
                    if not why:
                        prot = adpw.protected(conn, r["dn"])
                        why = f"In {prot}, a protected group: reset it in AD by hand" if prot else ""
                    v = _vault_for(s, name)
                    out.append({"dir": conf.id, "dirName": conf.name, "name": name, "dn": r["dn"], "ou": adpw.ou_label(r["dn"]), "ok": not why, "why": why,
                                "vault": bool(v)})
        except directory.DirectoryProblem:
            continue
        except adpw.LDAPException:
            continue
    out.sort(key=lambda x: (not x["ok"], x["name"].lower()))
    return {"list": out[:20]}


class ResetIn(BaseModel):
    """What the browser sends to POST /api/adpw-requests."""
    dir: str = Field(max_length=32)
    dn: str = Field(min_length=3, max_length=500)
    why: str = Field(min_length=10, max_length=1000)
    must: bool = True
    unlock: bool = True
    dest: str = Field("me", pattern="^(me|vault)$")
    needed: dt.date | None = None


@router.post("/adpw-requests")
def ask(body: ResetIn, c: Ctx = Depends(signed_in)):
    """Send Reset an AD password: an IT demand. Anyone signed in, when an admin turned resets on.

    The account is checked now (an allowed OU, no protected group) and again before the reset. Activity: "IT demand sent".
    """
    s = c.s
    x = adpasswords.cfg(s)
    if not x.get("reset"):
        raise Stop(404, "Reset an AD password is not offered.")
    dc = next((conf for d, conf in _dirs(s) if d.id == body.dir), None)
    if dc is None:
        raise Stop(400, "Choose the account in a directory where resets are allowed.")
    from .sign_in import open_directory
    conf = open_directory(s, s.get(Directory, body.dir))
    s.commit()
    try:
        look = _look(s, conf, dc["ous"], body.dn)
    except directory.DirectoryProblem:
        raise Stop(503, f"{conf.name} cannot be reached at the moment. Nothing was sent.") from None
    if not look["ok"]:
        raise Stop(400, f"{look.get('name') or 'This account'}: {look['why'].lower()}.")
    v = _vault_for(s, look["name"])
    if body.dest == "vault" and v is None:
        raise Stop(400, f"{look['name']} is not in the vault with one password: the new password can only be shown to you.")
    if body.needed and body.needed < dt.date.today():
        raise Stop(400, "The date it is needed by is in the past.")
    dest = f"Into the vault, account {look['name']}" if body.dest == "vault" else "To me, shown one time"
    answers = [{"f": "account", "label": "Account", "kind": "text", "show": f"{look['name']} ({look['ou']})", "v": look["name"]},
               {"f": "why", "label": "Why", "kind": "long", "show": body.why.strip(), "v": body.why.strip()},
               {"f": "must", "label": "Must change it at next logon", "kind": "yesno", "show": "Yes" if body.must and body.dest == "me" else "No",
                "v": body.must and body.dest == "me"},
               {"f": "unlock", "label": "Unlock it too", "kind": "yesno", "show": "Yes" if body.unlock else "No", "v": body.unlock},
               {"f": "dest", "label": "The new password goes", "kind": "text", "show": dest, "v": body.dest}]
    team = s.get(Team, x.get("team", "")) if x.get("team") else None
    num = (s.scalar(select(func.max(Demand.num))) or 0) + 1
    d = Demand(num=num, form_id=FORM_ID, form_name=FORM_NAME, icon="key", who=c.me, who_name=c.name, answers=json.dumps(answers), needed=body.needed,
               approve=bool(x.get("approve", True)), team=team.id if team else "", tname=team.name if team else "", st="wait" if x.get("approve", True) else "todo",
               ask={"dir": body.dir, "dn": look["dn"], "name": look["name"], "ou": look["ou"], "must": body.must and body.dest == "me", "unlock": body.unlock,
                    "dest": body.dest, "vault": v.id if (v and body.dest == "vault") else ""})
    demands._note(c, d, "Sent" + ("; a manager approves first" if d.approve else ""))
    s.add(d)
    try:
        s.flush()
    except IntegrityError:
        raise Stop(409, "Someone sent a demand at the same moment. Send it again.") from None
    c.audit("IT demand sent", f"{demands.label(d)} {FORM_NAME}", f"{look['name']}; " + ("waits for a manager" if d.approve else f"to {d.tname or 'the admins'}"))
    return c.done(id=d.id, num=demands.label(d))


def _demand(c: Ctx, demand_id: str, lock: bool = False) -> Demand:
    d = c.s.get(Demand, demand_id, with_for_update=lock)
    if d is None or d.form_id != FORM_ID or not demands.can_see(c, d):
        raise Stop(404, "This demand does not exist.")
    return d


def gone(d: Demand) -> bool:
    """The password shown once is gone after 24 hours: removed when read past that time."""
    until = (d.ask or {}).get("until")
    if d.handout and until and dt.datetime.fromisoformat(until) < now():
        d.handout = None
        return True
    return False


@router.get("/demands/{demand_id}/adreset")
def checks(demand_id: str, c: Ctx = Depends(signed_in)):
    """Before the reset: the account, its OU, a protected group, a lock, and the right of the account that resets there. The team, or admins."""
    s = c.s
    d = _demand(c, demand_id)
    if not demands.can_work(c, d):
        raise Stop(403, "Only the team that answers can see this.")
    dc = next((conf for x, conf in _dirs(s) if x.id == d.ask.get("dir")), None)
    if dc is None:
        return {"lines": [{"ok": False, "t": "Resets are not allowed in this directory any more (Administration, Directories, AD passwords)."}], "can": False}
    from .sign_in import open_directory
    xd = s.get(Directory, d.ask["dir"])
    conf = open_directory(s, xd)
    acc = s.get(Account, dc.get("acc", ""))
    s.commit()
    lines = []
    try:
        look = _look(s, conf, dc["ous"], d.ask["dn"])
        with directory.service(conf) as conn:
            first = adpw.pdc(conn, conf)
            r = adpw.rights(conn, conf, acc.name if acc else "", [adpw.in_ous(d.ask["dn"], dc["ous"])]) if look["ok"] and acc else {"ous": []}
    except directory.DirectoryProblem as e:
        return {"lines": [{"ok": False, "t": str(e)}], "can": False}
    if look["ok"]:
        lines.append({"ok": True, "t": f"In {look['ou']}, allowed for resets"})
        lines.append({"ok": True, "t": "Not in a protected group"})
        lines.append({"ok": None, "t": "Locked: it will be unlocked" if look["locked"] and d.ask.get("unlock") else ("Locked" if look["locked"] else "Not locked")})
    else:
        lines.append({"ok": False, "t": look["why"]})
    right = bool(r["ous"]) and all(r["ous"][0][k] for k in ("reset", "last", "lock"))
    if look["ok"]:
        lines.append({"ok": right, "t": f"{acc.name if acc else 'The account that resets'} may reset passwords there" if right else
                      f"{acc.name if acc else 'The account that resets'} lacks the right there: Administration, Directories, AD passwords, Check"})
    lines.append({"ok": True, "t": f"Sent to {first[0]}, the PDC emulator, over LDAPS" if first else f"Sent to the first server of {conf.name} that answers, over LDAPS"})
    steps = [f"Replace the password of {d.ask.get('name')} with one IT Factory makes: it meets the rules of the domain, and nobody chooses it"]
    if d.ask.get("must"):
        steps.append("Set pwdLastSet to 0: the password must be changed at the next logon")
    if d.ask.get("unlock"):
        steps.append("Set lockoutTime to 0: the account is unlocked")
    to_vault = d.ask.get("dest") == "vault"
    steps.append(
        f"Put the new password in the vault account {d.ask.get('name')}: nobody sees it"
        if to_vault
        else f"Keep the new password, sealed, for {d.who_name} alone: shown one time, within 24 hours"
    )
    return {"lines": lines, "dn": d.ask["dn"], "can": look["ok"] and right, "steps": steps, "as": acc.name if acc else ""}


@router.post("/demands/{demand_id}/adreset")
def do_reset(demand_id: str, c: Ctx = Depends(signed_in)):
    """Reset the password of a Reset an AD password demand; the demand is then done. The team that answers, or admins.

    IT Factory makes the password (it meets the rules), resets it with the account that has the right, on the PDC
    emulator first, then must change at next logon and unlock as asked. The password goes to the person who asked,
    shown once for 24 hours, or into the vault account. Activity: "AD password reset" and "IT demand done"; never the password.
    """
    s = c.s
    d = _demand(c, demand_id, lock=True)
    if not demands.can_work(c, d):
        raise Stop(403, "Only the team that answers can reset it.")
    if d.st not in ("todo", "doing"):
        raise Stop(409, "This demand is not waiting for the team.")
    dc = next((conf for x, conf in _dirs(s) if x.id == d.ask.get("dir")), None)
    if dc is None:
        raise Stop(409, "Resets are not allowed in this directory any more.")
    from .sign_in import open_directory
    conf = open_directory(s, s.get(Directory, d.ask["dir"]))
    login, password = adpasswords.reset_login(s, conf, adpasswords.cfg(s).get("dirs") or {})
    vault = s.get(Account, d.ask.get("vault") or "") if d.ask.get("dest") == "vault" else None
    if d.ask.get("dest") == "vault" and vault is None:
        raise Stop(409, "The vault account is not there any more. Refuse the demand, or ask for it again.")
    look_ok = True
    try:
        look = _look(s, conf, dc["ous"], d.ask["dn"])
        look_ok = look["ok"]
        with directory.service(conf) as conn:
            rules, first = adpw.policy(conn, conf), adpw.pdc(conn, conf)
    except directory.DirectoryProblem as e:
        raise Stop(503, f"{conf.name} cannot be reached at the moment. Nothing was changed. ({e})") from None
    if not look_ok:
        raise Stop(409, f"{d.ask.get('name')}: {look['why'].lower()}. Nothing was changed.")
    new = adpw.make_password(rules)
    try:
        server = adpw.reset(conf, login, password, d.ask["dn"], new, must=bool(d.ask.get("must")), unlock=bool(d.ask.get("unlock")), p=rules, first=first)
    except adpw.Refused as e:
        demands._note(c, d, f"Not reset: {e}")
        c.audit("AD password not reset", d.ask.get("name", ""), f"{demands.label(d)}: {e}")
        s.commit()
        raise Stop(409, str(e)) from None
    except directory.DirectoryProblem as e:
        raise Stop(503, str(e)) from None
    ask = dict(d.ask)
    at = now()
    ask["done"] = {"at": at.isoformat(timespec="seconds"), "server": server, "by": c.name}
    if vault is not None:
        row = s.get(AccountPassword, (vault.id, ""))
        sealed = crypto.box().seal(new, f"account password:{vault.id}:")
        if row is None:
            s.add(AccountPassword(account_id=vault.id, env="", secret=sealed, changed=at))
        else:
            row.secret, row.changed = sealed, at
        vault.seen_note = ""
        text = f"Reset on {server}: the new password is in the vault, account {vault.name}."
        c.audit("Password changed", vault.name, f"by the reset of {demands.label(d)}")
    else:
        d.handout = new
        ask["until"] = (at + KEEP).isoformat(timespec="seconds")
        text = (f"Reset on {server}" + (", must change at next logon" if ask.get("must") else "") +
                (", unlocked" if ask.get("unlock") else "") + f". {d.who_name} sees the new password one time, within 24 hours.")
    d.ask = ask
    d.st, d.taker, d.reason = "done", d.taker or c.me, text
    demands._note(c, d, text)
    c.audit("AD password reset", d.ask.get("name", ""), f"{demands.label(d)} on {server} through {login.partition('@')[0]}")
    c.audit("IT demand done", f"{demands.label(d)} {FORM_NAME}", text)
    return c.done()


@router.post("/demands/{demand_id}/adreset/show")
def show(demand_id: str, c: Ctx = Depends(signed_in)):
    """The new password of a reset, for the person who asked only, for 24 hours. Activity: "Reset password shown"."""
    s = c.s
    d = _demand(c, demand_id, lock=True)
    if d.who != c.me:
        raise Stop(403, "Only the person who asked sees the new password.")
    if gone(d) or not d.handout:
        s.commit()
        raise Stop(410, "The new password is gone: it is shown one time, within 24 hours. Ask for a new reset if you still need it.")
    ask, new = dict(d.ask), d.handout
    ask["shown"] = now().isoformat(timespec="seconds")
    d.ask, d.handout = ask, None  # one time: it is not kept after it was shown
    c.audit("Reset password shown", ask.get("name", ""), demands.label(d))
    s.commit()
    return {"password": new}
