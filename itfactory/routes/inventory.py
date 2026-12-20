"""2.1: what Prism Central says runs on the clusters: the VMs of a cluster, and the subnets to add to Network.

The subnets: each Prism Central read keeps the subnets it has (prism.keep_inventory). From Prism, in Network, compares them with
Network, VLAN subnets only (a VPC subnet is not on a VLAN):
    new     a network Network has not: added as a subnet, with its VLAN, its gateway, its pool and the cluster it is on
    alias   a network Network has, under another name: the name it has on that cluster is added to the subnet
    vlan    a VLAN without addresses in Prism: kept as a name of that VLAN (setting "vlans")
    same    nothing to add
    clash   Network has it on another VLAN, or it overlaps another subnet: said, not offered
Nothing changes until an admin ticks the lines and adds them, or, from 2.5a, when its reading adds what it finds (adds.py), which also
compares the port groups of a vCenter this way.
"""

import ipaddress

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..answer import APIRouter
from .. import net, prism, vmlists
from ..core import Ctx, Stop, admin, get_setting, put_setting, signed_in
from ..state import hidden
from ..tables import Element, IpAddress, Setting, Subnet, new_id

router = APIRouter(prefix="/api")
NAME = 40  # as a subnet name in Network


@router.get("/clusters/{cluster_id}/vms")
def cluster_vms(cluster_id: str, c: Ctx = Depends(signed_in)):
    """The VMs of a cluster, as its Prism Central said at its last reading: GET /api/clusters/{cluster_id}/vms. Anyone who sees the cluster."""
    x = c.s.get(Element, cluster_id)
    if x is None or x.id in hidden(c):
        raise Stop(404, "This component does not exist.")
    got = vmlists.one(c.s, x.id).value
    return {"at": got.get("at", ""), "pc": got.get("pc", ""), "vms": got.get("vms") or []}


def _low(v: str) -> str:
    return (v or "").strip().lower()


def _vlan(v: str) -> str:
    """A VLAN as Network keeps it: 1 to 4094. VLAN 0 (untagged) is kept as no VLAN."""
    return v if v.isdigit() and 1 <= int(v) <= 4094 else ""


def _named(names: list[dict], name: str, clname: str) -> bool:
    return any(_low(a.get("name")) == _low(name) and (not a.get("clname") or not clname or _low(a["clname"]) == _low(clname)) for a in names)


def rows(s) -> list[dict]:
    """Every VLAN subnet of every Prism Central read, with what adding it would do."""
    every = list(s.scalars(select(Element)))
    clusters = [e for e in every if e.kind in prism.NX_KINDS]
    subnets = list(s.scalars(select(Subnet)))
    vlans = get_setting(s, "vlans", {"list": []}).get("list") or []
    out = []
    for pc in (e for e in every if e.kind == "Prism Central"):
        kept = get_setting(s, prism.nets_key(pc), {})
        for n in kept.get("nets") or []:
            if n.get("type") != "VLAN":
                continue
            clname = n.get("clname") or ""
            cl = next((e for e in clusters if _low(e.name) in (_low(clname), _low(clname).split(".")[0]) or _low(e.name).split(".")[0] == _low(clname)), None)
            r = {"key": f"{pc.id}|{n['id']}", "pc": pc.name, "name": n["name"], "vlan": n.get("vlan", ""), "cidr": n.get("cidr", ""), "gw": n.get("gw", ""),
                 "pool": n.get("pool") or [], "clname": cl.name if cl else clname, "cl": cl.id if cl else "", "at": kept.get("at", "")}
            r |= _what(r, subnets, vlans)
            out.append(r)
    order = {"new": 0, "alias": 1, "vlan": 2, "clash": 3, "same": 4}
    return sorted(out, key=lambda r: (order[r["state"]], int(r["vlan"] or 0), r["cidr"], _low(r["name"]), _low(r["clname"])))


def _what(r: dict, subnets: list[Subnet], vlans: list[dict]) -> dict:
    on, src = f" on {r['clname']}" if r["clname"] else "", r.get("src", "Prism")
    if not r["cidr"]:
        if not r["vlan"]:
            return {"state": "clash", "said": f"No VLAN and no addresses in {src}: nothing to add."}
        if any(x.vlan == r["vlan"] and (_low(x.name) == _low(r["name"]) or _named(x.aliases or [], r["name"], r["clname"])) for x in subnets) or \
                any(v["vlan"] == r["vlan"] and _named(v.get("names") or [], r["name"], r["clname"]) for v in vlans):
            return {"state": "same", "said": "Already in Network."}
        return {"state": "vlan", "said": f"VLAN {r['vlan']} only (no addresses in {src}): kept as the name of VLAN {r['vlan']}{on}."}
    n = ipaddress.ip_network(r["cidr"])
    same = next((x for x in subnets if x.cidr == r["cidr"]), None)
    v = _vlan(r["vlan"])
    if same is not None:
        if same.vlan and v and same.vlan != v:
            return {"state": "clash", "said": f"Network has {r['cidr']} ({same.name}) on VLAN {same.vlan}; {src} says VLAN {v}{on}. Check which is right.", "sid": same.id}
        if _low(same.name) == _low(r["name"]) or _named(same.aliases or [], r["name"], r["clname"]):
            return {"state": "same", "said": f"Already in Network ({same.name}).", "sid": same.id}
        return {"state": "alias", "said": f"Adds the name {r['name']}{on} to {same.name} ({r['cidr']}).", "sid": same.id}
    over = next((x for x in subnets if x.lo <= int(n.broadcast_address) and x.hi >= int(n.network_address)), None)
    if over is not None:
        return {"state": "clash", "said": f"Overlaps {over.name} ({over.cidr}) in Network.", "sid": over.id}
    parts = [f"VLAN {v}" if v else "no VLAN", f"gateway {r['gw']}" if r["gw"] else "no gateway"]
    parts += [f"pool {a}–{b}" for a, b in r["pool"][:2]]
    return {"state": "new", "said": f"New subnet: {', '.join(parts)}{', used on ' + r['clname'] if r['cl'] else ''}."}


@router.get("/prism-subnets")
def prism_subnets(c: Ctx = Depends(admin)):
    """The subnets Prism Central has, compared with Network: GET /api/prism-subnets. Admins only."""
    return {"rows": rows(c.s)}


class PickIn(BaseModel):
    """What the browser sends to POST /api/prism-subnets/add: the lines ticked."""
    keys: list[str] = Field(min_length=1, max_length=2000)


def _alias(r: dict) -> dict:
    return {"name": r["name"][:80], "clname": r["clname"][:80], "cl": r["cl"]}


def _pools(n, r: dict, ranges: list[dict], els: list[str]) -> list[dict]:
    """The pools of Prism's IPAM on this cluster: IPAM ranges of the cluster, or reserved when the cluster is not in Components.

    A pool that overlaps a range already there, or does not fit, is left out: the subnet or the name still comes.
    """
    out = list(ranges)
    for a, b in r["pool"]:
        one = {"id": new_id(), "type": "ipam" if r["cl"] else "reserved", "from": a, "to": b, "note": f"IPAM pool of Prism{' on ' + r['clname'] if r['clname'] else ''}"[:80],
               "el": r["cl"]}
        try:
            net.check_ranges(n, [*out, one], els)
            out.append(one)
        except net.Refused:
            pass
    return out


def _new(s, r: dict) -> Subnet:
    n = ipaddress.ip_network(r["cidr"])
    x = Subnet(id=new_id(), name=r["name"][:NAME].strip() or r["cidr"], cidr=str(n), lo=int(n.network_address), hi=int(n.broadcast_address), vlan=_vlan(r["vlan"]),
               who="all", groups=[], person="", right="take", envs=[], els=[r["cl"]] if r["cl"] else [], ranges=[], aliases=[_alias(r)] if r["clname"] else [])
    x.gw = r["gw"] if r["gw"] and net.is_v4(r["gw"]) and x.lo < net.num(r["gw"]) < x.hi else ""
    x.ranges = _pools(n, r, [], x.els)
    s.add(x)
    return x


def _take(s, made: list[Subnet], who: str) -> int:
    """2.5a: the addresses the components have in subnets just added are taken there, as a new cluster takes its own. Gives how many."""
    if not made:
        return 0
    s.flush()
    every = list(s.scalars(select(Element)))
    names, n = {e.id: e.name for e in every}, 0
    for e in every:
        for ip in e.ips or []:
            x = next((x for x in made if net.is_v4(ip) and x.lo < net.num(ip) < x.hi), None)
            if x is None or s.get(IpAddress, (x.id, ip)) is not None:
                continue
            what = [(e.roles or {}).get(ip) or e.kind, names.get(e.part or "", "")]
            s.add(IpAddress(subnet_id=x.id, ip=ip, host=e.name[:63], fqdn=(e.fqdns or [""])[0], fn=", ".join(w for w in what if w)[:60], owner=who))
            n += 1
    return n


def add_rows(s, who: str, todo: list[dict]) -> list[tuple[str, str]]:
    """Add these lines of rows(): [(its state, what was added)]. Each is compared again: two clusters with the same network make one subnet and a name."""
    subnets = list(s.scalars(select(Subnet)))
    kept = get_setting(s, "vlans", {"list": []}).get("list") or []
    vlans, made, done = [{**v, "names": list(v.get("names") or [])} for v in kept], [], []
    for r in todo:
        r = r | {"sid": ""} | _what(r, subnets, vlans)
        on = f" on {r['clname']}" if r["clname"] else ""
        if r["state"] == "new":
            x = _new(s, r)
            subnets.append(x)
            made.append(x)
            done.append(("new", f"{x.name} ({x.cidr}, VLAN {x.vlan or 'none'}) added"))
        elif r["state"] == "alias":
            x = next(x for x in subnets if x.id == r["sid"])
            x.aliases = [*(x.aliases or []), _alias(r)]
            if r["cl"] and r["cl"] not in x.els:
                x.els = [*x.els, r["cl"]]
            if r["pool"]:  # the IPAM pool it has on this cluster
                x.ranges = _pools(ipaddress.ip_network(x.cidr), r, x.ranges, x.els)
            done.append(("alias", f"{x.name}: name {r['name']}{on} added"))
        elif r["state"] == "same" and r["sid"] and r["cl"]:  # 2.5a: the same network, with the same name, on one more cluster
            x = next(x for x in subnets if x.id == r["sid"])
            if r["cl"] not in (x.els or []):
                x.els = [*(x.els or []), r["cl"]]
                done.append(("link", f"{x.name}: used{on}"))
            if r["pool"]:
                x.ranges = _pools(ipaddress.ip_network(x.cidr), r, x.ranges, x.els)
        elif r["state"] == "vlan":
            one = next((v for v in vlans if v["vlan"] == r["vlan"]), None)
            if one is None:
                one = {"vlan": r["vlan"], "names": []}
                vlans.append(one)
            one["names"] = [*one["names"], _alias(r)]
            done.append(("vlan", f"VLAN {r['vlan']}: name {r['name']}{on} added"))
    if any(k == "vlan" for k, _ in done):
        put_setting(s, "vlans", {"list": sorted(vlans, key=lambda v: int(v["vlan"]))})
    _take(s, made, who)
    s.flush()
    return done


@router.post("/prism-subnets/add")
def prism_subnets_add(body: PickIn, c: Ctx = Depends(admin)):
    """Add the lines ticked: POST /api/prism-subnets/add. Admins only.

    Activity: "Subnets added from Prism".
    """
    every = {r["key"]: r for r in rows(c.s)}
    done = [text for _state, text in add_rows(c.s, c.me, [every[k] for k in dict.fromkeys(body.keys) if k in every])]
    if not done:
        raise Stop(409, "Nothing to add: the lines ticked are already in Network, or need a check first.")
    c.audit("Subnets added from Prism", f"{len(done)} change(s)", "; ".join(done)[:3000])
    return c.done(added=len(done))


@router.delete("/subnets/{subnet_id}/aliases/{index}")
def remove_alias(subnet_id: str, index: int, c: Ctx = Depends(admin)):
    """Remove one name of a subnet on a cluster: DELETE /api/subnets/{subnet_id}/aliases/{index}. Admins only.

    Activity: "Subnet changed".
    """
    x = c.s.get(Subnet, subnet_id)
    if x is None or not 0 <= index < len(x.aliases or []):
        raise Stop(404, "This name is not there any more.")
    a = x.aliases[index]
    x.aliases = [y for i, y in enumerate(x.aliases) if i != index]
    c.audit("Subnet changed", x.name, f"name {a['name']}{' on ' + a['clname'] if a.get('clname') else ''} removed")
    return c.done()


@router.delete("/vlans/{vlan}")
def remove_vlan(vlan: str, c: Ctx = Depends(admin)):
    """Forget a VLAN kept without addresses: DELETE /api/vlans/{vlan}. Admins only.

    Activity: "VLAN removed".
    """
    row = c.s.get(Setting, "vlans")
    vl = (row.value if row else {}).get("list") or []
    if not any(v["vlan"] == vlan for v in vl):
        raise Stop(404, "This VLAN is not kept any more.")
    put_setting(c.s, "vlans", {"list": [v for v in vl if v["vlan"] != vlan]})
    c.audit("VLAN removed", f"VLAN {vlan}")
    return c.done()
