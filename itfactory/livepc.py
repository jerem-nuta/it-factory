"""2.7c: live monitoring, what is asked to a Prism Central. Reading only, v4 API.

    GET /api/monitoring/v4.0/serviceability/alerts      the open alerts
    GET /api/monitoring/v4.0/serviceability/audits      who changed what, since the last look
    GET /api/monitoring/v4.0/serviceability/events      its events, since the last look
    GET /api/clustermgmt/v4.0/config/clusters, hosts    do they answer, are they in maintenance
    GET /api/clustermgmt/v4.0/stats/clusters/{cluster}               CPU, memory, disks: a point each minute since the last look
    GET /api/clustermgmt/v4.0/stats/clusters/{cluster}/hosts/{host}  the same of each node, each 5 minutes with the points between
    GET /api/vmm/v4.0/ahv/stats/vms (and esxi)          the numbers of every VM, 100 in a call, each 5 minutes

The names of the fields are those of Nutanix's packages ntnx-monitoring-py-client 4.3.3, ntnx-clustermgmt-py-client 4.4.2 and
ntnx-vmm-py-client 4.4.1. A cluster on ESXi whose vCenter is read live has its CPU, its memory and its VMs from vCenter; Prism then gives
how its disks answer (the object p:<cluster>).
"""

import datetime as dt
import re

import httpx

from . import pace, prism, web
from .live import EACH_VM, WAIT, Job, Seen, part, when, whole
from .net import Refused

SAY = "/api/monitoring/v4.0/serviceability/"
STATS = "/api/clustermgmt/v4.0/stats/clusters/"
SEV = {"CRITICAL": "crit", "WARNING": "warn"}
MOST_ALERTS, MOST_LINES = 1000, 500
STEP = 60  # seconds between two points of a cluster or a node
SPAN = 30_000_000  # microseconds a sample of a VM counts its bytes over, when Prism does not say
# The ways to ask the newest first. A Prism Central that refuses one is asked the next, and the one it takes is remembered.
OPEN = ("$filter=isResolved eq false&$orderby=lastUpdatedTime desc", "$filter=isResolved eq false&$orderby=creationTime desc", "$filter=isResolved eq false", "")
NEWEST = ("$filter=creationTime gt {t}&$orderby=creationTime desc", "$orderby=creationTime desc", "$filter=creationTime gt {t}")


def _z(t: dt.datetime) -> str:
    return t.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def said(body) -> str:
    """The words of Prism Central in an answer that refuses, short, in one line: ' Prism Central says: ...', or nothing.

    2.8 (Jerem, 24 December 2026, 21:34: "Not given, vms: Prism Central answered 400 to /api/vmm/v4.0/ahv/stats/vms."): the number alone
    did not say why. The v4 API puts its reason in data.error, one message or several.
    """
    d = body.get("data") if isinstance(body, dict) else None
    err = d.get("error") if isinstance(d, dict) else None
    found: list[str] = []
    for e in err if isinstance(err, list) else [err] if isinstance(err, dict) else []:
        if isinstance(e, dict):
            found += [str(e["message"])] if e.get("message") else []
            found += [str(v.get("message")) for v in e.get("validationErrorMessages") or [] if isinstance(v, dict) and v.get("message")]
    if not found and isinstance(body, dict) and isinstance(body.get("message"), str):
        found = [body["message"]]
    text = " ".join(" ".join(found).split())[:300]
    return f" Prism Central says: {text}" if text else ""


def pages(get, path: str, q: str, most: int, stop=None) -> tuple[list[dict], bool]:
    """A list, 100 at a time: (its rows, whether it is whole). stop(row): from this row on, it is known already."""
    out, page = [], 0
    while True:
        st, body = get(f"{path}?{q}{'&' if q else ''}$page={page}&$limit=100")
        if st != 200:
            if page:
                return out, False
            raise Refused(f"Prism Central answered {st} to {path}.{said(body)}" if st else f"Prism Central did not answer to {path}.")
        rows = [x for x in body.get("data") or [] if isinstance(x, dict)]
        for x in rows:
            if stop is not None and stop(x):
                return out, True
            out.append(x)
        page += 1
        total = (body.get("metadata") or {}).get("totalAvailableResults")
        if len(rows) < 100 or (isinstance(total, int) and page * 100 >= total):
            return out, True
        if len(out) >= most:
            return out, False


def _ask(get, job: Job, seen: Seen, what: str, ways: tuple, most: int, **more) -> tuple[list[dict], bool]:
    """One of these lists, in the way this Prism Central takes."""
    first = min(int((job.was.get("ways") or {}).get(what) or 0), len(ways) - 1)
    for i in range(first, len(ways)):
        try:
            got = pages(get, SAY + what, ways[i].format(t=_z(job.since(what, dt.timedelta(hours=1)))), most, **more)
            seen.ways[what] = i
            return got
        except Refused as x:
            if i == len(ways) - 1 or "answered 40" not in str(x) or "answered 401" in str(x) or "answered 403" in str(x):
                raise
    raise AssertionError  # the last way returned or raised


def words(x: dict, k: str) -> str:
    """A text of Prism with its parameters in their place: "Disk {disk_id} is..." says which disk."""
    out = str(x.get(k) or "")
    if "{" in out:
        vals = {}
        for p in x.get("parameters") or []:
            v = (p or {}).get("paramValue")
            v = next((v[k2] for k2 in ("stringValue", "intValue", "doubleValue", "floatValue", "boolValue", "value") if k2 in v), None) if isinstance(v, dict) else v
            if v is not None:
                vals[str(p.get("paramName") or "").lower()] = str(v)
        out = re.sub(r"\$?\{([^{}]+)\}", lambda m: vals.get(m[1].strip().lower(), m[0]), out)
    return " ".join(out.split())


def _where(job: Job, x: dict) -> dict:
    """What a line of Prism is about: the VM, else the cluster."""
    src = x.get("sourceEntity") or {}
    ext, name = str(src.get("extId") or ""), str(src.get("name") or "")
    cid = str(x.get("originatingClusterUUID") or x.get("sourceClusterUUID") or x.get("clusterUUID") or (x.get("clusterReference") or {}).get("extId") or "")
    if ext in job.vms:
        ref, v, cl, _env = job.vms[ext]
        return {"obj": ref, "name": v["n"], "cl": cl}
    cl = job.clusters.get(cid) or job.clusters.get(ext) or {}
    return {"obj": "", "name": name or cl.get("name") or str(x.get("clusterName") or ""), "cl": cl.get("id", "")}


def _alerts(get, job: Job, seen: Seen) -> None:
    rows, seen.whole = _ask(get, job, seen, "alerts", OPEN, MOST_ALERTS)
    seen.said = []
    for x in rows:
        sev = SEV.get(str(x.get("severity") or "").upper())
        if x.get("isResolved") or not x.get("extId") or sev is None:  # an information is not something to look at
            continue
        where = _where(job, x)
        name = str(x.get("clusterName") or "") or next((c["name"] for c in job.clusters.values() if c["id"] == where["cl"]), "")
        title = words(x, "title") or words(x, "name") or words(x, "alertType") or "An alert"
        said = words(x, "message")
        seen.said.append({"key": str(x["extId"]), "sev": sev, "title": title, "text": said if said != title else "", "at": when(x.get("creationTime")), "ack": bool(x.get("isAcknowledged"))}
                         | where | {"name": where["name"] or name})


def _lines(get, job: Job, seen: Seen, what: str) -> None:
    """The audits or the events since the last look."""
    last = job.since(what, dt.timedelta(hours=1))
    rows, _all = _ask(get, job, seen, what, NEWEST, MOST_LINES, stop=lambda x: (when(x.get("creationTime")) or last) <= last)
    for x in rows:
        at = when(x.get("creationTime"))
        if at is None or not x.get("extId"):
            continue
        seen.cur[what] = max(seen.cur.get(what, ""), at.isoformat())
        title, said = words(x, "title"), words(x, "message")
        who = (x.get("userReference") or {}).get("name") or ""
        bad = what == "audits" and str(x.get("status") or "").upper() == "FAILED"
        seen.events.append({"ext": x["extId"], "at": at, "what": said or title or str(x.get("auditType") or x.get("eventType") or "Something changed"), "text": title if said and title != said else "",
                            "who": str(who), "sev": "warn" if bad else ""} | _where(job, x))


def series(data: dict, names: dict[str, tuple]) -> dict[dt.datetime, dict]:
    """The points of a v4 statistic, {metric: [{"value", "timestamp"}]}, by minute. names: our name -> the metrics that say it, the first one that does."""
    out: dict[dt.datetime, dict] = {}
    for k, metrics in names.items():
        for m in metrics:
            pts = data.get(m)
            got = False
            for x in pts if isinstance(pts, list) else []:
                at, v = when(x.get("timestamp")), x.get("value")
                if at is not None and isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0:
                    out.setdefault(at.replace(second=0, microsecond=0), {})[k] = v
                    got = True
            if got:
                break
    return out


LOAD = {"cpu": ("hypervisorCpuUsagePpm",), "hz": ("cpuUsageHz",), "hzAll": ("cpuCapacityHz",), "mem": ("aggregateHypervisorMemoryUsagePpm", "overallMemoryUsagePpm"),
        "memUsed": ("overallMemoryUsageBytes",), "memAll": ("memoryCapacityBytes",), "lat": ("controllerAvgIoLatencyUsecs",), "iops": ("controllerNumIops",),
        "bw": ("ioBandwidthKbps",), "sto": ("storageUsageBytes",), "stoAll": ("storageCapacityBytes",)}


def _values(p: dict) -> dict:
    """A point of a cluster or a node, as live.FIELDS writes it."""
    share = lambda a, b: whole(p[a] / p[b], 1000) if p.get(a) is not None and p.get(b) else -1  # noqa: E731
    return {"cpu": whole(p["cpu"], 0.001) if "cpu" in p else share("hz", "hzAll"), "mem": whole(p["mem"], 0.001) if "mem" in p else share("memUsed", "memAll"),
            "lat": whole(p.get("lat")), "iops": whole(p.get("iops")), "bw": whole(p.get("bw")), "sto": share("sto", "stoAll")}


def _numbers(get, path: str, start: dt.datetime, end: dt.datetime) -> list[tuple[dt.datetime, dict]]:
    """The points of a cluster or a node between two moments; empty when it does not say."""
    st, body = get(f"{path}?$startTime={_z(start)}&$endTime={_z(end)}&$samplingInterval={STEP}&$statType=AVG")
    if st != 200:
        raise Refused(f"Prism Central answered {st} to {path}." if st else f"Prism Central did not answer to {path}.")
    data = body.get("data")
    data = (data[0] if data else {}) if isinstance(data, list) else data or {}
    return [(at, _values(p)) for at, p in sorted(series(data, LOAD).items()) if start < at <= end]


def _clusters(get, job: Job, seen: Seen) -> None:
    """The state of the clusters and of their nodes, then their numbers."""
    t, last = job.t, job.was.get("points") or {}
    rows, _all = pages(get, "/api/clustermgmt/v4.0/config/clusters", "", 500)
    here = {str(x.get("extId")): prism.cluster_state(x.get("config") or {}) for x in rows if str(x.get("extId")) in job.clusters}
    hosts, _all = pages(get, "/api/clustermgmt/v4.0/config/hosts", "", 2000)
    for ext, state in here.items():
        cl = job.clusters[ext]
        # the hosts of a cluster on ESXi say their state through their vCenter
        nodes = [{"id": str(h.get("extId")), "n": str(h.get("hostName") or "")[:120], "state": prism.host_state(h), "cpu": None, "mem": None} for h in hosts
                 if str((h.get("cluster") or {}).get("uuid") or (h.get("cluster") or {}).get("extId") or "") == ext]
        if not cl["vc"]:
            seen.clusters[cl["id"]] = {"state": state, "hosts": sorted(nodes, key=lambda h: h["n"].lower())}

    def read(one: tuple) -> None:
        kind, obj, path, put = one
        start = max(when(last.get(obj)) or t - dt.timedelta(minutes=10), t - dt.timedelta(hours=2))
        try:
            pts = _numbers(get, path, start, t)
        except Refused as x:
            seen.no["numbers"] = str(x)[:300]
            return
        n = 6 if kind == "c" else 5
        seen.points += [(obj, at, [p[k] for k in ("cpu", "mem", "lat", "iops", "bw", "sto")[:n]]) for at, p in pts]
        if pts:
            new[obj] = pts[-1][0].isoformat()
            put({k: v for k, v in pts[-1][1].items() if v >= 0})

    new, todo = dict(last), []
    for ext in here:
        cl = job.clusters[ext]
        if cl["vc"]:  # its CPU and its memory come from vCenter; Prism says how its disks answer
            side = seen.more_of(cl["id"])
            todo.append(("c", f"p:{cl['id']}", STATS + ext, side.update))
            continue
        c = seen.clusters[cl["id"]]
        todo.append(("c", f"c:{cl['id']}", STATS + ext, c.setdefault("now", {}).update))
        if job.due("hosts"):
            todo += [("h", f"h:{cl['id']}:{h['id']}", f"{STATS}{ext}/hosts/{h['id']}", h.update) for h in c["hosts"]]
    get.many(read, todo)
    if job.due("hosts"):
        seen.at["hostsAt"] = t.isoformat()
    ids = {job.clusters[ext]["id"] for ext in here}
    seen.at["points"] = {k: v for k, v in new.items() if k.split(":")[1] in ids}


def vm_values(x: dict) -> list[int]:
    """The numbers of a VM as live.FIELDS writes them, from a point of its v4 statistics."""
    g = lambda *names: next((x[n] for n in names if isinstance(x.get(n), (int, float)) and not isinstance(x.get(n), bool) and x[n] >= 0), None)  # noqa: E731
    span = (g("hypervisorTimespanMicros") or SPAN) / 1e6
    rx, tx = g("hypervisorNumReceivedBytes"), g("hypervisorNumTransmittedBytes")
    lost = [n for n in (g("hypervisorNumReceivePacketsDropped"), g("hypervisorNumTransmitPacketsDropped")) if n is not None]
    back = [n for n in (g("memoryBalloonedBytes", "hypervisorMemoryBalloonReclaimedBytes"), g("hostSwapUsedBytes")) if n is not None]
    net = -1 if rx is None and tx is None else whole((rx or 0) + (tx or 0), 1 / 1024 / span)
    return [whole(g("hypervisorCpuUsagePpm"), 0.001), whole(g("guestMemoryUsagePpm", "memoryUsagePpm", "hypervisorMemoryUsagePpm"), 0.001),
            whole(g("controllerAvgIoLatencyMicros", "hypervisorAvgIoLatencyMicros")), whole(g("controllerNumIops", "hypervisorNumIops")),
            whole(g("controllerIoBandwidthKbps", "hypervisorIoBandwidthKbps")), net, whole(g("hypervisorCpuReadyTimePpm"), 0.001),
            whole(sum(back), 1 / (1 << 20)) if back else -1, whole(sum(lost), 60 / span) if lost else -1]


# The numbers vm_values reads, as the v4 API wants them named when it gives nothing without a list: $select=stats/<name>,...
NAMED = ("hypervisorCpuUsagePpm", "guestMemoryUsagePpm", "memoryUsagePpm", "hypervisorMemoryUsagePpm", "controllerAvgIoLatencyMicros", "hypervisorAvgIoLatencyMicros", "controllerNumIops",
         "hypervisorNumIops", "controllerIoBandwidthKbps", "hypervisorIoBandwidthKbps", "hypervisorNumReceivedBytes", "hypervisorNumTransmittedBytes", "hypervisorTimespanMicros",
         "hypervisorCpuReadyTimePpm", "memoryBalloonedBytes", "hypervisorMemoryBalloonReclaimedBytes", "hostSwapUsedBytes", "hypervisorNumReceivePacketsDropped",
         "hypervisorNumTransmitPacketsDropped")  # fmt: skip
SELECTS = ("", "&$select=*", "&$select=" + ",".join("stats/" + n for n in NAMED))  # asked in this order; the one a Prism Central takes is kept (ways.select)


def _q(job: Job, each: int, select: int) -> str:
    end = job.t.replace(second=0, microsecond=0)
    return f"$startTime={_z(end - dt.timedelta(seconds=2 * each))}&$endTime={_z(end)}&$samplingInterval={each}&$statType=AVG" + SELECTS[min(int(select), len(SELECTS) - 1)]


def _newest(x: dict) -> dict:
    """The last point of a VM that says something."""
    pts = [p for p in x.get("stats") or [] if isinstance(p, dict) and any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in p.values())]
    return max(pts, key=lambda p: str(p.get("timestamp") or ""), default={})


def _vms(get, job: Job, seen: Seen) -> None:
    """The numbers of every VM, in lists. Those on ESXi only while no vCenter gives them."""
    got: dict[str, list] = {}
    hyps = {("esxi" if c["esx"] else "ahv") for c in job.clusters.values() if not c["vc"]}
    for hyp in sorted(hyps):
        path, first, rows = f"/api/vmm/v4.0/{hyp}/stats/vms", min(int((job.was.get("ways") or {}).get("select") or 0), len(SELECTS) - 1), []
        for way in range(first, len(SELECTS)):  # some versions give the numbers only when they are asked by name, and some refuse (400) a list that names none
            last = way == len(SELECTS) - 1
            try:
                rows, _whole = pages(get, path, _q(job, 300, way), 20000)
            except Refused as x:
                if last or "answered 400" not in str(x):
                    raise
                continue
            if last or not rows or any(_newest(x) for x in rows):
                if way:
                    seen.ways["select"] = way
                break
        for x in rows:
            hit, p = job.vms.get(str(x.get("extId") or "")), _newest(x)
            if hit is not None and p and hit[1].get("p") != "OFF":
                got[hit[0]] = vm_values(p)
    seen.vms = got
    seen.points += [(ref, job.t, v) for ref, v in got.items()]
    seen.at["vmsAt"] = job.t.isoformat()


def client(job: Job):
    """(the client to close, the calls of this look)."""
    web.check_target(job.url)
    c, auth, base = web.client(job.cas, timeout=20), httpx.BasicAuth(job.login, job.password), job.url.rstrip("/")
    return c, pace.Calls(lambda path, body: prism.fetch(c, base, path, auth, body) if body is not None else prism.fetch(c, base, path, auth), at=job.at, most=WAIT)


def look(job: Job) -> Seen:
    """One look at a Prism Central. What it refuses is said; when it does not answer at all, the look failed."""
    seen = Seen()
    c, get = client(job)
    try:
        with c:
            st, _body = get("/api/clustermgmt/v4.0/config/clusters?$limit=1")
            if st == 401:
                raise Refused("Prism Central refused the user name or the password.")
            if st != 200:
                raise Refused(f"Prism Central answered {st}: the next look asks again." if st else "Prism Central did not answer.")
            with part(seen, "alerts"):
                _alerts(get, job, seen)
            for what in ("audits", "events"):
                with part(seen, what):
                    _lines(get, job, seen, what)
            with part(seen, "clusters"):
                _clusters(get, job, seen)
            if job.due("vms", EACH_VM):
                with part(seen, "vms"):
                    _vms(get, job, seen)
    except httpx.HTTPError as x:
        raise Refused(f"Prism Central cannot be reached. {web.why(x)}") from None
    seen.calls = get.n
    return seen


def one(job: Job, ref: str, disks: bool = True) -> dict:
    """One VM, now, for its open page: its numbers, and those of each of its disks."""
    ext, (_ref, v, _cl, _env) = next((k, x) for k, x in job.vms.items() if x[0] == ref)
    hyp = "esxi" if v.get("h") == "ESXi" else "ahv"
    out: dict = {"v": None, "disks": []}
    c, get = client(job)
    try:
        with c:
            all_ = int((job.was.get("ways") or {}).get("select") or 0)
            st, body = get(f"/api/vmm/v4.0/{hyp}/stats/vms/{ext}?{_q(job, 60, all_)}")
            if st != 200:
                raise Refused(f"Prism Central answered {st}.{said(body)}" if st else "Prism Central did not answer.")
            data = body.get("data")
            p = _newest((data[0] if data else {}) if isinstance(data, list) else data or {})
            out["v"] = vm_values(p) if p else None
            if disks:
                st, body = get(f"/api/vmm/v4.0/{hyp}/config/vms/{ext}")
                rows = [d for d in ((body.get("data") or {}).get("disks") or [] if st == 200 else []) if isinstance(d, dict) and d.get("extId")][:16]
                for d, p in zip(rows, get.many(lambda d: _disk(get, hyp, ext, d["extId"], job, all_), rows), strict=True):
                    a, b = d.get("diskAddress") or {}, d.get("backingInfo") or {}
                    out["disks"].append({"n": f"{str(a.get('busType') or 'disk').lower()}.{a.get('index', '')}".rstrip("."), "size": b.get("diskSizeBytes"),
                                         "lat": whole(p.get("controllerAvgIoLatencyMicros")), "iops": whole(p.get("controllerNumIops"))})
    except httpx.HTTPError as x:
        raise Refused(f"Prism Central cannot be reached. {web.why(x)}") from None
    return out


def _disk(get, hyp: str, vm: str, disk: str, job: Job, all_: int) -> dict:
    st, body = get(f"/api/vmm/v4.0/{hyp}/stats/vms/{vm}/disks/{disk}?{_q(job, 60, all_)}")
    data = body.get("data") if st == 200 else {}
    return _newest((data[0] if data else {}) if isinstance(data, list) else data or {})
