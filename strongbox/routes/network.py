"""Subnets and IP addresses."""

import re

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from .. import config, net, scanner
from ..core import Ctx, Stop, admin, client_ip, get_setting, put_setting, signed_in
from ..tables import Element, IpAddress, Subnet, new_id

router = APIRouter(prefix="/api")
KINDS = ["VMware cluster", "AHV cluster", "Proxmox cluster", "Kubernetes", "Application", "Other"]


class Range(BaseModel):
    type: str = Field(pattern="^(reserved|dhcp|ipam)$")
    from_: str = Field(alias="from", max_length=15)
    to: str = Field(max_length=15)
    note: str = Field("", max_length=80)
    el: str = Field("", max_length=32)


class SubnetIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    cidr: str = Field(max_length=18)
    gw: str = Field("", max_length=15)
    vlan: str = Field("", max_length=4)
    who: str = Field("all", pattern="^(all|group|user)$")
    groups: list[str] = Field(default_factory=list, max_length=50)
    user: str = Field("", max_length=320)
    right: str = Field("take", pattern="^(take|manage)$")
    envs: list[str] = Field(default_factory=list, max_length=10)
    els: list[str] = Field(default_factory=list, max_length=50)
    ranges: list[Range] = Field(default_factory=list, max_length=100)


def _usage(c: Ctx, x: Subnet, body: SubnetIn) -> None:
    """The part that the person who manages the subnet may change too."""
    secret = set(c.s.scalars(select(Element.id).where(Element.restricted)))
    known = set(c.s.scalars(select(Element.id))) - (set() if c.is_admin else secret)
    x.els = [e for e in dict.fromkeys(body.els) if e in known]
    if x.who != "all" and x.right == "manage" and secret.intersection(x.els):
        raise Stop(400, "The people who manage this subnet would see a component that is for admins only. Remove it from “Used on”.")
    x.envs = [e for e in config.ENVIRONMENTS if e in body.envs]
    ranges = [{"id": new_id(), "type": r.type, "from": r.from_.strip(), "to": r.to.strip(), "note": r.note.strip(), "el": r.el if r.type == "ipam" else ""} for r in body.ranges]
    net.check_ranges(net.cidr(x.cidr), ranges, x.els)
    x.ranges = ranges


def _define(c: Ctx, x: Subnet, body: SubnetIn) -> None:
    """The part that only admins may change."""
    n = net.cidr(body.cidr)
    x.name, x.cidr, x.lo, x.hi = body.name.strip(), str(n), int(n.network_address), int(n.broadcast_address)
    out = [ip for ip in c.s.scalars(select(IpAddress.ip).where(IpAddress.subnet_id == x.id)) if not x.lo <= net.num(ip) <= x.hi] if x.id else []
    if out:
        raise Stop(409, f"{len(out)} taken address{'es' if len(out) > 1 else ''} would be outside this subnet. Release {'them' if len(out) > 1 else 'it'} first.")
    x.gw = body.gw.strip()
    if x.gw and (not net.is_v4(x.gw) or not x.lo < net.num(x.gw) < x.hi):
        raise Stop(400, "The gateway must be an address inside the subnet.")
    x.vlan = body.vlan.strip()
    if x.vlan and not (x.vlan.isdigit() and 1 <= int(x.vlan) <= 4094):
        raise Stop(400, "The VLAN must be from 1 to 4094.")
    x.who, x.right = body.who, "take" if body.who == "all" else body.right
    x.groups = list(dict.fromkeys(body.groups)) if body.who == "group" else []
    x.person = body.user.strip().lower() if body.who == "user" else ""
    if body.who == "group" and not x.groups:
        raise Stop(400, "Add at least one group.")
    if body.who == "user" and not re.fullmatch(r"[^@\s|]+@[^@\s|]+", x.person):
        raise Stop(400, "Enter the person as login@directory, such as claire.martin@myhomelab.local.")


@router.post("/subnets")
def create_subnet(body: SubnetIn, c: Ctx = Depends(admin)):
    x = Subnet(id=new_id())
    _define(c, x, body)
    _usage(c, x, body)
    c.s.add(x)
    c.audit("Subnet created", x.name, x.cidr)
    return c.done(id=x.id)


def _subnet(c: Ctx, subnet_id: str) -> tuple[Subnet, str]:
    x = c.s.get(Subnet, subnet_id)
    right = net.right_on(x, c.me, c.role, c.groups) if x else None
    if right is None:
        raise Stop(404, "This subnet does not exist.")
    return x, right


@router.put("/subnets/{subnet_id}")
def change_subnet(subnet_id: str, body: SubnetIn, c: Ctx = Depends(signed_in)):
    x, right = _subnet(c, subnet_id)
    if right != "manage":
        raise Stop(403, "You may take addresses in this subnet, but not change it.")
    if c.is_admin:
        _define(c, x, body)
    _usage(c, x, body)
    c.audit("Subnet changed", x.name, x.cidr)
    return c.done()


@router.delete("/subnets/{subnet_id}")
def delete_subnet(subnet_id: str, c: Ctx = Depends(admin)):
    x, _ = _subnet(c, subnet_id)
    c.audit("Subnet deleted", x.name, x.cidr)
    c.s.delete(x)
    return c.done()


class IpIn(BaseModel):
    ip: str = Field(max_length=15)
    fqdn: str = Field("", max_length=253)
    host: str = Field("", max_length=63)
    fn: str = Field(min_length=1, max_length=60)
    owner: str = Field("", max_length=320)
    was: bool = False  # the person saw this address as already taken, and is changing it


@router.put("/subnets/{subnet_id}/ips")
def take(subnet_id: str, body: IpIn, c: Ctx = Depends(signed_in)):
    x, right = _subnet(c, subnet_id)
    if not net.is_v4(body.ip) or not x.lo <= net.num(body.ip) <= x.hi:
        raise Stop(400, f"This address is not in {x.cidr}.")
    fqdn, host = body.fqdn.strip().lower(), body.host.strip().lower()
    if fqdn and not net.is_fqdn(fqdn):
        raise Stop(400, "Enter the full name, such as web01.myhomelab.local.")
    host = host or fqdn.partition(".")[0]
    if not host or not net.is_name(host) or "." in host:
        raise Stop(400, "Enter a hostname, with letters, digits and hyphens only.")
    if not body.fn.strip():
        raise Stop(400, "Say what this address is for.")
    manage = right == "manage"
    row = c.s.get(IpAddress, (x.id, body.ip), with_for_update=True)
    if row is None:
        what = net.status(x, body.ip, {})
        if not (what == "free" or (manage and what in ("reserved", "gateway"))):
            raise Stop(409, {"system": "This address cannot be used.", "gateway": "This address is the gateway."}.get(what) or "This address cannot be taken.")
        row = IpAddress(subnet_id=x.id, ip=body.ip, owner=c.me)
        c.s.add(row)
        action = "IP address taken"
    else:
        if row.owner != c.me and not manage:
            raise Stop(409, f"Taken by {row.owner}. Only they or an admin can change it.")
        if not body.was:
            raise Stop(409, f"Someone took {body.ip} just before you.")
        action = "IP address changed"
    if c.is_admin and body.owner.strip():
        row.owner = body.owner.strip().lower()
    row.host, row.fqdn, row.fn = host, fqdn, body.fn.strip()
    try:
        c.s.flush()
    except IntegrityError:
        raise Stop(409, f"Someone took {body.ip} just before you.") from None
    c.audit(action, body.ip, f"{fqdn or host}, {row.fn}, for {row.owner}")
    return c.done()


@router.delete("/subnets/{subnet_id}/ips/{ip}")
def release(subnet_id: str, ip: str, c: Ctx = Depends(signed_in)):
    x, right = _subnet(c, subnet_id)
    row = c.s.get(IpAddress, (x.id, ip))
    if row is None:
        raise Stop(404, "This address is already free.")
    if row.owner != c.me and right != "manage":
        raise Stop(403, f"Taken by {row.owner}. Only they or an admin can change it.")
    c.audit("IP address released", ip, f"{row.fqdn or row.host}, was for {row.owner}")
    c.s.execute(delete(IpAddress).where(IpAddress.subnet_id == x.id, IpAddress.ip == ip))
    return c.done()


class ElementIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    kind: str = Field(max_length=40)


@router.post("/elements")
def add_element(body: ElementIn, c: Ctx = Depends(admin)):
    """A cluster or an application that uses subnets. It is also a component of the dependency map."""
    name = body.name.strip()
    if not name:
        raise Stop(400, "Give it a name.")
    for e in c.s.scalars(select(Element)):
        if e.name.lower() == name.lower():
            return c.done(id=e.id)
    e = Element(id=new_id(), name=name, kind=body.kind if body.kind in KINDS else "Other")
    c.s.add(e)
    c.audit("Component added", name, e.kind)
    return c.done(id=e.id)


# ---------- scans

class ScanIn(BaseModel):
    ping: bool = True
    families: list[str] = Field(default_factory=list, max_length=20)


def families(s) -> list[dict]:
    return get_setting(s, "scan", {"families": scanner.FAMILIES}).get("families") or scanner.FAMILIES


@router.post("/subnets/{subnet_id}/scan")
def scan_subnet(subnet_id: str, body: ScanIn, c: Ctx = Depends(signed_in)):
    x, right = _subnet(c, subnet_id)
    if right != "manage":
        raise Stop(403, "Only admins and the people who manage this subnet can scan it.")
    size = x.hi - x.lo + 1
    if size > scanner.MAX_ADDRESSES:
        raise Stop(400, f"This subnet has {size} addresses. Scans are limited to a /22, 1,024 addresses.")
    ports = [p for f in families(c.s) if f["name"] in body.families for p in f["ports"]]
    if not body.ping and not ports:
        raise Stop(400, "Choose at least one thing to look for.")
    if not scanner.start(x.id, x.cidr, body.ping, ports, c.me, c.name, client_ip(c.request)):
        raise Stop(409, "This subnet is already being scanned.")
    return {"ok": True}


@router.get("/subnets/{subnet_id}/scan")
def scan_progress(subnet_id: str, c: Ctx = Depends(signed_in)):
    _subnet(c, subnet_id)
    j = scanner.JOBS.get(subnet_id, {"running": False, "done": 0, "total": 0, "found": 0})
    return {k: j[k] for k in ("running", "done", "total", "found")}


class Family(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    ports: list[int] = Field(max_length=60)


class FamiliesIn(BaseModel):
    families: list[Family] = Field(min_length=1, max_length=12)


@router.put("/scan-families")
def save_families(body: FamiliesIn, c: Ctx = Depends(admin)):
    out = []
    for f in body.families:
        ports = sorted({p for p in f.ports if 1 <= p <= 65535})
        if f.name.strip() and ports:
            out.append({"name": f.name.strip(), "ports": ports})
    if not out:
        raise Stop(400, "Keep at least one family with one port.")
    put_setting(c.s, "scan", {"families": out})
    c.audit("Scan ports changed", "", "; ".join(f"{f['name']}: {', '.join(map(str, f['ports']))}" for f in out))
    return c.done()
