"""2.7c: what the pages of live monitoring show, cut for each person: an admin sees everything, the others what is on their own VMs.

Samples monitoring-1 to 9 (Jerem, 23 December 2026, 22:46: "live monitoring vms?", 22:47: "after start 2.7c"). See live.py for what is read and kept.
"""

import datetime as dt
import statistics
import time

from sqlalchemy import func, select, text

from . import live, menus, stores
from .approval import vm_env
from .companymap import CLUSTERS, World
from .core import Ctx, Stop, get_setting
from .live import FIELDS, VM_RULE, VM_WORDS, when
from .net import Refused
from .tables import Element, LiveAlert, LiveEvent, now

OLD = dt.timedelta(days=7)  # an alert of the source that nobody closed in a week is shown apart
PAGE = 100
HOURS = (1, 6, 24, 168, 2160)
WORDS = {"lat": ("Its disks answer slowly", "for {m} minutes"), "ready": ("It waits for a processor of its host", ""), "back": ("Its host takes memory back, or writes it on disk", ""),
         "cpu": ("It uses all of its CPU", ""), "mem": ("It uses all of its memory", ""), "drop": ("Its network loses packets", "")}


def _calls(x: dict) -> float | None:
    """The calls of a look, on average over the last ten."""
    return round(sum(x["calls"]) / len(x["calls"]), 1) if x.get("calls") else None


class Look:
    """What every page needs: the settings, the sources with their last look, what this person may see."""

    def __init__(self, c: Ctx):
        if not menus.sees(c, "live"):
            raise Stop(403, "Your groups do not see Live monitoring.")
        self.c, self.s, self.w, self.t, self.cfg = c, c.s, World(c), now(), live.config(c.s)
        self.admin = c.is_admin or menus.manages(c, "live")
        self.w.admin = self.w.admin or self.admin  # who manages the menu sees all of it, as an admin
        self.src = [e for e in live.sources(c.s) if e.id not in self.cfg["off"]]
        self.st = {e.id: get_setting(c.s, live.state_key(e.id), {}) or {} for e in self.src}
        self._mine: set[str] | None = None

    def mine(self) -> set[str]:
        """The references of the VMs of this person: their own, or those of their teams."""
        if self._mine is None:
            self._mine = {ref for ref, (_e, v) in self.w.vms.items() if self.w.vm_own(v)}
        return self._mine

    def sees(self, x) -> bool:
        """An alert or an event this person may see."""
        return self.admin or (bool(x.obj) and x.obj in self.mine())

    def head(self) -> dict:
        """The state of live monitoring, on every page of it."""
        last = max((x["at"] for x in self.st.values() if x.get("at")), default="")
        return {"on": self.cfg["on"], "admin": self.admin, "store": self.cfg["rules"]["store"], "at": last, "started": bool(last), "sources": [self.source(e) for e in self.src] if self.admin else []}

    def source(self, e: Element) -> dict:
        """One source and how its last look went."""
        x = self.st.get(e.id) or {}
        return {"id": e.id, "name": e.name, "by": live.BY[live.way_of(e)], "at": x.get("at", ""), "err": x.get("err", ""), "errAt": x.get("errAt", ""), "no": x.get("no") or {},
                "took": x.get("took"), "calls": _calls(x)}

    def name(self, cid: str) -> str:
        """The name of a cluster."""
        e = self.w.els.get(cid)
        return e.name if e is not None else ""

    def alert(self, a: LiveAlert) -> dict:
        """An alert as the pages show it."""
        return {"id": a.id, "sev": a.sev, "title": a.title, "more": a.more, "cl": a.cl if a.cl in self.w.els else "", "cluster": self.name(a.cl), "obj": a.obj, "name": a.name, "env": a.env,
                "by": a.by, "kind": a.kind, "first": a.first.isoformat(), "ended": a.ended.isoformat() if a.ended else "", "ack": bool((a.meta or {}).get("ack")),
                "seen": {"by": a.seen_by, "at": a.seen_at.isoformat()} if a.seen_at else None,
                "mine": a.obj in self.mine() if a.obj else False}

    def open(self, *where) -> list[LiveAlert]:
        """The open alerts this person may see: the worst first, then the newest."""
        rows = self.s.scalars(select(LiveAlert).where(LiveAlert.ended.is_(None), *where).order_by(LiveAlert.sev, LiveAlert.first.desc()).limit(3000))
        return [a for a in rows if self.sees(a)]

    def event(self, x: LiveEvent) -> dict:
        """An event as the pages show it."""
        return {"at": x.at.isoformat(), "what": x.what, "more": x.more, "who": x.who, "name": x.name, "obj": x.obj if x.obj in self.w.vms else "", "cluster": self.name(x.cl), "by": x.by, "sev": x.sev}

    def events(self, n: int, *where) -> list[dict]:
        """The newest events this person may see."""
        q = select(LiveEvent).where(*where).order_by(LiveEvent.at.desc())
        if not self.admin:
            if not self.mine():
                return []
            q = q.where(LiveEvent.obj.in_(self.mine()))
        return [self.event(x) for x in self.s.scalars(q.limit(n))]

    def loads(self) -> dict[str, tuple]:
        """The last numbers of each VM: its reference -> (the values, where they come from, what is not well)."""
        out = {}
        for e in self.src:
            if live.way_of(e) == "hycu":
                continue
            x, by = get_setting(self.s, live.vms_key(e.id), {}) or {}, live.BY[live.way_of(e)]
            say = x.get("say") or {}
            out |= {ref: (v, by, say.get(ref) or []) for ref, v in (x.get("v") or {}).items()}
        return out


def _group(rows: list[dict]) -> list[dict]:
    """Several VMs that are not well are one line, which opens the list of them."""
    vms = [x for x in rows if x["kind"] == "vm"]
    if len(vms) < 2:
        return rows
    names = ", ".join(x["title"].replace(": ", " (") + ")" for x in vms[:4]) + (f" and {len(vms) - 4} more" if len(vms) > 4 else "")
    prod = sum(1 for x in vms if x["env"] == "Production")
    one = {**vms[0], "id": "vms", "title": f"{len(vms)} VMs are slow or short of something", "more": names, "name": "", "obj": "", "cluster": ", ".join(sorted({x["cluster"] for x in vms})[:3]),
           "cl": "", "env": f"{prod} in Production" if prod else vms[0]["env"], "first": min(x["first"] for x in vms), "by": " ".join(sorted({x["by"] for x in vms})), "many": len(vms),
           "mine": any(x["mine"] for x in vms), "seen": None, "prod": bool(prod), "words": " ".join(x["name"] for x in vms)}
    out, done = [], False
    for x in rows:
        if x["kind"] != "vm":
            out.append(x)
        elif not done:
            out.append(one)
            done = True
    return out


def page_now(c: Ctx) -> dict:
    """GET /api/live: what to look at now, and what just happened."""
    k = Look(c)
    rows = [k.alert(a) for a in k.open()]
    old = [x for x in rows if x["kind"] == "said" and k.t - when(x["first"]) > OLD]
    fresh = _group([x for x in rows if x not in old]) if old else _group(rows)
    out = k.head() | {"alerts": fresh, "old": old, "events": k.events(20, LiveEvent.at > k.t - dt.timedelta(days=1))}
    if k.admin:
        cl = [x["cl"] for x in rows if x["cl"] and x["kind"] in ("said", "load", "store") and x not in old]
        every = {cid for st in k.st.values() for cid in st.get("cl") or {} if cid in k.w.els}
        bad = sorted({k.name(x) for x in cl if x in every})
        out["clusters"] = {"n": len(every), "bad": bad}
    b = _backup_counts(k)
    return out | ({"backups": b} if b else {})


def _hycus(k: Look) -> list[tuple[Element, dict]]:
    return [(e, k.st[e.id]["backup"]) for e in k.src if (k.st.get(e.id) or {}).get("backup")]


def _backup_counts(k: Look) -> dict | None:
    jobs = [x for _e, b in _hycus(k) for x in b.get("jobs") or [] if k.admin or x["ref"] in k.mine()]
    if not _hycus(k):
        return None
    done = [x for x in jobs if x["kind"] in ("Backup", "") and x["st"] in ("good", "bad", "warn") and k.t - when(x["at"]) <= dt.timedelta(days=1)]
    return {"failed": sum(1 for x in done if x["st"] == "bad"), "n": len(done), "runs": sum(1 for x in jobs if x["st"] == "runs"), "waits": sum(1 for x in jobs if x["st"] == "waits")}


# ---------- the clusters

def _admin(k: Look) -> None:
    if not k.admin:
        raise Stop(403, "The clusters are seen by admins. Your own VMs are under VMs.")


def page_clusters(c: Ctx) -> dict:
    """GET /api/live/clusters: every cluster, those with something to look at first. Admins, and who manages the menu."""
    k = Look(c)
    _admin(k)
    count: dict[str, list[str]] = {}
    for a in k.open(LiveAlert.kind.in_(("said", "load", "store"))):
        if k.t - a.first <= OLD or a.kind != "said":
            count.setdefault(a.cl, []).append(a.sev)
    room = {x["id"]: x for x in stores.storage(c)["clusters"]}
    rows = []
    for e in k.w.els.values():
        if e.kind not in CLUSTERS or e.kind == "Kubernetes":
            continue
        got = [(live.BY[live.way_of(x)], k.st[x.id]) for x in k.src if e.id in (k.st[x.id].get("cl") or {})]
        side = next((x["side"][e.id] for x in k.st.values() if e.id in (x.get("side") or {})), None)
        by, st = got[0] if got else ("", {})
        x, r = (st.get("cl") or {}).get(e.id) or {}, room.get(e.id) or {}
        num, sevs = x.get("now") or {}, count.get(e.id) or []
        cap = (e.meta or {}).get("cap") or {}
        sto = num["sto"] if by == "Prism" and num.get("sto", -1) >= 0 else r["pct"] * 10 if r.get("pct") is not None else None
        level = "bad" if (x.get("state") or [""])[0] == "bad" or "crit" in sevs else "warn" if sevs or (x.get("state") or [""])[0] == "warn" else "ok" if x else ""
        rows.append({"id": e.id, "name": e.name, "kind": e.kind, "env": e.env or "", "nodes": len(x.get("hosts") or []) or cap.get("nodes"), "level": level, "n": len(sevs),
                     "state": x.get("state") or [], "cpu": num.get("cpu"), "mem": num.get("mem"), "lat": num.get("lat", (side or {}).get("lat")),
                     "iops": num.get("iops", (side or {}).get("iops")),
                     "sto": sto, "used": round(r["sto"] * sto / 1000) if by == "Prism" and r.get("sto") and sto is not None else r.get("used"), "size": r.get("sto"), "vms": r.get("vms", 0),
                     "by": [by] + (["Prism"] if side else []) if by else [], "at": st.get("at", "")})
    for e in k.src:  # the hosts of a vCenter in no cluster
        for h in k.st[e.id].get("alone") or []:
            r = room.get(f"{e.id}/{h['id']}") or {}
            rows.append({"id": f"{e.id}/{h['id']}", "name": h["n"], "kind": "ESXi host, in no cluster", "env": "", "nodes": 1, "level": h["state"][0], "n": 0, "state": h["state"],
                         "cpu": h["cpu"], "mem": h["mem"], "lat": None, "iops": None, "sto": r["pct"] * 10 if r.get("pct") is not None else None, "used": r.get("used"), "size": r.get("sto"),
                         "vms": r.get("vms", 0), "by": ["vCenter"], "at": k.st[e.id].get("at", ""), "alone": True})
    rows.sort(key=lambda x: ({"bad": 0, "warn": 1, "ok": 2}.get(x["level"], 3), x["name"].lower()))
    return k.head() | {"rows": rows}


def _series(k: Look, obj: str, hours: int) -> dict:
    """The points for a chart, 400 at most: {"f": the names, "p": [[when in ms, value, ...]]}; by the hour beyond what is kept by the minute."""
    f = FIELDS[obj[0] if obj[0] in FIELDS else "c"]
    res = "h" if hours > 24 * k.cfg["days"]["m"] else "m"
    pts = live.points(k.s, obj, k.t - dt.timedelta(hours=hours), res)
    if len(pts) > 400:
        n, out = -(-len(pts) // 400), []
        for i in range(0, len(pts), n):
            part = [v for _t, v in pts[i:i + n]]
            cols = [[x for x in col if x >= 0] for col in zip(*(v[:len(f)] for v in part), strict=True)]
            out.append((pts[i][0], [round(sum(x) / len(x)) if x else -1 for x in cols]))
        pts = out
    return {"f": f, "p": [[int(t.timestamp() * 1000), *(None if x < 0 else x for x in v[:len(f)])] for t, v in pts]}


def full_in(k: Look, obj: str, field: str) -> int | None:
    """In how many days it is full, at the pace of the last two weeks; None when it does not fill up, or when there are fewer than 3 days of numbers."""
    f = FIELDS[obj[0] if obj[0] in FIELDS else "c"].index(field)
    pts = [(t.timestamp() / 86400, v[f]) for t, v in live.points(k.s, obj, k.t - dt.timedelta(days=14), "h") if v[f] >= 0]
    if len(pts) < 10 or pts[-1][0] - pts[0][0] < 3:
        return None
    slope, start = statistics.linear_regression([x for x, _y in pts], [y for _x, y in pts])
    left = (1000 - (start + slope * pts[-1][0])) / slope if slope > 0.5 else None  # under 0.05% a day is no pace
    return round(left) if left is not None and 0 <= left <= 730 else None


def page_cluster(c: Ctx, cid: str, hours: int) -> dict:
    """GET /api/live/cluster: one cluster, its hosts, its datastores, its numbers of the last hours. Admins, and who manages the menu."""
    k = Look(c)
    _admin(k)
    e = k.w.els.get(cid)
    if e is None or e.kind not in CLUSTERS:
        raise Stop(404, "This cluster does not exist.")
    src = next((x for x in k.src if cid in (k.st[x.id].get("cl") or {})), None)
    st = k.st[src.id] if src is not None else {}
    x = (st.get("cl") or {}).get(cid) or {}
    beside = next(((y, k.st[y.id]["side"][cid]) for y in k.src if cid in (k.st[y.id].get("side") or {})), None)
    room = stores.storage(c)
    mine = [r for r in room["containers"] if r["cl"] == cid]
    vc = src if src is not None and live.way_of(src) == "vc" else None
    ids = {d["name"]: d["id"] for d in st.get("stores") or [] if cid in d["on"]} if vc is not None else {}
    for r in mine:
        r["full"] = full_in(k, f"s:{vc.id}:{ids[r['name']]}", "pct") if vc is not None and r["name"] in ids and (r.get("pct") or 0) >= 70 else None
    on: dict[str, int] = {}
    for v in k.w.mine_on(cid):
        on[v.get("host", "")] = on.get(v.get("host", ""), 0) + 1
    hosts = [h | {"vms": on.get(h["n"], 0)} for h in x.get("hosts") or []]
    return k.head() | {
        "id": cid, "name": e.name, "kind": e.kind, "env": e.env or "", "state": x.get("state") or [], "now": x.get("now") or {}, "side": beside[1] if beside else None,
        "reads": [{"name": y.name, "by": live.BY[live.way_of(y)], "at": k.st[y.id].get("at", "")} for y in (src, beside and beside[0]) if y is not None],
        "hosts": hosts, "stores": mine, "room": next((r for r in room["clusters"] if r["id"] == cid), None), "full": full_in(k, f"c:{cid}", "sto"), "hours": hours,
        "series": _series(k, f"c:{cid}", hours), "beside": _series(k, f"p:{cid}", hours) if beside else None, "alerts": [k.alert(a) for a in k.open(LiveAlert.cl == cid)],
        "events": k.events(20, LiveEvent.cl == cid), "rules": live.rules_of(k.cfg, cid), "own": k.cfg["own"].get(cid) or {}, "vms": len(k.w.mine_on(cid))}


# ---------- the VMs

def page_vms(c: Ctx, view: str = "look", q: str = "", sort: str = "", up: bool = False, page: int = 0) -> dict:
    """GET /api/live/vms: the VMs of this person (all of them for admins) with their numbers, 100 in a page."""
    k = Look(c)
    loads, big = k.loads(), (get_setting(k.s, "live_big", {}) or {}).get("v") or {}
    since = {a.obj: a for a in k.open(LiveAlert.kind == "vm")}
    words = q.strip().lower()
    rows, n = [], dict.fromkeys(("all", "on", "off", "look", "prod", "mine", "big"), 0)
    for ref, (e, v) in k.w.vms.items():
        own = ref in k.mine()
        if not (k.admin or own):
            continue
        env, a, on = vm_env(e, v), since.get(ref), v.get("p") == "ON"
        tags = {"all": True, "on": on, "off": not on, "look": a is not None, "prod": env == "Production", "mine": own, "big": ref in big}
        for t, yes in tags.items():
            n[t] += yes
        said = [v["n"], v.get("o"), v.get("pj"), e.name, env, v.get("host"), *(v.get("ips") or [])] if words else []
        if not tags.get(view, True) or (words and words not in "\n".join(str(x or "") for x in said).lower()):
            continue
        x = loads.get(ref)
        rows.append((ref, e, v, env, a, x[0] if x else None, x[1] if x else ""))
    f = {k2: i for i, k2 in enumerate(FIELDS["v"])}
    if sort in f:
        rows.sort(key=lambda r: ((r[5][f[sort]] if r[5] else -1) * (1 if up else -1), r[2]["n"].lower()))
    elif sort == "cluster":
        rows.sort(key=lambda r: (r[1].name.lower(), r[2]["n"].lower()), reverse=not up)
    elif sort == "name":
        rows.sort(key=lambda r: r[2]["n"].lower(), reverse=not up)
    else:  # what needs a look first
        rows.sort(key=lambda r: (r[4] is None, r[4].sev if r[4] else "", r[2].get("p") != "ON", r[2]["n"].lower()))
    shown = rows[page * PAGE:(page + 1) * PAGE]
    last: dict[str, LiveEvent] = {}
    for x in k.s.scalars(select(LiveEvent).where(LiveEvent.obj.in_([r[0] for r in shown]), LiveEvent.at > k.t - dt.timedelta(days=1)).order_by(LiveEvent.at)):
        last[x.obj] = x
    refs = None if k.admin else k.mine()
    today = [LiveEvent.at > k.t - dt.timedelta(days=1), LiveEvent.obj.like("v:%"), LiveEvent.by != "HYCU", *([] if refs is None else [LiveEvent.obj.in_(refs)])]
    changed = k.s.scalar(select(func.count(func.distinct(LiveEvent.obj))).where(*today))
    return k.head() | {"n": n | {"changed": changed or 0}, "total": len(rows), "page": page, "rows": [
        {"ref": ref, "n": v["n"], "env": env, "team": k.w.vm_team(v) or v.get("o", ""), "on": v.get("p") == "ON", "p": v.get("p", ""), "cpus": v.get("cpu"), "memory": v.get("mem"),
         "cluster": e.name, "cl": e.id if k.admin else "", "host": v.get("host", ""), "v": val, "by": by or ("vCenter" if v.get("h") == "ESXi" else "Prism"), "big": big.get(ref),
         "alert": {"sev": a.sev, "k": (a.meta or {}).get("k") or [], "what": VM_WORDS[((a.meta or {}).get("k") or ["lat"])[0]], "more": a.more, "first": a.first.isoformat()} if a else None,
         "last": {"what": last[ref].what, "at": last[ref].at.isoformat(), "who": last[ref].who} if ref in last else None} for ref, e, v, env, a, val, by in shown]}


def _vm(k: Look, ref: str) -> tuple:
    hit = k.w.vms.get(ref)
    if hit is None or not (k.admin or ref in k.mine()):
        raise Stop(404, "This VM does not exist, or it is not yours.")
    return hit


def reasons(k: Look, e: Element, v: list | None, open_: list[str]) -> list[dict]:
    """What could slow a VM: the number of now, its limit, and whether it lasts."""
    if not v:
        return []
    x, r, out = dict(zip(FIELDS["v"], v, strict=True)), live.rules_of(k.cfg, e.id), []
    for key, (words, more) in WORDS.items():
        n, rule = x[key], r[VM_RULE[key]]
        said = None if n < 0 else f"{n / 1000:.0f} ms" if key == "lat" and n >= 1000 else f"{n / 1000:.1f} ms" if key == "lat" else live.size_(n * (1 << 20)) if key == "back" else (
            f"{n} a minute" if key == "drop" else f"{n / 10:.1f}%" if key == "ready" else live.pc_(n))
        limit = {"lat": f"{rule[0]} ms", "back": live.size_(rule[0] * (1 << 20)), "drop": f"{rule[0]} a minute"}.get(key, f"{rule[0]}%")
        over = n >= 0 and live.level(n / 1000 if key == "lat" else n / 10 if key in ("ready", "cpu", "mem") else n, rule) != "" and not (key == "lat" and 0 <= x["iops"] < live.QUIET_IOPS)
        out.append({"k": key, "what": words, "now": said, "limit": f"{limit} {more.format(m=rule[2]) if more else ''}".strip(), "yes": key in open_, "over": over})
    return out


def page_vm(c: Ctx, ref: str, hours: int) -> dict:
    """GET /api/live/vm: one VM: its numbers, what could slow it, what happened to it and around it."""
    k = Look(c)
    e, v = _vm(k, ref)
    got = k.loads().get(ref)
    alerts = k.open(LiveAlert.obj == ref)
    slow = next((a for a in alerts if a.kind == "vm"), None)
    ks = (slow.meta or {}).get("k") or [] if slow else []
    out = k.head() | {
        "ref": ref, "n": v["n"], "env": vm_env(e, v), "team": k.w.vm_team(v), "owner": v.get("o", ""), "on": v.get("p") == "ON", "cpus": v.get("cpu"), "memory": v.get("mem"), "cluster": e.name,
        "cl": e.id if k.admin else "", "host": v.get("host", ""), "h": v.get("h", ""), "nd": len(v.get("d") or []), "v": got[0] if got else None, "by": got[1] if got else "", "hours": hours,
        "series": _series(k, ref, hours), "rules": live.rules_of(k.cfg, e.id), "reasons": reasons(k, e, got[0] if got else None, ks), "alerts": [k.alert(a) for a in alerts],
        "slow": VM_WORDS[ks[0]] if ks else "", "events": k.events(15, LiveEvent.obj == ref), "around": [], "same": 0, "backup": _backup_of(k, ref),
        "big": ((get_setting(k.s, "live_big", {}) or {}).get("v") or {}).get(ref)}
    if slow:
        near = [LiveAlert.cl == e.id, LiveAlert.obj != ref, LiveAlert.first.between(slow.first - dt.timedelta(minutes=30), slow.first + dt.timedelta(minutes=10))]
        others = k.s.scalars(select(LiveAlert).where(LiveAlert.ended.is_(None), LiveAlert.kind == "vm", LiveAlert.cl == e.id, LiveAlert.obj != ref))
        same = [a for a in others if set((a.meta or {}).get("k") or []) & set(ks)]
        # what happened on its cluster at that moment: said to its owner too, without the names of the VMs of others
        there = k.s.scalars(select(LiveAlert).where(*near, LiveAlert.kind.in_(("said", "load", "store"))).order_by(LiveAlert.sev, LiveAlert.first).limit(10))
        out["around"] = [{"title": a.title, "at": a.first.isoformat(), "sev": a.sev, "by": a.by} for a in there if k.admin or not a.obj.startswith("v:")][:3]
        out["same"] = len(same)
    return out


def _backup_of(k: Look, ref: str) -> dict | None:
    """What HYCU says of a VM."""
    from . import hycu
    for e, b in _hycus(k):
        x = next((v for v in b.get("vms") or [] if v["ref"] == ref), None)
        if x is not None:
            return {"src": e.name, "policy": x["policy"], "prot": x["prot"], "good": hycu.goods(b).get(ref, ""), "comp": x["comp"]}
    return None


_asked: dict[str, tuple[float, dict]] = {}  # the last answer about one VM: a few people on its page ask it once
FRESH = 15  # seconds


def vm_now(c: Ctx, ref: str) -> dict:
    """POST /api/live/vm/now: this VM read now, while its page is open."""
    k = Look(c)
    e, _v = _vm(k, ref)
    kept = _asked.get(ref)
    if kept and time.monotonic() - kept[0] < FRESH:
        return kept[1]
    way = "vc" if any(x.id == (e.meta or {}).get("vc") for x in k.src) and (_v.get("h") == "ESXi") else "prism"
    src = next((x for x in k.src if live.way_of(x) == way and x.id == (e.meta or {}).get({"vc": "vc", "prism": "pc"}[way])), None)
    if not k.cfg["on"] or src is None:
        return {"v": None, "disks": [], "err": "", "at": ""}
    try:
        job = live.job_of(c.s, src, k.t, k.cfg)
        c.s.rollback()  # nothing is written, and no session waits while the source answers
        got = live.looker(way).one(job, ref)
        out = {**got, "err": "", "at": now().isoformat(timespec="seconds"), "by": live.BY[way]}
        out["reasons"] = reasons(k, e, got["v"], [])
    except Refused as x:
        out = {"v": None, "disks": [], "err": str(x), "at": ""}
    while len(_asked) > 500:
        _asked.pop(next(iter(_asked)))
    _asked[ref] = (time.monotonic(), out)
    return out


# ---------- the backups and the past

def page_backups(c: Ctx) -> dict:
    """GET /api/live/backups: what HYCU says, for the VMs of this person; its targets for admins."""
    from . import hycu
    k = Look(c)
    hours, out = k.cfg.get("backup") or {}, {"runs": [], "failed": [], "vms": [], "targets": [], "policies": []}
    see = lambda ref: k.admin or (ref and ref in k.mine())  # noqa: E731
    for e, b in _hycus(k):
        good, last = hycu.goods(b), hycu.last_jobs(b.get("jobs") or [])
        by = {(v["ref"] or v["n"].lower()): v for v in b.get("vms") or []}
        out["runs"] += [x | {"src": e.name} for x in b.get("jobs") or [] if x["st"] in ("runs", "waits") and see(x["ref"])]
        for key, xs in last.items():
            if xs[0]["st"] == "bad" and see(xs[0]["ref"]):
                v = by.get(key) or {}
                x, last_good = xs[0], good.get(key, "")
                out["failed"].append({"src": e.name, "ref": x["ref"], "n": x["vm"], "env": x["env"], "policy": v.get("policy") or x["policy"], "good": last_good, "why": x["why"], "at": x["at"],
                                      "late": hycu.late(v | {"env": x["env"]}, last_good, hours, k.t), "asked": hours.get(x["env"]) or 0})
        for key, v in by.items():
            if see(v["ref"]):
                out["vms"].append({"src": e.name, "good": good.get(key, "")} | {k2: v[k2] for k2 in ("ref", "n", "env", "policy", "prot", "comp", "st")} | {
                                   "late": hycu.late(v, good.get(key, ""), hours, k.t), "asked": hours.get(v["env"]) or 0})
        if k.admin:
            for x in b.get("targets") or []:
                out["targets"].append(x | {"src": e.name, "level": live.level(x["pct"], k.cfg["rules"]["store"]) if x["on"] else ""})
            out["policies"] += [x | {"src": e.name} for x in b.get("policies") or []]
    out["vms"].sort(key=lambda v: (not v["late"], v["prot"], v["n"].lower()))
    return k.head() | out | {"counts": _backup_counts(k), "hycu": [{"name": e.name, "at": k.st[e.id].get("at", ""), "ver": b.get("ver", ""), "lic": b.get("lic") or {}} for e, b in _hycus(k)],
                             "has": any(live.way_of(e) == "hycu" for e in k.src)}


def page_history(c: Ctx, days: int = 1, what: str = "all", q: str = "") -> dict:
    """GET /api/live/history: the alerts that ended or go on, and what happened: 300 lines at most, the newest first."""
    k = Look(c)
    since, words, rows = k.t - dt.timedelta(days=days), q.strip().lower(), []
    if what in ("all", "alerts"):
        for a in k.s.scalars(select(LiveAlert).where(LiveAlert.first > since).order_by(LiveAlert.first.desc()).limit(2000)):
            if k.sees(a):
                x = k.alert(a)
                rows.append({"at": x["first"], "end": x["ended"], "what": x["title"], "more": x["more"], "who": "", "name": x["name"], "obj": x["obj"] if x["obj"] in k.w.vms else "",
                             "cluster": x["cluster"], "by": x["by"], "sev": x["sev"], "alert": True})
    if what in ("all", "events"):
        rows += [x | {"end": "", "alert": False} for x in k.events(2000, LiveEvent.at > since)]
    if words:
        rows = [x for x in rows if words in f"{x['what']}\n{x['more']}\n{x['who']}\n{x['name']}\n{x['cluster']}".lower()]
    rows.sort(key=lambda x: x["at"], reverse=True)
    return k.head() | {"rows": rows[:300], "total": len(rows), "days": days}


def seen(c: Ctx, aid: str, on: bool) -> dict:
    """POST /api/live/alerts/{id}/seen: someone is on it, or not any more."""
    k = Look(c)
    a = k.s.get(LiveAlert, aid)
    if a is None or not k.sees(a):
        raise Stop(404, "This alert does not exist any more.")
    a.seen_by, a.seen_at = (c.name or c.me, k.t) if on else ("", None)
    c.audit("Alert taken" if on else "Alert left", a.name or a.title, a.title)
    k.s.commit()
    return k.alert(a)


# ---------- Administration

def room(s) -> int:
    """The bytes the numbers, the alerts and the events take in the database."""
    return int(s.scalar(text("SELECT coalesce(sum(pg_total_relation_size(c)), 0) FROM unnest(ARRAY['live_series'::regclass, 'live_alert'::regclass, 'live_event'::regclass]) c")) or 0)


def page_settings(c: Ctx) -> dict:
    """GET /api/admin/live."""
    s, cfg = c.s, live.config(c.s)
    rows = []
    for e in live.sources(s):
        x, m = get_setting(s, live.state_key(e.id), {}) or {}, (e.meta or {}).get("hycu") or {}
        rows.append({"id": e.id, "name": e.name, "by": live.BY[live.way_of(e)], "on": e.id not in cfg["off"], "at": x.get("at", ""), "err": x.get("err", ""), "no": x.get("no") or {},
                     "took": x.get("took"), "calls": _calls(x),
                     **({"hycu": {k: m.get(k, "") for k in ("url", "acc", "env", "way", "ends")}} if live.way_of(e) == "hycu" else {})})
    own = s.scalars(select(Element.name).where(Element.id.in_(list(cfg["own"]))).order_by(Element.name)).all()
    return {"on": cfg["on"], "rules": cfg["rules"], "days": cfg["days"], "backup": cfg["backup"], "own": own, "rows": rows, "room": room(s)}
