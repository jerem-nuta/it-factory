"""2.4a: Security (Jerem, 17 December 13:40: "a security menu focus map based on protection"; 14:06: "limited to nutanix flow security").

The protections IT Factory reads, drawn around what you choose. One source in 2.4a, Nutanix Flow: the security policies of each
Prism Central, read with its inventory (prism.py) and kept in the model of migration 0024, made for every source (Kubernetes in
2.4c, NSX and the clouds in 2.6):
    sec_source    where it reads, the last reading, what it found
    sec_policy    each policy: its kind (application, isolation, quarantine), its mode (enforced, monitor), what it secures
    sec_rule      each rule: in, out, within (between the VMs of one group) or isolation; the group it secures (its tier) and its
                  far ends (a group of categories, a subnet, an address group or anything); its ports
    sec_group     the categories, address groups and service groups the rules name
    sec_member    which workloads are in each category the rules name
    sec_workload  the VMs, with their addresses and their categories
    sec_change    what each reading found added, removed or changed (also in Activity: Security rules changed)
A group of categories is read as Flow reads it: a VM is in it when it has one of the values named for each key (AppType: Shop and
AppTier: Web; AppTier: Web or AppTier: App). Reading only: rules change in Prism Central, and show here at the next reading.

Three pages: the Map (a VM, an application or category, or a subnet in the middle; who may reach it on the left, what it may reach
on the right, each line with its port and its rule, from its own policies and from the rules of others that name it, and the
traffic Flow logs saw laid over them), Protections (every policy and rule, and Only what needs me), Sources and changes. Who sees
what, as on the map of the whole company: admins and the Security right see everything; a user sees the rules that touch their own
VMs, the far end outside their team as a locked box.
"""

import datetime as dt
import ipaddress
import json

from sqlalchemy import delete, func, select, text

from .core import Ctx, Stop, get_setting
from .tables import Account, Element, SecChange, SecGroup, SecMember, SecPolicy, SecRule, SecSource, SecWorkload, Subnet, new_id, now

KINDS = {"APPLICATION": "application", "ISOLATION": "isolation", "QUARANTINE": "quarantine"}
MODES = {"ENFORCE": "enforced", "MONITOR": "monitor", "SAVE": "saved"}
MODE_WORDS = {"enforced": "Enforced", "monitor": "Monitor", "saved": "Saved, not applied"}
ISOLATION = ("TWO_ENV_ISOLATION", "MULTI_ENV_ISOLATION")
LEVELS = ["info", "warn", "bad"]
ADMIN_PORTS = {22, 3389, 5985, 5986, 9440}  # SSH, RDP, WinRM, Prism: from any address, never
ANY_NETS = {"0.0.0.0/0", "::/0"}
UNCLASSIFIED = ": unclassified"  # AppType: Unclassified, the Monitor catch-all of the zero-trust course: covered by it alone is "in no policy"
HOURS = 24
UNUSED_DAYS = 14
SIDE = 16  # lines on each side of the map; more are counted
KEEP_CHANGES = 2000
FIND = 25


# ---------- groups of categories, as Flow reads them

def _key(name: str) -> str:
    return name.partition(":")[0].strip().lower()


def cat_match(names: list[str], labels: list[str]) -> bool:
    """A VM is in a group of categories when it has one of the values named for each key."""
    if not names:
        return False
    have, keys = set(labels), {}
    for n in names:
        keys.setdefault(_key(n), set()).add(n)
    return all(v & have for v in keys.values())


def cats_text(names: list[str]) -> str:
    """A group of categories in words: "AppType: Shop and AppTier: Web"; "AppTier: Web or AppTier: App"."""
    keys: dict[str, list[str]] = {}
    for n in names:
        keys.setdefault(_key(n), []).append(n)
    return " and ".join(" or ".join(v) for v in keys.values()) or "nothing"


def tier_text(tier: list[str], app: list[str]) -> str:
    """The part of what a policy secures that a rule is for, without the application itself: "AppTier: Web"."""
    rest = [x for x in tier if x not in app]
    return cats_text(rest or tier or app)


def _cat_end(names: list[str]) -> dict:
    return {"k": "cat", "v": cats_text(names), "cats": list(names)}


def unclassified_only(p: SecPolicy) -> bool:
    """The Monitor catch-all of the zero-trust course: a policy that secures AppType: Unclassified and nothing else."""
    return bool(p.secures) and all(x.lower().endswith(UNCLASSIFIED) for x in p.secures)


# ---------- rules in words

def _get(r, k):
    return r[k] if isinstance(r, dict) else getattr(r, k)


def ends_text(ends: list[dict]) -> str:
    """The far ends of a rule in words: "AppTier: LB, Office users"; "Any" for anything."""
    return ", ".join(("Any" if e["k"] == "any" else e["v"]) for e in ends) or "nothing"


def describe(r, app=(), ports: bool = True) -> str:
    """A rule in words: "from Any to AppTier: App, TCP 22"."""
    d = _get(r, "dir")
    tier = tier_text(_get(r, "tier"), list(app)) if _get(r, "tier") else "what it secures"
    p = (", " + (", ".join(_get(r, "ports")) or "any")) if ports else ""
    if d == "in":
        return f"from {ends_text(_get(r, 'src'))} to {tier}{p}"
    if d == "out":
        return f"from {tier} to {ends_text(_get(r, 'dst'))}{p}"
    if d == "within":
        return f"within {tier}{p}" + (" (blocked)" if _get(r, "action") == "deny" else "")
    return f"{ends_text(_get(r, 'src'))} isolated from {ends_text(_get(r, 'dst'))}"


def policy_tiers(p: SecPolicy, rules: list) -> set[str]:
    """The categories that name a part of what a policy secures: its tiers, without the application itself."""
    return {x for r in rules for x in _get(r, "tier") if x not in p.secures}


def kind_of(r, tiers: set[str]) -> str:
    """How a rule reads in a policy's table: Input, Within (from another tier of the same application), Output, Same tier, Isolation.

    Input and Output since 2.8 (Jerem, 24 December 2026, 21:24); Prism Central says Inbound and Outbound.
    """
    d = _get(r, "dir")
    if d == "in":
        ends = _get(r, "src")
        inside = ends and all(e["k"] == "cat" and set(e.get("cats") or []) & tiers for e in ends)
        return "Within" if inside else "Input"
    return {"out": "Output", "within": "Same tier", "isolation": "Isolation"}.get(d, d)


def port_numbers(ports: list[str]) -> set[int] | None:
    """The TCP and UDP ports of a rule; None when it allows every port."""
    out: set[int] = set()
    for p in ports or ["any"]:
        if p == "any":
            return None
        _, _, rng = p.partition(" ")
        a, _, b = rng.partition("-")
        if a.isdigit():
            lo, hi = int(a), int(b) if b.isdigit() else int(a)
            out |= set(range(lo, min(hi, lo + 2000) + 1))
    return out


def open_to_anything(r) -> bool:
    """An inbound rule from any address (Any, or 0.0.0.0/0)."""
    return _get(r, "dir") == "in" and any(e["k"] == "any" for e in _get(r, "src"))


def open_to_every_namespace(r) -> bool:
    """2.4c: an inbound Kubernetes rule from every namespace (namespaceSelector: {})."""
    return _get(r, "dir") == "in" and any(e["k"] == "allns" for e in _get(r, "src"))


def level(r) -> str:
    """bad: any address to an admin port (or every port); warn: any address, or every namespace (2.4c); info: the rest."""
    if open_to_every_namespace(r) and not open_to_anything(r):
        return "warn"
    if not open_to_anything(r):
        return "info"
    ps = port_numbers(_get(r, "ports"))
    return "bad" if ps is None or ps & ADMIN_PORTS else "warn"


def _all_open(e: dict, r) -> bool:
    """A far end of anything, on every port: drawn as Anything else, not as a line of its own."""
    return e["k"] == "any" and list(_get(r, "ports") or ["any"]) == ["any"]


# ---------- keeping what a Prism Central said

def _ends(names: list[str], net: str, allow: bool, ags: list[str], agroups: dict, group) -> list[dict]:
    """The far ends of a rule: a group of categories, a subnet, address groups, anything."""
    out = [_cat_end(names)] if names else []
    if net:
        out.append({"k": "any", "v": "Anything"} if net in ANY_NETS else {"k": "net", "v": net})
    for g in ags:
        x = agroups.get(g)
        name = x["name"] if x else g[:12]
        group("address", name, g, x["nets"] if x else [])
        out.append({"k": "addr", "v": name})
    if allow and not any(e["k"] == "any" for e in out):
        out.append({"k": "any", "v": "Anything"})
    return out


def _sig(dir_: str, tier: list, src: list, dst: list) -> str:
    """What makes a rule the same rule from one reading to the next: its direction, its tier and its ends (not its ports)."""
    return json.dumps([dir_, sorted(tier), sorted((e["k"], e["v"]) for e in src), sorted((e["k"], e["v"]) for e in dst)])


def _snapshot(s, sid: str) -> dict:
    """What the last reading kept, as plain values: its rows are replaced next."""
    pols = {p.id: p for p in s.scalars(select(SecPolicy).where(SecPolicy.source == sid))}
    out = {"pols": {}, "wls": [(w.ext, w.name, list(w.addrs), list(w.labels), w.cluster) for w in s.scalars(select(SecWorkload).where(SecWorkload.source == sid))]}
    for p in pols.values():
        out["pols"][p.ext or p.name] = {"name": p.name, "mode": p.mode, "secures": list(p.secures), "first": p.first, "since": p.since, "changed": p.changed, "rules": {}}
    for r in s.scalars(select(SecRule).where(SecRule.source == sid)):
        p = pols.get(r.policy)
        if p is not None:
            row = {"dir": r.dir, "tier": list(r.tier), "src": list(r.src), "dst": list(r.dst), "ports": list(r.ports), "action": r.action}
            out["pols"][p.ext or p.name]["rules"][_sig(r.dir, r.tier, r.src, r.dst)] = row
    return out


def _ports_text(r) -> str:
    return ", ".join(_get(r, "ports")) or "any"


def _diff(before: dict, pols: list[SecPolicy], rules: list[SecRule]) -> list[tuple[str, str, str, str]]:
    """What changed since the last reading: [(policy key, policy name, what, level)]."""
    out = []
    by_pol: dict[str, dict] = {}
    for r in rules:
        by_pol.setdefault(r.policy, {})[_sig(r.dir, r.tier, r.src, r.dst)] = r
    now_keys = set()
    for p in pols:
        k = p.ext or p.name
        now_keys.add(k)
        old = before["pols"].get(k)
        mine = by_pol.get(p.id, {})
        if old is None:
            out.append((k, p.name, f"created: {MODE_WORDS.get(p.mode, p.mode)}, {len(mine)} rule{'s' if len(mine) != 1 else ''}",
                        max((level(r) for r in mine.values()), key=LEVELS.index, default="info")))
            continue
        if old["mode"] != p.mode:
            out.append((k, p.name, f"{MODE_WORDS.get(old['mode'], old['mode'])} became {MODE_WORDS.get(p.mode, p.mode)}", "info" if p.mode == "enforced" else "warn"))
        for sig, r in mine.items():
            was = old["rules"].get(sig)
            if was is None:
                out.append((k, p.name, f"rule added, {describe(r, p.secures)}", level(r)))
            elif was["ports"] != r.ports or was["action"] != r.action:
                out.append((k, p.name, f"rule {describe(was, old['secures'], ports=False)}: {_ports_text(was)} became {_ports_text(r)}", level(r)))
        for sig, was in old["rules"].items():
            if sig not in mine:
                out.append((k, p.name, f"rule removed, {describe(was, old['secures'])}", "info"))
    for k, old in before["pols"].items():
        if k not in now_keys:
            out.append((k, old["name"], "removed", "warn"))
    return out


def keep_flow(s, pc: Element, got: dict, targets: dict[str, Element], when: str) -> list[str]:
    """Keep the Flow rules of one Prism Central in the security model, and what changed since its last reading.

    Called by prism.keep_inventory when the reading gave the security policies. The changes go to sec_change, and to Activity
    through s.info["security"] (prism.run_one writes "Security rules changed" with the person who read). Gives words for the reading.
    """
    raw = got.get("secpols")
    if raw is None:
        return []
    cats = got.get("cats") or {}

    def nm(ids) -> list[str]:
        return [cats.get(i, i) for i in ids]
    agroups = {x["id"]: x for x in got.get("agroups") or [] if x.get("id")}
    sgroups = {x["id"]: x for x in got.get("sgroups") or [] if x.get("id")}
    src = s.scalar(select(SecSource).where(SecSource.kind == "flow", SecSource.ref == pc.id))
    first = src is None
    if first:
        src = SecSource(id=new_id(), kind="flow", ref=pc.id, name=pc.name[:80])
        s.add(src)
        s.flush()
    before = _snapshot(s, src.id)
    for m in (SecRule, SecPolicy, SecGroup, SecMember, SecWorkload):
        s.execute(delete(m).where(m.source == src.id))
    groups: dict[tuple[str, str], SecGroup] = {}

    def group(kind: str, name: str, ext: str = "", items=()) -> SecGroup:
        if (kind, name) not in groups:
            groups[(kind, name)] = SecGroup(id=new_id(), source=src.id, kind=kind, name=name[:160], ext=ext[:64], items=list(items)[:64])
        return groups[(kind, name)]

    pols, rules = [], []
    for p in raw:
        tiers = [nm(r.get("sec") or []) for r in p.get("rules") or [] if r.get("t") not in ISOLATION]
        sets = [set(t) for t in tiers if t]
        lead = next((t for t in tiers if t), [])
        common = [x for x in lead if all(x in t for t in sets)]  # the application: what every rule's group has, AppType: Shop
        everything = nm(p.get("secured") or [])
        secures = (common or everything)[:40]
        pol = SecPolicy(id=new_id(), source=src.id, ext=p.get("id", "")[:64], name=(p.get("name") or "")[:120], kind=KINDS.get(p.get("type", ""), (p.get("type") or "application").lower()[:12]),
                        mode=MODES.get(p.get("state", ""), (p.get("state") or "saved").lower()[:10]), secures=secures,
                        meta={"hits": bool(p.get("hits")), "all": everything[:40], "by": str(p.get("by") or "")})  # 2.5g: by: who made it in Prism
        old = before["pols"].get(pol.ext or pol.name)
        if old is not None:
            pol.first, pol.changed = old["first"], old["changed"]
            pol.since = old["since"] if old["mode"] == pol.mode else now()
        for x in everything:
            group("category", x)
        pols.append(pol)
        for i, r in enumerate(p.get("rules") or []):
            t = r.get("t", "")
            tier = nm(r.get("sec") or []) or list(secures)
            snet = r.get("snet") if "snet" in r else (r.get("net") or [""])[0] if r.get("in") else ""  # 2.3c's short form has one list for both
            dnet = r.get("dnet") if "dnet" in r else (r.get("net") or [""])[0] if not r.get("in") else ""
            sall = r.get("sall") if "sall" in r else bool(r.get("all")) and bool(r.get("in"))
            dall = r.get("dall") if "dall" in r else bool(r.get("all")) and not r.get("in")
            if t in ISOLATION:
                a, b = nm(r.get("src") or []), nm(r.get("dst") or [])
                row = {"dir": "isolation", "tier": [], "src": [_cat_end(a)] if a else [], "dst": [_cat_end(b)] if b else [], "action": "deny"}
            elif t == "INTRA_GROUP":
                row = {"dir": "within", "tier": tier, "src": [], "dst": [], "action": "deny" if r.get("act") == "DENY" else "allow"}
            elif r.get("in"):
                row = {"dir": "in", "tier": tier, "src": _ends(nm(r.get("src") or []), snet or "", bool(sall), r.get("sag") or [], agroups, group), "dst": [], "action": "allow"}
            else:
                row = {"dir": "out", "tier": tier, "src": [], "dst": _ends(nm(r.get("dst") or []), dnet or "", bool(dall), r.get("dag") or [], agroups, group), "action": "allow"}
            svc, ports = [], list(r.get("ports") or [])
            for g in r.get("svc") or []:
                x = sgroups.get(g)
                name = x["name"] if x else g[:12]
                group("service", name, g, x["ports"] if x else [])
                svc.append(name)
                ports += [q for q in (x["ports"] if x else []) if q not in ports]
            if row["dir"] in ("isolation", "within"):
                ports = ports if row["dir"] == "within" and ports else ["any"]
            for e in row["src"] + row["dst"]:
                for x in e.get("cats") or []:
                    group("category", x)
            for x in row["tier"]:
                group("category", x)
            rules.append(SecRule(id=new_id(), policy=pol.id, source=src.id, n=i, ports=(ports or ["any"])[:24], meta={"svc": svc} if svc else {}, **row))
    vms = got.get("vms")
    rows = ([(v.get("id", ""), v.get("name", ""), v.get("ips") or [], nm(v.get("cats") or []), targets[v["cluster"]].id if v.get("cluster") in targets else "")
             for v in vms] if vms is not None else before["wls"])
    wls = [SecWorkload(id=new_id(), source=src.id, ext=(ext or "")[:64], name=(name or "")[:120], addrs=list(addrs)[:16], labels=list(labels)[:40], cluster=cl or "")
           for ext, name, addrs, labels, cl in rows]
    by_label: dict[str, list[str]] = {}
    for w in wls:
        for lab in w.labels:
            by_label.setdefault(lab, []).append(w.id)
    members = [SecMember(grp=g.id, wl=wid, source=src.id) for (k, n), g in groups.items() if k == "category" for wid in by_label.get(n, [])]
    changes = [] if first else _diff(before, pols, rules)
    touched = {k for k, *_ in changes}
    for p in pols:
        if (p.ext or p.name) in touched:
            p.changed = now()
    s.add_all([*pols, *rules, *groups.values(), *wls])
    s.flush()
    s.add_all(members)
    for _k, name, what, lv in changes:
        s.add(SecChange(id=new_id(), source=src.id, policy=name[:120], what=what[:2000], level=lv))
    src.name, src.at = pc.name[:80], now()
    src.took, src.calls = got.get("took"), got.get("calls")
    src.found = {"policies": len(pols), "rules": len(rules), "agroups": sum(1 for k, _ in groups if k == "address"),
                 "sgroups": sum(1 for k, _ in groups if k == "service"), "workloads": len(wls), "first": first}
    if changes:
        s.info.setdefault("security", []).append((pc.name, "; ".join(f"{n}: {w}" for _k, n, w, _lv in changes)[:3500]))
    old_ones = s.scalars(select(SecChange.id).order_by(SecChange.at.desc()).offset(KEEP_CHANGES)).all()
    if old_ones:
        s.execute(delete(SecChange).where(SecChange.id.in_(old_ones)))
    return [f"{len(changes)} security change(s)"] if changes else []


def forget(s, ref: str) -> None:
    """A Prism Central removed from Components: its source and everything read from it go too. Its changes stay, in Activity too."""
    for x in s.scalars(select(SecSource).where(SecSource.ref == ref)):
        for m in (SecRule, SecPolicy, SecGroup, SecMember, SecWorkload):
            s.execute(delete(m).where(m.source == x.id))
        s.delete(x)


# ---------- what one person sees

class Lab:
    """The security model as one request sees it, with the cut of this person (companymap.World)."""

    def __init__(self, c: Ctx):
        from .companymap import World
        s = c.s
        self.c = c
        self.full = c.is_admin or c.is_security
        self.w = World(c)
        self.w.admin = self.w.admin or self.full  # the Security right sees every VM and component here, as an admin does
        self.sources = {x.id: x for x in s.scalars(select(SecSource))}
        self.pols = {p.id: p for p in s.scalars(select(SecPolicy)) if p.source in self.sources}
        self.by_pol: dict[str, list[SecRule]] = {}
        for r in s.scalars(select(SecRule).order_by(SecRule.n)):
            if r.policy in self.pols:
                self.by_pol.setdefault(r.policy, []).append(r)
        self.groups = {(g.source, g.kind, g.name): g for g in s.scalars(select(SecGroup))}
        self.wls = {w.id: w for w in s.scalars(select(SecWorkload)) if w.source in self.sources}
        self.by_source: dict[str, list[SecWorkload]] = {}
        for w in sorted(self.wls.values(), key=lambda w: w.name.lower()):
            self.by_source.setdefault(w.source, []).append(w)
        by_ext = {str(v.get("id")): (e, v) for e, v in self.w.vms.values() if v.get("id")}
        self.vm_of = {w.id: by_ext.get(w.ext) for w in self.wls.values()}
        self.by_ip: dict[str, SecWorkload] = {}
        for w in self.wls.values():
            for a in w.addrs:
                self.by_ip.setdefault(str(a), w)
        self._hidden_ips: set[str] | None = None
        # 2.4d: the team of each namespace of each cluster (set by an admin, or the label team=): a team sees its namespaces
        from . import k8sinv
        self.ns_teams = {x.id: k8sinv.ns_teams(s, x.id, get_setting(s, k8sinv.key(x.id), {}) or {}, self.w.teams)
                         for x in self.sources.values() if x.kind == "k8s"}

    def mine(self, wl: SecWorkload) -> bool:
        """A workload this person may see: every one for admins and the Security right; else their own VMs, and the pods of their team's namespaces."""
        if self.full:
            return True
        if wl.kind != "vm":  # 2.4d
            return self.ns_teams.get(wl.source, {}).get(_ns(wl), "") in self.w.my_teams
        x = self.vm_of.get(wl.id)
        return x is not None and self.w.vm_mine(x[1])

    def team(self, wl: SecWorkload) -> str:
        """The team of a workload, as others see it."""
        if wl.kind != "vm":  # 2.4d: the team of its namespace
            return self.w.teams.get(self.ns_teams.get(wl.source, {}).get(_ns(wl), ""), "")
        x = self.vm_of.get(wl.id)
        return self.w.vm_team(x[1]) if x else ""

    def members(self, source: str, names: list[str]) -> list[SecWorkload]:
        """The workloads of a source in a group of categories."""
        return [w for w in self.by_source.get(source, []) if cat_match(names, w.labels)]

    def secures(self, p: SecPolicy, wl: SecWorkload) -> bool:
        """The policy secures this workload: it is in the group of one of its rules (or of the policy, when no rule names one)."""
        if p.source != wl.source:
            return False
        rs = [r for r in self.by_pol.get(p.id, []) if r.dir != "isolation" and r.tier]
        return any(cat_match(r.tier, wl.labels) for r in rs) if rs else cat_match(p.secures, wl.labels)

    def applies(self, r: SecRule, wl: SecWorkload) -> bool:
        """The rule is about this workload: it is in the rule's group (for isolation, on one side or the other)."""
        p = self.pols[r.policy]
        if p.source != wl.source:
            return False
        if r.dir == "isolation":
            return any(cat_match(e.get("cats") or [], wl.labels) for e in r.src + r.dst)
        return cat_match(r.tier, wl.labels) if r.tier else self.secures(p, wl)

    def covering(self, wl: SecWorkload) -> list[SecPolicy]:
        """The application policies, enforced or in Monitor, that secure it. The Monitor catch-all on AppType: Unclassified does not count."""
        return [p for p in self.pols.values() if p.kind in ("application", "netpol") and p.mode in ("enforced", "monitor") and not unclassified_only(p)
                and self.secures(p, wl)]

    def guards(self, p: SecPolicy) -> list[SecWorkload]:
        """The VMs a policy secures; for an isolation policy, the VMs on either side."""
        ws = self.by_source.get(p.source, [])
        if p.kind == "isolation":
            return [w for w in ws if any(self.applies(r, w) for r in self.by_pol.get(p.id, []))]
        return [w for w in ws if self.secures(p, w)]

    def named(self, p: SecPolicy) -> list[SecWorkload]:
        """The VMs a policy names at the far end of one of its rules."""
        out = {}
        for r in self.by_pol.get(p.id, []):
            for e in r.src + r.dst:
                if e["k"] == "cat":
                    for w in self.members(p.source, e["cats"]):
                        out[w.id] = w
        return list(out.values())

    def visible_policy(self, p: SecPolicy) -> bool:
        """Every policy for admins and the Security right; else a policy that secures, isolates or names one of their VMs."""
        return self.full or any(self.mine(w) for w in self.guards(p)) or any(self.mine(w) for w in self.named(p))

    def hidden_ip(self, ip: str) -> bool:
        """An address of a component this person may not see (users only)."""
        if self._hidden_ips is None:
            seen = {str(a) for e in self.w.els.values() for a in e.ips or []}
            self._hidden_ips = {str(a) for e in self.c.s.scalars(select(Element)) for a in e.ips or []} - seen
        return ip in self._hidden_ips


def _ips(ws) -> set[str]:
    return {str(a) for w in ws for a in w.addrs if a}


def _box_wl(lab: Lab, wl: SecWorkload) -> dict:
    """A workload as a box: in full when this person may see it, else locked (its team only)."""
    if not lab.mine(wl):
        return lab.w.locked("VM" if wl.kind == "vm" else "Pods", lab.team(wl))
    if wl.kind != "vm":  # 2.4c: a Kubernetes workload: a Deployment, a StatefulSet, a DaemonSet or a pod
        ns = next((x.partition(": ")[2] for x in wl.labels if x.startswith("namespace: ")), "")
        src = lab.sources.get(wl.source)
        return {"kind": _k8s_kind(wl.kind), "k8s": True, "ns": ns, "cluster": src.name if src else "", "team": "", "ref": f"wl:{wl.id}", "name": wl.name,
                "addrs": wl.addrs[:4], "pods": len(wl.addrs), "cats": [x for x in wl.labels if not x.startswith(("namespace: ", "ns "))][:6]}
    x = lab.vm_of.get(wl.id)
    box = lab.w.vm_box(*x) if x else {"kind": "VM", "cats": wl.labels, "team": ""}
    return box | {"ref": f"wl:{wl.id}", "name": wl.name, "addrs": wl.addrs[:4]}


def _ns(wl: SecWorkload) -> str:
    """The namespace of a Kubernetes workload."""
    return next((x.partition(": ")[2] for x in wl.labels if x.startswith("namespace: ")), "")


def _k8s_kind(kind: str) -> str:
    return {"deploy": "Deployment", "sts": "StatefulSet", "ds": "DaemonSet", "job": "Job", "pod": "Pod"}.get(kind, kind)


def _box_end(lab: Lab, source: str, e: dict, within: bool = False) -> dict:
    """The far end of a rule as a box: a group of categories with its VMs, an address group, a subnet, or anything."""
    if e["k"] == "any":
        return {"kind": "Anything", "name": "Anything", "any": True}
    if e["k"] == "allns":  # 2.4c: namespaceSelector: {}
        return {"kind": "Every namespace", "name": "Every namespace", "any": True, "note": "namespaceSelector: {}: every pod of the cluster"}
    if e["k"] in ("net", "addr"):
        g = lab.groups.get((source, "address", e["v"])) if e["k"] == "addr" else None
        items = (g.items if g else [] if e["k"] == "addr" else [e["v"]])[:8]
        x = {"kind": "Address group" if e["k"] == "addr" else "Subnet", "name": e["v"], "items": items, "ref": f"net:{e['v']}" if e["k"] == "net" else ""}
        if lab.full:  # the components and VMs behind the single addresses of an address group: AD DNS, adds01 and adds02
            from .companymap import owners
            who = owners(lab.w)
            names = [(who[i.split("/")[0]][-1].get("n") if who[i.split("/")[0]][0] == "v" else who[i.split("/")[0]][1].name)
                     for i in items if i.split("/")[0] in who and (i.endswith("/32") or "/" not in i)]
            if names:
                x["who"] = names[:6]
        return x
    names = e.get("cats") or [e["v"]]
    vms = lab.members(source, names)
    seen = [w for w in vms if lab.mine(w)]
    if len(vms) == 1 and seen and not within:
        return _box_wl(lab, vms[0]) | {"via": e["v"]}
    if vms and not seen:
        teams = sorted({lab.team(w) for w in vms if lab.team(w)})
        return lab.w.locked("VM" if len(vms) == 1 else "VMs", ", ".join(teams[:2])) | ({"count": len(vms)} if len(vms) > 1 else {})
    return {"kind": "Category", "name": e["v"], "ref": f"cat:{source}:{'|'.join(names)}", "count": len(vms), "vms": [w.name for w in seen][:6]}


def _matches(lab: Lab, source: str, e: dict, ip: str) -> bool:
    """An address is at this far end of a rule."""
    if e["k"] == "any":
        return True
    if e["k"] == "allns":
        w = lab.by_ip.get(ip)
        return w is not None and w.source == source
    if e["k"] == "cat":
        w = lab.by_ip.get(ip)
        return w is not None and w.source == source and cat_match(e.get("cats") or [e["v"]], w.labels)
    nets = (lab.groups[(source, "address", e["v"])].items if (source, "address", e["v"]) in lab.groups else []) if e["k"] == "addr" else [e["v"]]
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    for n in nets:
        try:
            if "-" in n:
                lo, hi = (ipaddress.ip_address(x) for x in n.split("-", 1))
                if lo <= a <= hi:
                    return True
            elif a in ipaddress.ip_network(n, strict=False):
                return True
        except (ValueError, TypeError):
            continue
    return False


def _port_ok(ports: list[str], proto: str, port: int) -> bool:
    for p in ports or ["any"]:
        if p == "any":
            return True
        pr, _, rng = p.partition(" ")
        if pr.upper() != (proto or "").upper():
            continue
        a, _, b = rng.partition("-")
        if a.isdigit() and int(a) <= int(port or 0) <= (int(b) if b.isdigit() else int(a)):
            return True
    return False


def _flows(c: Ctx, ips, hours: int) -> list:
    """What Flow logs counted to and from these addresses, by pair, port and action, in the last hours."""
    ips = sorted(ips)[:400]
    if not ips:
        return []
    try:
        return list(c.s.execute(text(
            "SELECT src, dst, port, proto, action, SUM(n) AS n FROM flow_hour WHERE at >= now() - make_interval(hours => :h) AND (src = ANY(:ips) OR dst = ANY(:ips)) "
            "GROUP BY src, dst, port, proto, action ORDER BY n DESC LIMIT 20000"), {"h": hours, "ips": ips}))
    except Exception:  # noqa: BLE001  no table yet: no traffic
        c.s.rollback()
        return []


def _has_flows(c: Ctx) -> bool:
    """Flow logs counted something in the last 14 days: only then can a rule be "not used for 14 days"."""
    try:
        return c.s.execute(text("SELECT 1 FROM flow_hour WHERE at >= now() - make_interval(days => :d) LIMIT 1"), {"d": UNUSED_DAYS}).first() is not None
    except Exception:  # noqa: BLE001
        c.s.rollback()
        return False


def _state(p: SecPolicy, r: SecRule, end: dict) -> str:
    """How the map draws a line: allowed, blocked, monitor (written, not enforced), open (from or to anything)."""
    if r.action == "deny":
        return "blocked"
    if p.mode != "enforced":
        return "monitor"
    return "open" if end["k"] == "any" else "allowed"


def _line(lab: Lab, r: SecRule, end: dict, side: str, me: set[str], near: str, within: bool = False) -> dict:
    """One line of the map: the far end's box, the rule, and on which side; me is the addresses of the near end, for the traffic."""
    p = lab.pols[r.policy]
    rules = lab.by_pol.get(p.id, [])
    far = "Any" if end["k"] == "any" else end["v"]
    far_mine = end["k"] == "cat" and any(lab.mine(w) for w in lab.members(p.source, end.get("cats") or []))
    return {"box": _box_end(lab, p.source, end, within), "end": end, "me": me, "source": p.source, "farMine": far_mine, "dir": side, "policy": p.name,
            "pid": p.id, "mode": p.mode, "kind": kind_of(r, policy_tiers(p, rules)), "rule": f"{rules.index(r) + 1} of {len(rules)}", "rid": r.id,
            "ports": list(r.ports), "action": r.action, "from": far if side == "in" else near, "to": near if side == "in" else far,
            "state": _state(p, r, end), "seen": 0, "blocked": 0, **({"within": True} if within else {})}


def _rule_lines(lab: Lab, members: list[SecWorkload]) -> tuple[list, list, dict]:
    """The lines of every rule that touches these workloads; gives (in, out, rules touched by policy).

    The rules of their own policies, isolation both ways, and the rules of other policies or tiers that name them at their far end,
    seen from their side.
    """
    lin, lout, touch = [], [], {}
    for p in lab.pols.values():
        if p.mode not in ("enforced", "monitor"):
            continue
        for r in lab.by_pol.get(p.id, []):
            direct = [w for w in members if lab.applies(r, w)]
            if r.dir == "isolation":
                for side_ends, other in ((r.src, r.dst), (r.dst, r.src)):
                    here = [w for w in direct if any(cat_match(e.get("cats") or [], w.labels) for e in side_ends)]
                    if here:
                        me = _ips(w for w in here if lab.mine(w))
                        for e in [e for e in other if lab.members(p.source, e.get("cats") or [])]:  # a side with no VM isolates nothing here
                            lin.append(_line(lab, r, e, "in", me, ends_text(side_ends)))
                            lout.append(_line(lab, r, e, "out", me, ends_text(side_ends)))
                if direct:
                    touch[p.id] = touch.get(p.id, 0) + 1
                continue
            near = tier_text(r.tier, p.secures) if r.tier else cats_text(p.secures)
            if direct:
                me = _ips(w for w in direct if lab.mine(w))
                if r.dir == "in":
                    lin += [_line(lab, r, e, "in", me, near) | {"own": True} for e in r.src if not _all_open(e, r)]
                elif r.dir == "out":
                    lout += [_line(lab, r, e, "out", me, near) | {"own": True} for e in r.dst if not _all_open(e, r)]
                elif r.dir == "within":
                    lin.append(_line(lab, r, _cat_end(r.tier) | {"v": near}, "in", me, near, within=True))
                touch[p.id] = touch.get(p.id, 0) + 1
                continue
            ends = r.src if r.dir == "in" else r.dst if r.dir == "out" else []
            for e in ends:
                hit = [w for w in members if e["k"] == "cat" and cat_match(e["cats"], w.labels)]
                if hit and r.tier:
                    there = _cat_end(r.tier) | {"v": near}
                    me = _ips(w for w in hit if lab.mine(w))
                    (lout if r.dir == "in" else lin).append(_line(lab, r, there, "out" if r.dir == "in" else "in", me, e["v"]))
                    touch[p.id] = touch.get(p.id, 0) + 1
    if not lab.full:  # a user sees the lines that start or end at one of their own VMs
        lin = [x for x in lin if x["me"] or x["farMine"]]
        lout = [x for x in lout if x["me"] or x["farMine"]]
    return _merged(lin), _merged(lout), touch


def _merged(lines: list[dict]) -> list[dict]:
    """Two rules on the same pair and ports, one on each side (web-app lets web-01 out, orders-db lets it in): one line, both rules.

    The line of the focus's own policy leads; the others are listed under also. Blocked by either is blocked.
    """
    out: dict[tuple, dict] = {}
    for x in sorted(lines, key=lambda x: not x.get("own")):
        b = x["box"]
        k = (x["dir"], b.get("ref") or (b.get("kind"), b.get("name"), b.get("team")), tuple(x["ports"]))
        if k not in out:
            out[k] = x
            continue
        y = out[k]
        y.setdefault("also", []).append({k2: x[k2] for k2 in ("policy", "pid", "mode", "rule", "kind", "state")})
        if x["state"] == "blocked":
            y["state"] = "blocked"
        y["me"] = y["me"] | x["me"]
    return list(out.values())


def _else_lines(lab: Lab, members: list[SecWorkload], every: list[SecPolicy], name: str) -> tuple[dict, dict]:
    """What happens to anything no line names, in and out."""
    base = {"box": {"kind": "Anything", "name": "Anything else", "any": True}, "policy": "", "ports": ["any"], "seen": 0, "blocked": 0, "else": True}
    if not every:
        x = {"state": "open", "note": f"{name} is in no policy: open by default"}
        return base | x | {"dir": "in"}, base | x | {"dir": "out"}
    if all(p.kind == "netpol" for p in every):  # 2.4c: a NetworkPolicy limits what comes in, goes out, or both (its policyTypes)
        def k8s(d: str, kind: str, word: str) -> dict:
            lim = [p for p in every if kind in ((p.meta or {}).get("types") or [])]
            if not lim:
                return {"state": "open", "note": f"Open: no NetworkPolicy limits what {word}"}
            hits = [(p, r) for p in lim for r in lab.by_pol.get(p.id, []) if r.dir == d and any(_all_open(e, r) for e in (r.src if d == "in" else r.dst))]
            if hits:
                return {"state": "open", "note": f"Allowed: {hits[0][0].name} lets anything {word.split()[0]}", "policy": hits[0][0].name, "pid": hits[0][0].id}
            p = lim[0]
            return {"state": "blocked-default", "note": f"Blocked: {p.name} in {(p.meta or {}).get('ns', '')}", "policy": p.name, "pid": p.id}
        return base | k8s("in", "Ingress", "comes in") | {"dir": "in"}, base | k8s("out", "Egress", "goes out") | {"dir": "out"}
    enf = [p for p in every if p.mode == "enforced"]
    default = ({"state": "blocked-default", "note": f"Blocked: {enf[0].name} is enforced"} if enf
               else {"state": "monitor", "note": f"Allowed for now: {every[0].name} is in Monitor"})

    def side(d: str, word: str) -> dict:
        hits = [(p, r) for p in every for r in lab.by_pol.get(p.id, []) if r.dir == d and any(_all_open(e, r) for e in (r.src if d == "in" else r.dst))
                and any(lab.applies(r, w) for w in members)]
        if not hits:
            return dict(default)
        p, r = hits[0]
        covered = {w.id for _p, r2 in hits for w in members if lab.applies(r2, w)}
        part = "" if len(covered) == len(members) else " for " + ", ".join(sorted({tier_text(r2.tier, p2.secures) for p2, r2 in hits}))
        return {"state": "open", "note": f"Allowed: {word} is Allow all{part}", "policy": p.name, "pid": p.id}
    return base | side("in", "inbound") | {"dir": "in"}, base | side("out", "outbound") | {"dir": "out"}


def _box_ip(lab: Lab, ip: str, who: dict) -> dict:
    """The far end of a flow no line explains, as this person may see it."""
    w = lab.by_ip.get(ip)
    if w is not None:
        return _box_wl(lab, w)
    o = who.get(ip)
    if o is not None:
        return lab.w.vm_box(o[1], o[2]) if o[0] == "v" else lab.w.el_box(o[1])
    if not lab.full and lab.hidden_ip(ip):
        return lab.w.locked("Component", "")
    return {"kind": "Address", "name": ip, "note": "Not in IT Factory"}


def _hits(lab: Lab, x: dict, row, port: int) -> bool:
    if not x.get("end") or not x["me"]:
        return False
    if x["dir"] == "in":
        return row.dst in x["me"] and _matches(lab, x["source"], x["end"], row.src) and _port_ok(x["ports"], row.proto, port)
    return row.src in x["me"] and _matches(lab, x["source"], x["end"], row.dst) and _port_ok(x["ports"], row.proto, port)


def _specific(x: dict) -> tuple:
    """Which line a flow goes to when several rules let it through: a category, then the narrowest network, then anything."""
    e = x["end"]
    if e["k"] == "cat":
        return (0, 0)
    if e["k"] == "net":
        try:
            return (1, -ipaddress.ip_network(e["v"], strict=False).prefixlen)
        except ValueError:
            return (1, 0)
    return (1, 0) if e["k"] == "addr" else (2, 0)


def _seen(c: Ctx, lab: Lab, lin: list, lout: list, ips: set[str], e_in: dict | None = None, e_out: dict | None = None) -> tuple[list, list]:
    """Lay the traffic Flow logs saw in 24 hours over the lines; the flows no line explains become lines of their own.

    An allowed flow no line explains, on a side left open (Allow all, or in no policy), counts on that side's Anything else.
    """
    from .companymap import BLOCKED, owners
    extra_in, extra_out = {}, {}
    who = None
    for row in _flows(c, ips, HOURS):
        port, n = int(row.port or 0), int(row.n)
        blocked = (row.action or "").upper() in BLOCKED
        hit = min((x for x in lin + lout if _hits(lab, x, row, port)), key=_specific, default=None)
        if hit is not None:
            hit["seen"] += n
            hit["blocked"] += n if blocked else 0
            continue
        inbound = row.dst in ips
        rest = e_in if inbound else e_out
        if not blocked and rest is not None and rest["state"] == "open":
            rest["seen"] += n
            continue
        if who is None:
            who = owners(lab.w)
        box = _box_ip(lab, row.src if inbound else row.dst, who)
        pt = f"{row.proto} {port}" if port else row.proto
        key = (box.get("ref") or box.get("name") or f"{box.get('kind')}|{box.get('team')}", pt, blocked)
        x = (extra_in if inbound else extra_out).setdefault(key, {"box": box, "policy": "", "ports": [pt], "action": "deny" if blocked else "allow",
                                                                  "dir": "in" if inbound else "out", "state": "seen-blocked" if blocked else "seen-open",
                                                                  "seen": 0, "blocked": 0, "from": "", "to": "", "rule": ""})
        x["seen"] += n
        x["blocked"] += n if blocked else 0
    return sorted(extra_in.values(), key=lambda x: -x["seen"]), sorted(extra_out.values(), key=lambda x: -x["seen"])


def _unused(c: Ctx, lab: Lab, lines: list, ips: set[str]) -> None:
    """Mark the allowed lines Flow logs saw nothing on for 14 days (only when Flow logs counted anything at all)."""
    if not ips or not _has_flows(c):
        return
    rows = _flows(c, ips, UNUSED_DAYS * 24)
    for x in lines:
        if x.get("end") and x["me"] and x["state"] in ("allowed", "open"):
            x["unused"] = not any(_hits(lab, x, r, int(r.port or 0)) for r in rows)


def _merge_locked(lines: list[dict]) -> list[dict]:
    """Lines to locked boxes of the same team, rule, ports and state are one line."""
    out, seen = [], {}
    for x in lines:
        b = x["box"]
        if b.get("locked"):
            k = (b.get("kind"), b.get("team"), x.get("policy"), tuple(x.get("ports") or []), x.get("state"))
            if k in seen:
                seen[k]["seen"] += x.get("seen", 0)
                seen[k]["blocked"] += x.get("blocked", 0)
                continue
            seen[k] = x
        out.append(x)
    return out


ORDER = {"allowed": 0, "open": 1, "monitor": 2, "seen-open": 3, "seen-blocked": 4, "blocked": 5}  # what goes through first, as in the sample


def _shape(center: dict, lin: list, e_in: dict | None, lout: list, e_out: dict | None, lab: Lab) -> dict:
    def ready(lines: list) -> tuple[list, int]:
        lines = sorted(_merge_locked(lines), key=lambda x: (ORDER.get(x["state"], 9), -x.get("seen", 0)))
        return [{k: v for k, v in x.items() if k not in ("end", "me", "source", "farMine", "own")} for x in lines[:SIDE]], max(0, len(lines) - SIDE)
    ins, more_in = ready(lin)
    outs, more_out = ready(lout)
    return {"center": center, "in": ins + ([e_in] if e_in else []), "out": outs + ([e_out] if e_out else []), "moreIn": more_in, "moreOut": more_out,
            "full": lab.full, "hours": HOURS, "unusedDays": UNUSED_DAYS}


def _source_words(lab: Lab, sid: str) -> dict:
    x = lab.sources.get(sid)
    return {"source": x.name if x else "", "sid": sid, "read": x.at.isoformat(timespec="minutes") if x and x.at else ""}


def _around(c: Ctx, lab: Lab, members: list[SecWorkload], center: dict, name: str) -> dict:
    """The Map around a group of workloads (one VM, or the VMs of a category): lines, traffic, what happens to the rest."""
    lin, lout, touch = _rule_lines(lab, members)
    every = [p for p in lab.pols.values() if p.kind in ("application", "netpol") and p.mode in ("enforced", "monitor") and any(lab.secures(p, w) for w in members)]
    # 2.4c: Flow logs see VMs, never pods: no traffic laid over a cluster's lines, and none of them marked unused for 14 days
    ips = _ips(w for w in members if lab.mine(w) and w.kind == "vm")
    e_in, e_out = _else_lines(lab, members, every, name)
    seen_in, seen_out = _seen(c, lab, lin, lout, ips, e_in, e_out)
    _unused(c, lab, lin + lout, ips)
    center |= {"policies": [{"id": p.id, "name": p.name, "mode": p.mode, "rules": len(lab.by_pol.get(p.id, [])), "touch": touch.get(p.id, 0)} for p in every],
               "noPolicy": not any(lab.covering(w) for w in members), "outAll": e_out["state"] == "open" and bool(every),
               "inAll": e_in["state"] == "open" and bool(every)}
    return _shape(center, lin + seen_in, e_in, lout + seen_out, e_out, lab)


def focus(c: Ctx, ref: str) -> dict:
    """The Map: one thing in the middle, the rules in and out, the traffic laid over them.

    ref: wl:<workload id> (a VM), cat:<source id>:<category>[|<category>…] (an application or a group of categories), net:<cidr> (a
    subnet). Empty: where to start.
    """
    lab = Lab(c)
    if not ref:
        return start(lab)
    kind, _, rest = ref.partition(":")
    if kind == "wl":
        wl = lab.wls.get(rest)
        if wl is None or not lab.mine(wl):
            return {"missing": True}
        x = lab.vm_of.get(wl.id)
        if wl.kind != "vm":  # 2.4c
            center = _box_wl(lab, wl) | {"labels": wl.labels, **_source_words(lab, wl.source)}
            return _around(c, lab, [wl], center, wl.name)
        center = _box_wl(lab, wl) | {"kind": "VM", "labels": wl.labels, "addrs": wl.addrs[:4], "cluster": x[0].name if x else "",
                                     "app": next((v for v in wl.labels if v.lower().startswith("apptype:")), ""), **_source_words(lab, wl.source)}
        return _around(c, lab, [wl], center, wl.name)
    if kind == "cat":
        sid, _, names = rest.partition(":")
        names = [n for n in names.split("|") if n][:8]
        vms = lab.members(sid, names)
        if sid not in lab.sources or not names or not (lab.full or any(lab.mine(w) for w in vms)):
            return {"missing": True}
        one = len(names) == 1 and names[0].lower().startswith("apptype:")
        k8s_ = lab.sources[sid].kind == "k8s"  # 2.4c: a namespace, or a label of a cluster
        kind_ = ("Namespace" if len(names) == 1 and names[0].startswith("namespace: ") else "Label") if k8s_ else "Application" if one else "Category"
        center = {"kind": kind_, "name": cats_text(names), "ref": f"cat:{sid}:{'|'.join(names)}", "count": len(vms), "k8s": k8s_,
                  "vms": [w.name for w in vms if lab.mine(w)][:12], **_source_words(lab, sid)}
        return _around(c, lab, vms, center, cats_text(names))
    if kind == "net":
        try:
            n = ipaddress.ip_network(rest, strict=False)
        except ValueError:
            return {"missing": True}
        return _focus_net(lab, n)
    return {"missing": True}


def _focus_net(lab: Lab, n) -> dict:
    """A subnet: the rules that name it (or an address group holding it), seen from the subnet: rules into a policy are its way out."""
    def hits(e: dict, source: str) -> bool:
        if e["k"] == "net":
            items = [e["v"]]
        elif e["k"] == "addr":
            g = lab.groups.get((source, "address", e["v"]))
            items = g.items if g else []
        else:
            return False
        for x in items:
            try:
                if "-" in x:
                    lo, hi = (ipaddress.ip_address(y) for y in x.split("-", 1))
                    if lo <= n.broadcast_address and n.network_address <= hi:
                        return True
                elif ipaddress.ip_network(x, strict=False).overlaps(n):
                    return True
            except (ValueError, TypeError):
                continue
        return False
    lin, lout = [], []
    for p in lab.pols.values():
        if p.mode not in ("enforced", "monitor"):
            continue
        for r in lab.by_pol.get(p.id, []):
            if r.dir not in ("in", "out") or not r.tier:
                continue
            if not lab.full and not any(lab.mine(w) for w in lab.members(p.source, r.tier)):
                continue  # a user sees the rules into or out of their own VMs
            near = tier_text(r.tier, p.secures)
            tier = _cat_end(r.tier) | {"v": near}
            if r.dir == "in" and any(hits(e, p.source) for e in r.src):  # from the subnet into what the policy secures: the subnet's way out
                lout.append(_line(lab, r, tier, "out", set(), n.with_prefixlen))
            elif r.dir == "out" and any(hits(e, p.source) for e in r.dst):
                lin.append(_line(lab, r, tier, "in", set(), n.with_prefixlen))
    sub = next((x for x in lab.c.s.scalars(select(Subnet)) if x.cidr == n.with_prefixlen), None)
    center = {"kind": "Subnet", "name": n.with_prefixlen, "ref": f"net:{n.with_prefixlen}", "label": sub.name if sub else "", "vlan": sub.vlan if sub else "",
              "policies": [], "noPolicy": False}
    return _shape(center, lin, None, lout, None, lab)


def start(lab: Lab) -> dict:
    """Before anything is chosen: what to look at first (their VMs and applications), and whether anything was read."""
    apps: dict[tuple[str, str], int] = {}
    mine = [w for w in lab.wls.values() if lab.mine(w)]
    vms = [w for w in mine if w.kind == "vm"]
    pods = [w for w in mine if w.kind != "vm"]  # 2.4c: Kubernetes workloads, apart from the VMs
    for w in vms:
        for x in w.labels:
            if x.lower().startswith("apptype:"):
                apps[(w.source, x)] = apps.get((w.source, x), 0) + 1
    first = lambda ws: sorted(ws, key=lambda w: (bool(lab.covering(w)), w.name.lower()))[:8]  # noqa: E731
    return {"start": True, "read": bool(lab.sources), "full": lab.full, "noPolicy": sum(1 for w in vms if not lab.covering(w)),
            "vms": [{"ref": f"wl:{w.id}", "name": w.name, "noPolicy": not lab.covering(w), "source": lab.sources[w.source].name} for w in first(vms)],
            "apps": [{"ref": f"cat:{sid}:{n}", "name": n, "count": k} for (sid, n), k in sorted(apps.items(), key=lambda x: -x[1])[:8]],
            "k8sNoPolicy": sum(1 for w in pods if not lab.covering(w)),
            "k8s": [{"ref": f"wl:{w.id}", "name": w.name, "noPolicy": not lab.covering(w), "source": lab.sources[w.source].name, "kind": _k8s_kind(w.kind),
                     "ns": next((x.removeprefix("namespace: ") for x in w.labels if x.startswith("namespace: ")), "")} for w in first(pods)]}


def find(c: Ctx, q: str) -> dict:
    """Go to: VMs by name or address, applications and categories, subnets, as this person may see them."""
    lab = Lab(c)
    q = q.strip().lower()[:80]
    if not q:
        return {"items": []}
    out = []
    for w in sorted(lab.wls.values(), key=lambda w: w.name.lower()):
        if lab.mine(w) and (q in w.name.lower() or any(str(a).startswith(q) for a in w.addrs)):
            out.append({"ref": f"wl:{w.id}", "kind": "VM" if w.kind == "vm" else _k8s_kind(w.kind), "name": w.name,
                        "detail": ", ".join(w.addrs[:2]) + f" · {lab.sources[w.source].name}"})
    for sid, k, n in sorted(lab.groups, key=lambda x: x[2].lower()):
        if k != "category" or q not in n.lower():
            continue
        vms = lab.members(sid, [n])
        if lab.full or any(lab.mine(w) for w in vms):
            k8s_ = sid in lab.sources and lab.sources[sid].kind == "k8s"
            kind_ = ("Namespace" if n.startswith("namespace: ") else "Label") if k8s_ else "Application" if n.lower().startswith("apptype:") else "Category"
            if k8s_ and n.startswith("ns "):
                continue  # the labels of namespaces: found through the namespace itself
            what = "workload" if k8s_ else "VM"
            out.append({"ref": f"cat:{sid}:{n}", "kind": kind_, "name": n,
                        "detail": f"{len(vms)} {what}{'s' if len(vms) != 1 else ''} · {lab.sources[sid].name if sid in lab.sources else ''}"})
    for x in c.s.scalars(select(Subnet)):
        if not lab.full and x.who != "all":
            continue
        if q in (x.name or "").lower() or (x.cidr or "").startswith(q) or (x.vlan and str(x.vlan) == q):
            out.append({"ref": f"net:{x.cidr}", "kind": "Subnet", "name": x.cidr, "detail": f"{x.name}" + (f" · VLAN {x.vlan}" if x.vlan else "")})
    return {"items": out[:FIND], "more": max(0, len(out) - FIND)}


# ---------- Protections

def _days(since: dt.datetime | None) -> int:
    return max(0, (now() - since).days) if since else 0


def protections(c: Ctx) -> dict:
    """Every policy this person may see, its rules, and Only what needs me."""
    lab = Lab(c)
    pols = [p for p in lab.pols.values() if lab.visible_policy(p)]
    out = []
    for p in sorted(pols, key=lambda p: (lab.sources[p.source].name.lower(), p.name.lower())):
        out.append({"id": p.id, "name": p.name, "kind": p.kind, "mode": p.mode, "secures": p.secures, "rules": len(lab.by_pol.get(p.id, [])),
                    "vms": sum(1 for w in lab.guards(p) if lab.mine(w)), "source": lab.sources[p.source].name, "sid": p.source,
                    "changed": p.changed.isoformat(timespec="minutes") if p.changed else "", "first": p.first.isoformat(timespec="minutes") if p.first else "",
                    "days": _days(p.since), "hits": bool((p.meta or {}).get("hits")), "catchAll": unclassified_only(p)})
    return {"policies": out, "needs": needs(lab, pols), "full": lab.full,
            "sources": [{"id": x.id, "name": x.name, "at": x.at.isoformat(timespec="minutes") if x.at else ""} for x in sorted(lab.sources.values(), key=lambda x: x.name.lower())]}


def needs(lab: Lab, pols: list[SecPolicy]) -> list[dict]:
    """Only what needs me: VMs in no policy, policies in Monitor, rules open to any address, Allow all outbound, the last changes."""
    out = []
    mine = [w for w in lab.wls.values() if lab.mine(w)]
    none = [w for w in mine if not lab.covering(w) and w.kind == "vm"]
    pods = [w for w in mine if not lab.covering(w) and w.kind != "vm" and not any(x in w.labels for x in ("namespace: kube-system", "namespace: kube-public"))]
    bare = [(x, n) for x in lab.sources.values() if x.kind == "k8s" for n in (x.found or {}).get("bare") or []]
    if bare:  # 2.4c
        out.append({"key": "k8s-bare", "level": "warn", "title": f"{len(bare)} namespace{'s' if len(bare) != 1 else ''} with no policy",
                    "text": "Every pod there takes anything and reaches anything. A default-deny NetworkPolicy, then what each workload needs.",
                    "refs": [{"ref": f"cat:{x.id}:namespace: {n}", "name": f"{n} · {x.name}"} for x, n in bare[:30]]})
    if pods:
        out.append({"key": "k8s-nopolicy", "level": "warn", "title": f"{len(pods)} Kubernetes workload{'s' if len(pods) != 1 else ''} no policy selects",
                    "text": "No NetworkPolicy selects their pods: open both ways.",
                    "refs": [{"ref": f"wl:{w.id}", "name": w.name} for w in sorted(pods, key=lambda w: w.name.lower())[:30]]})
    allns = [(p, r) for p in pols if p.kind == "netpol" for r in lab.by_pol.get(p.id, []) if open_to_every_namespace(r)]
    if allns:
        p, r = allns[0]
        out.append({"key": "k8s-allns", "level": "warn", "title": f"{len(allns)} rule{'s' if len(allns) != 1 else ''} open to every namespace",
                    "text": f"{p.name} in {(p.meta or {}).get('ns', '')}: {_ports_text(r)} from namespaceSelector: {{}}" + ("" if len(allns) == 1 else f", and {len(allns) - 1} more")
                    + ". If one namespace should reach it, name its label.", "pid": p.id})
    if none:
        unc = [p.name for p in lab.pols.values() if p.kind == "application" and unclassified_only(p)]
        out.append({"key": "nopolicy", "level": "warn", "title": f"{len(none)} VM{'s' if len(none) != 1 else ''} in no policy",
                    "text": (f"Covered only by {unc[0]} (AppType: Unclassified), or by nothing. " if unc else "") + "Give them an application and a policy.",
                    "refs": [{"ref": f"wl:{w.id}", "name": w.name} for w in sorted(none, key=lambda w: w.name.lower())[:30]]})
    live = [p for p in pols if p.kind in ("application", "netpol") and p.mode in ("enforced", "monitor") and not unclassified_only(p)]
    for p in live:
        if p.mode == "monitor":
            d = _days(p.since)
            out.append({"key": f"monitor:{p.id}", "level": "warn", "title": f"{p.name} in Monitor" + (f" for {d} day{'s' if d != 1 else ''}" if d else ""),
                        "text": "Its rules are written but not enforced. Enforce it in Prism Central when the traffic matches.", "pid": p.id})
    opened = [(p, r) for p in live for r in lab.by_pol.get(p.id, []) if open_to_anything(r)]
    if opened:
        opened.sort(key=lambda x: level(x[1]) != "bad")
        p, r = opened[0]
        out.append({"key": "any", "level": "bad" if level(r) == "bad" else "warn", "title": f"{len(opened)} rule{'s' if len(opened) != 1 else ''} open to any address",
                    "text": f"{p.name}: {_ports_text(r)} from Any" + ("" if len(opened) == 1 else f", and {len(opened) - 1} more") + ".", "pid": p.id})
    alls = [p for p in live if any(r.dir == "out" and any(_all_open(e, r) for e in r.dst) for r in lab.by_pol.get(p.id, []))]
    if alls:
        names = ", ".join(p.name for p in alls[:3]) + (" and more" if len(alls) > 3 else "")
        out.append({"key": "allowall", "level": "warn", "title": "Output: Allow all",
                    "text": f"{names} let{'s' if len(alls) == 1 else ''} its VMs reach anything outside. List what they need.", "pid": alls[0].id})
    last = [x.at for x in lab.sources.values() if x.at]
    if last and pols:
        n = lab.c.s.scalar(select(func.count()).select_from(SecChange).where(SecChange.at >= min(last) - dt.timedelta(minutes=1),
                                                                             SecChange.policy.in_([p.name for p in pols])))
        if n:
            out.append({"key": "changed", "level": "info", "title": f"{n} change{'s' if n != 1 else ''} at the last reading", "text": "See Sources and changes."})
    return out


def policy(c: Ctx, pid: str) -> dict:
    """One policy with its rules, each with the traffic Flow logs saw on it in 24 hours."""
    lab = Lab(c)
    p = lab.pols.get(pid)
    if p is None or not lab.visible_policy(p):
        raise Stop(404, "This policy is not there any more.")
    rules = lab.by_pol.get(p.id, [])
    tiers = policy_tiers(p, rules)
    ws = lab.by_source.get(p.source, [])
    own = lab.full or any(lab.mine(w) for w in lab.guards(p))
    near = {r.id: [w for w in ws if lab.applies(r, w) and lab.mine(w)] for r in rules}
    flows = _flows(c, _ips(w for v in near.values() for w in v), HOURS)
    rows = []
    for i, r in enumerate(rules):
        ends = r.src if r.dir == "in" else r.dst if r.dir == "out" else []
        if not own and not near[r.id] and not any(e["k"] == "cat" and any(lab.mine(w) for w in lab.members(p.source, e["cats"])) for e in ends):
            continue  # another team's policy: only its rules that name their VMs
        me = _ips(near[r.id])
        n = None
        if me and r.dir in ("in", "out"):
            n = sum(int(f.n) for f in flows if (f.dst if r.dir == "in" else f.src) in me
                    and any(_matches(lab, p.source, e, f.src if r.dir == "in" else f.dst) for e in ends) and _port_ok(r.ports, f.proto, int(f.port or 0)))

        def side(ends: list[dict]) -> list[dict]:
            out = []
            for e in ends:
                g = lab.groups.get((p.source, "address", e["v"])) if e["k"] == "addr" else None
                locked = e["k"] == "cat" and not lab.full and not any(lab.mine(w) for w in lab.members(p.source, e["cats"]))
                out.append({"text": "Any" if e["k"] == "any" else e["v"], "k": e["k"], "items": (g.items if g else [])[:6], "locked": locked,
                            "ref": f"cat:{p.source}:{'|'.join(e['cats'])}" if e["k"] == "cat" and not locked else f"net:{e['v']}" if e["k"] == "net" else ""})
            return out
        tier = [{"text": tier_text(r.tier, p.secures) if r.tier else cats_text(p.secures), "k": "cat", "items": [], "locked": False,
                 "ref": f"cat:{p.source}:{'|'.join(r.tier)}" if r.tier else ""}]
        rows.append({"id": r.id, "n": i + 1, "dir": r.dir, "kind": kind_of(r, tiers), "from": side(r.src) if r.dir in ("in", "isolation") else tier,
                     "to": side(r.dst) if r.dir in ("out", "isolation") else tier, "ports": r.ports, "action": r.action, "svc": (r.meta or {}).get("svc", []),
                     "seen": n, "level": level(r)})
    x = lab.sources[p.source]
    return {"id": p.id, "name": p.name, "kind": p.kind, "mode": p.mode, "secures": p.secures, "source": x.name, "read": x.at.isoformat(timespec="minutes") if x.at else "",
            "rules": rows, "all": len(rules), "own": own, "hits": bool((p.meta or {}).get("hits")), "catchAll": unclassified_only(p),
            "vms": sum(1 for w in lab.guards(p) if lab.mine(w))}


# ---------- Sources and changes (admins and the Security right)

def sources(c: Ctx) -> dict:
    """Where Security reads (each Prism Central, its account, its last reading) and the last 200 changes."""
    s = c.s
    out = []
    for x in sorted(s.scalars(select(SecSource)), key=lambda x: x.name.lower()):
        if x.kind == "k8s":  # 2.4c: a Kubernetes cluster, read with its own ServiceAccount
            meta = x.meta or {}
            acc = s.get(Account, meta["account"]) if meta.get("account") else None
            out.append({"id": x.id, "kind": "k8s", "name": x.name, "ref": "", "url": meta.get("url", ""), "account": acc.label if acc else "",
                        "version": meta.get("version", ""), "at": x.at.isoformat(timespec="minutes") if x.at else "", "took": x.took, "calls": x.calls,
                        "found": x.found or {}, "auto": True, "error": meta.get("err", ""), "user": meta.get("user", "")})
            continue
        e = s.get(Element, x.ref) if x.ref else None
        cfg = ((e.meta or {}).get("prism") or {}) if e is not None else {}
        acc = s.get(Account, cfg["acc"]) if cfg.get("acc") else None
        vers = {v.get("product"): v.get("version") for v in ((e.meta or {}).get("vers") or [])} if e is not None else {}
        out.append({"id": x.id, "kind": x.kind, "name": x.name, "ref": x.ref, "url": cfg.get("url", ""), "account": acc.label if acc else "",
                    "version": vers.get("Prism Central", ""), "at": x.at.isoformat(timespec="minutes") if x.at else "", "took": x.took, "calls": x.calls,
                    "found": x.found or {}, "auto": bool(cfg.get("on")), "error": cfg.get("err", "")})
    names = {x["id"]: x["name"] for x in out}
    rows = s.scalars(select(SecChange).order_by(SecChange.at.desc()).limit(200)).all()
    from . import k8s
    return {"sources": out, "changes": [{"at": r.at.isoformat(timespec="minutes"), "source": names.get(r.source, "a source removed"), "policy": r.policy,
                                         "what": r.what, "level": r.level} for r in rows],
            "k8s": {"yaml": k8s.YAML, "cmd": k8s.TOKEN_CMD}}
