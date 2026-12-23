"""2.7c: live monitoring, what is asked to a vCenter. Reading only, vSphere Web Services API (pyVmomi).

Jerem, 23 December 2026, 22:14: "metrics from vcenter should be taken by vcenter". Each minute: the hosts and the datastores in one call each
(PropertyCollector: only the properties that are needed), the triggered alarms, the events since the last look. Each 5 minutes: every VM in one
call (quickStats), then their counters in lists (PerformanceManager): how long their disks take to answer, what they read, write and send.

The session stays open from one look to the next: opening one each minute would write a sign-in in the events of vCenter each minute.
"""

import contextlib
import datetime as dt
import hashlib
import threading

from . import vcenter
from .live import EACH_VM, Job, Seen, part, when, whole
from .net import Refused

HOST = ["name", "parent", "runtime.connectionState", "runtime.inMaintenanceMode", "summary.hardware", "summary.quickStats"]
VM = ["name", "runtime.host", "runtime.powerState", "runtime.maxCpuUsage", "summary.config.memorySizeMB", "summary.config.instanceUuid", "summary.quickStats"]
AT_ONCE = 50  # VMs in one question on their counters
SAMPLES = 15  # of 20 seconds: the last 5 minutes
# The counters of a VM: ours -> (its name in vCenter, "" for the VM as a whole or "*" for each of its datastores, then added)
COUNT = {"lat": ("datastore.maxTotalLatency.latest", ""), "bw": ("disk.usage.average", ""), "net": ("net.usage.average", ""), "rx": ("net.droppedRx.summation", ""),
         "tx": ("net.droppedTx.summation", ""), "r": ("datastore.numberReadAveraged.average", "*"), "w": ("datastore.numberWriteAveraged.average", "*")}
DISK = {"rl": "virtualDisk.totalReadLatency.average", "wl": "virtualDisk.totalWriteLatency.average", "r": "virtualDisk.numberReadAveraged.average", "w": "virtualDisk.numberWriteAveraged.average"}
# The events worth a line: how bad each one is
EVENTS = {"VmPoweredOnEvent": "", "VmPoweredOffEvent": "", "VmSuspendedEvent": "", "VmGuestShutdownEvent": "", "VmGuestRebootEvent": "", "VmResettingEvent": "", "VmMigratedEvent": "",
          "DrsVmMigratedEvent": "",
          "VmRelocatedEvent": "", "VmCreatedEvent": "", "VmDeployedEvent": "", "VmClonedEvent": "", "VmRegisteredEvent": "", "VmRemovedEvent": "", "VmReconfiguredEvent": "", "VmRenamedEvent": "",
          "VmFailedMigrateEvent": "warn", "VmFailedToPowerOnEvent": "warn", "HostConnectedEvent": "", "HostDisconnectedEvent": "warn", "HostConnectionLostEvent": "crit", "HostAddedEvent": "",
          "HostRemovedEvent": "", "HostShutdownEvent": "warn", "EnteredMaintenanceModeEvent": "", "ExitMaintenanceModeEvent": "", "DasHostFailedEvent": "crit",
          "InsufficientFailoverResourcesEvent": "warn", "DatastoreRemovedOnHostEvent": "", "VmDasBeingResetEvent": "warn"}
EXTRA = {"com.vmware.vc.ha.VmRestartedByHAEvent": "warn", "com.vmware.vc.HA.DasHostFailedEvent": "crit", "esx.problem.storage.apd.start": "crit", "esx.problem.storage.connectivity.lost": "crit",
         "esx.problem.vmfs.nfs.server.disconnect": "crit", "esx.problem.net.connectivity.lost": "crit", "esx.problem.net.redundancy.lost": "warn"}


# ---------- the session

_open: dict[str, tuple] = {}  # a vCenter -> (what it was opened with, how to close it, its content, the types)
_locks: dict[str, threading.Lock] = {}


@contextlib.contextmanager
def session(job: Job):
    """The session kept on this vCenter, opened again when it ended or when its account changed. One question at a time."""
    mark = hashlib.sha256(f"{job.url}\n{job.login}\n{job.password}\n{job.cas}".encode()).hexdigest()
    with _locks.setdefault(job.id, threading.Lock()):
        kept = _open.get(job.id)
        if kept is not None and (kept[0] != mark or not _alive(kept[2])):
            close(job.id)
            kept = None
        if kept is None:
            way = vcenter.connected(job.url, job.login, job.password, job.cas)
            try:
                content, types = way.__enter__()
            except Refused as x:
                raise Refused(str(x)) from None
            kept = _open[job.id] = (mark, way, content, types)
        try:
            yield kept[2], kept[3]
        except Refused:
            raise
        except Exception as x:  # pyVmomi gives many kinds of errors: the next look opens a new session
            close(job.id)
            raise Refused(f"vCenter did not answer to the end: {getattr(x, 'msg', '') or x.__class__.__name__}") from None


def _alive(content) -> bool:
    try:
        return content.sessionManager.currentSession is not None
    except Exception:  # noqa: BLE001  whatever it says, a new session is opened
        return False


def close(sid: str) -> None:
    """End the session kept on a vCenter."""
    kept = _open.pop(sid, None)
    if kept is not None:
        with contextlib.suppress(Exception):
            kept[1].__exit__(None, None, None)


def props(content, types, kind, paths: list[str]) -> list[tuple]:
    """These properties of every object of a kind, in one question: [(the object, {property: value})]. One it may not see is not there."""
    from pyVmomi import vmodl
    q = vmodl.query.PropertyCollector
    view = content.viewManager.CreateContainerView(content.rootFolder, [kind], True)
    try:
        spec = q.FilterSpec(objectSet=[q.ObjectSpec(obj=view, skip=True, selectSet=[q.TraversalSpec(name="all", path="view", skip=False, type=types.view.ContainerView)])],
                            propSet=[q.PropertySpec(type=kind, pathSet=paths, all=False)])
        out, got = [], content.propertyCollector.RetrievePropertiesEx([spec], q.RetrieveOptions(maxObjects=500))
        while got is not None:
            out += [(o.obj, {p.name: p.val for p in o.propSet or []}) for o in got.objects or []]
            got = content.propertyCollector.ContinueRetrievePropertiesEx(got.token) if got.token else None
        return out
    finally:
        view.Destroy()


# ---------- the parts of a look

def _hosts(content, types, job: Job, seen: Seen) -> dict[str, dict]:
    """The hosts, and what their clusters use: vCenter counts what the hosts give together."""
    rows = {}
    for o, p in props(content, types, types.HostSystem, HOST):
        hw, qs = p.get("summary.hardware"), p.get("summary.quickStats")
        on, maint = str(p.get("runtime.connectionState") or ""), bool(p.get("runtime.inMaintenanceMode"))
        mhz = int(hw.cpuMhz or 0) * int(hw.numCpuCores or 0) if hw else 0
        size, cpu, mem = int(getattr(hw, "memorySize", 0) or 0), getattr(qs, "overallCpuUsage", None), getattr(qs, "overallMemoryUsage", None)
        here = on == "connected" and mhz and size and cpu is not None and mem is not None
        state = ["bad", "Does not answer"] if on == "notResponding" else ["bad", "Disconnected"] if on == "disconnected" else ["warn", "In maintenance"] if maint else ["ok", "Running"]
        rows[o._moId] = {"id": o._moId, "n": str(p.get("name") or o._moId)[:120], "cl": getattr(p.get("parent"), "_moId", ""), "mhz": mhz, "size": size, "state": state,
                         "used": [cpu, mem << 20] if here and not maint else None, "cpu": whole(cpu / mhz, 1000) if here else -1, "mem": whole((mem << 20) / size, 1000) if here else -1}
    known = {c["id"] for c in job.more.get("known") or []}  # the clusters of this vCenter, in Components or not: a host with another parent stands alone
    seen.at["alone"] = [{k: h[k] for k in ("id", "n", "cpu", "mem", "state")} for h in rows.values() if h["cl"] not in known and h["cl"] not in job.clusters]
    for ext, cl in job.clusters.items():
        mine = [h for h in rows.values() if h["cl"] == ext]
        if not mine:
            continue
        used = [h for h in mine if h["used"]]
        now = {}
        if used:
            now = {"cpu": whole(sum(h["used"][0] for h in used) / sum(h["mhz"] for h in used), 1000), "mem": whole(sum(h["used"][1] for h in used) / sum(h["size"] for h in used), 1000)}
            seen.points.append((f"c:{cl['id']}", job.t, [now["cpu"], now["mem"], -1, -1, -1, -1]))
        seen.points += [(f"h:{cl['id']}:{h['id']}", job.t, [h["cpu"], h["mem"], -1, -1, -1]) for h in mine if h["cpu"] >= 0]
        seen.clusters[cl["id"]] = {"state": ["ok", "Running"], "now": now, "hosts": sorted(({k: h[k] for k in ("id", "n", "cpu", "mem", "state")} for h in mine), key=lambda h: h["n"].lower())}
    return rows


def _stores(content, types, job: Job, seen: Seen) -> None:
    """The datastores: their room now, a point each quarter of an hour."""
    seen.stores = []
    for o, p in props(content, types, types.Datastore, ["summary"]):
        sm = p.get("summary")
        if sm is None:
            continue
        cap, free, ok = int(sm.capacity or 0), int(sm.freeSpace or 0), sm.accessible is not False
        d = {"id": o._moId, "name": str(sm.name or "")[:120], "ok": ok, "size": cap, "free": free, "pct": whole((cap - free) / cap, 1000) if cap and ok else -1,
             "on": sorted(set(job.stores.get(o._moId, []))), "local": not sm.multipleHostAccess}
        seen.stores.append(d)
        if d["pct"] >= 0 and job.due("stores", dt.timedelta(minutes=15)):
            seen.points.append((f"s:{job.id}:{d['id']}", job.t, [d["pct"], whole((cap - free) / (1 << 30))]))
    seen.stores.sort(key=lambda d: d["name"].lower())
    if job.due("stores", dt.timedelta(minutes=15)):
        seen.at["storesAt"] = job.t.isoformat()


def _vm_of(job: Job, moid: str, uuid: str, name: str, cl: str) -> tuple | None:
    """The VM of IT Factory: by the id of vCenter; else by its uuid; else by its name, when one VM of the cluster has it."""
    hit = job.vms.get(moid) or job.vms.get(uuid)
    return hit if hit is not None else job.vms.get(job.names.get((cl, name.lower()), "") or "-")


def _vms(content, types, job: Job, seen: Seen, hosts: dict) -> dict:
    """The numbers of every VM: quickStats in one question, then their counters."""
    ask, refs = [], {}
    for o, p in props(content, types, types.VirtualMachine, VM):
        h = hosts.get(getattr(p.get("runtime.host"), "_moId", "")) or {}
        cl = (job.clusters.get(h.get("cl", "")) or {}).get("id", "")
        hit = _vm_of(job, o._moId, str(p.get("summary.config.instanceUuid") or ""), str(p.get("name") or ""), cl)
        if hit is None:
            continue
        refs[o._moId] = hit[0]
        qs, top, mem = p.get("summary.quickStats"), p.get("runtime.maxCpuUsage"), p.get("summary.config.memorySizeMB")
        if str(p.get("runtime.powerState")) != "poweredOn" or qs is None:
            continue
        g = lambda k, qs=qs: getattr(qs, k, None)  # noqa: E731
        back = [n for n in (g("balloonedMemory"), g("swappedMemory")) if n is not None and n >= 0]
        v = [whole(g("overallCpuUsage") / top, 1000) if top and g("overallCpuUsage") is not None else -1, whole(g("guestMemoryUsage") / mem, 1000) if mem and g("guestMemoryUsage") is not None else -1,
             -1, -1, -1, -1, whole(g("overallCpuReadiness"), 10), whole(sum(back)) if back else -1, -1]
        ask.append((o, hit[0], v))
    counters = _counters(content, job, seen)
    if counters:
        with part(seen, "counters"):
            for i in range(0, len(ask), AT_ONCE):
                _perf(content, types, counters, ask[i:i + AT_ONCE])
    seen.vms = {ref: v for _o, ref, v in ask}
    seen.points += [(ref, job.t, v) for _o, ref, v in ask]
    seen.at["vmsAt"] = job.t.isoformat()
    return refs


def _counters(content, job: Job, seen: Seen) -> dict[str, int]:
    """The number of each counter in this vCenter: asked once, then remembered."""
    kept = job.was.get("counters")
    if kept:
        return kept
    names = {f"{c.groupInfo.key}.{c.nameInfo.key}.{c.rollupType}": int(c.key) for c in content.perfManager.perfCounter or []}
    want = {**{k: v[0] for k, v in COUNT.items()}, **{"disk:" + k: v for k, v in DISK.items()}}
    out = {k: names[v] for k, v in want.items() if v in names}
    seen.at["counters"] = out
    return out


def _query(content, types, vms: list, ids: list[tuple[int, str]], samples: int) -> list:
    pm = types.PerformanceManager
    mids = [pm.MetricId(counterId=i, instance=inst) for i, inst in ids]
    try:
        return content.perfManager.QueryPerf([pm.QuerySpec(entity=o, metricId=mids, intervalId=20, maxSample=samples, format="normal") for o in vms]) or []
    except Exception as x:  # noqa: BLE001  too many at once for this vCenter, or a VM that left meanwhile
        if len(vms) == 1:
            return []
        if len(vms) <= 4 and not getattr(x, "msg", ""):
            raise Refused(f"vCenter refused the counters of the VMs: {x.__class__.__name__}") from None
        half = len(vms) // 2
        return _query(content, types, vms[:half], ids, samples) + _query(content, types, vms[half:], ids, samples)


def _mean(xs: list) -> float | None:
    xs = [x for x in xs or [] if x is not None and x >= 0]
    return sum(xs) / len(xs) if xs else None


def _perf(content, types, counters: dict, ask: list[tuple]) -> None:
    """The counters of a few VMs, added to their numbers."""
    by = {n: k for k, n in counters.items() if k in COUNT}
    rows = {o._moId: v for o, _ref, v in ask}
    for m in _query(content, types, [o for o, _r, _v in ask], [(counters[k], COUNT[k][1]) for k in COUNT if k in counters], SAMPLES):
        x: dict[str, float] = {}
        for ser in m.value or []:
            k = by.get(int(ser.id.counterId))
            if k is None:
                continue
            n = sum(v for v in ser.value or [] if v and v > 0) if k in ("rx", "tx") else _mean(ser.value)
            if n is not None:
                x[k] = x.get(k, 0) + n
        v = rows.get(m.entity._moId)
        if v is not None:
            v[2], v[4], v[5] = whole(x.get("lat"), 1000), whole(x.get("bw")), whole(x.get("net"))
            v[3] = whole(x.get("r", 0) + x.get("w", 0)) if "r" in x or "w" in x else -1
            v[8] = whole((x.get("rx", 0) + x.get("tx", 0)) * 3 / SAMPLES) if "rx" in x or "tx" in x else -1  # 3 samples a minute


def _alarms(content, job: Job, seen: Seen, names: dict[str, str], refs: dict[str, str]) -> None:
    """The alarms that are on now: red is critical, yellow a warning."""
    known = dict(job.was.get("alarmNames") or {})
    seen.said = []
    for a in content.rootFolder.triggeredAlarmState or []:
        if str(a.overallStatus) not in ("red", "yellow"):
            continue
        i, on = a.alarm._moId, a.entity._moId
        if i not in known:
            known[i] = str(getattr(a.alarm.info, "name", "") or "An alarm")[:200]
        name = names.get(on)
        if name is None:
            try:
                name = str(a.entity.name)
            except Exception:  # noqa: BLE001  the alarm counts more than its name
                name = ""
        cl = job.clusters.get(on) or {}
        seen.said.append({"key": f"{i}:{on}", "sev": "crit" if str(a.overallStatus) == "red" else "warn", "title": f"{name}: {known[i]}" if name else known[i], "text": "An alarm of vCenter",
                          "at": when(a.time), "ack": bool(a.acknowledged), "name": name, "obj": refs.get(on, ""), "cl": cl.get("id") or names.get("cl:" + on, "")})
    seen.at["alarmNames"] = known


def _events(content, types, job: Job, seen: Seen, names: dict[str, str]) -> None:
    """What happened since the last look."""
    last = job.since("events", dt.timedelta(hours=1))
    after = types.event.EventFilterSpec.ByTime(beginTime=last + dt.timedelta(milliseconds=1))
    spec = types.event.EventFilterSpec(time=after, eventTypeId=["vim.event." + k for k in EVENTS] + list(EXTRA))
    for e in content.eventManager.QueryEvents(spec) or []:
        at = when(e.createdTime)
        if at is None or at <= last:
            continue
        kind = getattr(e, "eventTypeId", None) or e.__class__.__name__.rsplit(".", 1)[-1]
        vm, cl = getattr(getattr(e, "vm", None), "vm", None), getattr(getattr(e, "computeResource", None), "computeResource", None)
        name = str(getattr(getattr(e, "vm", None), "name", "") or getattr(getattr(e, "host", None), "name", "") or "")
        cid = (job.clusters.get(getattr(cl, "_moId", "")) or {}).get("id", "")
        hit = _vm_of(job, getattr(vm, "_moId", ""), "", name, cid) if vm is not None else None
        seen.cur["events"] = max(seen.cur.get("events", ""), at.isoformat())
        what = " ".join(str(getattr(e, "fullFormattedMessage", "") or kind).split())
        seen.events.append({"ext": f"{e.key}:{int(at.timestamp())}", "at": at, "what": what, "who": str(getattr(e, "userName", "") or ""), "name": name,
                            "obj": hit[0] if hit else "", "cl": cid or (hit[2] if hit else ""), "sev": EVENTS.get(kind, EXTRA.get(kind, ""))})


def look(job: Job) -> Seen:
    """One look at a vCenter."""
    seen = Seen()
    with session(job) as (content, types):
        n = 4
        hosts = _hosts(content, types, job, seen)
        with part(seen, "stores"):
            _stores(content, types, job, seen)
        names = {h["id"]: h["n"] for h in hosts.values()} | {d["id"]: d["name"] for d in seen.stores or []} | {k: c["name"] for k, c in job.clusters.items()}
        names |= {"cl:" + h["id"]: (job.clusters.get(h["cl"]) or {}).get("id", "") for h in hosts.values()}
        refs: dict[str, str] = dict(job.was.get("refs") or {})
        if job.due("vms", EACH_VM):
            refs = _vms(content, types, job, seen, hosts)
            seen.at["refs"] = refs
            n += 1 + -(-len(seen.vms or {}) // AT_ONCE)
        by_ref = {x[0]: x[1]["n"] for x in job.vms.values()}
        _alarms(content, job, seen, names | {k: by_ref.get(r, "") for k, r in refs.items()}, refs)
        _events(content, types, job, seen, names)
        seen.calls = n
    return seen


def one(job: Job, ref: str, disks: bool = True) -> dict:
    """One VM, now, for its open page: its numbers, and those of each of its disks."""
    moid = next((k for k, r in (job.was.get("refs") or {}).items() if r == ref), "")
    if not moid:
        raise Refused("vCenter has not shown this VM to live monitoring yet: wait for the next look at the VMs, within 5 minutes.")
    seen, out = Seen(), {"v": None, "disks": []}
    with session(job) as (content, types):
        o = types.VirtualMachine(moid, content.rootFolder._stub)
        sm, rt = o.summary, o.runtime
        qs, top, mem = sm.quickStats, rt.maxCpuUsage, sm.config.memorySizeMB
        if str(rt.powerState) != "poweredOn":
            return out
        g = lambda k: getattr(qs, k, None)  # noqa: E731
        back = [n for n in (g("balloonedMemory"), g("swappedMemory")) if n is not None and n >= 0]
        cpu, use = (whole((g(k) or 0) / most, 1000) if most else -1 for k, most in (("overallCpuUsage", top), ("guestMemoryUsage", mem)))
        v = [cpu, use, -1, -1, -1, -1, whole(g("overallCpuReadiness"), 10), whole(sum(back)) if back else -1, -1]
        counters = _counters(content, job, seen)
        _perf(content, types, counters, [(o, ref, v)])
        out["v"] = v
        if disks:
            by = {counters[k]: k[5:] for k in counters if k.startswith("disk:")}
            rows: dict[str, dict] = {}
            for m in _query(content, types, [o], [(i, "*") for i in by], 3):
                for ser in m.value or []:
                    n = _mean(ser.value)
                    if ser.id.instance and n is not None:
                        rows.setdefault(ser.id.instance, {})[by[int(ser.id.counterId)]] = n
            for name, x in sorted(rows.items()):
                r, w = x.get("r", 0), x.get("w", 0)
                lat = (x.get("rl", 0) * r + x.get("wl", 0) * w) / (r + w) if r + w else max(x.get("rl", 0), x.get("wl", 0))
                out["disks"].append({"n": name, "size": None, "lat": whole(lat, 1000), "iops": whole(r + w)})
    return out
