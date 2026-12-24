"""The dependency map: components, their addresses, and what each one needs. Everyone looks, admins change."""

import ipaddress
import re

from fastapi import Depends
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, func, or_, select

from ..answer import APIRouter
from .. import accfor, config, net, pace, prism, tags, tasks, web
from ..core import Ctx, Stop, admin, client_ip
from ..tables import Dependency, Element, Server, Setting, Subnet, Team, new_id

router = APIRouter(prefix="/api")


class Link(BaseModel):
    """Part of what the browser sends."""
    id: str = Field(max_length=32)
    k: str = Field(pattern="^(stop|limit)$")  # without it: stops, or works with limits


class GroupIn(BaseModel):
    """It needs at least `need` of these, such as 2 of the 3 CVMs of a cluster. With fewer left, it stops or works with limits."""
    ids: list[str] = Field(default_factory=list, max_length=200)
    need: int = Field(1, ge=1, le=200)
    k: str = Field("stop", pattern="^(stop|limit)$")


MODES = ("Active-backup", "LACP (802.3ad)", "Balance-SLB", "Balance-TCP", "No bond",
         "active-backup", "balance-slb", "balance-tcp with LACP")  # The last three are the AHV (OVS) names


class NicIn(BaseModel):
    """Part of what the browser sends."""
    nic: str = Field("", max_length=20)
    sw: str = Field("", max_length=32)  # the switch it is plugged into
    port: str = Field("", max_length=60)  # 60 from 2.0b: names such as Ethernet1/49/1 to vortirgen-1 eth2


class VswitchIn(BaseModel):
    """A vswitch works while one of its NICs reaches a working switch. stop: the component stops without it, else it works with limits."""
    name: str = Field("", max_length=30)
    use: str = Field("", max_length=60)
    bond: str = Field("", max_length=30)
    mode: str = "Active-backup"
    stop: bool = True
    nics: list[NicIn] = Field(default_factory=list, max_length=16)


WAY_KINDS = ("web", "ssh", "scp", "rdp", "vnc", "telnet", "other")  # scp from 1.6
BAD_SCHEMES = ("javascript", "data", "vbscript", "file", "blob", "about")


class WayIn(BaseModel):
    """How to access a component: a web page, SSH, SCP, RDP, VNC, Telnet, or any other link (spice://, a console...)."""
    kind: str = Field(pattern="^(web|ssh|scp|rdp|vnc|telnet|other)$")
    label: str = Field("", max_length=40)
    host: str = Field("", max_length=253)
    port: int | None = Field(None, ge=1, le=65535)
    extra: str = Field("", max_length=120)  # the path of a web page, the user of SSH or RDP

    @field_validator("port", mode="before")
    @classmethod
    def _no_port(cls, v):
        """An empty port is the usual one (2.0b): a form may send "" instead of nothing."""
        return None if v in ("", " ") else v
    url: str = Field("", max_length=300)
    user: str = Field("", max_length=120)  # Who signs in to a web page, such as admin for Prism


def ways(rows: list[WayIn], what: str) -> list[dict]:
    """How to access it, checked: a link that opens a program, never a script."""
    out = []
    for i, w in enumerate(rows, 1):
        label, extra, user = " ".join(w.label.split()), w.extra.strip(), w.user.strip() if w.kind == "web" else ""
        if any(ch in extra + label + user for ch in '"<>`\r\n\t'):
            raise Stop(400, f"{what}, access {i}: remove the quotes and angle brackets.")
        if w.kind == "other":
            url = w.url.strip()
            scheme = url.partition("://")[0].lower()
            if "://" not in url or not scheme or not scheme.replace("+", "").replace("-", "").replace(".", "").isalnum() or scheme in BAD_SCHEMES or any(ch in url for ch in '"<> `'):
                raise Stop(400, f"{what}, access {i}: give a link that starts with its kind, such as spice:// or https://.")
            out.append({"kind": "other", "label": label, "url": url})
            continue
        host = w.host.strip().lower().strip("[]")
        if not (net.is_ip(host) or net.is_fqdn(host) or (host.replace("-", "").isalnum() and len(host) <= 63)):
            raise Stop(400, f"{what}, access {i}: {host[:60] or 'the address'} is not a name or an address.")
        out.append({"kind": w.kind, "label": label, "host": host, "port": w.port, "extra": extra, **({"user": user} if user else {})})
    return out


class CardIn(BaseModel):
    """A network card of a virtual machine or an appliance (Prism Central, vCenter, a CVM...): the subnet it is in."""
    nic: str = Field(min_length=1, max_length=20)
    role: str = Field("", max_length=40)
    ip: str = Field("", max_length=45)
    subnet: str = Field("", max_length=32)
    vs: str = Field("", max_length=30)  # a CVM: the vswitch of its node (Network of the nodes)
    vmode: str = Field("", pattern="^(|access|trunk)$")  # A trunk card also carries other subnets
    tagged: list[str] = Field(default_factory=list, max_length=60)  # The other subnets of a trunk (ids)
    vlans: list[int] = Field(default_factory=list, max_length=60)  # VLANs of a trunk that are not in Network


class VerIn(BaseModel):
    """The version of a product a component runs (AOS, AHV, ESXi...)."""
    product: str = Field(min_length=1, max_length=40)
    version: str = Field(min_length=1, max_length=40)


class ComponentIn(BaseModel):
    """What the browser sends to POST /api/components and PUT /api/components/{component_id}."""
    name: str = Field(min_length=1, max_length=80)
    kind: str = Field("", max_length=40)
    desc: str = Field("", max_length=300)
    envRow: bool = False  # also list it in Environments (a server row the accounts of the vault can open), when it is not there yet
    env: str = Field("", max_length=40)
    fqdns: list[str] = Field(default_factory=list, max_length=60)
    ips: list[str] = Field(default_factory=list, max_length=60)
    restricted: bool = False
    all: str = Field("", pattern="^(|stop|limit)$")  # every other component needs it
    needs: list[Link] = Field(default_factory=list, max_length=500)
    used: list[Link] = Field(default_factory=list, max_length=500)
    part: str = Field("", max_length=32)  # the component it belongs to
    groups: list[GroupIn] = Field(default_factory=list, max_length=20)
    net: list[VswitchIn] = Field(default_factory=list, max_length=16)
    access: list[WayIn] = Field(default_factory=list, max_length=12)
    vnics: list[CardIn] | None = Field(None, max_length=16)  # None keeps the cards it has
    vers: list[VerIn] | None = Field(None, max_length=20)  # None keeps the versions it has
    # 2.1, the dependency map by levels: the region of a Prism Central; the Prism Central and the vCenter of a Nutanix cluster. None keeps them.
    region: str | None = Field(None, max_length=60)
    pc: str | None = Field(None, max_length=32)
    vc: str | None = Field(None, max_length=32)
    mgmt: str | None = Field(None, max_length=32)  # 2.5e: the Kubernetes cluster that manages this one
    team: str | None = Field(None, max_length=32)  # 2.5e: the team that owns it (it was in Places and links only); None keeps it


def _cards(c: Ctx, x: Element, cards: list[CardIn]) -> list[dict]:
    subs = {n.id: n for n in c.s.scalars(select(Subnet))}
    out, seen = [], set()
    for k in cards:
        nic, ip, sub = k.nic.strip(), k.ip.strip(), subs.get(k.subnet) if k.subnet else None
        if nic.lower() in seen:
            raise Stop(400, f"{x.name}: the network card {nic} is there twice.")
        seen.add(nic.lower())
        if k.subnet and not sub:
            raise Stop(400, f"{x.name} {nic}: this subnet no longer exists.")
        if ip and ip not in x.ips:
            raise Stop(400, f"{x.name} {nic}: {ip} is not one of its addresses.")
        if ip and sub and not (net.is_v4(ip) and sub.lo <= net.num(ip) <= sub.hi):
            raise Stop(400, f"{x.name} {nic}: {ip} is not in {sub.name} {sub.cidr}.")
        card = {"nic": nic, "role": k.role.strip(), "ip": ip, "subnet": k.subnet if sub else "", "vs": k.vs.strip()}
        if k.vmode == "trunk":
            tagged = []
            for t in dict.fromkeys(k.tagged):
                if t not in subs:
                    raise Stop(400, f"{x.name} {nic}: a subnet of the trunk no longer exists.")
                if t != card["subnet"]:
                    tagged.append(t)
            vlans = sorted(set(k.vlans))
            if any(not 1 <= v <= 4094 for v in vlans):
                raise Stop(400, f"{x.name} {nic}: a VLAN is a number from 1 to 4094.")
            if not tagged and not vlans:
                raise Stop(400, f"{x.name} {nic}: a trunk needs at least one other subnet or VLAN.")
            card.update({"vmode": "trunk", "tagged": tagged, "vlans": vlans})
        out.append(card)
    return out


VER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,39}$")


def _vers(x: Element, vers: list[VerIn]) -> list[dict]:
    out, seen = [], set()
    for v in vers:
        p, n = v.product.strip(), v.version.strip()
        if not p or not n:
            continue
        if p.lower() in seen:
            raise Stop(400, f"{x.name}: {p} is there twice.")
        if not VER_RE.match(n) or not VER_RE.match(p):
            raise Stop(400, f"{x.name}: {p[:40]} {n[:40]} is not a version, such as 7.0.1 or 10.0 (20348).")
        seen.add(p.lower())
        out.append({"product": p, "version": n})
    return out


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
    from .. import bypc

    bypc.typed(x, body.env if body.env in config.ENVIRONMENTS else "")  # 2.6c: an environment typed on a cluster stays
    x.env = body.env if body.env in config.ENVIRONMENTS else ""
    x.fqdns, x.ips = list(dict.fromkeys(fqdns)), list(dict.fromkeys(ips))
    x.roles = {ip: role for ip, role in (x.roles or {}).items() if ip in x.ips}  # what each address is for (New cluster): kept while the address stays
    x.restricted, x.everything = body.restricted, body.all
    if body.team is not None and body.team != (x.team or ""):
        if body.team and c.s.get(Team, body.team) is None:
            raise Stop(400, "This team does not exist any more. Open the page again.")
        x.team = body.team
    x.access = ways(body.access, name)
    if body.vnics is not None:
        cards = _cards(c, x, body.vnics)
        meta = {k: v for k, v in (x.meta or {}).items() if k != "vnics"}
        x.meta = {**meta, "vnics": cards} if cards else meta
    if body.vers is not None:
        vers = _vers(x, body.vers)
        before = {v["product"]: v["version"] for v in (x.meta or {}).get("vers") or []}
        now_ = {v["product"]: v["version"] for v in vers}
        meta = {k: v for k, v in (x.meta or {}).items() if k != "vers"}
        # A version typed by hand is no longer the one Prism gave: forget where it came from, and the update Prism offered for it.
        for k in ("vsrc", "upd", "vby"):
            if k in meta:
                meta[k] = {p: w for p, w in meta[k].items() if p in now_ and now_[p] == before.get(p)}
        x.meta = {**meta, "vers": vers} if vers else meta
    _levels(c, x, body)
    _parts(c, x, body)


def _levels(c: Ctx, x: Element, body: "ComponentIn") -> None:
    """2.1: where it sits on the map by levels. A region for a Prism Central; a Prism Central and a vCenter for a Nutanix cluster."""
    meta = dict(x.meta or {})
    if body.region is not None and x.kind == "Prism Central":
        meta["region"] = " ".join(body.region.split())
    for key, kind, word in (("pc", "Prism Central", "Prism Central"), ("vc", "vCenter", "vCenter")):
        v = getattr(body, key)
        if v is None or x.kind not in prism.NX_KINDS:
            continue
        o = c.s.get(Element, v) if v else None
        if v and (o is None or o.kind != kind):
            raise Stop(400, f"Choose a {word} among the components.")
        meta[key] = v
    if body.mgmt is not None and x.kind == "Kubernetes" and body.mgmt != (meta.get("mgmt") or ""):  # "" is kept: an admin said that nothing manages it
        o = c.s.get(Element, body.mgmt) if body.mgmt else None
        if body.mgmt and (o is None or o.kind != "Kubernetes" or o.id == x.id or (o.meta or {}).get("mgmt") == x.id):
            raise Stop(400, "Choose another Kubernetes cluster, one that this cluster does not manage.")
        meta["mgmt"] = body.mgmt
    meta = {k: v for k, v in meta.items() if v not in ("", None) or k not in ("region", "pc", "vc")}
    if meta != (x.meta or {}):
        x.meta = meta


def follow_switches(c: Ctx, cluster_id: str | None) -> list[str]:
    """A cluster depends on the switches that the NICs of its nodes use, and on no other switch.

    It stops without a switch when a vswitch of a node has all its NICs on it, and works with limits otherwise.
    Nothing changes while no node of the cluster has a NIC on a switch. Returns what changed, in words.
    """
    cl = c.s.get(Element, cluster_id) if cluster_id else None
    if cl is None:
        return []
    c.s.flush()  # the networks just written must be read below
    nets = [v for x in c.s.scalars(select(Element).where(Element.part == cl.id)) for v in (x.net or [])]
    want: dict[str, str] = {}
    for v in nets:
        sws = {n["sw"] for n in v["nics"] if n.get("sw")}
        for sw in sws:
            if want.get(sw) != "stop":
                want[sw] = "stop" if len(sws) == 1 else "limit"
    if not want:
        return []
    kinds = {e.id: (e.kind, e.name) for e in c.s.scalars(select(Element).where(Element.kind.in_(("Switch", "Network"))))}
    want = {k: v for k, v in want.items() if k in kinds}
    have = {d.needs_id: d for d in c.s.scalars(select(Dependency).where(Dependency.element_id == cl.id))}
    words = []
    for sid, d in have.items():
        if sid not in want and kinds.get(sid, ("",))[0] == "Switch":
            c.s.delete(d)
            words.append(f"no longer depends on {kinds[sid][1]}")
    for sid, k in want.items():
        d = have.get(sid)
        if d is None:
            c.s.add(Dependency(element_id=cl.id, needs_id=sid, kind=k))
        elif d.kind == k:
            continue
        else:
            d.kind = k
        words.append(f"depends on {kinds[sid][1]}" + (" (limits)" if k == "limit" else ""))
    return words


def used_ports(s, skip: set[str]) -> dict[tuple[str, str], str]:
    """(switch, port, lower case) -> "node (NIC)", for every component but those in skip."""
    out = {}
    for e in s.scalars(select(Element).where(Element.id.not_in(skip or {""}))):
        for v in e.net or []:
            for n in v["nics"]:
                if n.get("sw") and n.get("port"):
                    out[(n["sw"], n["port"].strip().lower())] = f"{e.name} ({n['nic']})"
    return out


def check_ports(s, nets: dict[str, list[dict]], names: dict[str, str]) -> None:
    """A switch port is used by one NIC only: not twice in what is saved, not by another component. Stops at the first problem."""
    taken, seen = used_ports(s, set(nets)), {}
    sw_names = dict(s.execute(select(Element.id, Element.name)).all())
    for cid, net_ in nets.items():
        for v in net_:
            for n in v["nics"]:
                if not n["sw"] or not n["port"]:
                    continue
                k = (n["sw"], n["port"].strip().lower())
                where = f"{n['port']} on {sw_names.get(n['sw'], 'a switch')}"
                if k in taken:
                    raise Stop(409, f"{names.get(cid, cid)} {n['nic']}: {where} is already used by {taken[k]}.")
                if k in seen:
                    raise Stop(409, f"{names.get(cid, cid)} {n['nic']}: {where} is also given to {seen[k]}.")
                seen[k] = f"{names.get(cid, cid)} ({n['nic']})"


def _parts(c: Ctx, x: Element, body: ComponentIn) -> None:
    """What it belongs to, the groups it needs some of, and its network. Only components that exist, never itself."""
    rows = {i: (n, p) for i, n, p in c.s.execute(select(Element.id, Element.name, Element.part).where(Element.id != x.id))}
    part = body.part.strip() or None
    if part and part not in rows:
        raise Stop(400, "The component it is part of does not exist any more.")
    if part and rows[part][1]:
        raise Stop(400, f"{rows[part][0]} is itself part of another component. Choose the one above it.")
    if part and any(p == x.id for _, p in rows.values()):
        raise Stop(400, "Other components are part of this one, so it cannot be part of another.")
    x.part = part
    groups = []
    for g in body.groups:
        ids = [i for i in dict.fromkeys(g.ids) if i in rows]
        if ids:
            groups.append({"ids": ids, "need": min(g.need, len(ids)), "k": g.k})
    x.groups = groups
    net = []
    for v in body.net:
        if v.mode not in MODES:
            raise Stop(400, f"Unknown bond mode: {v.mode[:30]}")
        nics = [{"nic": n.nic.strip(), "sw": n.sw, "port": n.port.strip()} for n in v.nics if n.sw in rows]
        net.append({"name": v.name.strip() or f"vs{len(net)}", "use": v.use.strip(), "bond": v.bond.strip(), "mode": v.mode, "stop": v.stop, "nics": nics})
    if len({v["name"] for v in net}) < len(net):
        raise Stop(400, "Two vswitches have the same name.")
    check_ports(c.s, {x.id: net}, {x.id: body.name.strip() or x.name or "This component"})
    x.net = net


def _words(c: Ctx, x: Element) -> str:
    """Part, groups and network in words, for the Activity page."""
    names = dict(c.s.execute(select(Element.id, Element.name)).all())
    out = []
    if x.part:
        out.append(f"Part of: {names.get(x.part, '?')}.")
    for g in x.groups:
        out.append(f"Needs {g['need']} of: {', '.join(names.get(i, '?') for i in g['ids'])}" + (" (limits)." if g["k"] == "limit" else "."))
    for v in x.net:
        legs = ", ".join(f"{n['nic'] or 'NIC'} to {names.get(n['sw'], '?')} {n['port']}".strip() for n in v["nics"]) or "no NIC"
        out.append(f"{v['name']}, {v['mode']}: {legs}.")
    if x.team and (team := c.s.get(Team, x.team)) is not None:
        out.append(f"Team: {team.name}.")
    vers = (x.meta or {}).get("vers") or []
    if vers:
        out.append("Versions: " + ", ".join(f"{v['product']} {v['version']}" for v in vers) + ".")
    return (" " + " ".join(out)) if out else ""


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


def env_row(c: Ctx, x: Element, body: ComponentIn) -> str:
    """List the component in Environments, as New cluster does for a cluster: its first FQDN (or name), its first address, its environment.

    Gives the words for Activity, or an empty text when it is already there or has nothing to list.
    """
    if not body.envRow:
        return ""
    f = (x.fqdns or [x.name])[0]
    if c.s.scalar(select(Server.id).where(func.lower(Server.f) == f.lower())):
        return ""
    env = x.env or config.ENVIRONMENTS[0]
    c.s.add(Server(id=new_id(), f=f, ip=(x.ips or [""])[0], env=env, cats=[]))
    return f" Listed in Environments as {f}, {env}."


@router.post("/components")
def add_component(body: ComponentIn, c: Ctx = Depends(admin)):
    """Add component: POST /api/components. Admins only.

    Activity: "Component added".
    """
    x = Element(id=new_id())
    _fill(c, x, body)
    c.s.add(x)
    c.s.flush()
    linked = _link(c, x, body)  # writes what it needs and what needs it
    sw = follow_switches(c, x.part)
    c.audit("Component added", x.name, linked + _words(c, x) + (" Its cluster: " + ", ".join(sw) + "." if sw else "") + env_row(c, x, body))
    return c.done(id=x.id)


def _component(c: Ctx, component_id: str) -> Element:
    x = c.s.get(Element, component_id)
    if x is None:
        raise Stop(404, "This component does not exist any more.")
    return x


@router.put("/components/{component_id}")
def change_component(component_id: str, body: ComponentIn, c: Ctx = Depends(admin)):
    """Change component: PUT /api/components/{component_id}. Admins only.

    Activity: "Component changed".
    """
    x = _component(c, component_id)
    before = accfor.words(x.kind, x.name)
    _fill(c, x, body)
    accfor.follow(c, before, x)  # 2.6h: the accounts that are for it
    # Its cluster follows the switches of its NICs; a cluster saved alone keeps those of its nodes
    linked = _link(c, x, body)  # writes what it needs and what needs it
    sw = follow_switches(c, x.part) + follow_switches(c, x.id)
    c.audit("Component changed", x.name, linked + _words(c, x) + (" Switches: " + ", ".join(sw) + "." if sw else "") + env_row(c, x, body))
    from .. import bypc

    if env := bypc.give_env(c.s, x):  # 2.6c: a Prism Central gives its environment to its clusters at once
        c.audit("Environment given", x.name, f"{x.env or 'none'} to {', '.join(env)}")
    return c.done(id=x.id)


@router.get("/components/views")
def component_views(c: Ctx = Depends(admin)):
    """2.5e: what the Management view and the Application view say of each component: GET /api/components/views. Admins."""
    from .. import views

    return views.look(c)


class AccessIn(BaseModel):
    """What the browser sends to PUT /api/components/{component_id}/access."""
    access: list[WayIn] = Field(default_factory=list, max_length=12)


class TagsIn(BaseModel):
    """What the browser sends to PUT /api/components/{component_id}/tags: every category of the component."""
    tags: list[str] = Field(default_factory=list, max_length=20)


@router.put("/components/{component_id}/tags")
def set_tags(component_id: str, body: TagsIn, c: Ctx = Depends(admin)):
    """2.5c, the categories of a component, its line in Environments with them. Admins only.

    Activity: "Categories changed".
    """
    from .vault import clean

    x = _component(c, component_id)
    new, old = clean(body.tags), tags.of(x)
    add, off = [t for t in new if t not in old], [t for t in old if t not in new]
    if add or off:
        tags.put(x, new)
        for row in tags.lines_of(c.s, x):
            row.cats = list(dict.fromkeys([*(t for t in row.cats or [] if t not in off), *add]))
        c.audit("Categories changed", x.name, "; ".join([f"added: {', '.join(add)}"] * bool(add) + [f"removed: {', '.join(off)}"] * bool(off)))
    return c.done()


@router.put("/components/{component_id}/access")
def change_access(component_id: str, body: AccessIn, c: Ctx = Depends(admin)):
    """Only how to access it, such as the ports that a scan found, from the component page."""
    x = _component(c, component_id)
    x.access = ways(body.access, x.name)
    c.audit("Component changed", x.name, "How to access it: " + (", ".join(w.get("label") or w["kind"] for w in x.access) or "none"))
    return c.done()


@router.delete("/components/{component_id}")
def delete_component(component_id: str, c: Ctx = Depends(admin)):
    """Delete component: DELETE /api/components/{component_id}. Admins only.

    Activity: "Component deleted".
    """
    x = _component(c, component_id)
    for n in c.s.scalars(select(Subnet)):
        if any(r.get("el") == x.id for r in n.ranges):
            raise Stop(409, f"{n.name} has an IPAM range for it. Remove that range first, in Network.")
        if x.id in n.els:
            n.els = [e for e in n.els if e != x.id]
    moved: set[str] = set()
    for o in c.s.scalars(select(Element).where(Element.id != x.id)):  # its parts, and its place in groups and networks, go too
        if o.part == x.id:
            o.part = None
        if any(x.id in g["ids"] for g in o.groups):
            o.groups = [{**g, "ids": ids, "need": min(g["need"], len(ids))} for g in o.groups if (ids := [i for i in g["ids"] if i != x.id])]
        if any(n["sw"] == x.id for v in o.net for n in v["nics"]):
            o.net = [{**v, "nics": [n for n in v["nics"] if n["sw"] != x.id]} for v in o.net]
            if o.part:
                moved.add(o.part)
    c.audit("Component deleted", x.name, x.kind)
    from .. import security  # 2.4a: its Flow rules too; the changes stay in Activity
    security.forget(c.s, x.id)
    from .. import adds, ndb, nsx, vcenter  # 2.4a: what a vCenter said goes with it; 2.5a: and what a source offered; 2.5e: an NDB, an NSX
    # 2.1: what Prism said of it goes with it (2.3c: and its plans)
    parts = (*prism.PC_PARTS, "files", "objects", "passwords")  # 2.7e: its file servers, its object stores, its system users
    for key in (prism.vms_key(x), prism.nets_key(x), prism.vpcs_key(x), vcenter.inv_key(x), adds.key(x), ndb.key(x), nsx.key(x), *(prism.pc_key(k, x) for k in parts)):
        if (row := c.s.get(Setting, key)) is not None:
            c.s.delete(row)
    c.s.delete(x)
    for cl in moved - {x.id}:  # A cluster whose nodes lost a NIC follows their switches again
        follow_switches(c, cl)
    return c.done()


# ---------- versions read from Prism, with a read-only account of the vault

class PrismIn(BaseModel):
    """What the browser sends to PUT /api/components/{component_id}/prism."""
    url: str = Field(min_length=8, max_length=300)
    acc: str = Field(max_length=32)
    env: str = Field(max_length=40)
    on: bool = True  # read again at each automatic scan
    at_once: int | None = Field(None, alias="atOnce")  # 2.6a: Calls at a time: 1, 2, 4, 6 or 8; not given: as it was
    add: bool = False  # 2.0b: also add the new clusters, nodes and CVMs; 2.5a: at each reading, with its subnets and VPCs (adds.py)


@router.put("/components/{component_id}/prism")
def set_prism(component_id: str, body: PrismIn, c: Ctx = Depends(admin)):
    """Choose how to read a Prism Central or a Prism Element, then read it at once so that the admin sees whether it works."""
    x = _component(c, component_id)
    if x.kind not in prism.KINDS:
        raise Stop(400, "Versions are read from a Prism Central or an AHV cluster (its Prism Element).")
    url = body.url.strip().rstrip("/")
    if not re.fullmatch(r"https://[A-Za-z0-9.\-\[\]:]+(:\d{1,5})?", url):
        raise Stop(400, "Give the address of Prism, such as https://prism.emeagso2026.local:9440")
    cfg = {"url": url, "acc": body.acc, "env": body.env, "on": body.on, "add": body.add, "nets": body.add}
    if body.at_once is not None:
        if body.at_once not in pace.CHOICES:
            raise Stop(400, "Calls at a time: 1, 2, 4, 6 or 8.")
        cfg["atOnce"] = body.at_once
    try:
        prism.credentials(c.s, cfg)
    except prism.Refused as e:
        raise Stop(400, str(e)) from None
    x.meta = {**(x.meta or {}), "prism": {**((x.meta or {}).get("prism") or {}), **cfg}}
    accfor.fill(c, body.acc, x)
    c.audit("Prism reading set", x.name, f"{url}, {'at each automatic scan' if body.on else 'by hand only'}" + (", adding what the readings find" if cfg["add"] else "")
            + (f", {body.at_once} call{'s' if body.at_once > 1 else ''} at a time" if body.at_once else ""))
    return _read_now(c, x)


def _read_now(c: Ctx, x) -> dict:
    """Read a Prism now, in the request, as a task: the Running tasks panel shows which part it reads."""
    tid = prism.reading(c.s, x, c.me, c.name, work=False)
    c.s.commit()
    work = tasks.Work(tid)
    try:
        lines = prism.read_with(work, prism.run_one, c.s, x, c.me, client_ip(c.request))
    except prism.Refused as e:
        c.s.commit()
        work.end("stopped" if work.stop else "failed", str(e))
        return c.done(ok=False, error=str(e))
    c.s.commit()
    work.end("done", "; ".join(lines)[:600] or "no change")
    return c.done(ok=True, lines=lines)


@router.post("/components/{component_id}/prism/read")
def read_prism(component_id: str, c: Ctx = Depends(admin)):
    """Read prism: POST /api/components/{component_id}/prism/read. Admins only."""
    x = _component(c, component_id)
    if not ((x.meta or {}).get("prism") or {}).get("url"):
        raise Stop(400, "Choose first how to read this Prism.")
    if tasks.live(c.s, "prism", x.id):
        raise Stop(409, f"{x.name} is being read now. Wait for the end: the Running tasks panel shows it.")
    return _read_now(c, x)


@router.post("/components/{component_id}/copies/remove")
def remove_copies(component_id: str, c: Ctx = Depends(admin)):
    """2.6b: remove the nodes and CVMs that a reading put under a Prism Central: POST /api/components/{component_id}/copies/remove. Admins only.

    In IT Factory only: nothing is written in Prism Central. Activity: "Copies of nodes removed".
    """
    from .clusters import drop_copies

    x = _component(c, component_id)
    if x.kind != "Prism Central":
        raise Stop(400, "Only a Prism Central can have copies of the nodes of its clusters.")
    tasks.alone(c.s)
    return c.done(removed=len(drop_copies(c, x)))


class PickIn(BaseModel):
    """What the browser sends to POST /api/components/{component_id}/prism/clusters/add: the clusters ticked."""
    keys: list[str] = Field(default_factory=list, max_length=100)


def _deep(c: Ctx, x: Element) -> dict:
    """Read this Prism with the network of the nodes, for Look for clusters (2.0b)."""
    cfg = (x.meta or {}).get("prism") or {}
    if not cfg.get("url"):
        raise Stop(400, "Choose first how to read this Prism.")
    try:
        login, password = prism.credentials(c.s, cfg)
        return prism.read(cfg["url"], login, password, web.published_cas(c.s), deep=True, at=prism.at_a_time(cfg), central=x.kind == "Prism Central")
    except (prism.Refused, web.Refused) as e:
        raise Stop(400, str(e)) from None


@router.post("/components/{component_id}/prism/clusters")
def prism_clusters(component_id: str, c: Ctx = Depends(admin)):
    """Look for clusters: the AHV clusters, nodes and CVMs Prism has, compared with Components. Nothing changes. Admins only.

    Each cluster: new, changes (in words), same, or the problem that would stop it, as Edit the whole cluster would say.
    """
    from .. import prism_import

    x = _component(c, component_id)
    got = _deep(c, x)
    out = prism_import.run(c, x, got)
    c.s.rollback()
    return {"clusters": out, "net": got.get("vswitches") is not None, "kind": got["kind"]}


@router.post("/components/{component_id}/prism/clusters/add")
def prism_add(component_id: str, body: PickIn, c: Ctx = Depends(admin)):
    """Add or update the clusters ticked, read again from Prism now. Admins only.

    Activity: "Cluster created" or "Cluster changed" for each, and "Clusters added from Prism".
    """
    from .. import prism_import

    x = _component(c, component_id)
    got = _deep(c, x)
    tasks.alone(c.s)  # 2.6a: after the readings that write now
    out = prism_import.run(c, x, got, pick=set(body.keys))
    done = [r for r in out if r["done"]]
    lines = []
    if done:
        c.audit("Clusters added from Prism", x.name, "; ".join(f"{r['as'] or r['name']} {'added' if r['state'] == 'new' else 'changed'}" for r in done))
        lines = prism.apply(c.s, x, got)  # 2.5a: their versions and their VMs at once, not at the next reading (Jerem, 18 December 14:55)
        c.audit("Versions read from Prism", x.name, "; ".join(lines) or "no change")
        for name, detail in c.s.info.pop("security", []):
            c.audit("Security rules changed", name, detail)
    return c.done(clusters=out, lines=lines)


@router.delete("/components/{component_id}/prism")
def forget_prism(component_id: str, c: Ctx = Depends(admin)):
    """Stop reading this Prism. The versions already read stay."""
    x = _component(c, component_id)
    x.meta = {k: v for k, v in (x.meta or {}).items() if k != "prism"}
    c.audit("Prism reading removed", x.name)
    return c.done()
