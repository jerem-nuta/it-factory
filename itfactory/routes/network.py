"""Subnets and IP addresses."""

import re

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError

from ..answer import APIRouter
from .. import config, net, scanner
from . import names as name_lists
from ..core import Ctx, Stop, admin, client_ip, get_setting, put_setting, signed_in
from ..tables import Element, IpAddress, Server, Subnet, new_id, now

router = APIRouter(prefix="/api")
KINDS = ["VMware cluster", "AHV cluster", "Proxmox cluster", "Kubernetes", "Application", "Other"]


class Range(BaseModel):
    """Part of what the browser sends."""
    type: str = Field(pattern="^(reserved|dhcp|ipam)$")
    from_: str = Field(alias="from", max_length=15)
    to: str = Field(max_length=15)
    note: str = Field("", max_length=80)
    el: str = Field("", max_length=32)


class SubnetIn(BaseModel):
    """What the browser sends to POST /api/subnets and PUT /api/subnets/{subnet_id}."""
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
    cloud: str | None = Field(None, max_length=32)  # 2.4c: the company cloud account it is in (Clouds); None: unchanged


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
    if body.cloud is not None:  # 2.4c: a subnet can name the company cloud account it is in
        from ..tables import CloudAccount
        cloud = c.s.get(CloudAccount, body.cloud) if body.cloud else None
        if body.cloud and (cloud is None or cloud.owner):
            raise Stop(400, "The cloud account: one of the company's, in Administration, Clouds.")
        x.cloud = body.cloud
    if x.vlan and not (x.vlan.isdigit() and 1 <= int(x.vlan) <= 4094):
        raise Stop(400, "The VLAN must be from 1 to 4094.")
    admins = x.who == "group" and not x.groups  # 2.5a: created in IT operations for the admins only: it may stay so
    x.who, x.right = body.who, "take" if body.who == "all" else body.right
    x.groups = list(dict.fromkeys(body.groups)) if body.who == "group" else []
    x.person = body.user.strip().lower() if body.who == "user" else ""
    if body.who == "group" and not x.groups and not admins:
        raise Stop(400, "Add at least one group.")
    if body.who == "user" and not re.fullmatch(r"[^@\s|]+@[^@\s|]+", x.person):
        raise Stop(400, "Enter the person as login@directory, such as claire.martin@myhomelab.local.")


@router.post("/subnets")
def create_subnet(body: SubnetIn, c: Ctx = Depends(admin)):
    """Create subnet: POST /api/subnets. Admins only.

    Activity: "Subnet created".
    """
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
    """Change subnet: PUT /api/subnets/{subnet_id}. Anyone signed in.

    Activity: "Subnet changed".
    """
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
    """Delete subnet: DELETE /api/subnets/{subnet_id}. Admins only.

    Activity: "Subnet deleted".
    """
    x, _ = _subnet(c, subnet_id)
    c.audit("Subnet deleted", x.name, x.cidr)
    c.s.delete(x)
    return c.done()


class IpIn(BaseModel):
    """What the browser sends to PUT /api/subnets/{subnet_id}/ips."""
    ip: str = Field(max_length=15)
    fqdn: str = Field("", max_length=253)
    host: str = Field("", max_length=63)
    fn: str = Field(min_length=1, max_length=60)
    owner: str = Field("", max_length=320)
    was: bool = False  # the person saw this address as already taken, and is changing it
    net: bool = False  # 2.0b: a network address (a gateway, switch administration, BGP...): a name is optional


@router.put("/subnets/{subnet_id}/ips")
def take(subnet_id: str, body: IpIn, c: Ctx = Depends(signed_in)):
    """Take: PUT /api/subnets/{subnet_id}/ips. Anyone signed in.

    Activity: "Server renamed".
    """
    x, right = _subnet(c, subnet_id)
    if x.free:
        raise Stop(409, f"{x.name} is free: it waits to be given through Ask for a subnet. An admin marks it not free first.")
    if not net.is_v4(body.ip) or not x.lo <= net.num(body.ip) <= x.hi:
        raise Stop(400, f"This address is not in {x.cidr}.")
    fqdn, host = body.fqdn.strip().lower(), body.host.strip().lower()
    if fqdn and not net.is_fqdn(fqdn):
        raise Stop(400, "Enter the full name, such as web01.myhomelab.local.")
    host = host or fqdn.partition(".")[0]
    if (host or not body.net) and (not host or not net.is_name(host) or "." in host):
        raise Stop(400, "Enter a hostname, with letters, digits and hyphens only." if host or body.net else
                   "Enter a hostname, or choose A network address for a gateway, switch administration or BGP.")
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
    old = row.fqdn or ""
    row.host, row.fqdn, row.fn = host, fqdn, body.fn.strip()
    # The server in Environments with this address and the old name follows the new name (only admins change servers)
    if c.is_admin and old and fqdn and old != fqdn:
        srv = c.s.scalars(select(Server).where(Server.f == old)).first()
        if srv and body.ip in re.split(r"[\s,;]+", srv.ip) and c.s.scalars(select(Server).where(Server.f == fqdn)).first() is None:
            srv.f = fqdn
            c.audit("Server renamed", fqdn, f"was {old}, renamed with its address {body.ip}")
    try:
        c.s.flush()
    except IntegrityError:
        raise Stop(409, f"Someone took {body.ip} just before you.") from None
    c.audit(action, body.ip, f"{fqdn or host or 'no name'}, {row.fn}, for {row.owner}")
    return c.done()


@router.delete("/subnets/{subnet_id}/ips/{ip}")
def release(subnet_id: str, ip: str, c: Ctx = Depends(signed_in)):
    """Release: DELETE /api/subnets/{subnet_id}/ips/{ip}. Anyone signed in.

    Activity: "IP address released".
    """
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
    """What the browser sends to POST /api/elements."""
    name: str = Field(min_length=1, max_length=80)
    kind: str = Field(max_length=40)


def _kind(c: Ctx, kind: str) -> str:
    """A type from Administration, Component types (the cluster types can be renamed there), else Other."""
    return kind if kind in KINDS or kind in name_lists.every(c.s, "type") else "Other"


@router.post("/elements")
def add_element(body: ElementIn, c: Ctx = Depends(admin)):
    """A cluster or an application that uses subnets. It is also a component of the dependency map."""
    name = body.name.strip()
    if not name:
        raise Stop(400, "Give it a name.")
    for e in c.s.scalars(select(Element)):
        if e.name.lower() == name.lower():
            return c.done(id=e.id)
    e = Element(id=new_id(), name=name, kind=_kind(c, body.kind))
    c.s.add(e)
    c.audit("Component added", name, e.kind)
    return c.done(id=e.id)


# ---------- import subnets from a CSV file. The browser reads the file and shows each line; here every line is checked again.

IMPORT_MAX = 500


class ImportLine(BaseModel):
    """Part of what the browser sends."""
    line: int = Field(ge=1)
    name: str = Field("", max_length=400)
    cidr: str = Field("", max_length=100)
    gw: str = Field("", max_length=100)
    vlan: str = Field("", max_length=100)
    envs: list[str] = Field(default_factory=list, max_length=20)
    els: list[str] = Field(default_factory=list, max_length=50)


class ImportIn(BaseModel):
    """What the browser sends to POST /api/subnets/import."""
    lines: list[ImportLine] = Field(min_length=1, max_length=IMPORT_MAX)
    exist: str = Field("skip", pattern="^(skip|upd)$")
    kind: str = Field("Other", max_length=40)
    scan: bool = False
    expect: list[int] = Field(default_factory=list, max_length=IMPORT_MAX)  # the lines the page said it would import


def check_lines(lines: list[ImportLine], subnets: list[Subnet]) -> list[dict]:
    """The same rules as the page, in the same order. Each line gets err, or the Subnet with the same CIDR, or nothing when it is new."""
    by_cidr, earlier, out = {}, [], []
    for x in subnets:
        by_cidr.setdefault(x.cidr, []).append(x)
    for r in lines:
        name, gw, vlan = r.name.strip()[:40], r.gw.strip(), r.vlan.strip()
        envs = list(dict.fromkeys(next((k for k in config.ENVIRONMENTS if k.lower() == e.strip().lower()), e.strip()) for e in r.envs if e.strip()))
        els = list(dict.fromkeys(e.strip() for e in r.els if e.strip()))
        err, n, same = "", None, None
        if not name:
            err = "The name is empty."
        elif not r.cidr.strip():
            err = "The cidr is empty."
        else:
            try:
                n = net.cidr(r.cidr)
            except net.Refused as e:
                err = "Not a CIDR from /16 to /30." if "Enter" in str(e) else str(e)
        if not err:
            lo, hi = int(n.network_address), int(n.broadcast_address)
            if gw and (not net.is_v4(gw) or not lo < net.num(gw) < hi):
                err = "The gateway is not an address inside the subnet."
            elif vlan and not (vlan.isdigit() and 1 <= int(vlan) <= 4094):
                err = "The VLAN must be from 1 to 4094."
            elif bad := next((e for e in envs if e not in config.ENVIRONMENTS), None):
                err = f"Unknown environment {bad}. Use {', '.join(config.ENVIRONMENTS[:-1])} or {config.ENVIRONMENTS[-1]}."
            elif long := next((e for e in els if len(e) > 80), None):
                err = f"The cluster name {long[:20]}… is longer than 80 characters."
        if not err:
            same = by_cidr.get(str(n), [None])[0]
            lap = None if same else next((x for x in subnets if x.lo <= hi and x.hi >= lo), None)
            twice = next((t for t in earlier if t[0] <= hi and t[1] >= lo), None)
            if len(by_cidr.get(str(n), [])) > 1:
                err = f"{len(by_cidr[str(n)])} subnets in IT Factory have this CIDR. Change them by hand."
            elif lap:
                err = f"Overlaps {lap.name}, {lap.cidr}. Add it by hand if the two networks are separate."
            elif twice:
                err = f"Overlaps line {twice[2]} of the file."
            else:
                earlier.append((lo, hi, r.line))
        out.append({"line": r.line, "name": name, "net": n, "gw": gw, "vlan": vlan, "envs": envs, "els": els, "err": err, "same": None if err else same})
    return out


@router.post("/subnets/import")
def import_subnets(body: ImportIn, c: Ctx = Depends(admin)):
    """Import subnets: POST /api/subnets/import. Admins only.

    Activity: "Subnet created", "Subnet changed", "Component added".
    """
    c.s.execute(text("SELECT pg_advisory_xact_lock(7340301)"))  # one import at a time
    checked = check_lines(body.lines, list(c.s.scalars(select(Subnet))))
    go = [r for r in checked if not r["err"] and (r["same"] is None or body.exist == "upd")]
    if sorted(r["line"] for r in go) != sorted(body.expect):
        raise Stop(409, "Something changed in IT Factory since you chose the file. Choose it again to see the lines as they are now.")
    if not go:
        raise Stop(400, "Nothing to import.")
    kind = _kind(c, body.kind)
    known = {e.name.lower(): e for e in c.s.scalars(select(Element))}

    def element(name: str) -> str:
        e = known.get(name.lower())
        if e is None:
            e = known[name.lower()] = Element(id=new_id(), name=name, kind=kind)
            c.s.add(e)
            c.audit("Component added", name, f"{kind}, from a CSV import")
        return e.id

    added, updated = [], 0
    for r in go:
        n, els = r["net"], [element(e) for e in r["els"]]
        x = r["same"]
        if x is None:
            x = Subnet(id=new_id(), cidr=str(n), lo=int(n.network_address), hi=int(n.broadcast_address), who="all", right="take", groups=[], person="", ranges=[])
            c.s.add(x)
            added.append(x)
        else:
            els += [g["el"] for g in x.ranges if g["type"] == "ipam" and g["el"] not in els]  # ranges stay, and so do the clusters of IPAM ranges
            updated += 1
        x.name, x.gw, x.vlan, x.envs, x.els = r["name"], r["gw"], r["vlan"], r["envs"], list(dict.fromkeys(els))
        c.audit("Subnet created" if r["same"] is None else "Subnet changed", x.name, f"{x.cidr}, from a CSV import, line {r['line']}")
    try:
        c.s.commit()
    except IntegrityError:
        raise Stop(409, "Someone added a component with the same name at the same time. Try again.") from None
    scans = 0
    if body.scan:
        ports = [p for f in families(c.s) for p in f["ports"]]
        scans = scanner.start_many([(x.id, x.cidr) for x in added if x.hi - x.lo + 1 <= scanner.MAX_ADDRESSES], True, ports, c.me, c.name, client_ip(c.request))
    return c.done(added=len(added), updated=updated, scans=scans)


# ---------- scans

class ScanIn(BaseModel):
    """What the browser sends to POST /api/subnets/{subnet_id}/scan."""
    ping: bool = True
    families: list[str] = Field(default_factory=list, max_length=20)


def families(s) -> list[dict]:
    """The port families a scan looks for (web, SSH, RDP...), as admins set them."""
    return get_setting(s, "scan", {"families": scanner.FAMILIES}).get("families") or scanner.FAMILIES


@router.post("/subnets/{subnet_id}/scan")
def scan_subnet(subnet_id: str, body: ScanIn, c: Ctx = Depends(signed_in)):
    """Scan subnet: POST /api/subnets/{subnet_id}/scan. Anyone signed in."""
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
    """Scan progress: GET /api/subnets/{subnet_id}/scan. Anyone signed in."""
    _subnet(c, subnet_id)
    return scanner.progress(c.s, subnet_id)


class Family(BaseModel):
    """Part of what the browser sends."""
    name: str = Field(min_length=1, max_length=30)
    ports: list[int] = Field(max_length=60)


class FamiliesIn(BaseModel):
    """What the browser sends to PUT /api/scan-families."""
    families: list[Family] = Field(min_length=1, max_length=12)


@router.put("/scan-families")
def save_families(body: FamiliesIn, c: Ctx = Depends(admin)):
    """Save families: PUT /api/scan-families. Admins only.

    Activity: "Scan ports changed".
    """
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


# ---------- scan every subnet now, and scans by themselves every few hours

@router.post("/scans")
def scan_all(c: Ctx = Depends(admin)):
    """Every subnet up to /22, one after another, with ping and every family of ports."""
    subs = [x for x in c.s.scalars(select(Subnet).order_by(Subnet.lo)) if x.hi - x.lo + 1 <= scanner.MAX_ADDRESSES]
    if not subs:
        raise Stop(400, "No subnet up to /22 to scan.")
    ports = [p for f in families(c.s) for p in f["ports"]]
    n = scanner.start_many([(x.id, x.cidr) for x in subs], True, ports, c.me, c.name, client_ip(c.request))
    c.audit("Scan of every subnet started", "", f"{n} subnet(s) queued")
    c.s.commit()
    return {"ids": [x.id for x in subs], "queued": n}


@router.get("/scans")
def scans_progress(c: Ctx = Depends(admin)):
    """Scans progress: GET /api/scans. Admins only."""
    ids = [x.id for x in c.s.scalars(select(Subnet))]
    return {"jobs": {i: p for i in ids if (p := scanner.progress(c.s, i))["total"]}}


class AutoIn(BaseModel):
    """What the browser sends to PUT /api/autoscan."""
    on: bool
    every: int = Field(ge=1, le=168)
    at: str = Field(pattern="^([01][0-9]|2[0-3])$")
    which: str = Field(pattern="^(all|some)$")
    ids: list[str] = Field(default_factory=list, max_length=500)
    report: bool = True


def autoscan_view(s) -> dict:
    """The automatic scan setting and its next run, for the Network page of admins."""
    cfg = {**scanner.AUTO, **get_setting(s, "autoscan")}
    return {k: cfg[k] for k in ("on", "every", "at", "which", "ids", "report", "last")} | {"next": scanner.next_slot(cfg, now()).isoformat() if cfg["on"] else ""}


@router.put("/autoscan")
def save_autoscan(body: AutoIn, c: Ctx = Depends(admin)):
    """Save autoscan: PUT /api/autoscan. Admins only.

    Activity: "Automatic scans changed".
    """
    known = set(c.s.scalars(select(Subnet.id)))
    ids = [i for i in dict.fromkeys(body.ids) if i in known]
    if body.on and body.which == "some" and not ids:
        raise Stop(400, "Tick at least one subnet.")
    old = {**scanner.AUTO, **get_setting(c.s, "autoscan")}
    put_setting(c.s, "autoscan", {"on": body.on, "every": body.every, "at": body.at, "which": body.which, "ids": ids, "report": body.report,
                                   "since": now().isoformat() if body.on and not old["on"] else old["since"], "last": old["last"]})
    c.audit("Automatic scans changed", "", f"every {body.every} h from {body.at}:00, {'all subnets up to /22' if body.which == 'all' else f'{len(ids)} subnet(s)'}"
            + (", changes reported" if body.report else "") if body.on else "turned off")
    return c.done()
