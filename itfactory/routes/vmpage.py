"""2.2, Dependency map: find a VM, the page of a VM, and VM traffic.

The VMs come from the last reading of each Prism Central (prism.keep_inventory), kept by cluster. The traffic comes from the
totals of Flow logs (flows.py): by hour, the last 24 hours, by pair of addresses, port, protocol, action and policy. Each
address is named after the VM that has it, else the component that has it; a VM is grouped by its AppType category.
Nobody sees the VMs of a cluster hidden from them, nor the traffic of an address of a hidden component.
"""

import ipaddress
import operator

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select, text

from ..answer import APIRouter
from .. import flows as flowlogs, prism, prismprojects, vmlists
from ..core import Ctx, Stop, admin, get_setting, signed_in
from ..state import hidden
from ..tables import Dependency, Element, Subnet, Team

router = APIRouter(prefix="/api")
HOURS = 24
MAX_ROWS = 20000  # pairs read from the totals; the largest first
FIND = 20
PAGE = 200  # VMs on one page of the list of every cluster


def _clusters(c: Ctx) -> dict[str, Element]:
    unseen = hidden(c)
    return {e.id: e for e in c.s.scalars(select(Element).where(Element.kind.in_((*prism.NX_KINDS, "VMware cluster")))) if e.id not in unseen}  # 2.5d: those of a vCenter too


def _vms(c: Ctx, cls: dict[str, Element]) -> list[tuple[Element, dict]]:
    """Every VM of the clusters this person sees, with its cluster."""
    out = []
    for cid, kept in vmlists.every(c.s).items():
        e = cls.get(cid)
        if e is not None:
            out += [(e, v) for v in kept.vms]
    return out


def _app(v: dict) -> str:
    return next((x.split(": ", 1)[1] for x in v.get("cats") or [] if x.startswith("AppType: ")), "")


@router.get("/vms/find")
def find(q: str = "", c: Ctx = Depends(signed_in)):
    """Open a VM: GET /api/vms/find?q=. By name, or the start of an address. Anyone, on the clusters they see."""
    q = q.strip().lower()[:80]
    if not q:
        return {"vms": []}
    hits = [(e, v) for e, v in _vms(c, _clusters(c)) if q in v["n"].lower() or any(a.startswith(q) for a in v.get("ips") or []) or any(q == t.lower() for t in v.get("ost") or [])]
    hits.sort(key=lambda x: (not x[1]["n"].lower().startswith(q), x[1]["n"].lower()))
    return {"vms": [{"cl": e.id, "clName": e.name, "id": v.get("id") or v["n"], "n": v["n"], "ips": (v.get("ips") or [])[:2], "p": v.get("p", "")} for e, v in hits[:FIND]],
            "more": max(0, len(hits) - FIND)}


def _sub(x: dict) -> str:
    """A subnet as the page Network names it: prod-web (VLAN 121)."""
    return f"{x.get('name', '')}{' (VLAN ' + str(x['vlan']) + ')' if x.get('vlan') else ''}"


GROUPS = {"subnet": lambda v: list(dict.fromkeys(_sub(x) for x in v.get("subs") or [])) or ["No subnet"], "system": lambda v: [(v.get("ost") or ["No system read"])[-1]],
          "project": lambda v: [v.get("pj") or "No project"], "owner": lambda v: [v.get("o") or "No owner"], "": lambda v: [""]}


@router.get("/vms")
def every_vm(q: str = "", by: str = "", page: int = 1, c: Ctx = Depends(signed_in)):
    """2.6a: the VMs of all the clusters, 200 at a time: GET /api/vms?q=&by=&page=. Anyone, on the clusters they see, as the list of one cluster.

    q: in the name, the addresses, the owner, the project, the system and the subnets. by: subnet, system, project or owner; a VM with two
    subnets is in both groups. The rows are in the order of the groups, then by name; the groups of this page come with their whole count.
    """
    if by not in GROUPS:
        raise Stop(400, "Group by: subnet, system, project or owner.")
    q, cls, key = q.strip().lower()[:80], _clusters(c), GROUPS[by]
    found, every, on, pcs, at = [], 0, 0, set(), []
    for cid, kept in vmlists.every(c.s).items():
        e = cls.get(cid)
        if e is None:
            continue
        every += len(kept.vms)
        if kept.vms:
            pcs.add(kept.value.get("pc") or "")
            at.append(kept.at)
        on_ = e.name.lower()
        if q:
            found += [(low, on_, i, e, v) for i, (v, low, words) in enumerate(zip(kept.vms, kept.low, kept.words, strict=True)) if q in words]
        else:
            found += [(low, on_, i, e, v) for i, (v, low) in enumerate(zip(kept.vms, kept.low, strict=True))]
    if by:
        rows = [(((g.startswith("No "), g.lower()), low, on_, i), g, e, v) for low, on_, i, e, v in found for g in key(v)]
        rows = [x[1:] for x in sorted(rows, key=operator.itemgetter(0))]
    else:
        rows = [("", e, v) for _low, _on, _i, e, v in sorted(found, key=operator.itemgetter(0, 1, 2))]
    pages = max(1, -(-len(rows) // PAGE))
    page = max(1, min(page, pages))
    here = rows[(page - 1) * PAGE:page * PAGE]
    groups: dict[str, dict] = {}
    if by:
        shown = {g for g, _e, _v in here}
        for g, _e, v in rows:
            if g in shown:
                x = groups.setdefault(g, {"name": g, "n": 0, "on": 0, "cidr": next((s.get("cidr", "") for s in v.get("subs") or [] if _sub(s) == g), "") if by == "subnet" else ""})
                x["n"] += 1
                x["on"] += v.get("p") == "ON"
    on = sum(1 for x in found if x[4].get("p") == "ON")
    return {"every": every, "found": len(found), "on": on, "rows": len(rows), "page": page, "pages": pages, "size": PAGE, "clusters": len(at), "sources": sorted(x for x in pcs if x),
            "oldest": min(at, default=""), "groups": list(groups.values()),
            "vms": [{"g": g, "cl": e.id, "clName": e.name, "id": v.get("id") or v["n"], "n": v["n"], "p": v.get("p", ""), "os": (v.get("ost") or [""])[-1], "ips": v.get("ips") or [],
                     "subs": [_sub(x) for x in v.get("subs") or []], "cpu": v.get("cpu") or 0, "mem": v.get("mem") or 0, "o": v.get("o", ""), "pj": v.get("pj", "")} for g, e, v in here]}


def _names(c: Ctx, cls: dict[str, Element]) -> dict[str, tuple[str, str, str, str, str]]:
    """Address -> (name, kind, cluster id, VM id, application) for every VM and component this person sees: the VMs first.

    The application of a VM is its AppType; a component is its own application, its kind said instead.
    """
    out: dict[str, tuple[str, str, str, str, str]] = {}
    unseen = hidden(c)
    for e in c.s.scalars(select(Element)):
        if e.id not in unseen:
            for a in e.ips or []:
                out.setdefault(str(a), (e.name, "component", e.id, "", e.kind or ""))
    for e, v in _vms(c, cls):
        for a in v.get("ips") or []:
            out[str(a)] = (v["n"], "vm", e.id, v.get("id") or v["n"], _app(v))
    return out


def _hidden_ips(c: Ctx) -> set[str]:
    unseen = hidden(c)
    if not unseen:
        return set()
    return {str(a) for e in c.s.scalars(select(Element).where(Element.id.in_(unseen))) for a in e.ips or []}


def _rows(c: Ctx, where: str = "", **args) -> list:
    try:
        return list(c.s.execute(text(f"SELECT src, dst, port, proto, action, policy, SUM(n) AS n FROM flow_hour WHERE at >= now() - make_interval(hours => :h) {where} "  # noqa: S608  fixed parts
                                     f"GROUP BY src, dst, port, proto, action, policy ORDER BY n DESC LIMIT {MAX_ROWS}"), {"h": HOURS, **args}))
    except Exception:  # noqa: BLE001  no table yet (an older database being moved): no traffic
        c.s.rollback()
        return []


def _port(proto: str, port: int) -> str:
    return f"{proto} {port}" if port else proto


@router.get("/clusters/{cluster_id}/vms/{vm_id}")
def vm(cluster_id: str, vm_id: str, c: Ctx = Depends(signed_in)):
    """The page of a VM: GET /api/clusters/{cluster_id}/vms/{vm_id}. Anyone who sees its cluster.

    Where it runs, its subnets (in Network when they are), what protects it, its traffic of the last 24 hours.
    """
    cls = _clusters(c)
    e = cls.get(cluster_id)
    if e is None:
        raise Stop(404, "This VM does not exist.")
    kept = vmlists.one(c.s, e.id).value
    v = next((x for x in kept.get("vms") or [] if (x.get("id") or x["n"]) == vm_id), None)
    if v is None:
        raise Stop(404, f"This VM is not in the last reading of its {'vCenter' if e.kind == 'VMware cluster' else 'Prism Central'}.")
    pc = c.s.get(Element, (e.meta or {}).get("pc") or "")
    # its subnets: each card, the subnet of Network that holds its address, given by the IPAM pool of the cluster or not
    subs = []
    nets = list(c.s.scalars(select(Subnet)))
    for k, n in enumerate(v.get("nics") or [{"name": s["name"], "vlan": s["vlan"], "cidr": s["cidr"], "type": s["type"], "ips": []} for s in v.get("subs") or []]):
        for a in n.get("ips") or [""]:
            sn = None
            try:
                ip = ipaddress.ip_address(a) if a else None
                sn = next((x for x in nets if ip and ip in ipaddress.ip_network(x.cidr, strict=False)), None) or \
                    next((x for x in nets if n.get("cidr") and x.cidr == n["cidr"]), None)
            except ValueError:
                pass
            pool = sn is not None and a and any(r.get("type") == "ipam" and r.get("el") == e.id and _in(a, r.get("from", ""), r.get("to", "")) for r in sn.ranges or [])
            subs.append({"nic": f"card {k + 1}", "ip": a, "as": n["name"], "vlan": n["vlan"] or (sn.vlan if sn else ""), "cidr": n["cidr"] or (sn.cidr if sn else ""),
                         "type": n.get("type", ""), "subnet": {"id": sn.id, "name": sn.name} if sn is not None else None,
                         "how": "" if not a else f"IPAM pool of {e.name}" if pool else "Static, or from a DHCP server"})
    # what protects it
    prot, pr = _prot(e, v), (e.meta or {}).get("prot") or {}
    # its traffic, both ways
    mine = [a for a in v.get("ips") or [] if a]
    flows: list[dict] = []
    if mine:
        names, unseen = _names(c, cls), _hidden_ips(c)
        for r in _rows(c, "AND (src = ANY(:ips) OR dst = ANY(:ips))", ips=mine):
            out = r.src in mine
            other = r.dst if out else r.src
            if other in unseen:
                continue
            nm = names.get(other)
            flows.append({"dir": "out" if out else "in", "ip": other, "name": nm[0] if nm else "", "kind": nm[1] if nm else "", "cl": nm[2] if nm else "",
                          "vm": nm[3] if nm else "", "app": nm[4] if nm else "", "p": _port(r.proto, r.port), "act": r.action, "pol": r.policy,
                          "n": int(r.n)})
    # 2.3a: the volume groups its disks are in, with their size and disks from the last reading of the cluster
    known = {g["name"]: g for g in (get_setting(c.s, prism.vgs_key(e), {}) or {}).get("rows") or []}
    vgs = [{"name": n, "size": known.get(n, {}).get("size") or 0, "disks": known.get(n, {}).get("disks") or 0}
           for n in dict.fromkeys(x[3] for x in v.get("d") or [] if len(x) > 3 and x[3])]
    # 2.5d: what NDB runs on it, with every name, for the admins and for those whose VM it is (as on the Dependency map)
    dbs: dict = {"databases": [], "dbservers": []}
    if c.is_admin or _own(c, v):
        from .. import ndb

        every, ref = ndb.Index(c.s, [(f"v:{x.id}:{y.get('id') or y['n']}", x, y) for x, y in _vms(c, cls)]), f"v:{e.id}:{v.get('id') or v['n']}"
        dbs = {"databases": every.databases(ref), "dbservers": every.servers(ref)}
    return {"vm": v, "cluster": {"id": e.id, "name": e.name, "kind": e.kind}, "vgs": vgs, **dbs,
            "pc": {"id": pc.id, "name": pc.name} if pc is not None and pc.id in {x.id for x in _visible(c, [pc])} else None,
            "at": kept.get("at", ""), "subnets": subs, "prot": prot, "protRead": bool(pr.get("pdsAt") or pr.get("ppsAt")), "flows": flows[:500], "hours": HOURS,
            "flowsOn": bool(flowlogs.statuses(c.s)),
            "noLogs": pc is not None and prismprojects.since_76(pc) and bool(prismprojects.inside([v]))}  # 2.6k: Prism Central 7.6 has hit logs outside projects only


def _own(c: Ctx, v: dict) -> bool:
    """The VM is this person's: its owner in Prism Central, or its project has the name of one of their teams (companymap.World.vm_own)."""
    from ..access import my_team_ids
    from ..companymap import login_of

    me, mine = login_of(c.me), my_team_ids(c)
    return (bool(me) and login_of(v.get("o", "")) == me) or str(v.get("pj") or "").lower() in {t.name.lower() for t in c.s.scalars(select(Team)) if t.id in mine}


def _prot(e: Element, v: dict) -> list[dict]:
    """The protection domains and policies of its cluster that cover a VM."""
    out, pr = [], (e.meta or {}).get("prot") or {}
    for d in pr.get("pds") or []:
        if v["n"] in d.get("vms", []):
            out.append({"kind": "Protection domain", "name": d["name"], "how": ", ".join(x for x in (d.get("every"), "to " + ", ".join(d["to"]) if d.get("to") else "") if x)})
    for p in pr.get("pps") or []:
        if set(p.get("cats") or []) & set(v.get("cats") or []):
            rpo = p.get("rpo")
            out.append({"kind": "Protection policy", "name": p["name"], "how": ", ".join(x for x in (
                f"RPO {_dur(rpo)}" if rpo else "", "to " + ", ".join(p["to"]) if p.get("to") else "", ", ".join(sorted(set(p["cats"]) & set(v["cats"])))) if x)})
    return out


def _card(e: Element, v: dict) -> dict:
    """2.3a: one VM in the card of its service (VM traffic): its disks, its cards and their subnets, protected or not."""
    disks = [x for x in v.get("d") or [] if not (len(x) > 3 and x[3])]
    nics = v.get("nics") or [{"name": s.get("name", ""), "vlan": s.get("vlan", "")} for s in v.get("subs") or []]
    return {"n": v["n"], "cl": e.id, "clName": e.name, "id": v.get("id") or v["n"], "disks": len(disks), "cap": sum(int(x[1] or 0) for x in disks),
            "nics": [{"nic": f"card {k + 1}", "sub": n.get("name", ""), "vlan": n.get("vlan", "")} for k, n in enumerate(nics)], "prot": bool(_prot(e, v))}


def _visible(c: Ctx, els: list[Element]) -> list[Element]:
    unseen = hidden(c)
    return [x for x in els if x.id not in unseen]


def _in(a: str, lo: str, hi: str) -> bool:
    try:
        return ipaddress.ip_address(lo) <= ipaddress.ip_address(a) <= ipaddress.ip_address(hi)
    except ValueError:
        return False


def _dur(sec: float) -> str:
    sec = int(sec)
    return "0 (synchronous)" if sec == 0 else f"{sec // 3600} h" if sec % 3600 == 0 else f"{sec // 60} min" if sec % 60 == 0 else f"{sec} s"


@router.get("/traffic")
def traffic(c: Ctx = Depends(signed_in)):
    """VM traffic: GET /api/traffic. Anyone. The last 24 hours of Flow logs, by group: the AppType of a VM, a component, or the address.

    Groups: {"id", "name", "kind" (app, component, vm, other), "n" addresses}. Flows: {"f", "t" groups, "p" ports, "n" connections,
    "act" actions, "pol" policies}.
    """
    cls = _clusters(c)
    unseen = _hidden_ips(c)
    groups: dict[str, dict] = {}
    of: dict[str, str] = {}
    unseen_els = hidden(c)
    for e in c.s.scalars(select(Element)):
        if e.id not in unseen_els:
            for a in e.ips or []:
                of.setdefault(str(a), "c:" + e.id)
                groups.setdefault("c:" + e.id, {"id": "c:" + e.id, "name": e.name, "kind": "component", "what": e.kind or "", "el": e.id, "n": 0})
    pcs = {x.id: x.name for x in c.s.scalars(select(Element).where(Element.kind == "Prism Central"))}
    for e, v in _vms(c, cls):
        app = _app(v)
        g = ("a:" + app) if app else ("v:" + (v.get("id") or v["n"]))
        x = groups.setdefault(g, {"id": g, "name": app or v["n"], "kind": "app" if app else "vm", "el": "" if app else e.id, "vm": "" if app else (v.get("id") or v["n"]), "n": 0,
                                  "vms": [], "cls": [], "pcs": []})
        if len(x["vms"]) < 200:  # 2.3a: the card of a service lists its VMs
            x["vms"].append(_card(e, v))
        if e.name not in x["cls"]:
            x["cls"].append(e.name)
        pc = pcs.get((e.meta or {}).get("pc") or "")
        if pc and pc not in x["pcs"]:
            x["pcs"].append(pc)
        for a in v.get("ips") or []:
            of[str(a)] = g
    pairs: dict[tuple[str, str], dict] = {}
    used: set[str] = set()
    for r in _rows(c):
        if r.src in unseen or r.dst in unseen:
            continue
        f, t = of.get(r.src) or "ip:" + r.src, of.get(r.dst) or "ip:" + r.dst
        for g, a in ((f, r.src), (t, r.dst)):
            if g.startswith("ip:") and g not in groups:
                groups[g] = {"id": g, "name": a, "kind": "other", "n": 0}
        used |= {f, t}
        x = pairs.setdefault((f, t), {"f": f, "t": t, "p": {}, "n": 0, "act": set(), "pol": set()})
        x["p"][_port(r.proto, r.port)] = x["p"].get(_port(r.proto, r.port), 0) + int(r.n)
        x["n"] += int(r.n)
        x["act"].add(r.action)
        if r.policy:
            x["pol"].add(r.policy)
    for g in groups.values():
        g["n"] = sum(1 for k in of.values() if k == g["id"]) or 1
    flows = [{"f": x["f"], "t": x["t"], "p": [k for k, _ in sorted(x["p"].items(), key=lambda kv: -kv[1])][:12], "n": x["n"], "act": sorted(x["act"]), "pol": sorted(x["pol"])[:6]}
             for x in sorted(pairs.values(), key=lambda x: -x["n"])][:2000]
    return {"hours": HOURS, "on": bool(flowlogs.statuses(c.s)), "groups": sorted((g for g in groups.values() if g["id"] in used), key=lambda g: g["name"].lower()),
            "flows": flows}


class MakeIn(BaseModel):
    """What the browser sends to POST /api/clusters/{cluster_id}/vms/components."""
    ids: list[str] = Field(default_factory=list, max_length=200)


@router.post("/clusters/{cluster_id}/vms/components")
def make_components(cluster_id: str, body: MakeIn, c: Ctx = Depends(admin)):
    """Make the VMs ticked components: POST /api/clusters/{cluster_id}/vms/components. Admins only.

    Each becomes a component of type VM, with its addresses, in the environment of its cluster, needing its cluster (it stops
    without it). Its addresses follow the VM at each reading of its Prism Central. A VM already a component, or whose name a
    component has, is left out and said.

    Activity: "VMs made components".
    """
    e = c.s.get(Element, cluster_id)
    if e is None or e.kind not in (*prism.NX_KINDS, "VMware cluster"):
        raise Stop(404, "This cluster does not exist.")
    kept = {(v.get("id") or v["n"]): v for v in vmlists.one(c.s, e.id).vms}
    made = {((x.meta or {}).get("vm") or {}).get("id") for x in c.s.scalars(select(Element).where(Element.kind == "VM"))}
    names = {x.name.lower() for x in c.s.scalars(select(Element))}
    done, skipped = [], []
    for i in dict.fromkeys(body.ids):
        v = kept.get(i)
        if v is None:
            continue
        if i in made or v["n"].lower() in names:
            skipped.append(v["n"])
            continue
        x = Element(name=v["n"][:80], kind="VM", descr=f"VM on {e.name}"[:300], env=e.env, fqdns=[], ips=(v.get("ips") or [])[:8],
                    meta={"vm": {"cl": e.id, "id": i} | ({"os": v["ost"]} if v.get("ost") else {})})
        c.s.add(x)
        c.s.flush()
        c.s.add(Dependency(element_id=x.id, needs_id=e.id, kind="stop"))
        names.add(v["n"].lower())
        done.append(v["n"])
    if not done:
        raise Stop(409, "Nothing to make: " + (", ".join(skipped) + " already " + ("is a component" if len(skipped) == 1 else "are components") if skipped else "tick VMs first") + ".")
    c.audit("VMs made components", e.name, ", ".join(done)[:3000] + (f"; left out, already components: {', '.join(skipped)}" if skipped else ""))
    return c.done(made=done, skipped=skipped)
