"""2.7c: live monitoring. Each minute, what Prism Central, vCenter and HYCU say; what is worth a look, and the numbers kept to see when it began.

Jerem, 23 December 2026: "live monitoring is for what?" (to know within a minute that something is broken, and who it affects), "but is it much
call?", "metrics from vcenter should be taken by vcenter", "includes monitoring add also hycu for that like monitoring tasks", "live monitoring vms?".

Reading only. It is off until an admin starts it (Administration, Live monitoring). Each source is read by itself, side by side, with the account
of the vault its component has already:

    each minute       Prism Central: its open alerts, who changed what, its events, the state of its clusters and nodes, the numbers of its clusters
                      vCenter: its hosts, its datastores, its alarms, its events
                      HYCU: its jobs
    each 5 minutes    the numbers of every VM, in lists of 100, never VM by VM; those of the nodes on AHV
    each 15 minutes   HYCU: its VMs with their policy and their last backups, its targets, its policies

livepc.py, livevc.py and hycu.py ask, each in its own words, and give the same shape (Seen). This module keeps it: live_series (the numbers),
live_alert (what to look at: it ends by itself), live_event (what happened). A person sees what is on their own VMs; admins see everything.
"""

import contextlib
import datetime as dt
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert

from . import db, vcenter, vmlists, web
from .core import get_setting, put_setting
from .net import Refused
from .tables import Element, LiveAlert, LiveEvent, LiveSeries, now

log = logging.getLogger("itfactory.live")
KEY = "live"
# What a point has, after its minute. cpu, mem, ready, sto, pct: thousandths (463 is 46.3%); lat: microseconds; bw, net: KB a second; back: MiB; drop: packets a minute
FIELDS = {"c": ("cpu", "mem", "lat", "iops", "bw", "sto"), "h": ("cpu", "mem", "lat", "iops", "bw"), "s": ("pct", "used"),
          "v": ("cpu", "mem", "lat", "iops", "bw", "net", "ready", "back", "drop")}
MOST = 2_000_000_000  # an Integer of PostgreSQL holds a little more
# [a warning from, critical from (0: never), for how many minutes]
RULES = {"hostCpu": [80, 95, 10], "hostMem": [80, 95, 10], "store": [85, 95, 0], "end": [30, 7, 0],
         "vmLat": [10, 20, 5], "vmReady": [5, 10, 10], "vmCpu": [90, 0, 15], "vmMem": [95, 0, 15], "vmBack": [64, 0, 10], "vmDrop": [60, 0, 10]}
DEFAULT = {"on": False, "off": [], "rules": RULES, "own": {}, "days": {"m": 7, "h": 90}, "backup": {"Production": 24, "Staging": 72}}
EACH_VM, EACH_BACKUP = dt.timedelta(minutes=5), dt.timedelta(minutes=15)
SLACK = dt.timedelta(seconds=20)  # a tick comes a little early or late
QUIET_IOPS = 20  # below this, a slow answer is one of a few: it says nothing
VM_WORDS = {"lat": "Slow disks", "ready": "Waits for a processor", "back": "Memory taken back", "cpu": "CPU at its limit", "mem": "Memory at its limit", "drop": "Loses packets"}
VM_RULE = {"lat": "vmLat", "ready": "vmReady", "back": "vmBack", "cpu": "vmCpu", "mem": "vmMem", "drop": "vmDrop"}
WAIT = 20  # seconds a source that says "busy" is waited for, in one look
KINDS = {"Prism Central": "prism", "vCenter": "vc"}  # the kind of a component, and where its address is in meta; any component can have "hycu"
BY = {"prism": "Prism", "vc": "vCenter", "hycu": "HYCU"}


# ---------- the settings

def config(s) -> dict:
    """The setting of live monitoring, whole."""
    x = get_setting(s, KEY, {}) or {}
    return {**DEFAULT, **x, "rules": {**RULES, **(x.get("rules") or {})}, "days": {**DEFAULT["days"], **(x.get("days") or {})}}


def rules_of(cfg: dict, cl: str) -> dict:
    """The limits of a cluster: its own ones, else those of everybody."""
    return {**cfg["rules"], **(cfg["own"].get(cl) or {})}


def state_key(sid: str) -> str:
    """The setting that keeps the last look at a source."""
    return f"live:{sid}"


def vms_key(sid: str) -> str:
    """The setting that keeps the last numbers of the VMs of a source."""
    return f"live_vms:{sid}"


def way_of(e: Element) -> str:
    """How a component is read live: prism, vc, hycu, or nothing."""
    m = e.meta or {}
    k = KINDS.get(e.kind, "")
    return k if k and (m.get(k) or {}).get("url") and (m.get(k) or {}).get("acc") else "hycu" if (m.get("hycu") or {}).get("url") else ""


def sources(s) -> list[Element]:
    """Every component that can be read live."""
    every = s.scalars(select(Element).where(Element.kind.in_(KINDS) | Element.meta.op("?")("hycu")))
    return sorted((e for e in every if way_of(e)), key=lambda e: (list(BY).index(way_of(e)), e.name.lower()))


# ---------- what one look at a source gives

@dataclass
class Job:
    """What a look needs, read from the database before it: no session is open while a source answers."""
    id: str
    way: str
    name: str
    url: str
    login: str
    password: str
    cas: str
    t: dt.datetime
    cfg: dict
    at: int = 4
    was: dict = field(default_factory=dict)
    clusters: dict[str, dict] = field(default_factory=dict)  # the id a source gives -> {"id", "name", "env", "esx", "vc"}
    vms: dict[str, tuple] = field(default_factory=dict)  # the id of a VM -> (its reference, the VM, the id of its cluster in Components, its environment)
    names: dict[tuple, str] = field(default_factory=dict)  # (cluster, its name in small letters) -> the id of a VM; empty when two have it
    stores: dict[str, list] = field(default_factory=dict)  # vCenter: a datastore -> its clusters in Components
    more: dict = field(default_factory=dict)

    def due(self, what: str, each: dt.timedelta = EACH_VM) -> bool:
        """This part was read long enough ago."""
        last = when(self.was.get(what + "At"))
        return last is None or self.t - last >= each - SLACK

    def since(self, what: str, back: dt.timedelta) -> dt.datetime:
        """The last thing known of a list that grows, or this long ago, at most a day."""
        return max(when((self.was.get("cur") or {}).get(what)) or self.t - back, self.t - dt.timedelta(days=1))


@dataclass
class Seen:
    """What a source said, in the same shape for all of them."""
    clusters: dict[str, dict] = field(default_factory=dict)  # by id in Components: {"state", "hosts", "now"}
    points: list[tuple] = field(default_factory=list)  # (object, when, [values]) as FIELDS
    vms: dict[str, list] | None = None  # by reference: the values of now; None when they were not asked this time
    said: list[dict] | None = None  # its own alerts: {"key", "sev", "title", "text", "cl", "obj", "name", "at", "ack"}
    whole: bool = True  # every open alert is in said: what is not there any more is over
    stores: list[dict] | None = None
    events: list[dict] = field(default_factory=list)
    cur: dict = field(default_factory=dict)
    ways: dict = field(default_factory=dict)
    no: dict[str, str] = field(default_factory=dict)  # a part it refused, and why
    calls: int = 0
    backup: dict | None = None  # HYCU
    at: dict = field(default_factory=dict)  # vmsAt, hostsAt...: the parts that were read this time
    side: dict[str, dict] = field(default_factory=dict)  # by cluster: what Prism says beside vCenter, how its disks answer

    def more_of(self, cid: str) -> dict:
        """The numbers Prism gives of a cluster whose CPU and memory come from vCenter."""
        return self.side.setdefault(cid, {})


def when(x) -> dt.datetime | None:
    """A date as the sources write it, or None."""
    if isinstance(x, dt.datetime):
        return x if x.tzinfo else x.replace(tzinfo=dt.UTC)
    try:
        t = dt.datetime.fromisoformat(str(x or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.UTC)


def whole(x, by: float = 1) -> int:
    """A number as live_series keeps it: a whole one, -1 when there is none."""
    return -1 if x is None or isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0 else min(MOST, round(x * by))


# ---------- the numbers

def add_points(s, rows: list[tuple]) -> None:
    """Add points to the rows of their hour: (object, when, [values])."""
    by: dict[tuple, dict[int, list]] = {}
    for obj, at, vals in rows:
        hour = at.astimezone(dt.UTC).replace(minute=0, second=0, microsecond=0)
        by.setdefault((obj, hour), {})[at.minute] = [at.minute, *vals]  # one a minute, the last one
    _put(s, "m", [(obj, hour, [n for m in sorted(pts) for n in pts[m]]) for (obj, hour), pts in by.items()])


def _put(s, res: str, rows: list[tuple]) -> None:
    for i in range(0, len(rows), 1000):
        q = insert(LiveSeries).values([{"obj": obj, "res": res, "start": start, "v": v} for obj, start, v in rows[i:i + 1000]])
        s.execute(q.on_conflict_do_update(index_elements=["obj", "res", "start"], set_={"v": LiveSeries.v.op("||")(q.excluded.v)}))


def points(s, obj: str, since: dt.datetime, res: str = "m") -> list[tuple]:
    """The points of an object since a date: [(when, [values])]; for "h", the averages then the highest."""
    n = len(FIELDS[obj[0] if obj[0] in FIELDS else "c"]) * (2 if res == "h" else 1) + 1
    first = since.astimezone(dt.UTC).replace(minute=0, second=0, microsecond=0)
    first = first.replace(hour=0) if res == "h" else first
    out = {}
    for start, v in s.execute(select(LiveSeries.start, LiveSeries.v).where(LiveSeries.obj == obj, LiveSeries.res == res, LiveSeries.start >= first).order_by(LiveSeries.start)):
        for i in range(0, len(v) - n + 1, n):
            at = start + (dt.timedelta(hours=v[i]) if res == "h" else dt.timedelta(minutes=v[i]))
            if at >= since:
                out[at] = v[i + 1:i + n]
    return sorted(out.items())


def roll(s, t: dt.datetime) -> int:
    """The hours that ended become one point each: the average and the highest of each number. Then what is too old goes. Gives how many rows were made."""
    s.execute(text("SELECT pg_advisory_xact_lock(7061207)"))
    st = get_setting(s, "live_rolled", {}) or {}
    this = t.astimezone(dt.UTC).replace(minute=0, second=0, microsecond=0)
    done = when(st.get("to")) or this - dt.timedelta(hours=1)
    if done >= this:
        return 0
    n = 0
    for at in (done + dt.timedelta(hours=k) for k in range(min(48, int((this - done).total_seconds() // 3600)))):
        rows = []
        for obj, v in s.execute(select(LiveSeries.obj, LiveSeries.v).where(LiveSeries.res == "m", LiveSeries.start == at)):
            w = len(FIELDS[obj[0] if obj[0] in FIELDS else "c"]) + 1
            cols = [[x for x in v[k::w] if x >= 0] for k in range(1, w)]
            rows.append((obj, at.replace(hour=0), [at.hour, *(round(sum(c) / len(c)) if c else -1 for c in cols), *(max(c, default=-1) for c in cols)]))
        _put(s, "h", rows)
        n += len(rows)
    days = config(s)["days"]
    for res in ("m", "h"):
        s.execute(delete(LiveSeries).where(LiveSeries.res == res, LiveSeries.start < t - dt.timedelta(days=days[res] + (res == "h"))))
    old = t - dt.timedelta(days=days["h"])
    s.execute(delete(LiveEvent).where(LiveEvent.at < old))
    s.execute(delete(LiveAlert).where(LiveAlert.ended < old))
    put_setting(s, "live_rolled", {"to": this.isoformat()})
    _too_big(s, t)
    return n


def _too_big(s, t: dt.datetime) -> None:
    """Once a day: the VMs whose highest five minutes of a week stayed under 20% of their CPU, with that number. At least 5 days of numbers."""
    st = get_setting(s, "live_big", {}) or {}
    last = when(st.get("at"))
    if last is not None and t - last < dt.timedelta(hours=23):
        return
    top: dict[str, list] = {}
    w = 2 * len(FIELDS["v"]) + 1
    for obj, v in s.execute(select(LiveSeries.obj, LiveSeries.v).where(LiveSeries.res == "h", LiveSeries.start >= t - dt.timedelta(days=8), LiveSeries.obj.like("v:%"))):
        cpu = [x for x in v[1 + len(FIELDS["v"])::w] if x >= 0]
        if cpu:
            x = top.setdefault(obj, [0, 0])
            x[0], x[1] = max(x[0], *cpu), x[1] + 1
    put_setting(s, "live_big", {"at": t.isoformat(), "v": {k: x[0] for k, x in top.items() if x[0] < 200 and x[1] >= 5}})


# ---------- what to look at

class Alerts:
    """The open alerts of one source, for one look: on() for what is there now, end() for the rest."""

    def __init__(self, s, src: str, by: str, t: dt.datetime):
        self.s, self.src, self.by, self.t = s, src, by, t
        self.open = {a.key: a for a in s.scalars(select(LiveAlert).where(LiveAlert.src == src, LiveAlert.ended.is_(None)))}
        self.here: set[str] = set()
        self.told: list[tuple[str, LiveAlert]] = []

    def on(self, key: str, kind: str, sev: str, title: str, more: str = "", first: dt.datetime | None = None, meta: dict | None = None, **where) -> LiveAlert:
        """This is there now: a new alert, or the same one a minute later. where: cl, obj, name, env."""
        key = key[:200]
        a = self.open.get(key)
        self.here.add(key)
        if a is None:
            a = LiveAlert(src=self.src, key=key, by=self.by, kind=kind, sev=sev, title=title[:300], first=first or self.t, last=self.t, seen_by="", meta={})
            self.s.add(a)
            self.open[key] = a
            self.told.append(("begins", a))
        elif sev == "crit" and a.sev != "crit":
            self.told.append(("is critical now", a))
        a.sev, a.title, a.more, a.last = sev, title[:300], more[:2000], self.t
        for k, v in where.items():
            setattr(a, k, str(v or "")[:{"name": 253, "obj": 140, "env": 40, "cl": 32}[k]])
        if meta is not None and meta != a.meta:
            a.meta = meta
        return a

    def end(self, *kinds: str) -> None:
        """What was not seen this time is over."""
        for k, a in list(self.open.items()):
            if a.kind in kinds and k not in self.here:
                a.ended = self.t
                self.told.append(("is over", a))
                del self.open[k]

    def tell(self) -> None:
        """Syslog: once when it begins, once when it ends. Not in Activity, which is about what people do."""
        for how, a in self.told:
            if a.sev in ("crit", "warn"):
                action = "Alert over" if how == "is over" else "Critical alert" if a.sev == "crit" else "Warning alert"
                self.s.info.setdefault("syslog", []).append((now(), "", "", action, a.name or a.title[:200], f"{a.by}: {a.title}" + (f". {a.more}" if a.more else "")))


def level(value: float | None, rule: list, was: str = "") -> str:
    """crit, warn or nothing for a number. One that is a warning already stays one until it is 3 below: it does not come and go each minute."""
    if value is None or value < 0:
        return ""
    calm = min(3, rule[0] * 0.1)
    if rule[1] and value >= rule[1] - (calm if was == "crit" else 0):
        return "crit"
    return "warn" if value >= rule[0] - (calm if was else 0) else ""


class Held:
    """What is above its limit, and since when: an alert is for what lasts."""

    def __init__(self, was: dict, t: dt.datetime):
        self.was, self.t, self.now = was, t, {}

    def level(self, key: str, value: float | None, rule: list) -> tuple[str, dt.datetime | None]:
        """(crit, warn or nothing; since when) for a number that stayed above its limit long enough."""
        lv, since = self.was.get(key) or ["", None]
        got = level(value, rule, lv)
        if not got:
            return "", None
        since = when(since) or self.t
        self.now[key] = [got, since.isoformat(timespec="seconds")]
        return (got, since) if self.t - since >= dt.timedelta(minutes=rule[2]) - SLACK else ("", None)


def pc_(x: int | float) -> str:
    """Thousandths in words: 914 is 91%."""
    return f"{int(x / 10 + 0.5)}%"


def size_(b: float) -> str:
    """Bytes in words."""
    for u, n in (("TB", 1 << 40), ("GB", 1 << 30), ("MB", 1 << 20)):
        if b >= n:
            return f"{b / n:.1f} {u}".replace(".0 ", " ")
    return "0 GB"


def _loads(al: Alerts, held: Held, job: Job, seen: Seen) -> None:
    """The hosts, the datastores and the disks of the clusters above their limit."""
    by_id = {x["id"]: x for x in job.clusters.values()}
    for cid, c in seen.clusters.items():
        cl, r = by_id.get(cid) or {}, rules_of(job.cfg, cid)
        env = cl.get("env", "")
        whole_cl = {"cl": cid, "obj": f"c:{cid}", "name": cl.get("name", ""), "env": env}
        if (c.get("state") or [""])[0] in ("bad", "warn"):
            al.on(f"c:{cid}:state", "load", "crit" if c["state"][0] == "bad" else "warn", f"{cl.get('name', '')}: {c['state'][1]}", **whole_cl)
        for h in c.get("hosts") or []:
            st, where = h.get("state") or [""], {"cl": cid, "obj": f"h:{cid}:{h['id']}", "name": h["n"], "env": env}
            if st[0] == "bad":
                al.on(f"h:{h['id']}:state", "load", "crit", f"{h['n']}: {st[1]}", cl.get("name", ""), **where)
            for k, rule, word in (("cpu", "hostCpu", "CPU"), ("mem", "hostMem", "memory")):
                v = h.get(k)
                lv, since = held.level(f"h:{h['id']}:{k}", None if v is None or v < 0 else v / 10, r[rule])
                if lv:
                    al.on(f"h:{h['id']}:{k}", "load", lv, f"{h['n']} uses {pc_(v)} of its {word}", f"More than {r[rule][0]}%, on {cl.get('name', '')}", first=since, **where)
        sto = (c.get("now") or {}).get("sto")
        lv, since = held.level(f"c:{cid}:sto", None if sto is None or sto < 0 else sto / 10, r["store"])
        if lv:
            al.on(f"c:{cid}:sto", "load", lv, f"The disks of {cl.get('name', '')} are {pc_(sto)} full", "On the Nutanix disks, with the copies", first=since, **whole_cl)
    for d in seen.stores or []:
        on = [x for x in d["on"] if x in by_id] or [""]
        cl = by_id.get(on[0]) or {}
        where = {"cl": on[0], "obj": f"s:{job.id}:{d['id']}", "name": d["name"], "env": cl.get("env", "")}
        names = ", ".join(sorted(by_id[x]["name"] for x in on if x)) or d.get("host", "")
        if not d["ok"]:
            al.on(f"s:{d['id']}:reach", "store", "crit", f"{job.name} cannot reach the datastore {d['name']}", names, **where)
            continue
        lv, since = held.level(f"s:{d['id']}", d["pct"] / 10, rules_of(job.cfg, on[0])["store"])
        if lv:
            room = f"{size_(d['free'])} free of {size_(d['size'])}" + (f", on {names}" if names else "")
            al.on(f"s:{d['id']}", "store", lv, f"The datastore {d['name']} is {pc_(d['pct'])} full", room, first=since, **where)


def vm_says(v: list, rules: dict, held: Held, ref: str) -> list[tuple[str, str, dt.datetime]]:
    """What is not well in a VM: [(lat, ready, back, cpu, mem or drop; crit or warn; since)], the most telling first."""
    x = dict(zip(FIELDS["v"], v, strict=True))
    out = []
    for k in VM_WORDS:
        n = x[k]
        val = None if n < 0 or (k == "lat" and 0 <= x["iops"] < QUIET_IOPS) else n / 1000 if k == "lat" else n / 10 if k in ("ready", "cpu", "mem") else n
        lv, since = held.level(f"{ref}:{k}", val, rules[VM_RULE[k]])
        if lv:
            out.append((k, lv, since))
    return out


def vm_text(k: str, v: list) -> str:
    """The number behind it, in words."""
    x = dict(zip(FIELDS["v"], v, strict=True))
    return {"lat": f"Its disks answer in {x['lat'] / 1000:.0f} ms", "ready": f"It waits for a processor {x['ready'] / 10:.0f}% of the time",
            "back": f"Its host took {size_(x['back'] * (1 << 20))} back",
            "cpu": f"It uses {pc_(x['cpu'])} of its CPU", "mem": f"It uses {pc_(x['mem'])} of its memory", "drop": f"{x['drop']} packets lost each minute"}[k]


def _vm_loads(al: Alerts, held: Held, job: Job, seen: Seen) -> dict[str, list]:
    say = {}
    known = {x[0]: x for x in job.vms.values()}
    for ref, v in seen.vms.items():
        _r, vm, cl, env = known[ref]
        got = vm_says(v, rules_of(job.cfg, cl), held, ref)
        if not got:
            continue
        say[ref] = [k for k, _lv, _t in got]
        k, lv, since = got[0]
        al.on(ref, "vm", "crit" if any(x[1] == "crit" for x in got) else lv, f"{vm['n']}: {VM_WORDS[k] if k == 'cpu' else VM_WORDS[k].lower()}", ". ".join(vm_text(x[0], v) for x in got),
              first=min(x[2] for x in got), meta={"k": [x[0] for x in got]}, cl=cl, obj=ref, name=vm["n"], env=env)
    return say


# ---------- one source, now

_busy = threading.Lock()


def job_of(s, e: Element, t: dt.datetime, cfg: dict) -> Job:
    """Everything a look at this source needs."""
    from . import prism
    from .approval import vm_env
    from .automation import _account

    way = way_of(e)
    c = (e.meta or {}).get(way) or {}
    if way == "hycu":
        login, password = _account(s, {"acc": c.get("acc", ""), "env": c.get("env", ""), "name": "HYCU"})
    else:
        login, password = (prism if way == "prism" else vcenter).credentials(s, c)
    job = Job(e.id, way, e.name, c["url"], login, password, web.published_cas(s), t, cfg, prism.at_a_time(c), get_setting(s, state_key(e.id), {}) or {}, more=dict(c))
    if way == "vc":
        job.more["known"] = [{"id": x["id"]} for x in (get_setting(s, vcenter.inv_key(e), {}) or {}).get("clusters") or []]
    kept = vmlists.every(s)
    rows = list(s.scalars(select(Element).where(Element.kind.in_((*prism.NX_KINDS, "VMware cluster")))))
    live_vc = {x.id for x in s.scalars(select(Element).where(Element.kind == "vCenter")) if way_of(x) and x.id not in cfg["off"]}
    for x in rows:
        m = x.meta or {}
        esx = x.kind in ("Nutanix ESXi cluster", "VMware cluster")
        one = {"id": x.id, "name": x.name, "env": x.env or "", "esx": esx, "vc": esx and m.get("vc") in live_vc}
        ext = ""
        if way == "prism" and m.get("pc") == e.id:
            ext = m.get("ext") or ""
        elif way == "vc" and m.get("vc") == e.id:
            at = vcenter.cluster_in(s, x)
            ext = at[2]["id"] if at else ""
            for d in at[2].get("ds") or [] if at else []:
                job.stores.setdefault(d.get("id", ""), []).append(x.id)
        elif way == "hycu":
            ext = x.id
        if not ext:
            continue
        job.clusters[ext] = one
        for ref, v in kept[x.id].rows if x.id in kept else ():
            i = str(v.get("id") or v["n"])
            job.vms[i] = (ref, v, x.id, vm_env(x, v))
            k = (x.id, v["n"].lower())
            job.names[k] = "" if k in job.names else i
    return job


def looker(way: str):
    """The module that asks this kind of source."""
    from . import hycu, livepc, livevc
    return {"prism": livepc, "vc": livevc, "hycu": hycu}[way]


def _one(eid: str, t: dt.datetime, force: bool = False) -> bool:
    """One source, now: claimed first, so that a second server of IT Factory does not ask it too."""
    with db.session() as s:
        s.execute(text("SELECT pg_advisory_xact_lock(7061208, hashtext(:k))"), {"k": eid})
        e, was, cfg = s.get(Element, eid), get_setting(s, state_key(eid), {}) or {}, config(s)
        last = when(was.get("claim"))
        if e is None or not way_of(e) or (not force and last is not None and last > t - dt.timedelta(seconds=50)):
            return False
        put_setting(s, state_key(eid), {**was, "claim": t.isoformat()})
        try:
            job, why = job_of(s, e, t, cfg), ""
        except Refused as x:
            job, why = None, str(x)
        s.commit()
        name, by = e.name, BY[way_of(e)]
    seen, begun = None, time.monotonic()
    if job is not None:
        try:
            seen = looker(job.way).look(job)
        except Refused as x:
            why = str(x)
        except Exception as x:  # noqa: BLE001  one source never stops the others, and its page says what happened
            log.exception("Live monitoring of %s", name)
            why = f"IT Factory could not read what it said: {x.__class__.__name__}"
    took = round(time.monotonic() - begun, 1)
    with db.session() as s:
        if s.get(Element, eid) is None:
            return False
        s.execute(text("SELECT pg_advisory_xact_lock(7061208, hashtext(:k))"), {"k": eid})
        al = Alerts(s, eid, by, t)
        if seen is None:
            since = when(was.get("errAt")) if was.get("err") else t
            put_setting(s, state_key(eid), {**was, "claim": t.isoformat(), "err": why[:300], "errAt": since.isoformat(timespec="seconds")})
            if t - since >= dt.timedelta(minutes=3) - SLACK:
                al.on("source", "source", "crit" if t - since >= dt.timedelta(minutes=15) else "warn", f"{name} does not answer to live monitoring", why[:500], first=since, name=name)
        else:
            keep(s, job, seen, al, took)
        al.tell()
        s.commit()
    return not why


def keep(s, job: Job, seen: Seen, al: Alerts, took: float = 0) -> None:
    """Keep one look: the numbers, what to look at, what happened, and the last state."""
    t, was = job.t, job.was
    add_points(s, seen.points)
    held = Held(was.get("above") or {}, t)
    al.end("source")
    if seen.said is not None:
        for x in seen.said:
            env = next((c["env"] for c in job.clusters.values() if c["id"] == x.get("cl")), "")
            hit = next((v for v in job.vms.values() if v[0] == x.get("obj")), None) if str(x.get("obj", "")).startswith("v:") else None
            al.on("said:" + x["key"], "said", x["sev"], x["title"], x.get("text", ""), first=x.get("at"), meta={"ack": True} if x.get("ack") else {},
                  cl=x.get("cl", ""), obj=x.get("obj", ""), name=x.get("name", ""), env=hit[3] if hit else env)
        if seen.whole:
            al.end("said")
    clusters = dict(was.get("cl") or {})
    if seen.clusters:
        for cid, c in seen.clusters.items():  # the hosts keep their numbers of the last time when only their state was asked
            old = {h["id"]: h for h in (clusters.get(cid) or {}).get("hosts") or []}
            for h in c.get("hosts") or []:
                for k in ("cpu", "mem", "lat"):
                    if h.get(k) is None and old.get(h["id"], {}).get(k) is not None:
                        h[k] = old[h["id"]][k]
            c["now"] = {**((clusters.get(cid) or {}).get("now") or {}), **(c.get("now") or {})}
        clusters = {k: v for k, v in clusters.items() if any(x["id"] == k for x in job.clusters.values())} | seen.clusters
    if seen.clusters or seen.stores is not None:
        _loads(al, held, job, seen)
        al.end("load", *(["store"] if seen.stores is not None else []))
    else:
        held.now |= {k: v for k, v in held.was.items() if not k.startswith("v:")}
    if seen.vms is not None:
        say = _vm_loads(al, held, job, seen)
        al.end("vm")
        put_setting(s, vms_key(job.id), {"at": t.isoformat(timespec="seconds"), "v": seen.vms, "say": say})
    else:
        held.now |= {k: v for k, v in held.was.items() if k.startswith("v:")}
    if job.way == "hycu" and seen.backup is not None:
        from . import hycu
        hycu.alerts(s, job, seen, al)
    for i in range(0, len(seen.events), 500):
        rows = [{"src": job.id, "ext": str(x["ext"])[:80], "at": x["at"], "by": al.by, "what": x["what"][:300], "more": x.get("text", "")[:2000],
                 "who": x.get("who", "")[:200],
                 "name": x.get("name", "")[:253], "obj": x.get("obj", "")[:140], "cl": x.get("cl", ""), "sev": x.get("sev", "")} for x in seen.events[i:i + 500]]
        s.execute(insert(LiveEvent).values(rows).on_conflict_do_nothing())
    calls = [*(was.get("calls") or [])[-9:], seen.calls]
    put_setting(s, state_key(job.id), {k: v for k, v in was.items() if k not in ("err", "errAt")} | seen.at | {
        "claim": t.isoformat(), "at": t.isoformat(timespec="seconds"), "took": took, "calls": calls, "above": held.now,
        "cur": {**(was.get("cur") or {}), **seen.cur},
        "ways": {**(was.get("ways") or {}), **seen.ways}, "no": seen.no, "cl": clusters}
        | ({"side": {k: {**((was.get("side") or {}).get(k) or {}), **v} for k, v in seen.side.items()}} if seen.side else {})
        | ({"stores": seen.stores} if seen.stores is not None else {}) | ({"backup": seen.backup} if seen.backup is not None else {}))


def read_all(t: dt.datetime | None = None, force: bool = False) -> int:
    """Each source once, side by side."""
    from . import red
    t = t or now()
    with db.session() as s:
        cfg = config(s)
        if not cfg["on"] or red.closed_all(s):
            return 0
        ids = [e.id for e in sources(s) if e.id not in cfg["off"]]
        _gone(s, ids, t)
        s.commit()
    with ThreadPoolExecutor(max_workers=6) as pool:
        n = sum(pool.map(lambda i: _safe(i, t, force), ids))
    with db.session() as s:
        roll(s, t)
        s.commit()
    return n


def _gone(s, ids: list[str], t: dt.datetime) -> None:
    """A source that is not read any more has nothing open."""
    for a in s.scalars(select(LiveAlert).where(LiveAlert.ended.is_(None), LiveAlert.src.not_in(ids))):
        a.ended = t


def _safe(eid: str, t: dt.datetime, force: bool = False) -> bool:
    try:
        return _one(eid, t, force)
    except Exception:  # noqa: BLE001  one source never stops the others; the next minute tries again
        log.exception("Live monitoring")
        return False


def _quiet() -> None:
    try:
        read_all()
    except Exception:  # noqa: BLE001  a database that is moving, or down: the next minute tries again
        log.debug("Live monitoring", exc_info=True)
    finally:
        _busy.release()


def tick() -> None:
    """Each minute, in a thread of its own: a source that does not answer holds nothing else."""
    if _busy.acquire(blocking=False):
        threading.Thread(target=_quiet, name="live", daemon=True).start()


def metrics(s) -> list[tuple]:
    """For /metrics: (name, words, [(labels, value)])."""
    cfg = config(s)
    out = [("itfactory_live_enabled", "1 when live monitoring runs.", [({}, int(cfg["on"]))])]
    if not cfg["on"]:
        return out
    src = [(e, get_setting(s, state_key(e.id), {}) or {}) for e in sources(s) if e.id not in cfg["off"]]
    names = dict(s.execute(select(Element.id, Element.name)).all())
    out.append(("itfactory_live_source_up", "1 when the source answered its last look.", [({"source": e.name, "kind": BY[way_of(e)]}, int(bool(x.get("at")) and not x.get("err"))) for e, x in src]))
    by = (LiveAlert.sev, LiveAlert.by, LiveAlert.env)
    n = s.execute(select(*by, func.count()).where(LiveAlert.ended.is_(None)).group_by(*by).order_by(*by)).all()
    said = {"crit": "critical", "warn": "warning"}
    out.append(("itfactory_live_alerts", "Open alerts, by severity, source and environment.", [({"severity": said.get(a, a), "from": b, "environment": c}, k) for a, b, c, k in n]))
    for f, name, words, by in (("cpu", "cpu_ratio", "CPU used, 0 to 1", 1000), ("mem", "memory_ratio", "memory used, 0 to 1", 1000),
                               ("lat", "disk_latency_seconds", "how long its disks take to answer", 1e6), ("iops", "iops", "reads and writes a second", 1)):
        rows = {names[cid]: c["now"][f] / by for _e, x in src for cid, c in (x.get("cl") or {}).items() if cid in names and (c.get("now") or {}).get(f, -1) >= 0}
        out.append((f"itfactory_live_cluster_{name}", f"Each cluster: {words}.", [({"cluster": k}, round(v, 6)) for k, v in sorted(rows.items())]))
    return out


@contextlib.contextmanager
def part(seen: Seen, name: str):
    """A part of a look that a source may refuse: the others go on, and the page says which one is missing."""
    try:
        yield
    except Refused as x:
        seen.no[name] = str(x)[:300]
