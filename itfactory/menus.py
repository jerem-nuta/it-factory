"""2.6d: the menus by group. Each directory group sees the menus an admin gives it, and only those.

Jerem, 20 December 2026, 07:35: "I would like to mask the views in the interface based on group. For example only database custom
groups see the menu and there will be an admin view for ndb admins. We could do the same for network, backup replication failover like
that people sees only what they authorized to see. Only admins can see everything"; 07:41, My secrets: "Available for selected users".
Samples approved on 21 December 2026 (06:28: "No continue").

Three levels for a group and a menu: hidden, sees (its pages, for what the person or their team owns), manages (also its part of
Administration and its approvals). The widest of a person's groups counts. Admins see everything. A group with no line keeps every menu
it had before 2.6d: after the update nothing changes. The server refuses the calls of a hidden menu (403, {"menu": key}); the pages
are not offered. Kept in the setting "menus": {"groups": {"<dir>|<name lower>": {menu: level}}, "asks": [...]}.
"""

import datetime as dt
import re
import threading
from dataclasses import dataclass, field

from .core import Ctx, get_setting, now, put_setting

HIDDEN, SEES, MANAGES = "hidden", "sees", "manages"
LEVELS = (HIDDEN, SEES, MANAGES)
KEY = "menus"


@dataclass(frozen=True)
class Menu:
    """A menu of the user area: its pages, the calls only its pages make, and what Manages opens (admin pages and their calls)."""
    label: str
    pages: tuple[str, ...]
    api: tuple[str, ...] = ()  # path prefixes, after /api
    admin_pages: tuple[str, ...] = ()
    admin_api: tuple[str, ...] = ()
    manage: bool = False  # Manages gives something more than Sees it
    later: str = ""  # a menu that comes with a later version
    note: str = field(default="", compare=False)
    start: str = "sees"  # 2.6e: a group with no line for it; a new menu starts hidden, so that the update shows nobody something new
    group: str = ""  # 2.6e: Applications, in the menu


MENUS: dict[str, Menu] = {
    "environments": Menu("Environments", ("Environments",), note="Its rows also back the accounts of the vault, which keep them"),
    "map": Menu("Dependency map", ("DepMap",), ("/map/", "/traffic"), ("Places",), ("/places", "/map/places"), manage=True),
    "security": Menu("Security", ("Security",), ("/security",), manage=True, note="Manages is the Security right: every rule"),
    "recovery": Menu("Disaster recovery", ("Recovery",), ("/dr",), (), ("/dr",), manage=True, note="Manages answers its requests"),
    "backups": Menu("Backup and replication", ("Backups",), ("/backups",)),
    # 2.7c (Jerem, 23 December 2026, 22:15): hidden until an admin gives it; each person sees what is on their own VMs
    "live": Menu("Live monitoring", ("Live",), ("/live",), ("LiveAdmin",), ("/admin/live",), manage=True, start="hidden"),
    "storage": Menu("Storage", ("Storage",), ("/storage",)),
    "network": Menu("Network", ("Network", "SubnetAsk"), ("/subnets/", "/subnet-requests", "/vms"),
                    ("NetAdmin", "SubnetEdit", "SubnetImport", "FreeSubnets", "Dns", "Vpcs"),
                    ("/subnets", "/free-subnets", "/subnet-ask", "/prism-subnets", "/vlans", "/dns", "/vpcs", "/vpc-externals", "/vpc-flows", "/underlay",
                     "/scans", "/autoscan", "/scan-families"), manage=True),
    "booking": Menu("Cluster booking", ("Bookings",), ("/bookings",), ("ClusterDeploy",), ("/bookings", "/booking-settings", "/cluster-defs", "/deploy-settings"),
                    manage=True),
    "secrets": Menu("My secrets", ("MySecrets",), ("/secrets",), note="What is inside stays, for its owner"),
    "clouds": Menu("My clouds", ("MyClouds",), ("/my-clouds",), ("Clouds",), ("/clouds",), manage=True),
    # 2.6e (Jerem, 21 December 2026, 18:32 and 19:45: "an entry with applications ndb, nkp and others catégories mask or not based on the
    # profile"; "Yes objects files, any new addons, nai"): the group Applications. A new service is a line here, hidden until it is given.
    "databases": Menu("Databases", ("Databases", "NewDatabase"), ("/apps/databases", "/databases"), manage=True, group="Applications"),
    "kubernetes": Menu("Kubernetes", ("Kubernetes",), ("/apps/kubernetes", "/kubernetes"), start="hidden", group="Applications"),
    "objects": Menu("Object storage", ("ObjectStores",), ("/apps/objects",), manage=True, start="hidden", group="Applications"),  # 2.7e: Manages sees every bucket
    "files": Menu("Files", ("FileServers",), ("/apps/files",), manage=True, start="hidden", group="Applications"),  # 2.7e: Manages sees every share and its rights
    "ai": Menu("AI", ("AiServices",), ("/apps/ai",), start="hidden", group="Applications"),
    "apps": Menu("Business applications", ("BizApps",), ("/apps/business",), group="Applications"),
    # 2.6j (Jerem, 22 December 2026, 18:38: "a devops tool box for solutions like awx or terraform")
    "devops": Menu("DevOps tools", ("DevOps",), ("/devops",), manage=True, start="hidden", group="Applications"),
    # 2.6g (Jerem, 22 December 2026, 09:12): hidden until an admin gives it, as every new menu
    "library": Menu("Software library", ("Library", "LibraryBuild"), ("/library",), ("LibraryAdmin",), ("/admin/library",), manage=True, start="hidden", group="Applications"),
}
SHARED = {"/vms": ("network", "map")}  # the page of a VM opens from the map and from Network: hidden only when both are


def _group_key(dir_id: str, name: str) -> str:
    return f"{dir_id}|{name.lower()}"


def saved(s) -> dict:
    """The setting of Menus and groups."""
    return get_setting(s, KEY, {"groups": {}, "asks": []})


def of_groups(s, dir_id: str, groups: list[str]) -> dict[str, str]:
    """The level of each menu for someone in these groups (dir|name): the widest. A group with no line sees every menu."""
    from sqlalchemy import func, select

    from .tables import GroupRight
    names = [g.partition("|")[2].lower() for g in groups if g.startswith(dir_id + "|")]
    with_right = {n.lower() for n in s.scalars(select(GroupRight.name).where(GroupRight.dir_id == dir_id, func.lower(GroupRight.name).in_(names)))} if names else set()
    lines = saved(s)["groups"]
    out = dict.fromkeys(MENUS, HIDDEN)
    counted = False
    for n in sorted(with_right):
        line = lines.get(_group_key(dir_id, n))
        counted = True
        for k, m in MENUS.items():
            lv = (line or {}).get(k, m.start)
            if LEVELS.index(lv) > LEVELS.index(out[k]):
                out[k] = lv
    if not counted:  # in a team, or the maintenance group alone: as before 2.6d (2.6e: the new menus stay hidden)
        out = {k: m.start for k, m in MENUS.items()}
    return out


def levels(c: Ctx) -> dict[str, str]:
    """What this person has of each menu. Admins, the local accounts and the emergency account: everything.

    A menu that the red team closed is hidden from everybody but the red team, admins included.
    """
    if not hasattr(c, "_menus"):
        from . import red
        if c.is_admin:
            c._menus = dict.fromkeys(MENUS, MANAGES)
        else:
            c._menus = of_groups(c.s, c.row.dir_id, c.groups)
            if c.security_right:
                c._menus["security"] = MANAGES
        shut = red.closed_menu(c.s)
        if shut in c._menus and not red.member(c):
            c._menus[shut] = HIDDEN
    return c._menus


def sees(c: Ctx, key: str) -> bool:
    """Whether this menu is in this person's menu."""
    return levels(c).get(key, SEES) != HIDDEN


def manages(c: Ctx, key: str) -> bool:
    """Whether this person has the part of Administration of this menu."""
    return c.is_admin or (MENUS[key].manage and levels(c).get(key) == MANAGES)


def _hit(rest: str, p: str) -> bool:
    """A prefix that ends with / takes what is under it only; another takes itself and what is under it."""
    return rest.startswith(p) if p.endswith("/") else rest == p or rest.startswith(p + "/")


def _menu_of(path: str, prefixes: str) -> list[str]:
    """The menus whose calls (api, or admin_api) this path is: /api/<prefix>..."""
    rest = path.removeprefix("/api")
    return [k for k, m in MENUS.items() if any(_hit(rest, p) for p in getattr(m, prefixes))]


def menu_of_call(path: str) -> list[str]:
    """The menus whose pages make this call."""
    return _menu_of(path, "api")


def managed_call(c: Ctx, path: str) -> bool:
    """2.6d: an admin call that a person who manages its menu may make (core.admin asks)."""
    return any(manages(c, k) for k in _menu_of(path, "admin_api"))


_told: dict[tuple[str, str], float] = {}
_lock = threading.Lock()


def hidden_call(c: Ctx) -> str:
    """The menu this call belongs to when it is hidden from this person, else ''. Written in Activity once a minute for each menu."""
    from . import red
    if c.is_admin and not red.closed_menu(c.s):
        return ""
    path = c.request.url.path
    keys = menu_of_call(path)
    if not keys:
        return ""
    if path.startswith("/api/vms") and any(sees(c, k) for k in SHARED["/vms"]):
        return ""
    if any(sees(c, k) for k in keys):
        return ""
    import time
    key = keys[0]
    with _lock:
        last = _told.get((c.me, key), 0.0)
        tell = time.monotonic() - last > 60
        if tell:
            _told[(c.me, key)] = time.monotonic()
    if tell:
        c.audit("Hidden menu asked", MENUS[key].label, f"{c.request.method} {path}"[:200])
        c.s.commit()
    return key


def view(c: Ctx) -> dict:
    """In the state: the level of each menu for this person, and, for admins, the page Menus and groups."""
    out = {"mine": levels(c), "keys": list(MENUS), "labels": {k: m.label for k, m in MENUS.items()}}
    if c.is_admin:
        from sqlalchemy import select

        from .tables import Directory, GroupRight
        dirs = {d.id: d.name for d in c.s.scalars(select(Directory))}
        st = saved(c.s)
        out |= {"groups": [{"key": _group_key(r.dir_id, r.name), "name": r.name, "dir": dirs.get(r.dir_id, ""), "right": r.right,
                            "line": {k: st["groups"].get(_group_key(r.dir_id, r.name), {}).get(k, m.start) for k, m in MENUS.items()},
                            "saved": _group_key(r.dir_id, r.name) in st["groups"]}
                           for r in c.s.scalars(select(GroupRight).order_by(GroupRight.right, GroupRight.name)) if r.right != "Admin"],
                "admins": [r.name for r in c.s.scalars(select(GroupRight).where(GroupRight.right == "Admin").order_by(GroupRight.name))],
                "menus": [{"key": k, "label": m.label, "manage": m.manage, "later": m.later, "note": m.note, "group": m.group} for k, m in MENUS.items()],
                "asks": [a for a in st.get("asks", []) if a.get("open", True)][-50:]}
    else:
        out["asked"] = [{"menu": a["menu"], "at": a["at"], "open": a.get("open", True), "said": a.get("said", "")}
                        for a in saved(c.s).get("asks", []) if a.get("who") == c.me][-10:]
    return out


def change(c: Ctx, lines: dict[str, dict[str, str]]) -> list[str]:
    """Save the lines of Menus and groups (admins). Gives what changed, for Activity. A line equal to what each menu has by itself is dropped."""
    from sqlalchemy import select

    from .tables import GroupRight
    known = {_group_key(r.dir_id, r.name): r.name for r in c.s.scalars(select(GroupRight)) if r.right != "Admin"}
    st = saved(c.s)
    groups, said = dict(st["groups"]), []
    for g, line in lines.items():
        if g not in known:
            continue
        old = groups.get(g, {})
        new = {k: (lv if lv in LEVELS and (lv != MANAGES or MENUS[k].manage) else SEES) for k, lv in line.items() if k in MENUS}
        diff = [f"{MENUS[k].label} {_word(old.get(k, MENUS[k].start))} → {_word(v)}" for k, v in new.items() if old.get(k, MENUS[k].start) != v]
        if diff:
            said.append(f"{known[g]}: " + ", ".join(diff))
        merged = {k: v for k, v in {**old, **new}.items() if k in MENUS and v != MENUS[k].start}  # 2.6e: what each menu has by itself is not kept
        if merged:
            groups[g] = merged
        else:
            groups.pop(g, None)
    put_setting(c.s, KEY, {**st, "groups": groups})
    return said


def _word(lv: str) -> str:
    return {HIDDEN: "Hidden", SEES: "Sees it", MANAGES: "Manages"}[lv]


WHY = re.compile(r"^[^\x00-\x1f]{0,300}$")


def ask(c: Ctx, key: str, why: str) -> dict:
    """Someone asks for a menu their groups do not see. Kept for the admins, on Menus and groups; 3 open asks a person at most."""
    st = saved(c.s)
    asks = list(st.get("asks", []))
    mine = [a for a in asks if a.get("who") == c.me and a.get("open", True)]
    if any(a["menu"] == key for a in mine):
        return {"already": True}
    if len(mine) >= 3:
        from .core import Stop
        raise Stop(429, "You have 3 asks waiting already. An admin answers them in Administration, People, Menus and groups.")
    from .tables import new_id
    a = {"id": new_id(), "who": c.me, "name": c.name, "menu": key, "why": why.strip(), "at": now().isoformat(timespec="minutes"), "open": True,
         "groups": [g.partition("|")[2] for g in c.groups if g.startswith(c.row.dir_id + "|")][:20]}
    asks = (asks + [a])[-300:]
    put_setting(c.s, KEY, {**st, "asks": asks})
    return a


def answer(c: Ctx, ask_id: str, said: str) -> dict | None:
    """An admin answers an ask: it is closed, with a few words for the person."""
    st = saved(c.s)
    asks = list(st.get("asks", []))
    for a in asks:
        if a["id"] == ask_id and a.get("open", True):
            a |= {"open": False, "said": said.strip()[:300], "by": c.name, "when": now().isoformat(timespec="minutes")}
            put_setting(c.s, KEY, {**st, "asks": asks})
            return a
    return None


def old_asks(s, days: int = 90) -> None:
    """Answered asks are kept 90 days."""
    st = saved(s)
    t = now() - dt.timedelta(days=days)
    keep = [a for a in st.get("asks", []) if a.get("open", True) or dt.datetime.fromisoformat(a.get("when") or a["at"]) > t]
    if len(keep) != len(st.get("asks", [])):
        put_setting(s, KEY, {**st, "asks": keep})
