"""Switch fabrics (2.0d): two switches or more that work as one, such as a top-of-rack pair (MLAG, vPC, VLT) or a stack.

A fabric is a component of type "Switch fabric", and its switches are its parts, as the nodes of a cluster are. It needs at
least one of them (a group): with one switch down it works with limits, with all of them down it stops. The nodes keep each
card on its own switch, so what stops when one switch fails stays exact. The map folds the switches into their fabric until it
is unfolded; Components and the Tree show the fabric with its switches under it.
"""

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from ..answer import APIRouter
from ..core import Ctx, Stop, admin, get_setting, put_setting
from ..tables import Element, new_id
from . import names as name_lists

router = APIRouter(prefix="/api")
FABRIC = "Switch fabric"
MODES = ("MLAG", "vPC", "VLT", "Stack", "Other")


class FabricIn(BaseModel):
    """What the browser sends to POST /api/fabrics and PUT /api/fabrics/{fabric_id}."""
    name: str = Field(min_length=1, max_length=80)
    mode: str = Field("MLAG", max_length=10)
    switches: list[str] = Field(max_length=8)
    desc: str = Field("", max_length=300)


def _known(c: Ctx) -> None:
    """The type Switch fabric in Component types (under Network) and in the folder of the Tree that holds the switches."""
    L = name_lists.lists(c.s, "type")
    if FABRIC not in name_lists.every(c.s, "type"):
        put_setting(c.s, "names.type", {**L, "items": [*L["items"], FABRIC], "map": {**L["map"], FABRIC: "Network"} if "Network" in L["mains"] else L["map"]})
    saved = get_setting(c.s, "tree").get("folders")
    if saved is not None and not any(FABRIC in f["types"] for f in saved):
        home = next((f for f in saved if "Switch" in f["types"]), saved[0] if saved else None)
        if home is not None:
            home["types"] = [FABRIC, *home["types"]]
            put_setting(c.s, "tree", {"folders": saved})


def _save(c: Ctx, x: Element, body: FabricIn) -> list[str]:
    """Check and keep a fabric. Gives what changed, in words."""
    name = " ".join(body.name.split())
    if not name:
        raise Stop(400, "Give the fabric a name, such as ecx-r1r3-tor.")
    if c.s.scalar(select(Element.id).where(func.lower(Element.name) == name.lower(), Element.id != x.id)):
        raise Stop(409, f"Another component is already called {name}.")
    if body.mode not in MODES:
        raise Stop(400, "Choose how the switches work together: " + ", ".join(MODES) + ".")
    ids = list(dict.fromkeys(body.switches))
    if len(ids) < 2:
        raise Stop(400, "A fabric has two switches or more.")
    rows = {e.id: e for e in c.s.scalars(select(Element).where(Element.id.in_(ids)))}
    if len(rows) < len(ids):
        raise Stop(409, "A switch chosen no longer exists. Open the fabric again.")
    for i in ids:
        e = rows[i]
        if e.kind != "Switch":
            raise Stop(400, f"{e.name} is a {e.kind}, not a switch.")
        if e.part and e.part != x.id:
            other = c.s.get(Element, e.part)
            raise Stop(409, f"{e.name} is already part of {other.name if other else 'another component'}. Take it out there first.")
        if c.s.scalar(select(func.count()).select_from(Element).where(Element.part == e.id)):
            raise Stop(409, f"Other components are part of {e.name}: it cannot be part of a fabric.")
    words = []
    old = {e.id: e for e in c.s.scalars(select(Element).where(Element.part == x.id))} if x.name else {}
    for i, e in old.items():
        if i not in rows:
            e.part = None
            words.append(f"{e.name} taken out")
    for i in ids:
        if rows[i].part != x.id:
            rows[i].part = x.id
            words.append(f"{rows[i].name} added")
    if x.name and x.name != name:
        words.append(f"renamed from {x.name}")
    mode = ((x.meta or {}).get("fabric") or {}).get("mode")
    if mode and mode != body.mode:
        words.append(f"{mode} → {body.mode}")
    x.name, x.kind, x.descr = name, FABRIC, body.desc.strip()[:300]
    x.env = x.env or next((rows[i].env for i in ids if rows[i].env), "")
    x.meta = {**(x.meta or {}), "fabric": {"mode": body.mode}}
    x.groups = [{"ids": ids, "need": 1, "k": "stop"}]
    _known(c)
    return words


@router.post("/fabrics")
def new_fabric(body: FabricIn, c: Ctx = Depends(admin)):
    """New switch fabric: POST /api/fabrics. Admins only.

    Activity: "Switch fabric created".
    """
    x = Element(id=new_id(), name="", kind=FABRIC, descr="", env="", fqdns=[], ips=[], roles={}, part=None, groups=[], ranges=[], nets=[], meta={}, net=[], access=[])
    _save(c, x, body)
    c.s.add(x)
    c.s.flush()
    names = [e.name for e in c.s.scalars(select(Element).where(Element.part == x.id).order_by(Element.name))]
    c.audit("Switch fabric created", x.name, f"{body.mode}: " + ", ".join(names))
    return c.done(id=x.id)


@router.put("/fabrics/{fabric_id}")
def edit_fabric(fabric_id: str, body: FabricIn, c: Ctx = Depends(admin)):
    """Change a switch fabric: PUT /api/fabrics/{fabric_id}. Admins only. A switch taken out stays, on its own.

    Activity: "Switch fabric changed".
    """
    x = c.s.get(Element, fabric_id)
    if x is None or x.kind != FABRIC:
        raise Stop(404, "This switch fabric does not exist any more.")
    words = _save(c, x, body)
    c.audit("Switch fabric changed", x.name, "; ".join(words) or "nothing changed")
    return c.done(id=x.id)
