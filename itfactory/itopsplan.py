"""2.5a, IT operations: what each operation would write, looked at before anything is written.

plan(c, op, body) gives a Plan: its title, where, its environments, its steps in order, what was checked (and the errors that stop it),
from the last reading of each Prism Central and from what it answers now. The page shows it (Check, or as the form is filled), and the
last button plans it again: itops.submit. Nothing here writes anything.
"""

import ipaddress
import re

import httpx
from sqlalchemy import select

from . import approval, dr, itops, maywrite, prism, prismdr, prismprojects, prismwrite, security, web
from .core import Ctx, Stop, get_setting, put_setting
from .dr import n_of
from .net import Refused
from .tables import DemandForm, Element, PrismChange, SecSource

NET_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.()-]{0,62}$")
BOX_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,74}$")
POLICY_NAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9_ .-]{0,61}[A-Za-z0-9])?$")
VALUE = dr.VALUE
RPO = (0, 60, 120, 180, 240, 300, 360, 600, 720, 900, 3600, 7200, 10800, 14400, 21600, 28800, 43200, 86400, 604800, 1209600)
UNCLASSIFIED = "AppType: Unclassified"
MIB, GIB, TIB = 1 << 20, 1 << 30, 1 << 40
DAYS = 14  # of Flow logs
# 2.5d, Jerem, 18 December 19:51: "for some environments, renaming is not possible or possible but not supported (example nkp use subnet names and
# not UUID)". The Nutanix provider of Cluster API finds a subnet by name or by UUID (https://opendocs.nutanix.com/capx/latest/types/nutanix_machine_template/)
# and gives the VMs it makes the category KubernetesClusterName (DefaultCAPICategoryKeyForName; before it, kubernetes-io-cluster-<name>: owned).
K8S_KEY, K8S_OLD = "KubernetesClusterName", "kubernetes-io-cluster-"
LOCKS = "itops.names"  # {"locks": {"<VLAN>|<range>" or "ctr|<name>": {"why", "by", "at"}}}: the names an admin leaves as they are
MANY = 4  # addresses of one range that do the same: one rule for the range
WHAT = {"subnet": "subnet", "container": "storage container", "policy": "security policy", "protect": "protection policy", "plan": "recovery plan", "category": "category"}


def k8s_of(v: dict) -> str:
    """2.5d: the Kubernetes cluster that made a VM, from the category it gave it."""
    for t in v.get("cats") or []:
        k, _, val = t.partition(": ")
        if k == K8S_KEY or k.startswith(K8S_OLD):
            return val if k == K8S_KEY else k[len(K8S_OLD):]
    return ""


def words(xs) -> str:
    """a, b and c."""
    xs = [str(x) for x in xs]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1] if xs else ""


def some(xs, most: int = 6) -> str:
    """a, b and c; or the first ones, then how many more: a, b and 12 others."""
    xs = [str(x) for x in xs]
    return words(xs) if len(xs) <= most else f"{', '.join(xs[:most])} and {n_of(len(xs) - most, 'other')}"


def size(b: float) -> str:
    """Bytes as people read them."""
    return f"{b / TIB:.1f} TiB" if b >= TIB else f"{b / GIB:,.0f} GiB"


def most(xs, n: int, what: str) -> list:
    """The things chosen, refused when there are too many for one change. 2.5d: a change never leaves some of them out without saying it."""
    xs = list(xs or [])
    if len(xs) > n:
        raise Stop(400, f"{len(xs):,} {what} chosen: {n} at most in one change. Do it in several.")
    return xs


def finds(by: list[str]) -> str:
    """What by_name() gives, in a sentence: Kubernetes finds it by its name (3 nodes of the Kubernetes cluster nkp-prod)."""
    who = [w for w, is_ in (("Kubernetes", False), ("NDB", True)) if any(("NDB " in x) == is_ for x in by)]
    return f"{words(who)} find{'s' if len(who) == 1 else ''} it by its name ({words(by)})"


class Lab(dr.Lab):
    """What the operations read: every cluster, subnet, container, VM, policy and plan of the last readings, with their environments."""

    def __init__(self, c: Ctx):
        super().__init__(c)
        self._sec = None
        self._pps, self._cats = {}, {}

    @property
    def sec(self) -> security.Lab:
        """The security model, read when it is needed."""
        if self._sec is None:
            self._sec = security.Lab(self.c)
            self.wl_of = {str(w.ext): w for w in self._sec.wls.values() if w.ext}
        return self._sec

    def cluster(self, cid: str, ahv: bool = True) -> Element:
        """A cluster read from a Prism Central."""
        e = self.w.els.get(cid)
        if e is None or e not in self.cls or self.pc_of(e) is None or not (e.meta or {}).get("ext"):
            raise Stop(400, "Choose a cluster read from a Prism Central.")
        if ahv and e.kind != prism.NX["AHV"][0]:
            raise Stop(400, f"{e.name} is not an AHV cluster: IT operations does not change it.")
        return e

    env = staticmethod(approval.env_of)
    vm_env = staticmethod(approval.vm_env)

    def net_envs(self, net: dict) -> set[str]:
        """The environments of a subnet: those of Network, or else its cluster."""
        row = next((x for x in self.subnets if net.get("cidr") and x.cidr == net["cidr"]), None)
        if row is not None and any(e in approval.ENVS for e in row.envs or []):
            return {e for e in row.envs if e in approval.ENVS}
        return {self.env(self.by_ext.get(net.get("cluster")))}

    def pps(self, pc: Element) -> list[dict]:
        """The protection policies of a Prism Central."""
        return self.w.pc_part(pc, "pps").get("pps") or []

    def cats(self, pc: Element) -> dict[str, str]:
        """The categories of a Prism Central: id to "Key: Value"."""
        return self.w.pc_part(pc, "cats").get("cats") or {}

    def vms_of(self, pc: Element | None = None, cl: Element | None = None) -> list[tuple[str, Element, dict]]:
        """The VMs of a cluster, or of every cluster of a Prism Central: (ref, cluster, VM)."""
        return [(k, e, v) for k, (e, v) in self.w.vms.items() if (cl is None or e.id == cl.id) and (pc is None or (e.meta or {}).get("pc") == pc.id)]

    def vm(self, ref: str) -> tuple[Element, dict]:
        """A VM of the last reading."""
        if ref not in self.w.vms:
            raise Stop(400, "A VM chosen is not in the last reading of its Prism Central.")
        return self.w.vms[ref]

    def policies(self, v: dict) -> list:
        """The Flow policies that secure a VM (the Monitor policy on Unclassified does not count)."""
        sec = self.sec
        w = self.wl_of.get(str(v.get("id")))
        return sec.covering(w) if w is not None else []

    def by_name(self, e: Element, what: str, name: str) -> list[str]:
        """2.5d: what finds a subnet ("net") or a container ("box") of a cluster by its name, in words: its name must stay.

        Kubernetes clusters, by the nodes they made there, and the StorageClasses of those IT Factory reads. NDB, by the networks it was given
        (a VLAN is added to NDB by its name) and by the containers where its DB servers have their disks.
        """
        if not hasattr(self, "_named"):
            found, self._named, classes = {}, {}, {}
            from . import k8sinv, ndb

            dbs = []  # (NDB, the names and the addresses of its DB servers)
            for x, kept in ndb.everything(self.s):
                rows = kept.get("dbservers") or []
                dbs.append((x.name, {n for r in rows for n in (r.get("vm"), r.get("name")) if n}, {a for r in rows for a in r.get("ips") or []}))
                for net in kept.get("networks") or []:
                    for e_ in self.cls:
                        if (net.get("cluster") or e_.name).lower() == e_.name.lower():
                            found.setdefault((e_.id, "net", net["name"]), {})[f"NDB {x.name}, in its networks"] = 0
            for _k, x, v in self.vms_of():
                k, boxes = k8s_of(v), {d[2] for d in v.get("d") or [] if d[2]}
                keys = [(f"the Kubernetes cluster {k}", {("net", n.get("name")) for n in self.vm_nics(v)} | {("box", b) for b in boxes})] if k else []
                keys += [(f"NDB {name}", {("box", b) for b in boxes}) for name, names, ips in dbs if v["n"] in names or ips & set(v.get("ips") or [])]
                for who, at_ in keys:
                    for key in at_:
                        at = found.setdefault((x.id, *key), {})
                        at[who] = at.get(who, 0) + 1
            for src in self.s.scalars(select(SecSource).where(SecSource.kind == "k8s")):
                for sc in get_setting(self.s, k8sinv.key(src.id), {}).get("classes") or []:
                    if sc.get("ctr"):
                        classes.setdefault(sc["ctr"], []).append(f"the StorageClass {sc['name']} of {src.name}")
            for (cid, *key), at in found.items():
                order = sorted(at.items(), key=lambda x: (x[0].startswith("NDB"), x[0]))
                self._named[(cid, *key)] = [k if not n else f"{n_of(n, 'DB server' if k.startswith('NDB') else 'node')} of {k}" for k, n in order]
            self._classes = classes
        return self._named.get((e.id, what, name), []) + (self._classes.get(name, []) if what == "box" else [])

    def guarded(self, p) -> list[tuple[str, Element, dict]]:
        """The VMs a Flow policy secures."""
        ext = {str(w.ext) for w in self.sec.guards(p)}
        return [(k, e, v) for k, (e, v) in self.w.vms.items() if str(v.get("id")) in ext]

    def protected_by(self, e: Element, v: dict) -> list[tuple[Element, dict]]:
        """The protection policies that copy a VM: (Prism Central, policy)."""
        pc = self.pc_of(e)
        return [(pc, p) for p in self.pps(pc) if set(p.get("cats") or []) & set(v.get("cats") or [])] if pc is not None else []

    def planned_by(self, e: Element, v: dict) -> list[tuple[Element, dict]]:
        """The recovery plans that start a VM. 2.5d: the VMs of each plan are found once, for a list of thousands of VMs."""
        if not hasattr(self, "_planned"):
            self._planned = {}
            for pc, p in self.plans():
                for x, y, _i in dr.members(self, p, []):
                    self._planned.setdefault((x.id, y.get("id") or y["n"]), []).append((pc, p))
        return self._planned.get((e.id, v.get("id") or v["n"]), [])

    def source_pc(self, p) -> Element | None:
        """The Prism Central of a Flow policy."""
        src = self.sec.sources.get(p.source)
        return self.pcs.get(src.ref) if src is not None else None

    @property
    def volumes(self):
        """2.5d: the volume groups, and who uses each one (volumes.Volumes)."""
        if not hasattr(self, "_volumes"):
            from . import volumes

            self._volumes = volumes.of(self.w)
        return self._volumes

    def boxes(self, e: Element) -> list[dict]:
        """The storage containers of a cluster, without those Prism keeps for itself."""
        return [x for x in ((e.meta or {}).get("sto") or {}).get("containers") or [] if not x.get("internal")]


class Plan:
    """What an operation would write."""

    def __init__(self, lab: Lab, kind: str):
        self.lab, self.kind = lab, kind
        self.title, self.place, self.envs, self.steps, self.checks, self.errors = "", "", set(), [], [], []
        self.info, self.undo, self.pcs, self.typed, self.gate, self.more = {}, {}, [], "", False, {}

    def step(self, title: str, detail: str, do: str, gate: bool = False, **kw) -> dict:
        """One step, in order. gate: it waits for another admin where the environment needs it."""
        st = {"title": title[:300], "detail": detail[:900], "do": do, "gate": gate, "state": "", "note": "", "at": "", **kw}
        self.steps.append(st)
        return st

    def ok(self, text: str) -> None:
        """Checked, and fine."""
        self.checks.append(["ok", text])

    def warn(self, text: str) -> None:
        """To know before the last button."""
        self.checks.append(["warn", text])

    def note(self, text: str) -> None:
        """Good to know."""
        self.checks.append(["info", text])

    def bad(self, text: str) -> None:
        """It stops the operation."""
        if text not in self.errors:
            self.errors.append(text)
            self.checks.append(["bad", text])

    def ask(self, pc: Element, fn):
        """Ask a Prism Central something now. What stops it is an error of the plan."""
        try:
            with itops.writer(self.lab.s, pc.id) as get:
                return fn(get)
        except (Refused, web.Refused) as e:
            self.bad(str(e))
        except httpx.HTTPError as e:
            self.bad(f"{pc.name} does not answer. {web.why(e)}")
        return None

    def ask_vc(self, vc: Element, fn):
        """The same of a vCenter, with the account that writes in it (2.5d)."""
        from . import itopsvc

        try:
            with itopsvc.session(self.lab.s, vc.id) as v:
                return fn(v)
        except (Refused, web.Refused) as e:
            self.bad(str(e))
        return None

    def end(self) -> "Plan":
        """Once every step is there: does its environment need another admin?"""
        need = approval.needs(self.lab.s, self.envs)
        for st in self.steps:
            st["gate"] = st["gate"] and need
        self.gate = any(st["gate"] for st in self.steps)
        self.pcs = list(dict.fromkeys(self.pcs))
        if not self.errors:  # 2.6b (Jerem, 20 December 20:22): an account that only reads is stopped here, not at the first step
            acc = itops.account(self.lab.s)
            for i, areas in maywrite.places(self.steps).items():
                pc = self.lab.s.get(Element, i)
                if pc is not None and (why := maywrite.stops(self.lab.s, pc, acc, areas)):
                    self.bad(why)
                    self.more["accBad"] = True
                elif pc is not None and (why := maywrite.warns(self.lab.s, pc, acc, areas)):
                    self.warn(why)
        return self

    def view(self, c: Ctx) -> dict:
        """As the page shows it."""
        on = approval.where(self.lab.s, self.envs)
        return {
            "title": self.title,
            "place": self.place,
            "envs": sorted(self.envs, key=approval.ENVS.index),
            "gate": self.gate,
            "gateIn": on,
            "others": approval.approvers(c.s, c.me),
            "steps": [{"title": st["title"], "detail": st["detail"], "gate": st["gate"]} for st in self.steps],
            "checks": self.checks,
            "errors": self.errors,
            "typed": "" if self.gate else self.typed,
            "info": self.info,
            "at": itops._time(itops.now()),
            **self.more,
        }


def _reading(p: Plan, pcs: list[Element]) -> None:
    for pc in pcs:
        if not (((pc.meta or {}).get("prism") or {}).get("at")):
            p.warn(f"{pc.name} was never read: read it first in Components.")


# ---------- 1. Same name on every cluster: subnets


def names_view(c: Ctx) -> dict:
    """Subnets: a line for each VLAN and range, a column for each AHV cluster. Containers: a line for each name."""
    lab = Lab(c)
    cls = [e for e in sorted(lab.cls, key=lambda e: e.name.lower()) if e.kind == prism.NX["AHV"][0] and lab.pc_of(e) is not None and (e.meta or {}).get("ext")]
    cols = [{"id": e.id, "name": e.name, "pc": lab.pc_of(e).name, "place": (lab.pc_of(e).meta or {}).get("region", ""), "env": lab.env(e)} for e in cls]
    by_ext = {(e.meta or {})["ext"]: e for e in cls}
    rows: dict[tuple, dict] = {}
    nets = [(pid, n) for pid, xs in lab.nets.items() for n in xs if n.get("type", "VLAN") == "VLAN" and n.get("vlan") and n.get("cluster") in by_ext]
    ranges: dict[str, set] = {}
    for _pid, n in nets:
        if n.get("cidr"):
            ranges.setdefault(n["vlan"], set()).add(n["cidr"])
    for pid, n in nets:
        only = ranges.get(n["vlan"]) or set()
        cidr = n.get("cidr") or (next(iter(only)) if len(only) == 1 else "")  # a VLAN with no pool there: the same network when it has one range elsewhere
        r = rows.setdefault((n["vlan"], cidr), {"key": f"{n['vlan']}|{cidr}", "vlan": n["vlan"], "cidr": cidr, "cells": {}, "count": {}})
        e = by_ext[n["cluster"]]
        r["cells"].setdefault(e.id, []).append({"pc": pid, "id": n["id"], "name": n["name"]})
        r["count"][n["name"]] = r["count"].get(n["name"], 0) + 1
    out, locks = [], get_setting(c.s, LOCKS, {}).get("locks") or {}
    els = {e.id: e for e in cls}
    for r in rows.values():
        net = next((x for x in lab.subnets if r["cidr"] and x.cidr == r["cidr"]), None)
        fixed: dict[str, list] = {}  # 2.5d: the names that something finds, and what
        for cid, xs in r["cells"].items():
            for x in xs:
                x["by"] = lab.by_name(els[cid], "net", x["name"])
                if x["by"]:
                    fixed.setdefault(x["name"], []).extend(f"{b} on {els[cid].name}" for b in x["by"])
        names = sorted(r["count"], key=lambda n: (n not in fixed, -(net is not None and net.name == n), -r["count"][n], n.lower()))
        stuck = f"{' and '.join(f'{n} is found by its name by {words(b)}' for n, b in sorted(fixed.items()))}: they cannot have one name." if len(fixed) > 1 else ""
        lock = locks.get(r["key"])
        out.append(
            {
                "key": r["key"],
                "vlan": r["vlan"],
                "cidr": r["cidr"],
                "cells": r["cells"],
                "names": names,
                "keep": names[0],
                "only": list(fixed)[0] if len(fixed) == 1 else "",
                "stuck": stuck,
                "lock": lock,
                "many": len(names) > 1,
                "differs": len(names) > 1 and not stuck and not lock,
                "inNetwork": net.name if net else "",
            }
        )
    out.sort(key=lambda r: (not r["differs"], not r["many"], int(r["vlan"]), r["cidr"]))
    boxes = _boxes_view(lab, cls)
    for b in boxes:
        b["lock"] = locks.get(f"ctr|{b['name']}")
        for cid, x in b["cells"].items():
            x["by"] = lab.by_name(els[cid], "box", b["name"])
    return {
        "clusters": cols,
        "subnets": out,
        "nSubnets": sum(r["differs"] for r in out),
        "containers": boxes,
        "nContainers": sum(1 for b in boxes for x in b["missing"]),
        "read": [{"pc": pc.name, "at": ((pc.meta or {}).get("prism") or {}).get("at", "")} for pc in sorted(lab.pcs.values(), key=lambda x: x.name)],
    }


def lock(c: Ctx, key: str, why: str, on: bool) -> None:
    """2.5d: a VLAN or a container whose names stay as they are, with the reason; or allowed again."""
    cfg = get_setting(c.s, LOCKS, {})
    locks, why = dict(cfg.get("locks") or {}), " ".join(why.split())[:300]
    what = f"container {key[4:]}" if key.startswith("ctr|") else f"VLAN {key.partition('|')[0]} {key.partition('|')[2]}".strip()
    if on:
        if not re.fullmatch(r"ctr\|.{1,80}|\d{1,4}\|[0-9./]{0,18}", key):
            raise Stop(400, "Choose a VLAN or a container of the list.")
        locks[key] = {"why": why, "by": c.name, "at": itops.now().isoformat(timespec="minutes")}
    elif locks.pop(key, None) is None:
        raise Stop(409, "Its rename is allowed already.")
    put_setting(c.s, LOCKS, {**cfg, "locks": locks})
    c.audit("Names left as they are" if on else "Names may change again", what, why)


def _boxes_view(lab: Lab, cls: list[Element]) -> list[dict]:
    """Each container name, with what it holds on each cluster, and the clusters a protection policy copies to where the name is missing."""
    rows: dict[str, dict] = {}
    for e in cls:
        held: dict[str, list] = {}
        for _k, _e, v in lab.vms_of(cl=e):
            for d in v.get("d") or []:
                if d[2] and not d[3]:
                    held.setdefault(d[2], []).append((v["n"], d[1]))
        for x in lab.boxes(e):
            r = rows.setdefault(x["name"], {"name": x["name"], "cells": {}, "missing": []})
            got = held.get(x["name"]) or []
            r["cells"][e.id] = {
                "id": x.get("id") or "",
                "vms": len({n for n, _ in got}),
                "bytes": sum(b for _, b in got),
                "rf": x.get("rf"),
                "comp": x.get("comp"),
                "ec": x.get("ec"),
                "dedup": x.get("dedup"),
                "delay": x.get("delay"),
            }
    copies: dict[tuple, dict] = {}  # (container, cluster it must also be on): the policy and its VMs
    for e in cls:
        pc = lab.pc_of(e)
        for p in lab.pps(pc):
            if (e.meta or {}).get("ext") not in (p.get("from") or []):
                continue
            to = [lab.by_ext[t] for t in p.get("to") or [] if t in lab.by_ext and lab.by_ext[t] is not e]
            for _k, _e, v in lab.vms_of(cl=e):
                if set(p.get("cats") or []) & set(v.get("cats") or []):
                    for d in v.get("d") or []:
                        for t in to:
                            if d[2] and not d[3]:
                                copies.setdefault((d[2], t.id), {"policy": p["name"], "vms": set()})["vms"].add(v["n"])
    for (name, cid), x in copies.items():
        r = rows.get(name)
        if r is not None and cid not in r["cells"] and any(e.id == cid for e in cls):
            r["missing"].append({"cl": cid, "policy": x["policy"], "vms": len(x["vms"])})
    return sorted(rows.values(), key=lambda r: (not r["missing"], -len(r["cells"]), r["name"].lower()))


def _plan_uses(lab: Lab, pc: Element, net: dict) -> list[tuple[Element, dict, str]]:
    """The recovery plans that name this subnet in their network mappings: (Prism Central that writes it, plan, availability zone)."""
    out = []
    for at, p in lab.plans():
        for pair in p.get("maps") or []:
            for z in pair:
                if net["name"] not in (z.get("net"), z.get("test")):
                    continue
                zone = next((q for q in p.get("zones") or [] if q.get("az") == z.get("az")), {})
                where = lab.zone_pc({"az": z.get("az"), "cls": z.get("cls") or zone.get("cls")})
                cls = z.get("cls") or zone.get("cls") or []
                if where is not None and where.id == pc.id and (not cls or net.get("cluster") in cls) and (at, p, z["az"]) not in out:
                    out.append((at, p, z["az"]))
    return out


def names(c: Ctx, body: dict) -> Plan:
    """Subnets renamed where they differ, and the recovery plans that find them by their name."""
    lab = Lab(c)
    p = Plan(lab, "names")
    picks, where, cards, old_names, plans = body.get("pick") or [], [], 0, {}, 0
    if not picks:
        raise Stop(400, "Tick at least one VLAN.")
    live: dict[str, list] = {}
    locks = get_setting(c.s, LOCKS, {}).get("locks") or {}
    for x in most(picks, 300, "names"):
        net = next((n for n in lab.nets.get(str(x.get("pc")), []) if n["id"] == x.get("id")), None)
        pc = lab.pcs.get(str(x.get("pc")))
        if net is None or pc is None:
            raise Stop(409, "A subnet is not in the last reading any more: press Read now.")
        new = str(x.get("new") or "").strip()
        if net["name"] == new:
            continue
        if not NET_NAME.match(new):
            raise Stop(400, "A subnet name: 1 to 63 letters, digits, spaces, dots, dashes or underscores.")
        cl = lab.by_ext.get(net.get("cluster"))
        if cl is None:
            raise Stop(409, f"The cluster of {net['name']} is not in Components.")
        by = lab.by_name(cl, "net", net["name"])
        if by:
            p.bad(f"{net['name']} stays on {cl.name}: {finds(by)}. Keep {net['name']} for this VLAN.")
        kept = next((v for k, v in locks.items() if k.partition("|")[0] == net.get("vlan") and k.partition("|")[2] in ("", net.get("cidr") or "")), None)
        if kept:
            p.bad(f"VLAN {net['vlan']} is left as it is" + (f": {kept['why']}" if kept.get("why") else "") + f" ({kept.get('by', '')}). Allow its rename again first.")
        twin = next((n for n in lab.nets[pc.id] if n["id"] != net["id"] and n.get("cluster") == net.get("cluster") and n["name"] == new), None)
        if twin:
            p.bad(f"{cl.name} has another subnet named {new} already (VLAN {twin.get('vlan') or 'none'}).")
        p.envs |= lab.net_envs(net)
        p.pcs.append(pc.id)
        where.append(cl.name)
        old_names.setdefault(net["name"], new)
        live.setdefault(pc.id, []).append((net, new, cl))
        p.step(
            f"{cl.name}, VLAN {net['vlan']}" if net.get("vlan") else f"{cl.name}, {net['name']}", f"{net['name']} becomes {new}", "rename", pc=pc.id, id=net["id"], old=net["name"], new=new, cl=cl.name
        )
        for at, plan, az in _plan_uses(lab, pc, net):
            plans += 1
            p.step(
                f"Recovery plan {plan['name']}",
                f"It maps {net['name']} by its name: it becomes {new}, right after the step above.",
                "planmap",
                pc=at.id,
                plan=plan.get("id", ""),
                az=az,
                old=net["name"],
                new=new,
            )
            p.pcs.append(at.id)
        cards += sum(1 for _k, _e, v in lab.vms_of(cl=cl) if any(n.get("name") == net["name"] for n in lab.vm_nics(v)))
    if not p.steps:
        return p.end()
    n = sum(st["do"] == "rename" for st in p.steps)
    one = p.steps[0]
    p.title = f"Rename {n_of(n, 'subnet')}" if n > 1 else f"Rename {one['old']} to {one['new']}"
    p.place = words(dict.fromkeys(where))
    for pid, rows in live.items():  # what Prism Central has now, before any button
        pc = lab.pcs[pid]

        def look(get, rows=rows, pc=pc):
            for net, new, cl in rows:
                doc, _ = prismwrite.read(get, "subnet", net["id"])
                if doc.get("name") not in (net["name"], new):
                    p.bad(f"On {cl.name}, {net['name']} is now named {doc.get('name')}: press Read now.")
            return True

        if p.ask(pc, look):
            p.ok(f"{pc.name} answers, and these subnets still have the names shown")
    p.ok(
        f"{n_of(cards, 'VM')} {'has' if cards == 1 else 'have'} a card on {'this subnet' if n == 1 else 'these subnets'}. "
        f"{'It keeps its' if cards == 1 else 'They keep their'} cards, addresses and traffic."
    )
    p.ok(f"{n_of(plans, 'recovery plan')} changed in the same run" if plans else "No recovery plan maps the old names")
    for f in c.s.scalars(select(DemandForm)):
        hit = [o for o in old_names if re.search(rf"(?<![\w-]){re.escape(o)}(?![\w-])", f"{f.fields} {f.live} {f.auto}")]
        if hit:
            p.warn(f"The IT demand form {f.name} has {words(hit)} typed in it: change it in Administration, IT demand forms.")
    p.note("Terraform, scripts and Kubernetes templates with no node on it yet can use an old name too: IT Factory cannot see them.")
    p.undo = {"names": True}
    return p.end()


# ---------- 2. Same name on every cluster: a container


def ctrmove(c: Ctx, body: dict) -> Plan:
    """A container with the right name, the disks of the VMs moved into it, then the old one deleted. AHV cannot rename a container."""
    lab = Lab(c)
    p = Plan(lab, "ctrmove")
    e = lab.cluster(str(body.get("cl") or ""))
    pc = lab.pc_of(e)
    old = next((x for x in lab.boxes(e) if x.get("id") and x["id"] == body.get("id")), None)
    if old is None:
        raise Stop(409, "This container is not in the last reading any more: press Read now.")
    new = str(body.get("new") or "").strip()
    if not BOX_NAME.match(new) or new == old["name"]:
        raise Stop(400, "The new name: 1 to 75 letters, digits, dots, dashes or underscores, not the name it has.")
    there = any(x["name"] == new for x in lab.boxes(e))
    p.title, p.place, p.pcs, p.envs = f"Replace {old['name']} by {new}", e.name, [pc.id], {lab.env(e)}
    by, lock = lab.by_name(e, "box", old["name"]), (get_setting(c.s, LOCKS, {}).get("locks") or {}).get(f"ctr|{old['name']}")
    if by and not body.get("only"):
        p.bad(f"{old['name']} stays on {e.name}: {finds(by)}. Only create {new} instead.")
    if lock and not body.get("only"):
        p.bad(f"{old['name']} is left as it is" + (f": {lock['why']}" if lock.get("why") else "") + f" ({lock.get('by', '')}). Allow its change again first.")
    plain, kept, left, mixed = [], [], [], []
    for _k, _e, v in lab.vms_of(cl=e):
        mine = [d for d in v.get("d") or [] if d[2] == old["name"] and not d[3]]
        if not mine:
            continue
        row = {"id": v.get("id") or "", "n": v["n"], "gib": max(1, round(sum(d[1] for d in mine) / GIB))}
        if any(d[2] != old["name"] for d in v.get("d") or [] if not d[3]):
            mixed.append(v["n"])
        pps = lab.protected_by(e, v)
        pds = [d["name"] for d in ((e.meta or {}).get("prot") or {}).get("pds") or [] if v["n"] in (d.get("vms") or [])]
        if pds:
            left.append((v["n"], f"it is in the protection domain {pds[0]}"))
        elif pps:
            off = sorted({k for _pc, x in pps for k in set(x["cats"]) & set(v.get("cats") or [])})
            other = [q.name for q in lab.policies(v) if set(q.secures) & set(off)] + [
                q["name"] for _pc, q in lab.planned_by(e, v) if any(set(s.get("cats") or []) & set(off) for s in q.get("stages") or [])
            ]
            if other:
                left.append((v["n"], f"its category {off[0]} is also what {other[0]} uses"))
            else:
                kept.append(row | {"off": off, "by": pps[0][1]["name"]})
            p.envs.add(lab.vm_env(e, v))
        else:
            plain.append(row)
            p.envs.add(lab.vm_env(e, v))
    settings = {k: old.get(k) for k in ("rf", "comp", "delay", "dedup", "ec", "adv", "res")}
    ext = e.meta["ext"]
    if not there:
        p.step(
            f"Create {new}",
            "The same settings" + (". This step alone is enough for the copies to find their container." if body.get("only") else f" as {old['name']}."),
            "container",
            pc=pc.id,
            clExt=ext,
            clName=e.name,
            name=new,
            set=settings,
        )
    if not body.get("only"):
        gib = sum(v["gib"] for v in plain)
        if plain:
            p.step(
                f"Move the disks of {n_of(len(plain), 'VM')}",
                f"{size(gib * GIB)}, one VM at a time, while they run: {words(v['n'] for v in plain[:6])}{' and others' if len(plain) > 6 else ''}.",
                "move",
                pc=pc.id,
                clExt=ext,
                clName=e.name,
                ctr=new,
                vms=plain,
            )
        if kept and not body.get("leave"):
            p.step(
                f"Move {words(v['n'] for v in kept[:4])}{' and others' if len(kept) > 4 else ''}",
                f"Nutanix does not move the disks of a protected VM: each leaves {words(dict.fromkeys(v['by'] for v in kept))}, its disks move, then it is back in. No new copy of it meanwhile.",
                "move",
                gate=True,
                pc=pc.id,
                clExt=ext,
                clName=e.name,
                ctr=new,
                vms=kept,
            )
        stays = len(left) + (len(kept) if body.get("leave") else 0)
        if not stays and body.get("del", True):
            p.step(
                f"Delete {old['name']}",
                "Once it is empty. Prism Central refuses it while a recovery point or an image is in it: then it stays, and you delete it later.",
                "delete",
                gate=True,
                pc=pc.id,
                what="container",
                id=old["id"],
                name=old["name"],
                where=e.name,
                soft=True,
            )
        elif stays:
            p.note(f"{old['name']} stays: {n_of(stays, 'VM')} still use{'s' if stays == 1 else ''} it.")
        need, free = gib * GIB * int(old.get("rf") or 2), ((e.meta or {}).get("cap") or {}).get("stoFree")
        if free is not None:
            (p.ok if free > 1.2 * need else p.bad)(f"{e.name} has {size(free)} free" + ("" if free > 1.2 * need else f": not enough to move {size(gib * GIB)}"))
    for n, why in left:
        p.warn(f"{n} stays in {old['name']}: {why}.")
    for n in mixed:
        p.warn(f"{n} has disks in several containers: all of them move to {new}.")
    p.note("Images and volume groups are not moved.")

    def look(get):
        hit = prismwrite.find_container(get, ext, new)
        if hit and not there:
            p.bad(f"{new} was created on {e.name} since the reading: press Read now.")
        return True

    if p.ask(pc, look):
        p.ok(f"{pc.name} answers" + (f", and {new} is there already: its settings stay as they are" if there else f", and the name {new} is free on {e.name}"))
    p.info = {"vms": [[v["n"], v["gib"], ""] for v in plain] + [[v["n"], v["gib"], v["by"]] for v in kept], "old": old["name"], "new": new}
    return p.end()


# ---------- 3. New subnet


# New subnet is in itopsnet.py (2.5d)


# ---------- 4. New storage container


def container(c: Ctx, body: dict) -> Plan:
    """The same container, with the same settings, on the clusters ticked."""
    lab = Lab(c)
    p = Plan(lab, "container")
    name, x = str(body.get("name") or "").strip(), body.get("set") or {}
    if not BOX_NAME.match(name):
        raise Stop(400, "A name of 1 to 75 letters, digits, dots, dashes or underscores.")
    rf = int(x.get("rf") or 2)
    if rf not in (1, 2, 3) or x.get("dedup", "OFF") not in ("OFF", "POST_PROCESS", "NONE") or x.get("ec", "OFF") not in ("OFF", "ON", "NONE"):
        raise Stop(400, "Settings Nutanix does not know.")
    adv, res = int(x.get("adv") or 0), int(x.get("res") or 0)
    if adv < 0 or res < 0 or (adv and res > adv):
        raise Stop(400, "The space kept cannot be more than the size shown to the VMs.")
    settings = {"rf": rf, "comp": bool(x.get("comp")), "delay": max(0, min(int(x.get("delay") or 0), 7 * 86400)), "dedup": x.get("dedup") or "OFF", "ec": x.get("ec") or "OFF", "adv": adv, "res": res}
    if not body.get("clusters"):
        raise Stop(400, "Tick at least one cluster.")
    said = [
        f"RF {rf}",
        ("inline compression" if not settings["delay"] else f"compression after {settings['delay'] // 60} minutes") if settings["comp"] else "no compression",
        *(["deduplication"] if settings["dedup"] == "POST_PROCESS" else []),
        *(["erasure coding"] if settings["ec"] == "ON" else []),
        *([f"{size(adv)} shown to the VMs"] if adv else []),
        *([f"{size(res)} kept for it"] if res else []),
    ]
    where = []
    for cid in most(dict.fromkeys(body["clusters"]), 20, "clusters"):
        e = lab.cluster(str(cid))
        pc = lab.pc_of(e)
        cap = (e.meta or {}).get("cap") or {}
        nodes = cap.get("nodes") or 0
        if nodes and rf == 3 and nodes < 5:
            p.bad(f"{e.name} has {n_of(nodes, 'node')}: 3 copies of the data need 5.")
        if nodes and settings["ec"] == "ON" and nodes < (6 if rf == 3 else 4):
            p.bad(f"{e.name} has {n_of(nodes, 'node')}: erasure coding needs {6 if rf == 3 else 4} with RF {rf}.")
        if cap.get("stoFree") is not None and res * rf > cap["stoFree"]:
            p.bad(f"{e.name} has {size(cap['stoFree'])} free: less than the space kept.")
        p.envs.add(lab.env(e))
        p.pcs.append(pc.id)
        where.append(e)
        p.step(f"Create {name} on {e.name}", ", ".join(said) + ".", "container", pc=pc.id, clExt=e.meta["ext"], clName=e.name, name=name, set=settings)
        if p.ask(pc, lambda get, e=e: prismwrite.find_container(get, e.meta["ext"], name) or "free") not in (None, "free"):
            p.bad(f"{e.name} has a container named {name} already.")
        else:
            p.ok(f"The name is free on {e.name}")
    pairs = [(a, q) for a in lab.cls for q in (lab.pps(lab.pc_of(a)) if lab.pc_of(a) else []) if (a.meta or {}).get("ext") in (q.get("from") or [])]
    for a, q in pairs:
        b = next((lab.by_ext[t] for t in q.get("to") or [] if t in lab.by_ext), None)
        if b is not None and a in where and b in where and a is not b:
            p.ok(f"{a.name} copies to {b.name}: with the same name on both, a copy finds its container")
            break
    p.title, p.place = f"Create the container {name}", words(e.name for e in where)
    return p.end()


# ---------- 5. New security policy


def _tier(v: dict) -> str:
    return next((t for t in v.get("cats") or [] if t.startswith("AppTier: ")), "")


def _port(proto: str, port: int) -> list:
    return [proto, int(port), int(port)]


def _who(lab: Lab, ip: str) -> str:
    """The name of an address: its VM, its component, or nothing."""
    w = lab.sec.by_ip.get(ip)
    if w is not None:
        return w.name
    e = next((e for e in lab.w.els.values() if ip in [str(a) for a in e.ips or []]), None)
    return e.name if e is not None else ""


def _where(lab: Lab, ip: str) -> str:
    """The subnet of Network an address is in."""
    try:
        n = int(ipaddress.IPv4Address(ip))
    except ValueError:
        return ""
    x = next((x for x in lab.subnets if x.lo <= n <= x.hi), None)
    return f"{x.name}" + (f" (VLAN {x.vlan})" if x.vlan else "") if x is not None else ""


def proposals(c: Ctx, lab: Lab, vms: list[tuple[Element, dict, str]]) -> list[dict]:
    """Who talks to these VMs, from Flow logs of the last 14 days: one line for each end, tier and port, the busiest first."""
    tier = {ip: t for _e, v, t in vms for ip in v.get("ips") or []}
    out: dict[tuple, dict] = {}
    for r in security._flows(c, set(tier), 24 * DAYS):
        src, dst, port, proto = str(r.src), str(r.dst), int(r.port or 0), str(r.proto or "").upper()
        if src in tier and dst in tier:
            if tier[src] == tier[dst]:
                continue  # inside a tier: the choice Between VMs of the same tier
            k = ("in", tier[dst], "tier", tier[src], proto, port)
        elif dst in tier:
            k = ("in", tier[dst], "ip", src, proto, port)
        elif src in tier:
            k = ("out", tier[src], "ip", dst, proto, port)
        else:
            continue
        if proto not in ("TCP", "UDP", "ICMP") or (proto != "ICMP" and not port):
            continue
        out.setdefault(k, {"dir": k[0], "tier": k[1], "far": k[2], "ip": k[3], "proto": proto, "port": port, "n": 0})["n"] += int(r.n or 0)
    for x in out.values():
        if x["far"] == "ip":
            x["name"], x["net"] = _who(lab, x["ip"]), _where(lab, x["ip"])
    rows = sorted(_by_range(lab, list(out.values())), key=lambda x: -x["n"])[:200]
    for x in rows:
        x["day"] = max(1, round(x.pop("n") / DAYS))
        x["on"] = x["far"] == "tier" or bool(x.get("name"))  # an address with no name is left for the admin to decide
    return rows


def _by_range(lab: Lab, rows: list[dict]) -> list[dict]:
    """Many addresses with no name, of the same subnet (or the same /24), that do the same: one line for their range."""
    groups: dict[tuple, list[dict]] = {}
    for x in rows:
        if x["far"] == "ip" and not x["name"]:
            ip = ipaddress.ip_address(x["ip"])
            net = next((s.cidr for s in lab.subnets if ip.version == 4 and s.lo <= int(ip) <= s.hi), "") or str(ipaddress.ip_network(f"{ip}/{24 if ip.version == 4 else 64}", strict=False))
            groups.setdefault((x["dir"], x["tier"], x["proto"], x["port"], net), []).append(x)
    many = {k: xs for k, xs in groups.items() if len(xs) >= MANY}
    gone = {id(x) for xs in many.values() for x in xs}
    return [x for x in rows if id(x) not in gone] + [
        {"dir": k[0], "tier": k[1], "far": "ip", "ip": k[4], "proto": k[2], "port": k[3], "n": sum(x["n"] for x in xs), "name": "", "net": xs[0]["net"], "many": len(xs)} for k, xs in many.items()
    ]


def _rules(p: Plan, body: dict, cat: str, tiers: set[str]) -> list[dict]:
    """The rules ticked or typed, checked: {"dir", "tier", "cats" | "net" | any, "ports"}."""
    out = []
    for r in most(body.get("rules"), 200, "rules"):
        tier = str(r.get("tier") or "")
        if tier and tier not in tiers:
            raise Stop(400, f"No VM ticked has {tier}.")
        one = {"dir": "out" if r.get("dir") == "out" else "in", "tier": tier, "ports": []}
        if r.get("far") == "tier":
            if str(r.get("ip")) not in tiers:
                raise Stop(400, f"No VM ticked has {r.get('ip')}.")
            one["cats"] = [cat, str(r["ip"])]
        elif r.get("far") == "any":
            pass
        else:
            try:
                one["net"] = str(ipaddress.ip_network(str(r.get("ip") or "").strip(), strict=False))
            except ValueError:
                raise Stop(400, f"{r.get('ip')} is not an address or a range.") from None
        proto, port = str(r.get("proto") or "TCP").upper(), str(r.get("port") or "").strip()
        if proto == "ICMP":
            one["ports"] = [["ICMP", 0, 0]]
        elif proto in ("TCP", "UDP") and port:
            for part in port.split(","):
                a, _, b = part.strip().partition("-")
                if not a.strip().isdigit() or (b and not b.strip().isdigit()) or not 1 <= int(a) <= int(b or a) <= 65535:
                    raise Stop(400, f"{port} is not a port: 443, or 5000-5010.")
                one["ports"].append([proto, int(a), int(b or a)])
        elif proto != "ANY":
            raise Stop(400, "Give the port of each rule.")
        if one not in out:
            out.append(one)
    return out


def _rule_text(r: dict, cat: str) -> str:
    far = r["cats"][1].split(": ")[1] if r.get("cats") else r.get("net") or "anywhere"
    near = r["tier"].split(": ")[1] if r.get("tier") else "every VM"
    ports = ", ".join(f"{a} {b}" if b == c_ else f"{a} {b}-{c_}" for a, b, c_ in r["ports"] if a != "ICMP") or ("ICMP" if r["ports"] else "every port")
    return f"{far} to {near}, {ports}" if r["dir"] == "in" else f"{near} to {far}, {ports}"


def policy(c: Ctx, body: dict) -> Plan:
    """A Flow policy for one application: its category, the VMs picked with their tier, who may reach them, in Monitor."""
    lab = Lab(c)
    p = Plan(lab, "policy")
    pc = lab.pcs.get(str(body.get("pc") or ""))
    if pc is None:
        raise Stop(400, "Choose the Prism Central where the VMs run.")
    vms = []
    for x in most(body.get("vms"), 500, "VMs"):
        e, v = lab.vm(str(x.get("ref")))
        if lab.pc_of(e) is not pc:
            raise Stop(400, f"{v['n']} does not run on {pc.name}.")
        t = str(x.get("tier") or "").strip()
        if t and not VALUE.match(t):
            raise Stop(400, "A tier is a word such as Web, App or DB.")
        vms.append((e, v, f"AppTier: {t}" if t else ""))
    if not vms:
        raise Stop(400, "Tick at least one VM.")
    p.more["rules"] = proposals(c, lab, vms)
    p.more["seen"] = security._has_flows(c)
    name, value = str(body.get("name") or "").strip(), str(body.get("value") or "").strip()
    if not name and body.get("peek"):  # the page asks only what Flow logs saw
        return p
    if not POLICY_NAME.match(name):
        raise Stop(400, "The name of a policy: 1 to 63 letters, digits, dashes, dots, spaces or underscores, such as app-payroll.")
    if not VALUE.match(value) or value.lower() == "unclassified":
        raise Stop(400, "Give the application its value of AppType, such as Payroll.")
    cat, tiers = f"AppType: {value}", {t for *_x, t in vms if t}
    pcs = [pc] + ([x for x in sorted(lab.pcs.values(), key=lambda x: x.name) if x is not pc and x.id in (body.get("also") or [])])
    known = {q.id: set(lab.cats(q).values()) for q in pcs}
    home, projects = _homes(p, lab, pcs, vms)
    for q in pcs:
        if projects.get(q.id):  # 2.6k: the categories of its project, asked now: another project may have the same ones
            known[q.id] = p.ask(q, lambda get, q=q: prismprojects.there(get, [cat, *sorted(tiers)], projects[q.id])) or set()
    if any(cat in known[q.id] for q in pcs) and any(x.name != name and cat in x.secures for x in lab.sec.pols.values()):
        other = next(x.name for x in lab.sec.pols.values() if x.name != name and cat in x.secures)
        p.bad(f"{cat} is already what {other} secures: choose another value, or take the VMs out of {other} first.")
    for q in pcs:
        if any(x.name == name and lab.source_pc(x) is q for x in lab.sec.pols.values()):
            p.bad(f"{q.name} has a security policy named {name} already.")
    rules, leaves = _rules(p, body, cat, tiers), []
    if body.get("out") != "ticked":
        rules.append({"dir": "out", "tier": "", "ports": []})  # everything out
    new = [k for k in [cat, *sorted(tiers)] if any(k not in known[q.id] for q in pcs)]
    for k in new:
        p.step(
            f"Create the category {k}",
            f"On {words(q.name for q in pcs)}{f', in the project {home}' if home else ''}.",
            "category",
            pcs=[q.id for q in pcs],
            pc=pc.id,
            key=k.partition(": ")[0],
            value=k.partition(": ")[2],
            projects=projects,
        )
    groups: dict[tuple, list] = {}
    for e, v, t in vms:
        p.envs.add(lab.vm_env(e, v))
        have = v.get("cats") or []
        off = [k for k in have if k.startswith("AppType: ") and k != cat] + ([k for k in have if k.startswith("AppTier: ") and k != t] if t else [])
        add = [k for k in (cat, t) if k and k not in have]
        gone = [x.name for x in lab.policies(v) if set(x.secures) & set(off)]
        leaves += [(v["n"], g) for g in gone]
        if add or off:
            groups.setdefault((tuple(add), tuple(off), bool(gone)), []).append({"id": v.get("id") or "", "n": v["n"]})
        for _pc, x in lab.protected_by(e, v):
            if set(x["cats"]) & set(off):
                p.bad(f"{v['n']} is copied by {x['name']} through {words(set(x['cats']) & set(off))}: give {x['name']} a category of its own first (Take VMs out does it).")
    for (add, off, gone), rows in sorted(groups.items(), key=lambda g: g[0][2]):
        p.step(
            f"Put {words(add) or 'the categories'} on {n_of(len(rows), 'VM')}" if add else f"Take {words(off)} off {n_of(len(rows), 'VM')}",
            words(v["n"] for v in rows[:8]) + (" and others" if len(rows) > 8 else "") + "." + (f" {words(off)} comes off." if off and add else ""),
            "tag",
            gate=gone,
            pc=pc.id,
            add=list(add),
            off=list(off),
            vms=rows,
            project=projects.get(pc.id, ""),
        )
    mode = "ENFORCE" if body.get("mode") == "ENFORCE" else "MONITOR"
    for q in pcs:
        logs = f"in the project {home}, without hit logs" if projects.get(q.id) else "hit logs on"
        p.step(
            f"Create {name} on {q.name}",
            f"{n_of(len(rules), 'rule')}, in Monitor, {logs}: " + "; ".join(_rule_text(r, cat) for r in rules[:6]) + ("; ..." if len(rules) > 6 else "") + ".",
            "policy",
            pc=q.id,
            name=name,
            cat=cat,
            rules=rules,
            within="DENY" if body.get("within") == "DENY" else "ALLOW",
            mode="MONITOR",
            descr=f"{value} - made by IT Factory",
            project=projects.get(q.id, ""),
        )
        p.pcs.append(q.id)
    if mode == "ENFORCE":
        p.bad("A new policy starts in Monitor. Once Flow logs saw its traffic, use Monitor to Enforce.")
    for q in pcs:
        hit = p.ask(q, lambda get: prismwrite.find(get, "policy", f"name eq '{prismwrite.q(name)}'", name=name))
        if hit:
            p.bad(f"{q.name} has a security policy named {name} already.")
        elif hit is not None:
            p.ok(f"{q.name} answers, and the name {name} is free there")
    for n, g in leaves:
        p.warn(f"{n} leaves {g}: its rules no longer apply to it.")
    if home:
        p.warn(
            f"{'This VM is' if len(vms) == 1 else 'These VMs are'} in the project {home} of {pc.name}: the categories and the policy are made in it, because a policy acts on the VMs of its own "
            "project only. Prism Central has hit logs outside projects only: Flow logs will not show what these rules would cut. Test each access yourself before Enforce."
        )
    if not any(r["dir"] == "in" for r in rules):
        p.warn("No rule lets anything in: in Monitor nothing is cut" + ("." if home else ", and Flow logs will show who calls."))
    p.title, p.place = f"Create {name}, in Monitor", words(q.name for q in pcs)
    return p.end()


def _homes(p: Plan, lab: Lab, pcs: list[Element], vms: list) -> tuple[str, dict[str, str]]:
    """2.6k: the project of Prism Central these VMs are in: its name, and its id on each Prism Central. Nothing when they are in none, or before 7.6."""
    pc, rows = pcs[0], [{"id": v.get("id") or "", "n": v["n"], "pj": v.get("pj") or ""} for _e, v, *_t in vms]
    got = p.ask(pc, lambda get: prismprojects.homes(get, rows)) or {}
    if len(set(got.values())) > 1:
        by: dict[str, list[str]] = {}
        for r in rows:
            by.setdefault((r["pj"] or "a project") if got[r["n"]] else "no project", []).append(r["n"])
        said = "; ".join(f"{words(ns[:5])}{' and others' if len(ns) > 5 else ''} in {pj}" for pj, ns in sorted(by.items()))
        p.bad(f"These VMs are not in the same project of {pc.name}: {said}. A policy acts on the VMs of its own project only: make one policy for each project.")
        return "", {}
    ext = next(iter(got.values()), "")
    if not ext:
        return "", {}
    name = next((r["pj"] for r in rows if r["pj"]), "") or "of these VMs"
    out = {pc.id: ext}
    for q in pcs[1:]:  # on another Prism Central the same project has another id: a VM of it there says which
        twin = next((v for _k, _e, v in lab.vms_of(pc=q) if v.get("id") and (v.get("pj") or "") == name), None)
        other = p.ask(q, lambda get, v=twin: (prismprojects.of_vm(get, v["id"]) if v else "") if prismprojects.aware(get) else None)
        if other:
            out[q.id] = other
        elif other is not None:
            p.warn(f"No VM of the project {name} runs on {q.name}: IT Factory cannot tell this project there, and makes the policy outside projects on it.")
    return name, out


# ---------- 6. New protection policy


def protect(c: Ctx, body: dict) -> Plan:
    """Copies of the VMs picked on another cluster, and the recovery plan that starts them there."""
    lab = Lab(c)
    p = Plan(lab, "protect")
    name = str(body.get("name") or "").strip()
    if not dr.NAME.match(name):
        raise Stop(400, "A name of 3 to 63 small letters, digits or dashes, such as pp-payroll.")
    vms = [lab.vm(str(r)) for r in most(body.get("vms"), 500, "VMs")]
    if not vms:
        raise Stop(400, "Pick at least one VM.")
    src = vms[0][0]
    if any(e.id != src.id for e, _v in vms):
        raise Stop(400, "The VMs of one policy run on the same cluster: make one policy for each cluster.")
    src, dst = lab.cluster(src.id), lab.cluster(str(body.get("to") or ""))
    if src is dst:
        raise Stop(400, "Choose another cluster for the copies.")
    pc, to = lab.pc_of(src), lab.pc_of(dst)
    rpo = int(body.get("rpo") if body.get("rpo") is not None else 3600)
    if rpo not in RPO:
        raise Stop(400, "Nutanix does not know this interval.")
    keep, to_keep = int(body.get("keep") or 24), int(body.get("toKeep") or 24)
    if rpo and not (1 <= keep <= 500 and 1 <= to_keep <= 500):
        raise Stop(400, "Keep 1 to 500 copies on each side.")
    for e, v in vms:
        p.envs.add(lab.vm_env(e, v))
        for _pc, x in lab.protected_by(e, v):
            p.bad(f"{v['n']} is copied by {x['name']} already.")
        if any(v["n"] in (d.get("vms") or []) for d in ((e.meta or {}).get("prot") or {}).get("pds") or []):
            p.bad(f"{v['n']} is in a protection domain: take it out of it first.")
    if any(x["name"] == name for x in lab.pps(pc)):
        p.bad(f"{pc.name} has a protection policy named {name} already.")
    if why := prismprojects.refused(pc, [v for _e, v in vms], "copies"):
        p.bad(why)
    own = body.get("own", True)
    cat = f"ProtectionPolicy: {name}" if own else str(body.get("cat") or "")
    pcs = [pc] + ([to] if to is not pc else [])
    if own:
        if any(cat not in lab.cats(q).values() for q in pcs):
            p.step(f"Create the category {cat}", f"On {words(q.name for q in pcs)}.", "category", pcs=[q.id for q in pcs], pc=pc.id, key="ProtectionPolicy", value=name)
        p.step(
            f"Put it on {n_of(len(vms), 'VM')}",
            words(v["n"] for _e, v in vms[:8]) + (" and others" if len(vms) > 8 else "") + ".",
            "tag",
            pc=pc.id,
            add=[cat],
            off=[],
            vms=[{"id": v.get("id") or "", "n": v["n"]} for _e, v in vms],
        )
    else:
        if cat not in lab.cats(pc).values():
            raise Stop(400, "Choose a category the VMs have.")
        others = [v["n"] for _k, _e, v in lab.vms_of(pc=pc) if cat in (v.get("cats") or []) and not any(v is y for _x, y in vms)]
        missing = [v["n"] for _e, v in vms if cat not in (v.get("cats") or [])]
        if missing:
            p.bad(f"{words(missing[:5])} {'does' if len(missing) == 1 else 'do'} not have the category {cat}.")
        if others:
            p.warn(f"{n_of(len(others), 'other VM')} {'has' if len(others) == 1 else 'have'} {cat}, and will be copied too: {words(others[:5])}.")
    kind = "APPLICATION_CONSISTENT" if body.get("type") == "APPLICATION_CONSISTENT" else "CRASH_CONSISTENT"
    dms = {q.id: p.ask(q, prismwrite.domain_manager) for q in pcs}
    every = _every(rpo)
    p.step(
        f"Create {name}",
        f"{src.name} to {dst.name} {every}, and the way back after a failover" + (f"; {n_of(keep, 'copy', 'copies')} kept on {src.name}, {to_keep} on {dst.name}" if rpo else "") + ".",
        "protect",
        pc=pc.id,
        name=name,
        cat=cat,
        cl=src.meta["ext"],
        toCl=dst.meta["ext"],
        dm=dms.get(pc.id) or "",
        toDm=dms.get(to.id) or "",
        rpo=rpo,
        type=kind,
        keep=keep,
        toKeep=to_keep,
    )
    p.pcs = [q.id for q in pcs]
    here, there = {d[2] for _e, v in vms for d in v.get("d") or [] if d[2] and not d[3]}, {x["name"] for x in lab.boxes(dst)}
    for b in sorted(here - there):
        p.warn(f"{b} is missing on {dst.name}: the copies go to another container there. Same name on every cluster, Storage containers, creates it.")
    if here and here <= there:
        p.ok(f"{words(sorted(here))} {'is' if len(here) == 1 else 'are'} on {dst.name} too: the copies find their container")
    secured = {x.name for _e, v in vms for x in lab.policies(v)}
    for s in sorted(secured):
        if to is not pc and not any(x.name == s and lab.source_pc(x) is to for x in lab.sec.pols.values()):
            p.warn(f"{s} is not on {to.name}: after a failover, these VMs have no security policy there.")
    if any(v for v in dms.values()):
        p.ok(f"{words(q.name for q in pcs)} answer{'s' if len(pcs) == 1 else ''}")
    plan = body.get("plan") or {}
    if plan.get("on"):
        if to is pc:
            p.bad("A recovery plan needs the copies on another Prism Central.")
        else:
            _plan(c, p, lab, plan, name, vms, pc, to, dst, body)
    p.title = f"Create {name}" + (f" and {plan.get('name')}" if plan.get("on") and plan.get("name") else "")
    p.place = words(q.name for q in pcs)
    return p.end()


def _every(rpo: int) -> str:
    """How often, in words."""
    if not rpo:
        return "at every write (synchronous)"
    for n, w in ((604800, "week"), (86400, "day"), (3600, "hour"), (60, "minute")):
        if rpo % n == 0:
            return f"every {w}" if rpo == n else f"every {rpo // n} {w}s"
    return f"every {rpo} seconds"


def _plan(c: Ctx, p: Plan, lab: Lab, plan: dict, name: str, vms: list, pc: Element, to: Element, dst: Element, body: dict) -> None:
    """The recovery plan after the policy: the steps of Disaster recovery, all waiting where the environment needs it."""
    key, value = "RecoveryPlan", str(plan.get("name") or "").strip()
    try:
        x = dr.check(
            lab,
            "new",
            {
                "pc": pc.id,
                "toPc": to.id,
                "toCls": [dst.id],
                "plan": value,
                "cat": {"key": key, "value": value, "new": f"{key}: {value}" not in lab.cats(pc).values()},
                "vms": [{"cl": e.id, "id": v.get("id") or v["n"]} for e, v in vms],
            },
            True,
        )
    except Stop as e:
        p.bad(str(e.message if hasattr(e, "message") else e))
        return
    for st in dr.plan_steps(lab, x, "", bool(plan.get("tests", True)), "all" if plan.get("order") == "all" else "tier"):
        p.step(st["what"], st["detail"] + ".", "dr", gate=True, pc=st.get("pc") or pc.id, st=st)
    stages = next((st["st"]["stages"] for st in p.steps if st["do"] == "dr" and st["st"]["do"] == "plan"), [])
    p.info["order"] = [{"name": (sg["tier"] or "The others") if len(stages) > 1 else "Together", "vms": sg["vms"]} for sg in stages]


# ---------- 7. Monitor to Enforce, and back


def _policies(lab: Lab, ids) -> list:
    """The Flow policies chosen: one policy, on one Prism Central or on several."""
    out = [lab.sec.pols[i] for i in dict.fromkeys(ids or []) if i in lab.sec.pols and lab.source_pc(lab.sec.pols[i]) is not None]
    if not out or len({p.name for p in out}) > 1:
        raise Stop(400, "Choose a security policy of the last reading.")
    if any(p.kind != "application" for p in out):
        raise Stop(400, "Monitor to Enforce is for the policy of an application.")
    return out


def uncovered(c: Ctx, lab: Lab, pol) -> list[dict]:
    """What Flow logs saw in 14 days on the VMs of a policy, and that no rule allows: what Enforce would cut."""
    sec = lab.sec
    mine = {str(a): w for w in sec.guards(pol) for a in w.addrs}
    rules = sec.by_pol.get(pol.id, [])
    out, seen = {}, [0, 0]

    def allowed(near, far_ip: str, d: str, proto: str, port: int) -> bool:
        far = mine.get(far_ip)
        for r in rules:
            if r.dir == "within":
                if far is not None and r.act != "deny" and sec.applies(r, near) and sec.applies(r, far):
                    return True
            elif r.dir == d and sec.applies(r, near):
                if any(security._matches(sec, pol.source, e, far_ip) for e in (r.src if d == "in" else r.dst)) and security._port_ok(r.ports, proto, port):
                    return True
        return False

    for r in security._flows(c, set(mine), 24 * DAYS):
        src, dst, port, proto, n = str(r.src), str(r.dst), int(r.port or 0), str(r.proto or "").upper(), int(r.n or 0)
        for d, near_ip, far_ip in (("in", dst, src), ("out", src, dst)):
            near = mine.get(near_ip)
            if near is None or (d == "out" and far_ip in mine):  # between two of its VMs: looked at once, at the one that answers
                continue
            if allowed(near, far_ip, d, proto, port):
                seen[0] += n
                continue
            tier = next((t for t in near.labels if t.startswith("AppTier: ")), "")
            k = (d, tier, far_ip, proto, port)
            x = out.setdefault(k, {"key": "|".join(map(str, k)), "dir": d, "tier": tier, "ip": far_ip, "proto": proto, "port": port, "n": 0, "vms": set()})
            x["n"] += n
            x["vms"].add(near.name)
            seen[1] += n
    rows = sorted(out.values(), key=lambda x: -x["n"])[:100]
    for x in rows:
        x |= {"day": max(1, round(x.pop("n") / DAYS)), "vms": sorted(x["vms"])[:5], "name": _who(lab, x["ip"]), "net": _where(lab, x["ip"])}
    return [{"matched": seen[0], "rows": rows}]


def enforce(c: Ctx, body: dict) -> Plan:
    """A policy goes from Monitor to Enforce, once each flow that no rule allows has an answer."""
    lab = Lab(c)
    p = Plan(lab, "enforce")
    pols = _policies(lab, body.get("policy"))
    ready = [x for x in pols if x.mode == "monitor"]
    first = (ready or pols)[0]
    got = uncovered(c, lab, first)[0]
    vms = [(e, v) for x in pols for _k, e, v in lab.guarded(x)]
    answers = {str(a.get("key")): a.get("do") for a in body.get("answers") or []}
    p.envs = {lab.vm_env(e, v) for e, v in vms} or {approval.NONE}
    p.more |= {
        "flows": got["rows"],
        "matched": got["matched"],
        "seen": security._has_flows(c),
        "vms": [v["n"] for _e, v in vms][:200],
        "rulesN": len(lab.sec.by_pol.get(first.id, [])),
        "since": itops._time(first.since),
        "days": DAYS,
        "project": False,
    }
    if not ready:
        p.bad(f"{first.name} is in {'Enforce' if first.mode == 'enforced' else 'Save'} already.")
    app = [k for k in first.secures if k.startswith("AppType: ")] or list(first.secures)
    if len(app) != 1:
        p.bad(f"{first.name} secures {words(first.secures) or 'nothing IT Factory can name'}: change this one in Prism Central.")
        return p.end()
    open_ = [x for x in got["rows"] if answers.get(x["key"]) not in ("allow", "cut")]
    if open_:
        p.bad(f"Answer {n_of(len(open_), 'flow')} first: allow it, or cut it.")
    allow = [
        {"dir": x["dir"], "tier": x["tier"], "net": f"{x['ip']}/32", "ports": [["ICMP", 0, 0]] if x["proto"] == "ICMP" else [_port(x["proto"], x["port"])]}
        for x in got["rows"]
        if answers.get(x["key"]) == "allow"
    ]
    cut = [x for x in got["rows"] if answers.get(x["key"]) == "cut"]
    for x in ready:
        pc = lab.source_pc(x)
        on = f" on {pc.name}" if len(ready) > 1 else ""
        if allow:
            p.step(f"Add {n_of(len(allow), 'rule')} to {x.name}{on}", "; ".join(_rule_text(r, app[0]) for r in allow) + ".", "rules", gate=True, pc=pc.id, id=x.ext, cat=app[0], rules=allow)
        names_ = [v["n"] for _k, _e, v in lab.guarded(x)]
        p.step(
            f"Move {x.name} from Monitor to Enforce{on}",
            (f"For {words(names_[:6])}{' and others' if len(names_) > 6 else ''}." if names_ else "It secures no VM today.")
            + (" Cut: " + "; ".join(f"{f['name'] or f['ip']} {'to' if f['dir'] == 'in' else 'from'} {words(f['vms'][:3])}, {f['proto']} {f['port']}" for f in cut[:6]) + "." if cut else ""),
            "mode",
            gate=True,
            pc=pc.id,
            id=x.ext,
            mode="ENFORCE",
        )
        p.pcs.append(pc.id)

        def look(get, x=x, pc=pc):
            doc, _ = prismwrite.read(get, "policy", x.ext)
            if doc.get("state") != "MONITOR":
                p.bad(f"{x.name} is now in {doc.get('state', '').capitalize()} on {pc.name}: read it again.")
            p.more["project"] = p.more["project"] or bool(prismprojects.clean(doc.get("projectExtId")))
            return True

        if p.ask(pc, look):
            p.ok(f"{pc.name} answers, and {x.name} is in Monitor there")
    if p.more["project"]:
        p.warn(f"{first.name} is in a project of Prism Central, where there are no hit logs: IT Factory cannot say what Enforce would cut. Test each access yourself first.")
    elif not p.more["seen"]:
        p.warn("Flow logs saw nothing in 14 days: IT Factory cannot say what Enforce would cut. Turn Flow logs on first (step 28 of the deployment guide).")
    elif not got["rows"] and not got["matched"]:  # 2.6k: before, this said that all was well
        p.warn(f"Flow logs saw no connection of these VMs in {DAYS} days: IT Factory cannot say what Enforce would cut.")
    elif not got["rows"]:
        p.ok(f"In {DAYS} days, every connection seen matched a rule")
    p.note("If something stops working after it: Back to Monitor runs at once, with no approval.")
    p.title, p.place = f"{first.name}: Monitor to Enforce", words(lab.source_pc(x).name for x in ready or pols)
    return p.end()


def monitor(c: Ctx, body: dict) -> Plan:
    """Back to Monitor: nothing is cut any more. It never waits."""
    lab = Lab(c)
    p = Plan(lab, "monitor")
    pols = [x for x in _policies(lab, body.get("policy")) if x.mode == "enforced"]
    if not pols:
        raise Stop(409, "This policy is not in Enforce.")
    for x in pols:
        pc = lab.source_pc(x)
        p.envs |= {lab.vm_env(e, v) for _k, e, v in lab.guarded(x)} or {approval.NONE}
        p.step(f"Move {x.name} back to Monitor", f"On {pc.name}: nothing is cut any more, and Flow logs show what the rules would stop.", "mode", pc=pc.id, id=x.ext, mode="MONITOR")
        p.pcs.append(pc.id)
    p.title, p.place = f"{pols[0].name}: back to Monitor", words(lab.source_pc(x).name for x in pols)
    return p.end()


# ---------- 8. Take VMs out


def _own(lab: Lab, p: Plan, pc: Element, pol: dict, leaving: set[str]) -> None:
    """A protection policy gets a category of its own, on the VMs that stay, so that a VM can leave it and keep its other categories."""
    cat = f"ProtectionPolicy: {pol['name']}"
    pcs = [pc] + [q for q in dict.fromkeys(lab.pc_of(lab.by_ext[t]) for t in [*pol.get("to", []), *pol.get("from", [])] if t in lab.by_ext) if q is not None and q is not pc]
    if any(cat not in lab.cats(q).values() for q in pcs):
        p.step(
            f"Create the category {cat}",
            f"On {words(q.name for q in pcs)}: {pol['name']} gets a category of its own.",
            "category",
            gate=True,
            pcs=[q.id for q in pcs],
            pc=pc.id,
            key="ProtectionPolicy",
            value=pol["name"],
        )
    stay = [v for _k, _e, v in lab.vms_of(pc=pc) if set(pol["cats"]) & set(v.get("cats") or []) and str(v.get("id")) not in leaving and cat not in (v.get("cats") or [])]
    if stay:
        p.step(
            f"Put it on the {n_of(len(stay), 'VM')} that stay{'s' if len(stay) == 1 else ''}",
            words(v["n"] for v in stay[:8]) + (" and others" if len(stay) > 8 else "") + ".",
            "tag",
            gate=True,
            pc=pc.id,
            add=[cat],
            off=[],
            vms=[{"id": v.get("id") or "", "n": v["n"]} for v in stay],
        )
    p.step(f"{pol['name']} protects {cat} only", f"And no longer {words(pol['cats'])}: the VMs that stay keep their copies.", "ppcats", gate=True, pc=pc.id, id=pol["id"], cats=[cat])


def out(c: Ctx, body: dict) -> Plan:
    """VMs leave a security policy, a protection policy or a recovery plan, and lose what it gave them."""
    lab = Lab(c)
    p = Plan(lab, "out")
    rows, lost, leave_pp, leave_plan = [], [], {}, {}
    for x in most(body.get("out"), 300, "VMs"):
        e, v = lab.vm(str(x.get("ref")))
        pc = lab.pc_of(e)
        mine = set(v.get("cats") or [])
        sec = [q for q in lab.policies(v) if q.id in (x.get("sec") or [])]
        pps = [q for _pc, q in lab.protected_by(e, v) if q["id"] in (x.get("pp") or [])]
        plans = [(at, q) for at, q in lab.planned_by(e, v) if q.get("id") in (x.get("plan") or [])]
        if not (sec or pps or plans):
            continue
        rows.append((e, v, pc))
        p.envs.add(lab.vm_env(e, v))
        p.pcs.append(pc.id)
        for q in pps:
            leave_pp.setdefault((pc.id, q["id"]), (pc, q, []))[2].append(v)
        for at, q in plans:
            leave_plan.setdefault(q["id"], (at, q, []))[2].append((e, v))
        off_sec = {k for q in sec for k in mine & set(q.secures)}
        lost.append({"v": v, "e": e, "pc": pc, "sec": sec, "off": off_sec})
    if not rows:
        raise Stop(400, "Tick what each VM leaves.")
    # what a security policy takes away may also be how a protection policy or a plan finds the VM: those get a category of their own first
    own = set()
    for x in lost:
        for _pc, q in lab.protected_by(x["e"], x["v"]):
            k = (x["pc"].id, q["id"])
            if k not in leave_pp and x["off"] & set(q["cats"]) and not (set(q["cats"]) - x["off"]) & set(x["v"].get("cats") or []):
                own.add(k)
        for _at, q in lab.planned_by(x["e"], x["v"]):
            if q["id"] not in leave_plan and any(x["off"] & set(s.get("cats") or []) for s in q.get("stages") or []):
                p.bad(f"{q['name']} starts {x['v']['n']} by {words(sorted(x['off']))}: tick {q['name']} too, or change the plan in Prism Central.")
    for _at, q, vs in leave_plan.values():
        cats = {k for s in q.get("stages") or [] for k in s.get("cats") or []}
        both = [set(g) for s in q.get("stages") or [] for g in s.get("all") or []]  # two categories together: without one of them, the VM is out
        its = {k for k in cats if k.startswith("RecoveryPlan: ")}  # no other policy uses these
        if its and cats - {k for g in both for k in g} <= its and all(g & its for g in both):
            off = sorted({k for _e, v in vs for k in set(v.get("cats") or []) & its})
            src = lab.pc_of(vs[0][0])
            left = len(dr.members(lab, q, [])) - len(vs)
            p.step(
                f"Take {n_of(len(vs), 'VM')} out of {q['name']}",
                f"{words(v['n'] for _e, v in vs[:8])}: {words(off)} comes off. " + (f"The {n_of(left, 'other')} stay{'s' if left == 1 else ''}." if left else f"{q['name']} then starts no VM."),
                "tag",
                gate=True,
                pc=src.id,
                add=[],
                off=off,
                vms=[{"id": v.get("id") or "", "n": v["n"]} for _e, v in vs],
            )
        else:
            p.bad(f"{q['name']} starts its VMs by {words(sorted(cats))}, which other policies use: take the VM out in Disaster recovery, its page gives the plan a category of its own.")
        p.warn(f"{words(v['n'] for _e, v in vs[:5])} no longer start{'s' if len(vs) == 1 else ''} on the other site after a disaster ({q['name']}).")
    for k, (pc, q, vs) in leave_pp.items():
        used = {t for e, v in ((lab.w.vms[r][0], lab.w.vms[r][1]) for r in lab.w.vms) if any(v is y for y in vs) for pol in lab.policies(v) for t in pol.secures} | {
            t for _at, pl in lab.plans() if pl["id"] not in leave_plan for s in pl.get("stages") or [] for t in s.get("cats") or []
        }
        off = sorted({t for v in vs for t in set(v.get("cats") or []) & set(q["cats"])})
        if set(off) & used or k in own:
            _own(lab, p, pc, q, {str(v.get("id")) for v in vs})
            off = []
        if off:
            left = sum(1 for _k, _e, v in lab.vms_of(pc=pc) if set(q["cats"]) & set(v.get("cats") or [])) - len(vs)
            p.step(
                f"Take {n_of(len(vs), 'VM')} out of {q['name']}",
                f"{words(v['n'] for v in vs[:8])}: {words(off)} comes off. " + (f"The {n_of(left, 'other')} stay{'s' if left == 1 else ''}." if left else f"{q['name']} then copies no VM."),
                "tag",
                gate=True,
                pc=pc.id,
                add=[],
                off=off,
                vms=[{"id": v.get("id") or "", "n": v["n"]} for v in vs],
            )
        p.warn(f"No new copy of {words(v['n'] for v in vs[:5])} ({q['name']}). The copies already made stay until they expire.")
    for pc_id, pp_id in own:
        pc = lab.pcs[pc_id]
        _own(lab, p, pc, next(q for q in lab.pps(pc) if q["id"] == pp_id), set())
    groups: dict[tuple, list] = {}
    for x in lost:
        if x["off"]:
            unc = [UNCLASSIFIED] if UNCLASSIFIED in lab.cats(x["pc"]).values() and any(k.startswith("AppType: ") for k in x["off"]) else []
            groups.setdefault((x["pc"].id, tuple(sorted(x["off"])), tuple(unc), words(q.name for q in x["sec"])), []).append(x["v"])
    for (pid, off, add, names_), vs in groups.items():
        p.step(
            f"Take {n_of(len(vs), 'VM')} out of {names_}",
            f"{words(v['n'] for v in vs[:8])}: {words(off)} comes off" + (f", {words(add)} comes on, as on every VM in no policy" if add else "") + ".",
            "tag",
            gate=True,
            pc=pid,
            add=list(add),
            off=list(off),
            vms=[{"id": v.get("id") or "", "n": v["n"]} for v in vs],
        )
        p.warn(f"The rules of {names_} no longer apply to {words(v['n'] for v in vs[:5])}.")
    for pc in dict.fromkeys(pc for _e, _v, pc in rows):
        ids = [v for _e, v, q in rows if q is pc]

        def look(get, ids=ids):
            for v in ids[:50]:
                prismwrite.vm(get, str(v.get("id")))
            return True

        if p.ask(pc, look):
            p.ok(f"{pc.name} answers, and {'this VM is' if len(ids) == 1 else 'these VMs are'} there")
    for x in lost:
        stays = (
            [q.name for q in lab.policies(x["v"]) if q not in x["sec"]]
            + [q["name"] for _pc, q in lab.protected_by(x["e"], x["v"]) if (x["pc"].id, q["id"]) not in leave_pp]
            + [q["name"] for _at, q in lab.planned_by(x["e"], x["v"]) if q["id"] not in leave_plan]
        )
        if stays:
            p.ok(f"{x['v']['n']} stays in {words(stays)}")
    what = [q.name for x in lost for q in x["sec"]] + [q["name"] for _pc, q, _v in leave_pp.values()] + [q["name"] for _at, q, _v in leave_plan.values()]
    p.title = f"Take {words(v['n'] for _e, v, _pc in rows[:3])}{' and others' if len(rows) > 3 else ''} out of {words(dict.fromkeys(what))}"
    p.place = words(dict.fromkeys(pc.name for _e, _v, pc in rows))
    return p.end()


# ---------- 9. Delete, and create again


def delete(c: Ctx, body: dict) -> Plan:
    """What still uses it first; refused while something does. Its settings are kept, to create it again."""
    lab = Lab(c)
    p = Plan(lab, "delete")
    what, items = str(body.get("what") or ""), body.get("items") or []
    if what not in WHAT:
        raise Stop(400, "Choose what to delete.")
    if not items:
        raise Stop(400, "Choose which one.")
    names_, where, uses = [], [], p.info.setdefault("uses", [])
    for it in most(items, 20, "places"):
        pc = lab.pcs.get(str(it.get("pc")))
        if pc is None:
            raise Stop(400, "This Prism Central is not in Components.")
        i = str(it.get("id") or "")
        fn = {"subnet": _del_subnet, "container": _del_box, "policy": _del_policy, "protect": _del_protect, "plan": _del_plan, "category": _del_category}[what]
        name, on = fn(p, lab, pc, i)
        names_.append(name)
        where.append(on)
        p.pcs.append(pc.id)
    if len(set(names_)) > 1:
        raise Stop(400, "One name at a time: each delete is read and typed.")
    name = names_[0]
    p.typed, p.place = name, words(dict.fromkeys(where))
    p.title = f"Delete the {WHAT[what]} {name}"
    p.info["kept"] = "Its settings stay in the change: Create it again makes the same one." if what != "category" else "Its name stays in the change: Create it again makes the same value, on no VM."
    p.envs = p.envs or {approval.NONE}
    if not uses:
        p.info["uses"] = []
    return p.end()


def _del_subnet(p: Plan, lab: Lab, pc: Element, i: str) -> tuple[str, str]:
    net = next((n for n in lab.nets.get(pc.id, []) if n["id"] == i), None)
    if net is None:
        raise Stop(409, "This subnet is not in the last reading any more.")
    e = lab.by_ext.get(net.get("cluster"))
    on = e.name if e is not None else pc.name
    p.envs |= lab.net_envs(net)
    if e is not None and lab.by_name(e, "net", net["name"]):
        p.bad(f"On {on}, {finds(lab.by_name(e, 'net', net['name']))}.")
    for _at, q, _az in _plan_uses(lab, pc, net):
        p.bad(f"The recovery plan {q['name']} maps {net['name']} on {on}: change the plan first.")

    def look(get):
        doc, _ = prismwrite.read(get, "subnet", i)
        n = prismwrite.subnet_cards(get, i)
        if n:
            here = [v["n"] for _k, _e, v in lab.vms_of(cl=e) if any(x.get("name") == net["name"] for x in lab.vm_nics(v))] if e is not None else []
            p.bad(f"On {on}, {n_of(n, 'VM card')} {'is' if n == 1 else 'are'} on {net['name']}" + (f": {words(here[:5])}{' and others' if len(here) > 5 else ''}." if here else "."))
        return doc

    doc = p.ask(pc, look)
    if doc is not None:
        if not any("VM card" in x for x in p.errors):
            p.ok(f"No VM has a card on it on {on}")
        used = (doc.get("ipUsage") or {}).get("numAssignedIPs")
        if used:
            p.warn(f"Its pool gave {n_of(int(used), 'address', 'addresses')} on {on}.")
        if not any("recovery plan" in x for x in p.errors):
            p.ok(f"No recovery plan maps it on {on}")
    p.step(
        f"Delete {net['name']} on {on}",
        f"VLAN {net.get('vlan') or 'none'}" + (f", {net['cidr']}" if net.get("cidr") else "") + (f", pool {net['pool'][0][0]} to {net['pool'][0][1]}" if net.get("pool") else "") + ".",
        "delete",
        gate=True,
        pc=pc.id,
        what="subnet",
        id=i,
        name=net["name"],
        where=on,
        cidr=net.get("cidr") or "",
        vlan=net.get("vlan") or "",
    )
    return net["name"], on


def _del_box(p: Plan, lab: Lab, pc: Element, i: str) -> tuple[str, str]:
    e, x = next(((e, x) for e in lab.clusters_of(pc) for x in lab.boxes(e) if x.get("id") == i), (None, None))
    if e is None:
        raise Stop(409, "This container is not in the last reading any more.")
    p.envs.add(lab.env(e))
    from .itopsclean import OWN_NAMES
    if x.get("internal") or OWN_NAMES.fullmatch(x["name"].lower()):  # 2.6d: made by Objects, Files or Prism itself (Jerem, 21 December 2026, 08:21)
        p.bad(f"{x['name']} on {e.name} is made by Objects, Nutanix Files or Prism itself, for its own data: it goes when what made it is deleted there.")
    if lab.by_name(e, "box", x["name"]):
        p.bad(f"On {e.name}, {finds(lab.by_name(e, 'box', x['name']))}.")
    here = [v["n"] for _k, _e, v in lab.vms_of(cl=e) if any(d[2] == x["name"] and not d[3] for d in v.get("d") or [])]
    if here:
        p.bad(f"On {e.name}, {n_of(len(here), 'VM')} {'has' if len(here) == 1 else 'have'} disks in {x['name']}: {words(here[:5])}{' and others' if len(here) > 5 else ''}.")
    else:
        p.ok(f"No VM has a disk in it on {e.name}")
    vg = [g["name"] for g in lab.volumes.kept(e).get("rows") or [] if x["id"] in (g.get("ctrs") or [])]
    if vg:  # 2.6d: Objects, NKP and NDB keep their disks in volume groups
        p.bad(f"On {e.name}, the volume group{'s' * (len(vg) > 1)} {words(vg[:5])} {'have' if len(vg) > 1 else 'has'} disks in {x['name']}.")
    if x.get("used") is None:
        p.bad(f"The size of {x['name']} on {e.name} is not read: IT Factory deletes a container only once it is seen empty. Read {pc.name} again.")
    elif x["used"] >= MIB:
        p.bad(f"It still holds {size(x['used'])} on {e.name}: a disk, an image, a volume group or a recovery point. Empty it first.")
    if p.ask(pc, lambda get: prismwrite.read(get, "container", i)) is not None:
        p.ok(f"{pc.name} answers, and it is still there")
    p.step(
        f"Delete {x['name']} on {e.name}",
        f"RF {x.get('rf') or 2}, {'compression' if x.get('comp') else 'no compression'}{', erasure coding' if x.get('ec') == 'ON' else ''}.",
        "delete",
        gate=True,
        pc=pc.id,
        what="container",
        id=i,
        name=x["name"],
        where=e.name,
    )
    return x["name"], e.name


def _del_vg(p: Plan, lab: Lab, pc: Element, i: str) -> tuple[str, str]:
    """2.5d: a volume group that nothing uses, with its data. From Clean up only: one that is used, or that IT Factory cannot be sure of, stays."""
    e, g = next(((e, g) for e in lab.clusters_of(pc) for g in lab.volumes.kept(e).get("rows") or [] if g["id"] == i), (None, None))
    if e is None:
        raise Stop(409, "This volume group is not in the last reading any more.")
    p.envs.add(lab.env(e))
    x = lab.volumes.look(e, g)
    if x["state"] == "used":
        p.bad(f"{words([b['n'] for b in x['by']][:5])}{' and others' if len(x['by']) > 5 else ''} {'uses' if len(x['by']) == 1 else 'use'} it.")
    elif x["state"] != "free":
        p.bad(x["why"] + ".")

    def look(get):
        doc, _ = prismwrite.read(get, "vg", i)
        vms, clients = prismwrite.vg_users(get, i, doc)
        if vms or clients:
            p.bad(f"On {e.name}, {itops._linked(len(vms), clients)} connected to it now.")
        had = prismwrite.vg_cats(get, i)
        for q in lab.pps(pc):
            if had & {c for c, name in lab.cats(pc).items() if name in (q.get("cats") or [])}:
                p.bad(f"The protection policy {q['name']} copies it.")
        return True

    if not p.errors and p.ask(pc, look) and not p.errors:
        p.ok("No VM and no iSCSI client is connected to it, and no protection policy copies it")
    p.warn(f"Its data is deleted with it{f': {size(g["size"])}' if g.get('size') else ''}. Nothing can create it again.")
    p.step(
        f"Delete {g['name']} on {e.name}",
        (f"{n_of(g['disks'], 'disk')}, {size(g['size'] or 0)}, with the data." if g.get("disks") else "With its data."),
        "delete",
        gate=True,
        pc=pc.id,
        what="vg",
        id=i,
        name=g["name"],
        where=e.name,
    )
    return g["name"], e.name


def _del_policy(p: Plan, lab: Lab, pc: Element, i: str) -> tuple[str, str]:
    x = next((x for x in lab.sec.pols.values() if x.ext == i and lab.source_pc(x) is pc), None)
    if x is None:
        raise Stop(409, "This security policy is not in the last reading any more.")
    vms = lab.guarded(x)
    p.envs |= {lab.vm_env(e, v) for _k, e, v in vms} or {approval.NONE}
    alone = [v["n"] for _k, _e, v in vms if [q for q in lab.policies(v) if q is not x] == []]
    if alone:
        p.warn(f"On {pc.name}, {n_of(len(alone), 'VM')} will be in no security policy: {words(alone[:8])}{' and others' if len(alone) > 8 else ''}.")
    else:
        p.ok(f"No VM loses its last security policy on {pc.name}")
    if x.mode == "enforced" and vms:
        p.warn("It is in Enforce: what it cuts today will pass.")
    if p.ask(pc, lambda get: prismwrite.read(get, "policy", i)) is not None:
        p.ok(f"{pc.name} answers, and it is still there")
    p.step(
        f"Delete {x.name} on {pc.name}",
        f"It secures {words(x.secures) or 'nothing'}, with {n_of(len(lab.sec.by_pol.get(x.id, [])), 'rule')}. The category and its VMs stay.",
        "delete",
        gate=True,
        pc=pc.id,
        what="policy",
        id=i,
        name=x.name,
        where=pc.name,
    )
    return x.name, pc.name


def _del_protect(p: Plan, lab: Lab, pc: Element, i: str) -> tuple[str, str]:
    x = next((x for x in lab.pps(pc) if x["id"] == i), None)
    if x is None:
        raise Stop(409, "This protection policy is not in the last reading any more.")
    vms = [(e, v) for _k, e, v in lab.vms_of(pc=pc) if set(x["cats"]) & set(v.get("cats") or [])]
    p.envs |= {lab.vm_env(e, v) for e, v in vms} or {approval.NONE}
    if vms:
        p.warn(f"{n_of(len(vms), 'VM')} will have no new copy: {words(v['n'] for _e, v in vms[:8])}{' and others' if len(vms) > 8 else ''}. The copies already made stay until they expire.")
    else:
        p.ok("It copies no VM")
    for _at, q in {id(q): (at, q) for _e, v in vms for at, q in lab.planned_by(_e, v)}.values():
        p.warn(f"The recovery plan {q['name']} starts these VMs from their copies: it will have none newer.")
    if p.ask(pc, lambda get: prismwrite.read(get, "protect", i)) is not None:
        p.ok(f"{pc.name} answers, and it is still there")
    to = [lab.by_ext[t].name for t in x.get("to") or [] if t in lab.by_ext]
    p.step(
        f"Delete {x['name']} on {pc.name}",
        f"It copies {words(x['cats']) or 'nothing'} {_every(int(x['rpo'])) if x.get('rpo') is not None else ''}" + (f" to {words(to)}" if to else "") + ".",
        "delete",
        gate=True,
        pc=pc.id,
        what="protect",
        id=i,
        name=x["name"],
        where=pc.name,
    )
    return x["name"], pc.name


def _del_plan(p: Plan, lab: Lab, pc: Element, i: str) -> tuple[str, str]:
    at, x = next(((at, x) for at, x in lab.plans() if x.get("id") == i), (None, None))
    if x is None:
        raise Stop(409, "This recovery plan is not in the last reading any more.")
    vms = dr.members(lab, x, [])
    p.envs |= {lab.vm_env(e, v) for e, v, _i in vms} or {approval.NONE}
    if vms:
        p.warn(f"{n_of(len(vms), 'VM')} will not start on the other site after a disaster: {words(v['n'] for _e, v, _i in vms[:8])}{' and others' if len(vms) > 8 else ''}.")
    else:
        p.ok("It starts no VM")

    def look(get):
        st, ans = prismdr.plan_get(get, i)
        if st != 200:
            raise Refused(prismwrite.why(st, ans, "read the recovery plan"))
        return True

    if p.ask(at, look):
        p.ok(f"{at.name} answers, and it is still there")
    p.step(f"Delete {x['name']}", f"Through {at.name}. Its VMs, their copies and their categories stay.", "delete", gate=True, pc=at.id, what="plan", id=i, name=x["name"], where=at.name)
    return x["name"], at.name


def _del_category(p: Plan, lab: Lab, pc: Element, i: str) -> tuple[str, str]:
    name = lab.cats(pc).get(i)
    if not name:
        raise Stop(409, "This category is not in the last reading any more.")
    used = [
        x.name
        for x in lab.sec.pols.values()
        if lab.source_pc(x) is pc and (name in x.secures or any(name in (r.tier or []) or any(name in (e.get("cats") or []) for e in [*r.src, *r.dst]) for r in lab.sec.by_pol.get(x.id, [])))
    ]
    used += [x["name"] for x in lab.pps(pc) if name in x["cats"]] + [x["name"] for _at, x in lab.plans() if any(name in (s.get("cats") or []) for s in x.get("stages") or [])]
    if used:
        p.bad(f"{words(dict.fromkeys(used))} use{'s' if len(set(used)) == 1 else ''} {name} on {pc.name}: change {'it' if len(set(used)) == 1 else 'them'} first.")
    else:
        p.ok(f"No policy and no plan uses it on {pc.name}")
    vms = [(e, v) for _k, e, v in lab.vms_of(pc=pc) if name in (v.get("cats") or [])]
    p.envs |= {lab.vm_env(e, v) for e, v in vms} or {approval.NONE}
    if vms:
        p.warn(
            f"{n_of(len(vms), 'VM')} on {pc.name} {'has' if len(vms) == 1 else 'have'} it, and lose{'s' if len(vms) == 1 else ''} it: "
            f"{words(v['n'] for _e, v in vms[:8])}{' and others' if len(vms) > 8 else ''}."
        )
        p.step(
            f"Take {name} off {n_of(len(vms), 'VM')}",
            f"On {pc.name}: {words(v['n'] for _e, v in vms[:8])}{' and others' if len(vms) > 8 else ''}.",
            "tag",
            gate=True,
            pc=pc.id,
            add=[],
            off=[name],
            vms=[{"id": v.get("id") or "", "n": v["n"]} for _e, v in vms],
        )
    else:
        p.ok(f"No VM has it on {pc.name}")
    if p.ask(pc, lambda get: prismwrite.read(get, "category", i)) is not None:
        p.ok(f"{pc.name} answers, and it is still there")
    p.step(f"Delete {name} on {pc.name}", "The value, not its key.", "delete", gate=True, pc=pc.id, what="category", id=i, name=name, where=pc.name)
    return name, pc.name


def again(c: Ctx, body: dict) -> Plan:
    """What a change deleted, created again with the settings kept."""
    lab = Lab(c)
    p = Plan(lab, "create")
    x = c.s.get(PrismChange, str(body.get("change") or ""))
    if x is None or not x.kept:
        raise Stop(409, "Nothing to create again.")
    for k in x.kept:
        if k["what"] == "net":  # 2.5d: a subnet of IT Factory's own Network, with its addresses
            p.step(f"Put {k['name']} back in IT Factory", "With its settings and the addresses taken in it.", "again", pc="", what="net", doc=k["doc"], name=k["name"])
            continue
        if k["what"] == "group":  # 2.5d: a port group of a vCenter
            if lab.w.els.get(k["pc"]) is None:
                raise Stop(409, "Its vCenter is not in Components any more.")
            p.step(f"Create {k['name']} again in {k['where']}", f"On {k['doc']['sw']}, with its VLAN.", "again", pc="", vc=k["pc"], what="group", doc=k["doc"], name=k["name"])
            continue
        pc = lab.pcs.get(k["pc"])
        if pc is None:
            raise Stop(409, "Its Prism Central is not in Components any more.")
        p.step(
            f"Create {k['name']} again" + (f" on {k['where']}" if k.get("where") else ""),
            "With the settings it had when it was deleted.",
            "again",
            pc=pc.id,
            what=k["what"],
            doc=k["doc"],
            name=k["name"],
        )
        p.pcs.append(pc.id)
    p.envs = set(x.envs) or {approval.NONE}
    p.title, p.place = f"Create {words(dict.fromkeys(k['name'] for k in x.kept))} again", x.place
    return p.end()


def off(c: Ctx, envs: list[str]) -> Plan:
    """The approval turned off in an environment: another admin approves it."""
    lab = Lab(c)
    p = Plan(lab, "setting")
    for e in envs:
        what = "A delete, Monitor to Enforce, VMs taken out and a new recovery plan then run at once there, in Disaster recovery too."
        p.step(f"No approval in {e} any more", what, "setting", gate=True, pc="", env=e, on=False)
    p.envs, p.gate = set(envs), True
    p.title, p.place = f"Turn the approval off in {words(envs)}", "IT operations, Settings"
    return p


OPS = {
    "names": names,
    "ctrmove": ctrmove,
    "container": container,
    "policy": policy,
    "protect": protect,
    "enforce": enforce,
    "monitor": monitor,
    "out": out,
    "delete": delete,
    "again": again,
}


def plan(c: Ctx, op: str, body: dict) -> Plan:
    """The plan of an operation."""
    from . import itopsclean, itopsnet  # they plan with this file

    ops = OPS | {"clean": itopsclean.clean, "subnet": itopsnet.subnet}
    if op not in ops:
        raise Stop(404, "This operation does not exist.")
    try:
        return ops[op](c, body)
    except (TypeError, ValueError, AttributeError) as e:
        raise Stop(400, "IT Factory does not understand what was sent.") from e


# ---------- what the forms offer


def lists(c: Ctx) -> dict:
    """Clusters, containers, subnets, policies, plans and categories, for the forms of the operations."""
    lab = Lab(c)
    cls = []
    for e in sorted(lab.cls, key=lambda e: e.name.lower()):
        pc = lab.pc_of(e)
        if pc is None or not (e.meta or {}).get("ext"):
            continue
        cap = (e.meta or {}).get("cap") or {}
        cls.append(
            {
                "id": e.id,
                "name": e.name,
                "ahv": e.kind == prism.NX["AHV"][0],
                "kind": e.kind,
                "pc": pc.id,
                "pcName": pc.name,
                "place": (pc.meta or {}).get("region", ""),
                "env": lab.env(e),
                "nodes": cap.get("nodes"),
                "free": cap.get("stoFree"),
                "boxes": [{k: x.get(k) for k in ("id", "name", "rf", "comp", "delay", "dedup", "ec", "adv", "res", "used")} for x in lab.boxes(e)],
            }
        )
    ext = {(e.meta or {}).get("ext"): e for e in lab.cls}
    nets = [
        {
            "pc": pid,
            "id": n["id"],
            "name": n["name"],
            "vlan": n.get("vlan", ""),
            "cidr": n.get("cidr", ""),
            "cl": ext[n["cluster"]].name if n.get("cluster") in ext else "",
            "envs": sorted(lab.net_envs(n), key=approval.ENVS.index),
        }
        for pid, xs in lab.nets.items()
        for n in xs
        if n.get("type", "VLAN") == "VLAN"
    ]
    pols = [
        {
            "id": x.id,
            "ext": x.ext,
            "name": x.name,
            "mode": x.mode,
            "kind": x.kind,
            "pc": lab.source_pc(x).id,
            "pcName": lab.source_pc(x).name,
            "secures": x.secures,
            "vms": len(lab.guarded(x)),
            "rules": len(lab.sec.by_pol.get(x.id, [])),
            "since": itops._time(x.since),
            "envs": sorted({lab.vm_env(e, v) for _k, e, v in lab.guarded(x)}, key=approval.ENVS.index),
            "catchall": security.unclassified_only(x),
        }
        for x in sorted(lab.sec.pols.values(), key=lambda x: x.name.lower())
        if lab.source_pc(x) is not None
    ]
    pps = [
        {"pc": pc.id, "pcName": pc.name, "id": x["id"], "name": x["name"], "cats": x["cats"], "rpo": x["rpo"], "to": [lab.by_ext[t].name for t in x.get("to") or [] if t in lab.by_ext]}
        for pc in lab.pcs.values()
        for x in lab.pps(pc)
    ]
    plans = [{"pc": pc.id, "pcName": pc.name, "id": x.get("id", ""), "name": x["name"], "vms": len(dr.members(lab, x, []))} for pc, x in lab.plans()]
    cats = [{"pc": pc.id, "pcName": pc.name, "id": i, "name": t} for pc in lab.pcs.values() for i, t in sorted(lab.cats(pc).items(), key=lambda kv: kv[1].lower())]
    from .tables import Team

    ns = get_setting(c.s, "dns", {}).get("namespaces") or []
    return {
        "clusters": cls,
        "subnets": sorted(nets, key=lambda n: (n["name"].lower(), n["cl"])),
        "policies": pols,
        "protections": pps,
        "plans": plans,
        "categories": cats[:5000],
        "pcs": [{"id": pc.id, "name": pc.name, "place": (pc.meta or {}).get("region", "")} for pc in sorted(lab.pcs.values(), key=lambda x: x.name)],
        "teams": [{"id": t.id, "name": t.name} for t in c.s.scalars(select(Team).order_by(Team.name))],
        "dns": [{"name": x["name"], "servers": x["servers"], "domain": x.get("domain", "")} for x in ns],
        "flow": bool(c.s.scalar(select(SecSource.id).where(SecSource.kind == "flow").limit(1))),
    }


def vm_row(lab: Lab, ref: str, e: Element, v: dict) -> dict:
    """A VM as the forms show it, with its policies and its plans."""
    return {
        "ref": ref,
        "n": v["n"],
        "cl": e.name,
        "clId": e.id,
        "pc": lab.pc_of(e).id,
        "ip": (v.get("ips") or [""])[0],
        "env": lab.vm_env(e, v),
        "app": next((t.split(": ", 1)[1] for t in v.get("cats") or [] if t.startswith("AppType: ")), ""),
        "tier": _tier(v).partition(": ")[2],
        "gib": round(sum(d[1] for d in v.get("d") or []) / GIB),
        "sec": [{"id": x.id, "name": x.name, "mode": x.mode} for x in lab.policies(v)],
        "pp": [{"id": x["id"], "name": x["name"], "rpo": x["rpo"]} for _pc, x in lab.protected_by(e, v)],
        "plan": [{"id": x.get("id", ""), "name": x["name"]} for _at, x in lab.planned_by(e, v)],
    }


def find_vms(c: Ctx, q: str = "", pc: str = "", cl: str = "", none: bool = False, some: bool = False, limit: int = 100) -> dict:
    """VMs for the forms, by name, address, category, policy or plan: the first ones, and how many there are. none: in no security policy; some: in a policy or a plan (2.5d)."""
    lab = Lab(c)
    q, rows, n = q.strip().lower(), [], 0
    for k, e, v in sorted(lab.vms_of(), key=lambda x: x[2]["n"].lower()):
        at = lab.pc_of(e)
        if at is None or e.kind != prism.NX["AHV"][0] or (pc and at.id != pc) or (cl and e.id != cl):
            continue
        sec, pps, plans = lab.policies(v), lab.protected_by(e, v), lab.planned_by(e, v)
        if (none and sec) or (some and not (sec or pps or plans)):
            continue
        text = " ".join([v["n"], *(v.get("ips") or []), *(v.get("cats") or []), e.name, *[x.name for x in sec], *[x["name"] for _pc, x in pps], *[x["name"] for _at, x in plans]]).lower()
        if q and any(w not in text for w in q.split()):
            continue
        n += 1
        if len(rows) < limit:
            rows.append(vm_row(lab, k, e, v))
    return {"rows": rows, "n": n}
