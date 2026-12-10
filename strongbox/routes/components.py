"""The dependency map: components, their addresses, and what each one needs. Everyone looks, admins change."""

import ipaddress

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, or_, select

from .. import config, net
from ..core import Ctx, Stop, admin
from ..tables import Dependency, Element, Subnet, new_id

router = APIRouter(prefix="/api")


class Link(BaseModel):
    id: str = Field(max_length=32)
    k: str = Field(pattern="^(stop|limit)$")  # without it: stops, or works with limits


class ComponentIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    kind: str = Field("", max_length=40)
    desc: str = Field("", max_length=300)
    env: str = Field("", max_length=40)
    fqdns: list[str] = Field(default_factory=list, max_length=60)
    ips: list[str] = Field(default_factory=list, max_length=60)
    restricted: bool = False
    all: str = Field("", pattern="^(|stop|limit)$")  # every other component needs it
    needs: list[Link] = Field(default_factory=list, max_length=500)
    used: list[Link] = Field(default_factory=list, max_length=500)


def _fill(c: Ctx, x: Element, body: ComponentIn) -> None:
    name = body.name.strip()
    if not name:
        raise Stop(400, "Give it a name.")
    if c.s.scalar(select(Element.id).where(func.lower(Element.name) == name.lower(), Element.id != x.id)):
        raise Stop(409, "Another component already has this name.")
    fqdns, ips = [], []
    for f in (f.strip().lower() for f in body.fqdns):
        if not net.is_fqdn(f):
            raise Stop(400, f"{f[:80]} is not a full name, such as web01.myhomelab.local.")
        fqdns.append(f)
    for i in (i.strip() for i in body.ips):
        if not net.is_ip(i):
            raise Stop(400, f"Not an IP address: {i[:60]}")
        ips.append(str(ipaddress.ip_address(i)))
    if body.restricted:
        for n in c.s.scalars(select(Subnet).where(Subnet.who != "all", Subnet.right == "manage")):
            if x.id in n.els:
                raise Stop(409, f"People manage the subnet {n.name}, which uses this component. Remove it from that subnet first.")
    x.name, x.kind, x.descr = name, body.kind.strip() or "Other", body.desc.strip()
    x.env = body.env if body.env in config.ENVIRONMENTS else ""
    x.fqdns, x.ips = list(dict.fromkeys(fqdns)), list(dict.fromkeys(ips))
    x.restricted, x.everything = body.restricted, body.all


def _link(c: Ctx, x: Element, body: ComponentIn) -> str:
    """Replace its links, in both directions. Returns them in words, for the Activity page."""
    names = dict(c.s.execute(select(Element.id, Element.name).where(Element.id != x.id)).all())
    needs = {n.id: n.k for n in body.needs if n.id in names}
    used = {n.id: n.k for n in body.used if n.id in names}
    c.s.execute(delete(Dependency).where(or_(Dependency.element_id == x.id, Dependency.needs_id == x.id)))
    c.s.add_all([Dependency(element_id=x.id, needs_id=i, kind=k) for i, k in needs.items()])
    c.s.add_all([Dependency(element_id=i, needs_id=x.id, kind=k) for i, k in used.items()])
    say = lambda links: ", ".join(sorted(names[i] + (" (limits)" if k == "limit" else "") for i, k in links.items())) or "nothing"  # noqa: E731
    return f"{x.kind}. Addresses: {', '.join(x.fqdns + x.ips) or 'none'}. Needs: {say(needs)}. Used by: {say(used)}"


@router.post("/components")
def add_component(body: ComponentIn, c: Ctx = Depends(admin)):
    x = Element(id=new_id())
    _fill(c, x, body)
    c.s.add(x)
    c.s.flush()
    c.audit("Component added", x.name, _link(c, x, body))
    return c.done(id=x.id)


def _component(c: Ctx, component_id: str) -> Element:
    x = c.s.get(Element, component_id)
    if x is None:
        raise Stop(404, "This component does not exist any more.")
    return x


@router.put("/components/{component_id}")
def change_component(component_id: str, body: ComponentIn, c: Ctx = Depends(admin)):
    x = _component(c, component_id)
    _fill(c, x, body)
    c.audit("Component changed", x.name, _link(c, x, body))
    return c.done(id=x.id)


@router.delete("/components/{component_id}")
def delete_component(component_id: str, c: Ctx = Depends(admin)):
    x = _component(c, component_id)
    for n in c.s.scalars(select(Subnet)):
        if any(r.get("el") == x.id for r in n.ranges):
            raise Stop(409, f"{n.name} has an IPAM range for it. Remove that range first, in Network.")
        if x.id in n.els:
            n.els = [e for e in n.els if e != x.id]
    c.audit("Component deleted", x.name, x.kind)
    c.s.delete(x)
    return c.done()
