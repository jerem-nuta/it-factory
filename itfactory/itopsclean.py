"""2.5d, IT operations: Clean up, and the Delete of Subnets and VLANs.

Jerem, 18 December 19:43, about the policies and the recovery plans: "if it is inactive propose to delete things (globaly) and depending the
approval global policy"; and 19:32, about a subnet: "if we select the vlan, then we click on delete and it add a forbidden because some vms are
still used it and it asks where you want to remove it (from which prism central or prism element)".

- unused(): what nothing uses, on every Prism Central, from the last readings. A cluster whose VMs were never read says nothing. What another
  site needs is left out: a policy, a plan or a category that has VMs on any Prism Central (they are often there twice, once for each side of a
  recovery), the container that copies arrive in, what Kubernetes or NDB finds by its name, the subnets where clusters, nodes and CVMs have
  their addresses, and what Prism keeps for itself.
  **Never an inactive protection domain**: on the cluster that receives the copies it is the normal state, and its delete would delete them.
- clean(): several deletes in one change, each with the checks of Delete (itopsplan.py) now, and once more just before it is written. What
  something uses is left out, and said. One that fails does not stop the others. A subnet of IT Factory's own Network goes last.
- places(): where a subnet of Network is, to choose where to delete it.

Its approval is the one of IT operations: an option of each environment.
"""

import bisect
import datetime as dt
import ipaddress
import re

from sqlalchemy import select

from . import approval, cleanask, cleanowners, dr, itops, itopsplan, itopsvc, prism, security, vcenter
from .core import Ctx, Stop, get_setting
from .dr import n_of
from .itopsplan import WHAT, Lab, Plan, finds, some, words
from .tables import Element, IpAddress, PrismChange, Setting, Subnet, now

AHV = prism.NX["AHV"][0]
OWN_BOXES = ("selfservicecontainer", "nutanixmanagementshare")  # Prism's own containers, whatever they hold
# 2.6d: what a platform made for itself, whose disks are no VM's, so that they look empty here: msp-... for the Kubernetes under Objects and
# objects<hex> for the data of an object store (Jerem, 21 December 2026, 08:21 and 08:22: Prism Central refused to delete both, "referenced by a
# resource group"); Nutanix_<file server>_ctr and NTNX_<file server>_ctr for Nutanix Files (the second: Jerem, 23 December 2026, 21:56); and what Prism says is internal.
OWN_NAMES = re.compile(r"msp-.*|objects[0-9a-f]{16,}|(?:nutanix|ntnx)_.+_ctr")
REFUSED = dt.timedelta(days=30)  # so long a container that Prism Central refused to delete, "referenced by a resource group", is not offered again
MOST = 60  # deletes in one change
ANYWAY = "Take it off the list anyway"
KIND = WHAT | {"vg": "volume group", "group": "port group"}  # group, in vCenter: never listed by unused(), offered by the Delete of a subnet
NET_COLS = ("name", "cidr", "lo", "hi", "gw", "vlan", "who", "cloud", "groups", "person", "right", "envs", "els", "ranges", "aliases", "free", "stretch", "given", "recovers")


def _read(lab: Lab) -> set[str]:
    """The clusters whose VMs were all read: only there does "no VM" mean something."""
    return {k[4:] for k, part in lab.s.execute(select(Setting.key, Setting.value["part"].as_string()).where(Setting.key.like("vms:%"))) if not part}


def _cards(lab: Lab) -> dict[tuple, list[str]]:
    """(cluster, subnet name): the VMs with a card on it."""
    out: dict[tuple, list] = {}
    for _k, e, v in lab.vms_of():
        for name in {n.get("name") for n in lab.vm_nics(v)}:
            out.setdefault((e.id, name), []).append(v["n"])
    return out


def _refused(s) -> dict[str, tuple[dt.datetime, str]]:
    """2.7b: the containers that Prism Central refused to delete because something refers to them: {id: (when, its words)}.

    No reading says what a resource group holds, so its refusal is the only way to know (Jerem, 23 December 2026, 21:56, NTNX_FilesMH_ctr).
    """
    out: dict[str, tuple[dt.datetime, str]] = {}
    for x in s.scalars(select(PrismChange).where(PrismChange.kind.in_(("clean", "delete")), PrismChange.changed > now() - REFUSED).order_by(PrismChange.changed)):
        for st in x.steps or []:
            if st.get("what") == "container" and st.get("id"):
                if st.get("state") in ("failed", "later") and "referenced by" in (st.get("note") or ""):
                    out[st["id"]] = (x.changed, "a resource group uses it" if "resource group" in st["note"] else "something refers to it")
                else:
                    out.pop(st["id"], None)
    return out


def _arrivals(lab: Lab) -> set[tuple]:
    """(cluster, container) where the copies of a protected VM arrive: the container of the same name as the one it has."""
    by_name = {e.name.lower(): e for e in lab.cls}
    out = set()
    for e in lab.cls:
        pc, prot = lab.pc_of(e), (e.meta or {}).get("prot") or {}
        pps = [(set(p.get("cats") or []), [lab.by_ext[t] for t in p.get("to") or [] if t in lab.by_ext]) for p in (lab.pps(pc) if pc is not None else [])]
        pds = [(set(d.get("vms") or []), [by_name[t.lower()] for t in d.get("to") or [] if t.lower() in by_name]) for d in prot.get("pds") or []]
        for _k, _e, v in lab.vms_of(cl=e):
            to = [t for cats, ts in pps if cats & set(v.get("cats") or []) for t in ts] + [t for names, ts in pds if v["n"] in names for t in ts]
            out |= {(t.id, d[2]) for t in to for d in v.get("d") or [] if d[2]}
    return out


def unused(c: Ctx) -> dict:
    """What nothing uses: GET /api/itops/unused."""
    lab = Lab(c)
    read, rows = _read(lab), []

    def add(what: str, pc: Element, i: str, name: str, on: str, why: str, more: str = "", envs=(), cl: str = "", ref: str = "") -> None:
        """cl: the cluster that holds it; ref: how its own page names it (a Flow policy of Security)."""
        envs = sorted(set(envs) or {approval.NONE}, key=approval.ENVS.index)
        rows.append({"what": what, "pc": pc.id, "pcName": pc.name, "id": i, "name": name, "on": on, "why": why, "more": more, "envs": envs, "gate": approval.needs(c.s, envs), "cl": cl, "ref": ref})

    vms = lab.vms_of()
    cards, arrive = _cards(lab), _arrivals(lab)
    # subnets
    vlans: dict[str, dict] = {}  # VLAN: {cluster: its VMs on it}, the clusters of vCenter too
    for _k, e, v in vms:
        for vlan in {str(n.get("vlan") or "") for n in lab.vm_nics(v)} - {""}:
            vlans.setdefault(vlan, {}).setdefault(e.name, set()).add(v["n"])
    base = sorted(_num(a) for e in lab.w.els.values() if e.kind != "VM" for a in e.ips or [] if _num(a))
    home = {x.vlan: x for x in lab.subnets if x.vlan}

    def holds(n: dict) -> bool:
        """Clusters, nodes, CVMs or switches have their addresses in it: the management network, which needs no VM."""
        row = ipaddress.ip_network(n["cidr"], strict=False) if n.get("cidr") else None
        lo, hi = (int(row.network_address), int(row.broadcast_address)) if row is not None else (home[n["vlan"]].lo, home[n["vlan"]].hi) if n.get("vlan") in home else (1, 0)
        return bisect.bisect_left(base, lo) < bisect.bisect_right(base, hi)

    for pid, nets in lab.nets.items():
        for n in nets:
            e = lab.by_ext.get(n.get("cluster"))
            if n.get("type", "VLAN") != "VLAN" or n.get("ext") or e is None or e.id not in read or e.kind != AHV:
                continue
            if cards.get((e.id, n["name"])) or itopsplan._plan_uses(lab, lab.pcs[pid], n) or lab.by_name(e, "net", n["name"]) or holds(n):
                continue
            there = [f"{n_of(len(k), 'VM')} on {name}" for name, k in sorted((vlans.get(n.get("vlan")) or {}).items())]
            add("subnet", lab.pcs[pid], n["id"], n["name"], e.name, "No VM has a card on it" + (f" there (the same VLAN has {words(there)})" if there else ""),
                " · ".join(x for x in (f"VLAN {n['vlan']}" if n.get("vlan") else "no VLAN", n.get("cidr", "")) if x), lab.net_envs(n), e.id)
    # storage containers
    held = {(e.id, d[2]) for _k, e, v in vms for d in v.get("d") or [] if d[2]}
    # 2.6d (Jerem, 21 December 2026, 08:23: "can you check better if it used or not then ?"): a container is offered only when its size was read
    # and it holds nothing, and no volume group has a disk in it: the disks of Objects, NKP and NDB are in volume groups, not in VMs
    in_vgs = {(e.id, c) for e in lab.cls for g in lab.volumes.kept(e).get("rows") or [] for c in g.get("ctrs") or []}
    said, refused = _refused(lab.s), []
    for e in lab.cls:
        pc = lab.pc_of(e)
        for x in lab.boxes(e) if pc is not None and e.kind == AHV and e.id in read else []:
            own = x["name"].lower() in OWN_BOXES or OWN_NAMES.fullmatch(x["name"].lower()) or x.get("internal")
            if not x.get("id") or own or {(e.id, x["name"])} & (held | arrive) or (e.id, x["id"]) in in_vgs or lab.by_name(e, "box", x["name"]):
                continue
            if x.get("used") is None or x["used"] >= itopsplan.MIB:
                continue
            if x["id"] in said:
                refused.append({"name": x["name"], "on": e.name, "why": said[x["id"]][1], "at": said[x["id"]][0].isoformat(timespec="seconds")})
                continue
            add("container", pc, x["id"], x["name"], e.name, "Nothing in it: no VM disk, no volume group, no copy arriving", "empty", [lab.env(e)], e.id)
    # volume groups (2.5d): their data goes with them. Those IT Factory cannot be sure of are counted, and not offered
    unsure = []
    for e in lab.cls:
        pc = lab.pc_of(e)
        for g in lab.volumes.kept(e).get("rows") or [] if pc is not None and e.kind in prism.NX_KINDS else []:
            x = lab.volumes.look(e, g)
            if x["state"] == "free":
                add("vg", pc, g["id"], g["name"], e.name, "No VM and no iSCSI client is connected to it", itopsplan.size(g["size"]) if g.get("size") else "its size is not read", [lab.env(e)], e.id)
            elif x["state"] in ("k8s", "ask", "ndb"):
                unsure.append({"name": g["name"], "on": e.name, "why": x["why"], "state": x["state"]})
    # security policies
    busy = {x.name for x in lab.sec.pols.values() if x.mode in ("enforced", "monitor") and lab.guarded(x)}
    for x in lab.sec.pols.values():
        pc = lab.source_pc(x)
        if pc is None or x.kind == "quarantine" or security.unclassified_only(x) or x.name in busy or not (read & {e.id for e in lab.clusters_of(pc)}):
            continue
        saved = x.mode not in ("enforced", "monitor")
        add("policy", pc, x.ext, x.name, pc.name, "Only saved: not in Monitor, not in Enforce" if saved else "It secures no VM", f"secures {words(x.secures) or 'nothing'}",
            {lab.vm_env(e, v) for _k, e, v in lab.guarded(x)}, ref=x.id)
    # protection policies, the same one often on the two Prism Centrals of a pair
    pps = [(pc, x) for pc in lab.pcs.values() for x in lab.pps(pc)]
    covers = {k for _pc, x in pps for k in (x["id"], x["name"]) if any(set(x.get("cats") or []) & set(v.get("cats") or []) for _k, _e, v in vms)}
    for pc, x in pps:
        if not {x["id"], x["name"]} & covers and read & {e.id for e in lab.clusters_of(pc)}:
            add("protect", pc, x["id"], x["name"], pc.name, "It covers no VM", f"for {words(x.get('cats')) or 'no category'}")
    # recovery plans
    for at, x in lab.plans():
        if not dr.members(lab, x, []) and read & {e.id for e in lab.clusters_of(at)}:
            add("plan", at, x.get("id", ""), x["name"], at.name, "It starts no VM")
    # categories made by someone: those Prism comes with are not listed
    used = {t for _k, _e, v in vms for t in v.get("cats") or []} | {t for _pc, x in pps for t in x.get("cats") or []}
    used |= {t for _at, x in lab.plans() for s in x.get("stages") or [] for t in s.get("cats") or []} | {t for x in lab.sec.pols.values() for t in x.secures}
    used |= {t for rs in lab.sec.by_pol.values() for r in rs for t in [*(r.tier or []), *(k for e in [*r.src, *r.dst] for k in e.get("cats") or [])]}
    for pc in lab.pcs.values():
        own = set(lab.w.pc_part(pc, "cats").get("own") or [])
        for i, name in lab.cats(pc).items():
            if i in own and name not in used and not name.startswith((itopsplan.K8S_KEY, itopsplan.K8S_OLD)) and read & {e.id for e in lab.clusters_of(pc)}:
                add("category", pc, i, name, pc.name, "On no VM, and in no policy or plan")
    # the subnets of Network with no VM, no component and no address someone took: the page Subnets and VLANs marks them
    ips = sorted(filter(None, (_num(a) for a in [*(a for e in lab.w.els.values() for a in e.ips or []), *(a for _k, _e, v in vms for a in v.get("ips") or [])])))
    taken = set(c.s.scalars(select(IpAddress.subnet_id).where(IpAddress.owner != "")))
    busy_vlans = {n.get("vlan") for _k, _e, v in vms for n in lab.vm_nics(v)} - {"", None}
    idle = [x.id for x in lab.subnets if read and not x.free and x.id not in taken and x.vlan not in busy_vlans and bisect.bisect_left(ips, x.lo) == bisect.bisect_right(ips, x.hi)]
    order = ["subnet", "container", "vg", *[k for k in WHAT if k not in ("subnet", "container")]]
    rows.sort(key=lambda r: (order.index(r["what"]), r["name"].lower(), r["on"].lower()))
    own, said = cleanowners.Owners(lab), cleanask.states(c)  # 2.5g: Clean up by owner, each owner confirms first
    for r in rows:
        r["owner"] = own.of(r)
        r["ask"] = said.get(cleanask.key(r))
        r["mayNot"] = cleanask.may_delete(r, r["ask"])
    return {"rows": rows, "n": {k: sum(1 for r in rows if r["what"] == k) for k in order}, "most": MOST, "nets": idle, "unsure": unsure, "refused": refused,
            "read": [{"pc": pc.name, "at": ((pc.meta or {}).get("prism") or {}).get("at", "")} for pc in sorted(lab.pcs.values(), key=lambda x: x.name)]}


# ---------- where a subnet of Network is

def _where(lab: Lab, row: Subnet, cards: dict) -> list[dict]:
    """Each cluster that has it, under the Prism Central that deletes it there, with what still uses it."""
    out = []
    for pid, nets in lab.nets.items():
        for n in nets:
            e = lab.by_ext.get(n.get("cluster"))
            if n.get("type", "VLAN") != "VLAN" or not itops.same_net(n, row):
                continue
            here = cards.get((e.id, n["name"]), []) if e is not None else []
            plans = [q["name"] for _at, q, _az in itopsplan._plan_uses(lab, lab.pcs[pid], n)]
            by = lab.by_name(e, "net", n["name"]) if e is not None else []
            why = (f"{n_of(len(here), 'VM')} {'uses' if len(here) == 1 else 'use'} it" if here else f"the recovery plan {plans[0]} maps it" if plans else
                   finds(by) if by else "IT operations changes AHV clusters only" if e is not None and e.kind != AHV else "")
            out.append({"what": "subnet", "on": f"Prism Central {lab.pcs[pid].name}", "pc": pid, "pcName": lab.pcs[pid].name, "id": n["id"], "name": n["name"],
                        "cl": e.id if e is not None else "", "clName": e.name if e is not None else n.get("clname") or "", "vms": sorted(here, key=str.lower)[:200], "why": why})
    return sorted(out, key=lambda x: (x["pcName"].lower(), x["clName"].lower()))


def _groups(lab: Lab, row: Subnet, cards: dict) -> list[dict]:
    """The port groups with its VLAN in each vCenter that was read (2.5d). One on standard vSwitches is one place, with all its hosts."""
    out = []
    for vc in sorted((e for e in lab.w.els.values() if e.kind == "vCenter"), key=lambda e: e.name.lower()):
        mine = {e.id for e in lab.w.els.values() if (e.meta or {}).get("vc") == vc.id}
        for g in (get_setting(lab.s, vcenter.inv_key(vc), {}) or {}).get("pgs") or [] if row.vlan else []:
            if str(g.get("vlan")) != row.vlan:
                continue
            here = sorted({n for (cid, name), ns in cards.items() if cid in mine and name == g["name"] for n in ns}, key=str.lower)
            out.append({"what": "group", "pc": vc.id, "pcName": vc.name, "id": "|".join((g["kind"], g["sw"], g["name"])), "name": g["name"], "cl": "", "clName": f"{g['name']} on {g['sw']}",
                        "on": f"vCenter {vc.name}, {g['kind']} switch, {n_of(len(g.get('hosts') or []), 'host')}", "vms": here[:200],
                        "why": f"{n_of(len(here), 'VM')} {'uses' if len(here) == 1 else 'use'} it" if here else ""})
    return out


def _del_group(p: Plan, lab: Lab, vc: Element, i: str) -> tuple[str, str]:
    """A port group goes, on every host that has it: refused while a VM or an address of a host uses it."""
    kind, sw, name = (i.split("|", 2) + ["", ""])[:3]
    inv = get_setting(lab.s, vcenter.inv_key(vc), {}) or {}
    g = next((g for g in inv.get("pgs") or [] if (g["kind"], g["sw"], g["name"]) == (kind, sw, name)), None)
    if g is None:
        raise Stop(409, "This port group is not in the last reading of its vCenter any more.")
    ids = {h["id"]: h.get("cluster", "") for h in inv.get("hosts") or [] if h["name"] in set(g.get("hosts") or [])}
    cls = sorted({c for c in ids.values() if c})
    p.envs |= {lab.env(e) for e in lab.w.els.values() if (at := vcenter.cluster_in(lab.s, e)) is not None and at[0].id == vc.id and at[2]["id"] in cls} or {approval.NONE}
    got = p.ask_vc(vc, lambda v: {k: x for k, x in v.users(kind, name, int(g.get("vlan") or 0), sw).items() if k in ("vms", "vmks")})
    if got is not None:
        if got["vms"]:
            p.bad(f"In {vc.name}, {n_of(len(got['vms']), 'VM')} {'has' if len(got['vms']) == 1 else 'have'} a card on {name}: {some(got['vms'])}.")
        if got["vmks"]:
            p.bad(f"In {vc.name}, the hosts have an address on {name}: {some(got['vmks'])}.")
        if not got["vms"] and not got["vmks"]:
            p.ok(f"In {vc.name}, nothing has a card on {name}")
    p.step(f"Delete {name} in {vc.name}", f"VLAN {g.get('vlan') or 'none'}, on {sw} of {n_of(len(g.get('hosts') or []), 'host')}.", "groupgone", gate=True, pc="", vc=vc.id, what="group",
           kind=kind, sw=sw, name=name, vlan=str(g.get("vlan") or 0), cls=cls, where=vc.name)
    return name, vc.name


def _num(a) -> int:
    try:
        ip = ipaddress.ip_address(str(a))
        return int(ip) if ip.version == 4 else 0
    except ValueError:
        return 0


def _in(a: str, row: Subnet) -> bool:
    return row.lo <= _num(a) <= row.hi


def _users(lab: Lab, row: Subnet) -> list[str]:
    """The VMs with an address in it, on any cluster."""
    return sorted({v["n"] for _k, _e, v in lab.vms_of() if any(_in(a, row) for a in v.get("ips") or [])}, key=str.lower)


def places(c: Ctx, ids: list[str]) -> dict:
    """Where these subnets are: IT Factory, each cluster of each Prism Central, each port group of a vCenter: GET /api/itops/places."""
    lab = Lab(c)
    cards, rows = _cards(lab), []
    for row in sorted((x for x in lab.subnets if x.id in set(ids[:MOST])), key=lambda x: x.name.lower()):
        there = _where(lab, row, cards) + _groups(lab, row, cards)
        vms = sorted({n for x in there for n in x["vms"]} | set(_users(lab, row)), key=str.lower)
        taken = list(c.s.scalars(select(IpAddress).where(IpAddress.subnet_id == row.id)))
        rows.append({"id": row.id, "name": row.name, "cidr": row.cidr, "vlan": row.vlan, "vms": vms[:200], "nVms": len(vms), "places": there[:200],
                     "ips": len(taken), "hand": sum(1 for x in taken if x.owner)})
    if not rows:
        raise Stop(404, "These subnets do not exist any more.")
    return {"rows": rows, "acc": bool(itops.account(c.s)), "accVc": bool(itopsvc.account(c.s))}


# ---------- the change

def clean(c: Ctx, body: dict) -> Plan:
    """Several deletes in one change. items: [{"what", "pc", "id"}]; net: subnets of Network; anyway: those whose VMs stay."""
    lab = Lab(c)
    p = Plan(lab, "clean")
    items, nets = [x for x in body.get("items") or [] if isinstance(x, dict)], [str(x) for x in body.get("net") or []]
    if not items and not nets:
        raise Stop(400, "Tick at least one.")
    if len(items) + len(nets) > MOST:
        raise Stop(400, f"{MOST} at a time: untick some, and delete them after.")
    one, names, where, fine, out = len(items) + len(nets) == 1, [], [], 0, 0
    listed = {cleanask.key(r): r for r in unused(c)["rows"]} if items else {}  # 2.5g: what each owner said
    fns = {"subnet": itopsplan._del_subnet, "container": itopsplan._del_box, "policy": itopsplan._del_policy, "protect": itopsplan._del_protect, "plan": itopsplan._del_plan,
           "category": itopsplan._del_category, "vg": itopsplan._del_vg, "group": _del_group}
    for it in items:
        pc, fn = lab.pcs.get(str(it.get("pc"))), fns.get(str(it.get("what")))
        if it.get("what") == "group":
            pc = next((e for e in lab.w.els.values() if e.id == str(it.get("pc")) and e.kind == "vCenter"), None)
        if pc is None or fn is None:
            raise Stop(400, "Choose what to delete.")
        r = listed.get(f"{it.get('what')}|{it.get('pc')}|{it.get('id')}")
        if r is not None and r["mayNot"]:
            (p.bad if one else p.warn)(f"Left out, the {KIND[it['what']]} {r['name']} on {r['on']}: {r['mayNot']}.")
            out += 1
            continue
        if r is not None and (r.get("ask") or {}).get("st") == "late":
            p.warn(f"The {KIND[it['what']]} {r['name']}: {r['owner']['name']} did not answer {r['ask']['num']} by {r['ask']['due']}. It goes with your reason.")
        q = Plan(lab, "delete")
        try:
            name, on = fn(q, lab, pc, str(it.get("id") or ""))
        except Stop as x:
            p.warn(f"Left out: {x.message}")
            out += 1
            continue
        if q.errors:
            if one:
                for k, e in enumerate(sorted(q.errors, key=lambda x: "VM" not in x)):  # what uses it first
                    p.bad((f"The {KIND[it['what']]} {name} stays on {on}. " if not k else "") + e)
            else:
                p.warn(f"Left out, the {KIND[it['what']]} {name} on {on}: {q.errors[0]}")
            out += 1
            continue
        fine += 1
        p.checks += q.checks if one else [[k, f"{name} on {on}: {t}"] for k, t in q.checks if k == "warn"]
        for st in q.steps:
            p.steps.append(st | {"alone": True, "detail": f"{KIND[it['what']].capitalize()}. {st['detail']}" if st["do"] in ("delete", "groupgone") else st["detail"]})
        p.envs |= q.envs
        if it["what"] != "group":
            p.pcs.append(pc.id)
        names.append(name)
        where.append(on)
    if fine and not one:
        p.ok(f"{'All of them are' if not out else n_of(fine, 'thing') + (' is' if fine == 1 else ' are')} still there, and nothing uses {'them' if fine > 1 else 'it'}")
    for i in nets:
        _own(lab, p, i, {(str(x.get("pc")), str(x.get("id"))) for x in items}, bool(body.get("anyway")))
        row = next((x for x in lab.subnets if x.id == i), None)
        if row is not None and row.name not in names:
            names.append(row.name)
        where.append("IT Factory")
    if not p.steps and not p.errors:
        p.bad("Nothing is left to delete.")
    p.envs = p.envs or {approval.NONE}
    if not names:
        p.title = "Delete"
        return p.end()
    what = {str(x.get("what")) for x in items} | ({"subnet"} if nets else set())
    kinds = "subnet" if nets and what <= {"subnet", "group"} else KIND[next(iter(what))] if len(what) == 1 else "thing"
    many = len(dict.fromkeys(names))
    p.typed = names[0] if many == 1 else f"delete {many}"
    p.title = f"Delete the {kinds} {names[0]}" if many == 1 else f"Delete {n_of(many, kinds, kinds[:-1] + 'ies' if kinds.endswith('y') else '')}"
    p.place = words(dict.fromkeys(where))
    kept = "Their settings stay in the change: Create it again makes them again" if many > 1 else "Its settings stay in the change: Create it again makes the same one"
    if "vg" in what:  # their data is gone: an empty one of the same name would only mislead
        kept = f"The data of a volume group goes with it, and nothing can create it again. {kept.replace('Their', 'For the others, their')}" if what != {"vg"} else (
            "Their data goes with them, and nothing can create them again" if many > 1 else "Its data goes with it, and nothing can create it again")
    p.info = {"typed": p.typed, "many": many > 1, "kept": kept + "."}
    return p.end()


def _own(lab: Lab, p: Plan, i: str, going: set, anyway: bool) -> None:
    """A subnet of IT Factory's own Network, last: refused while VMs use it, unless it is said."""
    row = next((x for x in lab.subnets if x.id == i), None)
    if row is None:
        raise Stop(409, "This subnet is not in Network any more.")
    cards = _cards(lab)
    there = _where(lab, row, cards) + _groups(lab, row, cards)
    vms = sorted({n for x in there for n in x["vms"]} | set(_users(lab, row)), key=str.lower)
    if vms and not anyway:
        p.bad(f"{n_of(len(vms), 'VM')} {'uses' if len(vms) == 1 else 'use'} {row.name}: {some(vms)}. Move them first, or tick {ANYWAY}.")
    elif vms:
        p.warn(f"{n_of(len(vms), 'VM')} {'keeps' if len(vms) == 1 else 'keep'} running on {row.name}. IT Factory does not follow {'its' if len(vms) == 1 else 'their'} addresses there any more.")
    else:
        p.ok(f"No VM has an address in {row.name}")
    n = len(list(lab.s.scalars(select(IpAddress.ip).where(IpAddress.subnet_id == row.id))))
    if n:
        p.warn(f"{n_of(n, 'address', 'addresses')} taken in {row.name} {'goes' if n == 1 else 'go'} with it.")
    stay = [x for x in there if (x["pc"], x["id"]) not in going]
    if stay:
        p.note(f"{row.name} stays on {words(dict.fromkeys(x['pcName'] if x['what'] == 'group' else x['clName'] or x['pcName'] for x in stay))}. A reading does not bring it back here.")
    said = [row.cidr, f"VLAN {row.vlan}" if row.vlan else "", f"with {n_of(n, 'address', 'addresses')} taken" if n else ""]
    p.step(f"Delete {row.name} in IT Factory", ", ".join(x for x in said if x) + ".", "netgone", pc="", what="net", id=row.id, name=row.name, where="IT Factory")


def gone(s, i: str) -> dict:
    """The step of _own: the subnet leaves Network. Gives what makes it again."""
    row = s.get(Subnet, i)
    if row is None:
        return {"state": "exists", "detail": "It is gone already."}
    doc = {k: getattr(row, k) for k in NET_COLS} | {"id": row.id, "ips": [[x.ip, x.host, x.fqdn, x.fn, x.owner] for x in s.scalars(select(IpAddress).where(IpAddress.subnet_id == i))]}
    s.delete(row)
    s.commit()
    return {"state": "done", "detail": "It is out of Network.", "kept": doc}


def back(s, doc: dict) -> dict:
    """The subnet of Network again, with its addresses."""
    if s.scalars(select(Subnet).where(Subnet.cidr == doc["cidr"])).first() is not None:
        return {"state": "exists", "detail": f"{doc['cidr']} is in Network already."}
    over = next((x for x in s.scalars(select(Subnet)) if x.lo <= doc["hi"] and x.hi >= doc["lo"]), None)
    if over is not None:
        return {"state": "failed", "detail": f"{doc['cidr']} overlaps {over.name} ({over.cidr}), added since."}
    s.add(Subnet(id=doc["id"], **{k: doc[k] for k in NET_COLS if k in doc}))
    s.flush()
    s.add_all([IpAddress(subnet_id=doc["id"], ip=a, host=h, fqdn=f, fn=fn, owner=o) for a, h, f, fn, o in doc.get("ips") or []])
    s.commit()
    return {"state": "done", "detail": f"{doc['name']} is in Network again" + (f", with {n_of(len(doc['ips']), 'address', 'addresses')}" if doc.get("ips") else "") + "."}

