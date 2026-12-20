"""Administration, VPCs and overlay.

VPCs of Nutanix Flow Virtual Networking and Tier-1 gateways of VMware NSX, each an address space of its own; the external networks they reach the outside through; and the underlay
(TEP pool, MTU, top-of-rack pair, AS number, prefixes kept out of BGP). The subnets of Network are the physical network.

The server refuses what cannot work: a routed range announced twice, a routed range on top of the physical network,
a floating IP outside its network or used twice. The page also lists what only deserves a look (Checks).
"""

import ipaddress
import re

from fastapi import Depends
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, select

from ..answer import APIRouter
from ..core import Ctx, Stop, admin, get_setting, put_setting
from ..tables import Element, Setting, Subnet, Vpc, VpcExternal, new_id, now

router = APIRouter(prefix="/api")
PLATFORMS = {"nutanix": "VPC", "nsx": "Tier-1 gateway"}
NAME = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"
UNDERLAY = {"tep": "", "mtu": "", "hosts": "", "asn": "", "torA": "", "torB": "", "excl": ""}


def net(text: str, what: str) -> ipaddress.IPv4Network:
    """A range such as 10.100.20.0/24, from /16 to /30, written from its first address."""
    try:
        n = ipaddress.IPv4Network(text.strip(), strict=False)
    except ValueError:
        raise Stop(400, f"{what}: {text or 'nothing'} is not a range, such as 10.100.20.0/24.") from None
    if not 16 <= n.prefixlen <= 30:
        raise Stop(400, f"{what}: use a range from /16 to /30.")
    if str(n) != text.strip():
        raise Stop(400, f"{what}: write the start of the range, {n}.")
    return n


def addr(text: str, what: str) -> ipaddress.IPv4Address:
    """An IPv4 address from text, or a message that says which field is wrong."""
    try:
        return ipaddress.IPv4Address(text.strip())
    except ValueError:
        raise Stop(400, f"{what}: {text or 'nothing'} is not an IPv4 address.") from None


def asn(text: str, what: str) -> str:
    """A BGP AS number from text (1 to 4294967295), or a message that says which field is wrong."""
    text = (text or "").strip()
    if text and (not text.isdigit() or not 1 <= int(text) <= 4294967295):
        raise Stop(400, f"{what}: an AS number goes from 1 to 4294967295.")
    return text


# ---------- what the page gets

def everything(s) -> dict:
    """VPCs, external networks and the underlay, for the VPCs and overlay page."""
    ext = list(s.scalars(select(VpcExternal).order_by(func.lower(VpcExternal.name))))
    return {
        "externals": [{"id": x.id, "name": x.name, "cidr": x.cidr, "vlan": x.vlan, "nat": x.nat} for x in ext],
        "list": [{"id": v.id, "name": v.name, "plat": v.platform, "mode": v.mode, "ext": v.external, "t0": v.tier0,
                  "bgp": {"asn": "", "gws": [], "peers": [], **(v.bgp or {})}, "subnets": v.subnets or [], "fips": v.fips or []}
                 for v in s.scalars(select(Vpc).order_by(func.lower(Vpc.name)))],
        "under": {**UNDERLAY, **get_setting(s, "underlay", {})},
    }


# ---------- one VPC

class SubnetIn(BaseModel):
    """Part of what the browser sends."""
    name: str = Field(min_length=1, max_length=40)
    cidr: str = Field(max_length=18)
    gw: str = Field("", max_length=15)
    stretch: bool = False


class FipIn(BaseModel):
    """Part of what the browser sends."""
    ext: str = Field(max_length=15)
    int: str = Field(max_length=15)
    vm: str = Field("", max_length=60)


class GwIn(BaseModel):
    """Part of what the browser sends."""
    name: str = Field("", max_length=40)
    ip: str = Field(max_length=15)
    asn: str = Field("", max_length=10)


class BgpIn(BaseModel):
    """Part of what the browser sends."""
    asn: str = Field("", max_length=10)
    gws: list[GwIn] = Field(default_factory=list, max_length=8)
    peers: list[GwIn] = Field(default_factory=list, max_length=8)


class VpcIn(BaseModel):
    """What the browser sends to POST /api/vpcs and PUT /api/vpcs/{vpc_id}."""
    name: str = Field(min_length=1, max_length=63, pattern=NAME)
    plat: str = Field(pattern="^(nutanix|nsx)$")
    mode: str = Field(pattern="^(nat|nonat)$")
    ext: str = Field("", max_length=32)
    t0: str = Field("", max_length=63)
    subnets: list[SubnetIn] = Field(min_length=1, max_length=64)
    fips: list[FipIn] = Field(default_factory=list, max_length=200)
    bgp: BgpIn = Field(default_factory=BgpIn)


def physical(s) -> list[tuple[str, ipaddress.IPv4Network]]:
    """The physical network: the subnets of Network, the external networks and the TEP pool."""
    out = [(f"{x.name} {x.cidr}", ipaddress.IPv4Network(x.cidr, strict=False)) for x in s.scalars(select(Subnet))]
    out += [(f"{x.name} {x.cidr}", ipaddress.IPv4Network(x.cidr)) for x in s.scalars(select(VpcExternal))]
    tep = get_setting(s, "underlay", {}).get("tep", "")
    if tep:
        out.append((f"TEP pool {tep}", ipaddress.IPv4Network(tep)))
    return out


def check(s, b: VpcIn, vpc_id: str) -> dict:
    """The VPC as it will be stored, or the first reason it cannot work."""
    what = PLATFORMS[b.plat]
    others = [v for v in s.scalars(select(Vpc)) if v.id != vpc_id]
    if any(v.name.lower() == b.name.lower() for v in others):
        raise Stop(400, f"Another VPC is already called {b.name}.")
    x = s.get(VpcExternal, b.ext) if b.ext else None
    if b.ext and x is None:
        raise Stop(400, "This external network does not exist any more.")
    if x is not None and x.nat != (b.mode == "nat"):
        raise Stop(400, f"{x.name} is {'behind NAT' if x.nat else 'routed'}: choose an external network that matches the routing of this {what}.")
    xnet = ipaddress.IPv4Network(x.cidr) if x else None
    nets, subnets = [], []
    for i, n in enumerate(b.subnets, 1):
        label = f"Subnet {i}, {n.name.strip()}"
        c = net(n.cidr, label)
        if n.gw.strip() and addr(n.gw, label) not in c:
            raise Stop(400, f"{label}: the gateway {n.gw.strip()} is not in {c}.")
        for name, o in nets:
            if c.overlaps(o):
                raise Stop(400, f"{label}: {c} overlaps {name} of this {what}.")
        nets.append((n.name.strip(), c))
        subnets.append({"name": n.name.strip(), "cidr": str(c), "gw": n.gw.strip(), "stretch": n.stretch})
    if b.mode == "nonat":
        for v in others:
            if v.mode != "nonat":
                continue
            for o in v.subnets or []:
                for name, c in nets:
                    if c.overlaps(ipaddress.IPv4Network(o["cidr"])):
                        raise Stop(400, f"{name} {c} is also routed in {v.name} ({o['cidr']}): both would be announced through BGP. Change one range, or put one VPC behind NAT.")
        for label, p in physical(s):
            for name, c in nets:
                if c.overlaps(p):
                    raise Stop(400, f"{name} {c} overlaps {label} of the physical network, and this {what} is routed.")
    fips, used = [], {f["ext"]: v.name for v in others for f in (v.fips or [])}
    for i, f in enumerate(b.fips, 1):
        label = f"Floating IP {i}"
        if xnet is None:
            raise Stop(400, f"{label}: choose the external network first.")
        e, n = addr(f.ext, label), addr(f.int, label)
        if e not in xnet:
            raise Stop(400, f"{label}: {e} is not in {x.name} {x.cidr}.")
        if str(e) in used:
            raise Stop(400, f"{label}: {e} is already a floating IP of {used[str(e)]}.")
        if not any(n in c for _, c in nets):
            raise Stop(400, f"{label}: {n} is in none of the subnets of this {what}.")
        used[str(e)] = b.name
        fips.append({"ext": str(e), "int": str(n), "vm": f.vm.strip()})
    bgp = {"asn": asn(b.bgp.asn, "BGP"), "gws": [], "peers": []}
    if b.mode == "nonat":
        for key, rows, word in (("gws", b.bgp.gws, "Gateway" if b.plat == "nutanix" else "Uplink"), ("peers", b.bgp.peers, "Peer")):
            for i, g in enumerate(rows, 1):
                label = f"{word} {i}"
                ip = addr(g.ip, label)
                if xnet is None:
                    raise Stop(400, f"{label}: choose the external network first.")
                if ip not in xnet:
                    raise Stop(400, f"{label}: {ip} is not in {x.name} {x.cidr}.")
                row = {"name": g.name.strip(), "ip": str(ip)}
                if key == "peers":
                    row["asn"] = asn(g.asn, label)
                bgp[key].append(row)
    return {"name": b.name, "platform": b.plat, "mode": b.mode, "external": x.id if x else "", "tier0": b.t0.strip() if b.plat == "nsx" else "",
            "subnets": subnets, "fips": fips, "bgp": bgp}


def _summary(v: dict) -> str:
    return f"{PLATFORMS[v['platform']]}, {'No-NAT, BGP' if v['mode'] == 'nonat' else 'NAT'}, " + ", ".join(f"{n['name']} {n['cidr']}" for n in v["subnets"])


@router.post("/vpcs")
def add_vpc(body: VpcIn, c: Ctx = Depends(admin)):
    """Add vpc: POST /api/vpcs. Admins only."""
    v = check(c.s, body, "")
    c.s.add(Vpc(id=new_id(), changed=now(), **v))
    c.audit(f"{PLATFORMS[v['platform']]} added", v["name"], _summary(v))
    return c.done()


@router.put("/vpcs/{vpc_id}")
def change_vpc(vpc_id: str, body: VpcIn, c: Ctx = Depends(admin)):
    """Change vpc: PUT /api/vpcs/{vpc_id}. Admins only."""
    row = c.s.get(Vpc, vpc_id)
    if row is None:
        raise Stop(404, "This VPC does not exist any more.")
    v = check(c.s, body, vpc_id)
    for k, val in v.items():
        setattr(row, k, val)
    row.changed = now()
    c.audit(f"{PLATFORMS[v['platform']]} changed", v["name"], _summary(v))
    return c.done()


@router.delete("/vpcs/{vpc_id}")
def delete_vpc(vpc_id: str, c: Ctx = Depends(admin)):
    """Delete vpc: DELETE /api/vpcs/{vpc_id}. Admins only."""
    row = c.s.get(Vpc, vpc_id)
    if row is None:
        raise Stop(404, "This VPC does not exist any more.")
    c.audit(f"{PLATFORMS[row.platform]} deleted", row.name)
    c.s.delete(row)
    return c.done()


class ImportIn(BaseModel):
    """What the browser sends to POST /api/vpcs/import."""
    vpcs: list[VpcIn] = Field(min_length=1, max_length=200)


@router.post("/vpcs/import")
def import_vpcs(body: ImportIn, c: Ctx = Depends(admin)):
    """VPCs read from Prism Central or NSX. Those already here, by name, are kept as they are."""
    have = {n.lower() for n in c.s.scalars(select(Vpc.name))}
    added = []
    for b in body.vpcs:
        if b.name.lower() in have:
            continue
        try:
            v = check(c.s, b, "")
        except Stop as e:
            raise Stop(400, f"{b.name}: {e.message}") from None
        c.s.add(Vpc(id=new_id(), changed=now(), **v))
        c.s.flush()
        have.add(b.name.lower())
        added.append(b.name)
    if added:
        c.audit("VPCs imported", "", ", ".join(added)[:900])
    return c.done(added=added)


# ---------- 2.2: From Prism, the overlay subnets each Prism Central has

def prism_rows(s) -> dict:
    """The overlay subnets read from the Prism Centrals, and from the NSX Managers (2.5e), that IT Factory has not, and what adding each one does.

    A routed (No-NAT) subnet that overlaps the physical network or a routed subnet of another VPC is refused, as Add a VPC refuses
    it; one behind NAT that overlaps Network is allowed and said.
    """
    have = {v.name.lower(): v for v in s.scalars(select(Vpc))}
    fips = []
    phys = physical(s)
    routed = [(v.name, x["name"], ipaddress.IPv4Network(x["cidr"])) for v in have.values() if v.mode == "nonat" for x in v.subnets or []]
    rows, read = [], []
    for row in s.scalars(select(Setting).where(Setting.key.like("pcvpcs:%"))):
        val = row.value or {}
        if not val.get("at"):  # nothing read, or not read any more
            continue
        src = "NSX" if val.get("src") == "nsx" else "Prism"  # 2.5e: the Tier-1 gateways of an NSX Manager, kept the same way
        read.append({"pc": val.get("pc", ""), "at": val.get("at", ""), "src": src})
        for v in val.get("vpcs") or []:
            mine, plat = have.get(v["name"].lower()), v.get("plat", "nutanix")
            for f in v.get("fips") or []:  # 2.5a: its floating IPs, the new ones and those that go somewhere else now
                was = next((o for o in (mine.fips or [] if mine else []) if o["ext"] == f["ext"]), None)
                if was and was["int"] == f["int"]:
                    continue
                to = lambda o: o["int"] + (f" ({o['vm']})" if o.get("vm") else "")  # noqa: E731
                fips.append({"key": f"fip|{v['name']}|{f['ext']}|{f['int']}", "vpc": v["name"], **f, "pc": val.get("pc", ""), "old": bool(was),
                             "what": (f"Goes to {to(f)} in Prism, and to {to(was)} here." if was else f"Goes to {to(f)}.") + ("" if mine else f" With {v['name']}, once it is here.")})
            for x in v.get("subnets") or []:
                if mine and any(o["cidr"] == x["cidr"] for o in mine.subnets or []):
                    continue
                try:
                    n = ipaddress.IPv4Network(x["cidr"])
                except ValueError:
                    continue
                mode, bad, warn = (mine.mode if mine else v["mode"]), "", ""
                word = "No-NAT" if mode == "nonat" else "NAT"
                if not re.match(NAME, v["name"]):
                    bad = f"Its VPC name has characters a VPC name here does not take: rename it in {src} first."
                elif mine and mine.platform != plat:
                    bad = f"{mine.name} is a {PLATFORMS[mine.platform]} here, with another network under it: rename one of the two."
                elif not 16 <= n.prefixlen <= 30:
                    bad = f"A range from /16 to /30 only: {n} is not added."
                elif mode == "nonat":
                    o = next(((a, b) for a, b, c in routed if c.overlaps(n) and a.lower() != v["name"].lower()), None)
                    p = next((label for label, pn in phys if pn.overlaps(n)), None)
                    bad = (f"Overlaps {o[1]} in {o[0]}: two routed ranges cannot be the same. Not added." if o else
                           f"Overlaps {p} of the physical network: a No-NAT {PLATFORMS[plat]} announces it to the lab by BGP. Change it in {src} first." if p else "")
                else:
                    p = next((label for label, pn in phys if pn.overlaps(n)), None)
                    warn = f"Overlaps {p} in Network: allowed, the {PLATFORMS[plat]} is behind NAT." if p else ""
                what = (f"Adds to {mine.name} ({'No-NAT' if mine.mode == 'nonat' else 'NAT'})." if mine else
                        f"New {PLATFORMS[plat]} {v['name']}, {word}" + (f", on {v['ext']}" if v.get("ext") else "") + ", with this subnet.")
                more = {"plat": plat, "t0": v.get("t0", ""), "extCidr": v.get("extCidr", ""), "bgp": v.get("bgp") or {}}
                rows.append({"key": f"{v['name']}|{n}", "vpc": v["name"], "name": x["name"][:40], "cidr": str(n), "gw": x.get("gw", ""), "mode": mode, "ext": v.get("ext", ""),
                             "pc": val.get("pc", ""), "what": what, "warn": warn, "bad": bad, **more})
    return {"rows": rows, "fips": fips, "read": sorted(read, key=lambda r: r["pc"].lower()), "nsx": any(r["src"] == "NSX" for r in read)}


def add_fips(s, picked: list[dict]) -> tuple[list[str], list[str]]:
    """2.5a: add the floating IPs read from Prism to their VPCs, or change where one goes: (what was added, what was refused).

    Each one goes through the check of the page (in the external network, used once, to a subnet of its VPC), and stops only itself.
    """
    added, refused = [], []
    for r in picked:
        row = next((v for v in s.scalars(select(Vpc)) if v.name.lower() == r["vpc"].lower()), None)
        if row is None:
            refused.append(f"floating IP {r['ext']}: its VPC {r['vpc']} is not here yet.")
            continue
        try:
            b = VpcIn(name=row.name, plat=row.platform, mode=row.mode, ext=row.external, t0=row.tier0, subnets=[SubnetIn(**x) for x in row.subnets or []],
                      fips=[FipIn(**f) for f in row.fips or [] if f["ext"] != r["ext"]] + [FipIn(ext=r["ext"], int=r["int"], vm=r["vm"])], bgp=BgpIn(**(row.bgp or {})))
            v = check(s, b, row.id)
        except (Stop, ValidationError) as e:
            why = e.message if isinstance(e, Stop) else e.errors()[0]["msg"]
            refused.append(f"floating IP {r['ext']} of {r['vpc']}: " + re.sub(r"^Floating IP \d+: ", "", why))
            continue
        row.fips, row.changed = v["fips"], now()
        s.flush()
        added.append(f"{r['ext']} to {r['int']} in {row.name}")
    return added, refused


@router.get("/vpcs/prism")
def from_prism(c: Ctx = Depends(admin)):
    """From Prism: GET /api/vpcs/prism. Admins only. Nothing changes until the subnets ticked are added."""
    return prism_rows(c.s)


class PrismIn(BaseModel):
    """What the browser sends to POST /api/vpcs/prism/add."""
    keys: list[str] = Field(min_length=1, max_length=500)


def _bgp(read: dict, x: VpcExternal | None) -> BgpIn:
    """2.5e: the way out that NSX gives: the AS number of the Tier-0, its addresses and its neighbours on this external network."""
    at = ipaddress.IPv4Network(x.cidr) if x is not None else None
    here = {k: [GwIn(**g) for g in read.get(k) or [] if at is not None and ipaddress.IPv4Address(g["ip"]) in at][:8] for k in ("gws", "peers")}
    return BgpIn(asn=read.get("asn", ""), **here)


def add_rows(s, picked: list[dict], apart: bool = False) -> tuple[list[str], list[str]]:
    """Add overlay subnets read from Prism to their VPCs here: (what was added, what was refused).

    A VPC that is not here yet is made, with the external network of the same name when its routing matches. A refusal stops everything,
    as on the page; with apart (2.5a, a reading that adds what it finds), it stops that VPC only, and is given back in words.
    """
    by_vpc: dict[str, list[dict]] = {}
    for r in picked:
        by_vpc.setdefault(r["vpc"], []).append(r)
    exts = {x.name.lower(): x for x in s.scalars(select(VpcExternal))}
    added, refused = [], []
    for name, rs in by_vpc.items():
        row = next((v for v in s.scalars(select(Vpc)) if v.name.lower() == name.lower()), None)
        sp = s.begin_nested()
        try:
            more = [SubnetIn(name=r["name"], cidr=r["cidr"], gw=r["gw"]) for r in rs]
            if row is not None:
                b = VpcIn(name=row.name, plat=row.platform, mode=row.mode, ext=row.external, t0=row.tier0, subnets=[SubnetIn(**x) for x in row.subnets or []] + more,
                          fips=[FipIn(**f) for f in row.fips or []], bgp=BgpIn(**(row.bgp or {})))
                v = check(s, b, row.id)
                for k, val in v.items():
                    setattr(row, k, val)
                row.changed = now()
            else:
                r, nat = rs[0], rs[0]["mode"] == "nat"
                x = exts.get(r["ext"].lower()) or next((x for x in exts.values() if x.cidr == r["extCidr"]), None)  # 2.5e: or the same network under another name
                x = x if x is not None and x.nat == nat else None
                b = VpcIn(name=name, plat=r["plat"], mode=r["mode"], ext=x.id if x is not None else "", t0=r["t0"], subnets=more, bgp=_bgp(r["bgp"], x))
                s.add(Vpc(id=new_id(), changed=now(), **check(s, b, "")))
            s.flush()
        except (Stop, ValidationError) as e:
            why = e.message if isinstance(e, Stop) else e.errors()[0]["msg"]
            sp.rollback()
            if not apart:
                raise Stop(400, f"{name}: {why}") from None
            refused.append(f"{name}: {why}")
            continue
        sp.commit()
        added += [f"{r['name']} {r['cidr']} in {name}" for r in rs]
    return added, refused


@router.post("/vpcs/prism/add")
def add_from_prism(body: PrismIn, c: Ctx = Depends(admin)):
    """Add the overlay subnets ticked: POST /api/vpcs/prism/add. Admins only. Nothing is changed in Prism.

    Each goes to its VPC here, made when it is not here yet, with the external network of the same name when its routing matches.

    Activity: "Overlay subnets added from Prism", and "Floating IPs added from Prism" (2.5a).
    """
    got = prism_rows(c.s)
    rows, fips = {r["key"]: r for r in got["rows"]}, {r["key"]: r for r in got["fips"]}
    picked = [rows[k] for k in dict.fromkeys(body.keys) if k in rows and not rows[k]["bad"]]
    ips = [fips[k] for k in dict.fromkeys(body.keys) if k in fips]
    if not picked and not ips:
        raise Stop(409, "Nothing to add: the subnets ticked are refused, or already here.")
    added = add_rows(c.s, picked)[0] if picked else []
    if added:
        c.audit("Overlay subnets added from Prism", "", ", ".join(added)[:3000])
    put, refused = add_fips(c.s, ips)  # after the subnets: a VPC made just now takes its floating IPs
    if put:
        c.audit("Floating IPs added from Prism", "", ", ".join(put)[:3000])
    if not added and not put:
        raise Stop(400, refused[0][0].upper() + refused[0][1:])
    return c.done(added=added, fips=put, refused=refused)


# ---------- external networks

class ExternalIn(BaseModel):
    """What the browser sends to POST /api/vpc-externals and PUT /api/vpc-externals/{ext_id}."""
    name: str = Field(min_length=1, max_length=63, pattern=NAME)
    cidr: str = Field(max_length=18)
    vlan: str = Field("", max_length=4, pattern=r"^\d{0,4}$")
    nat: bool = True


def _external(c: Ctx, b: ExternalIn, ext_id: str) -> dict:
    n = net(b.cidr, b.name)
    if b.vlan and not 1 <= int(b.vlan) <= 4094:
        raise Stop(400, "A VLAN goes from 1 to 4094.")
    if any(x.id != ext_id and x.name.lower() == b.name.lower() for x in c.s.scalars(select(VpcExternal))):
        raise Stop(400, f"Another external network is already called {b.name}.")
    for x in c.s.scalars(select(VpcExternal)):
        if x.id != ext_id and n.overlaps(ipaddress.IPv4Network(x.cidr)):
            raise Stop(400, f"{n} overlaps the external network {x.name} {x.cidr}.")
    if ext_id:
        users = [v for v in c.s.scalars(select(Vpc).where(Vpc.external == ext_id))]
        for v in users:
            if (v.mode == "nat") != b.nat:
                raise Stop(400, f"{v.name} uses this network {'behind NAT' if v.mode == 'nat' else 'routed'}: change it first.")
            inside = [f["ext"] for f in v.fips or []] + [g["ip"] for k in ("gws", "peers") for g in (v.bgp or {}).get(k, [])]
            out = [ip for ip in inside if ipaddress.IPv4Address(ip) not in n]
            if out:
                raise Stop(400, f"{v.name} uses {out[0]}, which would be outside {n}.")
    return {"name": b.name, "cidr": str(n), "vlan": b.vlan, "nat": b.nat}


@router.post("/vpc-externals")
def add_external(body: ExternalIn, c: Ctx = Depends(admin)):
    """Add external: POST /api/vpc-externals. Admins only.

    Activity: "External network added".
    """
    x = _external(c, body, "")
    c.s.add(VpcExternal(id=new_id(), changed=now(), **x))
    c.audit("External network added", x["name"], f"{x['cidr']}, VLAN {x['vlan'] or 'none'}, {'NAT' if x['nat'] else 'No-NAT, BGP'}")
    return c.done()


@router.put("/vpc-externals/{ext_id}")
def change_external(ext_id: str, body: ExternalIn, c: Ctx = Depends(admin)):
    """Change external: PUT /api/vpc-externals/{ext_id}. Admins only.

    Activity: "External network changed".
    """
    row = c.s.get(VpcExternal, ext_id)
    if row is None:
        raise Stop(404, "This external network does not exist any more.")
    x = _external(c, body, ext_id)
    for k, val in x.items():
        setattr(row, k, val)
    row.changed = now()
    c.audit("External network changed", x["name"], f"{x['cidr']}, VLAN {x['vlan'] or 'none'}, {'NAT' if x['nat'] else 'No-NAT, BGP'}")
    return c.done()


@router.delete("/vpc-externals/{ext_id}")
def delete_external(ext_id: str, c: Ctx = Depends(admin)):
    """Delete external: DELETE /api/vpc-externals/{ext_id}. Admins only.

    Activity: "External network deleted".
    """
    row = c.s.get(VpcExternal, ext_id)
    if row is None:
        raise Stop(404, "This external network does not exist any more.")
    users = sorted(c.s.scalars(select(Vpc.name).where(Vpc.external == ext_id)), key=str.lower)
    if users:
        raise Stop(400, f"Used by {', '.join(users)}. Change {'it' if len(users) == 1 else 'them'} first.")
    c.audit("External network deleted", row.name, row.cidr)
    c.s.delete(row)
    return c.done()


# ---------- the underlay

class UnderIn(BaseModel):
    """What the browser sends to PUT /api/underlay."""
    tep: str = Field(max_length=18)
    mtu: str = Field("", max_length=5, pattern=r"^\d{0,5}$")
    hosts: str = Field("", max_length=4, pattern=r"^\d{0,4}$")
    asn: str = Field("", max_length=10)
    torA: str = Field("", max_length=32)
    torB: str = Field("", max_length=32)
    excl: str = Field("", max_length=1000)


@router.put("/underlay")
def save_underlay(body: UnderIn, c: Ctx = Depends(admin)):
    """Save underlay: PUT /api/underlay. Admins only.

    Activity: "Underlay changed".
    """
    tep = str(net(body.tep, "TEP pool"))
    if body.mtu and not 576 <= int(body.mtu) <= 9216:
        raise Stop(400, "The MTU goes from 576 to 9216.")
    for sw in (body.torA, body.torB):
        if sw and c.s.get(Element, sw) is None:
            raise Stop(400, "This switch is no longer on the map.")
    if body.torA and body.torA == body.torB:
        raise Stop(400, "Choose two different switches, or only one.")
    excl = [str(net(e, "Prefixes kept out of BGP")) for e in re.split(r"[\s,;]+", body.excl) if e]
    out = {"tep": tep, "mtu": body.mtu, "hosts": body.hosts, "asn": asn(body.asn, "AS number of the switches"), "torA": body.torA, "torB": body.torB, "excl": ", ".join(excl)}
    before = {**UNDERLAY, **get_setting(c.s, "underlay", {})}
    put_setting(c.s, "underlay", out)
    changed = [f"{k}: {before[k] or 'none'} to {out[k] or 'none'}" for k in out if before[k] != out[k]]
    if changed:
        c.audit("Underlay changed", "", "; ".join(changed)[:900])
    return c.done()


# ---------- 2.1: traffic flows, in Network, for everyone unless admins hide them

def flows_for_users(s) -> bool:
    """Whether users see VPC traffic in Network. On by default; admins always see it."""
    return bool(get_setting(s, "vpcflows", {"users": True}).get("users"))


def flows(s) -> dict:
    """What Network, VPC traffic draws: each VPC with its external network and BGP, read-only. No component a user may not see is named."""
    ext = {x.id: x for x in s.scalars(select(VpcExternal))}
    return {"users": flows_for_users(s), "list": [
        {"name": v.name, "plat": v.platform, "mode": v.mode,
         "ext": {"name": e.name, "cidr": e.cidr, "vlan": e.vlan, "nat": e.nat} if (e := ext.get(v.external)) else None,
         "subnets": [{"name": x.get("name", ""), "cidr": x.get("cidr", ""), "gw": x.get("gw", "")} for x in v.subnets or []],
         "fips": [{"ext": f.get("ext", ""), "int": f.get("int", ""), "vm": f.get("vm", "")} for f in v.fips or []][:20],
         "bgp": {"asn": (v.bgp or {}).get("asn", ""), "gws": [{"name": g.get("name", ""), "ip": g.get("ip", "")} for g in (v.bgp or {}).get("gws") or []],
                 "peers": [{"name": g.get("name", ""), "ip": g.get("ip", ""), "asn": g.get("asn", "")} for g in (v.bgp or {}).get("peers") or []]}}
        for v in s.scalars(select(Vpc).order_by(func.lower(Vpc.name)))],
        "tep": get_setting(s, "underlay", {}).get("tep", "")}


class FlowsIn(BaseModel):
    """What the browser sends to PUT /api/vpc-flows."""
    users: bool


@router.put("/vpc-flows")
def show_flows(body: FlowsIn, c: Ctx = Depends(admin)):
    """Show VPC traffic to users, or not: PUT /api/vpc-flows. Admins only.

    Activity: "VPC traffic shown to users" or "VPC traffic hidden from users".
    """
    put_setting(c.s, "vpcflows", {"users": body.users})
    c.audit("VPC traffic shown to users" if body.users else "VPC traffic hidden from users", "Network")
    return c.done()
