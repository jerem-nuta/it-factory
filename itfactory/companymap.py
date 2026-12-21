"""2.3c: the map of the whole company, as one person may see it.

Levels: the world (regions, their sites, the lines between regions), a region (its sites, metro groups, the lines between sites,
the copies between sites), a site (logical: edge, core, leaf, servers and clusters, storage; physical: rooms, rows and racks), a
rack (unit by unit), and Focus on one thing: what comes in on the left, what goes out on the right, where it is above, its ports
below. Go to finds anything by name, address, VLAN, AppType, owner or project. Who can talk counts the flows allowed and
blocked between the sites of a region, from Flow logs.

The cut is made here, before anything leaves the server (Jerem, 16 December 19:35: "the same dependency map for the users view,
just maybe some filters based on RBAC"). Admins see everything. Anyone else sees in full their own VMs (the Prism owner is them,
or the Prism project has the name of one of their teams) and the components of their teams; the places only where they have
something; the name of a cluster where they have VMs, with these VMs and nothing else of it (2.5d, 2.5e); no rack, host or switch port.
Any other end of a flow or a dependency is a locked box: what it is, its port and its team, never its name or address. Restricted components stay out entirely, as everywhere.

Until an admin types the places (Administration, Places and links), the sites are drawn from the regions of the Prism Centrals
("Paris · DC1"), each in a region named by its first part.
"""

import datetime as dt
import ipaddress
import re

from sqlalchemy import select, text

from . import access, prism, vmlists
from .core import Ctx, get_setting
from .vmlists import login_of
from .tables import Dependency, Element, Place, PlaceLink, Subnet, Team

KINDS = ("region", "site", "room", "row", "rack")
PARENTS = {"region": ("",), "site": ("region",), "room": ("site",), "row": ("site", "room"), "rack": ("site", "room", "row")}
SITE_TYPES = {"dc": "Datacenter", "cloud": "Cloud", "edge": "Edge", "office": "Office"}
# 2.5c, Jerem, 18 December 18:04: "for the world (map) , if not assigned create and add a component in "alien world" as default". A region and a
# site that only the map has: nothing is saved, a component leaves them as soon as it has a place.
ALIEN, ALIEN_SITE, ALIEN_NAME = "alien", "alien-site", "Alien world"
LINE_KINDS = {"dedicated": "Dedicated line", "vpn": "Internet VPN", "satellite": "Satellite", "mpls": "MPLS", "sdwan": "SD-WAN", "fiber": "Fiber"}
BLOCKED = {"DROP", "DROPPED", "DENY", "DENIED", "BLOCK", "BLOCKED", "REJECT", "REJECTED"}
CLUSTERS = (*prism.NX_KINDS, "VMware cluster", "Proxmox cluster", "Kubernetes")
# 2.5d: what manages clusters, from the top. Jerem, 18 December 19:26, about a region: "I don't see prism central or vcenter before the nodes"
MANAGERS = ("Nutanix Central", "Prism Central", "vCenter")
HOSTS = ("Node", *prism.HOST_ROLES, "CVM")
# 2.5a, what goes in a rack. Jerem, 18 December 14:50: "only components physical can placed on a rack. CVM is virtual machine so in this case it
# stick to a specific node, others vms are mainly on a specific cluster (vmware, proxmox or something else ..)"
HOST_KINDS = ("Node", "Nodes", *prism.HOST_ROLES)  # always physical, whatever has their address
ALWAYS_VM = ("Prism Central", "Nutanix Central", "vCenter", "Database service", "NSX Manager")
NO_DEVICE = ("Application", "Switch fabric")  # like a cluster: made of other components
SIDE = 200  # boxes sent on each side of Focus
ON = 3000  # VMs sent for a cluster in Focus (2.5d)
FIND = 30
SOME = 10  # names on the card of Alien world
HOURS = 24
MAX_FLOWS = 20000
TIERS = [("edge", "Edge: firewalls and load balancers"), ("core", "Core"), ("leaf", "Leaf"), ("mgmt", "Management"), ("compute", "Servers and clusters"),
         ("storage", "Storage"), ("services", "Services")]  # 2.5d: the management just above the clusters it manages


def tier(e: Element) -> str:
    """Where a component sits in the logical view of its site."""
    k, n = (e.kind or "").lower(), (e.name or "").lower()
    if any(w in k for w in ("firewall", "load balancer", "router", "gateway", "wan")):
        return "edge"
    if k in ("switch", "switch fabric", "network"):
        return "core" if re.search(r"core|spine", n) else "leaf"
    if e.kind in CLUSTERS or e.kind in HOSTS or k in ("server", "nodes", "vm") or "cluster" in k:
        return "compute"
    if any(w in k for w in ("storage", "backup", "array", "nas", "object")):
        return "storage"
    if e.kind in MANAGERS or e.kind == "NSX Manager":
        return "mgmt"
    return "services"


def pct(used, total) -> int | None:
    """A whole percentage, or None when either number is missing."""
    return round(100 * used / total) if used is not None and total else None


def _time(iso) -> dt.datetime | None:
    try:
        t = dt.datetime.fromisoformat(str(iso or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def _ago(iso: str, at: str) -> float | None:
    """How old a copy was when its Prism Central was read, in seconds, or None.

    2.5a: at the reading, not now (Jerem's lab, 18 December 14:57: "1 missed"). The newest copy known is the one of the last reading: compared
    with now, every RPO of one hour looked missed 90 minutes after it.
    """
    copy, read = _time(iso), _time(at)
    return max(0.0, (read - copy).total_seconds()) if copy and read else None


def dur(sec) -> str:
    """A duration in words: 3600 is 1 hour."""
    if not sec:
        return ""
    sec = int(sec)
    for n, w in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if sec >= n and sec % n == 0:
            k = sec // n
            return f"{k} {w}{'s' if k > 1 else ''}"
    return f"{sec} seconds"


def starts(stage: dict, v: dict) -> list[str] | None:
    """How a stage of a recovery plan starts a VM: the categories that do, an empty list when the stage names the VM, None when it does not.

    A stage that gives two categories together (the plans IT Factory made before 2.5a) starts the VMs that have both.
    """
    cats, both = set(v.get("cats") or []), stage.get("all") or []
    alone = set(stage.get("cats") or []) - {k for g in both for k in g}
    hit = (cats & alone) | {k for g in both if set(g) <= cats for k in g}
    if hit:
        return sorted(hit)
    named = stage.get("vms") or []
    return [] if v["n"] in named or (v.get("id") or "-") in named else None


class World:
    """Everything one request needs, read once, with the cut of this person."""

    def __init__(self, c: Ctx):
        from .state import hidden  # here: the state imports the pages that import this module
        self.c, s = c, c.s
        self.admin = c.is_admin
        self.places = {p.id: p for p in s.scalars(select(Place).order_by(Place.sort, Place.name))}
        self.virtual = not any(p.kind == "site" for p in self.places.values())
        unseen = hidden(c)
        self.els = {e.id: e for e in s.scalars(select(Element)) if e.id not in unseen}
        self.teams = {t.id: t.name for t in s.scalars(select(Team))}
        self.my_teams = access.my_team_ids(c)
        self.my_names = {self.teams[i].lower() for i in self.my_teams if i in self.teams}
        self.team_by_name = {n.lower(): n for n in self.teams.values()}
        self.login = login_of(c.me)
        needs = {(d.element_id, d.needs_id): d.kind for d in s.scalars(select(Dependency)) if d.element_id in self.els and d.needs_id in self.els}
        for e in self.els.values():  # 2.5e: those of a group too (1 of 2 clusters, 2 of 3 DNS servers): it goes on with limits without one of them
            for g in e.groups or []:
                for i in g.get("ids") or []:
                    if i in self.els and i != e.id:
                        needs.setdefault((e.id, i), g.get("k", "stop") if g.get("need", 1) >= len(g["ids"]) else "limit")
        self.deps = [(a, b, k) for (a, b), k in needs.items()]
        self.vms: dict[str, tuple[Element, dict]] = {}
        self.lists: dict[str, vmlists.Kept] = {}  # 2.6a: a cluster -> its VMs: a page that goes cluster by cluster does not go through all of them each time
        self._mine: dict[tuple[bool, str], list[dict]] = {}
        self._prot: dict[str, tuple[set[str], set[str]]] = {}
        self.vms_at: dict[str, str] = {}  # 2.5e: a cluster -> when its VMs were read
        for cid, kept in vmlists.every(s).items():  # 2.6a: from the memory of this process; never changed here
            e = self.els.get(cid)
            if e is not None:
                self.vms_at[e.id], self.lists[e.id] = kept.at, kept
                for ref, v in kept.rows:
                    self.vms[ref] = (e, v)
        self._site: dict[str, str] = {}
        self._stands: dict[str, dict] = {}
        self._ext: dict[str, str] | None = None
        self._nodes: dict[str, Element] | None = None
        self._vsites: dict[str, dict] = {}  # virtual sites and regions, from the regions of the Prism Centrals
        if self.virtual:
            for e in self.els.values():
                if e.kind == "Prism Central":
                    t = str((e.meta or {}).get("region") or "").strip()
                    if t:
                        reg = t.split(" · ")[0].strip() if " · " in t else t
                        self._vsites.setdefault("vr:" + reg, {"id": "vr:" + reg, "kind": "region", "name": reg, "parent": "", "meta": {}})
                        self._vsites.setdefault("vs:" + t, {"id": "vs:" + t, "kind": "site", "name": t, "parent": "vr:" + reg, "meta": {"type": "dc"}})
        self._mine_sites: set[str] | None = None
        self._lost: bool | None = None
        self._pcs = {}
        self._dbs = None

    def dbs(self):
        """2.5d: what NDB runs on the VMs, with every name (ndb.Index), made once."""
        if self._dbs is None:
            from . import ndb
            self._dbs = ndb.Index(self.c.s, ((ref, e, v) for ref, (e, v) in self.vms.items()))
        return self._dbs

    # ---------- who sees what

    def vm_mine(self, v: dict) -> bool:
        """A VM of this person: its Prism owner is them, or its project has the name of one of their teams."""
        return self.admin or (bool(self.login) and login_of(v.get("o", "")) == self.login) or (str(v.get("pj") or "").lower() in self.my_names)

    def mine_on(self, cluster: str) -> list[dict]:
        """2.6a: the VMs of this person on a cluster (vm_mine), every one for admins. Only to read."""
        k = (self.admin, cluster)
        if k not in self._mine:
            kept = self.lists.get(cluster)
            self._mine[k] = [] if kept is None else kept.vms if self.admin else kept.of(self.login, self.my_names)
        return self._mine[k]

    def login_match(self, v: dict) -> bool:
        """This person is the owner of the VM in Prism Central."""
        return bool(self.login) and login_of(v.get("o", "")) == self.login

    def vm_own(self, v: dict) -> bool:
        """The VM is theirs, admin or not: its owner, or its project is one of their teams (My applications)."""
        return self.login_match(v) or str(v.get("pj") or "").lower() in self.my_names

    def el_mine(self, e: Element) -> bool:
        """A component of one of their teams (every one for admins)."""
        return self.admin or (bool(e.team) and e.team in self.my_teams)

    def vm_team(self, v: dict) -> str:
        """The team of a VM, as others see it: the team its Prism project is named after, else its project, else none."""
        pj = str(v.get("pj") or "")
        return self.team_by_name.get(pj.lower(), pj)

    def el_team(self, e: Element) -> str:
        """The name of the team that owns a component, or nothing."""
        return self.teams.get(e.team, "")

    def mine_sites(self) -> set[str]:
        """The sites where this person has something; every site for admins."""
        if self._mine_sites is None:
            if self.admin:
                self._mine_sites = set(self.sites())
            else:
                out = {self.on_map(e) for e in self.els.values() if self.el_mine(e)}
                out |= {self.on_map(self.els[i]) for i in self.lists if self.mine_on(i)}
                from . import k8sinv  # 2.4d: the sites of the clusters where their team owns a namespace
                out |= k8sinv.user_sites(self)
                self._mine_sites = {x for x in out if x}
        return self._mine_sites

    # ---------- places

    def place(self, pid: str):
        """A place, typed or drawn from the regions of the Prism Centrals, as a dict; None when there is none."""
        if pid in (ALIEN, ALIEN_SITE):
            return {"id": pid, "kind": "region" if pid == ALIEN else "site", "name": ALIEN_NAME, "parent": "" if pid == ALIEN else ALIEN, "meta": {}}
        p = self.places.get(pid)
        if p is not None:
            return {"id": p.id, "kind": p.kind, "name": p.name, "parent": p.parent, "meta": p.meta or {}}
        return self._vsites.get(pid)

    def sites(self) -> list[str]:
        """Every site."""
        out = [k for k, x in self._vsites.items() if x["kind"] == "site"] if self.virtual else [p.id for p in self.places.values() if p.kind == "site"]
        return out + [ALIEN_SITE] * self.lost()

    def regions(self) -> list[str]:
        """Every region."""
        out = [k for k, x in self._vsites.items() if x["kind"] == "region"] if self.virtual else [p.id for p in self.places.values() if p.kind == "region"]
        return out + [ALIEN] * self.lost()

    def up(self, pid: str, kind: str) -> str:
        """The place of a kind above a place (or the place itself)."""
        for _ in range(6):
            x = self.place(pid)
            if x is None:
                return ""
            if x["kind"] == kind:
                return x["id"]
            pid = x["parent"]
        return ""

    def path(self, pid: str) -> list[dict]:
        """The places from the region down to this one."""
        out = []
        for _ in range(6):
            x = self.place(pid)
            if x is None or (out and pid == ALIEN):  # its one site has the same name
                break
            out.insert(0, {"id": x["id"], "kind": x["kind"], "name": x["name"]})
            pid = x["parent"]
        return out

    def by_text(self, t: str) -> str:
        """The site a Prism Central's region text names: "Paris · DC1" is the site DC1 of the region Paris, or a site named so."""
        t = str(t or "").strip()
        if not t:
            return ""
        if self.virtual:
            return "vs:" + t if "vs:" + t in self._vsites else ""
        low = t.lower()
        sites = [p for p in self.places.values() if p.kind == "site"]
        for p in sites:
            if p.name.lower() == low:
                return p.id
        if " · " in t:
            reg, _, site = (x.strip().lower() for x in t.partition(" · "))
            for p in sites:
                r = self.places.get(p.parent)
                if p.name.lower() == site and (r is None or r.name.lower() == reg):
                    return p.id
        return ""

    def stands(self, e: Element) -> dict:
        """What a component is for the racks: {"as": ...}, with the "id" and the "name" of what it runs on when that is known.

        "device": physical, it goes in a rack. "node": a CVM, it is where its node is. "vm": a VM that a reading saw, it is where its cluster
        is. "virtual": a VM whose cluster is not known. "group": a cluster, a fabric or an application, whose parts go in the racks.
        """
        if e.id in self._stands:
            return self._stands[e.id]
        out = {"as": "device"}
        if e.kind == "CVM":
            if self._nodes is None:
                self._nodes = {a: self.els[b] for a, b, _k in self.deps if self.els[a].kind == "CVM" and self.els[b].kind in HOST_KINDS}
            node = self._nodes.get(e.id) or self.els.get(e.part or "")
            out = {"as": "node", "id": node.id, "name": node.name} if node else {"as": "virtual"}
        elif e.kind in CLUSTERS or e.kind in NO_DEVICE or "cluster" in (e.kind or "").lower():
            out = {"as": "group"}
        elif e.kind not in HOST_KINDS:
            cl = self._runs_on(e)
            out = {"as": "vm", "id": cl.id, "name": cl.name} if cl else {"as": "virtual"} if e.kind in ALWAYS_VM else out
        self._stands[e.id] = out
        return out

    def _runs_on(self, e: Element) -> Element | None:
        """The cluster whose last reading has this component as a VM: what a Prism Central says of itself, else by address, else by a name that only one VM has."""
        host = ((e.meta or {}).get("prism") or {}).get("host") if e.kind == "Prism Central" else ""
        mine = next((x for x in self.els.values() if host and x.kind in CLUSTERS and (x.meta or {}).get("ext") == host), None)
        if mine is not None:
            return mine
        for a in map(str, e.ips or []):
            on = [i for i, kept in self.lists.items() if kept.has_ip(a)]
            if on:
                return self.els[on[-1]]
        for n in (e.name.lower(), *(f.lower() for f in e.fqdns or [])):
            on = {i: k for i, kept in self.lists.items() if (k := kept.called(n))}
            if sum(on.values()) == 1:
                return self.els[next(iter(on))]
        return None

    def place_of(self, e: Element) -> str:
        """The place of a component: its own when it may be there, else the one of the node or of the cluster it runs on."""
        on, p = self.stands(e), self.places.get(e.place or "")
        if p is not None and on["as"] != "node" and (on["as"] == "device" or p.kind not in ("rack", "row")):
            return p.id
        host = self.els.get(on.get("id") or "")
        return self.place_of(host) if host is not None and host is not e else ""

    def site_of(self, e: Element, depth: int = 0) -> str:
        """The site of a component: its own place, else the place of what it runs on or is part of, else its Prism Central's."""
        if e.id in self._site:
            return self._site[e.id]
        out, on = "", self.stands(e)
        if e.place and on["as"] != "node":
            out = self.up(e.place, "site")
        if not out and depth < 5 and on.get("id") in self.els and on["id"] != e.id:
            out = self.site_of(self.els[on["id"]], depth + 1)
        if not out and depth < 5 and e.part and e.part in self.els and e.part != e.id:
            out = self.site_of(self.els[e.part], depth + 1)
        meta = e.meta or {}
        if not out and depth < 5 and meta.get("pc") in self.els and meta.get("pc") != e.id:
            out = self.site_of(self.els[meta["pc"]], depth + 1)
        if not out and e.kind == "Prism Central":
            out = self.by_text(meta.get("region"))
        if not out and depth < 5:  # 2.6c (Jerem, 21:46): what NDB deployed is where it runs, else where its NDB is; an NDB is where its databases run
            src = meta.get("src") or {}
            for i in [*(src.get("on") or []), src.get("ndb"), *self._made_by(e.id)]:
                if i in self.els and i != e.id and (out := self.site_of(self.els[i], depth + 1)):
                    break
        self._site[e.id] = out
        return out

    def _made_by(self, ndb: str) -> list[str]:
        """2.6c: the clusters where the databases an NDB deployed run."""
        if not hasattr(self, "_ndbs"):
            self._ndbs: dict[str, list[str]] = {}
            for x in self.els.values():
                src = (x.meta or {}).get("src") or {}
                if src.get("ndb"):
                    self._ndbs.setdefault(src["ndb"], []).extend(src.get("on") or [])
        return list(dict.fromkeys(self._ndbs.get(ndb, [])))

    def on_map(self, e: Element) -> str:
        """The site the map draws a component on: its own, else Alien world (2.5c). The other pages keep site_of: they say "no site"."""
        return self.site_of(e) or ALIEN_SITE

    def lost(self) -> bool:
        """Something has no place: Alien world is on the map."""
        if self._lost is None:
            self._lost = any(not self.site_of(e) for e in self.els.values())
        return self._lost

    # ---------- boxes

    def health_cl(self, e: Element) -> tuple[str, list[str]]:
        """ok, warn or bad, with why: Prism or vCenter not read, storage nearly full, VMs not protected."""
        m = e.meta or {}
        if e.kind == "vCenter":  # its meta "vc" is how it is read; the one of a cluster names its vCenter
            return ("bad", ["vCenter was not read"]) if (m.get("vc") or {}).get("err") else ("ok", [])
        notes, worst = [], "ok"

        def mark(level, why):
            nonlocal worst
            notes.append(why)
            worst = "bad" if "bad" in (worst, level) else "warn"
        if (m.get("prism") or {}).get("err"):
            mark("bad", "Prism was not read")
        cap = m.get("cap") or {}
        p = pct(cap.get("stoUsed"), cap.get("sto"))
        if p is not None and p >= 95:
            mark("bad", f"storage {p}% full")
        elif p is not None and p >= 85:
            mark("warn", f"storage {p}% full")
        prot = m.get("prot") or {}
        if (prot.get("ppsAt") or prot.get("pdsAt")) and cap.get("vms") and not prot.get("pps") and not prot.get("pds"):
            mark("warn", "its VMs are not protected")
        return worst, notes

    def el_box(self, e: Element, port: str = "") -> dict:
        """A component as a box: in full if this person may see it, else locked."""
        if not self.el_mine(e):
            return self.locked(e.kind or "Component", "shared service" if e.everything else self.el_team(e), port)
        h, notes = self.health_cl(e) if e.kind in CLUSTERS or e.kind in MANAGERS else ("ok", [])
        x = {"ref": f"c:{e.id}", "name": e.name, "kind": e.kind or "Component", "env": e.env or "", "health": h, "notes": notes,
             "app": e.name if e.kind == "Application" else "", "team": self.el_team(e), "tier": tier(e)}
        if port:
            x["port"] = port
        if e.kind in CLUSTERS:
            cap = (e.meta or {}).get("cap") or {}
            x["vms"] = len(self.mine_on(e.id)) if not self.admin else int(cap.get("vms") or 0)
            if self.admin:
                x["sto"] = pct(cap.get("stoUsed"), cap.get("sto"))
                x["cpu"], x["mem"] = cap.get("cpuPct"), pct(cap.get("memUsed"), cap.get("mem"))
        return x

    def cluster_box(self, e: Element) -> dict:
        """A cluster as a box. For a user with VMs on it: its name and their VMs, nothing of the cluster itself (2.5d); else as any component."""
        if self.admin or self.el_mine(e) or not self.has_vms(e):
            return self.el_box(e)
        return {"ref": f"c:{e.id}", "name": e.name, "kind": e.kind, "vms": len(self.mine_on(e.id)), "health": "ok"}

    def vm_box(self, e: Element, v: dict, port: str = "") -> dict:
        """A VM as a box: in full if it is this person's, else locked."""
        if not self.vm_mine(v):
            return self.locked("VM", self.vm_team(v), port)
        cats = v.get("cats") or []
        x = {"ref": f"v:{e.id}:{v.get('id') or v['n']}", "name": v["n"], "kind": "VM", "on": e.name, "power": v.get("p", ""),
             "app": next((c.split(": ", 1)[1] for c in cats if c.startswith("AppType: ")), ""), "cats": cats[:20], "owner": v.get("o", ""),
             "project": v.get("pj", ""), "team": self.vm_team(v), "health": "ok" if self.protected(e, v) else "warn",
             "notes": [] if self.protected(e, v) else ["not protected"], "os": v.get("ost") or []}
        env = next((c.split(": ", 1)[1] for c in cats if c.startswith("Environment: ")), "")
        if env:
            x["env"] = env
        if port:
            x["port"] = port
        return x

    @staticmethod
    def locked(kind: str, team: str, port: str = "") -> dict:
        """Another team's box: what it is, its port, its team. No name, no address."""
        x = {"locked": True, "kind": kind, "team": team or "another team"}
        if port:
            x["port"] = port
        return x

    def place_box(self, pid: str) -> dict:
        """A region or a site, as the pages draw it."""
        x = self.place(pid)
        meta = x["meta"] or {}
        out = {"ref": f"p:{pid}", "id": pid, "kind": x["kind"], "name": x["name"]}
        if x["kind"] == "site":
            out |= {"type": SITE_TYPES.get(meta.get("type", "dc"), "Datacenter"), "city": meta.get("city", ""), "metro": meta.get("metro", ""),
                    "provider": meta.get("provider", "")}
        if x["kind"] == "region":
            out |= {"countries": meta.get("countries") or [], "owners": meta.get("owners", "")}
        if pid in (ALIEN, ALIEN_SITE):
            out |= {"alien": True} | ({"type": "No place yet"} if pid == ALIEN_SITE else {})
        return out

    # ---------- protection

    def protected(self, e: Element, v: dict) -> bool:
        """Covered by a protection domain (by name) or a protection policy (by category)."""
        if e.id not in self._prot:  # 2.6a: asked for every VM of the cluster
            pr = (e.meta or {}).get("prot") or {}
            self._prot[e.id] = ({n for d in pr.get("pds") or [] for n in d.get("vms") or []}, {k for p in pr.get("pps") or [] for k in p.get("cats") or []})
        names, cats = self._prot[e.id]
        return v["n"] in names or (bool(cats) and not cats.isdisjoint(v.get("cats") or []))

    def pc_of(self, e: Element) -> Element | None:
        """The Prism Central of a cluster."""
        return self.els.get((e.meta or {}).get("pc") or "")

    def managers(self, e: Element) -> list[Element]:
        """2.5d: what manages a cluster, from the top: its Prism Central, then its vCenter (a Nutanix cluster on ESXi has both).

        As its readings or its form say, else the one it depends on. Above its Prism Central, the Nutanix Central that one depends on.
        2.5e: for a Kubernetes cluster, the management cluster that deployed it (Cluster API, or its form).
        """
        if e.kind not in CLUSTERS:
            return []
        if e.kind == "Kubernetes":
            boss = self.els.get((e.meta or {}).get("mgmt") or "")
            return [boss] if boss is not None and boss.kind == "Kubernetes" and boss is not e else []
        if not hasattr(self, "_mgr"):
            self._mgr = {(a, self.els[b].kind): self.els[b] for a, b, _k in self.deps if b in self.els and self.els[b].kind in MANAGERS}
        out = []
        for key, kind in (("pc", "Prism Central"), ("vc", "vCenter")):
            i = (e.meta or {}).get(key)
            x = self.els.get(i) if isinstance(i, str) else None
            x = x if x is not None and x.kind == kind else self._mgr.get((e.id, kind))
            if x is not None:
                out.append(x)
        top = self._mgr.get((out[0].id, "Nutanix Central")) if out else None
        return [top, *out] if top is not None else out

    def needs(self, e: Element, but=()) -> list[dict]:
        """What it needs, as boxes. but: the ids of those to leave out."""
        return [self.el_box(self.els[b], "stops without it" if k == "stop" else "works with limits without it") for a, b, k in self.deps if a == e.id and b not in but]

    def over(self, e: Element) -> list[Element]:
        """2.5e: what manages a component and that it does not need to work: its own managers; for a database its NDB, and those of the clusters under it."""
        src = (e.meta or {}).get("src") or {}
        below = [self.els[i] for i in src.get("on") or [] if i in self.els] if e.kind != "Kubernetes" else []
        rows = [self.els.get(src.get("ndb") or ""), *self.managers(e), *(m for x in below for m in self.managers(x))]
        order = lambda x: (MANAGERS.index(x.kind) + 1 if x.kind in MANAGERS else 0, x.name.lower())  # noqa: E731
        return sorted({x.id: x for x in rows if x is not None and x is not e}.values(), key=order)

    def pc_part(self, pc: Element | None, part: str) -> dict:
        """A part of the last reading of a Prism Central (prism.PC_PARTS), read once per request."""
        if pc is None:
            return {}
        key = (pc.id, part)
        if key not in self._pcs:
            self._pcs[key] = get_setting(self.c.s, prism.pc_key(part, pc), {})
        return self._pcs[key]

    def goes_to(self, p: dict) -> list[str]:
        """The clusters a protection policy copies to, by name: a cluster of another Prism Central too, once that one is read (2.5a)."""
        if self._ext is None:
            self._ext = {(e.meta or {}).get("ext"): e.name for e in self.els.values() if (e.meta or {}).get("ext")}
        ids = p.get("ids")
        return [self._ext.get(i) or n for i, n in zip(ids, p.get("to") or [], strict=False)] if ids else p.get("to") or []

    # ---------- what each site holds

    def site_counts(self, sid: str) -> dict:
        """What a site holds: clusters, VMs, not protected; for admins also racks, devices and storage. And its health."""
        cls = [e for e in self.els.values() if e.kind in CLUSTERS and self.on_map(e) == sid and (self.admin or self.el_mine(e) or self.has_vms(e))]
        here = [(self.els[i], self.mine_on(i)) for i in self.lists if self.on_map(self.els[i]) == sid]
        out = {"clusters": len(cls), "vms": sum(len(vms) for _e, vms in here), "notProtected": sum(1 for e, vms in here for v in vms if not self.protected(e, v))}
        if self.admin:
            racks = [p for p in self.places.values() if p.kind == "rack" and self.up(p.id, "site") == sid]
            out |= {"racks": len(racks), "devices": sum(1 for e in self.els.values() if e.place and self.on_map(e) == sid and not e.part)}
            sto = [((e.meta or {}).get("cap") or {}) for e in cls]
            out["sto"], out["stoUsed"] = sum(x.get("sto") or 0 for x in sto) or None, sum(x.get("stoUsed") or 0 for x in sto) or None
        worst = "ok"
        for e in cls:
            h = self.health_cl(e)[0] if self.admin else "ok"
            worst = "bad" if "bad" in (worst, h) else "warn" if "warn" in (worst, h) else "ok"
        if out["notProtected"] and worst == "ok":
            worst = "warn"
        out["health"] = worst
        return out

    def has_vms(self, e: Element) -> bool:
        """This person has a VM on this cluster."""
        return bool(self.mine_on(e.id))

    # ---------- lines between places

    def lines(self, ends) -> list[dict]:
        """The lines between places, grouped by pair of ends; ends(place id) gives the end drawn (a region, a site) or ""."""
        groups: dict[tuple, list] = {}
        for x in self.c.s.scalars(select(PlaceLink)):
            a, b = ends(x.a), ends(x.b)
            if not a or not b or a == b:
                continue
            k = tuple(sorted((a, b)))
            row = {"id": x.id, "kind": x.kind, "label": LINE_KINDS.get(x.kind, x.kind), "pair": x.pair}
            if self.admin:
                row |= {"provider": x.provider, "bw": x.bw, "lat": x.lat, "use": x.use, "note": x.note,
                        "aDev": self.els[x.a_dev].name if x.a_dev in self.els else "", "bDev": self.els[x.b_dev].name if x.b_dev in self.els else ""}
            groups.setdefault(k, []).append(row)
        out = []
        for (a, b), rows in groups.items():
            out.append({"a": a, "b": b, "lines": rows, "redundant": len(rows) > 1, "bw": sum(r.get("bw") or 0 for r in rows) if self.admin else None})
        return out


# ---------- levels

def world(c: Ctx) -> dict:
    """The whole company: each region with its sites, and the lines between regions."""
    w = World(c)
    mine = w.mine_sites()
    regions = []
    for rid in w.regions():
        sites = [s for s in w.sites() if w.up(s, "region") == rid and s in mine]
        if not sites and not w.admin:
            continue
        boxes = [w.place_box(s) | w.site_counts(s) for s in sites]
        r = w.place_box(rid)
        r["sites"] = boxes
        r["health"] = "bad" if any(b["health"] == "bad" for b in boxes) else "warn" if any(b["health"] == "warn" for b in boxes) else "ok"
        r["vms"] = sum(b["vms"] for b in boxes)
        if rid == ALIEN:
            r |= aliens(w)
        regions.append(r)
    seen = {r["id"] for r in regions}
    out = {"regions": regions, "lines": [x for x in w.lines(lambda p: w.up(p, "region")) if x["a"] in seen and x["b"] in seen],
           "virtual": w.virtual, "admin": w.admin}
    if not regions:
        out["empty"] = "Nothing of yours on the map yet. VMs whose Prism owner is you, or whose project has the name of one of your teams, show here." if not w.admin \
            else "No site yet. Type the regions and sites in Administration, Places and links, or give each Prism Central a region in Components."
    return out


def aliens(w: World) -> dict:
    """What lives in Alien world, as its card says it: the clusters first, then the rest; the parts of a cluster are in it."""
    here = [e for e in w.els.values() if not w.site_of(e) and not (e.part and e.part in w.els) and (w.admin or w.el_mine(e) or (e.kind in CLUSTERS and w.has_vms(e)))]
    here.sort(key=lambda e: (rank(e), e.name.lower()))
    n = sum(1 for e in here if e.kind in CLUSTERS)

    def box(e: Element) -> dict:
        h, notes = w.health_cl(e) if w.admin and (e.kind in CLUSTERS or e.kind in MANAGERS) else ("ok", [])
        return {"ref": f"c:{e.id}", "name": e.name, "kind": e.kind, "health": h, "notes": notes}
    return {"clusters": n, "others": len(here) - n, "some": [box(e) for e in here[:SOME]]}


def rank(e: Element) -> int:
    """The order of a list: Nutanix Central, Prism Central, vCenter, then the clusters, then the rest."""
    return MANAGERS.index(e.kind) if e.kind in MANAGERS else len(MANAGERS) + (e.kind not in CLUSTERS)


def managed(w: World, sid: str, clusters: list[tuple[Element, dict]]) -> list[dict]:
    """2.5d: the clusters of a site under what manages them: [{"box", "kids"}], Prism Central, then vCenter, then the clusters.

    A manager that stands on another site is there too, with the name of that site: the clusters are never without it. One that stands here
    and manages nothing here comes with no kid. A person sees only the managers they may see; the clusters of the others come alone.
    """
    root: dict = {}
    seen: set[str] = set()

    def node(level: dict, e: Element) -> dict:
        seen.add(e.id)
        if e.id not in level:
            at = w.on_map(e)
            box = w.el_box(e) | {"clusters": 0} | ({"at": (w.place(at) or {}).get("name", "")} if at != sid else {})
            level[e.id] = {"e": e, "box": box, "kids": {}}
        return level[e.id]
    for e, box in clusters:
        level = root
        for m in w.managers(e):
            if w.admin or w.el_mine(m):
                x = node(level, m)
                x["box"]["clusters"] += 1
                level = x["kids"]
        level[e.id] = {"e": e, "box": box, "kids": {}}
    for e in w.els.values():
        if e.kind in MANAGERS and w.on_map(e) == sid and e.id not in seen and (w.admin or w.el_mine(e)):
            node(root, e)

    def out(level: dict) -> list[dict]:
        return [{"box": x["box"], "kids": out(x["kids"])} for x in sorted(level.values(), key=lambda x: (rank(x["e"]), x["e"].name.lower()))]
    return out(root)


def region(c: Ctx, rid: str) -> dict:
    """One region: its sites (grouped by metro), the lines between them and to other regions, and the copies between them."""
    w = World(c)
    r = w.place(rid)
    if r is None or r["kind"] != "region":
        return {"missing": True}
    mine = w.mine_sites()
    sites = [s for s in w.sites() if w.up(s, "region") == rid and s in mine]
    if not sites and not w.admin:
        return {"missing": True}
    boxes = []
    for s in sites:
        b = w.place_box(s) | w.site_counts(s)
        here = [e for e in sorted(w.els.values(), key=lambda e: e.name.lower()) if e.kind in CLUSTERS and w.on_map(e) == s and (w.admin or w.el_mine(e) or w.has_vms(e))]
        b["clusters"] = [w.cluster_box(e) for e in here]
        b["tree"] = managed(w, s, list(zip(here, b["clusters"], strict=True)))
        boxes.append(b)
    metros: dict[str, list] = {}
    for b in boxes:
        if b.get("metro"):
            metros.setdefault(b["metro"], []).append(b["id"])
    ids = {b["id"] for b in boxes}
    inside, outside = [], []
    for x in w.lines(lambda p: w.up(p, "site") or w.up(p, "region")):
        a_in, b_in = x["a"] in ids, x["b"] in ids
        if a_in and b_in:
            inside.append(x)
        elif a_in or b_in:  # a line to another region: drawn as a stub, named by the region at the other end
            other = x["b"] if a_in else x["a"]
            reg = w.up(other, "region")
            if reg and reg != rid:
                outside.append(x | {"site": x["a"] if a_in else x["b"], "to": w.place(reg)["name"], "toId": reg})
    cps, idle = copies(w, ids)
    return {"region": w.place_box(rid) | {"path": w.path(rid)}, "sites": boxes, "metros": [{"name": k, "sites": v} for k, v in sorted(metros.items())],
            "lines": inside, "out": outside, "copies": cps, "idle": idle, "admin": w.admin, "virtual": w.virtual}


def copies(w: World, sites: set[str]) -> tuple[list[dict], int]:
    """2.3c, replication on the map: the copies from the clusters of these sites to other clusters, by protection policy and domain.

    For each pair of sites: the policies, their RPO, and whether the newest recovery point of each VM covered is younger than
    the RPO (met), older (missed), or not read. 2.5d: inside one site, and in Alien world, the pair is the one of the clusters (from,
    into): "Alien world to Alien world" said nothing. A remote site of Prism Element that has the name of a cluster is that cluster. A
    policy that covers no VM here copies nothing: it is counted only. A user sees only the copies of their VMs.
    """
    named = {}
    for e in w.els.values():
        if e.kind in CLUSTERS:
            for n in (e.name, *(str(f).partition(".")[0] for f in e.fqdns or [])):
                named.setdefault(n.strip().lower(), e)
    pairs: dict[tuple, dict] = {}
    idle: set[str] = set()

    def add(e: Element, to: str, key: tuple, policy: dict, met: int, missed: int, unknown: int) -> None:
        t = named.get(to.strip().lower())
        if t is not None and t.id == e.id:  # its own recovery points, not a copy
            return
        a, b = w.on_map(e), w.on_map(t) if t is not None else ""
        theirs = not w.admin and b and b not in w.mine_sites()
        if a in (b, ALIEN_SITE) or b == ALIEN_SITE:
            into = to if t is None else t.name if w.admin or w.el_mine(t) or w.has_vms(t) else "another cluster"
            k, row, b = (a, e.id, into), {"from": e.name, "into": into}, "" if theirs else b
        elif theirs:
            k, row, b = (a, "other"), {"toName": "another site"}, ""
        else:
            k, row = (a, b or "?" + to), {} if b else {"toName": to}
        r = pairs.setdefault(k, {"a": a, "b": b, "bName": w.place(b)["name"] if b else "", "toName": "", "policies": {}, "seen": set(),
                                 "met": 0, "missed": 0, "unknown": 0, "vms": 0} | row)
        if (key, e.id) in r["seen"]:  # a policy with two targets on the same site: its VMs are counted once
            return
        r["seen"].add((key, e.id))
        x = r["policies"].setdefault(key, policy | {"vms": 0, "met": 0, "missed": 0, "unknown": 0})
        for d in (x, r):
            d["met"] += met
            d["missed"] += missed
            d["unknown"] += unknown
            d["vms"] += met + missed + unknown
    for e in w.els.values():
        if e.kind not in CLUSTERS or w.on_map(e) not in sites:
            continue
        pr = (e.meta or {}).get("prot") or {}
        mine = w.mine_on(e.id)
        part = w.pc_part(w.pc_of(e), "rp")
        rps = part.get("rps") or {}
        for p in pr.get("pps") or []:
            vms = [v for v in mine if set(p.get("cats") or []) & set(v.get("cats") or [])]
            if not vms:
                idle.add(p["name"])
                continue
            met = missed = unknown = 0
            for v in vms:
                last = rps.get(v.get("id") or "")
                age = _ago(last["at"], part.get("at")) if last else None
                if age is None or not p.get("rpo"):
                    unknown += 1
                elif age <= p["rpo"] * 1.5:  # a copy may come a little after the RPO: half of it again is still met
                    met += 1
                else:
                    missed += 1
            kind = "sync" if p.get("rpo") == 0 else "near" if (p.get("rpo") or 3600) < 900 else "async"
            for to in w.goes_to(p):
                add(e, to, ("pp", p["name"]), {"name": p["name"], "rpo": dur(p.get("rpo")), "kind": kind}, met, missed, unknown)
        for d in pr.get("pds") or []:
            n = sum(1 for v in mine if v["n"] in d.get("vms", []))
            if not n:
                idle.add(d["name"])
                continue
            for to in d.get("to") or []:
                add(e, to, ("pd", d["name"]), {"name": d["name"], "rpo": d.get("every", ""), "kind": "pd"}, 0, 0, n)
    used = {p["name"] for r in pairs.values() for p in r["policies"].values()}
    out = []
    for r in pairs.values():
        r["policies"] = list(r["policies"].values())
        r["state"] = "missed" if r["missed"] else "met" if r["met"] else "unknown"
        del r["seen"]
        out.append(r)
    out.sort(key=lambda r: (r.get("from", "").lower(), (r.get("into") or r["bName"] or r["toName"]).lower()))
    return out, len(idle - used) if w.admin else 0


def site(c: Ctx, sid: str, view: str = "logical") -> dict:
    """One site. Logical: its components in tiers, with the links between them. Physical (admins): rooms, rows and racks."""
    w = World(c)
    x = w.place(sid)
    if x is None or x["kind"] != "site" or (sid not in w.mine_sites() and not w.admin):
        return {"missing": True}
    head = w.place_box(sid) | w.site_counts(sid) | {"path": w.path(sid)}
    if view == "physical":
        if not w.admin:
            return {"site": head, "refused": "The racks are shown to admins only."}
        return {"site": head, "view": "physical", **physical(w, sid)}
    here = [e for e in w.els.values() if w.on_map(e) == sid]
    # the parts of a cluster fold into it, the switches of a fabric into the fabric
    top = {e.id: e for e in here if not (e.part and e.part in w.els and w.els[e.part].kind in (*CLUSTERS, "Switch fabric"))}
    disp = {e.id: (e.part if e.id not in top and e.part in top else e.id) for e in here}
    shown = [e for e in top.values() if w.admin or w.el_mine(e) or (e.kind in CLUSTERS and w.has_vms(e))]
    tiers, drawn = [], {}
    for k, label in TIERS:
        boxes = []
        for e in sorted((e for e in shown if tier(e) == k), key=lambda e: e.name.lower()):
            b = w.cluster_box(e) | {"tier": k}
            parts = [p for p in here if p.part == e.id]
            if parts and w.admin:
                b["parts"] = len(parts)
            if k == "storage" or e.kind in CLUSTERS:
                b |= storage_of(w, e)
            boxes.append(b)
            drawn[e.id] = b
        if boxes:
            tiers.append({"id": k, "name": label, "boxes": boxes})
    ids = {e.id for e in shown}
    links = set()
    for a, b, k in w.deps:
        da, db = disp.get(a), disp.get(b)
        if da in ids and db in ids and da != db:
            links.add((da, db, k))
    if w.admin:
        for e in here:
            for v in e.net or []:
                for n in v.get("nics") or []:
                    da, db = disp.get(e.id), disp.get(n.get("sw"))
                    if da in ids and db in ids and da != db:
                        links.add((da, db, "net"))
    # 2.5d: the page draws this in place of the Management tier and of the clusters: each cluster is under what manages it
    tree = managed(w, sid, [(e, drawn[e.id]) for e in sorted(shown, key=lambda e: e.name.lower()) if e.kind in CLUSTERS])
    return {"site": head, "view": "logical", "tiers": tiers, "tree": tree, "links": [{"a": f"c:{a}", "b": f"c:{b}", "k": k} for a, b, k in sorted(links)], "admin": w.admin,
            "clouds": clouds_at(c, sid), "k8s": k8s_at(c, sid)}


def k8s_at(c: Ctx, sid: str) -> list[dict]:
    """2.4d: the Kubernetes clusters whose nodes run on this site (k8sinv.py), when Security reads any."""
    from . import k8sinv
    from .tables import SecSource
    if c.s.scalar(select(SecSource.id).where(SecSource.kind == "k8s").limit(1)) is None:
        return []
    from .security import Lab
    return k8sinv.at_site(Lab(c), sid)


def clouds_at(c: Ctx, place: str) -> list[dict]:
    """2.4c: the company cloud accounts placed on this site (Administration, Clouds) that this person may see, with their subnets in Network."""
    from .routes.clouds import _visible_company, providers
    from .tables import CloudAccount
    names = {p["id"]: p["name"] for p in providers(c.s)}
    out = []
    for x in c.s.scalars(select(CloudAccount).where(CloudAccount.place == place, CloudAccount.owner == "").order_by(CloudAccount.name)):
        if not _visible_company(c, x):
            continue
        nets = [{"cidr": n.cidr, "name": n.name} for n in c.s.scalars(select(Subnet).where(Subnet.cloud == x.id).order_by(Subnet.lo))]
        out.append({"id": x.id, "name": x.name, "provider": x.provider, "providerName": names.get(x.provider, x.provider), "regions": x.regions or [],
                    "envs": x.envs or [], "subnets": nets})
    return out


def storage_of(w: World, e: Element) -> dict:
    """2.3c, storage on the map: the containers of a Nutanix cluster, how full, and the VMs on each (a user: their VMs only)."""
    sto = (e.meta or {}).get("sto") or {}
    if not sto.get("containers"):
        return {}
    by_ctr: dict[str, dict] = {}
    for v in w.mine_on(e.id):
        for d in v.get("d") or []:
            if len(d) > 2 and d[2] and v["n"] not in by_ctr.setdefault(d[2], {}):
                by_ctr[d[2]][v["n"]] = True
    out = []
    for x in sto["containers"]:
        if x.get("internal"):
            continue
        if not w.admin and not by_ctr.get(x["name"]):
            continue
        row = {"name": x["name"], "vms": len(by_ctr.get(x["name"], [])), "apps": []}
        if w.admin:
            row |= {"max": x.get("max"), "used": x.get("used"), "pct": pct(x.get("used"), x.get("max")), "rf": x.get("rf")}
        out.append(row)
    return {"containers": out[:20]} if out else {}


def physical(w: World, sid: str) -> dict:
    """Rooms, rows and racks of a site, with how many units each rack uses."""
    kids: dict[str, list] = {}
    for p in w.places.values():
        kids.setdefault(p.parent, []).append(p)
    used: dict[str, int] = {}
    count: dict[str, int] = {}
    for e in w.els.values():
        if e.place in w.places and w.places[e.place].kind == "rack" and w.stands(e)["as"] == "device":
            count[e.place] = count.get(e.place, 0) + 1
            if e.u:
                used[e.place] = used.get(e.place, 0) + max(1, e.uh or 1)

    def rack(p: Place) -> dict:
        size = int((p.meta or {}).get("u") or 42)
        return {"id": p.id, "ref": f"p:{p.id}", "name": p.name, "u": size, "used": used.get(p.id, 0), "devices": count.get(p.id, 0),
                "pct": pct(used.get(p.id, 0), size)}

    def rows_of(pid: str) -> list[dict]:
        out = [{"id": r.id, "name": r.name, "racks": [rack(k) for k in kids.get(r.id, []) if k.kind == "rack"]} for r in kids.get(pid, []) if r.kind == "row"]
        loose = [rack(k) for k in kids.get(pid, []) if k.kind == "rack"]
        if loose:
            out.append({"id": "", "name": "Racks", "racks": loose})
        return out
    rooms = [{"id": r.id, "name": r.name, "rows": rows_of(r.id)} for r in kids.get(sid, []) if r.kind == "room"]
    direct = rows_of(sid)
    if direct:
        rooms.append({"id": "", "name": "Not in a room" if rooms else "Racks", "rows": direct})
    loose = sorted(e.name for e in w.els.values() if w.stands(e)["as"] == "device" and w.on_map(e) == sid and not (e.place in w.places and w.places[e.place].kind == "rack"))
    return {"rooms": rooms, "notInRack": loose[:60], "notInRackN": len(loose)}


def rack(c: Ctx, pid: str) -> dict:
    """One rack, unit by unit (admins)."""
    w = World(c)
    p = w.places.get(pid)
    if p is None or p.kind != "rack":
        return {"missing": True}
    if not w.admin:
        return {"refused": "The racks are shown to admins only."}
    size = int((p.meta or {}).get("u") or 42)
    units, loose = [], []
    for e in sorted(w.els.values(), key=lambda e: (-(e.u or 0), e.name.lower())):
        if e.place != pid or w.stands(e)["as"] != "device":
            continue
        b = w.el_box(e)
        if e.u:
            units.append(b | {"u": e.u, "h": max(1, e.uh or 1)})
        else:
            loose.append(b)
    return {"rack": {"id": p.id, "ref": f"p:{p.id}", "name": p.name, "u": size, "path": w.path(pid)}, "units": units, "loose": loose,
            "free": size - sum(x["h"] for x in units)}


# ---------- Focus

def _flows(c: Ctx, ips: list[str]) -> list:
    try:
        return list(c.s.execute(text(
            "SELECT src, dst, port, proto, action, policy, SUM(n) AS n FROM flow_hour WHERE at >= now() - make_interval(hours => :h) AND (src = ANY(:ips) OR dst = ANY(:ips)) "
            "GROUP BY src, dst, port, proto, action, policy ORDER BY n DESC LIMIT :lim"), {"h": HOURS, "ips": ips, "lim": MAX_FLOWS}))
    except Exception:  # noqa: BLE001  no table yet: no traffic
        c.s.rollback()
        return []


def owners(w: World) -> dict[str, tuple]:
    """Each address: ("v", cluster, row) for a VM, ("c", component) for a component. VMs first."""
    out: dict[str, tuple] = {}
    for e in w.els.values():
        for a in e.ips or []:
            out.setdefault(str(a), ("c", e))
    for e, v in w.vms.values():
        for a in v.get("ips") or []:
            out[str(a)] = ("v", e, v)
    return out


def _port(proto: str, port: int) -> str:
    return f"{proto} {port}" if port else proto


def focus(c: Ctx, ref: str, depth: int = 1) -> dict:
    """One thing in the centre: what comes in, what goes out, where it is, its ports, and for a VM its details."""
    from . import views

    w, over, built = World(c), [], []
    kind, _, rest = ref.partition(":")
    if kind == "v":
        found = w.vms.get(ref)
        if found is None or not w.vm_mine(found[1]):
            return {"missing": True}
        e, v = found
        center = w.vm_box(e, v) | {"details": vm_details(w, e, v)}
        ips = [a for a in v.get("ips") or [] if a]
        sid = w.on_map(e)
        above = w.path(sid) + [{"ref": f"c:{e.id}", "kind": e.kind, "name": e.name}] if sid else [{"ref": f"c:{e.id}", "kind": e.kind, "name": e.name}]
        ins, outs, below = [], [], []
    elif kind == "c":
        e = w.els.get(rest)
        # 2.5e: a cluster where this user has VMs opens too, from "Runs on" and from its site: its name, its place and their VMs there, nothing more
        mine = e is not None and w.el_mine(e)
        if e is None or not (mine or (e.kind in CLUSTERS and w.has_vms(e))):
            return {"missing": True}
        center = w.cluster_box(e)
        center["details"] = el_details(w, e) if mine else {"kind": e.kind, "vms": center["vms"]}
        ips = ([str(a) for a in e.ips or []] or views.addresses(w, e)) if mine else []
        sid = w.on_map(e)
        on = w.stands(e)
        above = w.path((w.place_of(e) if w.admin else "") or sid)
        host = w.els.get(on.get("id") or "") if w.admin or on["as"] == "vm" else None
        if host is not None:  # 2.5a: a CVM is on its node, another VM on its cluster
            above.append({"ref": f"c:{host.id}", "kind": host.kind, "name": host.name})
        if e.u and w.admin:
            above.append({"kind": "unit", "name": f"U{e.u}" + (f"-U{e.u + e.uh - 1}" if (e.uh or 1) > 1 else "")})
        ins = [w.el_box(w.els[a], "needs it" if k == "stop" else "needs it, works with limits without") for a, b, k in w.deps if b == e.id and (mine or w.el_mine(w.els[a]))]
        outs = w.needs(e) if mine else []
        below = ports_of(w, e) if w.admin else []
        # 2.5d: the clusters of a manager are after it, when no dependency says it already. 2.5e: what manages the one in the middle is apart
        # ("over"), never among what it needs: it goes on when they stop
        said = {a for a, b, _k in w.deps if b == e.id} | {b for a, b, _k in w.deps if a == e.id}
        over = [x for x in w.over(e) if w.admin or w.el_mine(x)]
        above += [{"ref": f"c:{x.id}", "kind": x.kind, "name": x.name} for x in w.managers(e) if x in over]
        if e.kind in MANAGERS or e.kind == "Kubernetes":
            outs += [w.el_box(x, "managed by it") for x in sorted(w.els.values(), key=lambda x: x.name.lower()) if x.id not in said and e in w.managers(x)]
        if (e.meta or {}).get("ndb"):  # 2.3c: an NDB server runs its databases on these VMs; 2.5d: found by their UUID, their address or their name
            rows = w.dbs().table(e)
            # 2.5e: the databases it deployed, each a component of the Application view; a DB server when none of its databases is one
            made = {src["id"]: x for x in w.els.values() if (src := (x.meta or {}).get("src") or {}).get("ndb") == e.id}
            outs += [w.el_box(x, "deployed by it") for x in sorted(made.values(), key=lambda x: x.name.lower())]
            built = views.built(w, e) if w.admin else []
            for x in rows:
                if any(d["id"] in made for d in x["dbs"]):
                    continue
                outs.append(w.vm_box(*w.vms[x["ref"]], "DB server") if x["ref"] else {"ref": "", "name": x["name"], "kind": "DB server", "health": "ok", "port": x["engine"], "notes": ["no VM found"]})
            seen: dict[str, dict] = {}
            for x in rows if w.admin else []:
                for d in x["dbs"]:
                    seen.setdefault(d["id"] or d["name"], d | {"on": []})["on"].append(x["vm"]["n"] if x["vm"] else x["name"])
            center["details"]["ndb"] = [{k: d[k] for k in ("name", "db", "inside", "engine", "status", "clone", "on")} for d in sorted(seen.values(), key=lambda d: d["name"].lower())][:200]
    else:
        return {"missing": True}
    # the flows of the last 24 hours, both ways, named by what has each address
    who = owners(w) if ips else {}
    fl_in: dict[tuple, dict] = {}
    fl_out: dict[tuple, dict] = {}
    own = set(ips)
    for r in _flows(c, ips) if ips else []:
        if r.src in own and r.dst in own:  # 2.5e: between the VMs of one application, or the DB servers of one database
            continue
        out = r.src in own
        other = r.dst if out else r.src
        o = who.get(other)
        p = _port(r.proto, r.port)
        if o is None:
            box = {"ref": "", "name": other, "kind": "Address", "health": "ok"}
        elif o[0] == "v":
            box = w.vm_box(o[1], o[2])
        else:
            box = w.el_box(o[1])
        key = (box.get("ref") or box.get("name") or "", box["kind"], box.get("team", ""))
        side = fl_out if out else fl_in
        row = side.setdefault(key, box | {"ports": [], "n": 0, "blocked": 0})
        if p not in row["ports"]:
            row["ports"].append(p)
        row["n"] += int(r.n)
        if r.action in BLOCKED:
            row["blocked"] += int(r.n)
    for side, rows in ((ins, fl_in), (outs, fl_out)):
        side += [x | {"flow": True} for x in sorted(rows.values(), key=lambda x: -x["n"])]
    ins, outs = merge_locked(ins)[:SIDE], merge_locked(outs)[:SIDE]
    if depth >= 2:
        for side in (ins, outs):
            for x in side[:16]:
                if x.get("ref", "").startswith("c:"):
                    eid = x["ref"][2:]
                    x["more"] = merge_locked([w.el_box(w.els[b]) for a, b, k in w.deps if a == eid][:8] + [w.el_box(w.els[a]) for a, b, k in w.deps if b == eid][:8])
    if kind == "c":
        center["view"] = views.view_of(views.names(c.s), e.kind)
    out = {"center": center, "in": ins, "out": outs, "above": above, "below": below, "admin": w.admin, "hours": HOURS, "over": [w.el_box(x) | {"why": views.why(w, e, x)} for x in over]}
    if built:
        out["built"] = built
    if kind == "c" and runs_vms(e):
        out["on"] = [x for x in runs_on(w, e) if w.el_mine(e) or not x.get("locked")]  # on a cluster that is not theirs: their own only
    if center.get("view") == views.APPLICATION:
        out["app"] = views.around(w, e, ins, outs)
    return out


def runs_vms(e: Element) -> bool:
    """A cluster with VMs, or one of its nodes."""
    return (e.kind in CLUSTERS and e.kind != "Kubernetes") or e.kind in HOST_KINDS


def runs_on(w: World, e: Element) -> list[dict]:
    """2.5d, the VMs of a cluster or of a node, on its right in Focus.

    Jerem, 18 December 21:25, on angharad and its 53 VMs: "No vms here  ?". A user gets their own in full, those of others as locked boxes
    with their number. Without the long list of categories: there may be thousands of VMs.
    """
    node = e.kind in HOST_KINDS
    called = {str(x).lower() for x in (e.name, *(e.fqdns or []))}

    def here(v: dict) -> bool:
        at = str(v.get("host") or "").lower()
        return not node or (bool(at) and bool({at, at.partition(".")[0]} & called))

    cl = w.els.get((e.part or "") if node else e.id)
    kept = w.lists.get(cl.id) if cl is not None else None
    mine = sorted(((cl, v) for v in (kept.vms if kept is not None else []) if here(v)), key=lambda x: x[1]["n"].lower())
    return merge_locked([{k: y for k, y in w.vm_box(cl, v).items() if k not in ("cats", "on")} for cl, v in mine[:ON]])


def merge_locked(rows: list[dict]) -> list[dict]:
    """Locked boxes of the same kind and team are one box, with their ports and counts added."""
    out, seen = [], {}
    for x in rows:
        if not x.get("locked"):
            out.append(x)
            continue
        k = (x["kind"], x["team"])
        if k in seen:
            y = seen[k]
            y["count"] = y.get("count", 1) + 1
            for p in x.get("ports") or ([x["port"]] if x.get("port") else []):
                if p not in y.setdefault("ports", []):
                    y["ports"].append(p)
            y["n"] = y.get("n", 0) + x.get("n", 0)
            y["blocked"] = y.get("blocked", 0) + x.get("blocked", 0)
        else:
            y = dict(x)
            if y.get("port") and not y.get("ports"):
                y["ports"] = [y["port"]]
            seen[k] = y
            out.append(y)
    return out


def ports_of(w: World, e: Element) -> list[dict]:
    """Its cards and where each goes (a switch and its port); for a switch, who is on it and on which port. Admins only."""
    out = []
    for v in e.net or []:
        for n in v.get("nics") or []:
            sw = w.els.get(n.get("sw") or "")
            out.append({"nic": n.get("nic", ""), "group": v.get("name", ""), "mode": v.get("mode", ""), "to": sw.name if sw else "a switch", "toRef": f"c:{sw.id}" if sw else "",
                        "port": n.get("port", "")})
    if e.kind in ("Switch", "Switch fabric"):
        mine = {e.id} | {x.id for x in w.els.values() if x.part == e.id}
        for x in w.els.values():
            for v in x.net or []:
                for n in v.get("nics") or []:
                    if n.get("sw") in mine:
                        out.append({"nic": n.get("port", ""), "group": "", "mode": "", "to": x.name, "toRef": f"c:{x.id}", "port": n.get("nic", "")})
    return out[:120]


def el_details(w: World, e: Element) -> dict:
    """The panel of a component in Focus."""
    out = {"kind": e.kind, "env": e.env or "", "desc": e.descr or "", "team": w.el_team(e)}
    if w.admin:
        out |= {"fqdns": e.fqdns or [], "ips": e.ips or []}
    if e.kind in CLUSTERS:
        cap = (e.meta or {}).get("cap") or {}
        out["vms"] = len(w.mine_on(e.id))
        if w.admin:
            out["cap"] = {k: cap.get(k) for k in ("nodes", "cpuPct", "mem", "memUsed", "sto", "stoUsed")}
        out |= storage_of(w, e)
    return out


def vm_net(w: World, e: Element, v: dict) -> list[dict]:
    """2.5d, the network of a VM without opening its page (Jerem, 18 December 19:41): for each card its subnet, VLAN, range, gateway and addresses.

    For an admin, the way out too, as far as it is read: the virtual switch of its node, the cards of that switch, the switch and the port of each.
    """
    pc = w.pc_of(e)
    vpcs = get_setting(w.c.s, prism.vpcs_key(pc), {}).get("vpcs") or [] if pc is not None else []
    read = get_setting(w.c.s, prism.nets_key(pc), {}).get("nets") or [] if pc is not None else []
    at = (v.get("host") or "").lower()
    node = next((x for x in w.els.values() if x.part == e.id and at and x.name.lower() in (at, at.partition(".")[0])), None) if w.admin else None
    out = []
    for n in v.get("nics") or [x | {"ips": []} for x in v.get("subs") or []]:
        ips = [a for a in n.get("ips") or [] if a]
        known = next(iter(w.c.s.scalars(select(Subnet).where(Subnet.cidr == n["cidr"]))), None) if n.get("cidr") else None
        known = known or next((x for x in (subnet_of(w.c.s, a) for a in ips) if x is not None), None)
        vpc = next(((q, x) for q in vpcs for x in q.get("subnets") or [] if x["name"] == n["name"]), None) if n.get("type") == "OVERLAY" else None
        gw = (known.gw if known else "") or next((x["gw"] for x in read if x.get("gw") and (x["name"], x.get("cidr")) == (n["name"], n.get("cidr"))), "")
        row = {"name": n["name"], "vlan": n.get("vlan") or (known.vlan if known else ""), "cidr": n.get("cidr") or (known.cidr if known else ""), "ips": ips, "gw": gw,
               "net": known.name if known and known.name != n["name"] else "", "vpc": vpc[0]["name"] if vpc else "",
               "fips": [f["ext"] for f in vpc[0].get("fips") or [] if f.get("int") in ips] if vpc else []}
        if w.admin:
            row["gwOn"] = next((x.name for x in w.els.values() if gw and gw in (x.ips or [])), "")
            sws = (node.net or []) if node is not None else []
            sw = next((x for x in sws if n.get("sw") and x.get("name") == n["sw"]), None) or (sws[0] if len(sws) == 1 and not n.get("sw") else None) or {}
            cards = [k for k in sw.get("nics") or [] if k.get("sw") in w.els]
            row["out"] = {"sw": sw.get("name") or n.get("sw", ""), "mode": sw.get("mode", ""), "node": node.name if node is not None else v.get("host", ""),
                          "links": [{"nic": k.get("nic", ""), "to": w.els[k["sw"]].name, "ref": f"c:{k['sw']}", "port": k.get("port", "")} for k in cards]}
        out.append(row)
    return out[:8]


def vm_details(w: World, e: Element, v: dict) -> dict:
    """The rows of a VM's panel (19:35): CPU, memory, storage, network, categories, tags, security, protection, DR."""
    pc = w.pc_of(e)
    cats = v.get("cats") or []
    disks = [{"name": d[0], "size": d[1], "container": d[2] if len(d) > 2 else "", "vg": d[3] if len(d) > 3 else ""} for d in v.get("d") or []]
    # security: the Flow policies that secure one of its categories
    pols = w.pc_part(pc, "sec")
    sec = []
    for p in pols.get("secpols") or []:
        if not set(p.get("secured") or []) & set(cats):
            continue
        rules = []
        for r in p.get("rules") or []:
            if r.get("t") in ("INTRA_GROUP", "QUARANTINE") and not r.get("ports"):
                continue
            other = ", ".join(r.get("src") or []) if r.get("in") else ", ".join(r.get("dst") or [])
            other = other or ", ".join(r.get("net") or []) or ("anything" if r.get("all") else "")
            rules.append({"dir": "in" if r.get("in") else "out", "other": other, "ports": ", ".join(r.get("ports") or []) or "any"})
        sec.append({"name": p["name"], "type": p.get("type", ""), "state": p.get("state", ""), "rules": rules[:20]})
    # protection: the policies and domains that cover it, the newest recovery point, the RPO met or not
    pr = (e.meta or {}).get("prot") or {}
    prot = []
    rpo = None
    for p in pr.get("pps") or []:
        if set(p.get("cats") or []) & set(cats):
            prot.append({"kind": "Protection policy", "name": p["name"], "rpo": dur(p.get("rpo")), "to": w.goes_to(p)})
            rpo = p.get("rpo") if rpo is None or (p.get("rpo") is not None and p["rpo"] < rpo) else rpo
    for d in pr.get("pds") or []:
        if v["n"] in d.get("vms", []):
            prot.append({"kind": "Protection domain", "name": d["name"], "rpo": d.get("every", ""), "to": d.get("to") or []})
    part = w.pc_part(pc, "rp")
    last = (part.get("rps") or {}).get(v.get("id") or "")
    age = _ago(last["at"], part.get("at")) if last else None
    met = None if age is None or not rpo else age <= rpo * 1.5
    # disaster recovery: the recovery plans that start it, by one of its categories or by name
    dr = []
    for p in w.pc_part(pc, "plans").get("plans") or []:
        for i, st in enumerate(p.get("stages") or []):
            hit = starts(st, v)
            if hit is not None:
                dr.append({"name": p["name"], "stage": i + 1, "stages": len(p.get("stages") or []), "by": ", ".join(hit) if hit else "by name", "maps": len(p.get("maps") or [])})
                break
    uses = {}
    for x in sec:
        for k in cats:
            if any(k in (p.get("secured") or []) for p in (pols.get("secpols") or []) if p["name"] == x["name"]):
                uses.setdefault(k, []).append("security policy " + x["name"])
    for p in pr.get("pps") or []:
        for k in set(p.get("cats") or []) & set(cats):
            uses.setdefault(k, []).append("protection policy " + p["name"])
    for p in dr:
        for k in p["by"].split(", "):
            if k in cats:
                uses.setdefault(k, []).append("recovery plan " + p["name"])
    comp = next((x for x in w.els.values() if x.kind == "VM" and ((x.meta or {}).get("vm") or {}).get("id") == v.get("id")), None)
    ref = f"v:{e.id}:{v.get('id') or v['n']}"
    out = {"os": v.get("os", ""), "osby": v.get("osby", ""), "ost": v.get("ost") or [],  # 2.5d: its system, as its guest tools say it
           "cpu": v.get("cpu"), "mem": v.get("mem"), "power": v.get("p", ""), "cluster": e.name, "pc": pc.name if pc else "", "disks": disks,
           "databases": w.dbs().databases(ref), "dbservers": w.dbs().servers(ref),  # 2.3c: what NDB runs on it; 2.5d: with every name
           "cats": [{"cat": k, "uses": uses.get(k, [])} for k in cats], "tags": {"env": comp.env, "desc": comp.descr} if comp is not None else None,
           "security": sec, "secRead": bool(pols), "protection": prot, "last": {"at": last["at"], "kind": last.get("kind", ""), "n": last.get("n", 1)} if last else None,
           "rpoMet": met, "dr": dr, "drRead": bool(w.pc_part(pc, "plans")), "ips": v.get("ips") or [], "owner": v.get("o", ""), "project": v.get("pj", ""), "net": vm_net(w, e, v)}
    if w.admin:
        out["host"] = v.get("host", "")
    return out


# ---------- Go to

def find(c: Ctx, q: str) -> dict:
    """Go to: places, components, VMs by name or address, VMs on a VLAN, databases of NDB, and groups by AppType, owner, project or system (2.5d)."""
    w = World(c)
    q = q.strip().lower()[:80]
    if not q:
        return {"hits": [], "more": 0}
    hits = []
    mine = w.mine_sites()
    for pid in [*w.regions(), *w.sites()] + ([p.id for p in w.places.values() if p.kind == "rack"] if w.admin else []):
        x = w.place(pid)
        if q in x["name"].lower() and (w.admin or w.up(pid, "site") in mine or (x["kind"] == "region" and any(w.up(s, "region") == pid for s in mine))):
            hits.append({"ref": f"p:{pid}", "level": x["kind"], "name": x["name"], "kind": x["kind"].capitalize(), "where": " › ".join(p["name"] for p in w.path(pid)[:-1])})
    for e in w.els.values():
        if w.el_mine(e) and (q in e.name.lower() or any(str(a).startswith(q) for a in e.ips or []) or any(q in str(f).lower() for f in e.fqdns or [])):
            sid = w.on_map(e)
            hits.append({"ref": f"c:{e.id}", "level": "focus", "name": e.name, "kind": e.kind, "where": w.place(sid)["name"] if sid else ""})
    vlan = q.removeprefix("vlan").strip()
    groups: dict[tuple, int] = {}
    for ref, (e, v) in w.vms.items():
        if not w.vm_mine(v):
            continue
        on_vlan = vlan.isdigit() and any(str(n.get("vlan")) == vlan for n in (v.get("nics") or v.get("subs") or []))
        if q in v["n"].lower() or any(a.startswith(q) for a in v.get("ips") or []) or on_vlan:
            hits.append({"ref": ref, "level": "focus", "name": v["n"], "kind": "VM", "where": f"on {e.name}" + (f", VLAN {vlan}" if on_vlan else "")})
        for cat in v.get("cats") or []:
            key, _, val = cat.partition(": ")
            if key == "AppType" and q in val.lower():
                groups[("AppType", val)] = groups.get(("AppType", val), 0) + 1
        for key, val in (("Owner", v.get("o", "")), ("Project", v.get("pj", "")), *(("System", t) for t in v.get("ost") or [])):  # 2.5d: "windows 2012"
            if val and q in val.lower():
                groups[(key, val)] = groups.get((key, val), 0) + 1
    # 2.5d: a database, by any of its names, finds its VM; 2.5e: its component, when there is one that this person sees
    made = {(src["ndb"], src["id"]): x for x in w.els.values() if (src := (x.meta or {}).get("src") or {}).get("ndb") and w.el_mine(x)}
    for x in w.dbs().find(q, w.vm_mine, w.admin):
        e = made.get(x.pop("of", None))
        if e is None:
            hits.append(x | {"level": "focus"})
        elif q not in e.name.lower():  # by its own name it is there already
            hits.append(x | {"level": "focus", "ref": f"c:{e.id}"})
    for (key, val), n in sorted(groups.items()):
        hits.append({"ref": f"g:{key}:{val}", "level": "group", "name": val, "kind": key, "where": f"{n} VM{'s' if n > 1 else ''}", "n": n})
    from .tables import SecSource
    if c.s.scalar(select(SecSource.id).where(SecSource.kind == "k8s").limit(1)) is not None:  # 2.4d: clusters and namespaces
        from . import k8sinv
        from .security import Lab
        hits += k8sinv.find(Lab(c), q)
    hits.sort(key=lambda x: (not x["name"].lower().startswith(q), x["level"] != "group", x["name"].lower()))
    return {"hits": hits[:FIND], "more": max(0, len(hits) - FIND)}


def group(c: Ctx, key: str, value: str) -> dict:
    """The VMs of one AppType, owner, project or system (from Go to), 200 at a time."""
    w = World(c)
    out = []
    for e, v in w.vms.values():
        if not w.vm_mine(v):
            continue
        if key == "AppType" and f"AppType: {value}" in (v.get("cats") or []) or key == "Owner" and v.get("o") == value or key == "Project" and v.get("pj") == value or \
                key == "System" and value in (v.get("ost") or []):
            out.append(w.vm_box(e, v))
    out.sort(key=lambda x: x["name"].lower())
    return {"key": key, "value": value, "boxes": out[:SIDE], "more": max(0, len(out) - SIDE)}


# ---------- Who can talk

def talk(c: Ctx, rid: str, by: str = "site") -> dict:
    """Who can talk, in a region: the flows of the last 24 hours between its sites (or environments), allowed and blocked.

    A user counts only the flows of their own VMs, and the sites where they have nothing are one zone, Other sites.
    """
    w = World(c)
    r = w.place(rid)
    if r is None or r["kind"] != "region":
        return {"missing": True}
    mine = w.mine_sites()
    sites = [s for s in w.sites() if w.up(s, "region") == rid]
    if not w.admin and not any(s in mine for s in sites):
        return {"missing": True}
    who = owners(w)

    def zone(a: str) -> tuple[str, bool]:
        o = who.get(a)
        if o is None:
            return "out", False
        e = o[1]
        own = w.vm_mine(o[2]) if o[0] == "v" else w.el_mine(e)
        if by == "env":
            env = next((x.split(": ", 1)[1] for x in (o[2].get("cats") or []) if x.startswith("Environment: ")), "") if o[0] == "v" else (e.env or "")
            return env or "none", own
        s = w.on_map(e)
        if s not in sites:
            return "out", own
        return (s if (w.admin or s in mine) else "other"), own
    cells: dict[tuple, dict] = {}
    try:
        rows = c.s.execute(text("SELECT src, dst, port, proto, action, SUM(n) AS n FROM flow_hour WHERE at >= now() - make_interval(hours => :h) "
                                "GROUP BY src, dst, port, proto, action ORDER BY n DESC LIMIT :lim"), {"h": HOURS, "lim": MAX_FLOWS})
        rows = list(rows)
    except Exception:  # noqa: BLE001
        c.s.rollback()
        rows = []
    for r in rows:
        (za, own_a), (zb, own_b) = zone(r.src), zone(r.dst)
        if not w.admin and not (own_a or own_b):
            continue
        if za == "out" and zb == "out":
            continue
        cell = cells.setdefault((za, zb), {"a": za, "b": zb, "allowed": 0, "blocked": 0, "ports": {}})
        n = int(r.n)
        cell["blocked" if r.action in BLOCKED else "allowed"] += n
        p = _port(r.proto, r.port)
        cell["ports"][p] = cell["ports"].get(p, 0) + n
    zones = []
    if by == "env":
        zones = [{"id": z, "name": z if z != "none" else "No environment"} for z in sorted({k for cell in cells for k in cell} - {"out"})]
    else:
        zones = [{"id": s, "name": w.place(s)["name"]} for s in sites if w.admin or s in mine]
        if any("other" in k for k in cells):
            zones.append({"id": "other", "name": "Other sites"})
    if any("out" in k for k in cells):
        zones.append({"id": "out", "name": "Outside the region"})
    out = []
    for cell in cells.values():
        cell["ports"] = [p for p, _ in sorted(cell["ports"].items(), key=lambda x: -x[1])[:4]]
        out.append(cell)
    declared = []
    if by == "site":
        seen = {z["id"] for z in zones}
        pairs: dict[tuple, int] = {}
        for a, b, _k in w.deps:
            if not (w.admin or w.el_mine(w.els[a]) or w.el_mine(w.els[b])):
                continue
            sa, sb = w.on_map(w.els[a]), w.on_map(w.els[b])
            if sa != sb and sa in seen and sb in seen:
                pairs[(sa, sb)] = pairs.get((sa, sb), 0) + 1
        declared = [{"a": a, "b": b, "n": n} for (a, b), n in pairs.items()]
    return {"region": w.place_box(rid) | {"path": w.path(rid)}, "by": by, "zones": zones, "cells": out, "declared": declared, "hours": HOURS, "admin": w.admin}


# ---------- checks for the admin pages

def subnet_of(s, ip: str) -> Subnet | None:
    """The subnet of Network that holds an address: the narrowest, when one lies inside another (2.4d: a /26 for the LoadBalancers in a /24)."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return None
    hits = [(n, x) for x in s.scalars(select(Subnet)) for n in [ipaddress.ip_network(x.cidr, strict=False)] if a.version == n.version and a in n]
    return max(hits, key=lambda h: h[0].prefixlen)[1] if hits else None
