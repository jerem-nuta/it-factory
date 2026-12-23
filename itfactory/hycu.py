"""2.7c: HYCU as monitoring: its jobs, the last good backup of each VM, the VMs with no policy, the room on its targets. Reading only.

Jerem, 23 December 2026, 12:10 ("in backup and replication can you add the capacity to work with hycu, veeam?") and 22:15 ("add also hycu for
that like monitoring tasks"). It is the controller of the lab, never the cloud service. What it answers:

    https://<controller>:8443/rest/v1.0/   jobs, vms, vms/backups, targets, policies, administration/license, administration/controller
    pageSize, pageNumber, orderBy=-<field>, filter=<field><operator><value>, #AFR# for "after", dates in milliseconds
    {"metadata": {"totalEntityCount", "grandTotalEntityCount"}, "entities": [...], "message": {"type": "OK" or "ERROR"}}

It signs in with an API key ("Authorization: Bearer <key>", made in HYCU for a user that only reads), or with a user name and its password. Both
live in the vault. The names of the fields come from HYCU's page "Common REST API parameters" and from public monitoring plugins; they differ
a little from a version to another, so each one is looked for under its known names, and what is not found is shown as not known, never guessed.
"""

import base64
import datetime as dt
import re

import httpx

from . import pace, web
from .live import EACH_BACKUP, WAIT, Alerts, Job, Seen, level, part, size_, when
from .net import Refused

ROOT = "/rest/v1.0/"
GOOD, FAILED = ("OK", "SUCCESS", "SUCCEEDED", "COMPLETED", "DONE"), ("ERROR", "FATAL", "FAILED")
RUNS = ("EXECUTING", "RUNNING", "ACTIVE", "IN_PROGRESS", "STARTED")
WAITS = ("QUEUED", "PENDING", "SCHEDULED", "WAITING")
PAGE, MOST = 1000, 20000
KEPT = dt.timedelta(hours=26)  # the jobs of the last day
KINDS = (("restor", "Restore"), ("archiv", "Archive"), ("copy", "Copy"), ("backup", "Backup"),
         ("snapshot", "Snapshot"), ("valid", "Backup check"), ("synchron", "Synchronization"), ("purge", "Cleaning"))


def pick(x: dict, *names: str):
    """The first of these fields that this version of HYCU has."""
    return next((x[n] for n in names if x.get(n) not in (None, "")), None)


def num(v) -> float | None:
    """A number, or nothing."""
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else None


def ms(v) -> dt.datetime | None:
    """A date of HYCU: milliseconds since 1970, or a text."""
    if num(v) is not None:
        return dt.datetime.fromtimestamp(v / 1000, dt.UTC) if v > 0 else None
    return when(v) if isinstance(v, str) else None


def heads(job: Job, turn: int = 0) -> dict[str, str]:
    """How it signs in: the key as HYCU gave it, or encoded once more as its tokens are; or a user name and a password."""
    if job.more.get("way") == "password":
        return {"Authorization": "Basic " + base64.b64encode(f"{job.login}:{job.password}".encode()).decode()}
    return {"Authorization": "Bearer " + (base64.b64encode(job.password.encode()).decode() if turn else job.password)}


def fetch(c: httpx.Client, base: str, path: str, head: dict) -> tuple[int, dict]:
    """One GET. The tests replace this function with a stand-in HYCU."""
    r = c.get(base + ROOT + path, headers=head | {"Accept": "application/json"})
    try:
        ans = r.json() if r.content else {}
    except ValueError:
        ans = {}
    return r.status_code, (ans if isinstance(ans, dict) else {"entities": ans}) | ({"_after": pace.after(r.headers)} if r.status_code in pace.BUSY else {})


def rows_of(ans: dict) -> list[dict]:
    """The objects of an answer: a list, or one object."""
    got = ans.get("entities")
    return [x for x in got if isinstance(x, dict)] if isinstance(got, list) else [ans] if ans.get("uuid") or ans.get("name") else []


def pages(get, path: str, most: int = MOST) -> list[dict]:
    """A whole list, compared with the number HYCU says it has."""
    out, n = [], 1
    while True:
        st, ans = get(f"{path}{'&' if '?' in path else '?'}pageSize={PAGE}&pageNumber={n}")
        if st != 200 or str((ans.get("message") or {}).get("type") or "OK").upper() == "ERROR":
            words = str((ans.get("message") or {}).get("detailsDescriptionEn") or (ans.get("message") or {}).get("titleDescriptionEn") or "")[:200]
            raise Refused(f"HYCU answered {st} to {path.split('?')[0]}." + (f" {words}" if words else ""))
        rows = rows_of(ans)
        out += rows
        total = (ans.get("metadata") or {}).get("totalEntityCount")
        if len(rows) < PAGE or (isinstance(total, int) and len(out) >= total) or len(out) >= most:
            return out
        n += 1


def _named(job: Job) -> dict[str, str]:
    """The name of a VM in small letters -> its id, when only one VM of the lab has it."""
    out: dict[str, str] = {}
    for i, (_ref, v, _cl, _env) in job.vms.items():
        k = v["n"].lower()
        out[k] = "" if k in out else i
    return out


def _state(x: dict) -> str:
    st = str(pick(x, "status", "state", "jobStatus") or "").upper()
    ways = {"good": GOOD, "bad": FAILED, "warn": ("WARNING", "SKIPPED", "ABORTED", "CANCELLED", "CANCELED"), "runs": RUNS, "waits": WAITS}
    return next((k for k, words in ways.items() if st in words), "other")


def job_line(x: dict, names: dict[str, str], vms: dict) -> dict | None:
    """A job of HYCU, as the page shows it."""
    begun = ms(pick(x, "startTime", "startedAt", "createdTime", "created"))
    i = str(pick(x, "uuid", "jobUuid", "id") or "")
    if not i or begun is None:
        return None
    title = " ".join(str(pick(x, "taskName", "name", "description", "type") or "A job").split())[:200]
    low = (title + " " + str(x.get("type") or "")).lower()
    name = str(pick(x, "vmName", "backupableName", "entityName", "objectName", "sourceName") or "")
    if not name:  # the VM is in the words of the job
        name = next((w for w in re.findall(r"[A-Za-z0-9_.-]+", title) if names.get(w.lower())), "")
    hit = vms.get(str(pick(x, "vmExternalId", "externalId") or "")) or vms.get(names.get(name.lower(), "") or "-")
    done, far = ms(pick(x, "endTime", "completedTime", "finishTime", "endedAt")), num(pick(x, "progress", "percentComplete", "progressPercentage", "percentage"))
    why = pick(x, "errorMessage", "message", "messageDescription", "statusMessage", "details")
    if isinstance(why, dict):
        why = pick(why, "detailsDescriptionEn", "titleDescriptionEn", "description", "text")
    return {"id": i[:60], "title": title, "kind": next((w for k, w in KINDS if k in low), ""), "vm": name[:120],
            "ref": hit[0] if hit else "", "env": hit[3] if hit else "", "cl": hit[2] if hit else "",
            "st": _state(x), "at": begun.isoformat(), "end": done.isoformat() if done else "", "far": round(far) if far is not None and far <= 100 else None,
            "size": num(pick(x, "transferredBytes", "sizeInBytes", "dataSizeInBytes", "backupSizeInBytes")), "why": " ".join(str(why or "").split())[:300],
            "policy": str(pick(x, "protectionGroupName", "policyName") or "")[:80]}


def _jobs(get, job: Job, seen: Seen, old: dict, names: dict) -> list[dict]:
    """The jobs of the last day: each minute those that began a little before the last look, or that were still running then."""
    t, kept = job.t, {x["id"]: x for x in old.get("jobs") or []}
    full = not old or job.due("jobsAll", EACH_BACKUP)
    running = [when(x["at"]) for x in kept.values() if x["st"] in ("runs", "waits")]
    since = t - KEPT if full else min([when(old.get("at")) or t - KEPT, *running]) - dt.timedelta(minutes=10)
    after = f"%23AFR%23{int(max(since, t - KEPT).timestamp() * 1000)}"
    try:
        rows = pages(get, f"jobs?orderBy=-startTime&filter=startTime{after}", 5000)
    except Refused as x:  # a version that does not take this order
        if "answered 40" not in str(x) or "401" in str(x) or "403" in str(x):
            raise
        rows = pages(get, "jobs", 5000)
    for x in rows:
        line = job_line(x, names, job.vms)
        if line is None or when(line["at"]) < t - KEPT:  # some versions give them all, whatever is asked
            continue
        before = kept.get(line["id"])
        kept[line["id"]] = line
        if line["st"] in ("good", "bad", "warn") and (before is None or before["st"] in ("runs", "waits")) and not (before is None and full and not old):
            how = {"good": ": good", "bad": ": failed", "warn": ": with a warning"}[line["st"]]
            seen.events.append({"ext": line["id"], "at": when(line["end"]) or when(line["at"]) or t, "what": line["title"] + how,
                                "text": line["why"], "name": line["vm"], "obj": line["ref"], "cl": line["cl"], "sev": {"bad": "warn"}.get(line["st"], "")})
    if full:
        seen.at["jobsAllAt"] = t.isoformat()
    return sorted((x for x in kept.values() if when(x["at"]) >= t - KEPT), key=lambda x: x["at"], reverse=True)[:3000]


def _backups(get, vms: list[dict]) -> dict[str, dict]:
    """The last backup of each VM and its last good one, from the list of all of them; what is missing there is asked VM by VM, a few each time."""
    out: dict[str, dict] = {}

    def take(uid: str, x: dict) -> None:
        at = ms(pick(x.get("common") or {}, "modified", "created") or pick(x, "backupTime", "restorePointInTime", "createdTime", "modified", "created"))
        st = _state(x)
        if not uid or at is None or st in ("runs", "waits"):
            return
        o = out.setdefault(uid, {"at": "", "st": "", "good": "", "type": ""})
        if at.isoformat() > o["at"]:
            o |= {"at": at.isoformat(), "st": st, "type": str(x.get("type") or "")[:40]}
        if st in ("good", "warn"):
            o["good"] = max(o["good"], at.isoformat())
    try:
        for x in pages(get, "vms/backups", 10000):
            take(str(pick(x, "vmUuid", "backupableUuid", "virtualMachineUuid") or ""), x)
    except Refused:
        out.clear()
    todo = [v["id"] for v in vms if v["prot"] and not (out.get(v["id"]) or {}).get("good")][:60]
    for uid, ans in zip(todo, get.many(lambda u: get(f"vms/{u}/backups?pageSize=20&pageNumber=1"), todo), strict=True):
        for x in rows_of(ans[1]) if ans[0] == 200 else []:
            take(uid, x)
    return out


def _vms(get, job: Job, names: dict) -> list[dict]:
    """The VMs HYCU knows, each with its policy and its last backups."""
    out = []
    for x in pages(get, "vms"):
        name = str(pick(x, "vmName", "name") or "")[:120]
        hit = job.vms.get(str(pick(x, "externalId", "vmExternalId") or "")) or job.vms.get(names.get(name.lower(), "") or "-")
        out.append({"id": str(x.get("uuid") or ""), "n": name, "ref": hit[0] if hit else "", "env": hit[3] if hit else "", "cl": hit[2] if hit else "",
                    "prot": str(x.get("status") or "").upper() == "PROTECTED",
                    "policy": str(pick(x, "protectionGroupName", "policyName") or "")[:80], "comp": str(pick(x, "compliancyStatus", "compliancy") or "").upper()[:10]})
    got = _backups(get, out)
    was = {v["id"]: v for v in (job.was.get("backup") or {}).get("vms") or []}
    for v in out:
        b = got.get(v["id"]) or {}
        v |= {"good": max(b.get("good", ""), (was.get(v["id"]) or {}).get("good", "")), "last": b.get("at", ""), "st": b.get("st", ""), "type": b.get("type", "")}
    return sorted(out, key=lambda v: v["n"].lower())


def _targets(get) -> list[dict]:
    """Where the backups go."""
    out = []
    for x in pages(get, "targets", 500):
        size = num(pick(x, "totalSizeInBytes", "sizeInBytes", "totalSize", "capacityInBytes"))
        free = num(pick(x, "freeSizeInBytes", "freeSize", "availableSizeInBytes", "freeSpaceInBytes"))
        used = num(pick(x, "usedSizeInBytes", "usedSize", "usedSpaceInBytes"))
        used = used if used is not None else max(0, size - free) if size and free is not None else None
        health, test = str(x.get("health") or "").upper(), str(x.get("testResult") or "").upper()
        err = x.get("testErrorMessage")
        on = str(x.get("status") or "ACTIVE").upper()
        kind = str(pick(x, "type", "targetType", "protocolType") or "").replace("_", " ")[:40]
        out.append({"id": str(x.get("uuid") or ""), "n": str(x.get("name") or "")[:120], "kind": kind, "size": size, "used": used,
                    "pct": round(100 * used / size) if size and used is not None else None, "on": on not in ("INACTIVE", "DEACTIVATED", "DISABLED"),
                    "bad": health == "RED" or test in FAILED, "why": str((err or {}).get("detailsDescriptionEn") or "")[:300] if isinstance(err, dict) else ""})
    return sorted(out, key=lambda x: x["n"].lower())


def look(job: Job) -> Seen:
    """One look at a HYCU controller."""
    web.check_target(job.url)
    seen, old, t = Seen(), dict(job.was.get("backup") or {}), job.t
    turn = int((job.was.get("ways") or {}).get("key") or 0)
    names = _named(job)
    try:
        with web.client(job.cas, timeout=30) as c:
            base = job.url.rstrip("/")
            for i in dict.fromkeys((turn, 1 - turn if job.more.get("way") != "password" else turn)):
                head = heads(job, i)
                get = pace.Calls(lambda path, _b, head=head: fetch(c, base, path, head), at=2, most=WAIT)
                st, ans = get("administration/controller?pageSize=1&pageNumber=1")
                if st not in (401, 403):
                    seen.ways["key"] = i
                    break
            if st in (401, 403):
                raise Refused("HYCU refused the user name or the password. With two-factor authentication on, it asks for an API key." if job.more.get("way") == "password"
                              else "HYCU refused the API key: is it revoked, or past its date?")
            if st >= 500 or not st:
                raise Refused(f"HYCU answered {st}: the next look asks again." if st else "HYCU did not answer.")
            out = {"at": t.isoformat(timespec="seconds"), **{k: old[k] for k in ("vms", "targets", "policies", "lic", "ver", "listsAt") if k in old}}
            for x in rows_of(ans) if st == 200 else []:
                out["ver"] = str(x.get("softwareVersion") or "")[:40]
            with part(seen, "jobs"):
                out["jobs"] = _jobs(get, job, seen, old, names)
            out.setdefault("jobs", old.get("jobs") or [])
            if job.due("lists", EACH_BACKUP):
                with part(seen, "vms"):
                    out["vms"] = _vms(get, job, names)
                with part(seen, "targets"):
                    out["targets"] = _targets(get)
                with part(seen, "policies"):
                    out["policies"] = [{"n": str(x.get("name") or "")[:80], "vms": num(x.get("vmsCount")), "ok": num(x.get("compliantVmsCount"))} for x in pages(get, "policies", 500)]
                with part(seen, "license"):
                    for x in rows_of(get("administration/license?pageSize=10&pageNumber=1")[1])[:1]:
                        end = ms(x.get("expirationDate"))
                        out["lic"] = {"end": end.isoformat() if end else "", "days": x.get("daysLeft") if isinstance(x.get("daysLeft"), int) else (end - t).days if end else None}
                seen.at["listsAt"] = t.isoformat()
                out["listsAt"] = t.isoformat(timespec="seconds")
            seen.calls = get.n
    except httpx.HTTPError as x:
        raise Refused(f"HYCU cannot be reached. {web.why(x)}") from None
    seen.backup = out
    return seen


# ---------- what to look at

def last_jobs(jobs: list[dict]) -> dict[str, list[dict]]:
    """The finished backups of each VM, the newest first."""
    out: dict[str, list[dict]] = {}
    for x in jobs:
        if x["vm"] and x["kind"] in ("Backup", "") and x["st"] in ("good", "bad", "warn"):
            out.setdefault(x["ref"] or x["vm"].lower(), []).append(x)
    return out


def goods(b: dict) -> dict[str, str]:
    """The last good backup of each VM, from its list and from the jobs since."""
    out = {(v["ref"] or v["n"].lower()): v.get("good") or "" for v in b.get("vms") or []}
    for k, xs in last_jobs(b.get("jobs") or []).items():
        out[k] = max(out.get(k, ""), *(x["end"] or x["at"] for x in xs if x["st"] in ("good", "warn")), "")
    return out


def late(v: dict, good: str, hours: dict, t: dt.datetime) -> bool:
    """Its last good backup is older than what its environment asks for."""
    asked = hours.get(v["env"]) or 0
    return bool(asked) and (not good or t - when(good) > dt.timedelta(hours=asked))


def alerts(s, job: Job, seen: Seen, al: Alerts) -> None:
    """What of HYCU is worth a look."""
    b, t, hours, rules = seen.backup, job.t, job.cfg.get("backup") or {}, job.cfg["rules"]
    good = goods(b)
    vms = {(v["ref"] or v["n"].lower()): v for v in b.get("vms") or []}
    if "jobs" not in seen.no:
        for k, xs in last_jobs(b["jobs"]).items():
            if xs[0]["st"] != "bad":
                continue
            n = next((i for i, x in enumerate(xs) if x["st"] != "bad"), len(xs))
            x, v = xs[0], vms.get(k) or {"env": xs[0]["env"], "ref": xs[0]["ref"]}
            old = late(v, good.get(k, ""), hours, t)
            times = f" {n} times" if n > 2 else " twice" if n == 2 else ""
            al.on(f"b:{k}", "backup", "crit" if old or n > 1 else "warn", f"The backup of {x['vm']} failed{times}", x["why"], first=when(xs[n - 1]["at"]),
                  cl=x["cl"], obj=x["ref"], name=x["vm"], env=v["env"])
    if "vms" not in seen.no and b.get("vms") is not None:
        for env in sorted(e for e, h in hours.items() if h):
            none = [v for v in b["vms"] if v["env"] == env and not v["prot"]]
            old = [v for v in b["vms"] if v["env"] == env and v["prot"] and late(v, good.get(v["ref"] or v["n"].lower(), ""), hours, t)]
            for key, rows, word in ((f"none:{env}", none, "no backup"), (f"late:{env}", old, "no good backup in time")):
                if rows:
                    names = ", ".join(v["n"] for v in rows[:8]) + (f" and {len(rows) - 8} others" if len(rows) > 8 else "")
                    many = f"{len(rows)} VMs of {env} have" if len(rows) > 1 else f"1 VM of {env} has"
                    al.on(key, "backup", "warn", f"{many} {word}", f"{names}. {env} asks for one every {hours[env]} hours.",
                          name=rows[0]["n"] if len(rows) == 1 else f"{rows[0]['n']} and {len(rows) - 1} more", env=env)
    al.end(*["backup"] if not {"jobs", "vms"} & set(seen.no) else [])
    for x in b.get("targets") or []:
        if x["on"] and x["bad"]:
            al.on(f"t:{x['id']}:bad", "target", "crit", f"The target {x['n']} is not well", x["why"], name=x["n"])
        lv = level(x["pct"], rules["store"]) if x["on"] else ""
        if lv:
            al.on(f"t:{x['id']}:full", "target", lv, f"The target {x['n']} is {x['pct']}% full", f"{size_(max(0, x['size'] - x['used']))} free of {size_(x['size'])}", name=x["n"])
    ends = [("The API key of IT Factory in HYCU", job.more.get("ends"), "key"), ("The licence of HYCU", (b.get("lic") or {}).get("end"), "lic")]
    for what, end, key in ends:
        d = when(end)
        left = (d - t).days if d else None
        if left is not None and left <= rules["end"][0]:
            al.on(key, "target", "crit" if left <= rules["end"][1] else "warn", f"{what} {'ended' if left < 0 else 'ends'} on {d:%d %B %Y}",
                  "Make a new one in HYCU, and write it in the vault" if key == "key" else "", name=job.name)
    if "targets" not in seen.no:
        al.end("target")
