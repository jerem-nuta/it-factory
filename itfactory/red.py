"""2.6d: the red button. In an incident, one member of the red team closes IT Factory, or one menu, for everybody else.

Jerem, 20 December 2026, 07:39: "In case critical problem a red button like nobody can use it unless the red ream"; 07:41: "Only
redteam". Samples approved on 21 December 2026 (06:28: "No continue"), with what they proposed:

- the red team is a directory group (its members sign in with a phone code, every time) and local accounts of IT Factory, at least
  two; a maintenance admin names it with a fresh phone code; nobody joins it while IT Factory is closed;
- one member closes, with why (sealed: only the red team reads it) and a fresh phone code; two members open again, the second within
  30 minutes of the first;
- when all of IT Factory is closed: everybody else is signed out at once, admins, maintenance admins and the emergency account too; a
  sign-in gets the red page; tasks stop after their step and nothing new starts; backups, copies, syslog and the monitoring go on; the
  red team keeps its menus and the vault, and each password it sees is in Activity and syslog as always;
- the last way, when no member can sign in any more: on the console of the server, as root, `sudo bash scripts/red.sh open`.

Kept in the settings "redteam" {dir, name, locals, by, at, seen} and "red" {on, menu, at, by, byName, ask, out, stopped}, its secret the why.
"""

import datetime as dt
import threading

from sqlalchemy import delete, select, update

from .core import EMERGENCY, Ctx, Stop, get_setting, is_local, now, put_setting, secret_setting

TEAM, KEY = "redteam", "red"
ASK_FOR = dt.timedelta(minutes=30)
_refused = {"n": 0}
_lock = threading.Lock()


def team(s) -> dict:
    """Who is in the red team."""
    return get_setting(s, TEAM, {"dir": "", "name": "", "locals": [], "seen": {}})


def state(s) -> dict:
    """Closed or not, since when, by whom."""
    return get_setting(s, KEY, {"on": False, "menu": ""})


def closed_all(s) -> bool:
    """All of IT Factory is closed."""
    st = state(s)
    return bool(st.get("on")) and not st.get("menu")


def closed_menu(s) -> str:
    """The one menu that is closed, or ''."""
    st = state(s)
    return st.get("menu", "") if st.get("on") else ""


def in_group(s, dir_id: str, groups: list[str]) -> bool:
    """In the directory group of the red team (whatever the phone code)."""
    t = team(s)
    return bool(t.get("dir")) and t["dir"] == dir_id and bool(t.get("name")) and t["name"].lower() in {
        g.partition("|")[2].lower() for g in groups if g.startswith(dir_id + "|")}


def is_member(s, person: str, dir_id: str, groups: list[str], code: bool) -> bool:
    """A member of the red team: one of its local accounts, or in its group and signed in with a phone code. Never the emergency account."""
    if person == EMERGENCY:
        return False
    if is_local(person):
        return person.removesuffix("@local") in team(s).get("locals", [])
    return code and in_group(s, dir_id, groups)


def member(c: Ctx) -> bool:
    """This person is in the red team now (cached for the request)."""
    if not hasattr(c, "_red"):
        c._red = is_member(c.s, c.me, c.row.dir_id, c.groups, bool(c.row.code))
    return c._red


def check(c: Ctx) -> None:
    """In each request (core.signed_in): when all is closed, nobody but the red team; signing out still works."""
    if not closed_all(c.s) or member(c) or c.request.url.path == "/api/logout":
        return
    with _lock:
        _refused["n"] += 1
    raise Stop(423, "IT Factory is closed by the red team.", red={"on": True, "at": state(c.s).get("at", "")})


def refused() -> int:
    """How many calls were refused since the red team closed IT Factory, on this server."""
    return _refused["n"]


def view(c: Ctx) -> dict:
    """In the state: closed or not for everyone; the rest for the red team; the red team itself for the maintenance admins."""
    st = state(c.s)
    out = {"on": bool(st.get("on")), "menu": st.get("menu", ""), "at": st.get("at", "") if st.get("on") else "", "member": member(c),
           "needCode": not member(c) and in_group(c.s, c.row.dir_id, c.groups) and not c.row.code}
    if member(c):
        out |= {"by": st.get("byName", ""), "why": secret_setting(c.s, KEY) if st.get("on") else "", "ask": st.get("ask"), "out": st.get("out", 0),
                "stopped": st.get("stopped", []), "refused": refused(), "last": st.get("last")}
    if c.is_maint or member(c):
        t = team(c.s)
        out["team"] = {"dir": t.get("dir", ""), "name": t.get("name", ""), "locals": t.get("locals", []), "by": t.get("by", ""), "at": t.get("at", ""),
                       "seen": sorted(t.get("seen", {}).values())}
    return out


def seen(c: Ctx) -> None:
    """A member who signed in: named on the page of the red team (a directory does not say who is in a group)."""
    if not member(c) or is_local(c.me):
        return
    t = team(c.s)
    if c.me not in t.get("seen", {}):
        put_setting(c.s, TEAM, {**t, "seen": {**t.get("seen", {}), c.me: c.name}})
        c.s.commit()


def set_team(c: Ctx, dir_id: str, name: str, locals_: list[str]) -> dict:
    """Maintenance, Red team: its group and its local accounts. Refused while IT Factory is closed."""
    from .tables import Directory, LocalAccount
    if state(c.s).get("on"):
        raise Stop(409, "The red team is frozen while IT Factory is closed.")
    if dir_id and c.s.get(Directory, dir_id) is None:
        raise Stop(400, "Choose a directory.")
    if bool(dir_id) != bool(name.strip()):
        raise Stop(400, "Give the directory and the name of its group, or neither.")
    names = sorted({n.removesuffix("@local") for n in locals_})
    for n in names:
        a = c.s.get(LocalAccount, n)
        if a is None or not a.on:
            raise Stop(400, f"{n}@local is not a local account that is on. Make it in Maintenance admins first.")
    if not names and not name.strip():
        raise Stop(400, "Give the group of the red team, or its local accounts.")
    if not name.strip() and len(names) < 2:
        raise Stop(400, "At least two members, so that two can open it again: two local accounts, or a directory group.")
    old = team(c.s)
    keep_seen = old.get("seen", {}) if (old.get("dir"), (old.get("name") or "").lower()) == (dir_id, name.strip().lower()) else {}
    new = {"dir": dir_id, "name": name.strip(), "locals": names, "by": c.name, "at": now().isoformat(timespec="minutes"), "seen": keep_seen}
    put_setting(c.s, TEAM, new)
    return new


def close(c: Ctx, menu: str, why: str) -> dict:
    """Close all of IT Factory, or one menu. The fresh phone code was checked before."""
    from . import menus
    from .tables import PendingSignIn, Session, Task
    from .tasks import LIVE
    if not member(c):
        raise Stop(403, "Only the red team presses it.")
    if state(c.s).get("on"):
        raise Stop(409, "It is closed already.")
    if menu and menu not in menus.MENUS:
        raise Stop(400, "Choose a menu.")
    st = {"on": True, "menu": menu, "at": now().isoformat(timespec="minutes"), "by": c.me, "byName": c.name, "ask": None, "out": 0, "stopped": []}
    if not menu:
        rows = list(c.s.scalars(select(Session)))
        gone = [r.token for r in rows if not is_member(c.s, r.person, r.dir_id, list(r.groups or []), bool(r.code))]
        if gone:
            c.s.execute(delete(Session).where(Session.token.in_(gone)))
        c.s.execute(delete(PendingSignIn))
        stopped = c.s.execute(update(Task).where(Task.state.in_(LIVE)).values(stop=True).returning(Task.title)).scalars().all()
        st |= {"out": len({r.person for r in rows if r.token in gone}), "stopped": [t[:120] for t in stopped][:20]}
    put_setting(c.s, KEY, st, secret=why.strip())
    what = menus.MENUS[menu].label if menu else "All of IT Factory"
    c.audit("Closed by the red team", what, f"{st['out']} people signed out, {len(st['stopped'])} tasks stop after their step" if not menu else "for everybody but the red team")
    with _lock:
        _refused["n"] = 0
    return st


def open_again(c: Ctx) -> dict:
    """Two members: the first asks, the second opens, within 30 minutes."""
    if not member(c):
        raise Stop(403, "Only the red team opens it again.")
    st = state(c.s)
    if not st.get("on"):
        raise Stop(409, "It is open.")
    ask, t = st.get("ask") or {}, now()
    if ask and ask.get("by") != c.me and dt.datetime.fromisoformat(ask["at"]) > t - ASK_FOR:
        last = {"closed": st.get("at"), "by": st.get("byName"), "menu": st.get("menu", ""), "opened": t.isoformat(timespec="minutes"), "who": [ask.get("name"), c.name]}
        put_setting(c.s, KEY, {"on": False, "menu": "", "last": last}, secret="")
        c.audit("Opened again by the red team", menu_label(st.get("menu", "")), f"{ask.get('name')} and {c.name}")
        return {"open": True}
    put_setting(c.s, KEY, {**st, "ask": {"by": c.me, "name": c.name, "at": t.isoformat(timespec="minutes")}})
    c.audit("Red team asked to open again", menu_label(st.get("menu", "")), "a second member opens it within 30 minutes")
    return {"open": False}


def menu_label(menu: str) -> str:
    """The name of a menu, or All of IT Factory."""
    from . import menus
    return menus.MENUS[menu].label if menu in menus.MENUS else "All of IT Factory"


def console_open(s) -> bool:
    """scripts/red.sh open, on the console of the server as root: the last way, when no member can sign in any more."""
    from .core import record
    st = state(s)
    if not st.get("on"):
        return False
    last = {"closed": st.get("at"), "by": st.get("byName"), "menu": st.get("menu", ""), "opened": now().isoformat(timespec="minutes"), "who": ["the console of the server"]}
    put_setting(s, KEY, {"on": False, "menu": "", "last": last}, secret="")
    record(s, "console", "", "Opened again on the console", menu_label(st.get("menu", "")), "sudo bash scripts/red.sh open, as root")
    return True


def starts_nothing(s) -> None:
    """tasks.begin: nothing new starts while all of IT Factory is closed."""
    if closed_all(s):
        raise Stop(423, "Nothing new starts while IT Factory is closed by the red team.", red={"on": True})
