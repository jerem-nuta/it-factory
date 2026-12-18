"""What a reading adds by itself (2.5a).

Jerem, 18 December 13:39: "In 2.5, when we add a vcenter or prism central can you add all the elements that you will get from the scan
automaticaly ?" A Prism or a vCenter with "Add what the readings find" (meta prism.add, meta vc.add) adds at each reading, by hand or
at the automatic scan, what IT Factory has not:

    Prism     its clusters with their nodes and CVMs, the switches LLDP gives (prism_import.py); its VLAN subnets in Network
              (routes/inventory.py); its external networks and its VPCs with their overlay subnets and floating IPs (routes/vpcs.py)
    vCenter   its clusters with their ESXi hosts, its hosts alone, the switches CDP or LLDP gives (vcenter.look); its port groups in
              Network: a subnet when its range is known (VMkernel adapters, VMware Tools), else the name of its VLAN
    NSX       (2.5e, nsx.py) its Tier-1 gateways with their segments, as VPCs; the networks of its Tier-0 to the outside, as external
              networks; its segments on a VLAN, as a name of that VLAN in Network

The VMs, the storage containers, the policies and the plans need nothing: each page shows them from the last reading.

Only what is new is added, through the code of the pages that add it by hand; nothing is changed, nothing is removed. A detail that clashes
(an address or a name another component has, a switch port given twice) never keeps a cluster out (2.5c): it is left out and said, "To
check"; an address inside a pool is no clash, it is kept and said, "Good to know". What an admin deletes here stays deleted: the setting
adds:<component> keeps what each source offered once, and it is not added again. What cannot be added is said with its reason, once in
Activity, and tried again at the next reading.

A Prism set before 2.5a to add its new clusters at each automatic scan keeps adding those only, until its form is saved again (meta
prism.nets): a subnet added to Network is seen by every user.
"""

import copy
import logging

from sqlalchemy import select

from . import prism, prism_import, vcenter
from .core import Stop, get_setting, put_setting
from .tables import Element, Subnet, VpcExternal, new_id, now

log = logging.getLogger("itfactory")


def key(e: Element | str) -> str:
    """Where what a source offered once is kept: {"cl", "hosts", "nets", "vpcs": ids, "said": the last refusals}."""
    return f"adds:{e if isinstance(e, str) else e.id}"


def words(n: int, one: str, many: str = "") -> str:
    """1 node, 2 nodes."""
    return f"{n} {one if n == 1 else many or one + 's'}"


class Adding:
    """One reading of one source: what it adds, what it cannot add."""

    def __init__(self, s, e: Element, who: str, ip: str = ""):
        self.s, self.e, self.c = s, e, prism_import.Auto(s, who, ip)
        self.kept = get_setting(s, key(e), {})
        self.said: list[str] = []
        self.check: list[str] = []  # 2.5c: added, with a detail to look at (prism_import.fit)
        self.know: list[str] = []
        self.bad: list[str] = []

    def part(self, what: str, f, *a) -> None:
        """One part, apart from the others: an error nobody expected undoes this part only and is said. The reading itself is never lost."""
        before = copy.deepcopy(self.kept), list(self.said), list(self.check), list(self.know), list(self.bad)
        sp = self.s.begin_nested()
        try:
            f(*a)
            self.s.flush()
        except Exception:  # noqa: BLE001  the versions, the VMs and the rules of this reading are worth more than one odd line of a source
            log.exception("%s of %s: not added", what, self.e.name)
            sp.rollback()
            self.kept, self.said, self.check, self.know, self.bad = before
            self.bad.append(f"{what}: an error that IT Factory did not expect. Send the lines of Maintenance, Logs at this time.")
        else:
            sp.commit()

    def once(self, part: str) -> set[str]:
        """What this source offered already."""
        return set(self.kept.get(part) or [])

    def keep(self, part: str, ids) -> None:
        """Remember what is there now: if an admin deletes it, it is not added again."""
        self.kept[part] = sorted(self.once(part) | {i for i in ids if i})[-20000:]

    def end(self) -> list[str]:
        """Say what could not be added, once in Activity until it changes, and give the lines for the page."""
        if self.bad and self.bad != self.kept.get("said"):
            self.c.audit("Not added by the reading", self.e.name, "; ".join(self.bad)[:3000])
        self.kept["said"] = self.bad
        for action, rows in (("Added by the reading, to check", self.check), ("Added by the reading, good to know", self.know)):
            if rows:
                self.c.audit(action, self.e.name, " ".join(rows)[:3000])
        put_setting(self.s, key(self.e), self.kept)
        some = lambda word, rows: [f"{word}: {x}" for x in rows[:6]] + ([f"{word}: {len(rows) - 6} more, in Activity"] if len(rows) > 6 else [])  # noqa: E731
        return [f"Added: {x}" for x in self.said] + some("To check", self.check) + some("Good to know", self.know) + some("Not added", self.bad)

    def notes(self, done: list[dict]) -> None:
        """What the clusters just added bring to say."""
        self.check += [x for r in done for x in r["clash"]]
        self.know += [x for r in done for x in r["know"]]

    # ---------- Prism
    def prism_clusters(self, got: dict) -> None:
        """The clusters, nodes and CVMs it has and Components has not. Before its versions and VMs are kept, so that they are kept for these too."""
        s, e = self.s, self.e
        every = list(s.scalars(select(Element)))
        seen, pick = self.once("cl"), set()
        for x in got["clusters"]:
            k = x["id"] or x["name"]
            there = e if got["kind"] == "pe" else prism_import._match(every, x["name"], x["ip"], x["id"])
            if not x["pc"] and (there is not None or k not in seen):
                pick.add(k)
        parts = [x for x in every if x.part]
        mine = lambda h: h["id"] not in self.once("hosts") or prism_import.has(parts, h)  # noqa: E731  a host offered once and not there any more was deleted here
        before = {x.id for x in every}
        res = [r for r in prism_import.run(self.c, e, got | {"hosts": [h for h in got["hosts"] if mine(h)]}, pick=pick, only_new=True) if r["key"] in pick]
        done = [r for r in res if r["done"]]
        self.notes(done)
        self.bad += [f"{r['name']}: {r['problem']}" for r in res if r["problem"]]
        fine = {r["key"] for r in res if not r["problem"]}
        self.keep("cl", fine)
        self.keep("hosts", [h["id"] for h in got["hosts"] if h["cluster"] in fine])
        if done:
            self.c.audit("Clusters added from Prism", e.name, " | ".join(f"{r['as'] or r['name']}: " + "; ".join(r["changes"]) for r in done)[:3000])
        self._made(before)

    def prism_nets(self) -> None:
        """Its subnets, external networks and VPCs that IT Factory has not. After its reading is kept: they are compared from there."""
        from .routes import inventory

        rows = [r for r in inventory.rows(self.s) if r["key"].startswith(self.e.id + "|")]
        self._nets(rows, "Subnets added from Prism")
        self._vpcs()

    def nsx_nets(self) -> None:
        """2.5e: the Tier-1 gateways, the segments and the external networks of an NSX Manager. After its reading is kept, as for Prism."""
        from . import nsx

        self._nets(nsx.vlans(self.e, get_setting(self.s, nsx.key(self.e), {})), "VLAN names added from NSX")
        self._vpcs("NSX")

    def _vpcs(self, src: str = "Prism") -> None:
        from .routes import vpcs

        s, seen = self.s, self.once("vpcs")
        here = list(s.scalars(select(VpcExternal)))
        have, same = {x.name.lower() for x in here}, {(x.cidr, x.nat) for x in here}  # 2.5e: the same network under another name is that one
        kept = get_setting(s, prism.nets_key(self.e), {}).get("nets") or []
        for n in kept:
            k = f"ext|{n['name']}"
            if not n.get("ext") or not n.get("cidr") or k in seen or n["name"].lower() in have or (n["cidr"], n.get("nat") is not False) in same:
                continue
            try:
                x = vpcs._external(self.c, vpcs.ExternalIn(name=n["name"], cidr=n["cidr"], vlan=n.get("vlan") or "", nat=n.get("nat") is not False), "")
            except (Stop, ValueError) as err:  # ValueError: a name or a range the form does not take
                self.bad.append(f"external network {n['name']}: {err.message if isinstance(err, Stop) else 'its name or its range cannot be kept here.'}")
                continue
            s.add(VpcExternal(id=new_id(), changed=now(), **x))
            s.flush()
            have.add(n["name"].lower())
            self.said.append(f"external network {x['name']} ({x['cidr']})")
            self.c.audit("External network added", x["name"], f"{x['cidr']}, VLAN {x['vlan'] or 'none'}, {'NAT' if x['nat'] else 'No-NAT, BGP'}, from {self.e.name}")
        rows = [r for r in vpcs.prism_rows(s)["rows"] if r["pc"] == self.e.name]
        todo = [r for r in rows if r["key"] not in seen and not r["bad"]]
        self.bad += [f"{r['name']} {r['cidr']} in {r['vpc']}: {r['bad']}" for r in rows if r["bad"] and r["key"] not in seen]
        added, refused = vpcs.add_rows(s, todo, apart=True) if todo else ([], [])
        self.bad += refused
        # their floating IPs, once the VPCs are here: the new ones only, one that goes somewhere else now is shown in From Prism
        fips, no = vpcs.add_fips(s, [f for f in vpcs.prism_rows(s)["fips"] if f["pc"] == self.e.name and f["key"] not in seen and not f["old"]])
        self.bad += no
        now_ = vpcs.prism_rows(s)
        left = {r["key"] for r in now_["rows"]} | {f["key"] for f in now_["fips"] if not f["old"]}
        read = get_setting(s, prism.vpcs_key(self.e), {}).get("vpcs") or []
        offered = [f"{v['name']}|{x['cidr']}" for v in read for x in v.get("subnets") or []] + [f"fip|{v['name']}|{f['ext']}|{f['int']}" for v in read for f in v.get("fips") or []]
        self.keep("vpcs", [k for k in offered if k not in left] + [f"ext|{n['name']}" for n in kept if n.get("ext") and n["name"].lower() in have])
        if added:
            self.said.append(words(len(added), "overlay subnet") + " in VPCs and overlay")
            self.c.audit(f"Overlay subnets added from {src}", self.e.name, ", ".join(added)[:3000])
        if fips:
            self.said.append(words(len(fips), "floating IP") + " in VPCs and overlay")
            self.c.audit("Floating IPs added from Prism", self.e.name, ", ".join(fips)[:3000])

    # ---------- vCenter
    def vcenter_clusters(self) -> None:
        """The clusters and the ESXi hosts of the last reading that Components has not."""
        s, e = self.s, self.e
        inv = get_setting(s, vcenter.inv_key(e), {}) or {}
        before = {x.id for x in s.scalars(select(Element))}
        pick = {x["id"] for x in inv.get("clusters") or [] if x["id"] not in self.once("cl") or vcenter._target(s, e, x) is not None}
        res = [r for r in vcenter.look(self.c, e, pick, self.once("hosts")) if r["key"] in pick]
        self.bad += [f"{r['name']}: {r['problem']}" for r in res if r["problem"] and r["problem"] != "No host in this cluster."]
        fine = {r["key"] for r in res if not r["problem"] and r["state"] != "nutanix"}
        self.keep("cl", fine)
        done = [r for r in res if r["done"]]
        self.notes(done)
        if done:
            self.c.audit("Clusters added from vCenter", e.name, "; ".join(f"{r['as']}: " + ("; ".join(r["changes"]) or f"{words(len(r['hosts']), 'host')}, {r['storage'] or 'storage not read'}")
                                                                          for r in done)[:3000])
        alone = [h for h in inv.get("hosts") or [] if not h["cluster"] and h["id"] not in self.once("hosts")]
        self._alone(alone)
        self.keep("hosts", [h["id"] for h in inv.get("hosts") or [] if not h["cluster"] or h["cluster"] in fine])
        self._made(before)

    def _alone(self, hosts: list[dict]) -> None:
        """The ESXi hosts that are in no cluster: a component each."""
        s, e = self.s, self.e
        sw = prism_import.Switches(s, "Found by CDP or LLDP in vCenter")
        names, ips = {x.name.lower() for x in sw.all}, {a for x in sw.all for a in x.ips or []}
        for h in hosts:
            m = vcenter._node(h, "", [])
            if not m["name"] or m["name"].lower() in names or any(x["ip"] in ips for x in m["ips"]):
                continue
            s.add(Element(id=new_id(), name=m["name"].lower(), kind=m["kind"], descr=f"Read from {e.name}", env=e.env or "", fqdns=[h["name"].lower()] if "." in h["name"] else [],
                          ips=[x["ip"] for x in m["ips"]], roles={x["ip"]: x["role"] for x in m["ips"]}, part=None, groups=[], ranges=[], nets=[], meta={"vc": e.id},
                          net=vcenter._host_net(h, sw), access=m["access"]))
            self.c.audit("Component added", m["name"].lower(), f"{m['kind']}, read from {e.name}")
        s.flush()

    def vcenter_nets(self) -> None:
        """The port groups of the last reading: a subnet where its range is known, else the name of its VLAN."""
        s, e = self.s, self.e
        inv = get_setting(s, vcenter.inv_key(e), {}) or {}
        every = list(s.scalars(select(Element)))
        at = {h["name"]: h["cluster"] for h in inv.get("hosts") or []}
        cls = {x["id"]: x for x in inv.get("clusters") or []}
        rows = []
        for g in inv.get("pgs") or []:
            vlan = g.get("vlan") if isinstance(g.get("vlan"), int) and 1 <= g["vlan"] <= 4094 else g.get("pvlan")
            if g.get("trunk") or "svm-iscsi" in g["name"].lower() or not (vlan or g.get("cidr")):  # a trunk is no subnet; svm-iscsi is inside a Nutanix host
                continue
            for cid in sorted({at.get(h, "") for h in g.get("hosts") or []}):
                x = cls.get(cid)
                cl = (vcenter._target(s, e, x) or next((c for c in every if c.kind in prism.NX_KINDS and c.name.lower() == x["name"].lower()), None)) if x else None
                rows.append({"key": f"{e.id}|{g['sw']}|{g['name']}|{cid}", "pc": e.name, "src": "vCenter", "name": g["name"], "vlan": str(vlan or ""), "cidr": g.get("cidr") or "",
                             "gw": g.get("gw") or "", "pool": [], "clname": cl.name if cl else (x["name"] if x else ""), "cl": cl.id if cl else "", "at": inv.get("at", "")})
        self._nets(rows, "Subnets added from vCenter")

    # ---------- both
    def _nets(self, rows: list[dict], label: str) -> None:
        """The lines not offered yet, added in Network; the subnets that clash are said."""
        from .routes import inventory

        s, seen = self.s, self.once("nets")
        mark = lambda r: f"{r['key']}|{r['name']}"  # noqa: E731  a subnet renamed there brings its new name
        todo = [r for r in rows if mark(r) not in seen]
        done = inventory.add_rows(s, self.c.me, todo)
        subnets, vlans = list(s.scalars(select(Subnet))), get_setting(s, "vlans", {"list": []}).get("list") or []
        then = {mark(r): inventory._what(r, subnets, vlans) for r in rows}
        self.keep("nets", [k for k, w in then.items() if w["state"] == "same"])
        self.bad += [f"subnet {r['name']}{' on ' + r['clname'] if r['clname'] else ''}: {then[mark(r)]['said']}" for r in todo if then[mark(r)]["state"] == "clash" and r["cidr"]]
        if done:
            n = {k: sum(1 for x, _ in done if x == k) for k in ("new", "alias", "vlan")}
            said = [words(n["new"], "subnet")] if n["new"] else []
            said += [words(n["alias"], "other name for a subnet", "other names for subnets") + " already there"] if n["alias"] else []
            said += [words(n["vlan"], "VLAN name")] if n["vlan"] else []
            if said:
                self.said.append(", ".join(said) + ", in Network")
            self.c.audit(label, self.e.name, "; ".join(x for _k, x in done)[:3000])

    def _made(self, before: set[str]) -> None:
        """Say the components that were not there before: each cluster with its parts, then the hosts alone and the switches."""
        new = [x for x in self.s.scalars(select(Element)) if x.id not in before]
        ids = {x.id for x in new}
        for x in sorted((x for x in new if not x.part), key=lambda x: (x.kind == "Switch", x.name)):
            if x.kind == "Switch":
                continue
            parts = [y for y in new if y.part == x.id]
            cvms = sum(1 for y in parts if y.kind == "CVM")
            kind = "ESXi host" if x.kind == "VMware cluster" else "node"
            self.said.append(f"{x.name}, {x.kind}" + (f" with {words(len(parts) - cvms, kind)}" if parts else "") + (f" and {words(cvms, 'CVM')}" if cvms else ""))
        late: dict[str, list[str]] = {}
        for y in new:
            if y.part and y.part not in ids:
                late.setdefault(y.part, []).append(y.name)
        for part, names in late.items():
            self.said.append(f"{', '.join(sorted(names)[:8])} in {self.s.get(Element, part).name}")
        sw = sorted(x.name for x in new if x.kind == "Switch")
        if sw:
            self.said.append(f"{words(len(sw), 'switch', 'switches')} the hosts are plugged into: {', '.join(sw[:8])}")
