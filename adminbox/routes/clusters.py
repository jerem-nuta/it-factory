"""New cluster (1.1): a cluster, its nodes and their controllers (such as the CVMs of Nutanix), created in one go.

The page does the same checks as it goes; they are done again here, on what the database holds now, and nothing is
created unless everything is right. Each address says what it is for. Addresses in a subnet are taken there, a load
balancer pool becomes an IPAM range of the cluster, and the cluster can be added in Environments with its parts.
"""

import ipaddress

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from .. import config, net
from ..core import Ctx, Stop, admin, put_setting
from ..tables import Dependency, Element, IpAddress, Server, Subnet, new_id
from . import names as name_lists
from .components import MODES, VswitchIn, WayIn, ways

router = APIRouter(prefix="/api")
MAX_POOL = 1024


class RoleIp(BaseModel):
    role: str = Field("", max_length=60)
    ip: str = Field("", max_length=45)


class MemberIn(BaseModel):
    """A node (or host, control-plane node, worker) or a controller that runs on one (a CVM)."""
    name: str = Field(min_length=1, max_length=63)
    kind: str = Field(min_length=1, max_length=40)
    ips: list[RoleIp] = Field(default_factory=list, max_length=12)
    net: list[VswitchIn] = Field(default_factory=list, max_length=8)  # a node: its virtual switches, bridges or bonds, ports already counted for this node
    on: int = -1  # a controller: the node it runs on, by its place in the list
    access: list[WayIn] = Field(default_factory=list, max_length=12)


class PoolIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    from_: str = Field("", alias="from", max_length=15)
    to: str = Field("", max_length=15)


class NetIn(BaseModel):
    role: str = Field("", max_length=40)
    cidr: str = Field("", max_length=18)


class ClusterIn(BaseModel):
    platform: str = Field("", max_length=20)
    name: str = Field(min_length=1, max_length=63)
    kind: str = Field(min_length=1, max_length=40)
    domain: str = Field("", max_length=200)
    env: str = Field("", max_length=40)
    desc: str = Field("", max_length=300)
    ips: list[RoleIp] = Field(default_factory=list, max_length=12)
    nodes: list[MemberIn] = Field(min_length=1, max_length=64)
    ctls: list[MemberIn] = Field(default_factory=list, max_length=64)
    cp: int = Field(0, ge=0, le=64)  # Kubernetes: the first cp nodes are the control plane, the others are workers
    need: int = Field(1, ge=1, le=64)  # of the control plane, the controllers, or the nodes
    wneed: int = Field(1, ge=1, le=64)  # of the workers
    deps: list[str] = Field(default_factory=list, max_length=50)  # what the cluster needs
    access: list[WayIn] = Field(default_factory=list, max_length=12)  # ways into the cluster, such as Prism on its VIP
    runs_on: str = Field("", max_length=32)  # Kubernetes: the cluster its nodes run on
    pool: PoolIn | None = None
    nets: list[NetIn] = Field(default_factory=list, max_length=4)
    meta: dict[str, str] = Field(default_factory=dict, max_length=4)
    take: bool = True  # take the addresses in their subnets
    servers: list[str] = Field(default_factory=list, max_length=200)  # names to add in Environments: the cluster and some of its parts
    cats: list[str] = Field(default_factory=list, max_length=10)
    # 1.5a: addresses taken in a subnet under another name, that the admin chose to take over for this cluster
    takeover: list[str] = Field(default_factory=list, max_length=300)


def _v4(ip: str, what: str) -> str:
    if not net.is_v4(ip):
        raise Stop(400, f"{what}: {ip[:45]} is not an IPv4 address.")
    return ip


class Place:
    """The subnets, ranges, taken addresses, component addresses and switch ports as they are now."""

    def __init__(self, c: Ctx):
        self.subnets = list(c.s.scalars(select(Subnet).order_by(Subnet.lo)))
        self.taken = {(i.subnet_id, i.ip): i for i in c.s.scalars(select(IpAddress))}
        self.elements = list(c.s.scalars(select(Element)))
        self.names = {e.id: e.name for e in self.elements}
        self.on_component = {ip: e.name for e in self.elements for ip in e.ips}
        self.over: set[str] = set()  # addresses whose record under another name is taken over (1.5a)
        self.ports = {(n["sw"], n["port"]): f"{e.name} ({n['nic']})" for e in self.elements for v in e.net for n in v["nics"] if n["sw"] and n["port"]}

    def subnet_of(self, ip: str) -> Subnet | None:
        n = net.num(ip)
        return next((x for x in self.subnets if x.lo <= n <= x.hi), None)

    def range_name(self, r: dict, x: Subnet) -> str:
        if r["type"] == "dhcp":
            return f"the DHCP range of {x.name}"
        if r["type"] == "ipam":
            return f"the {(r.get('note') or 'address pool').lower()} of {self.names.get(r.get('el'), x.name)}"
        return f"a reserved range of {x.name}" + (f" ({r['note']})" if r.get("note") else "")

    def clash(self, ip: str, name: str = "") -> str:
        """Why this address cannot be given to a new component, or an empty text. An address taken for the same name
        (found by a subnet scan, or written in the subnet before) is simply taken over by the new component."""
        if ip in self.on_component:
            return f"already on {self.on_component[ip]}"
        x = self.subnet_of(ip)
        if not x:
            return ""
        n = net.num(ip)
        if n in (x.lo, x.hi):
            return ("the network" if n == x.lo else "the broadcast") + f" address of {x.name}"
        if ip == x.gw:
            return f"the gateway of {x.name}"
        if (x.id, ip) in self.taken:
            t = self.taken[(x.id, ip)]
            same = name.strip().lower() and name.strip().lower() in (t.host.lower(), t.fqdn.lower().partition(".")[0])
            return "" if same or ip in self.over else f"taken in {x.name} by {t.host or t.owner}"
        r = next((r for r in x.ranges if net.is_v4(r["from"]) and net.is_v4(r["to"]) and net.num(r["from"]) <= n <= net.num(r["to"])), None)
        return f"in {self.range_name(r, x)}" if r else ""


def _check(c: Ctx, body: ClusterIn, p: Place) -> dict:
    """Everything New cluster would create, checked. Stops at the first problem, in words."""
    domain = body.domain.strip().strip(".").lower()
    if domain and not net.is_fqdn("x." + domain):
        raise Stop(400, f"{domain[:80]} is not a domain, such as myhomelab.local.")
    fq = (lambda n: f"{n}.{domain}") if domain else (lambda n: n)  # noqa: E731
    k8s = body.cp > 0
    if k8s and (body.cp not in (1, 3, 5) or body.cp > len(body.nodes)):
        raise Stop(400, "Kubernetes needs 1, 3 or 5 control-plane nodes.")
    if body.ctls and len(body.ctls) != len(body.nodes):
        raise Stop(400, "Give one controller for each node.")
    # names: the cluster, its nodes and its controllers, all new
    every = [("The cluster", body.name)] + [(m.kind, m.name) for m in body.nodes + body.ctls]
    seen: set[str] = set()
    existing = {n.lower() for n in p.names.values()}
    for what, name in every:
        n = name.strip().lower()
        if not net.is_name(n) or "." in n:
            raise Stop(400, f"{what}: {name[:63]} is not a short name, such as ahv-dr-n1.")
        if n in seen:
            raise Stop(400, f"{n} is used twice.")
        if n in existing:
            raise Stop(409, f"A component is already called {n}.")
        seen.add(n)
    for what, kind in [("cluster", body.kind)] + [("node", m.kind) for m in body.nodes + body.ctls]:
        if not kind.strip():
            raise Stop(400, f"Give the type of each {what}.")
    # addresses: well formed, once, and free
    pool = None
    if body.pool and (body.pool.from_.strip() or body.pool.to.strip()):
        a, b = _v4(body.pool.from_.strip(), "Load balancer pool"), _v4(body.pool.to.strip(), "Load balancer pool")
        pool = (a, b, net.num(a), net.num(b))
    every_ip: list[tuple[str, str, str]] = [(body.name, r.role, r.ip.strip()) for r in body.ips if r.ip.strip()]
    for m in body.nodes + body.ctls:
        every_ip += [(m.name, r.role, r.ip.strip()) for r in m.ips if r.ip.strip()]
    count: dict[str, int] = {}
    for who, role, ip in every_ip:
        _v4(ip, f"{who}, {role or 'address'}")
        if not role.strip():
            raise Stop(400, f"{who}: say what {ip} is for.")
        count[ip] = count.get(ip, 0) + 1
    for who, role, ip in every_ip:
        if count[ip] > 1:
            raise Stop(400, f"{ip} is used twice.")
        why = p.clash(ip, who)
        if why:
            raise Stop(409, f"{who}, {role}: {ip} is {why}.")
        if pool and pool[2] <= net.num(ip) <= pool[3]:
            raise Stop(400, f"{who}, {role}: {ip} is in the load balancer pool of this cluster.")
    for m in body.nodes:
        if m.ips and not m.ips[0].ip.strip():
            raise Stop(400, f"{m.name}: its {m.ips[0].role or 'first'} address is needed.")
    for m in body.ctls:
        if m.ips and not m.ips[0].ip.strip():
            raise Stop(400, f"{m.name}: its {m.ips[0].role or 'first'} address is needed.")
    pool_subnet = None
    if pool:
        a, b, lo, hi = pool
        if lo > hi:
            raise Stop(400, "Load balancer pool: the first address is after the last one.")
        if hi - lo >= MAX_POOL:
            raise Stop(400, f"Load balancer pool: at most {MAX_POOL} addresses.")
        pool_subnet = p.subnet_of(a)
        if pool_subnet is not p.subnet_of(b):
            raise Stop(400, "Load balancer pool: both ends must be in the same subnet.")
        inside = next((ip for ip in p.on_component if net.is_v4(ip) and lo <= net.num(ip) <= hi), None)
        if inside:
            raise Stop(409, f"Load balancer pool: it contains {inside}, an address of {p.on_component[inside]}.")
        x = pool_subnet
        if x:
            if lo <= x.lo or hi >= x.hi:
                raise Stop(400, f"Load balancer pool: it contains the network or broadcast address of {x.name}.")
            if x.gw and lo <= net.num(x.gw) <= hi:
                raise Stop(400, f"Load balancer pool: it contains the gateway of {x.name}.")
            t = next((t for (sid, ip), t in p.taken.items() if sid == x.id and lo <= net.num(ip) <= hi), None)
            if t:
                raise Stop(409, f"Load balancer pool: it contains {t.ip}, taken by {t.host or t.owner}.")
            r = next((r for r in x.ranges if net.is_v4(r["from"]) and net.is_v4(r["to"]) and net.num(r["from"]) <= hi and lo <= net.num(r["to"])), None)
            if r:
                raise Stop(409, f"Load balancer pool: it overlaps {p.range_name(r, x)}.")
    # networks inside the cluster: they must not overlap the subnets, nor each other
    nets, spans = [], []
    for n in body.nets:
        try:
            cidr = ipaddress.IPv4Network(n.cidr.strip(), strict=False)
        except ValueError:
            raise Stop(400, f"{n.role or 'Network'}: {n.cidr[:18]} is not a network, such as 10.244.0.0/16.")
        if not 8 <= cidr.prefixlen <= 28:
            raise Stop(400, f"{n.role or 'Network'}: between /8 and /28.")
        lo, hi = int(cidr.network_address), int(cidr.broadcast_address)
        x = next((x for x in p.subnets if x.lo <= hi and lo <= x.hi), None)
        if x:
            raise Stop(409, f"{n.role or 'Network'}: it overlaps {x.name}, {x.cidr}.")
        if any(a <= hi and lo <= b for a, b in spans):
            raise Stop(400, f"{n.role or 'Network'}: it overlaps another network of this cluster.")
        spans.append((lo, hi))
        nets.append({"role": n.role.strip() or "Network", "cidr": str(cidr)})
    # what the cluster needs, where Kubernetes nodes run, and the switch ports of the nodes
    deps = [d for d in dict.fromkeys(body.deps) if d]
    for d in deps + ([body.runs_on] if body.runs_on else []):
        if d not in p.names:
            raise Stop(400, "A component it depends on does not exist any more.")
    used_ports: dict[tuple[str, str], str] = {}
    for m in body.nodes:
        if body.runs_on and m.net:
            raise Stop(400, "Nodes that run on a cluster have no network of their own here.")
        if len({v.name.strip() for v in m.net}) < len(m.net):
            raise Stop(400, f"{m.name}: two of its networks have the same name.")
        for v in m.net:
            if not v.name.strip():
                raise Stop(400, f"{m.name}: give each network a name.")
            if v.mode not in MODES:
                raise Stop(400, f"Unknown bond mode: {v.mode[:30]}")
            for k in v.nics:
                if not k.sw:  # a NIC not plugged into a known switch yet
                    continue
                if k.sw not in p.names:
                    raise Stop(400, f"{m.name}, {k.nic}: this switch does not exist any more.")
                key = (k.sw, k.port.strip())
                if not key[1]:
                    continue
                if key in p.ports:
                    raise Stop(409, f"{key[1]} on {p.names[k.sw]} is already used by {p.ports[key]}.")
                if key in used_ports:
                    raise Stop(400, f"{key[1]} on {p.names[k.sw]} is used twice: {used_ports[key]} and {m.name}.")
                used_ports[key] = f"{m.name} ({k.nic})"
    for m in body.ctls:
        if not 0 <= m.on < len(body.nodes):
            raise Stop(400, f"{m.name}: choose the node it runs on.")
    if body.env and body.env not in config.ENVIRONMENTS:
        raise Stop(400, f"Unknown environment: {body.env[:40]}")
    made = {body.name.strip().lower()} | {m.name.strip().lower() for m in body.nodes + body.ctls}
    servers = [n.strip().lower() for n in dict.fromkeys(body.servers)]
    if any(n not in made for n in servers):
        raise Stop(400, "Only the cluster and its parts can be added in Environments here.")
    every_way = [ways(body.access, body.name.strip())] + [ways(m.access, m.name.strip()) for m in body.nodes + body.ctls]
    return {"ways": every_way, "fq": fq, "pool": pool, "pool_subnet": pool_subnet, "nets": nets, "deps": deps, "servers": servers, "k8s": k8s}


@router.post("/clusters")
def new_cluster(body: ClusterIn, c: Ctx = Depends(admin)):
    p = Place(c)
    p.over = {ip.strip() for ip in body.takeover if net.is_v4(ip.strip())}
    before = {ip: (x.name, p.taken[(x.id, ip)].host or p.taken[(x.id, ip)].owner) for ip in p.over for x in [p.subnet_of(ip)] if x and (x.id, ip) in p.taken}
    ok = _check(c, body, p)
    fq, env = ok["fq"], body.env.strip()
    roles = lambda rows: {r.ip.strip(): " ".join(r.role.split()) for r in rows if r.ip.strip()}  # noqa: E731
    cl = Element(id=new_id(), name=body.name.strip().lower(), kind=" ".join(body.kind.split()), descr=body.desc.strip()[:300], env=env,
                 fqdns=[fq(body.name.strip().lower())] if "." in fq("x") else [], ips=[r.ip.strip() for r in body.ips if r.ip.strip()], roles=roles(body.ips),
                 nets=ok["nets"], meta={k: v[:40] for k, v in body.meta.items() if k in ("platform", "dist", "cni")} | ({"platform": body.platform[:20]} if body.platform else {}),
                 ranges=[{"role": "Load balancer pool", "from": ok["pool"][0], "to": ok["pool"][1]}] if ok["pool"] else [], groups=[], net=[],
                 access=ok["ways"][0])
    c.s.add(cl)
    nodes, ctls = [], []
    for m in body.nodes:
        x = Element(id=new_id(), name=m.name.strip().lower(), kind=" ".join(m.kind.split()), env=env, fqdns=[fq(m.name.strip().lower())] if "." in fq("x") else [],
                    ips=[r.ip.strip() for r in m.ips if r.ip.strip()], roles=roles(m.ips), part=cl.id, groups=[], ranges=[], nets=[], meta={},
                    descr=f"{m.kind.strip()} {len(nodes) + 1} of {cl.name}"[:300],
                    net=[{"name": v.name.strip(), "use": v.use.strip(), "bond": v.bond.strip(), "mode": v.mode, "stop": v.stop,
                          "nics": [{"nic": k.nic.strip(), "sw": k.sw, "port": k.port.strip()} for k in v.nics if k.sw]} for v in m.net],
                    access=ok["ways"][1 + len(nodes)])
        nodes.append(x)
    for m in body.ctls:
        host = nodes[m.on]
        ctls.append(Element(id=new_id(), name=m.name.strip().lower(), kind=" ".join(m.kind.split()), env=env, fqdns=[fq(m.name.strip().lower())] if "." in fq("x") else [],
                            ips=[r.ip.strip() for r in m.ips if r.ip.strip()], roles=roles(m.ips), part=cl.id, groups=[], ranges=[], nets=[], meta={}, net=[],
                            descr=f"Controller of {host.name}"[:300], access=ok["ways"][1 + len(body.nodes) + len(ctls)]))
    c.s.add_all(nodes + ctls)
    c.s.flush()
    # what needs what: each controller its node, each Kubernetes node the cluster it runs on, the cluster its members and its dependencies
    c.s.add_all([Dependency(element_id=x.id, needs_id=nodes[m.on].id, kind="stop") for x, m in zip(ctls, body.ctls)])
    if body.runs_on:
        c.s.add_all([Dependency(element_id=x.id, needs_id=body.runs_on, kind="stop") for x in nodes])
    c.s.add_all([Dependency(element_id=cl.id, needs_id=d, kind="stop") for d in ok["deps"]])
    members = ctls or (nodes[:body.cp] if ok["k8s"] else nodes)
    cl.groups = [{"ids": [x.id for x in members], "need": min(body.need, len(members)), "k": "stop"}]
    workers = nodes[body.cp:] if ok["k8s"] else []
    if workers:
        cl.groups.append({"ids": [x.id for x in workers], "need": min(body.wneed, len(workers)), "k": "stop"})
    # the addresses in their subnets, and the pool as an IPAM range of the cluster
    taken = 0
    if body.take:
        everyone = [(cl, body.ips)] + list(zip(nodes, [m.ips for m in body.nodes])) + list(zip(ctls, [m.ips for m in body.ctls]))
        for x, rows in everyone:
            for r in rows:
                ip = r.ip.strip()
                sub = ip and p.subnet_of(ip)
                if sub:
                    c.s.merge(IpAddress(subnet_id=sub.id, ip=ip, host=x.name[:63], fqdn=(x.fqdns or [""])[0], fn=f"{r.role.strip()}, {cl.name}"[:60], owner=c.me))
                    if cl.id not in sub.els:
                        sub.els = [*sub.els, cl.id]
                    taken += 1
        sub = ok["pool_subnet"]
        if sub:
            sub.ranges = [*sub.ranges, {"id": new_id(), "type": "ipam", "from": ok["pool"][0], "to": ok["pool"][1], "note": "Load balancer pool", "el": cl.id}]
            if cl.id not in sub.els:
                sub.els = [*sub.els, cl.id]
    # new types sorted under Clusters and Compute, unless an admin already sorted them
    lists = name_lists.lists(c.s, "type")
    known = set(lists["items"]) | set(lists["map"])
    new_kinds = {cl.kind: "Clusters"} | {x.kind: "Compute" for x in nodes + ctls}
    add = {k: m for k, m in new_kinds.items() if k not in known}
    if add:
        put_setting(c.s, "names.type", {**lists, "items": [*lists["items"], *add], "map": {**lists["map"], **{k: m for k, m in add.items() if m in lists["mains"]}}})
    # Environments: the cluster as one row, its parts listed under it there
    added = 0
    by_name = {x.name: x for x in [cl] + nodes + ctls}
    cats = list(dict.fromkeys(" ".join(k.split())[:40] for k in body.cats if k.strip()))
    for n in ok["servers"]:
        x = by_name[n]
        f = (x.fqdns or [x.name])[0]
        if not x.ips or c.s.scalar(select(Server.id).where(func.lower(Server.f) == f.lower())):
            continue
        c.s.add(Server(id=new_id(), f=f, ip=x.ips[0], env=env or config.ENVIRONMENTS[0], cats=cats))
        added += 1
    words = [f"{cl.kind}, {len(nodes)} {'nodes' if len(nodes) != 1 else 'node'}" + (f", {len(ctls)} controllers" if ctls else ""),
             "Addresses: " + (", ".join(f"{ip} {r}" for ip, r in cl.roles.items()) or "none"),
             f"Needs {cl.groups[0]['need']} of {len(members)}" + (f", {cl.groups[1]['need']} of {len(workers)} workers" if workers else "")]
    if ok["pool"]:
        words.append(f"Load balancer pool {ok['pool'][0]} to {ok['pool'][1]}")
    words += [f"{n['role']} {n['cidr']}" for n in ok["nets"]]
    words.append(f"{taken} addresses taken, {added} added in Environments")
    for ip, (sub, was) in sorted(before.items()):
        c.audit("Address taken over", f"{ip} in {sub}", f"was {was}, now part of {cl.name}")
    c.audit("Cluster created", cl.name, ". ".join(words) + ". Parts: " + ", ".join(x.name for x in nodes + ctls) + ".")
    return c.done(id=cl.id, taken=taken, servers=added)
