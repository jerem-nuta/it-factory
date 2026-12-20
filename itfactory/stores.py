"""2.3c: the Storage page and the Backup and replication page.

Jerem, 17 December 08:12: "storage view, replication and so on"; his answers: "A storage page, Storage on the map"; "Copies
between sites on the map, A replication page, backup and replication page".

Storage: every cluster's containers and volume groups (2.5d: the datastores of a vCenter too), how full, which VMs are on each, the
storage components (arrays, object storage, backup), with a warning from 85 % and an alert from 95 %. Backup and replication: every protection policy and protection
domain, where its copies go (cluster and site), how often, the newest copy of each VM it covers and whether the RPO is met; the
local recovery points (the backups) of each VM; the VMs nothing protects.

Both come from the readings of the Prism Centrals (2.1, 2.2, and the recovery points of 2.3c), cut for each person as the map
is (companymap.World): admins see everything; anyone else the containers, policies and copies of their own VMs, and no capacity.
"""

from . import vcenter
from .companymap import CLUSTERS, World, _ago, dur, pct, tier
from .core import Ctx, Stop, get_setting

WARN, ALERT = 85, 95
TYPES = {"VSAN": "vSAN", "NFS": "NFS", "NFS41": "NFS 4.1", "VMFS": "VMFS", "VVOL": "vVols"}  # 2.5d: the datastores of a vCenter


def _level(p) -> str:
    return "" if p is None else "bad" if p >= ALERT else "warn" if p >= WARN else "ok"


def _boxes(w: World, e) -> list[dict]:
    """What a cluster stores its VMs in: the containers Prism read, or (2.5d) the datastores its vCenter read."""
    boxes = [x for x in ((e.meta or {}).get("sto") or {}).get("containers") or [] if not x.get("internal")]
    src = (e.meta or {}).get("vcsrc") or {}
    if not boxes and e.kind == "VMware cluster" and src.get("vc"):
        inv = get_setting(w.c.s, vcenter.inv_key(src["vc"]), {}) or {}
        for d in next((x.get("ds") or [] for x in inv.get("clusters") or [] if x["id"] == src.get("id")), []):
            boxes.append({"name": d["name"], "max": d.get("cap"), "used": max(0, (d.get("cap") or 0) - (d.get("free") or 0)), "type": TYPES.get(str(d.get("type", "")).upper(), str(d.get("type", ""))),
                          "shared": bool(d.get("shared")), "nas": d.get("nas", "")})
    return boxes


def _on(vms: list[dict]) -> dict[str, list[dict]]:
    """Each container or datastore, with the disks these VMs have in it."""
    on: dict[str, list] = {}
    for v in vms:
        for d in v.get("d") or []:
            if len(d) > 2 and d[2]:
                on.setdefault(d[2], []).append({"vm": v["n"], "disk": d[0], "size": d[1], "id": v.get("id") or v["n"], "p": v.get("p", ""), "os": (v.get("ost") or [""])[-1]})
    return on


def storage(c: Ctx) -> dict:
    """GET /api/storage. 2.5d (Jerem, 18 December 19:36): each cluster says what manages it, for the page to put it under its Prism Central."""
    w = World(c)
    clusters, rows = [], []
    for e in sorted((x for x in w.els.values() if x.kind in CLUSTERS), key=lambda x: x.name.lower()):
        mine = w.mine_on(e.id)
        if not w.admin and not mine:
            continue
        site = w.site_of(e)
        sname = (w.place(site) or {}).get("name", "") if site else ""
        over = [m for m in w.managers(e) if m.kind != "Nutanix Central" and (w.admin or w.el_mine(m))]
        pc = over[0].name if over else ""
        sto, cap = (e.meta or {}).get("sto") or {}, (e.meta or {}).get("cap") or {}
        on, boxes = _on(mine), _boxes(w, e)
        for x in boxes:
            if not w.admin and x["name"] not in on:
                continue
            p = pct(x.get("used"), x.get("max"))
            disks = on.get(x["name"], [])
            row = {"cl": e.id, "cluster": e.name, "site": sname, "pc": pc, "name": x["name"], "vms": len({d["vm"] for d in disks}), "type": x.get("type", ""),
                   "disks": disks[:200] if not w.admin else [], "mine": sum(d["size"] or 0 for d in disks)}
            if w.admin:
                row |= {"max": x.get("max"), "used": x.get("used"), "pct": p, "level": _level(p), "rf": x.get("rf"), "comp": x.get("comp"), "dedup": x.get("dedup"), "ec": x.get("ec"),
                        "shared": x.get("shared"), "nas": x.get("nas", "")}
            rows.append(row)
        if w.admin and (boxes or cap.get("sto") or e.kind != "Kubernetes"):
            total, used = cap.get("sto"), cap.get("stoUsed")
            if total is None and e.kind == "VMware cluster" and boxes:  # 2.5d: what its datastores hold
                total, used = sum(x.get("max") or 0 for x in boxes), sum(x.get("used") or 0 for x in boxes)
            p = pct(used, total)
            clusters.append({"id": e.id, "name": e.name, "kind": e.kind, "site": sname, "pc": pc, "over": [{"name": m.name, "kind": m.kind} for m in over], "sto": total, "used": used,
                             "free": cap.get("stoFree"), "logical": cap.get("logical"), "pct": p, "level": _level(p), "vgn": sto.get("vgn", 0),
                             "vms": int(cap.get("vms") or 0) or len(mine), "at": sto.get("at", "")})
    arrays = []
    if w.admin:
        for e in sorted(w.els.values(), key=lambda x: x.name.lower()):
            if tier(e) == "storage" and e.kind not in CLUSTERS:
                site = w.site_of(e)
                arrays.append({"ref": f"c:{e.id}", "name": e.name, "kind": e.kind, "site": (w.place(site) or {}).get("name", "") if site else "", "env": e.env or "",
                               "ips": e.ips or [], "team": w.el_team(e)})
    rows.sort(key=lambda r: (not r["pc"], r["pc"].lower(), r["cluster"].lower(), r["name"].lower()))
    return {"admin": w.admin, "containers": rows, "clusters": clusters, "arrays": arrays, "warn": WARN, "alert": ALERT}


def stored(c: Ctx, cluster: str, name: str) -> dict:
    """2.5d (Jerem, 18 December 19:37): the VMs that have a disk in one container or datastore: GET /api/storage/vms. Anyone, for their own VMs."""
    w = World(c)
    e = w.els.get(cluster)
    mine = w.mine_on(cluster)
    if e is None or e.kind not in CLUSTERS or (not w.admin and not mine):
        raise Stop(404, "This cluster does not exist.")
    disks = _on(mine).get(name, [])
    if not disks and not (w.admin and any(x["name"] == name for x in _boxes(w, e))):
        raise Stop(404, "This container is not in the last reading.")
    rows: dict[str, dict] = {}
    for d in disks:
        r = rows.setdefault(d["id"], {"ref": f"v:{e.id}:{d['id']}", "n": d["vm"], "p": d["p"], "os": d["os"], "disks": [], "size": 0})
        r["disks"].append({"disk": d["disk"], "size": d["size"]})
        r["size"] += d["size"] or 0
    return {"cluster": e.name, "name": name, "vms": sorted(rows.values(), key=lambda r: r["n"].lower()), "at": w.vms_at.get(e.id, "")}


def backups(c: Ctx) -> dict:
    """GET /api/backups."""
    w = World(c)
    names = {e.name: e for e in w.els.values() if e.kind in CLUSTERS}

    def site_name(cl_name: str) -> str:
        e = names.get(cl_name)
        s = w.site_of(e) if e is not None else ""
        return (w.place(s) or {}).get("name", "") if s else ""
    pols: dict[str, dict] = {}
    pds, vms, bare = [], [], []
    for e in sorted((x for x in w.els.values() if x.kind in CLUSTERS), key=lambda x: x.name.lower()):
        pr = (e.meta or {}).get("prot") or {}
        pc = w.pc_of(e)
        part = w.pc_part(pc, "rp")
        rps, read = part.get("rps") or {}, part.get("at") or ""
        mine = w.mine_on(e.id)
        for p in pr.get("pps") or []:
            covered = [v for v in mine if set(p.get("cats") or []) & set(v.get("cats") or [])]
            if not covered and not w.admin:
                continue
            to = w.goes_to(p)
            x = pols.setdefault(p["name"], {"name": p["name"], "cats": p.get("cats") or [], "rpo": dur(p.get("rpo")), "rpoSec": p.get("rpo"), "from": [], "to": to,
                                            "toSites": sorted({site_name(t) for t in to} - {""}), "vms": 0, "met": 0, "missed": 0, "unknown": 0, "last": "", "read": {}})
            if e.name not in x["from"]:
                x["from"].append(e.name)
            if pc is not None and read:
                x["read"][pc.id if w.admin else pc.name] = {"pc": pc.name, "at": read}
            for v in covered:
                last = rps.get(v.get("id") or "")
                age = _ago(last["at"], read) if last else None
                x["vms"] += 1
                if age is None or not p.get("rpo"):
                    x["unknown"] += 1
                elif age <= p["rpo"] * 1.5:
                    x["met"] += 1
                else:
                    x["missed"] += 1
                if last and last["at"] > x["last"]:
                    x["last"] = last["at"]
        for d in pr.get("pds") or []:
            covered = [v for v in mine if v["n"] in d.get("vms", [])]
            if not covered and not w.admin:
                continue
            pds.append({"name": d["name"], "cluster": e.name, "on": d.get("on", True), "every": d.get("every", ""), "to": d.get("to") or [],
                        "vms": len(covered) if not w.admin else len(d.get("vms") or [])})
        by_cat, by_name = [(p["name"], set(p.get("cats") or [])) for p in pr.get("pps") or []], [(d["name"], set(d.get("vms") or [])) for d in pr.get("pds") or []]
        for v in mine:
            last = rps.get(v.get("id") or "")
            pol = [n for n, k in by_cat if not k.isdisjoint(v.get("cats") or [])]
            dom = [n for n, names_ in by_name if v["n"] in names_]
            if not pol and not dom and not last:  # 2.6a: most VMs of a lab: nothing to work out
                bare.append({"ref": f"v:{e.id}:{v.get('id') or v['n']}", "n": v["n"], "on": e.name, "policies": [], "domains": [], "last": "", "kind": "", "points": 0, "rpo": "", "rpoSec": 0,
                             "age": None, "read": read, "met": None, "where": []})
                continue
            rpo = min((p.get("rpo") for p in pr.get("pps") or [] if p["name"] in pol and p.get("rpo")), default=None)
            age = _ago(last["at"], read) if last else None
            row = {"ref": f"v:{e.id}:{v.get('id') or v['n']}", "n": v["n"], "on": e.name, "policies": pol, "domains": dom, "last": last["at"] if last else "", "kind": (last or {}).get("kind", ""),
                   "points": (last or {}).get("n", 0), "rpo": dur(rpo), "rpoSec": rpo or 0, "age": None if age is None else int(age), "read": read,
                   "met": None if age is None or not rpo else age <= rpo * 1.5, "where": [names_of(w, x) for x in (last or {}).get("where") or []]}
            (vms if pol or dom else bare).append(row)
    out = sorted(pols.values(), key=lambda x: x["name"])
    for x in out:
        x["state"] = "missed" if x["missed"] else "met" if x["met"] else "unknown" if x["vms"] else "none"
        x["to"] = [n for n in x["to"] if n not in x["from"]] or x["to"]  # a policy that copies both ways names its own cluster too
        x["toSites"] = sorted({site_name(n) for n in x["to"]} - {""})
        x["read"] = [{"id": k if w.admin else "", **v} for k, v in x["read"].items()]
    return {"admin": w.admin, "policies": out, "domains": pds, "vms": sorted(vms, key=lambda r: (r["met"] is not False, r["n"])), "bare": sorted(bare, key=lambda r: r["n"]),
            "read": any(w.pc_part(pc, "rp") for pc in [x for x in w.els.values() if x.kind == "Prism Central"])}


def names_of(w: World, ext: str) -> str:
    """The name of a cluster from its uuid in Prism, or the uuid when it is not known."""
    e = next((x for x in w.els.values() if (x.meta or {}).get("ext") == ext), None)
    return e.name if e is not None else ext[:8]
