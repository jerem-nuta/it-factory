"""Categories of servers, accounts and components, and types of components, each sorted under main names so that menus stay short.

Servers, accounts and components keep only the name itself. The lists here add the main names and the icons, and keep
names that nothing uses yet. Renaming a name here renames it everywhere it is used; renaming into an existing one joins them.

The folders of the Components tree (2.0b) are here too: Administration, Components, Tree, and the Tree of the Dependency
map. Admins build folders and subfolders (Nutanix, then Prism Central and Prism Element; Database, then Oracle, PostgreSQL...)
and put component types in them. A component shows in the folder of its type, and the parts of a cluster (its nodes and
CVMs) show under their cluster. A type sits in one folder at most; a type in no folder shows under "Not in a folder".
Everyone sees the same folders, each with only the components they may see.

2.5e: two views, Management (what runs the platform) and Application (what runs for people). The view is the one of the type (views.py), and an
admin can move a type; a folder shows in the views of the types it holds. In Management a cluster sits under its Prism Central or its vCenter.
"""

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..answer import APIRouter
from .. import tags, views
from ..core import Ctx, Stop, admin, get_setting, put_setting
from ..tables import Account, Element, Server

router = APIRouter(prefix="/api")
OTHER = "Other"
ICONS = ("net", "shield", "cube", "hub", "globe", "group", "db", "disk", "server", "layers", "app", "box", "bolt", "ndb", "cvm", "vm", "wheel")
TYPE_MAINS = ["Network", "Compute", "Clusters", "Management", "Services", "Databases", "Storage", "Power"]  # Power (a UPS, a PDU): 2.5a, for the start order
TYPE_MAIN = {"Network": "Network", "Switch": "Network", "Firewall": "Network", "Node": "Compute", "CVM": "Compute", "Nodes": "Compute", "Server": "Compute",
             "AHV cluster": "Clusters", "VMware cluster": "Clusters", "Proxmox cluster": "Clusters", "Kubernetes": "Clusters", "Prism Central": "Management",
             "Nutanix Central": "Management", "Security Central": "Management", "vCenter": "Management", "NSX Manager": "Management", "DNS service": "Services", "Directory": "Services",
             "Database service": "Services", "Application": "Services",
             "Oracle database": "Databases", "Oracle RAC": "Databases", "SQL Server": "Databases", "PostgreSQL": "Databases", "MySQL": "Databases", "MariaDB": "Databases",
             "MongoDB": "Databases", "Database": "Databases",  # 2.5e: what NDB deploys
             "Storage": "Storage", "Object storage": "Storage", "Backup": "Storage", "Power": "Power"}
TYPES = [*TYPE_MAIN, OTHER]
# the types that came with 2.5e, and Flow Security Central with 2.6c: a list that an admin saved before has not heard of them (_newer)
NEW_25E = ["NSX Manager", "Oracle database", "Oracle RAC", "SQL Server", "PostgreSQL", "MySQL", "MariaDB", "MongoDB", "Database", "Security Central"]
USUAL_CATS = {"Directory": "Infrastructure", "DNS": "Infrastructure", "Network": "Infrastructure", "Databases": "Data", "Storage": "Data", "Backup": "Data",
              "Web apps": "Applications", "Virtualization": "Platforms", "Monitoring": "Operations", "Remote access": "Operations"}
WHAT = {"cat": ("category", "Category"), "type": ("type", "Type")}
TREE_DEPTH, TREE_MAX = 4, 200  # folders in folders: at most 4 levels, and 200 folders in all


def _folder(id_: str, name: str, parent: str = "", types: tuple = ()) -> dict:
    return {"id": id_, "name": name, "parent": parent, "types": list(types)}


# The usual folders, until an admin saves others. A parent always comes before its subfolders. 2.5e: those of Management, then those of
# Application, as the sample that Jerem validated on 18 December. A cluster with no Prism Central and no vCenter is in the folder itself.
TREE = [
    _folder("pc", "Prism Central", "", ("Prism Central", "Nutanix Central", "AHV cluster", "Nutanix ESXi cluster", "Nutanix Hyper-V cluster")),
    _folder("vc", "vCenter", "", ("vCenter", "VMware cluster")),
    _folder("nsx", "NSX", "", ("NSX Manager",)),
    _folder("ndb", "NDB", "", ("Database service",)),
    _folder("k8s", "Kubernetes management", "", ("Kubernetes",)),
    _folder("hyperv", "Microsoft Hyper-V", "", ("Windows failover cluster",)),
    _folder("clusters", "Other clusters", "", ("Proxmox cluster",)),
    _folder("network", "Network", "", ("Network", "Switch fabric", "Switch", "Firewall")),
    _folder("storage", "Storage", "", ("Storage", "Object storage", "Backup")),
    _folder("services", "Services", "", ("DNS service", "Directory")),
    _folder("servers", "Servers", "", ("Server", "VM", "Node", "Nodes", "CVM", "ESXi host", "Hyper-V host", "RAC node")),
    _folder("power", "Power", "", ("Power",)),
    _folder("db", "Databases", "", ("Database",)),
    _folder("db-oracle", "Oracle", "db", ("Oracle RAC", "Oracle database")),
    _folder("db-mssql", "Microsoft SQL Server", "db", ("SQL Server",)),
    _folder("db-pg", "PostgreSQL", "db", ("PostgreSQL",)),
    _folder("db-mysql", "MySQL", "db", ("MySQL",)),
    _folder("db-mariadb", "MariaDB", "db", ("MariaDB",)),
    _folder("db-mongo", "MongoDB", "db", ("MongoDB",)),
    _folder("apps", "Applications", "", ("Application",)),
    _folder("k8sapps", "Kubernetes applications"),  # the namespaces: no component, so no type
]


def lists(s, which: str) -> dict:
    """The setting of a name list.

    Returns {"items": names kept even when unused, "map": name -> main, "mains": main names in order, "icons": type -> icon}, and for the types
    "views": the view of each type an admin moved (2.5e).
    """
    if which == "type":
        return _newer(get_setting(s, "names.type", {"items": TYPES, "map": TYPE_MAIN, "mains": TYPE_MAINS, "icons": {}}))
    return get_setting(s, "names." + which, {"items": [], "map": {}, "mains": [], "icons": {}})


def _newer(L: dict) -> dict:
    """A list of types saved before 2.5e: the types that came since join it, once ("had" says which ones did). One deleted after that stays away."""
    fresh = [t for t in NEW_25E if t not in (L.get("had") or ())]
    if not fresh:
        return L
    there, mains, mp = {t.lower() for t in L["items"]}, list(L["mains"]), dict(L["map"])
    add = [t for t in fresh if t.lower() not in there]
    for t in add:
        # beside the vCenter, or the Prism Central (2.6c), under the name an admin gave
        main = (mp.get("vCenter") if t == "NSX Manager" else mp.get("Prism Central") if t == "Security Central" else "") or TYPE_MAIN[t]
        mp[t] = _find(mains, main) or main
        if mp[t] not in mains:
            mains.append(mp[t])
    return {**L, "items": [*L["items"], *add], "map": mp, "mains": mains, "had": NEW_25E}


def tree(s) -> dict:
    """The folders of the Components tree: the ones an admin saved, else the usual ones. "usual" lets an admin go back to them.

    2.5e: "views" gives the types of the Application view, and those an admin moved: {type: view}; every other one is in Management.
    """
    saved = get_setting(s, "tree").get("folders")
    return {"folders": saved if saved is not None else TREE, "saved": saved is not None, "usual": TREE, "views": views.chosen(lists(s, "type"))}


def _tree_type(s, old: str, new: str | None) -> None:
    """A type renamed (new), joined into another (new), or deleted (None): the folders follow. A joined type stays in the first folder."""
    folders = [dict(f, types=list(f["types"])) for f in tree(s)["folders"]]
    if not any(old in f["types"] for f in folders):
        return
    seen: set[str] = set()
    for f in folders:
        kept = []
        for t in f["types"]:
            t = new if t == old else t
            if t and t not in seen:
                seen.add(t)
                kept.append(t)
        f["types"] = kept
    put_setting(s, "tree", {"folders": folders})


def used(s, which: str) -> dict[str, int]:
    """How many things use each name."""
    n: dict[str, int] = {}
    if which == "type":
        for kind in s.scalars(select(Element.kind)):
            n[kind] = n.get(kind, 0) + 1
    else:
        for cats in [*s.scalars(select(Server.cats)), *s.scalars(select(Account.cats)), *s.scalars(select(Element.meta["tags"]))]:
            for c in cats or []:
                n[c] = n.get(c, 0) + 1
    return n


def every(s, which: str) -> list[str]:
    """Every category or component type: the kept names and the ones in use."""
    return list(dict.fromkeys([*lists(s, which)["items"], *used(s, which)]))


def place_type(s, kind: str, near: str) -> None:
    """Put a type in the saved folder of the Components tree that holds `near` (2.0d), unless a folder holds it already."""
    saved = get_setting(s, "tree").get("folders")
    if not saved or any(kind in f["types"] for f in saved):
        return
    home = next((f for f in saved if near in f["types"]), None)
    if home is not None:
        home["types"] = [*home["types"], kind]
        put_setting(s, "tree", {"folders": saved})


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
        n += tags.renamed(c.s, old, new)  # 2.5c: the components too, and what IT Factory gives by itself
    return n


class ItemIn(BaseModel):
    """What the browser sends to PUT /api/names/{which}/items."""
    orig: str = Field("", max_length=40)  # empty for a new one
    name: str = Field(max_length=40)
    main: str = Field("", max_length=40)
    icon: str = Field("", max_length=10)
    view: str = Field("", pattern="^(|management|application)$")  # 2.5e, a type: its view in Components; empty leaves it as it is


@router.put("/names/{which}/items")
def save_item(which: str, body: ItemIn, c: Ctx = Depends(admin)):
    """Save item: PUT /api/names/{which}/items. Admins only."""
    which = _which(which)
    what, What = WHAT[which]
    L, names = lists(c.s, which), every(c.s, which)
    name, main = _name(body.name, what), " ".join(body.main.split()) or OTHER
    if body.icon and body.icon not in ICONS:
        raise Stop(400, "Choose an icon from the list.")
    items, mp, mains, icons, moved = list(L["items"]), dict(L["map"]), list(L["mains"]), dict(L["icons"]), dict(L.get("views") or {})
    keep = lambda: put_setting(c.s, "names." + which, {"items": items, "map": mp, "mains": mains, "icons": icons} | ({"views": moved} if moved else {}) | ({"had": NEW_25E} if which == "type" else {}))  # noqa: E731
    if main != OTHER:
        main = _find(mains, main) or main
        if main not in mains:
            mains.append(main)
    other = _find([n for n in names if n != body.orig], name)
    if not body.orig:
        if other:
            raise Stop(409, f"{other} already exists.")
        items.append(name)
        if which == "cat":
            tags.back(c.s, name)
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
        icon, was = icons.pop(body.orig, ""), views.view_of(L, body.orig)
        moved.pop(body.orig, None)
        if which == "type" and to != body.orig:
            _tree_type(c.s, body.orig, to)
        if other:  # joined: the other one keeps its own main and icon
            c.audit(f"{What} joined", to, f"{body.orig} joined into it, on {n} things")
            keep()
            return c.done()
        if icon:
            icons[to] = icon
        if which == "type" and views.view_of({}, to) != was:  # renamed: it stays in its view
            moved[to] = was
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
        if body.view and body.view != views.view_of({"views": moved}, name):
            moved.pop(name, None)
            if views.view_of({}, name) != body.view:
                moved[name] = body.view
            c.audit("Type moved", name, f"to the {body.view.capitalize()} view")
    keep()
    return c.done()


@router.delete("/names/{which}/items/{name}")
def delete_item(which: str, name: str, everywhere: bool = False, c: Ctx = Depends(admin)):
    """Delete item: DELETE /api/names/{which}/items/{name}. Admins only.

    A category in use is deleted only with ?everywhere=true (2.0d): it is taken off its servers, accounts and components first, which stay.
    A component type in use is never deleted: each component needs one.
    """
    which = _which(which)
    what, What = WHAT[which]
    n_used = used(c.s, which).get(name, 0)
    if n_used and (which == "type" or not everywhere):
        raise Stop(409, f"This {what} is in use. Remove it from what uses it first, or join it into another {what}.")
    L = lists(c.s, which)
    if name not in L["items"] and not n_used:
        raise Stop(404, f"This {what} does not exist.")
    off = {"servers": 0, "accounts": 0, "components": 0}
    if n_used:
        for key, table in (("servers", Server), ("accounts", Account)):
            for x in c.s.scalars(select(table)):
                if name in (x.cats or []):
                    x.cats, off[key] = [v for v in x.cats if v != name], off[key] + 1
    if which == "cat":
        off["components"] = tags.renamed(c.s, name, "")
    mp, icons = dict(L["map"]), dict(L["icons"])
    mp.pop(name, None)
    icons.pop(name, None)
    put_setting(c.s, "names." + which, {**L, "items": [i for i in L["items"] if i != name], "map": mp, "icons": icons}
                | ({"views": {k: v for k, v in L["views"].items() if k != name}} if L.get("views") else {}))
    if which == "type":
        _tree_type(c.s, name, None)
    taken = ", ".join(f"{n} {k[:-1] if n == 1 else k}" for k, n in off.items() if n)
    c.audit(f"{What} deleted", name, f"taken off {taken}" if taken else "")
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


class FolderIn(BaseModel):
    """A folder of the Components tree. Its parent is "" at the top, else the id of a folder sent before it."""
    id: str = Field(min_length=1, max_length=32, pattern=r"^[a-z0-9][a-z0-9-]*$")
    name: str = Field(max_length=60)
    parent: str = Field("", max_length=32)
    types: list[str] = Field(default_factory=list, max_length=60)


class TreeIn(BaseModel):
    """What the browser sends to PUT /api/names/tree: every folder, in order."""
    folders: list[FolderIn] = Field(max_length=TREE_MAX)


@router.put("/names/tree")
def save_tree(body: TreeIn, c: Ctx = Depends(admin)):
    """Save the folders of the Components tree: PUT /api/names/tree. Admins only.

    A type typed here that does not exist yet joins Component types too, under Other.
    Activity: "Components tree changed".
    """
    known = every(c.s, "type")
    out: list[dict] = []
    depth: dict[str, int] = {}
    where: dict[str, tuple[str, str]] = {}  # type (lower case) -> the id and name of the folder it is in
    for f in body.folders:
        name = " ".join(f.name.split())
        if not name:
            raise Stop(400, "Give every folder a name.")
        if f.id in depth:
            raise Stop(400, f"Two folders have the same id: {f.id}.")
        if f.parent and f.parent not in depth:
            raise Stop(400, f"The folder above {name} is missing. Reload the page and try again.")
        d = depth[f.parent] + 1 if f.parent else 1
        if d > TREE_DEPTH:
            raise Stop(400, f"{name} is {d} folders deep. Keep at most {TREE_DEPTH} levels.")
        if _find([x["name"] for x in out if x["parent"] == f.parent], name):
            raise Stop(409, f"Two folders are called {name} in the same place. Give them different names.")
        types: list[str] = []
        for t in f.types:
            t = " ".join(t.split())
            if not t:
                continue
            if len(t) > 40:
                raise Stop(400, f"A type has at most 40 characters: {t[:40]}…")
            t = _find(known, t) or _find(types, t) or t
            if t.lower() in where and where[t.lower()][0] != f.id:
                raise Stop(409, f"{t} is in two folders, {where[t.lower()][1]} and {name}. A type sits in one folder: remove it from one of them.")
            where[t.lower()] = (f.id, name)
            if t not in types:
                types.append(t)
        depth[f.id] = d
        out.append({"id": f.id, "name": name, "parent": f.parent, "types": types})
    new = [t for f in out for t in f["types"] if not _find(known, t)]
    if new:
        L = lists(c.s, "type")
        put_setting(c.s, "names.type", {**L, "items": [*L["items"], *new]})
    put_setting(c.s, "tree", {"folders": out})
    c.audit("Components tree changed", f"{len(out)} folders", "New types: " + ", ".join(new) if new else "")
    return c.done()
