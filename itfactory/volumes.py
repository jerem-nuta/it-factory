"""2.5d: the volume groups of a cluster, and who uses each one (Jerem, 18 December 21:29: "which one is used by which vms ?").

The reading of Prism Central (prism._vgs) keeps them in a setting of their own for each cluster (prism.vgs_key): the disks and the size
of each, and the iSCSI clients connected to it. Who uses one is found here, from every reading:

- a VM that has it as a disk (the reading of the VMs);
- an iSCSI client: the VM that has its address, else the VM its name (IQN) ends with, else its name as it is;
- Kubernetes: the persistent volume that names it (its CSI handle holds the uuid of the volume group), or that has its name (pvc-...),
  with its volume claim, when that cluster is read in Security;
- NDB: one named ERA_<VM>_<number> is the storage of that DB server; NDB makes it and deletes it.

One that nothing uses is "free": Clean up offers its delete (itopsclean). Where IT Factory cannot know, it says so and offers nothing:
a volume of Kubernetes whose cluster is not read here, or a Prism Central that did not give its iSCSI clients.
Who sees what is the cut of the Storage page: admins everything, anyone else the volume groups of their own VMs.
"""

import re

from sqlalchemy import select

from . import k8sinv, prism
from .companymap import World
from .core import Ctx, Stop, get_setting
from .tables import Element, SecSource

ERA = re.compile(r"^ERA_(.+)_[0-9a-f]{6,}$", re.I)
PVC = re.compile("^pvc-" + prism.UUID.pattern, re.I)


class Volumes:
    """Who uses each volume group. vms: (reference, cluster, the VM as its reading keeps it)."""

    def __init__(self, s, vms):
        self.s = s
        self.disk, self.ip, self.name, self.pv, self._kept = {}, {}, {}, {}, {}
        for ref, e, v in vms:
            for d in v.get("d") or []:
                if len(d) > 3 and d[3]:  # by its uuid; a reading from before 2.5d has its name only
                    self.disk.setdefault(d[4] if len(d) > 4 else (e.id, d[3]), {})[ref] = (e, v)
            for a in v.get("ips") or []:
                self.ip.setdefault(str(a), (ref, e, v))
            self.name.setdefault(v["n"].lower(), []).append((ref, e, v))
        for src in s.scalars(select(SecSource).where(SecSource.kind == "k8s")):
            for p in (get_setting(s, k8sinv.key(src.id), {}) or {}).get("vols") or []:
                for k in (p.get("vg"), p["n"]):
                    if k:
                        self.pv.setdefault(k.lower(), (src.name, p))

    def kept(self, e: Element) -> dict:
        """The volume groups of a cluster, as its reading keeps them."""
        if e.id not in self._kept:
            self._kept[e.id] = get_setting(self.s, prism.vgs_key(e), {}) or {}
        return self._kept[e.id]

    def _client(self, c: dict) -> tuple | None:
        """The VM an iSCSI client is: (reference, cluster, VM)."""
        if c.get("ip") in self.ip:
            return self.ip[c["ip"]]
        for said in (c.get("ip") or "", (c.get("n") or "").rsplit(":", 1)[-1]):  # iqn.1991-05.com.microsoft:sql-01.lab.local
            for n in dict.fromkeys((said.lower(), said.lower().split(".")[0])):
                same = self.name.get(n) or []
                if len(same) == 1:
                    return same[0]
        return None

    def look(self, e: Element, g: dict) -> dict:
        """One volume group: {"by": who is connected to it, "claim": its volume in Kubernetes, "state", "why"}.

        state: used, k8s (its volume is still in Kubernetes), ndb, own (Nutanix keeps it for itself), kept (copied by a protection domain),
        ask (IT Factory cannot know), free (nothing uses it).
        """
        by = [{"k": "vm", "ref": ref, "n": v["n"], "cl": x.id, "on": x.name, "how": "disk", "v": v}
              for ref, (x, v) in {**self.disk.get(g["id"], {}), **self.disk.get((e.id, g["name"]), {})}.items()]
        for c in g.get("cl") or []:
            hit = self._client(c)
            if hit is None:
                by.append({"k": "iscsi", "n": c.get("n") or c.get("ip") or "an iSCSI client", "how": "iSCSI"})
            elif hit[0] not in {x.get("ref") for x in by}:
                by.append({"k": "vm", "ref": hit[0], "n": hit[2]["n"], "cl": hit[1].id, "on": hit[1].name, "how": "iSCSI", "v": hit[2]})
        by.sort(key=lambda x: (x["k"] != "vm", x["n"].lower()))
        src, pv = self.pv.get(g["id"].lower()) or self.pv.get(g["name"].lower()) or ("", None)
        claim = {"ns": pv.get("ns", ""), "name": pv.get("c", ""), "on": src, "st": pv.get("st", "")} if pv else None
        pd = next((d["name"] for d in ((e.meta or {}).get("prot") or {}).get("pds") or [] if {g["id"], g["name"]} & set(d.get("vgs") or [])), "")
        state, why = self._state(e, g, by, claim, pd)
        return {"by": by, "claim": claim, "state": state, "why": why}

    def _state(self, e: Element, g: dict, by: list, claim: dict | None, pd: str) -> tuple[str, str]:
        if by:
            return "used", ""
        if g.get("hid") or g.get("use"):
            return "own", "Nutanix keeps it for itself"
        if claim:
            return "k8s", f"Nothing is connected to it now, but its volume is still in {claim['on']}"
        if ERA.match(g["name"]):
            return "ndb", "NDB made it, and deletes it itself"
        if pd:
            return "kept", f"The protection domain {pd} copies it"
        if PVC.match(g["name"]):
            return "ask", "A volume of Kubernetes: no cluster read in Security has it"
        if g.get("at"):
            return "ask", "Prism Central says that something is attached to it, and not what"
        kept, vms = self.kept(e), get_setting(self.s, prism.vms_key(e), {}) or {}
        if not kept.get("iscsi"):
            return "ask", "Prism Central did not give its iSCSI clients"
        if not vms.get("at") or vms.get("part"):
            return "ask", "Not every VM of this cluster was read"
        return "free", "No VM and no iSCSI client uses it"


def of(w: World) -> Volumes:
    """Who uses what, for the VMs this person sees in one form or another (names are cut in table)."""
    return Volumes(w.c.s, [(ref, e, v) for ref, (e, v) in w.vms.items()])


def table(c: Ctx, cluster: str) -> dict:
    """GET /api/clusters/{cluster}/vgs. Admins: every volume group. Anyone else: those of their own VMs, the other users without their name."""
    w = World(c)
    e = w.els.get(cluster)
    if e is None or e.kind not in prism.NX_KINDS:
        raise Stop(404, "This cluster does not exist.")
    every = of(w)
    kept, rows = every.kept(e), []
    for g in kept.get("rows") or []:
        x = every.look(e, g)
        if not w.admin and not any(b["k"] == "vm" and w.vm_mine(b["v"]) for b in x["by"]):
            continue
        by = []
        for b in x["by"]:
            v = b.pop("v", None)
            if v is not None and not w.vm_mine(v):
                by.append({"k": "locked", "n": w.vm_team(v) or "another team", "how": b["how"]})
                continue
            if v is not None:
                b |= {"id": v.get("id") or v["n"], "p": v.get("p", ""), "dbs": [d["name"] for d in w.dbs().databases(b["ref"])][:20] if w.admin else []}
            by.append(b)
        rows.append({k: g.get(k) for k in ("id", "name", "size", "disks", "share")} | {"descr": g.get("descr", "") if w.admin else "", "by": by,
                    "claim": x["claim"] if w.admin else None, "state": x["state"], "why": x["why"]})
    return {"at": kept.get("at", ""), "pc": kept.get("pc", ""), "pcId": (e.meta or {}).get("pc", ""), "part": bool(kept.get("part")), "admin": w.admin, "n": len(kept.get("rows") or []), "rows": rows,
            "free": sum(1 for r in rows if r["state"] == "free")}
