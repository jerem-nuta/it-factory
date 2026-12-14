"""Categories of servers and accounts, and types of components, each sorted under main names so that menus stay short.

Servers, accounts and components keep only the name itself. The lists here add the main names and the icons, and keep
names that nothing uses yet. Renaming a name here renames it everywhere it is used; renaming into an existing one joins them.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..core import Ctx, Stop, admin, get_setting, put_setting
from ..tables import Account, Element, Server

router = APIRouter(prefix="/api")
OTHER = "Other"
ICONS = ("net", "shield", "cube", "hub", "globe", "group", "db", "disk", "server", "layers", "app", "box")
TYPE_MAINS = ["Network", "Compute", "Clusters", "Management", "Services", "Storage"]
TYPE_MAIN = {"Network": "Network", "Switch": "Network", "Firewall": "Network", "Node": "Compute", "CVM": "Compute", "Nodes": "Compute", "Server": "Compute",
             "AHV cluster": "Clusters", "VMware cluster": "Clusters", "Proxmox cluster": "Clusters", "Kubernetes": "Clusters", "Prism Central": "Management",
             "Nutanix Central": "Management", "vCenter": "Management", "DNS service": "Services", "Directory": "Services", "Database service": "Services", "Application": "Services",
             "Storage": "Storage", "Object storage": "Storage", "Backup": "Storage"}
TYPES = [*TYPE_MAIN, OTHER]
USUAL_CATS = {"Directory": "Infrastructure", "DNS": "Infrastructure", "Network": "Infrastructure", "Databases": "Data", "Storage": "Data", "Backup": "Data",
              "Web apps": "Applications", "Virtualization": "Platforms", "Monitoring": "Operations", "Remote access": "Operations"}
WHAT = {"cat": ("category", "Category"), "type": ("type", "Type")}


def lists(s, which: str) -> dict:
    """The setting of a name list.

    Returns {"items": names kept even when unused, "map": name -> main, "mains": main names in order, "icons": type -> icon}.
    """
    start = {"items": TYPES, "map": TYPE_MAIN, "mains": TYPE_MAINS, "icons": {}} if which == "type" else {"items": [], "map": {}, "mains": [], "icons": {}}
    return get_setting(s, "names." + which, start)


def used(s, which: str) -> dict[str, int]:
    """How many things use each name."""
    n: dict[str, int] = {}
    if which == "type":
        for kind in s.scalars(select(Element.kind)):
            n[kind] = n.get(kind, 0) + 1
    else:
        for cats in [*s.scalars(select(Server.cats)), *s.scalars(select(Account.cats))]:
            for c in cats or []:
                n[c] = n.get(c, 0) + 1
    return n


def every(s, which: str) -> list[str]:
    """Every category or component type: the kept names and the ones in use."""
    return list(dict.fromkeys([*lists(s, which)["items"], *used(s, which)]))


def _which(which: str) -> str:
    if which not in WHAT:
        raise Stop(404, "There is no such list.")
    return which


def _name(text: str, what: str) -> str:
    name = " ".join(text.split())
    if not name:
        raise Stop(400, f"Give the {what} a name.")
    return name


def _find(names, name: str):
    return next((n for n in names if n.lower() == name.lower()), None)


def _swap(c: Ctx, which: str, old: str, new: str) -> int:
    """Rename old into new wherever it is used. Returns how many things changed."""
    n = 0
    if which == "type":
        for e in c.s.scalars(select(Element).where(Element.kind == old)):
            e.kind, n = new, n + 1
    else:
        for x in [*c.s.scalars(select(Server)), *c.s.scalars(select(Account))]:
            if old in (x.cats or []):
                x.cats, n = list(dict.fromkeys(new if v == old else v for v in x.cats)), n + 1
    return n


class ItemIn(BaseModel):
    """What the browser sends to PUT /api/names/{which}/items."""
    orig: str = Field("", max_length=40)  # empty for a new one
    name: str = Field(max_length=40)
    main: str = Field("", max_length=40)
    icon: str = Field("", max_length=10)


@router.put("/names/{which}/items")
def save_item(which: str, body: ItemIn, c: Ctx = Depends(admin)):
    """Save item: PUT /api/names/{which}/items. Admins only."""
    which = _which(which)
    what, What = WHAT[which]
    L, names = lists(c.s, which), every(c.s, which)
    name, main = _name(body.name, what), " ".join(body.main.split()) or OTHER
    if body.icon and body.icon not in ICONS:
        raise Stop(400, "Choose an icon from the list.")
    items, mp, mains, icons = list(L["items"]), dict(L["map"]), list(L["mains"]), dict(L["icons"])
    if main != OTHER:
        main = _find(mains, main) or main
        if main not in mains:
            mains.append(main)
    other = _find([n for n in names if n != body.orig], name)
    if not body.orig:
        if other:
            raise Stop(409, f"{other} already exists.")
        items.append(name)
        c.audit(f"{What} added", name, main)
    else:
        if body.orig not in names:
            raise Stop(404, f"This {what} does not exist.")
        to = other or name
        n = _swap(c, which, body.orig, to) if to != body.orig else 0
        items = [i for i in items if i != body.orig]
        if to not in items:
            items.append(to)
        mp.pop(body.orig, None)
        icon = icons.pop(body.orig, "")
        if other:  # joined: the other one keeps its own main and icon
            c.audit(f"{What} joined", to, f"{body.orig} joined into it, on {n} things")
            put_setting(c.s, "names." + which, {"items": items, "map": mp, "mains": mains, "icons": icons})
            return c.done()
        if icon:
            icons[to] = icon
        c.audit(f"{What} changed", to, f"was {body.orig}, renamed on {n} things" if to != body.orig else main)
        name = to
    if main == OTHER:
        mp.pop(name, None)
    else:
        mp[name] = main
    if which == "type":
        if body.icon:
            icons[name] = body.icon
        else:
            icons.pop(name, None)
    put_setting(c.s, "names." + which, {"items": items, "map": mp, "mains": mains, "icons": icons})
    return c.done()


@router.delete("/names/{which}/items/{name}")
def delete_item(which: str, name: str, c: Ctx = Depends(admin)):
    """Delete item: DELETE /api/names/{which}/items/{name}. Admins only."""
    which = _which(which)
    what, What = WHAT[which]
    if used(c.s, which).get(name):
        raise Stop(409, f"This {what} is in use. Remove it from what uses it first, or join it into another {what}.")
    L = lists(c.s, which)
    if name not in L["items"]:
        raise Stop(404, f"This {what} does not exist.")
    mp, icons = dict(L["map"]), dict(L["icons"])
    mp.pop(name, None)
    icons.pop(name, None)
    put_setting(c.s, "names." + which, {**L, "items": [i for i in L["items"] if i != name], "map": mp, "icons": icons})
    c.audit(f"{What} deleted", name)
    return c.done()


class MainIn(BaseModel):
    """What the browser sends to PUT /api/names/{which}/mains."""
    orig: str = Field("", max_length=40)
    name: str = Field(max_length=40)


@router.put("/names/{which}/mains")
def save_main(which: str, body: MainIn, c: Ctx = Depends(admin)):
    """Save main: PUT /api/names/{which}/mains. Admins only."""
    which = _which(which)
    what = "main " + WHAT[which][0]
    L = lists(c.s, which)
    name, mains = _name(body.name, what), list(L["mains"])
    if body.orig == OTHER:
        raise Stop(400, "Other cannot be renamed.")
    other = _find([m for m in [*mains, OTHER] if m != body.orig], name)
    if not body.orig:
        if other:
            raise Stop(409, f"{other} already exists.")
        mains.append(name)
        c.audit("Main " + WHAT[which][0] + " added", name)
    else:
        if body.orig not in mains and body.orig not in L["map"].values():
            raise Stop(404, f"This {what} does not exist.")
        to = other or name
        mp = {k: v for k, v in ((k, to if v == body.orig else v) for k, v in L["map"].items()) if v != OTHER}
        mains = [m for m in mains if m != body.orig] if other else [to if m == body.orig else m for m in mains]
        if to != OTHER and to not in mains:
            mains.append(to)
        L = {**L, "map": mp}
        c.audit("Main " + WHAT[which][0] + (" joined" if other else " changed"), to, f"was {body.orig}")
    put_setting(c.s, "names." + which, {**L, "mains": [m for m in mains if m != OTHER]})
    return c.done()


@router.delete("/names/{which}/mains/{name}")
def delete_main(which: str, name: str, c: Ctx = Depends(admin)):
    """Delete main: DELETE /api/names/{which}/mains/{name}. Admins only."""
    which = _which(which)
    L = lists(c.s, which)
    if name in L["map"].values():
        raise Stop(409, "This main " + WHAT[which][0] + " is not empty. Move what is in it first.")
    if name not in L["mains"]:
        raise Stop(404, "This main " + WHAT[which][0] + " does not exist.")
    put_setting(c.s, "names." + which, {**L, "mains": [m for m in L["mains"] if m != name]})
    c.audit("Main " + WHAT[which][0] + " deleted", name)
    return c.done()


@router.post("/names/cat/usual")
def usual_categories(c: Ctx = Depends(admin)):
    """Usual categories: POST /api/names/cat/usual. Admins only.

    Activity: "Usual categories added".
    """
    L = lists(c.s, "cat")
    names = every(c.s, "cat")
    items, mp, mains = list(L["items"]), dict(L["map"]), list(L["mains"])
    for n, m in USUAL_CATS.items():
        if not _find(names, n):
            items.append(n)
            mp[n] = m
        if m not in mains:
            mains.append(m)
    put_setting(c.s, "names.cat", {**L, "items": items, "map": mp, "mains": mains})
    c.audit("Usual categories added", ", ".join(USUAL_CATS))
    return c.done()
