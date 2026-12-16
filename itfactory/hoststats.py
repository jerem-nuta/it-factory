"""2.3: the numbers of the server and of the database, for Logs and monitoring and for /metrics.

Read every 10 seconds by each IT Factory server, from inside its container, with no Docker socket:
- the whole host: /proc/stat (CPU), /proc/meminfo (memory), /proc/diskstats (each disk, reads and writes);
- this container: its own cgroup v2 (cpu.stat, memory.current, io.stat);
- the database: pg_stat_io (reads and writes a second), its connections and its size.
The last hour stays in memory; each minute the server writes its last sample and the hour, one point a minute,
in the setting hoststats:<server>, so that the page and /metrics show every server, whichever one answers.
The receiver of Flow logs adds its own container to its report (flows.Receiver) with the same CgroupRate.
"""

import collections
import datetime as dt
import logging
import os
import re
import threading
import time

from sqlalchemy import text

log = logging.getLogger("itfactory")
PROC, CGROUP = "/proc", "/sys/fs/cgroup"
EVERY = 10  # seconds between two samples
PUBLISH = 6  # samples between two writes of the setting: once a minute
KEY = "hoststats:"
STALE = 180  # seconds: a server not heard of for longer is shown as not reporting
DISK = re.compile(r"^(sd[a-z]+|vd[a-z]+|xvd[a-z]+|hd[a-z]+|nvme\d+n\d+)$")  # whole disks, never their partitions


def _read(path: str) -> str:
    try:
        with open(path, encoding="ascii", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def cpu(proc: str = PROC) -> tuple[int, int] | None:
    """(busy, total) jiffies of the whole host, from the first line of /proc/stat."""
    line = _read(os.path.join(proc, "stat")).split("\n", 1)[0].split()
    if len(line) < 5 or line[0] != "cpu":
        return None
    v = [int(x) for x in line[1:9]] + [0] * (8 - len(line[1:9]))
    idle = v[3] + v[4]  # idle and iowait
    return sum(v) - idle, sum(v)


def memory(proc: str = PROC) -> dict | None:
    """Total and available bytes of the host."""
    m = {}
    for line in _read(os.path.join(proc, "meminfo")).splitlines():
        k, _, rest = line.partition(":")
        if k in ("MemTotal", "MemAvailable"):
            m[k] = int(rest.split()[0]) * 1024
    if "MemTotal" not in m:
        return None
    total, avail = m["MemTotal"], m.get("MemAvailable", 0)
    return {"total": total, "available": avail, "used": max(0, total - avail)}


def disks(proc: str = PROC) -> dict[str, tuple[int, int, int, int]]:
    """For each whole disk: reads, sectors read, writes, sectors written (sectors of 512 bytes)."""
    out = {}
    for line in _read(os.path.join(proc, "diskstats")).splitlines():
        f = line.split()
        if len(f) >= 10 and DISK.match(f[2]):
            out[f[2]] = (int(f[3]), int(f[5]), int(f[7]), int(f[9]))
    return out


def cgroup(cg: str = CGROUP) -> dict | None:
    """This container's own CPU time (microseconds), memory and I/O, from cgroup v2. None outside a container."""
    st = _read(os.path.join(cg, "cpu.stat"))
    usage = re.search(r"^usage_usec (\d+)", st, re.M)
    if not usage:
        return None
    mem = _read(os.path.join(cg, "memory.current")).strip()
    io = {"rios": 0, "wios": 0, "rbytes": 0, "wbytes": 0}
    for line in _read(os.path.join(cg, "io.stat")).splitlines():
        for k, v in re.findall(r"(rios|wios|rbytes|wbytes)=(\d+)", line):
            io[k] += int(v)
    return {"usec": int(usage.group(1)), "mem": int(mem) if mem.isdigit() else 0, **io}


def ncpu() -> int:
    """CPUs of the host."""
    return os.cpu_count() or 1


class CgroupRate:
    """The CPU (percent of the whole server), memory and I/O a second of this container, between two calls."""

    def __init__(self, cg: str = CGROUP):
        """Read from the cgroup folder cg."""
        self.cg, self.last, self.at = cg, None, 0.0

    def __call__(self, t: float | None = None) -> dict | None:
        """The rates since the last call; zeros the first time; None outside a container."""
        now_, cur = t if t is not None else time.monotonic(), cgroup(self.cg)
        if cur is None:
            return None
        prev, prev_at = self.last, self.at
        self.last, self.at = cur, now_
        if prev is None or now_ <= prev_at:
            return {"cpu": 0.0, "mem": cur["mem"], "rio": 0.0, "wio": 0.0, "rmb": 0.0, "wmb": 0.0}
        sec = now_ - prev_at
        rate = lambda k: max(0.0, (cur[k] - prev[k]) / sec)  # noqa: E731
        return {"cpu": round(min(100.0, (cur["usec"] - prev["usec"]) / (sec * 1e6 * ncpu()) * 100), 1), "mem": cur["mem"],
                "rio": round(rate("rios"), 1), "wio": round(rate("wios"), 1), "rmb": round(rate("rbytes") / 1e6, 2), "wmb": round(rate("wbytes") / 1e6, 2)}


def database(s) -> dict:
    """Reads and writes counted by PostgreSQL (pg_stat_io, all processes), connections to this database, its size."""
    out = {}
    try:
        r = s.execute(text("SELECT COALESCE(sum(reads), 0), COALESCE(sum(writes), 0) FROM pg_stat_io")).one()
        out["reads"], out["writes"] = int(r[0]), int(r[1])
    except Exception:  # noqa: BLE001  PostgreSQL before 16 has no pg_stat_io
        s.rollback()
    try:
        out["conns"] = int(s.execute(text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()")).scalar() or 0)
        out["size"] = int(s.execute(text("SELECT pg_database_size(current_database())")).scalar() or 0)
    except Exception:  # noqa: BLE001
        s.rollback()
    return out


class Sampler:
    """One sample every EVERY seconds: rates between two readings. The last hour in memory."""

    def __init__(self, proc: str = PROC, cg: str = CGROUP):
        self.proc, self.ctr = proc, CgroupRate(cg)
        self.prev: dict | None = None
        self.points: collections.deque = collections.deque(maxlen=3600 // EVERY)

    def sample(self, s=None, t: float | None = None) -> dict | None:
        """Read everything once; give the rates since the last call (None the first time)."""
        t = t if t is not None else time.monotonic()
        raw = {"t": t, "cpu": cpu(self.proc), "disks": disks(self.proc), "db": database(s) if s is not None else {}}
        ctr = self.ctr(t)
        prev, self.prev = self.prev, raw
        if prev is None or t <= prev["t"]:
            return None
        sec = t - prev["t"]
        p: dict = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "mem": memory(self.proc) or {}, "disks": {}}
        if raw["cpu"] and prev["cpu"]:
            busy, total = raw["cpu"][0] - prev["cpu"][0], raw["cpu"][1] - prev["cpu"][1]
            p["cpu"] = round(busy / total * 100, 1) if total > 0 else 0.0
        for d, (r, rs, w, ws) in raw["disks"].items():
            if d in prev["disks"]:
                pr, prs, pw, pws = prev["disks"][d]
                p["disks"][d] = {"rio": round(max(0, r - pr) / sec, 1), "wio": round(max(0, w - pw) / sec, 1),
                                 "rmb": round(max(0, rs - prs) * 512 / sec / 1e6, 2), "wmb": round(max(0, ws - pws) * 512 / sec / 1e6, 2)}
        if ctr is not None:
            p["app"] = ctr
        db_, pdb = raw["db"], prev["db"]
        if "reads" in db_ and "reads" in pdb:
            p["db"] = {"reads": round(max(0, db_["reads"] - pdb["reads"]) / sec, 1), "writes": round(max(0, db_["writes"] - pdb["writes"]) / sec, 1)}
        if "conns" in db_:
            p.setdefault("db", {}).update(conns=db_["conns"], size=db_["size"])
        self.points.append(p)
        return p

    def minutes(self) -> list[dict]:
        """The last hour, one point a minute: the average of its samples (memory: the last one)."""
        by: dict[str, list] = collections.OrderedDict()
        for p in self.points:
            by.setdefault(p["at"][:16], []).append(p)
        out = []
        for minute, ps in by.items():
            def avg(f, ps=ps):
                return round(sum(f(x) for x in ps) / len(ps), 1)
            out.append({"at": minute, "cpu": avg(lambda x: x.get("cpu", 0)), "mem": ps[-1]["mem"].get("used", 0),
                        "iops": avg(lambda x: sum(d["rio"] + d["wio"] for d in x["disks"].values())),
                        "mbs": avg(lambda x: sum(d["rmb"] + d["wmb"] for d in x["disks"].values())),
                        "db": avg(lambda x: x.get("db", {}).get("reads", 0) + x.get("db", {}).get("writes", 0))})
        return out[-60:]


SAMPLER = Sampler()


def publish(s, me: str) -> None:
    """Write this server's last sample and its hour in the setting hoststats:<me>."""
    from .core import put_setting
    if not SAMPLER.points:
        return
    put_setting(s, (KEY + me)[:64], {"at": SAMPLER.points[-1]["at"], "cpus": ncpu(), "last": SAMPLER.points[-1], "hour": SAMPLER.minutes()})


def reports(s) -> dict[str, dict]:
    """What each server last wrote: {server: report}."""
    rows = s.execute(text("SELECT key, value FROM setting WHERE key LIKE :p"), {"p": KEY + "%"}).all()
    return {k[len(KEY):]: dict(v) for k, v in rows if v}


def age(at: str) -> float | None:
    """Seconds since an ISO time; None when it cannot be read."""
    try:
        return (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(at)).total_seconds()
    except (TypeError, ValueError):
        return None


def loop() -> None:
    """The thread of each server. Not started by the tests."""
    from . import db, tasks

    def run() -> None:
        n = 0
        while True:
            try:
                with db.session() as s:
                    SAMPLER.sample(s)
                    s.rollback()
                    n += 1
                    if n % PUBLISH == 0:
                        publish(s, tasks.me())
                        s.commit()
            except Exception:  # noqa: BLE001  a database that is moving or down: the next sample tries again
                log.debug("hoststats", exc_info=True)
            time.sleep(EVERY)
    threading.Thread(target=run, name="hoststats", daemon=True).start()
