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


def _store(d: dict, vc: str, also: tuple | list = ()) -> dict:
    """A datastore, as its vCenter sees it. One that it cannot reach has no size: the last one it knew would mislead (2.7c)."""
    ok = d.get("ok", True)
    return {"name": d["name"], "max": d.get("cap") if ok else None, "used": max(0, (d.get("cap") or 0) - (d.get("free") or 0)) if ok else None,
            "type": TYPES.get(str(d.get("type", "")).upper(), str(d.get("type", ""))), "shared": bool(d.get("shared")), "nas": d.get("nas", ""), "ok": ok, "from": "vCenter",
            "ref": f"{vc}/{d['id']}" if d.get("id") else "", "also": sorted(also), "pool": d.get("nas", "") in vcenter.CVM_NET}


def _fresh(w: World, vc: str, inv: dict, rows: list[dict]) -> list[dict]:
    """The datastores of the last reading, with their room of the last minute when live monitoring reads this vCenter."""
    from .live import state_key
    st = get_setting(w.c.s, state_key(vc), {}) or {}
    if not st.get("stores") or st.get("err") or str(st.get("at") or "") < str(inv.get("at") or ""):
        return rows
    now = {x["id"]: x for x in st["stores"]}
    return [d | {"cap": n["size"], "free": n["free"], "ok": n["ok"]} if (n := now.get(d.get("id"))) else d for d in rows]


def _of_vcenter(w: World, e) -> tuple[str, dict, dict] | None:
    """2.7c: (its vCenter, the last reading, this cluster in it), for a cluster on ESXi; also one of Nutanix, which its vCenter sees too."""
    if e.kind not in ("VMware cluster", "Nutanix ESXi cluster"):
        return None
    src = (e.meta or {}).get("vcsrc") or {}
    if src.get("vc"):
        inv = get_setting(w.c.s, vcenter.inv_key(src["vc"]), {}) or {}
        cl = next((x for x in inv.get("clusters") or [] if x["id"] == src.get("id")), None)
        return (src["vc"], inv, cl) if cl else None
    at = vcenter.cluster_in(w.c.s, e)
    return (at[0].id, at[1], at[2]) if at else None


def _boxes(w: World, e) -> list[dict]:
    """What a cluster stores its VMs in: the containers Prism read, or the datastores its vCenter read (2.5d).

    2.7c (Jerem, 23 December 2026, 22:04 and 22:14): on ESXi, the datastores of vCenter, all of them, with its numbers; a container of Nutanix that is
    one of them lends its copies and its compression ("rf", "comp", ...), and what it takes on the disks ("disk").
    """
    boxes = [x | {"from": "Prism"} for x in ((e.meta or {}).get("sto") or {}).get("containers") or [] if not x.get("internal")]
    at = _of_vcenter(w, e)
    if at is None or not at[2].get("ds"):
        return boxes
    vc, inv, cl = at
    where: dict[str, list[str]] = {}
    for x in [*(inv.get("clusters") or []), *(inv.get("alone") or [])]:
        for d in x.get("ds") or []:
            if d.get("id") and x["id"] != cl["id"]:
                where.setdefault(d["id"], []).append(x["name"])
    ctr = {x["name"].lower(): x for x in boxes}
    out = []
    for d in _fresh(w, vc, inv, cl["ds"]):
        x = ctr.pop(d["name"].lower(), None) if str(d.get("type", "")).upper().startswith("NFS") else None
        out.append(_store(d, vc, where.get(d.get("id"), [])) | ({k: x.get(k) for k in ("id", "rf", "comp", "dedup", "ec")} | {"disk": x.get("used"), "pool": True} if x else {}))
    return out + list(ctr.values())  # a container that no host has mounted


def _lost(w: World, e) -> int:
    """How many datastores of this cluster vCenter would not show to the account that reads it."""
    at = _of_vcenter(w, e)
    return int(at[2].get("dsLost") or 0) if at else 0


def _alone(w: World) -> list[dict]:
    """2.7c: the hosts of each vCenter outside every cluster, with their datastores. For admins: they are no component of IT Factory."""
    out = []
    for vc in (x for x in w.els.values() if x.kind == "vCenter"):
        inv = get_setting(w.c.s, vcenter.inv_key(vc), {}) or {}
        for h in inv.get("alone") or []:
            ds = [_store(d, vc.id) for d in _fresh(w, vc.id, inv, h.get("ds") or [])]
            out.append({"vc": vc, "id": f"{vc.id}/{h['id']}", "name": h["name"], "vms": h.get("vms") or 0, "lost": h.get("dsLost") or 0, "ds": ds})
    return out


def _total(boxes: list[dict]) -> tuple[int, int]:
    """The size of datastores and what is used of it. The containers of one Nutanix cluster share its disks: their free space is the same one, counted once."""
    size = sum(x["max"] for x in boxes if x.get("max") is not None and not x.get("pool"))
    used = sum(x["used"] for x in boxes if x.get("max") is not None and not x.get("pool"))
    pool = [x for x in boxes if x.get("max") is not None and x.get("pool")]
    if pool:
        mine = sum(x["used"] for x in pool)
        size, used = size + mine + max(x["max"] - x["used"] for x in pool), used + mine
    return size, used


def _seen(x: dict) -> dict:
    """What the page says of a container or a datastore beside its size, for an admin."""
    return {k: x.get(k) for k in ("rf", "comp", "dedup", "ec", "shared", "disk")} | {"nas": x.get("nas", ""), "from": x.get("from", ""), "also": x.get("also") or [], "ok": x.get("ok", True)}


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
    clusters, rows, tops = [], [], {}

    def add_up(over: list, boxes: list[dict], sto, used) -> None:
        """The total of what manages the clusters: a datastore that two clusters see is counted once."""
        t = tops.setdefault(over[0].name if over else "", {"sto": 0, "used": 0, "refs": set()})
        if boxes:
            sto, used = _total([x for x in boxes if not x.get("ref") or x["ref"] not in t["refs"]])
            t["refs"] |= {x["ref"] for x in boxes if x.get("ref")}
        t["sto"], t["used"] = t["sto"] + (sto or 0), t["used"] + (used or 0)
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
                row |= {"max": x.get("max"), "used": x.get("used"), "pct": p, "level": _level(p)} | _seen(x)
            rows.append(row)
        if w.admin and (boxes or cap.get("sto") or e.kind != "Kubernetes"):
            total, used, free, phys, seen = cap.get("sto"), cap.get("stoUsed"), cap.get("stoFree"), None, [x for x in boxes if x.get("from") == "vCenter"]
            if seen:  # 2.5d: what its datastores hold; 2.7c: on Nutanix too, with its disks beside
                if total:
                    phys = {"sto": total, "used": used, "free": free, "pct": pct(used, total)}
                total, used = _total(seen)
                free = total - used
            add_up(over, seen, total, used)
            p = pct(used, total)
            worst = max((x for x in (p, phys and phys["pct"]) if x is not None), default=None)
            clusters.append({"id": e.id, "name": e.name, "kind": e.kind, "site": sname, "pc": pc, "over": [{"name": m.name, "kind": m.kind} for m in over], "sto": total, "used": used,
                             "free": free, "phys": phys, "from": "vCenter" if seen else "Prism", "lost": _lost(w, e) if seen else 0, "logical": cap.get("logical"), "pct": p, "level": _level(worst),
                             "vgn": sto.get("vgn", 0),
                             "vms": int(cap.get("vms") or 0) or len(mine), "at": sto.get("at", "")})
    arrays = []
    if w.admin:
        for h in _alone(w):
            total, used = _total(h["ds"])
            add_up([h["vc"]], h["ds"], total, used)
            p = pct(used, total)
            clusters.append({"id": h["id"], "name": h["name"], "kind": "ESXi host, in no cluster", "site": "", "pc": h["vc"].name, "over": [{"name": h["vc"].name, "kind": "vCenter"}],
                             "sto": total, "used": used, "free": total - used, "phys": None, "from": "vCenter", "lost": h["lost"], "logical": None, "pct": p, "level": _level(p), "vgn": 0,
                             "vms": h["vms"], "at": ""})
            for x in h["ds"]:
                p = pct(x["used"], x["max"])
                rows.append({"cl": h["id"], "cluster": h["name"], "site": "", "pc": h["vc"].name, "vms": 0, "disks": [], "mine": 0, "pct": p, "level": _level(p), "alone": True,
                             "name": x["name"], "type": x["type"], "max": x["max"], "used": x["used"]} | _seen(x))
        for e in sorted(w.els.values(), key=lambda x: x.name.lower()):
            if tier(e) == "storage" and e.kind not in CLUSTERS:
                site = w.site_of(e)
                arrays.append({"ref": f"c:{e.id}", "name": e.name, "kind": e.kind, "site": (w.place(site) or {}).get("name", "") if site else "", "env": e.env or "",
                               "ips": e.ips or [], "team": w.el_team(e)})
    rows.sort(key=lambda r: (not r["pc"], r["pc"].lower(), r["cluster"].lower(), r["name"].lower()))
    return {"admin": w.admin, "containers": rows, "clusters": clusters, "arrays": arrays, "warn": WARN, "alert": ALERT,
            "tops": {k: {"sto": v["sto"], "used": v["used"], "pct": pct(v["used"], v["sto"])} for k, v in tops.items()}}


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
