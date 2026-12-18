"""Clusters, nodes and CVMs read from Prism (2.0b), with the network of the nodes and the usual ways in.

Read from Prism (a Prism Central, or a Prism Element alone) gives each Nutanix cluster (AHV, ESXi or Hyper-V, from 2.0d): its name,
its virtual IP and its data services IP; and each node: its host name and its host, CVM and IPMI addresses. A Prism Central also gives each network card of each node
(eth0...), the virtual switch it is in (vs0...) with its bond mode and, when LLDP is on at the switches, the switch and the port the
card is plugged into (prism.read with deep=True).

run() compares this with Components, cluster by cluster: a cluster that is not there is new; a cluster that is there may miss nodes
or CVMs, or have other addresses or another network. Nothing is deleted: a node that Prism no longer has is only noted. A card is
kept with its switch only, as in Network of the nodes: a switch found by LLDP that is not in Components is added as a Switch.

Every change goes through the same checks as New cluster and Edit the whole cluster (routes/clusters.py). Looking first runs them
and undoes them, so what the page shows is what would happen, problems included. Then only the clusters ticked are changed.

A Prism set to "Add what the readings find" adds new clusters and missing nodes and CVMs, through the same path, at each reading
(adds.py, 2.5a; at the automatic scans only until then); other differences are only written in Activity, never applied by themselves.
"""

import re

from pydantic import ValidationError
from sqlalchemy import select

from . import config, net
from .core import Stop, record
from .prism import HOST_ROLES, NX, NX_KINDS, hyp_of
from .tables import Dependency, Element, Subnet, new_id

BOND = {"ACTIVE_BACKUP": "active-backup", "BALANCE_SLB": "balance-slb", "BALANCE_TCP": "balance-tcp with LACP", "NONE": "active-backup"}
MAC = re.compile(r"^([0-9a-f]{2}[:-]){5}[0-9a-f]{2}$|^[0-9a-f]{12}$", re.I)
PRISM_USER = "admin, a local account or user@domain"  # who signs in to Prism: the web pages say it


def nat(t: str) -> list:
    """Sort key for names with numbers: node-2 before node-10."""
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", t or "")]


def short(name: str, fallback: str = "") -> str:
    """A short name IT Factory accepts, from a host name such as NTNX-17SM-A or vortirgen-1.lab.local."""
    n = re.sub(r"[^a-z0-9-]+", "-", (name or "").strip().lower().split(".")[0]).strip("-")[:63].strip("-")
    return n if n and net.is_name(n) else fallback


def cvm_name(node: str) -> str:
    """The CVM of vortirgen-1-ahv is vortirgen-1-cvm; of NTNX-A, ntnx-a-cvm."""
    return (node[:-4] if node.endswith("-ahv") else node)[:59] + "-cvm"


def way(kind: str, host: str, label: str = "", port: int | None = None, extra: str = "", user: str = "") -> dict:
    """One way in, as Components keeps it."""
    return {"kind": kind, "label": label, "host": host, "port": port, "extra": extra, "user": user, "url": ""}


def usual_ways(kind: str, fq: str, ip: str, ipmi: str = "", hyp: str = "AHV") -> list[dict]:
    """The usual ways into a Nutanix part, as Jerem's lab uses them.

    A CVM: SSH on its address, as admin or nutanix. A cluster (Prism Element): Prism on its name or virtual IP, as admin, a local
    account or user@domain; SSH on its virtual IP as admin or nutanix (it lands on the Prism leader CVM). A Prism Central: Prism on
    its name and on its address, and SSH as admin or nutanix. A node: SSH as root, and its IPMI page as ADMIN; an ESXi node also
    its Host client (2.0d).
    """
    out = []
    if kind in NX_KINDS:
        out = [way("web", fq or ip, "Prism Element", 9440, user=PRISM_USER)] + ([way("ssh", ip, "Prism leader", extra=u) for u in ("admin", "nutanix")] if ip else [])
    elif kind == "CVM":
        out = [way("ssh", ip, extra=u) for u in ("admin", "nutanix")] if ip else []
    elif kind == "Prism Central":
        out = [way("web", h, "Prism Central", 9440, user=PRISM_USER) for h in dict.fromkeys(x for x in (fq, ip) if x)]
        out += [way("ssh", fq or ip, extra=u) for u in ("admin", "nutanix")] if fq or ip else []
    elif kind == "Node":
        out = ([way("web", fq or ip, "Host client", extra="/ui", user="root")] if hyp == "ESXi" and (fq or ip) else [])
        out += ([way("ssh", fq or ip, extra="root")] if fq or ip else []) + ([way("web", ipmi, "IPMI", user="ADMIN")] if ipmi else [])
    return [w for w in out if w["host"]]


class Switches:
    """The switches of Components, found by the management address or the name LLDP gives; a new one is added when it is not there."""

    def __init__(self, s, said: str = "Found by LLDP in Prism"):
        self.s, self.said = s, said
        self.all = list(s.scalars(select(Element)))
        self.added: list[Element] = []

    def find(self, name: str, ip: str) -> Element | None:
        """The switch with this management address or LLDP name; added when it is not there and has a name or an address."""
        low = "" if MAC.match(name or "") else short(name)
        ip = ip if net.is_v4(ip or "") else ""
        for e in [x for x in self.all if x.kind == "Switch"] + self.added:
            if ip and ip in (e.ips or []):
                return e
            if low and (e.name == low or (e.fqdns or [""])[0].split(".")[0].lower() == low):
                return e
        nm = low or ("switch-" + ip.replace(".", "-") if ip else "")
        if not nm or any(e.name == nm for e in self.all + self.added):
            return None  # nothing to name it by, or the name is another component's: the card is not kept
        e = Element(id=new_id(), name=nm, kind="Switch", descr=self.said, env="", fqdns=[], ips=[ip] if ip else [], roles={ip: "Management"} if ip else {},
                    part=None, groups=[], ranges=[], nets=[], meta={}, net=[], access=[way("ssh", ip)] if ip else [])
        self.s.add(e)
        self.added.append(e)
        return e


def _vss_of(h: dict, vsw: list[dict] | None, sw: Switches, old: list[dict]) -> tuple[list[dict] | None, list[str]]:
    """The virtual switches of a node as Prism has them, with what IT Factory already knows where Prism says nothing.

    Gives None when Prism did not give the virtual switches, and the cards kept without a switch (LLDP off).
    """
    if vsw is None or not h.get("nics"):
        return None, []
    by_id, vs_of = {v["id"]: v for v in vsw}, {}
    for v in vsw:
        for nid in v["cards"].get(h["id"], []):
            vs_of[nid] = v
    was = {n["nic"]: n for v in old for n in v["nics"]}
    was_vs = {v["name"]: v for v in old}
    out: dict[str, dict] = {}
    lost = []
    for n in sorted(h["nics"], key=lambda n: nat(n["name"])):
        v = by_id.get(n["vs"]) or vs_of.get(n["id"])
        if not v or not n["name"]:
            continue  # a card in no virtual switch
        o = was_vs.get(v["name"], {})
        row = out.setdefault(v["name"], {"name": v["name"][:30], "use": o.get("use") or ("Management and CVM" if v["default"] else "Workloads"), "bond": o.get("bond", ""),
                                         "mode": BOND.get(v["mode"], o.get("mode") or "active-backup"), "stop": o.get("stop", True), "nics": []})
        e = sw.find(n["sw"], n["swip"]) if n["port"] and (n["sw"] or n["swip"]) else None
        if e is not None:
            row["nics"].append({"nic": n["name"][:20], "sw": e.id, "port": n["port"][:60]})
        elif n["name"] in was and was[n["name"]].get("sw"):
            row["nics"].append({"nic": n["name"][:20], "sw": was[n["name"]]["sw"], "port": was[n["name"]].get("port", "")})
        else:
            lost.append(n["name"])
    listed = {n["name"] for n in h["nics"]}
    for v in old:  # cards Prism does not list stay where they are
        for n in v["nics"]:
            if n["nic"] not in listed:
                out.setdefault(v["name"], {**{k: v.get(k) for k in ("name", "use", "bond", "mode", "stop")}, "nics": []})["nics"].append(n)
    return sorted(out.values(), key=lambda v: nat(v["name"])), lost


def _ips(rows: list[dict], role: str, ip: str) -> list[dict]:
    """The addresses of a part with the one for this role set (first when it is new)."""
    if not ip:
        return rows
    rows = [r for r in rows if r["ip"] != ip]
    at = next((i for i, r in enumerate(rows) if r["role"] == role), None)
    if at is None:
        return [{"role": role, "ip": ip}, *rows] if role in (*HOST_ROLES, "CVM") else [*rows, {"role": role, "ip": ip}]
    rows[at] = {"role": role, "ip": ip}
    return rows


def _draft(s, cl: Element) -> dict:
    """Edit the whole cluster, filled with the cluster as Components has it (as the page does, routes/clusters.ClusterIn)."""
    parts = list(s.scalars(select(Element).where(Element.part == cl.id)))
    nodes = sorted((x for x in parts if x.kind != "CVM"), key=lambda x: nat(x.name))
    cvms = sorted((x for x in parts if x.kind == "CVM"), key=lambda x: nat(x.name))
    host = {d.element_id: d.needs_id for d in s.scalars(select(Dependency).where(Dependency.element_id.in_([x.id for x in cvms] or [""])))}
    left, pairs = list(cvms), []
    for nd in nodes:
        k = next((x for x in left if host.get(x.id) == nd.id), None)
        if k:
            left.remove(k)
        pairs.append(k)
    pairs = [k or (left.pop(0) if left else None) for k in pairs]
    ids = {x.id for x in parts}
    rows = lambda x: [{"role": (x.roles or {}).get(ip) or "Address", "ip": ip} for ip in x.ips or []]  # noqa: E731
    member = lambda x, on=-1: {"id": x.id, "name": x.name, "kind": x.kind, "ips": rows(x), "net": list(x.net or []), "on": on, "access": list(x.access or [])}  # noqa: E731
    pool = next((r for r in cl.ranges or [] if r.get("role") == "Load balancer pool"), None)
    return {"platform": (cl.meta or {}).get("platform", "nutanix")[:20], "name": cl.name, "kind": cl.kind, "domain": (cl.fqdns or [""])[0].partition(".")[2],
            "env": cl.env if cl.env in config.ENVIRONMENTS else "", "desc": cl.descr or "", "ips": rows(cl),
            "nodes": [member(x) for x in nodes], "ctls": [member(k, i) for i, k in enumerate(pairs) if k] if any(pairs) else [],
            "need": ((cl.groups or [{}])[0] or {}).get("need", 1), "deps": [d.needs_id for d in s.scalars(select(Dependency).where(Dependency.element_id == cl.id)) if d.needs_id not in ids],
            "access": list(cl.access or []), "pool": {"from": pool["from"], "to": pool["to"]} if pool else None, "nets": list(cl.nets or []),
            "meta": {k: v for k, v in (cl.meta or {}).items() if k in ("platform", "dist", "cni") and isinstance(v, str)}, "take": True, "servers": [], "cats": []}


def _match(every: list[Element], name: str, ip: str, cid: str = "") -> Element | None:
    """The cluster of Components that this one is: by the uuid Prism gave it at an earlier reading (2.5c), by its name, by its address.

    A component of the same name that has another uuid is another cluster: two Prism Centrals may each have a "prod".
    """
    low, mine = (name or "").strip().lower(), [x for x in every if x.kind in NX_KINDS]
    e = next((x for x in mine if cid and (x.meta or {}).get("ext") == cid), None)
    e = e or next((x for x in mine if x.name in (low, short(low)) and not (cid and (x.meta or {}).get("ext"))), None)
    return e or next((x for x in mine if ip and ip in (x.ips or [])), None)


def _know(s, cl: Element, hosts: dict[str, str]) -> None:
    """2.5c: keep the uuid Prism gives each node (hosts: its name here, its uuid). The next reading knows it, whatever its name and its addresses are here."""
    s.flush()
    for e in s.scalars(select(Element).where(Element.part == cl.id)):
        hid = hosts.get(e.name)
        if hid and (e.meta or {}).get("ext") != hid:
            e.meta = {**(e.meta or {}), "ext": hid}


def has(parts: list[Element], h: dict) -> bool:
    """One of these components is this host of Prism: by its uuid (2.5c), its name or one of its addresses."""
    n = short(h["name"])
    return any((h["id"] and (e.meta or {}).get("ext") == h["id"]) or (n and e.name in (n, f"{n}-ahv")) or any(ip and ip in (e.ips or []) for ip in (h["ip"], h["ipmi"])) for e in parts)


def fit(c, d: dict, target: Element | None = None) -> tuple[list[str], list[str]]:
    """2.5c: make a cluster that a reading found fit in Components, in place: the cluster is there, so it comes in. Gives what to check, and what is good to know.

    Until 2.5a one detail refused all of it (Jerem, 18 December 17:39: "Cannot be added ... 10.68.230.70 is in the ipam pool of prism on
    blanchefleur"; 17:57: "it should be added directly as there are no overlapping addresses"). Now:
    - an address inside a pool or a range of Network is no overlap: it is kept. Good to know: whoever serves that pool can give it to a new VM;
    - to check: an address another component has, or given twice, or the gateway of a subnet, is left out;
    - to check: a name another component has gets the name of the cluster after it;
    - to check: a switch port given twice, or used by another component, is left out: the card keeps its switch.
    What the cluster has already (target) is never touched.
    """
    from .routes.clusters import Place

    p, out, know = Place(c), [], []
    own = [e for e in p.elements if target is not None and (e.id == target.id or e.part == target.id)]
    p.mine = {e.id for e in own}
    others = [e for e in p.elements if e.id not in p.mine]
    had = {ip for e in own for ip in e.ips or []}
    where = {ip: e.name for e in others for ip in e.ips or []}
    kinds = {e.name.lower(): e.kind for e in others}
    taken = set(kinds) | {m["name"].strip().lower() for m in [*d["nodes"], *d["ctls"]] if "id" in m}

    def free(name: str, kind: str) -> str:
        """A name nobody has: anna-1 of vortirgen gives anna-1-vortirgen, its CVM anna-1-vortirgen-cvm, the cluster anna gives anna-cluster."""
        stem, end = (name[:-4], "-cvm") if kind == "CVM" and name.endswith("-cvm") else (name, "")
        base = f"{stem}-{'cluster' if kind == d['kind'] else d['name']}"[:55].strip("-")
        return next(n for n in (f"{base}{i}{end}" for i in ["", *(f"-{k}" for k in range(2, 99))]) if n not in taken)

    names = [(d, d["kind"])] if target is None else []
    for m, kind in names + [(m, m["kind"]) for m in [*d["nodes"], *d["ctls"]] if "id" not in m]:
        low = m["name"].strip().lower()
        if low in taken:
            m["name"] = free(low, kind)
            out.append(f"{low} is the name of another component{f' ({kinds[low]})' if low in kinds else ' of this cluster'}: it is {m['name']} here. "
                       "If it is the same machine, keep only one of the two.")
        taken.add(m["name"])
    d["servers"] = [d["name"]] if d.get("servers") else []
    # the addresses: those of the cluster first, then each node, each CVM
    seen: set[str] = set()
    pools: dict[str, list[str]] = {}
    for m in [d, *d["nodes"], *d["ctls"]]:
        keep = []
        for x in m["ips"]:
            ip, what = x["ip"], f"{m['name']}: its {x['role']} {x['ip']}"
            sub = p.subnet_of(ip) if net.is_v4(ip) else None
            if not net.is_v4(ip):
                out.append(f"{what} is not an IPv4 address: left out.")
            elif ip in seen:
                out.append(f"{what} is given twice by the reading: left out.")
            elif ip in had:
                keep.append(x)
            elif ip in where:
                out.append(f"{what} is on {where[ip]} already: left out.")
            elif sub and (ip == sub.gw or net.num(ip) in (sub.lo, sub.hi)):
                out.append(f"{what} is {'the gateway' if ip == sub.gw else 'the network or broadcast address'} of {sub.name}: left out.")
            else:
                keep.append(x)
                if sub and (r := p.inside(ip)):
                    pools.setdefault(f"{r} ({sub.name})", []).append(ip)
            seen.add(ip)
        m["ips"] = keep
    for r, ips in pools.items():
        one = len(ips) == 1
        know.append(f"{', '.join(ips[:8])}{f' and {len(ips) - 8} more' if len(ips) > 8 else ''} {'is' if one else 'are'} inside {r}. Nothing else has "
                    f"{'it' if one else 'them'} here, but a new VM could get {'it' if one else 'one'}: best to take {'it' if one else 'them'} out of that pool.")
    # the switch ports
    used = {(n["sw"], n["port"]): f"{e.name} ({n['nic']})" for e in others for v in e.net or [] for n in v["nics"] if n["sw"] and n["port"]}
    sw_name = {e.id: e.name for e in p.elements}
    for m in d["nodes"]:
        for v in m["net"]:
            for n in v["nics"]:
                at = (n["sw"], (n.get("port") or "").strip())
                if not all(at):
                    continue
                if at in used:
                    out.append(f"{m['name']} {n['nic']}: {at[1]} on {sw_name.get(at[0], 'its switch')} is already used by {used[at]}: its port is left out.")
                    n["port"] = ""
                else:
                    used[at] = f"{m['name']} ({n['nic']})"
    return out, know


def _one(c, pc: Element, got: dict, pcl: dict, hosts: list[dict], r: dict, only_new: bool) -> None:
    """One cluster of Prism: fill r (state, changes, notes) and make the change, or raise Stop with the problem."""
    from .routes.clusters import ClusterIn, change, create

    s = c.s
    every = list(s.scalars(select(Element)))
    target = pc if got["kind"] == "pe" else _match(every, pcl["name"], pcl["ip"], pcl["id"])
    sw, vsw = Switches(s), got.get("vswitches")
    hosts = sorted(hosts, key=lambda h: nat(h["name"]))
    # 2.0d: AHV, ESXi or Hyper-V. Prism gives the virtual switches of AHV only (OVS): on ESXi they are in vCenter
    hyp = hyp_of(pcl, hosts)
    ckind, hrole, plat = NX[hyp]
    if hyp != "AHV":
        vsw = None
    if target is None:  # a new cluster
        name = short(pcl["name"], "cluster-" + (pcl["ip"] or "x").replace(".", "-"))
        dom = pcl.get("fqdn", "").partition(".")[2] or (pc.fqdns or [""])[0].partition(".")[2]
        fq = lambda n: f"{n}.{dom}" if dom else ""  # noqa: E731
        nodes, ctls, lost = [], [], []
        for i, h in enumerate(hosts):
            n = short(h["name"], f"{name}-{i + 1}")
            vss, lo = _vss_of(h, vsw, sw, [])
            lost += [f"{n} {x}" for x in lo]
            nodes.append({"name": n, "kind": "Node", "ips": _ips(_ips([], hrole, h["ip"]), "IPMI", h["ipmi"]), "net": vss or [],
                          "access": usual_ways("Node", fq(n), h["ip"], h["ipmi"], hyp)})
            ctls.append({"name": cvm_name(n), "kind": "CVM", "on": i, "ips": _ips([], "CVM", h["cvm"]), "access": usual_ways("CVM", "", h["cvm"])})
        ips = _ips(_ips([], "Cluster virtual IP", pcl["ip"]), "Data services IP", pcl.get("dsip", ""))
        body = {"platform": plat, "name": name, "kind": ckind, "domain": dom, "env": pc.env if pc.env in config.ENVIRONMENTS else "",
                "desc": f"Read from {pc.name}", "ips": ips, "nodes": nodes, "ctls": ctls if any(x["ips"] for x in ctls) else [], "need": max(1, len(nodes) - 1),
                "deps": [], "access": usual_ways(ckind, fq(name), pcl["ip"]), "take": True, "servers": [name], "meta": {"platform": plat}}
        r["clash"], r["know"] = fit(c, body)
        name, ips = body["name"], body["ips"]
        r["state"], r["as"] = "new", name
        r["changes"] = [f"New {ckind} {name}: {len(nodes)} node{'s' * (len(nodes) != 1)}" + (f", {len(body['ctls'])} CVMs" if body["ctls"] else "")
                        + (" · " + ", ".join(f"{x['role']} {x['ip']}" for x in ips) if ips else "")]
        r["changes"] += [f"{x['name']}: " + (", ".join(f"{y['role']} {y['ip']}" for y in x["ips"]) or "no address") + (f"; CVM {ctls[i]['ips'][0]['ip']}" if ctls[i]["ips"] else "")
                         + "".join(f"; {v['name']} {v['mode']}: " + (", ".join(f"{k['nic']} {_sw_name(sw, k['sw'])} {k['port']}".rstrip() for k in v["nics"]) or "no card with a known switch")
                                   for v in x["net"]) for i, x in enumerate(nodes)]
        r["notes"] += r["clash"] + r["know"]
        if hyp != "AHV":
            r["notes"].append(f"Its hosts run {hyp}: their virtual switches are not in Prism ({'vCenter' if hyp == 'ESXi' else 'Windows'} has them). "
                              "Fill in the network of the nodes in Network of the nodes.")
        elif vsw is None:
            r["notes"].append("Prism gave no virtual switches: the network of the nodes is to fill in (Network of the nodes).")
        if lost:
            r["notes"].append("No switch from LLDP for " + ", ".join(lost[:12]) + ("…" if len(lost) > 12 else "") + ": fill in their switch and port in Network of the nodes.")
        r["notes"] += _taken_over(c, body)
        if sw.added:
            r["changes"].append("Switches found by LLDP, added: " + ", ".join(f"{e.name}" + (f" ({e.ips[0]})" if e.ips else "") for e in sw.added))
        body["takeover"] = [x["ip"] for x in ips] + [y["ip"] for m in nodes + ctls for y in m["ips"]]
        cl, _, _ = create(c, ClusterIn.model_validate(body))
        if pcl["id"]:  # 2.5c: its uuid at once, so that the next reading knows it whatever its name here
            cl.meta = {**(cl.meta or {}), "ext": pcl["id"]}
        _know(s, cl, {m["name"]: h["id"] for m, h in zip(nodes, hosts, strict=True)})
        _cvm_cards(s, cl)
        return
    # a cluster Components has: what is missing, and (unless only_new) what differs
    d = _draft(s, target)
    r["as"] = target.name
    words, notes = [], []
    if not only_new and d["kind"] != ckind and d["kind"] in NX_KINDS:  # 2.0d: an ESXi cluster once read as AHV
        words.append(f"{target.name}: {d['kind']} → {ckind} (its hosts run {hyp})")
        d["kind"], d["platform"], d["meta"] = ckind, plat, {**d["meta"], "platform": plat}
        moved = [m["name"] for m in d["nodes"] if any(x["role"] in HOST_ROLES and x["role"] != hrole for x in m["ips"])]
        for m in d["nodes"]:
            m["ips"] = [{**x, "role": hrole} if x["role"] in HOST_ROLES else x for x in m["ips"]]
        if moved:
            words.append(f"Host addresses now {hrole} on {', '.join(moved[:8])}" + ("…" if len(moved) > 8 else ""))
    if not only_new:
        for role, ip in (("Cluster virtual IP", pcl["ip"]), ("Data services IP", pcl.get("dsip", ""))):
            was = next((x["ip"] for x in d["ips"] if x["role"] == role), "")
            if ip and ip != was:
                d["ips"] = _ips(d["ips"], role, ip)
                words.append(f"{target.name} {role}: {was or 'none'} → {ip}")
    by_ip = {x["ip"]: m for m in d["nodes"] for x in m["ips"]}
    known = {(e.meta or {}).get("ext"): e.id for e in every if e.part == target.id and (e.meta or {}).get("ext")}
    same: list[tuple[dict, str]] = []  # each node of the form with the uuid of its host
    seen: set[str] = set()
    cvm_of = {m["on"]: m for m in d["ctls"]}
    dom = d["domain"]
    old_n = len(d["nodes"])
    for h in hosts:
        n = short(h["name"])
        m = next((x for x in d["nodes"] if h["id"] in known and x.get("id") == known[h["id"]]), None)
        m = m or next((x for x in d["nodes"] if n and x["name"] in (n, n + "-ahv")), None) or by_ip.get(h["ip"]) or by_ip.get(h["ipmi"])
        if m is None:
            n = n or f"{target.name}-{len(d['nodes']) + 1}"
            vss, lo = _vss_of(h, vsw, sw, [])
            notes += [f"No switch from LLDP for {n} {x}: fill in its switch and port in Network of the nodes." for x in lo[:4]]
            d["nodes"].append({"name": n, "kind": "Node", "ips": _ips(_ips([], hrole, h["ip"]), "IPMI", h["ipmi"]), "net": vss or [], "on": -1,
                               "access": usual_ways("Node", f"{n}.{dom}" if dom else "", h["ip"], h["ipmi"], hyp)})
            same.append((d["nodes"][-1], h["id"]))
            words.append(f"New node {n}: {hrole} {h['ip'] or '?'}" + (f", IPMI {h['ipmi']}" if h["ipmi"] else ""))
            if d["ctls"] or not old_n:
                k = {"name": cvm_name(n), "kind": "CVM", "on": len(d["nodes"]) - 1, "ips": _ips([], "CVM", h["cvm"]), "access": usual_ways("CVM", "", h["cvm"])}
                d["ctls"].append(k)
                words.append(f"New CVM {k['name']}" + (f": {h['cvm']}" if h["cvm"] else ""))
            continue
        seen.add(m["name"])
        same.append((m, h["id"]))
        i = d["nodes"].index(m)
        k = cvm_of.get(i)
        if k is None and h["cvm"] and (d["ctls"] or not only_new):
            k = {"name": cvm_name(m["name"]), "kind": "CVM", "on": i, "ips": _ips([], "CVM", h["cvm"]), "access": usual_ways("CVM", "", h["cvm"])}
            d["ctls"].append(k)
            cvm_of[i] = k
            words.append(f"New CVM {k['name']}: {h['cvm']}")
        if only_new:
            continue
        for role, ip in ((hrole, h["ip"]), ("IPMI", h["ipmi"])):
            was = next((x["ip"] for x in m["ips"] if x["role"] == role), "")
            if ip and ip != was:
                m["ips"] = _ips(m["ips"], role, ip)
                words.append(f"{m['name']} {role}: {was or 'none'} → {ip}")
        if k is not None and "id" in k:
            was = next((x["ip"] for x in k["ips"] if x["role"] == "CVM"), "")
            if h["cvm"] and h["cvm"] != was:
                k["ips"] = _ips(k["ips"], "CVM", h["cvm"])
                words.append(f"{k['name']} CVM: {was or 'none'} → {h['cvm']}")
        vss, lo = _vss_of(h, vsw, sw, m["net"])
        notes += [f"No switch from LLDP for {m['name']} {x}: its switch and port stay to fill in." for x in lo[:4]]
        if vss is not None and vss != m["net"]:
            words += _net_words(m["name"], m["net"], vss, sw)
            m["net"] = vss
    if not (d["ctls"] and len(d["ctls"]) == len(d["nodes"])) and d["ctls"]:
        notes.append("Some nodes have no CVM in Prism: add them in Edit the whole cluster.")
    gone = [m["name"] for m in d["nodes"][:old_n] if m["name"] not in seen and hosts]
    if gone:
        notes.append(", ".join(gone) + (" is" if len(gone) == 1 else " are") + " not in Prism. Nothing is removed: remove it in Edit the whole cluster if it is gone.")
    members = d["ctls"] or d["nodes"]
    old_members = len([x for x in (d["ctls"] or d["nodes"]) if "id" in x])
    if len(members) != old_members and (d["need"] == max(1, old_members - 1) or not old_members):
        d["need"] = max(1, len(members) - 1)
    if sw.added:
        words.append("Switches found by LLDP, added: " + ", ".join(e.name + (f" ({e.ips[0]})" if e.ips else "") for e in sw.added))
    r["notes"] += notes
    if not words:
        r["state"] = "same"
        return
    r["state"], r["changes"] = "changes", words
    r["clash"], r["know"] = fit(c, d, target)
    r["notes"] += r["clash"] + r["know"]
    d["takeover"] = [x["ip"] for x in d["ips"]] + [y["ip"] for m in d["nodes"] + d["ctls"] for y in m["ips"]]
    r["notes"] += _taken_over(c, d)
    change(c, target.id, ClusterIn.model_validate(d))
    _know(s, target, {m["name"]: hid for m, hid in same})
    _cvm_cards(s, target)


def _sw_name(sw: Switches, sid: str) -> str:
    return next((e.name for e in sw.all + sw.added if e.id == sid), "a switch")


def _net_words(node: str, old: list[dict], new: list[dict], sw: Switches) -> list[str]:
    """What changes in the network of a node, in words: "vortirgen-1-ahv eth2: Et12 on tor-a → Et14 on tor-a"."""
    out = []
    was_mode = {v["name"]: v["mode"] for v in old}
    was = {n["nic"]: (v["name"], n.get("sw"), n.get("port")) for v in old for n in v["nics"]}
    for v in new:
        if was_mode.get(v["name"]) and was_mode[v["name"]] != v["mode"]:
            out.append(f"{node} {v['name']}: {was_mode[v['name']]} → {v['mode']}")
        elif v["name"] not in was_mode:
            out.append(f"{node} {v['name']}: new, {v['mode']}")
        for n in v["nics"]:
            o = was.get(n["nic"])
            now = (v["name"], n["sw"], n["port"])
            if o != now:
                out.append(f"{node} {n['nic']}: " + (f"{o[0]}, {o[2]} on {_sw_name(sw, o[1])} → " if o else "new, ") + f"{v['name']}, {n['port']} on {_sw_name(sw, n['sw'])}")
    return out


def _taken_over(c, body: dict) -> list[str]:
    """The addresses that Network records under another name (a scan, or by hand): taken over by the cluster."""
    from .routes.clusters import Place

    p, out = Place(c), []
    for m in [body, *body["nodes"], *body["ctls"]]:
        for x in m["ips"]:
            sub = net.is_v4(x["ip"]) and p.subnet_of(x["ip"])
            t = sub and p.taken.get((sub.id, x["ip"]))
            if t and m["name"] not in (t.host.lower(), (t.fqdn or "").lower().partition(".")[0]):
                out.append(f"{x['ip']} is recorded in {sub.name} as {t.host or t.owner}: {m['name']} takes it over.")
    return out[:20]


def _cvm_cards(s, cl: Element) -> None:
    """A CVM without its network card yet: the subnet of its address, on the first virtual switch of its node (vs0, br0)."""
    s.flush()
    parts = {x.id: x for x in s.scalars(select(Element).where(Element.part == cl.id))}
    host = {d.element_id: d.needs_id for d in s.scalars(select(Dependency).where(Dependency.element_id.in_(list(parts) or [""])))}
    subs = list(s.scalars(select(Subnet)))
    for x in parts.values():
        if x.kind != "CVM" or (x.meta or {}).get("vnics") or not x.ips:
            continue
        node = parts.get(host.get(x.id, ""))
        ip = next((i for i, r in (x.roles or {}).items() if r == "CVM"), x.ips[0])
        sub = next((n for n in subs if net.is_v4(ip) and n.lo <= net.num(ip) <= n.hi), None)
        if node is None or not node.net or sub is None:
            continue
        x.meta = {**(x.meta or {}), "vnics": [{"nic": "eth0", "role": "CVM", "ip": ip, "subnet": sub.id, "vs": node.net[0]["name"]}]}


def run(c, pc: Element, got: dict, pick: set[str] | None = None, only_new: bool = False) -> list[dict]:
    """Each Nutanix cluster of what Prism answered: what would change, and what is noted.

    With pick None everything is undone; otherwise the clusters whose key is in pick are changed. Each cluster is checked and
    changed on its own: a problem stops that one only.
    """
    out = []
    for pcl in [x for x in got["clusters"] if not x["pc"]]:
        key = pcl["id"] or pcl["name"]
        r = {"key": key, "name": pcl["name"], "as": "", "state": "", "changes": [], "notes": [], "clash": [], "know": [], "problem": "", "done": False}
        sp = c.s.begin_nested()
        try:
            _one(c, pc, got, pcl, [h for h in got["hosts"] if h["cluster"] == pcl["id"]], r, only_new)
            keep = pick is not None and key in pick and r["state"] in ("new", "changes")
        except Stop as e:
            r["problem"], keep = e.message, False
        except ValidationError as e:
            x = e.errors()[0]
            r["problem"], keep = "Prism gave a value IT Factory cannot keep: " + " ".join(str(p) for p in x["loc"]) + ", " + x["msg"] + ".", False
        if keep:
            sp.commit()
            r["done"] = True
        else:
            sp.rollback()
        out.append(r)
    return out


def news(s, pc: Element, got: dict) -> list[str]:
    """What Prism has that Components has not, in words, without changing anything: for the automatic scan's line in Activity."""
    every = list(s.scalars(select(Element)))
    out = []
    for pcl in [x for x in got["clusters"] if not x["pc"]]:
        target = pc if got["kind"] == "pe" else _match(every, pcl["name"], pcl["ip"], pcl["id"])
        hosts = [h for h in got["hosts"] if h["cluster"] == pcl["id"]]
        if target is None:
            out.append(f"cluster {pcl['name']} ({len(hosts)} nodes)")
            continue
        parts = [e for e in every if e.part == target.id]
        miss = [h["name"] for h in hosts if not has(parts, h)]
        if miss:
            out.append(f"{target.name}: node{'s' * (len(miss) != 1)} " + ", ".join(miss[:8]))
    return out


class Auto:
    """A reading as the one who changes: what it does goes into Activity under the name of the scan, or of the admin who asked for it."""

    def __init__(self, s, who: str, ip: str = ""):
        self.s, self.me, self.ip = s, who, ip

    def audit(self, action: str, target: str = "", detail: str = "") -> None:
        """Write one line in Activity, as Ctx.audit does."""
        record(self.s, self.me, self.ip, action, target, detail)
