"""IT operations, New subnet (2.5a; written again in 2.5d after Jerem's test of 18 December, 20:40 to 20:45).

"first vlan has some limits (4094 I think). Seonc virtual switch is not listed and vmware is not listed too (vswitch standard and dvswitch)";
"But I need to add them in vs1"; "range is mandatory for nutanix ipam based subnet which is not mandatory, but vlan has some options also for
vpc that we need to select or activate also".

The choices of the window Create Subnet of Prism Central, for several clusters at once:
- addresses: IPAM (a range, a gateway, a pool or none) or nothing: then a name and a VLAN are enough;
- external connectivity for VPCs, with NAT or without: its range, its gateway and its pool are needed;
- VLAN basic networking or the network controller: what Prism Central has by default, or the one chosen;
- the virtual switch of each cluster.
And the clusters of vCenter: a port group on a standard vSwitch or on a distributed switch (itopsvc.py).

switches() gives the page what it lists as soon as it opens, without waiting for the form. Each step looks again just before it writes.
"""

import ipaddress
from concurrent.futures import ThreadPoolExecutor

import httpx
from sqlalchemy import select

from . import itops, itopsvc, prism, prismwrite, vcenter, web
from .core import Ctx, Stop
from .dr import n_of
from .itopsplan import NET_NAME, Lab, Plan, words
from .net import Refused
from .tables import Element, Subnet

AHV, ESX = prism.NX["AHV"][0], ("VMware cluster", prism.NX["ESXi"][0])


def _vcs(lab: Lab) -> list[tuple[Element, Element, dict, dict]]:
    """Each cluster on ESXi whose vCenter was read: (cluster, vCenter, its reading, the cluster in it)."""
    out = []
    for e in sorted(lab.w.els.values(), key=lambda e: e.name.lower()):
        if e.kind in ESX:
            at = vcenter.cluster_in(lab.s, e)
            if at is not None:
                out.append((e, *at))
    return out


def switches(c: Ctx) -> dict:
    """The virtual switches of every cluster: GET /api/itops/switches.

    AHV: asked to each Prism Central now. ESXi: from the last reading of its vCenter. A source that does not answer says why, on its clusters.
    """
    lab = Lab(c)
    out: dict[str, dict] = {}
    ahv = [e for e in lab.cls if e.kind == AHV and lab.pc_of(e) is not None and (e.meta or {}).get("ext")]
    by_pc: dict[str, list] = {}
    for e in ahv:
        by_pc.setdefault(lab.pc_of(e).id, []).append((e.id, e.name, e.meta["ext"]))

    def ask(pid: str) -> tuple[str, list | str]:
        from . import db

        try:
            with db.session() as s, itops.writer(s, pid) as get:
                return pid, prismwrite.switches(get, [ext for _i, _n, ext in by_pc[pid]])
        except (Refused, web.Refused) as e:
            return pid, str(e)
        except httpx.HTTPError as e:
            return pid, f"It does not answer. {web.why(e)}"

    with ThreadPoolExecutor(max_workers=8) as pool:
        for pid, got in pool.map(ask, by_pc):
            for i, name, ext in by_pc[pid]:
                if isinstance(got, str):
                    out[i] = {"switches": [], "err": f"{lab.pcs[pid].name}: {got}"}
                    continue
                mine = sorted((h for h in got if ext in h["clusters"]), key=lambda h: (not h["default"], h["name"]))
                out[i] = {"switches": [{"id": h["id"], "name": h["name"], "kind": "ahv", "default": h["default"]} for h in mine],
                          "err": "" if mine else f"{lab.pcs[pid].name} names no virtual switch for {name}: its default one is used."}
    vmware = []
    for e, vc, inv, cl in _vcs(lab):
        rows = vcenter.switches(inv, cl)
        busy: dict[str, int] = {}  # where its VMs are: the switch proposed first
        for _k, _e, v in lab.vms_of(cl=e):
            for n in v.get("nics") or []:
                busy[n.get("sw", "")] = busy.get(n.get("sw", ""), 0) + 1
        rows.sort(key=lambda x: (x["on"] < x["of"], -busy.get(x["name"], 0), x["kind"], x["name"].lower()))
        none = f"The reading of {vc.name} gave no switch for {cl['name']}" + (f": {inv['wsErr']}" if inv.get("wsErr") else ".")
        out[e.id] = {"switches": [x | {"default": k == 0} for k, x in enumerate(rows)], "err": "" if rows else none}
        vmware.append({"id": e.id, "name": e.name, "kind": e.kind, "vc": vc.id, "vcName": vc.name, "env": lab.env(e), "hosts": len(cl.get("hosts") or [])})
    alone = [{"id": e.id, "name": e.name, "kind": e.kind, "vc": "", "vcName": "", "env": lab.env(e), "hosts": 0}
             for e in sorted(lab.w.els.values(), key=lambda e: e.name.lower()) if e.kind in ESX and e.id not in out]
    return {"clusters": out, "vmware": sorted(vmware + alone, key=lambda x: x["name"].lower()), "accVc": bool(itopsvc.account(c.s))}


def _range(cidr: str) -> ipaddress.IPv4Network:
    try:
        n = ipaddress.ip_network(cidr)
        if n.version != 4 or not 16 <= n.prefixlen <= 30:  # the sizes Network takes
            raise ValueError
    except ValueError:
        raise Stop(400, "A range such as 10.68.45.0/25 (its first address, and its size from /16 to /30).") from None
    return n


def subnet(c: Ctx, body: dict) -> Plan:
    """A VLAN network on the clusters ticked, then in Network."""
    lab = Lab(c)
    p = Plan(lab, "subnet")
    name, vlan, cidr, gw = (str(body.get(k) or "").strip() for k in ("name", "vlan", "cidr", "gw"))
    ext, nat, adv = bool(body.get("ext")), bool(body.get("nat", True)), str(body.get("adv") or "")
    ipam = bool(body.get("ipam", True)) or ext  # VPCs go out by its addresses: they come from its pool
    if not NET_NAME.match(name) or len(name) > 40:
        raise Stop(400, "A name of 1 to 40 letters, digits, spaces, dots, dashes or underscores.")
    if not vlan.isdigit() or int(vlan) > 4094:
        raise Stop(400, "A VLAN from 1 to 4094, or 0 for the native VLAN (no tag).")
    if adv not in ("", "basic", "controller"):
        raise Stop(400, "Choose how the VLAN is managed.")
    if ext and adv == "basic":
        raise Stop(400, "External connectivity for VPCs is made by the network controller: not with VLAN basic networking.")
    vlan = str(int(vlan))
    tag = f"VLAN {vlan}" if vlan != "0" else "No tag (native VLAN)"
    if ipam and not cidr:
        raise Stop(400, "Give the range: the clusters give its addresses.")
    n = _range(cidr) if cidr else None

    def addr(text, what):
        try:
            a = ipaddress.ip_address(str(text).strip())
            if a not in n or not int(n.network_address) < int(a) < int(n.broadcast_address):
                raise ValueError
            return str(a)
        except ValueError:
            raise Stop(400, f"{what} must be an address of {cidr}.") from None

    if gw and n is None:
        raise Stop(400, "A gateway needs its range.")
    gw = addr(gw, "The gateway") if gw else ""
    if ipam and not gw:
        raise Stop(400, "Give the gateway: the clusters give it to the VMs with their address.")
    picked = body.get("clusters") or []
    if not picked:
        raise Stop(400, "Tick at least one cluster.")
    dns = [d for d in (str(x).strip() for x in body.get("dns") or []) if d][:4]
    for d in dns:
        try:
            ipaddress.IPv4Address(d)
        except ValueError:
            raise Stop(400, f"{d} is not the address of a DNS server.") from None
    same = over = None
    if n is not None:
        over = next((x for x in lab.subnets if x.cidr != cidr and x.lo <= int(n.broadcast_address) and x.hi >= int(n.network_address)), None)
        same = next((x for x in lab.subnets if x.cidr == cidr), None)
        if over is not None:
            p.bad(f"{cidr} overlaps {over.name} ({over.cidr}) in Network.")
        if same is not None and same.vlan and vlan != "0" and same.vlan != vlan:
            p.bad(f"Network has {cidr} ({same.name}) on VLAN {same.vlan}, not {vlan}.")
    pools, done, groups_ = [], [], {}
    at = {e.id: (vc, inv, cl) for e, vc, inv, cl in _vcs(lab)}
    for x in picked[:40]:
        e = lab.w.els.get(str(x.get("cl") or ""))
        if e is None:
            raise Stop(400, "Choose a cluster of Components.")
        p.envs.add(lab.env(e))
        if e.kind != AHV:
            _group(p, e, at.get(e.id), str(x.get("vs") or ""), groups_, ext)
            done.append({"cl": e.id, "name": e.name, "pool": None})
            continue
        e = lab.cluster(e.id)
        pc = lab.pc_of(e)
        pool, a, b = None, str(x.get("from") or "").strip(), str(x.get("to") or "").strip()
        if ipam and (a or b or ext):
            a, b = addr(a, f"The first address of the pool of {e.name}"), addr(b, f"The last address of the pool of {e.name}")
            lo, hi = int(ipaddress.ip_address(a)), int(ipaddress.ip_address(b))
            if lo > hi:
                raise Stop(400, f"The pool of {e.name} ends before it begins.")
            if gw and lo <= int(ipaddress.ip_address(gw)) <= hi:
                raise Stop(400, f"The gateway is inside the pool of {e.name}.")
            clash = next((m for q, r, m in pools if lo <= r and hi >= q), "")
            if clash and body.get("stretched", True):
                raise Stop(400, f"The pools of {clash} and {e.name} overlap: on the same VLAN, two VMs would get the same address.")
            pools.append((lo, hi, e.name))
            pool = [a, b]
        p.pcs.append(pc.id)
        vs = str(x.get("vs") or "")
        what = [tag, cidr if ipam else "", f"gateway {gw}" if gw and ipam else "",
                f"pool {pool[0]} to {pool[1]}" if pool else "no pool: an address is given by hand" if ipam else "without IPAM: the addresses are set in each VM",
                f"external connectivity for VPCs, {'with NAT' if nat else 'without NAT'}" if ext else "", {"basic": "VLAN basic networking", "controller": "network controller"}.get(adv, "")]
        given = {"cidr": cidr, "gw": gw, "dns": dns, "domain": str(body.get("domain") or "").strip()[:120]} if ipam else {"cidr": "", "gw": "", "dns": [], "domain": ""}
        st = p.step(f"Create {name} on {e.name}", ", ".join(t for t in what if t), "subnet", pc=pc.id, clExt=e.meta["ext"], clName=e.name, name=name, vlan=vlan, pool=pool, ipam=ipam, vs=vs,
                    ext=ext, nat=nat, adv=adv, **given)
        done.append({"cl": e.id, "name": e.name, "pool": pool})

        def look(get, e=e, vs=vs, st=st):
            hit = [h for h in prismwrite.find(get, "subnet", f"networkId eq {int(vlan)}", clusterReference=e.meta["ext"]) if str(h.get("subnetType") or "VLAN").upper() == "VLAN"]
            sw = [h for h in prismwrite.switches(get, [e.meta["ext"]]) if e.meta["ext"] in h["clusters"]]
            one = next((h for h in sw if h["id"] == vs), None) if vs else next((h for h in sw if h["default"]), None)
            if vs and one is None:
                p.bad(f"The virtual switch chosen is not on {e.name}.")
            on = [h for h in hit if one is None or str(h.get("virtualSwitchReference") or one["id"]) == one["id"]]  # the same VLAN on another virtual switch is another network
            if on:
                p.bad(f"{tag} is already on {e.name}{f' ({one["name"]})' if one else ''}, as {on[0].get('name')}. Same name on every cluster can rename it.")
            elif hit:
                p.warn(f"{tag} is on {e.name} too, as {hit[0].get('name')}, on another virtual switch.")
            if one is not None:
                st["detail"] = st["detail"] + f", on {one['name']}"
            return not on

        if p.ask(pc, look):
            p.ok(f"{tag} is free on {e.name}")
    for g in groups_.values():
        _look_group(p, g, name, int(vlan))
    _into_network(lab, p, body, same, over, name, vlan, cidr, gw, done, ext, nat)
    if len(pools) > 1 and body.get("stretched", True):
        p.ok("The pools do not overlap")
    if vlan != "0":
        p.warn(f"VLAN {vlan} must also be allowed on the switch ports of {words(x['name'] for x in done)}: IT Factory does not change the switches.")
    if ext and any(v.vlan == vlan for v in lab.subnets):
        p.warn(f"VLAN {vlan} is in Network already: an external network and a network with AHV IPAM on the same VLAN can give the same address twice.")
    p.title, p.place = f"Create the subnet {name}", words(x["name"] for x in done)
    return p.end()


def _group(p: Plan, e: Element, at, vs: str, groups: dict, ext: bool) -> None:
    """A cluster on ESXi, ticked: the port group of its step. Two clusters on the same distributed switch share one."""
    if ext:
        raise Stop(400, f"External connectivity for VPCs is for AHV clusters: untick {e.name}.")
    if at is None:
        raise Stop(400, f"{e.name} is in no vCenter that was read: add its vCenter in Components, and read it.")
    vc, inv, cl = at
    rows = vcenter.switches(inv, cl)
    sw = next((x for x in rows if x["id"] == vs), None) if vs else None
    if sw is None:
        raise Stop(400, f"Choose the switch of {e.name}: {words(x['name'] for x in rows) or 'none was read'}.")
    key = (vc.id, sw["id"]) if sw["kind"] == itopsvc.DVS else (vc.id, sw["id"], cl["id"])
    g = groups.setdefault(key, {"vc": vc, "kind": sw["kind"], "sw": sw["name"], "cls": [], "names": [], "of": 0})
    g["cls"].append(cl["id"])
    g["names"].append(e.name)
    g["of"] += sw["of"]


def _look_group(p: Plan, g: dict, name: str, vlan: int) -> None:
    """The step of a port group, checked now in its vCenter."""
    tag, std = f"VLAN {vlan}" if vlan else "no VLAN", g["kind"] == itopsvc.STD
    p.step(f"Create {name} on {words(g['names'])}", f"Port group, {tag}, on {g['sw']} of its {n_of(g['of'], 'host')}" if std else f"Distributed port group, {tag}, on {g['sw']}", "portgroup",
           vc=g["vc"].id, kind=g["kind"], sw=g["sw"], cls=g["cls"], clName=words(g["names"]), name=name, vlan=str(vlan))
    got = p.ask_vc(g["vc"], lambda v: v.look(g["kind"], g["sw"], g["cls"], name, vlan))
    if got is None:
        return
    for t in got["bad"]:
        p.bad(t)
    for t in got["warn"]:
        p.warn(t)
    if not got["bad"]:
        p.ok(f"{g['sw']} is on every host of {words(g['names'])}" if std else f"{g['sw']} takes a new port group for {words(g['names'])}")


def _into_network(lab: Lab, p: Plan, body: dict, same, over, name: str, vlan: str, cidr: str, gw: str, done: list, ext: bool, nat: bool) -> None:
    """The last step: what IT Factory keeps of it. A range: a subnet of Network. None: a name of its VLAN. For VPCs: an external network."""
    who = str(body.get("who") or "admins")
    if who not in ("all", "admins") and who not in lab.w.teams:
        raise Stop(400, "Choose who sees it in Network.")
    groups = []
    if who in lab.w.teams:
        from .tables import Team

        groups = list(lab.s.get(Team, who).groups or [])
    if ext:
        title, detail = "Add it to VPCs and overlay", f"The external network {name}, {cidr}, {'NAT' if nat else 'No-NAT'}"
    elif not cidr:
        title, detail = "Add its name to Network", f"VLAN {vlan} is {name} on {words(x['name'] for x in done)}: no range, so no addresses to take"
    elif same is None:
        title, detail = "Add it to Network", f"{name}, {cidr}, with the clusters above"
    else:
        title, detail = f"Complete {same.name} in Network", "The clusters above, their name and their pool"
    p.step(title, detail, "network", pc=p.pcs[0] if p.pcs else "", name=name, vlan=vlan if vlan != "0" else "", cidr=cidr, gw=gw, who="all" if who == "all" else "group", groups=groups, clusters=done,
           ext=ext, nat=nat)
    if cidr and same is None and over is None:
        p.ok(f"{cidr} overlaps no subnet of Network")


def keep_vlan(s, st: dict) -> dict:
    """A network with no range: the name of its VLAN on these clusters, as a reading keeps it (routes/inventory.py)."""
    from .core import get_setting, put_setting

    if not st["vlan"]:
        return {"state": "exists", "detail": "No VLAN and no range: nothing to keep in Network."}
    vlans = [{**v, "names": list(v.get("names") or [])} for v in get_setting(s, "vlans", {"list": []}).get("list") or []]
    one = next((v for v in vlans if v["vlan"] == st["vlan"]), None)
    names = [{"name": st["name"][:80], "clname": c["name"][:80], "cl": c["cl"]} for c in st["clusters"]]
    sub = s.scalars(select(Subnet).where(Subnet.vlan == st["vlan"])).first()
    if sub is not None:  # this VLAN has a range here already: it is this network, on more clusters
        sub.aliases = [*(sub.aliases or []), *[a for a in names if a not in (sub.aliases or [])]]
        sub.els = list(dict.fromkeys([*(sub.els or []), *[c["cl"] for c in st["clusters"]]]))
        s.commit()
        return {"state": "done", "detail": f"{sub.name} of Network ({sub.cidr}) is on these clusters too."}
    if one is None:
        one = {"vlan": st["vlan"], "names": []}
        vlans.append(one)
    one["names"] += [a for a in names if a not in one["names"]]
    put_setting(s, "vlans", {"list": sorted(vlans, key=lambda v: int(v["vlan"]))})
    s.commit()
    return {"state": "done", "detail": f"VLAN {st['vlan']} has the name {st['name']} in Network."}


def keep_external(s, st: dict) -> dict:
    """An external network for VPCs, as a reading adds it (adds.py)."""
    from .routes import vpcs
    from .tables import VpcExternal, new_id, now

    if any(x.name.lower() == st["name"].lower() for x in s.scalars(select(VpcExternal))):
        return {"state": "exists", "detail": f"{st['name']} is in VPCs and overlay already."}
    from .prism_import import Auto

    try:
        x = vpcs._external(Auto(s, "IT operations", ""), vpcs.ExternalIn(name=st["name"], cidr=st["cidr"], vlan=st["vlan"], nat=st["nat"]), "")
    except (Stop, ValueError) as e:
        return {"state": "later", "detail": f"It is in Prism Central, and not in VPCs and overlay: {e.message if isinstance(e, Stop) else 'its name or its range cannot be kept there.'}"}
    s.add(VpcExternal(id=new_id(), changed=now(), **x))
    s.commit()
    return {"state": "done", "detail": f"{st['name']} is in VPCs and overlay."}
