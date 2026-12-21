"""2.5c: the categories IT Factory gives by itself.

Jerem, 18 December 17:22: "if there are some elements like prism central, or prism element or esxi cluster o nutanix (cvm) then tag
automaticaly as nutanix, ahv cluster tag as ahv and vmware on nutanix as nutanix and esxi".

    Prism Central                                     Nutanix, Prism Central (2.6c)
    NDB (2.5e); Nutanix Central; Security Central     Nutanix
    AHV cluster, its nodes and its CVMs               Nutanix, AHV; and AOS on the cluster and its CVMs (2.6c)
    a VM that is a component                          VM (2.6c), and its system
    ESXi cluster on Nutanix, its nodes and its CVMs   Nutanix, ESXi
    Hyper-V cluster on Nutanix, its nodes and CVMs    Nutanix, Hyper-V
    VMware cluster, ESXi host                         ESXi
    vCenter                                           VMware
    DNS service; Directory                            DNS; Directory (and what envlines.py puts in Environments)
    VM (2.5d)                                         its system, as its guest tools say it: Microsoft, Windows 2022 (osname.py)

A component keeps its categories in meta "tags", and those given here once in meta "tagged": one that an admin takes off does not come
back. When its type changes (an ESXi cluster once read as AHV), what the old type gave goes. Its line in Environments follows: it gets
them when they are given, when the line is made, and when an admin changes them on the component.

The rule runs before each save of the database, so it covers every way in (a form, a reading, an import), and at the start of the server
for what was there before 2.5c. A category renamed in Administration, Categories is given under its new name from then on; one deleted
there is not given any more (setting "tags").
"""

import logging

from sqlalchemy import event, func, inspect, or_, select
from sqlalchemy.orm import Session as DbSession

from . import osname
from .core import get_setting, put_setting, record
from .tables import Element, Server

log = logging.getLogger("itfactory")
NUTANIX, AHV, ESXI, HYPERV, VMWARE, NKP = "Nutanix", "AHV", "ESXi", "Hyper-V", "VMware", "NKP"
PC, AOS, VM = "Prism Central", "AOS", "VM"  # 2.6c (Jerem, 20 December 2026, 21:46): "tag ... Nutanix, prism central, aos and so on", "All the vms should go at least to a category vm"
MAIN = {NUTANIX: "Platforms", PC: "Platforms", AOS: "Platforms", AHV: "Platforms", ESXI: "Platforms", HYPERV: "Platforms", VMWARE: "Platforms", NKP: "Platforms",
        "DNS": "Infrastructure", "Directory": "Infrastructure", VM: "Infrastructure"}
GIVEN = tuple(MAIN)  # each one with the main name it is sorted under
KIND = {"Prism Central": (NUTANIX, PC), "Nutanix Central": (NUTANIX,), "AHV cluster": (NUTANIX, AOS, AHV), "Nutanix ESXi cluster": (NUTANIX, AOS, ESXI),
        "Nutanix Hyper-V cluster": (NUTANIX, AOS, HYPERV), "VMware cluster": (ESXI,), "ESXi host": (ESXI,), "Hyper-V host": (HYPERV,), "vCenter": (VMWARE,), "NSX Manager": (VMWARE,),
        "CVM": (NUTANIX, AOS), "Database service": (NUTANIX,), "VM": (VM,), "Security Central": (NUTANIX,), "DNS service": ("DNS",), "Directory": ("Directory",)}
PARTS = ("Node", "Nodes", "CVM", "ESXi host", "Hyper-V host")  # what takes the categories of its cluster


def wanted(e: Element, cluster: Element | None) -> list[str]:
    """The categories a component has by what it is, and by the cluster it is in."""
    out = list(KIND.get(e.kind, ()))
    for x in (cluster if e.kind in PARTS else None, e):
        if x is not None and x.kind in KIND and "cluster" in x.kind:
            aos = str(((x.meta or {}).get("vcsrc") or {}).get("storage") or "").startswith("Nutanix")  # a VMware cluster whose storage is AOS
            out += [k for k in KIND[x.kind] if k != AOS or x is e or e.kind == "CVM"] + ([NUTANIX] if aos else [])  # 2.6c: AOS on a cluster and its CVMs, not its nodes
    if is_nkp(e):
        out += [NUTANIX, NKP]
    return [k for k in GIVEN if k in out] + system(e)


def is_nkp(e: Element) -> bool:
    """2.5e: a cluster of Nutanix Kubernetes Platform, as its reading in Security says (apps.from_k8s)."""
    return e.kind == "Kubernetes" and bool((e.meta or {}).get("nkp"))


def system(e: Element) -> list[str]:
    """2.5d: the system of a VM that is a component, as the last reading said it."""
    return [str(t) for t in ((e.meta or {}).get("vm") or {}).get("os") or []] if e.kind == "VM" else []


def systems(s, rows: list[dict]) -> None:
    """2.5d: the VMs of a reading that are components get the system it said; the tags follow when they are saved."""
    by = {v.get("id"): v for v in rows if v.get("id")}
    for e in s.scalars(select(Element).where(Element.kind == "VM")):
        vm = (e.meta or {}).get("vm") or {}
        v = by.get(vm.get("id"))
        if v is not None and (v.get("ost") or []) != (vm.get("os") or []):
            e.meta = {**e.meta, "vm": {k: x for k, x in vm.items() if k != "os"} | ({"os": v["ost"]} if v.get("ost") else {})}


class Names(dict):
    """The name of each category given here; a system keeps its own name until an admin gives it another."""

    def __missing__(self, k: str) -> str:
        return k


def called(s) -> dict[str, str]:
    """The name each category given here has now: the one Administration, Categories renamed it to, "" when it was deleted there."""
    return Names({k: k for k in GIVEN} | (get_setting(s, "tags", {}).get("as") or {}))


def of(e: Element) -> list[str]:
    """The categories of a component."""
    return list((e.meta or {}).get("tags") or [])


def put(e: Element, tags: list[str], tagged: list[str] | None = None) -> None:
    """Keep the categories of a component, and what was given here once."""
    meta = {k: v for k, v in (e.meta or {}).items() if k not in ("tags", "tagged")}
    tagged = list((e.meta or {}).get("tagged") or []) if tagged is None else tagged
    e.meta = meta | ({"tags": list(dict.fromkeys(tags))} if tags else {}) | ({"tagged": tagged} if tagged else {})


def lines_of(s, e: Element) -> list[Server]:
    """The lines of a component in Environments: the same FQDN or name, or the same short name with one of its addresses."""
    names = {e.name.lower(), *(f.lower() for f in e.fqdns or [])}
    rows = s.scalars(select(Server).where(or_(func.lower(Server.f).in_(names), func.split_part(func.lower(Server.f), ".", 1) == e.name.lower())))
    return [x for x in rows if _same(x, e)]


def _same(x: Server, e: Element) -> bool:
    f = x.f.lower()
    if f == e.name.lower() or f in (n.lower() for n in e.fqdns or []):
        return True
    return f.partition(".")[0] == e.name.lower() and any(a.strip() in (e.ips or []) for a in (x.ip or "").split(",") if a.strip())


def main_of(name: str) -> str:
    """The main name a category given here is sorted under."""
    return MAIN.get(name) or (osname.MAIN if osname.known(name) else "")


def listed(s, names: list[str]) -> None:
    """The names given here are in the list of Administration, Categories, under their main name, unless an admin sorted them already."""
    from .routes.names import lists

    now = lists(s, "cat")
    new = [n for n in names if n not in now["items"]]
    if new:
        add = {n: main_of(n) for n in new if n not in now["map"] and main_of(n)}
        put_setting(s, "names.cat", {**now, "items": [*now["items"], *new], "map": {**now["map"], **add},
                                     "mains": [*now["mains"], *(m for m in dict.fromkeys(add.values()) if m not in now["mains"])]})


def give(s, els: list[Element], rows: list[Server] = ()) -> dict[str, int]:
    """Give these components the categories they never had, take back those of a type they are no more, and fill new lines of Environments.

    Gives how many components got each category.
    """
    by, names, n = {e.id: e for e in els}, None, {}
    for e in els:
        tagged = list((e.meta or {}).get("tagged") or [])
        if e.kind not in KIND and e.kind not in PARTS and not tagged and not system(e) and not is_nkp(e):
            continue
        up = (by.get(e.part) or s.get(Element, e.part)) if e.part else None
        want = wanted(e, up)
        fresh, gone = [k for k in want if k not in tagged], [k for k in tagged if k not in want]
        if not fresh and not gone:
            continue
        names = names or called(s)
        add, off = [names[k] for k in fresh if names[k]], {names[k] for k in gone}
        before = of(e)
        put(e, [*(t for t in before if t not in off), *add], [k for k in tagged if k in want] + fresh)
        for x in lines_of(s, e):
            x.cats = list(dict.fromkeys([*(t for t in x.cats or [] if t not in off), *add]))
        for k in add:
            n[k] = n.get(k, 0) + 1
    if n:
        listed(s, list(n))
    if rows:
        every = [e for e in s.scalars(select(Element)) if of(e)]
        for x in rows:
            for e in every:
                if _same(x, e):
                    x.cats = list(dict.fromkeys([*(x.cats or []), *of(e)]))
    return n


@event.listens_for(DbSession, "before_flush")
def _before_flush(s, _ctx, _instances) -> None:
    """Every component and every new line of Environments about to be saved."""
    els = [x for x in (*s.new, *s.dirty) if isinstance(x, Element)]
    rows = [x for x in s.new if isinstance(x, Server)]
    for e in list(els):  # a cluster of another type now: its parts follow, changed or not
        if e.kind in KIND and e not in s.new and inspect(e).attrs.kind.history.has_changes():
            els += [x for x in s.scalars(select(Element).where(Element.part == e.id)) if x not in els]
    if els or rows:
        give(s, els, rows)


def at_start(s) -> bool:
    """What was there before 2.5c, at the start of the server. True when something was given."""
    n = give(s, list(s.scalars(select(Element))))
    if n:
        record(s, "IT Factory", "", "Categories given", "Components", ", ".join(f"{k} on {v}" for k, v in n.items()))
    return bool(n)


# ---------- Administration, Categories

def renamed(s, old: str, new: str) -> int:
    """A category renamed, joined into another, or deleted (""): the components follow, and so does what is given from then on."""
    n = 0
    for e in s.scalars(select(Element)):
        if old in of(e):
            put(e, [t for t in (new if t == old else t for t in of(e)) if t])
            n += 1
    names = called(s)
    if old in names.values():
        put_setting(s, "tags", {"as": {k: new if v == old else v for k, v in names.items()}})
    elif osname.known(old) and old not in names:  # 2.5d: the systems are not in the fixed list
        put_setting(s, "tags", {"as": dict(names) | {old: new}})
    return n


def back(s, name: str) -> None:
    """A category of GIVEN made again by an admin after it was deleted: it is given again, to what comes from then on."""
    names = called(s)
    if names.get(name) == "":
        put_setting(s, "tags", {"as": names | {name: name}})
