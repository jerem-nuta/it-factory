"""2.3c: Disaster recovery (Jerem, 16 December 13:07 to 14:34; built in 2.3c from 17 December 08:12).

Recovery plans between two Prism Centrals, read at each reading of Prism Central (prism._plans, v3). IT Factory:
- shows each plan with the VMs it starts and, for each subnet of those VMs, where it recovers: the same stretched subnet, the
  same VLAN and range on the recovery cluster, a subnet an admin paired once (Network, "recovers to"), or missing; and what
  Prism maps today. Then an admin writes what is missing, after looking at the steps (Check before running);
- takes requests for a new plan, or for VMs added to a plan, built from a category, existing or new (13:42), with a business
  justification (13:43). The request of a user always waits for an admin. The one of an admin is written at once, unless one of its
  VMs is in an environment where another admin approves: the option of IT operations, off at first (2.5c, approval.py; before, it
  always waited). Then IT Factory writes every step in Prism Central: the category value on both Prism Centrals, the category on
  the VMs, the protection policy, the missing subnets, the plan;
- lets the owner of a VM take it out of its plan, with a reason, without approval (13:44); an admin who takes out the VM of someone
  else follows the same option (2.5c), as Take VMs out of IT operations does. Only the category RecoveryPlan of the
  plan is taken off; when the plan starts its VMs by another category (AppType, which security policies use too), the plan first
  gets categories of its own, RecoveryPlan: <plan> (one per stage), put on its other VMs, so the VM keeps every category it has,
  its security policy and its copies (14:32).

The same addresses on the recovery site, to start (13:18): a missing subnet is created with the same VLAN, range and gateway,
and its test subnet with VLAN 3000 + its VLAN (a setting), the same range and no gateway (no route out of a test).
Every write is read first and sent with the ETag of Prism (prismdr.py), runs as a task, and goes to Activity.
"""

import contextvars
import re
import threading

from sqlalchemy import func, select

from . import approval, db, maywrite, ntnxapi, prism, prismdr, prismnet, prismprojects, tasks, web
from .automation import _account
from .companymap import World, starts
from .core import EMERGENCY, Ctx, Stop, get_setting, record
from .net import Refused
from .tables import DrRequest, Element, Subnet, now

SETTING = {"acc": "", "testBase": 3000}
NAME = re.compile(r"^[a-z0-9][a-z0-9-]{2,62}$")
VALUE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}$")
KEY = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,63}$")
NO_WRITER = "Choose the account that writes first (Disaster recovery, Settings): a vault account that may change categories, VMs and recovery plans."
OWN = "RecoveryPlan"  # the key of the categories that only recovery plans use
TIER_ORDER = ["db", "database", "data", "app", "application", "batch", "web", "front", "frontend"]
INLINE = False  # tests: the writes run in the request instead of a thread
ACCOUNT: contextvars.ContextVar = contextvars.ContextVar("the account that writes, when IT operations runs the step (2.5a)", default="")
STATES = {"stretched": "Exists, stretched (layer 2)", "same": "Exists, same VLAN and range", "paired": "Exists, paired by an admin",
          "differs": "Exists, gateway differs", "missing": "Missing: IT Factory creates it"}


def n_of(n: int, one: str, many: str = "") -> str:
    """1 VM, 3 VMs."""
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def setting(s) -> dict:
    """The settings of Disaster recovery: the vault account that writes, the first VLAN of test subnets."""
    return get_setting(s, "dr", SETTING)


def writer(s) -> str:
    """The vault account that writes: its own setting, else the one of IT operations (2.5a: chosen once for both)."""
    return setting(s).get("acc") or get_setting(s, "itops", {}).get("acc") or ""


def label(x: DrRequest) -> str:
    """How a request is shown: DR-0012."""
    return f"DR-{x.num:04d}"


class Lab:
    """What Disaster recovery reads, once per request, cut for the person (companymap.World)."""

    def __init__(self, c: Ctx):
        self.c, self.s, self.w = c, c.s, World(c)
        w = self.w
        self.pcs = {e.id: e for e in w.els.values() if e.kind == "Prism Central"}
        self.by_ext = {(e.meta or {}).get("ext"): e for e in w.els.values() if (e.meta or {}).get("ext")}
        self.cls = [e for e in w.els.values() if e.kind in prism.NX_KINDS]
        self.nets = {pid: get_setting(self.s, prism.nets_key(pid), {"nets": []}).get("nets") or [] for pid in self.pcs}
        self.subnets = list(self.s.scalars(select(Subnet)))
        self.cfg = setting(self.s)

    def pc_of(self, e: Element | None) -> Element | None:
        """The Prism Central of a cluster."""
        return self.pcs.get((e.meta or {}).get("pc", "")) if e is not None else None

    def clusters_of(self, pc: Element | None) -> list[Element]:
        """The Nutanix clusters of a Prism Central."""
        return [e for e in self.cls if pc is not None and (e.meta or {}).get("pc") == pc.id]

    def zone_pc(self, z: dict | None) -> Element | None:
        """The Prism Central of an availability zone: its uuid is the Prism Central's own, else one of its clusters tells."""
        if not z:
            return None
        e = self.by_ext.get(z.get("az"))
        if e is not None and e.kind == "Prism Central":
            return e
        return next((self.pc_of(self.by_ext[x]) for x in z.get("cls") or [] if x in self.by_ext), None)

    def plans(self) -> list[tuple[Element, dict]]:
        """Every recovery plan once (each Prism Central of a pair has a copy): the copy of the Prism Central where its VMs run."""
        seen, out = {}, []
        for pid, pc in sorted(self.pcs.items(), key=lambda x: x[1].name):
            for p in self.w.pc_part(pc, "plans").get("plans") or []:
                zones, prim = p.get("zones") or [], int(p.get("primary") or 0)
                src = self.zone_pc(zones[prim] if prim < len(zones) else None)
                k = p.get("id") or p["name"]
                if k in seen:
                    if src is not None and src.id == pid:  # the copy of its own Prism Central wins
                        out[seen[k]] = (pc, p)
                    continue
                seen[k] = len(out)
                out.append((pc, p))
        return out

    def vm_nics(self, v: dict) -> list[dict]:
        """The cards of a VM with their subnet (2.2 rows keep only the subnets)."""
        return v.get("nics") or [{"name": x.get("name", ""), "vlan": x.get("vlan", ""), "cidr": x.get("cidr", ""), "ips": []} for x in v.get("subs") or []]

    def network(self, cidr: str, vlan: str) -> Subnet | None:
        """The subnet of Network with this range, else this VLAN."""
        return next((x for x in self.subnets if cidr and x.cidr == cidr), None) or next((x for x in self.subnets if vlan and x.vlan == vlan), None)


def members(lab: Lab, p: dict, cls: list[Element]) -> list[tuple[Element, dict, int]]:
    """The VMs a recovery plan starts, on these clusters, with their stage: by one of the stage's categories, or by name."""
    ids, stages = {e.id for e in cls}, p.get("stages") or []
    out = []
    for cid, kept in lab.w.lists.items() if stages else ():
        if ids and cid not in ids:
            continue
        e = lab.w.els[cid]
        for v in kept.vms:
            for i, st in enumerate(stages):
                if starts(st, v) is not None:
                    out.append((e, v, i))
                    break
    return out


def in_prism(p: dict | None, src_az: str, name: str) -> dict | None:
    """What a plan maps a source network to today: {"net", "test"}, or None."""
    for pair in (p or {}).get("maps") or []:
        src = next((m for m in pair if m.get("az") == src_az), pair[0] if pair else None)
        dst = next((m for m in pair if m is not src), None)
        if src and dst and src.get("net") == name:
            return {"net": dst.get("net", ""), "test": dst.get("test", "")}
    return None


def mappings(lab: Lab, vms: list[tuple], dst_pc: Element | None, dst_cls: list[Element], p: dict | None = None, src_az: str = "", tests: bool = True) -> list[dict]:
    """For each subnet of these VMs on the source: where it recovers, its test subnet, and what Prism maps today.

    A subnet created on the recovery site keeps the IPAM pool it has on the source (the same addresses); with no pool on the
    source, it is a VLAN network whose VMs keep the addresses they set themselves.
    """
    src_nets = {x.get("name"): x for e, *_ in vms for x in lab.nets.get((lab.pc_of(e) or e).id, [])}
    rows: dict[str, dict] = {}
    for e, v, *_ in vms:
        for n in lab.vm_nics(v):
            if not n.get("name"):
                continue
            r = rows.setdefault(n["name"], {"name": n["name"], "vlan": str(n.get("vlan") or ""), "cidr": n.get("cidr", ""), "gw": "", "on": [], "vms": 0})
            r["vms"] += 1
            if e.name not in r["on"]:
                r["on"].append(e.name)
    exts = {(e.meta or {}).get("ext") for e in dst_cls} - {None, ""}
    rec_nets = [x for x in (lab.nets.get(dst_pc.id, []) if dst_pc else []) if not exts or x.get("cluster") in exts]
    base = int(lab.cfg.get("testBase") or 3000)
    out = []
    for r in sorted(rows.values(), key=lambda x: x["name"]):
        net = lab.network(r["cidr"], r["vlan"])
        r["gw"] = (net.gw if net else "") or r["gw"]
        dst_ids = {e.id for e in dst_cls}
        stretched = bool(net and (net.stretch or {}).get("on") and any(set(site.get("cls") or []) & dst_ids for site in (net.stretch or {}).get("sites") or []))
        hit = next((x for x in rec_nets if x.get("vlan") == r["vlan"] and x.get("cidr") == r["cidr"]), None)
        pair = (net.recovers or {}) if net else {}
        if stretched:
            how, rec = "stretched", (hit or {}).get("name") or r["name"]
        elif hit is not None:
            how, rec = ("same" if not r["gw"] or not hit.get("gw") or hit.get("gw") == r["gw"] else "differs"), hit["name"]
        elif pair.get("to") and any(x.get("name") == pair["to"] for x in rec_nets):
            how, rec = "paired", pair["to"]
        else:
            how, rec = "missing", r["name"]
        test = pair.get("test") or f"test-{rec}"
        tvlan = base + int(r["vlan"]) if r["vlan"].isdigit() and base + int(r["vlan"]) <= 4094 else None
        test_ok = any(x.get("name") == test for x in rec_nets)
        now_ = in_prism(p, src_az, r["name"]) if p is not None else None
        state = ("missing" if how == "missing" else "differs" if how == "differs" else
                 "prism" if p is not None and (now_ is None or now_["net"] != rec or (tests and now_.get("test") != test)) else "ok")
        pool = ((src_nets.get(r["name"]) or {}).get("pool") or [None])[0]
        r["gw"] = r["gw"] or (src_nets.get(r["name"]) or {}).get("gw", "")
        out.append(r | {"how": how, "howText": STATES[how], "rec": rec, "test": test, "testVlan": tvlan, "testOk": test_ok, "prism": now_, "state": state, "pool": pool})
    return out


def plan_view(lab: Lab, pc: Element, p: dict) -> dict:
    """One recovery plan: from, to, what it starts, its network mappings, and what IT Factory would write."""
    zones, prim = p.get("zones") or [], int(p.get("primary") or 0)
    sz = zones[prim] if prim < len(zones) else (zones[0] if zones else {})
    dz = next((z for i, z in enumerate(zones) if i != prim), None)
    src_pc, dst_pc = lab.zone_pc(sz) or pc, lab.zone_pc(dz)
    src_cls = [lab.by_ext[x] for x in sz.get("cls") or [] if x in lab.by_ext] or lab.clusters_of(src_pc)
    dst_cls = [lab.by_ext[x] for x in (dz or {}).get("cls") or [] if x in lab.by_ext] or lab.clusters_of(dst_pc)
    vms = members(lab, p, src_cls)
    maps = mappings(lab, vms, dst_pc, dst_cls, p, sz.get("az", ""))
    worst = next((s for s in ("missing", "differs", "prism") if any(m["state"] == s for m in maps)), "ok")
    return {"id": p.get("id", ""), "name": p["name"], "pc": pc.id, "from": src_pc.name if src_pc else "", "fromId": src_pc.id if src_pc else "",
            "to": dst_pc.name if dst_pc else "another Prism Central", "toId": dst_pc.id if dst_pc else "", "fromCls": [e.name for e in src_cls], "toCls": [e.name for e in dst_cls],
            "cats": sorted({c for st in p.get("stages") or [] for c in st.get("cats") or []}), "stages": [{"cats": st.get("cats") or [], "vms": [v["n"] for e, v, i in vms if i == k],
                                                                                                         "delay": st.get("delay", 0)} for k, st in enumerate(p.get("stages") or [])],
            "vms": len(vms), "maps": maps, "state": worst, "fix": fix_steps(maps, src_pc, dst_cls, p)}


def fix_steps(maps: list[dict], src_pc: Element | None, dst_cls: list[Element], p: dict) -> list[dict]:
    """What IT Factory writes so that a plan recovers every subnet: missing subnets and test subnets, then the network mappings."""
    out = []
    for m in maps:
        if m["how"] == "missing":
            for e in dst_cls:
                out.append({"what": "Create the subnet", "detail": f"{m['rec']} on {e.name}: VLAN {m['vlan']}, {m['cidr']}, gateway {m['gw'] or 'none'}, the same addresses",
                            "do": "subnet", "cl": e.id, "name": m["rec"], "vlan": m["vlan"], "cidr": m["cidr"], "gw": m["gw"], "pool": m["pool"]})
        if not m["testOk"] and m["testVlan"]:
            for e in dst_cls:
                out.append({"what": "Create the test subnet", "detail": f"{m['test']} on {e.name}: VLAN {m['testVlan']}, {m['cidr']}, no route out of the test",
                            "do": "subnet", "cl": e.id, "name": m["test"], "vlan": str(m["testVlan"]), "cidr": m["cidr"], "gw": "", "pool": m["pool"]})
    change = [m for m in maps if m["state"] in ("missing", "prism") or not m["testOk"]]
    if change and src_pc is not None and p.get("id"):
        out.append({"what": "Change the network mappings", "detail": f"{p['name']}: " + "; ".join(f"{m['name']} recovers to {m['rec']}, tests on {m['test']}" for m in change),
                    "do": "mappings", "pc": src_pc.id, "plan": p["id"], "maps": [{"src": m["name"], "rec": m["rec"], "test": m["test"]} for m in change]})
    return out


# ---------- who approves a request (2.5c)

def envs_of(lab: Lab, vms: list[dict]) -> list[str]:
    """The environments of the VMs of a request, from the last reading. A VM that is no longer there counts for its cluster."""
    out = set()
    for x in vms:
        e, v = lab.w.vms.get(f"v:{x['cl']}:{x['id']}") or (lab.w.els.get(x["cl"]), {})
        out.add(approval.vm_env(e, v))
    return sorted(out or {approval.NONE}, key=approval.ENVS.index)


def another(lab: Lab, vms: list[dict]) -> list[str]:
    """The environments of these VMs where another admin approves what admins do (IT operations, Settings). None: an admin writes it at once.

    It is about admins only: what a user asks waits for an admin in any case, and the page of a user does not name these environments.
    """
    return approval.where(lab.s, envs_of(lab, vms)) if lab.c.is_admin else []


def can_write(c: Ctx, who: str, on: list[str]) -> bool:
    """This person may have a request that waits written: an admin; where another admin approves, neither the asker nor the emergency account."""
    return c.is_admin and not (on and (who == c.me or c.me == EMERGENCY))


def to_answer(c: Ctx) -> int:
    """How many requests of other people wait for an admin: the number in the menu, as IT operations has one. Read with every page: no VM is read."""
    if not c.is_admin or (c.me == EMERGENCY and approval.where(c.s, approval.ENVS)):
        return 0
    return c.s.scalar(select(func.count()).select_from(DrRequest).where(DrRequest.st == "wait", DrRequest.who != c.me)) or 0


# ---------- what each person sees

def overview(c: Ctx, lab: Lab | None = None) -> dict:
    """Admins: the pairs of Prism Centrals, the counts, and what needs them."""
    lab = lab or Lab(c)
    plans = [plan_view(lab, pc, p) for pc, p in lab.plans()]
    in_plan = {(e.id, v.get("id") or v["n"]) for pc, p in lab.plans() for e, v, i in members(lab, p, [])}
    prot, bare = [], []
    for e, v in lab.w.vms.values():
        (prot if lab.w.protected(e, v) else bare).append((e, v))
    no_plan = [(e, v) for e, v in prot if (e.id, v.get("id") or v["n"]) not in in_plan]
    group = lambda rows: sorted({next((c.split(": ", 1)[1] for c in v.get("cats") or [] if c.startswith("AppType: ")), "") or f"project {v.get('pj') or 'none'}" for e, v in rows})  # noqa: E731
    pairs = {}
    for x in plans:
        pairs.setdefault((x["from"], x["to"]), []).append(x["name"])
    for e in lab.cls:
        for pp in ((e.meta or {}).get("prot") or {}).get("pps") or []:
            src = lab.pc_of(e)
            for t in pp.get("to") or []:
                dst = lab.pc_of(next((x for x in lab.cls if x.name == t), None))
                if src and dst and src.id != dst.id:
                    pairs.setdefault((src.name, dst.name), [])
    return {"pairs": [{"from": a, "to": b, "plans": v} for (a, b), v in sorted(pairs.items())], "inPlan": len(in_plan), "noPlan": len(no_plan),
            "noPlanApps": group(no_plan)[:12], "bare": len(bare), "bareApps": group(bare)[:12],
            "needs": [{"plan": x["name"], "id": x["id"], "pc": x["pc"], "state": x["state"], "why": why(x)} for x in plans if x["state"] != "ok"],
            "plans": plans}


def why(x: dict) -> str:
    """Why a plan needs an admin, in one sentence."""
    m = next((m for m in x["maps"] if m["state"] == x["state"]), None)
    if m is None:
        return ""
    if x["state"] == "missing":
        return f"{m['rec']} does not exist on {', '.join(x['toCls']) or 'the recovery cluster'}: a failover would leave {n_of(m['vms'], 'VM')} with no network."
    if x["state"] == "differs":
        return f"{m['rec']} has another gateway on {', '.join(x['toCls'])}: change it in Prism Central."
    return f"Prism maps {m['name']} to {(m['prism'] or {}).get('net') or 'nothing'}; IT Factory expects {m['rec']}" + (f" (tests on {m['test']})." if m.get("test") else ".")


def pairs_view(c: Ctx, lab: Lab | None = None) -> list[dict]:
    """Admins: each subnet of a protected VM, where it recovers (Network, recovers to)."""
    lab = lab or Lab(c)
    out, seen = [], set()
    for pc, p in lab.plans():
        x = plan_view(lab, pc, p)
        for m in x["maps"]:
            if m["name"] in seen:
                continue
            seen.add(m["name"])
            net = lab.network(m["cidr"], m["vlan"])
            out.append({k: m[k] for k in ("name", "vlan", "cidr", "gw", "how", "howText", "rec", "test", "testOk")} | {"to": x["to"], "toCls": x["toCls"], "subnet": net.id if net else ""})
    return sorted(out, key=lambda r: r["name"])


def mine(c: Ctx, lab: Lab | None = None) -> dict:
    """Everyone: their VMs, by AppType, with their protection and their plan; their requests; for admins, the requests to answer."""
    lab = lab or Lab(c)
    plan_of = {}
    for _pc, p in lab.plans():
        for e, v, i in members(lab, p, []):
            plan_of[(e.id, v.get("id") or v["n"])] = {"name": p["name"], "stage": i + 1, "by": ", ".join(sorted(set(v.get("cats") or []) & set(p["stages"][i].get("cats") or []))) or "by name"}
    apps: dict[str, list] = {}
    for e, v in lab.w.vms.values():
        if not lab.w.vm_own(v):
            continue
        app = next((x.split(": ", 1)[1] for x in v.get("cats") or [] if x.startswith("AppType: ")), "") or "No AppType"
        pc = lab.pc_of(e)
        apps.setdefault(app, []).append({"ref": f"v:{e.id}:{v.get('id') or v['n']}", "cl": e.id, "id": v.get("id") or v["n"], "n": v["n"], "on": e.name,
                                         "pc": pc.name if pc else "", "protected": lab.w.protected(e, v), "plan": plan_of.get((e.id, v.get("id") or v["n"])),
                                         "cats": v.get("cats") or [], "project": v.get("pj", "")})
    reqs = [view(lab, x) for x in c.s.scalars(select(DrRequest).order_by(DrRequest.at.desc()).limit(300)) if x.who == c.me or c.is_admin]
    return {"apps": [{"app": k, "vms": sorted(v, key=lambda x: x["n"])} for k, v in sorted(apps.items())], "requests": reqs}


def view(lab: Lab, x: DrRequest) -> dict:
    """A request, for the page. While it waits: where another admin approves it (on), and whether this person may have it written."""
    on = another(lab, x.vms) if x.st == "wait" else []
    return {"id": x.id, "num": label(x), "kind": x.kind, "who": x.who, "whoName": x.who_name, "plan": x.plan, "pc": x.pc, "toPc": x.to_pc, "toCls": x.to_cls, "cat": x.cat,
            "vms": x.vms, "order": x.order, "tests": x.tests, "policy": x.policy, "why": x.why, "st": x.st, "by": x.by, "reason": x.reason, "steps": x.steps,
            "mine": x.who == lab.c.me, "on": on, "canWrite": x.st == "wait" and can_write(lab.c, x.who, on),
            "at": x.at.isoformat(timespec="seconds"), "changed": x.changed.isoformat(timespec="seconds")}


def form(c: Ctx, lab: Lab | None = None) -> dict:
    """What the request form offers: the Prism Centrals and their clusters, the categories the VMs have, the protection policies, the plans."""
    lab = lab or Lab(c)
    keys: dict[str, set] = {}
    for _e, v in lab.w.vms.values():
        for k in v.get("cats") or []:
            a, _, b = k.partition(": ")
            keys.setdefault(a, set()).add(b)
    pps = {}
    for e in lab.cls:
        pc = lab.pc_of(e)
        for pp in ((e.meta or {}).get("prot") or {}).get("pps") or []:
            if pc is not None:
                pps.setdefault(pc.id, {})[pp["name"]] = {"name": pp["name"], "rpo": pp.get("rpo"), "to": pp.get("to") or [], "cats": pp.get("cats") or []}
    used = {}
    for _pc, p in lab.plans():
        for st in p.get("stages") or []:
            for k in st.get("cats") or []:
                used[k] = p["name"]
    return {"pcs": [{"id": pc.id, "name": pc.name, "clusters": [{"id": e.id, "name": e.name} for e in lab.clusters_of(pc)]} for pc in sorted(lab.pcs.values(), key=lambda x: x.name)],
            "cats": {k: sorted(v) for k, v in sorted(keys.items())}, "security": ["AppType", "AppTier"], "pps": {k: list(v.values()) for k, v in pps.items()},
            "plans": [{"id": p.get("id", ""), "name": p["name"], "pc": pc.id} for pc, p in lab.plans()], "inPlan": used,
            "acc": bool(writer(lab.s)), "testBase": int(lab.cfg.get("testBase") or 3000)}


def everything(c: Ctx) -> dict:
    """GET /api/dr."""
    lab = Lab(c)  # 2.6a: read once for the four parts of the page
    out = {"admin": c.is_admin, "mine": mine(c, lab), "form": form(c, lab)}
    if c.is_admin:
        out |= {"overview": overview(c, lab), "pairs": pairs_view(c, lab),
                "settings": {k: v for k, v in setting(c.s).items() if k in SETTING} | {"on": approval.where(c.s, approval.ENVS), "emergency": c.me == EMERGENCY}}
    return out


# ---------- requests

def _stages(key: str, value: str, name: str, vms: list[tuple], order: str) -> list[dict]:
    """The stages of a new plan: by AppTier when its VMs have several (db first, web last), else one stage with the category chosen.

    With several stages, each has a category of its own, such as RecoveryPlan: rp-payroll DB (2.5a). Before, a stage gave two categories
    together, the plan's and AppTier: Nutanix does not say what it does then, and a VM could not leave its plan without leaving its tier.
    """
    tiers: dict[str, list] = {}
    for _e, v in vms:
        tiers.setdefault(next((x.split(": ", 1)[1] for x in v.get("cats") or [] if x.startswith("AppTier: ")), ""), []).append(v)
    if order != "tier" or len(tiers) < 2:
        return [{"cats": {key: value}, "vms": [v["n"] for _e, v in vms], "ids": [v.get("id") or v["n"] for _e, v in vms]}]
    out = []
    for t in sorted(tiers, key=lambda t: (t == "", TIER_ORDER.index(t.lower()) if t.lower() in TIER_ORDER else 50, t)):  # no tier: last
        mine = f"{name} {t}".strip()
        if not VALUE.match(mine):
            raise Stop(400, f"Choose a shorter name for the plan: each stage gets a category of its own, such as {OWN}: {mine}, of 64 characters at most.")
        out.append({"cats": {OWN: mine}, "tier": t, "vms": [v["n"] for v in tiers[t]], "ids": [v.get("id") or v["n"] for v in tiers[t]]})
    return out


def check(lab: Lab, kind: str, body: dict, who_admin: bool) -> dict:
    """The request, checked: gives what will be written. Raises Stop with the problem in plain words."""
    w = lab.w
    pc, to_pc = lab.pcs.get(body["pc"]), lab.pcs.get(body.get("toPc", ""))
    if pc is None:
        raise Stop(400, "Choose the Prism Central where the VMs run.")
    plan = None
    if kind == "add":
        plan = next(((x, p) for x, p in lab.plans() if p.get("id") == body.get("planId")), None)
        if plan is None:
            raise Stop(400, "This recovery plan is not in the last reading of its Prism Central.")
        pv = plan_view(lab, plan[0], plan[1])
        to_pc = lab.pcs.get(pv["toId"]) or to_pc
        name = plan[1]["name"]
    else:
        name = body.get("plan", "").strip()
        if not NAME.match(name):
            raise Stop(400, "A name of 3 to 63 small letters, digits or dashes, such as rp-payroll.")
        if any(p["name"] == name for x, p in lab.plans()):
            raise Stop(400, f"A recovery plan named {name} exists already: add VMs to it instead.")
    if to_pc is None or to_pc.id == pc.id:
        raise Stop(400, "Choose another Prism Central for recovery.")
    to_cls = [lab.w.els[x] for x in body.get("toCls") or [] if x in lab.w.els and lab.pc_of(lab.w.els[x]) is to_pc]
    if not to_cls:
        raise Stop(400, "Tick at least one recovery cluster.")
    cat = body.get("cat") or {}
    key, value = str(cat.get("key") or "").strip(), str(cat.get("value") or "").strip()
    if not KEY.match(key) or not VALUE.match(value):
        raise Stop(400, "Give the category a key and a value: letters, digits, spaces, dots, dashes.")
    vms = []
    for x in body.get("vms") or []:
        found = w.vms.get(f"v:{x.get('cl')}:{x.get('id')}")
        if found is None:
            raise Stop(400, "A VM chosen is not in the last reading of its Prism Central.")
        e, v = found
        if not w.vm_mine(v):
            raise Stop(403, f"{v['n']} is not yours: ask its owner, or an admin.")
        if lab.pc_of(e) is not pc:
            raise Stop(400, f"{v['n']} does not run on {pc.name}.")
        vms.append((e, v))
    if not vms:
        raise Stop(400, "No VM is chosen.")
    if why := prismprojects.refused(pc, [v for _e, v in vms], "plan"):
        raise Stop(400, why)
    used = {}
    for _x, p in lab.plans():
        for e, v, _i in members(lab, p, []):
            used[(e.id, v.get("id") or v["n"])] = p["name"]
    taken = [f"{v['n']} ({used[(e.id, v.get('id') or v['n'])]})" for e, v in vms if used.get((e.id, v.get("id") or v["n"])) not in (None, name)]
    if taken:
        raise Stop(400, "A VM is in one recovery plan at most: " + ", ".join(taken) + ".")
    known = any(f"{key}: {value}" in (v.get("cats") or []) for e, v in w.vms.values())
    new = bool(cat.get("new")) and not known
    return {"pc": pc, "to_pc": to_pc, "to_cls": to_cls, "key": key, "value": value, "new": new, "vms": vms, "name": name, "plan": plan}


def _rows(vms: list[tuple]) -> list[dict]:
    return [{"cl": e.id, "id": v.get("id") or v["n"], "n": v["n"]} for e, v in vms]


def preview(c: Ctx, kind: str, body: dict) -> dict:
    """What a request would write, checked, with nothing kept (the last step of the form), and who approves it."""
    lab = Lab(c)
    x = check(lab, kind, body, c.is_admin)
    rows = _rows(x["vms"])
    on = another(lab, rows)
    return {"steps": plan_steps(lab, x, str(body.get("policy") or "")[:80], bool(body.get("tests", True)), body.get("order")),
            "envs": envs_of(lab, rows), "on": on, "now": c.is_admin and not on, "others": approval.approvers(c.s, c.me) if c.is_admin and on else []}


def _someone(c: Ctx, on: list[str]) -> None:
    """Where another admin approves, there must be one."""
    if c.is_admin and on and not approval.approvers(c.s, c.me):
        raise Stop(409, "No other admin has signed in yet: nobody can approve this request. Ask another admin to sign in once.")


def _who_approves(c: Ctx, on: list[str]) -> str:
    """For Activity, when a request is asked."""
    return "an admin approves" if not c.is_admin else f"another admin approves {approval.said(on)}" if on else "no approval needed"


def ask(c: Ctx, kind: str, body: dict) -> DrRequest:
    """A new plan, or VMs added to one: checked and kept. An admin's is written at once where nobody else approves; the others wait."""
    lab = Lab(c)
    x = check(lab, kind, body, c.is_admin)
    why = " ".join(str(body.get("why") or "").split())[:2000]
    if len(why) < 10:
        raise Stop(400, "Say why, for the business: what stops, for whom, if this application does not start on the other site.")
    policy = str(body.get("policy") or "")[:80]
    rows = _rows(x["vms"])
    on = another(lab, rows)
    _someone(c, on)
    num = (c.s.scalar(select(func.max(DrRequest.num))) or 0) + 1
    r = DrRequest(num=num, kind=kind, who=c.me, who_name=c.name, plan=x["name"], plan_id=(x["plan"][1].get("id", "") if x["plan"] else ""), pc=x["pc"].id,
                  to_pc=x["to_pc"].id, to_cls=[e.id for e in x["to_cls"]], cat={"key": x["key"], "value": x["value"], "new": x["new"]},
                  vms=rows, order="all" if body.get("order") == "all" else "tier",
                  tests=bool(body.get("tests", True)), policy=policy, why=why, st="wait", reason="", by="", steps=plan_steps(lab, x, policy, bool(body.get("tests", True)), body.get("order")))
    c.s.add(r)
    c.s.flush()
    c.audit("Recovery plan asked", f"{label(r)}: {r.plan}",
            f"{'new plan' if kind == 'new' else 'VMs added'}, {x['key']}: {x['value']}, {n_of(len(x['vms']), 'VM')}, to {x['to_pc'].name}; {_who_approves(c, on)}")
    if c.is_admin and not on:
        start(c, r)
    return r


def plan_steps(lab: Lab, x: dict, policy: str, tests: bool, order) -> list[dict]:
    """What will be written for a request, in order."""
    key, value, pc, to_pc = x["key"], x["value"], x["pc"], x["to_pc"]
    cat = f"{key}: {value}"
    out = []
    stages = _stages(key, value, x["name"], x["vms"], order) if x["plan"] is None else []
    own = [st["cats"][OWN] for st in stages] if len(stages) > 1 else []  # the category of each stage
    alone = bool(own) and key == OWN  # they take the place of the one chosen
    if x["new"] and not alone:
        out.append({"what": "Create the category value", "detail": f"{cat} on {pc.name} and {to_pc.name}", "do": "category", "pcs": [pc.id, to_pc.id], "key": key, "value": value})
    lack = [(e, v) for e, v in x["vms"] if cat not in (v.get("cats") or [])]
    if lack and not alone:
        out.append({"what": "Add the category to the VMs", "detail": f"{cat} on {', '.join(v['n'] for e, v in lack)} (each VM read first, then changed with its ETag)",
                    "do": "vmcats", "pc": pc.id, "key": key, "value": value, "vms": [v.get("id") or v["n"] for e, v in lack]})
    if own:
        out.append({"what": "Create the category of each stage", "detail": f"{OWN}: {', '.join(own)} on {pc.name} and {to_pc.name}", "do": "category", "pcs": [pc.id, to_pc.id],
                    "key": OWN, "value": own[0], "values": own})
        who = "; ".join(f"{OWN}: {v} on {', '.join(st['vms'])}" for v, st in zip(own, stages, strict=True))
        out.append({"what": "Give each VM its stage", "detail": f"{who} (each VM read first, then changed with its ETag)",
                    "do": "vmcats", "pc": pc.id, "key": OWN, "value": own[0], "vms": [i for st in stages for i in st["ids"]],
                    "groups": [{"value": v, "vms": st["ids"]} for v, st in zip(own, stages, strict=True)]})
    bare = [v["n"] for e, v in x["vms"] if not lab.w.protected(e, v)]
    if bare and policy:
        by = [f"{OWN}: {v}" for v in own] if alone else [cat]
        out.append({"what": "Protect the VMs", "detail": f"add {', '.join(by)} to the protection policy {policy}; the first copy of {n_of(len(bare), 'VM')} starts then", "do": "protect", "pc": pc.id,
                    "policy": policy, "key": key, "value": own[0] if alone else value} | ({"values": own} if alone else {}))
    src_az = ""
    if x["plan"]:
        p = x["plan"][1]
        zones, prim = p.get("zones") or [], int(p.get("primary") or 0)
        src_az = (zones[prim] if prim < len(zones) else {}).get("az", "")
    maps = mappings(lab, [(e, v) for e, v in x["vms"]], to_pc, x["to_cls"], x["plan"][1] if x["plan"] else None, src_az, tests)
    for m in maps:
        if m["how"] == "missing":
            for e in x["to_cls"]:
                out.append({"what": "Create the subnet", "detail": f"{m['rec']} on {e.name}: VLAN {m['vlan']}, {m['cidr']}, gateway {m['gw'] or 'none'}, the same addresses",
                            "do": "subnet", "cl": e.id, "name": m["rec"], "vlan": m["vlan"], "cidr": m["cidr"], "gw": m["gw"], "pool": m["pool"]})
        if tests and not m["testOk"] and m["testVlan"]:
            for e in x["to_cls"]:
                out.append({"what": "Create the test subnet", "detail": f"{m['test']} on {e.name}: VLAN {m['testVlan']}, {m['cidr']}, no route out of the test",
                            "do": "subnet", "cl": e.id, "name": m["test"], "vlan": str(m["testVlan"]), "cidr": m["cidr"], "gw": "", "pool": m["pool"]})
    mp = [{"src": m["name"], "rec": m["rec"], "test": m["test"] if tests else ""} for m in maps]
    if x["plan"] is None:
        by = ", then ".join(f"{OWN}: {v}" for v in own) or cat
        out.append({"what": "Create the recovery plan",
                    "detail": f"{x['name']} on {pc.name}: {by}, {n_of(len(stages), 'stage')}, {n_of(len(mp), 'network mapping')} for failover" + (" and test" if tests else ""),
                    "do": "plan", "pc": pc.id, "toPc": to_pc.id, "cls": [e.id for e in x["to_cls"]], "fromCls": sorted({e.id for e, v in x["vms"]}), "name": x["name"],
                    "stages": stages, "maps": mp})
    else:
        p = x["plan"][1]
        out.append({"what": "Change the recovery plan", "detail": f"{p['name']}: it also starts {cat}" + (f"; network mappings for {', '.join(m['src'] for m in mp)}" if mp else ""),
                    "do": "planadd", "pc": x["plan"][0].id, "plan": p.get("id", ""), "key": key, "value": value, "maps": mp})
    return out


# ---------- writing

def _get_for(s, pc_id: str):
    """The address of a Prism Central and the account of Disaster recovery: (url, login, password, cas)."""
    pc = s.get(Element, pc_id)
    url = ((pc.meta or {}).get("prism") or {}).get("url", "") if pc else ""
    if not url:
        raise Refused("This Prism Central has no address for its readings (Components, Edit, Versions from Prism).")
    acc = ACCOUNT.get() or writer(s)
    if not acc:
        raise Refused(NO_WRITER)
    login, password = _account(s, {"acc": acc, "env": "", "name": "Disaster recovery"})
    return url, login, password, web.published_cas(s)


def _do(s, st: dict) -> dict:
    """One step, in the Prism Central it names. Gives {"state", "detail"} and, for a plan created, its uuid in "ext"."""
    if st["do"] == "subnet":
        cl = s.get(Element, st["cl"])
        pc = s.get(Element, (cl.meta or {}).get("pc", "")) if cl else None
        if cl is None or pc is None:
            return {"state": "failed", "detail": "The recovery cluster, or its Prism Central, is no longer in Components."}
        url, login, password, cas = _get_for(s, pc.id)
        pool = tuple(st["pool"]) if st.get("pool") else None
        net = prismnet.create(url, login, password, cas, cl.name, int(st["vlan"]), st["name"], st["cidr"], st.get("gw", ""), pool, [], "", "IT Factory, Disaster recovery")
        return {"state": {"created": "done"}.get(net["state"], net["state"]), "detail": net.get("detail", "")}
    pcs = st.get("pcs") or [st["pc"]]
    out = {"state": "done", "detail": ""}
    for pid in pcs:
        url, login, password, cas = _get_for(s, pid)
        with prismdr.session(url, login, password, cas) as get:
            pc = s.get(Element, pid)
            res = _one(s, ntnxapi.Versions(maywrite.watch(get, pid, ACCOUNT.get() or writer(s)), pc.name if pc else "This Prism Central"), st, pid)  # 2.6b; 2.6k: the versions, for the projects
        res["detail"] = (res.get("detail") or "").replace(password, "••••••") if password else res.get("detail", "")
        if res["state"] == "failed":
            return res
        out = res
    return out


def _cat_ext(get, key: str, value: str) -> str:
    ext = prismdr.find_category(get, key, value)
    if not ext:
        raise Refused(f"The category {key}: {value} does not exist on this Prism Central.")
    return ext


def _one(s, get, st: dict, pid: str) -> dict:
    try:
        if st["do"] == "category":
            said = []
            for v in st.get("values") or [st["value"]]:
                r = prismdr.ensure_category(get, st["key"], v, "IT Factory, Disaster recovery")
                if r["state"] == "failed":
                    return r
                said.append(r["detail"])
            return r | {"detail": " ".join(said)}
        if st["do"] in ("vmcats", "vmout"):
            done = 0
            for g in st.get("groups") or [{"value": st["value"], "vms": st["vms"]}]:
                ext = _cat_ext(get, st["key"], g["value"])
                for vm in g["vms"]:
                    r = prismdr.vm_categories(get, vm, [ext], remove=st["do"] == "vmout")
                    if r["state"] == "failed":
                        return r | {"detail": f"{vm}: {r['detail']}"}
                    done += 1
            return {"state": "done", "detail": f"{n_of(done, 'VM')} changed."}
        if st["do"] == "protect":
            for v in st.get("values") or [st["value"]]:
                r = prismdr.protect(get, st["policy"], _cat_ext(get, st["key"], v))
                if r["state"] == "failed":
                    return r
            return r
        if st["do"] == "plan":
            src, dst = s.get(Element, st["pc"]), s.get(Element, st["toPc"])
            az_src, az_dst = (src.meta or {}).get("ext", ""), (dst.meta or {}).get("ext", "") if dst else ""
            if not az_src or not az_dst:
                return {"state": "failed", "detail": "The uuid of a Prism Central is not known yet: read both Prism Centrals again, then answer again."}
            ext = lambda ids: [{"kind": "cluster", "uuid": (s.get(Element, i).meta or {}).get("ext", "")} for i in ids if s.get(Element, i) is not None]  # noqa: E731
            spec = {"name": st["name"], "description": "Made by IT Factory, Disaster recovery", "resources": {
                "stage_list": [{"stage_work": {"recover_entities": {"entity_info_list": [{"categories": x["cats"]}]}}, "delay_time_secs": 0 if i == 0 else 60}
                               for i, x in enumerate(st["stages"])],
                "parameters": {"primary_location_index": 0,
                               "availability_zone_list": [{"availability_zone_url": az_src, "cluster_reference_list": ext(st.get("fromCls") or [])},
                                                          {"availability_zone_url": az_dst, "cluster_reference_list": ext(st["cls"])}],
                               "network_mapping_list": [{"availability_zone_network_mapping_list": [
                                   {"availability_zone_url": az_src, "recovery_network": {"name": m["src"]}, **({"test_network": {"name": m["src"]}} if m.get("test") else {})},
                                   {"availability_zone_url": az_dst, "recovery_network": {"name": m["rec"]}, **({"test_network": {"name": m["test"]}} if m.get("test") else {})}]}
                                   for m in st["maps"]]}}}
            return prismdr.plan_create(get, spec)
        if st["do"] in ("planadd", "mappings", "planown"):
            return prismdr.plan_change(get, st["plan"], lambda spec: _change(spec, st))
    except Refused as e:
        return {"state": "failed", "detail": str(e)}
    return {"state": "failed", "detail": "A step IT Factory does not know."}


def _change(spec: dict, st: dict):
    """Change the spec of a plan (v3) for one step; False when there is nothing to change."""
    res = spec.setdefault("resources", {})
    par = res.setdefault("parameters", {})
    changed = False
    if st["do"] == "planadd":
        stages = res.setdefault("stage_list", [])
        want = {st["key"]: st["value"]}
        have = [x.get("categories") for sg in stages for x in (((sg.get("stage_work") or {}).get("recover_entities") or {}).get("entity_info_list") or [])]
        if want not in have:
            if not stages:
                stages.append({"stage_work": {"recover_entities": {"entity_info_list": []}}})
            stages[-1].setdefault("stage_work", {}).setdefault("recover_entities", {}).setdefault("entity_info_list", []).append({"categories": want})
            changed = True
    if st["do"] == "planown":  # each stage starts its VMs by its own RecoveryPlan value
        for i, sg in enumerate(res.get("stage_list") or []):
            new = [{"categories": {"RecoveryPlan": st["values"][i]}}] if i < len(st["values"]) else None
            if new:
                sg.setdefault("stage_work", {}).setdefault("recover_entities", {})["entity_info_list"] = new
                changed = True
    if st.get("maps"):
        zones = par.get("availability_zone_list") or []
        prim = int(par.get("primary_location_index") or 0)
        az_src = (zones[prim] if prim < len(zones) else {}).get("availability_zone_url", "")
        az_dst = next((z.get("availability_zone_url", "") for i, z in enumerate(zones) if i != prim), "")
        lst = par.setdefault("network_mapping_list", [])
        for m in st["maps"]:
            pair = next((x for x in lst for y in x.get("availability_zone_network_mapping_list") or []
                         if y.get("availability_zone_url") == az_src and (y.get("recovery_network") or {}).get("name") == m["src"]), None)
            want = [{"availability_zone_url": az_src, "recovery_network": {"name": m["src"]}, **({"test_network": {"name": m["src"]}} if m.get("test") else {})},
                    {"availability_zone_url": az_dst, "recovery_network": {"name": m["rec"]}, **({"test_network": {"name": m["test"]}} if m.get("test") else {})}]
            if pair is None:
                lst.append({"availability_zone_network_mapping_list": want})
                changed = True
            elif [{k: v for k, v in y.items() if k in ("availability_zone_url", "recovery_network", "test_network")} for y in pair["availability_zone_network_mapping_list"]] != want:
                pair["availability_zone_network_mapping_list"] = [{**old, **new} for old, new in zip(pair["availability_zone_network_mapping_list"] + [{}] * 2, want, strict=False)]
                changed = True
    return changed


def run(req_id: str, steps_key: str, by: str, ip: str, tid: str) -> None:
    """Write every step of a request (or of a plan's fix), in order, stopping at the first that fails. One task."""
    work = tasks.Work(tid)
    with db.session() as s:
        r = s.get(DrRequest, req_id)
        steps = list(r.steps if r is not None else [])
    ok = True
    for i, st in enumerate(steps):
        if st.get("state") in ("done", "exists"):
            continue
        if work.step(st["what"], i + 1, len(steps)):
            ok = False
            break
        try:
            with db.session() as s:
                res = _do(s, st)
        except Refused as e:
            res = {"state": "failed", "detail": str(e)}
        except Exception as e:  # noqa: BLE001  never leave a step running: say it failed, and why
            res = {"state": "failed", "detail": f"IT Factory stopped on this step: {e.__class__.__name__}."}
        st["state"], st["note"] = res["state"], res.get("detail", "")[:600]
        with db.session() as s:
            r = s.get(DrRequest, req_id, with_for_update=True)
            if r is not None:
                if res.get("ext") and st["do"] == "plan":
                    r.plan_id = res["ext"]
                r.steps = [dict(x) for x in steps]
                r.changed = now()
                record(s, by, ip, "Recovery plan step written" if res["state"] != "failed" else "Recovery plan step failed", f"{label(r)}: {st['what']}",
                       f"{st['detail']}" + (f"; {st['note']}" if st["note"] else ""))
                s.commit()
        if res["state"] == "failed":
            ok = False
            break
    with db.session() as s:
        r = s.get(DrRequest, req_id, with_for_update=True)
        if r is not None:
            r.st, r.changed = ("written" if ok else "failed"), now()
            record(s, by, ip, "Recovery plan written" if ok else "Recovery plan not written", f"{label(r)}: {r.plan}", "every step done" if ok else "stopped at a step: see the request")
            s.commit()
    work.end("done" if ok else "failed", "Written in Prism Central." if ok else "Stopped at a step that failed.")


def start(c: Ctx, r: DrRequest) -> None:
    """Begin writing a request: a task, then a thread (or the request itself in the tests).

    With no account that writes, it stops here and nothing changes: the request of Jerem's lab failed at its first step (18 December 14:58).
    """
    if not writer(c.s):
        raise Stop(409, NO_WRITER)
    r.st, r.changed = "writing", now()
    tid = tasks.begin(c.s, "dr", r.id, f"{label(r)}: write {r.plan} in Prism Central"[:200], by=c.me, by_name=c.name, steps=len(r.steps))
    c.s.commit()
    ip = c.request.client.host if c.request.client else ""
    if INLINE:
        run(r.id, "steps", c.me, ip, tid)
        c.s.expire_all()  # written by other sessions: read again
    else:
        threading.Thread(target=run, args=(r.id, "steps", c.me, ip, tid), daemon=True).start()


def approve(c: Ctx, rid: str) -> None:
    """An admin approves: IT Factory then writes every step.

    The asker cannot where another admin approves. Elsewhere an admin has their own request written, such as one that waited when the
    option was turned off, or since 2.5a.
    """
    r = c.s.get(DrRequest, rid, with_for_update=True)
    if r is None:
        raise Stop(404, "This request does not exist.")
    if r.st != "wait":
        raise Stop(409, "This request was answered already.")
    on = another(Lab(c), r.vms)
    if not can_write(c, r.who, on):
        raise Stop(403, f"Another admin approves your own request {approval.said(on)}." if r.who == c.me else
                   f"The emergency account cannot approve {approval.said(on)}: sign in with your own account.")
    r.by = c.me
    c.audit("Recovery plan approved", f"{label(r)}: {r.plan}", "by the admin who asked: no approval needed" if r.who == c.me else f"asked by {r.who_name or r.who}")
    start(c, r)


def refuse(c: Ctx, rid: str, reason: str) -> None:
    """An admin refuses, with a reason."""
    r = c.s.get(DrRequest, rid, with_for_update=True)
    if r is None or r.st != "wait":
        raise Stop(409, "This request was answered already.")
    reason = " ".join(reason.split())[:500]
    if len(reason) < 5:
        raise Stop(400, "Say why it is refused.")
    r.st, r.by, r.reason, r.changed = "refused", c.me, reason, now()
    c.audit("Recovery plan refused", f"{label(r)}: {r.plan}", reason)


def again(c: Ctx, rid: str) -> None:
    """Write again a request that failed, from the step that failed (an admin, after fixing the cause in Prism Central)."""
    r = c.s.get(DrRequest, rid, with_for_update=True)
    if r is None or r.st != "failed":
        raise Stop(409, "Only a request that failed is written again.")
    c.audit("Recovery plan written again", f"{label(r)}: {r.plan}", "from the step that failed")
    start(c, r)


def cancel(c: Ctx, rid: str) -> None:
    """The asker cancels a request that waits."""
    r = c.s.get(DrRequest, rid, with_for_update=True)
    if r is None or r.who != c.me:
        raise Stop(404, "This request does not exist.")
    if r.st != "wait":
        raise Stop(409, "Only a request that waits can be cancelled.")
    r.st, r.changed = "cancelled", now()
    c.audit("Recovery plan request cancelled", f"{label(r)}: {r.plan}")


def fix(c: Ctx, pc_id: str, plan_id: str, write: bool) -> dict:
    """An admin fixes the network mappings of a plan: the steps (look first), then written as a request answered at once."""
    lab = Lab(c)
    found = next(((pc, p) for pc, p in lab.plans() if p.get("id") == plan_id), None)
    if found is None:
        raise Stop(404, "This recovery plan is not in the last reading of its Prism Central.")
    v = plan_view(lab, *found)
    if not write or not v["fix"]:
        return {"steps": v["fix"], "plan": v["name"]}
    num = (c.s.scalar(select(func.max(DrRequest.num))) or 0) + 1
    r = DrRequest(num=num, kind="fix", who=c.me, who_name=c.name, plan=v["name"], plan_id=plan_id, pc=found[0].id, to_pc=v["toId"], to_cls=[], cat={}, vms=[], order="all",
                  tests=True, policy="", why="Network mappings fixed by an admin.", st="wait", by=c.me, reason="", steps=v["fix"])
    c.s.add(r)
    c.s.flush()
    c.audit("Recovery plan fixed", f"{label(r)}: {v['name']}", "; ".join(x["what"] + ": " + x["detail"] for x in v["fix"])[:3000])
    start(c, r)
    return {"steps": v["fix"], "plan": v["name"], "request": r.id}


def take_out(c: Ctx, ref: str, reason: str) -> DrRequest:
    """The owner takes a VM out of its plan, with a reason, without approval (13:44). Its other categories stay.

    An admin who is not its owner does it too, at once or after the answer of another admin, as the environment of the VM says (2.5c).
    """
    lab = Lab(c)
    found = lab.w.vms.get(ref)
    if found is None:
        raise Stop(404, "This VM is not in the last reading of its Prism Central.")
    e, v = found
    owner = lab.w.login_match(v)
    if not (owner or c.is_admin):
        raise Stop(403, "Only the owner of a VM in Prism Central (or an admin) takes it out of its recovery plan.")
    reason = " ".join(reason.split())[:500]
    if len(reason) < 5:
        raise Stop(400, "Say why it no longer needs to start on the other site.")
    hit = next(((pc, p, i) for pc, p in lab.plans() for x, y, i in members(lab, p, []) if x.id == e.id and (y.get("id") or y["n"]) == (v.get("id") or v["n"])), None)
    if hit is None:
        raise Stop(400, f"{v['n']} is in no recovery plan.")
    pc, p, stage = hit
    pv = plan_view(lab, pc, p)
    own = all(k.startswith("RecoveryPlan: ") for st in p.get("stages") or [] for k in st.get("cats") or []) and (p.get("stages") or [])
    src_pc = lab.pcs.get(pv["fromId"]) or pc
    to_pc = lab.pcs.get(pv["toId"])
    steps = []
    if own:
        mine_cats = [k for k in v.get("cats") or [] if k.startswith("RecoveryPlan: ") and k in (p["stages"][stage].get("cats") or [])]
        for k in mine_cats:
            steps.append({"what": "Take the VM out", "detail": f"{k} taken off {v['n']}; its other categories stay", "do": "vmout", "pc": src_pc.id,
                          "key": "RecoveryPlan", "value": k.split(": ", 1)[1], "vms": [v.get("id") or v["n"]]})
    else:
        values = [p["name"] if len(p["stages"]) == 1 else f"{p['name']} stage {i + 1}" for i in range(len(p["stages"]))]
        others = members(lab, p, [])
        pcs = [x.id for x in (src_pc, to_pc) if x is not None]
        for i, val in enumerate(values):
            steps.append({"what": "Create the category value", "detail": f"RecoveryPlan: {val} on {', '.join(lab.pcs[x].name for x in pcs)}", "do": "category", "pcs": pcs,
                          "key": "RecoveryPlan", "value": val})
            vms = [y.get("id") or y["n"] for x, y, k in others if k == i and (y.get("id") or y["n"]) != (v.get("id") or v["n"])]
            if vms:
                steps.append({"what": "Give the plan's other VMs its own category", "detail": f"RecoveryPlan: {val} on {n_of(len(vms), 'VM')}", "do": "vmcats", "pc": src_pc.id,
                              "key": "RecoveryPlan", "value": val, "vms": vms})
        steps.append({"what": "Change the recovery plan", "detail": f"{p['name']} starts its VMs by RecoveryPlan: " + ", ".join(values) + "; AppType and AppTier stay for the security policies",
                      "do": "planown", "pc": pc.id, "plan": p.get("id", ""), "values": values})
    rows = _rows([(e, v)])
    on = [] if owner else another(lab, rows)
    _someone(c, on)
    num = (c.s.scalar(select(func.max(DrRequest.num))) or 0) + 1
    r = DrRequest(num=num, kind="out", who=c.me, who_name=c.name, plan=p["name"], plan_id=p.get("id", ""), pc=src_pc.id, to_pc=to_pc.id if to_pc else "", to_cls=[],
                  cat={}, vms=rows, order="all", tests=False, policy="", why=reason, st="wait", by="", reason="", steps=steps)
    c.s.add(r)
    c.s.flush()
    if on:
        c.audit("Recovery plan asked", f"{label(r)}: {v['n']} out of {p['name']}", f"{reason}; {_who_approves(c, on)}")
        return r
    c.audit("VM taken out of its recovery plan", f"{label(r)}: {v['n']} out of {p['name']}", reason)
    start(c, r)
    return r


def lost(row: dict) -> None:
    """A writing left by a server that stopped: the request is marked failed, to write again after a look in Prism Central."""
    with db.session() as s:
        r = s.get(DrRequest, row.get("ref", ""), with_for_update=True)
        if r is not None and r.st == "writing":
            r.st, r.changed = "failed", now()
            record(s, "", "", "Recovery plan not written", f"{label(r)}: {r.plan}", "the server writing it stopped: look in Prism Central, then Write again")
            s.commit()


tasks.HANDLERS["dr"] = lost
tasks.WORDS["dr"] = "Disaster recovery"
