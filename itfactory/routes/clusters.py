"""New cluster (1.1): a cluster, its nodes and their controllers (such as the CVMs of Nutanix), created in one go.

The page does the same checks as it goes; they are done again here, on what the database holds now, and nothing is
created unless everything is right. Each address says what it is for. Addresses in a subnet are taken there, a load
balancer pool becomes an IPAM range of the cluster, and the cluster can be added in Environments with its parts.
"""

import ipaddress

from fastapi import Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from ..answer import APIRouter
from .. import config, net
from ..core import Ctx, Stop, admin, get_setting, put_setting
from ..tables import Dependency, Element, IpAddress, Server, Subnet, new_id
from . import names as name_lists
from .components import MODES, VswitchIn, WayIn, check_ports, follow_switches, ways

router = APIRouter(prefix="/api")
MAX_POOL = 1024


class RoleIp(BaseModel):
    """Part of what the browser sends."""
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
    id: str = Field("", max_length=32)  # 1.7, Edit the whole cluster: the part it was, empty for a new one


class PoolIn(BaseModel):
    """Part of what the browser sends."""
    model_config = ConfigDict(populate_by_name=True)
    from_: str = Field("", alias="from", max_length=15)
    to: str = Field("", max_length=15)


class NetIn(BaseModel):
    """Part of what the browser sends."""
    role: str = Field("", max_length=40)
    cidr: str = Field("", max_length=18)


class ClusterIn(BaseModel):
    """What the browser sends to POST /api/clusters and PUT /api/clusters/{cluster_id}."""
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
    # Addresses taken in a subnet under another name, that the admin chose to take over for this cluster
    takeover: list[str] = Field(default_factory=list, max_length=300)
    # Components this cluster replaces (made by hand, or a first try), and the name typed to confirm
    replace: list[str] = Field(default_factory=list, max_length=300)
    confirm: str = Field("", max_length=80)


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
        self.over: set[str] = set()  # addresses whose record under another name, or whose pool, is taken over
        self.own: set[str] = set()  # 2.5c, Edit the whole cluster: the addresses it has already, inside a pool or not
        self.gone: set[str] = set()  # names of the components being replaced: their records are taken over
        self.mine: set[str] = set()  # 1.7, Edit the whole cluster: its own ranges are not in its way
        self.ports = {(n["sw"], n["port"]): f"{e.name} ({n['nic']})" for e in self.elements for v in e.net for n in v["nics"] if n["sw"] and n["port"]}

    def subnet_of(self, ip: str) -> Subnet | None:
        """The subnet of Network that holds this address, if any."""
        n = net.num(ip)
        return next((x for x in self.subnets if x.lo <= n <= x.hi), None)

    def range_name(self, r: dict, x: Subnet) -> str:
        """How an IPAM range of a subnet is named in messages."""
        if r["type"] == "dhcp":
            return f"the DHCP range of {x.name}"
        if r["type"] == "ipam":
            note, who = r.get("note") or "address pool", self.names.get(r.get("el"), x.name)
            if note.startswith("IPAM pool of Prism"):  # 2.5c: "the ipam pool of prism on blanchefleur of blanchefleur" until 2.5a
                return f"the IPAM pool of Prism on {who}"
            return f"the {note.lower()} of {who}"
        return f"a reserved range of {x.name}" + (f" ({r['note']})" if r.get("note") else "")

    def clash(self, ip: str, name: str = "") -> str:
        """Why this address cannot be given to a new component, or an empty text.

        An address taken for the same name (found by a subnet scan, or written in the subnet before) is simply taken over by the new component.
        """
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
            same = (name.strip().lower() and name.strip().lower() in (t.host.lower(), t.fqdn.lower().partition(".")[0])) or t.host.lower() in self.gone
            return "" if same or ip in self.over else f"taken in {x.name} by {t.host or t.owner}"
        if ip in self.over or ip in self.own:  # 2.5c: a cluster that a reading found has its addresses, whatever pool holds them
            return ""
        r = self.inside(ip)
        return f"in {r}" if r else ""

    def inside(self, ip: str) -> str:
        """The range of its subnet that holds this address, as messages name it, or an empty text."""
        x = self.subnet_of(ip)
        n = net.num(ip)
        r = x and next((r for r in x.ranges if r.get("el") not in self.mine and net.is_v4(r["from"]) and net.is_v4(r["to"]) and net.num(r["from"]) <= n <= net.num(r["to"])), None)
        return self.range_name(r, x) if r else ""


# 2.5a: a cluster works without what manages it. Its VMs run, only its management is gone.
MANAGES = ("vCenter", "Prism Central", "Nutanix Central")


def _need(c: Ctx, d: str, old: dict[str, str] | None = None) -> str:
    """How much a cluster needs the component d: with limits what manages it, else as it was chosen before, else it stops without it."""
    e = c.s.get(Element, d)
    return "limit" if e is not None and e.kind in MANAGES else (old or {}).get(d, "stop")


def confirm_name(rep: list[Element]) -> str:
    """The name to type before replacing: the replaced component the others are part of (the old cluster), else the first by name."""
    tops = sorted((e for e in rep if any(o.part == e.id for o in rep)), key=lambda e: e.name) or sorted((e for e in rep if not e.part), key=lambda e: e.name) or sorted(rep, key=lambda e: e.name)
    return tops[0].name


def _replaced(c: Ctx, body: ClusterIn, p: Place) -> list[Element]:
    """The components to replace, checked; the Place then sees them as gone: their names, addresses and switch ports are free."""
    ids = list(dict.fromkeys(body.replace))
    if not ids:
        return []
    rep = list(c.s.scalars(select(Element).where(Element.id.in_(ids))))
    if len(rep) != len(ids):
        raise Stop(409, "A component to replace no longer exists. Open Make a cluster from this scan again.")
    if body.confirm.strip() != confirm_name(rep):
        raise Stop(400, f"Type {confirm_name(rep)} to confirm that its components are replaced.")
    gone = {e.id for e in rep}
    p.elements = [e for e in p.elements if e.id not in gone]
    p.names = {k: v for k, v in p.names.items() if k not in gone}
    p.on_component = {ip: e.name for e in p.elements for ip in e.ips}
    p.ports = {(n["sw"], n["port"]): f"{e.name} ({n['nic']})" for e in p.elements for v in e.net for n in v["nics"] if n["sw"] and n["port"]}
    p.gone = {e.name.lower() for e in rep}
    return rep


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
            r = next((r for r in x.ranges if r.get("el") not in p.mine and net.is_v4(r["from"]) and net.is_v4(r["to"]) and net.num(r["from"]) <= hi and lo <= net.num(r["to"])), None)
            if r:
                raise Stop(409, f"Load balancer pool: it overlaps {p.range_name(r, x)}.")
    # networks inside the cluster: they must not overlap the subnets, nor each other
    nets, spans = [], []
    for n in body.nets:
        try:
            cidr = ipaddress.IPv4Network(n.cidr.strip(), strict=False)
        except ValueError:
            raise Stop(400, f"{n.role or 'Network'}: {n.cidr[:18]} is not a network, such as 10.244.0.0/16.") from None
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
    """New cluster: POST /api/clusters. Admins only.

    Activity: "Cluster created", "Address taken over", "Components replaced".
    """
    cl, taken, added = create(c, body)
    return c.done(id=cl.id, taken=taken, servers=added)


def _new_kinds(c: Ctx, cl: Element, parts: list[Element]) -> None:
    """New types sorted under Clusters and Compute, unless an admin already sorted them.

    A Nutanix cluster on ESXi or Hyper-V (2.0d) also joins the folder of the Components tree that holds AHV cluster.
    """
    lists = name_lists.lists(c.s, "type")
    known = set(lists["items"]) | set(lists["map"])
    new_kinds = {cl.kind: "Clusters"} | {x.kind: "Compute" for x in parts}
    add = {k: m for k, m in new_kinds.items() if k not in known}
    if add:
        put_setting(c.s, "names.type", {**lists, "items": [*lists["items"], *add], "map": {**lists["map"], **{k: m for k, m in add.items() if m in lists["mains"]}}})
    if cl.kind.startswith("Nutanix "):
        name_lists.place_type(c.s, cl.kind, "AHV cluster")


def create(c: Ctx, body: ClusterIn) -> tuple[Element, int, int]:
    """Make a cluster, its nodes and its controllers, checked as a whole.

    Gives the cluster, the addresses taken and the rows added in Environments. Also used by the clusters read from Prism (2.0b),
    where c may be the automatic scan.
    """
    p = Place(c)
    p.over = {ip.strip() for ip in body.takeover if net.is_v4(ip.strip())}
    before = {ip: (x.name, p.taken[(x.id, ip)].host or p.taken[(x.id, ip)].owner) for ip in p.over for x in [p.subnet_of(ip)] if x and (x.id, ip) in p.taken}
    rep = _replaced(c, body, p)
    ok = _check(c, body, p)
    # the replaced components go first (their names are free again), with what pointed to them kept aside to point to the new ones
    old = {e.id: e for e in rep}
    links_in = [(d.element_id, d.needs_id, d.kind) for d in c.s.scalars(select(Dependency).where(Dependency.needs_id.in_(old) | Dependency.element_id.in_(old)))] if old else []
    old_ips = {e.id: list(e.ips) for e in rep}
    for e in rep:
        c.s.delete(e)
    if rep:
        c.s.flush()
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
    if old:
        made = [cl] + nodes + ctls
        to = {i: next((x.id for x in made if ips and ips[0] in x.ips), cl.id) for i, ips in old_ips.items()}
        mv = lambda i: to.get(i, i)  # noqa: E731
        have = set()
        for a, b, k in links_in:
            a2, b2 = mv(a), mv(b)
            if a in old and b not in old and a2 == cl.id:
                continue  # the old cluster's own needs: the new one has its own
            if a2 != b2 and (a2, b2) not in have and not (a in old and b in old):
                have.add((a2, b2))
                if not c.s.get(Dependency, (a2, b2)):
                    c.s.add(Dependency(element_id=a2, needs_id=b2, kind=k))
        for o in c.s.scalars(select(Element).where(Element.id.not_in({x.id for x in made}))):
            if o.part in old:
                o.part = cl.id
            if any(i in old for g in o.groups for i in g["ids"]):
                o.groups = [{**g, "ids": list(dict.fromkeys(mv(i) for i in g["ids"]))} for g in o.groups]
            if any(n["sw"] in old for v in o.net for n in v["nics"]):
                o.net = [{**v, "nics": [{**n, "sw": mv(n["sw"])} for n in v["nics"]]} for v in o.net]
        for x in c.s.scalars(select(Subnet)):
            if any(e in old for e in x.els):
                x.els = list(dict.fromkeys(cl.id if e in old else e for e in x.els))
            if any(r.get("el") in old for r in x.ranges):
                x.ranges = [{**r, "el": cl.id} if r.get("el") in old else r for r in x.ranges]
        c.s.flush()
    # what needs what: each controller its node, each Kubernetes node the cluster it runs on, the cluster its members and its dependencies
    c.s.add_all([Dependency(element_id=x.id, needs_id=nodes[m.on].id, kind="stop") for x, m in zip(ctls, body.ctls, strict=True)])
    if body.runs_on:
        c.s.add_all([Dependency(element_id=x.id, needs_id=body.runs_on, kind="stop") for x in nodes])
    c.s.add_all([Dependency(element_id=cl.id, needs_id=d, kind=_need(c, d)) for d in ok["deps"]])
    members = ctls or (nodes[:body.cp] if ok["k8s"] else nodes)
    cl.groups = [{"ids": [x.id for x in members], "need": min(body.need, len(members)), "k": "stop"}]
    workers = nodes[body.cp:] if ok["k8s"] else []
    if workers:
        cl.groups.append({"ids": [x.id for x in workers], "need": min(body.wneed, len(workers)), "k": "stop"})
    # the addresses in their subnets, and the pool as an IPAM range of the cluster
    taken = 0
    if body.take:
        everyone = [(cl, body.ips)] + list(zip(nodes, [m.ips for m in body.nodes], strict=True)) + list(zip(ctls, [m.ips for m in body.ctls], strict=True))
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
    _new_kinds(c, cl, nodes + ctls)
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
    words += follow_switches(c, cl.id)
    for ip, (sub, was) in sorted(before.items()):
        c.audit("Address taken over", f"{ip} in {sub}", f"was {was}, now part of {cl.name}")
    if rep:
        c.audit("Components replaced", cl.name, f"{len(rep)} replaced by the new cluster: " + ", ".join(sorted(e.name for e in rep)))
    c.audit("Cluster created", cl.name, ". ".join(words) + ". Parts: " + ", ".join(x.name for x in nodes + ctls) + ".")
    return cl, taken, added


# ---------- the network of the nodes of a cluster, and how to access its parts, in one save each

class VnicIn(BaseModel):
    """Part of what the browser sends."""
    nic: str = Field(min_length=1, max_length=20)
    role: str = Field("", max_length=40)
    ip: str = Field("", max_length=45)
    subnet: str = Field("", max_length=32)
    vs: str = Field("", max_length=30)


class ClusterNetIn(BaseModel):
    """What the browser sends to PUT /api/clusters/{cluster_id}/network."""
    nodes: dict[str, list[VswitchIn]] = Field(default_factory=dict, max_length=64)
    cvms: dict[str, list[VnicIn]] = Field(default_factory=dict, max_length=64)


def _cluster(c: Ctx, cluster_id: str) -> tuple[Element, dict[str, Element]]:
    cl = c.s.get(Element, cluster_id)
    if not cl:
        raise Stop(404, "This cluster no longer exists.")
    parts = {e.id: e for e in c.s.scalars(select(Element).where(Element.part == cl.id))}
    if not parts:
        raise Stop(400, f"{cl.name} has no parts.")
    return cl, parts


@router.put("/clusters/{cluster_id}/network")
def cluster_network(cluster_id: str, body: ClusterNetIn, c: Ctx = Depends(admin)):
    """Every node: its vswitches, bond mode and the switch and port of each NIC (the page sends the same layout for all, with their own ports).

    Every CVM: the subnet and the vswitch of its node of each virtual NIC. Checked as a whole, saved as a whole.
    """
    cl, parts = _cluster(c, cluster_id)
    switches = set(c.s.scalars(select(Element.id).where(Element.id.not_in(set(parts)))))
    nets, words = {}, []
    for nid, vss in body.nodes.items():
        x = parts.get(nid)
        if not x:
            raise Stop(400, f"This node is not part of {cl.name}.")
        out = []
        for v in vss:
            if v.mode not in MODES:
                raise Stop(400, f"Unknown bond mode: {v.mode[:30]}")
            for n in v.nics:
                if not n.sw or n.sw not in switches:
                    raise Stop(400, f"{x.name} {n.nic or 'NIC'}: choose a switch that exists.")
                if not n.port.strip():
                    raise Stop(400, f"{x.name} {n.nic or 'NIC'}: give the port.")
            out.append({"name": v.name.strip() or f"vs{len(out)}", "use": v.use.strip(), "bond": v.bond.strip(), "mode": v.mode, "stop": v.stop,
                        "nics": [{"nic": n.nic.strip(), "sw": n.sw, "port": n.port.strip()} for n in v.nics]})
        if len({v["name"] for v in out}) < len(out):
            raise Stop(400, f"{x.name}: two vswitches have the same name.")
        nets[nid] = out
    check_ports(c.s, nets, {i: parts[i].name for i in nets})
    names = dict(c.s.execute(select(Element.id, Element.name)).all())
    for nid, out in nets.items():
        x = parts[nid]
        was = {(v["name"], n["nic"]): (n["sw"], n["port"]) for v in x.net for n in v["nics"]}
        modes = {v["name"]: v["mode"] for v in x.net}
        for v in out:
            if modes.get(v["name"]) and modes[v["name"]] != v["mode"]:
                words.append(f"{x.name} {v['name']}: {modes[v['name']]} → {v['mode']}")
            for n in v["nics"]:
                o = was.get((v["name"], n["nic"]))
                if o != (n["sw"], n["port"]):
                    words.append(f"{x.name} {n['nic']}: " + (f"{names.get(o[0], '?')} {o[1]} → " if o else "new, ") + f"{names.get(n['sw'], '?')} {n['port']}")
        x.net = out
    hosts = {d.element_id: d.needs_id for d in c.s.scalars(select(Dependency).where(Dependency.element_id.in_(set(body.cvms) or {""})))
             if d.needs_id in parts and d.needs_id not in body.cvms}  # its node: another part of the cluster
    subs = {x.id: x for x in c.s.scalars(select(Subnet))}
    for cid, vnics in body.cvms.items():
        x = parts.get(cid)
        if not x:
            raise Stop(400, f"This CVM is not part of {cl.name}.")
        host = next((parts[h] for h in [hosts.get(cid)] if h in parts), None)
        host_vs = {v["name"] for v in (nets.get(host.id) if host and host.id in nets else (host.net if host else []))}
        out = []
        for v in vnics:
            ip, sub = v.ip.strip(), subs.get(v.subnet)
            if ip and ip not in x.ips:
                raise Stop(400, f"{x.name} {v.nic}: {ip} is not one of its addresses.")
            if not sub:
                raise Stop(400, f"{x.name} {v.nic}: choose its subnet.")
            if ip and not (sub.lo <= net.num(ip) <= sub.hi):
                raise Stop(400, f"{x.name} {v.nic}: {ip} is not in {sub.name} {sub.cidr}.")
            if not host:
                raise Stop(400, f"{x.name}: link it to its node first, in its form.")
            if v.vs not in host_vs:
                raise Stop(400, f"{x.name} {v.nic}: {v.vs or 'no vswitch'} is not on {host.name}.")
            out.append({"nic": v.nic.strip(), "role": v.role.strip(), "ip": ip, "subnet": sub.id, "vs": v.vs})
        old = (x.meta or {}).get("vnics")
        if old != out:
            words.append(f"{x.name}: " + ", ".join(f"{v['nic']} {subs[v['subnet']].name} on {v['vs']}" for v in out))
        x.meta = {**(x.meta or {}), "vnics": out}
    words += follow_switches(c, cl.id)
    if words:
        c.audit("Cluster network changed", cl.name, "; ".join(words)[:2000])
    return c.done(changes=len(words))


class PartsAccessIn(BaseModel):
    """What the browser sends to PUT /api/clusters/{cluster_id}/access."""
    parts: dict[str, list[WayIn]] = Field(default_factory=dict, max_length=64)


@router.put("/clusters/{cluster_id}/access")
def parts_access(cluster_id: str, body: PartsAccessIn, c: Ctx = Depends(admin)):
    """How to access its parts, the same for every part of a kind: each part with its own address, saved together."""
    cl, parts = _cluster(c, cluster_id)
    for pid in body.parts:
        if pid not in parts:
            raise Stop(400, f"This component is not part of {cl.name}.")
    new = {pid: ways(rows, parts[pid].name) for pid, rows in body.parts.items()}
    for pid, ls in new.items():
        parts[pid].access = ls
    kinds = {}
    for pid, ls in new.items():
        kinds.setdefault(parts[pid].kind, set()).update(w.get("label") or w["kind"] for w in ls)
    c.audit("How to access its parts changed", cl.name, "; ".join(f"every {k}: {', '.join(sorted(v)) or 'none'}" for k, v in sorted(kinds.items())))
    return c.done()


# ---------- Edit the whole cluster: the New cluster form on a cluster that exists, with nodes added or removed.
# The parts keep their identity (what depends on them, accounts, licences and bookings follow); the same checks as New cluster.

def _release(c: Ctx, x: Element, ips: list[str], name: str) -> None:
    """The subnet records of these addresses, when they were taken for this component."""
    for ip in ips:
        for t in c.s.scalars(select(IpAddress).where(IpAddress.ip == ip)):
            if t.host.lower() == name.lower():
                c.s.delete(t)


def _drop(c: Ctx, gone: list[Element], mine: set[str]) -> list[str]:
    """Remove these parts: their addresses released, their place in groups, subnets and networks gone, as Delete does. mine: the cluster, which says its own."""
    words = []
    for e in gone:
        _release(c, e, e.ips, e.name)
        for n in c.s.scalars(select(Subnet)):
            if e.id in n.els:
                n.els = [i for i in n.els if i != e.id]
            if any(r.get("el") == e.id for r in n.ranges):
                n.ranges = [r for r in n.ranges if r.get("el") != e.id]
        for o in c.s.scalars(select(Element).where(Element.id.not_in(mine))):
            if o.part == e.id:
                o.part = None
            if any(e.id in g["ids"] for g in o.groups):
                o.groups = [{**g, "ids": ids, "need": min(g["need"], len(ids))} for g in o.groups if (ids := [i for i in g["ids"] if i != e.id])]
            if any(n["sw"] == e.id for v in o.net for n in v["nics"]):
                o.net = [{**v, "nics": [n for n in v["nics"] if n["sw"] != e.id]} for v in o.net]
        c.s.delete(e)
        words.append(f"{e.name} removed")
    return words


def drop_copies(c: Ctx, pc: Element) -> list[str]:
    """2.6b: the nodes and CVMs a reading put under a Prism Central, which has none of its own (Jerem, 20 December 2026, 20:43).

    It was read once as a Prism Element, while it did not answer its own API. The clusters keep their nodes: an address that only the copy has goes
    to the node it copies. Gives the names removed.
    """
    from .. import adds

    every = list(c.s.scalars(select(Element)))
    copies = sorted((e for e in every if e.part == pc.id and e.kind in ("Node", "CVM")), key=lambda e: e.name)
    if not copies:
        raise Stop(409, f"{pc.name} has no node of its own here: there is nothing to remove.")
    ids = {e.id for e in copies}
    tail, again = f"-{pc.name}".lower(), []
    for e in copies:
        ext, stem = (e.meta or {}).get("ext"), e.name.lower().replace(tail, "", 1)
        real = next((x for x in every if x.id not in ids and x.part and x.kind == e.kind and ((ext and (x.meta or {}).get("ext") == ext) or x.name.lower() == stem)), None)
        if real is None:
            again += [ext] if ext else []
            continue
        for ip in e.ips or []:
            role = (e.roles or {}).get(ip, "")
            if role and role not in (real.roles or {}).values():
                real.ips, real.roles = [*(real.ips or []), ip], {**(real.roles or {}), ip: role}
    _drop(c, copies, set())
    pc.meta = {k: v for k, v in (pc.meta or {}).items() if k != "platform"}
    if again:  # a node its cluster does not have yet: the next reading may add it there
        kept = get_setting(c.s, adds.key(pc))
        put_setting(c.s, adds.key(pc), {**kept, "hosts": [i for i in kept.get("hosts") or [] if i not in again]})
    names = [e.name for e in copies]
    c.audit("Copies of nodes removed", pc.name, f"{len(names)}: {', '.join(names)}"[:3000])
    return names


@router.put("/clusters/{cluster_id}")
def edit_cluster(cluster_id: str, body: ClusterIn, c: Ctx = Depends(admin)):
    """Edit cluster: PUT /api/clusters/{cluster_id}. Admins only.

    Activity: "Cluster changed".
    """
    cl, changes, taken, added = change(c, cluster_id, body)
    return c.done(id=cl.id, changes=changes, taken=taken, servers=added)


def change(c: Ctx, cluster_id: str, body: ClusterIn) -> tuple[Element, int, int, int]:
    """Edit the whole cluster, checked as a whole.

    Gives the cluster, how many changes, the addresses taken and the rows added in Environments. Also used by the clusters read from Prism (2.0b).
    """
    cl = c.s.get(Element, cluster_id)
    if not cl:
        raise Stop(404, "This cluster no longer exists.")
    parts = {e.id: e for e in c.s.scalars(select(Element).where(Element.part == cl.id))}
    mine = {cl.id} | set(parts)
    given = [m.id for m in body.nodes + body.ctls if m.id]
    if len(set(given)) < len(given) or any(i not in parts for i in given):
        raise Stop(409, f"A part of {cl.name} changed meanwhile. Open Edit the whole cluster again.")
    gone = sorted((e for i, e in parts.items() if i not in given), key=lambda e: e.name)
    if gone and body.confirm.strip() != cl.name:
        raise Stop(400, f"Type {cl.name} to confirm that {', '.join(e.name for e in gone)} {'is' if len(gone) == 1 else 'are'} removed.")
    # the Place without this cluster: its names, addresses, switch ports and ranges are its own to keep or change
    p = Place(c)
    p.mine = mine
    p.elements = [e for e in p.elements if e.id not in mine]
    p.names = {k: v for k, v in p.names.items() if k not in mine}
    p.on_component = {ip: e.name for e in p.elements for ip in e.ips}
    p.ports = {(n["sw"], n["port"]): f"{e.name} ({n['nic']})" for e in p.elements for v in e.net for n in v["nics"] if n["sw"] and n["port"]}
    p.gone = {e.name.lower() for e in [cl, *parts.values()]}
    p.own = {ip for e in [cl, *parts.values()] for ip in e.ips or []}
    p.over = {ip.strip() for ip in body.takeover if net.is_v4(ip.strip())}
    if any(d in mine for d in body.deps) or body.runs_on in mine:
        raise Stop(400, "A cluster cannot depend on itself or on its own parts.")
    ok = _check(c, body, p)
    fq, env = ok["fq"], body.env.strip()
    roles = lambda rows: {r.ip.strip(): " ".join(r.role.split()) for r in rows if r.ip.strip()}  # noqa: E731
    before = {e.id: {"name": e.name, "fq": (e.fqdns or [""])[0], "ips": list(e.ips), "roles": dict(e.roles or {})} for e in [cl, *parts.values()]}
    words: list[str] = []
    old_need = [g["need"] for g in cl.groups]
    old_deps = {d.needs_id: d.kind for d in c.s.scalars(select(Dependency).where(Dependency.element_id == cl.id))}
    old_nets = {i: list(x.net or []) for i, x in parts.items()}
    # the parts removed: their addresses released, their place in groups, subnets and networks gone, as Delete does
    words += _drop(c, gone, mine)
    if gone:
        c.s.flush()
    # the cluster itself
    name = body.name.strip().lower()
    if " ".join(body.kind.split()) != cl.kind:  # such as an ESXi cluster once read as AHV (2.0d)
        words.append(f"{cl.kind} → {' '.join(body.kind.split())}")
    from .. import bypc

    bypc.typed(cl, env)  # 2.6c: an environment typed here stays
    cl.name, cl.kind, cl.env = name, " ".join(body.kind.split()), env
    cl.fqdns = [fq(name)] if "." in fq("x") else []
    cl.ips, cl.roles = [r.ip.strip() for r in body.ips if r.ip.strip()], roles(body.ips)
    cl.nets = ok["nets"]
    cl.meta = {**(cl.meta or {}), **{k: v[:40] for k, v in body.meta.items() if k in ("platform", "dist", "cni")}, **({"platform": body.platform[:20]} if body.platform else {})}
    cl.ranges = [r for r in (cl.ranges or []) if r.get("role") != "Load balancer pool"] + ([{"role": "Load balancer pool", "from": ok["pool"][0], "to": ok["pool"][1]}] if ok["pool"] else [])
    cl.access = ok["ways"][0]
    _new_kinds(c, cl, [])
    # its nodes and controllers: the same component when it has its id, a new one otherwise
    def member(m: MemberIn, i: int, descr: str, ways_: list[dict], node_net: bool) -> Element:
        x = parts.get(m.id) if m.id else None
        if x is None:
            x = Element(id=new_id(), part=cl.id, groups=[], ranges=[], nets=[], meta={}, descr=descr[:300], net=[])
            c.s.add(x)
            words.append(f"{m.name.strip().lower()} added")
        x.name, x.kind, x.env = m.name.strip().lower(), " ".join(m.kind.split()), env
        x.fqdns = [fq(x.name)] if "." in fq("x") else []
        x.ips, x.roles = [r.ip.strip() for r in m.ips if r.ip.strip()], roles(m.ips)
        if node_net:
            x.net = [{"name": v.name.strip(), "use": v.use.strip(), "bond": v.bond.strip(), "mode": v.mode, "stop": v.stop,
                      "nics": [{"nic": k.nic.strip(), "sw": k.sw, "port": k.port.strip()} for k in v.nics if k.sw]} for v in m.net]
        x.access = ways_
        if (x.meta or {}).get("vnics"):  # the CVM layout follows its addresses, by what each one is for
            by_role = {r: ip for ip, r in x.roles.items()}
            x.meta = {**x.meta, "vnics": [{**v, "ip": by_role.get(v.get("role"), v.get("ip", ""))} for v in x.meta["vnics"]]}
        return x
    nodes = [member(m, i, f"{m.kind.strip()} {i + 1} of {name}", ok["ways"][1 + i], True) for i, m in enumerate(body.nodes)]
    ctls = [member(m, i, f"Controller of {nodes[m.on].name}", ok["ways"][1 + len(body.nodes) + i], False) for i, m in enumerate(body.ctls)]
    c.s.flush()
    # what needs what, inside the cluster and the cluster's own needs, made again
    made = [x.id for x in nodes + ctls]
    old_on = None
    if parts:
        on_sets = [{d.needs_id for d in c.s.scalars(select(Dependency).where(Dependency.element_id == x.id))} for x in nodes if x.id in parts]
        common = set.intersection(*on_sets) if on_sets else set()
        old_on = next((i for i in common if i not in mine), None) if body.cp or cl.kind == "Kubernetes" else None
    for d in list(c.s.scalars(select(Dependency).where(Dependency.element_id.in_([cl.id, *made])))):
        if d.element_id == cl.id or d.needs_id in mine or (old_on and d.needs_id == old_on):
            c.s.delete(d)
    c.s.flush()
    c.s.add_all([Dependency(element_id=x.id, needs_id=nodes[m.on].id, kind="stop") for x, m in zip(ctls, body.ctls, strict=True)])
    if body.runs_on:
        c.s.add_all([Dependency(element_id=x.id, needs_id=body.runs_on, kind="stop") for x in nodes])
    c.s.add_all([Dependency(element_id=cl.id, needs_id=d, kind=_need(c, d, old_deps)) for d in ok["deps"]])
    members = ctls or (nodes[:body.cp] if ok["k8s"] else nodes)
    cl.groups = [{"ids": [x.id for x in members], "need": min(body.need, len(members)), "k": "stop"}]
    workers = nodes[body.cp:] if ok["k8s"] else []
    if workers:
        cl.groups.append({"ids": [x.id for x in workers], "need": min(body.wneed, len(workers)), "k": "stop"})
    # the addresses in their subnets: those it no longer has are released, the others say what they are for now
    everyone = [(cl, body.ips)] + list(zip(nodes, [m.ips for m in body.nodes], strict=True)) + list(zip(ctls, [m.ips for m in body.ctls], strict=True))
    for x, _ in everyone:
        b = before.get(x.id)
        if b:
            _release(c, x, [ip for ip in b["ips"] if ip not in x.ips], b["name"])
            if b["name"] != x.name:
                for t in c.s.scalars(select(IpAddress).where(IpAddress.ip.in_(x.ips or [""]))):
                    if t.host.lower() == b["name"].lower():
                        c.s.delete(t)
    c.s.flush()
    taken = 0
    subs_now: set[str] = set()
    if body.take:
        for x, rows in everyone:
            for r in rows:
                ip = r.ip.strip()
                sub = ip and p.subnet_of(ip)
                if sub:
                    c.s.merge(IpAddress(subnet_id=sub.id, ip=ip, host=x.name[:63], fqdn=(x.fqdns or [""])[0], fn=f"{r.role.strip()}, {cl.name}"[:60], owner=c.me))
                    subs_now.add(sub.id)
                    taken += 1
    for sub in p.subnets:
        ranges = [r for r in sub.ranges if not (r.get("el") == cl.id and r.get("note") == "Load balancer pool")]
        if sub is ok["pool_subnet"]:
            ranges.append({"id": new_id(), "type": "ipam", "from": ok["pool"][0], "to": ok["pool"][1], "note": "Load balancer pool", "el": cl.id})
            subs_now.add(sub.id)
        if ranges != sub.ranges:
            sub.ranges = ranges
        if sub.id in subs_now and cl.id not in sub.els:
            sub.els = [*sub.els, cl.id]
    # Environments: a renamed part keeps its row, with its new name and address; new parts are added as at creation
    for x, _ in everyone:
        b = before.get(x.id)
        if b and b["fq"] and (x.fqdns or [""])[0] and (b["fq"] != x.fqdns[0] or b["ips"][:1] != x.ips[:1]):
            row = c.s.scalar(select(Server).where(func.lower(Server.f) == b["fq"].lower()))
            if row and not c.s.scalar(select(Server.id).where(func.lower(Server.f) == x.fqdns[0].lower(), Server.id != row.id)):
                row.f, row.ip = x.fqdns[0], (x.ips[:1] or [row.ip])[0]
    c.s.flush()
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
    # what changed, in Activity
    for x in [cl] + nodes + ctls:
        b = before.get(x.id)
        if not b:
            continue
        if b["name"] != x.name:
            words.append(f"{b['name']} renamed {x.name}")
        old = {r: ip for ip, r in b["roles"].items()}
        new = {r: ip for ip, r in x.roles.items()}
        for r in sorted(set(old) | set(new)):
            if old.get(r) != new.get(r):
                words.append(f"{x.name} {r}: {old.get(r, 'none')} → {new.get(r, 'none')}")
    if old_need != [g["need"] for g in cl.groups]:
        words.append("needs " + ", ".join(f"{g['need']} of {len(g['ids'])}" for g in cl.groups))
    for x in nodes:
        if x.id in old_nets and old_nets[x.id] != x.net:
            words.append(f"{x.name}: network " + "; ".join(f"{v['name']} {v['mode']}: " + ", ".join(f"{n['nic']} {p.names.get(n['sw'], '?')} {n['port']}" for n in v["nics"]) for v in x.net))
    follow_switches(c, cl.id)  # the switches its nodes use, as New cluster does
    c.s.flush()
    new_deps = {d.needs_id: d.kind for d in c.s.scalars(select(Dependency).where(Dependency.element_id == cl.id))}
    if new_deps != old_deps:
        words.append("depends on " + (", ".join(sorted(p.names.get(d, "?") + (" (limits)" if k == "limit" else "") for d, k in new_deps.items())) or "nothing else"))
    if added:
        words.append(f"{added} added in Environments")
    c.audit("Cluster changed", cl.name, "; ".join(words)[:3000] or "nothing changed")
    return cl, len(words), taken, added
