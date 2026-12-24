"""Long jobs kept in the database (2.3), so that several servers share them safely and the pages show how far they got.

Each job is a row of the table task. The server that runs it writes "beat" at least every BEAT seconds: a lease.
A row still queued or running whose beat is older than LEASE belongs to a server that stopped (or to this server
before a restart). Every minute, each server marks such rows lost in one UPDATE, so only one server gets each row,
then repairs what the job left behind or takes it over (HANDLERS):
- a scan or a Prism reading only reads: it starts again on the server that found it;
- an automation run or a deployment may have sent something: it is marked stopped at its step, with what to do;
- a subnet being created in Prism is marked failed: Create in Prism again checks first, so it is safe to press.

No secret is written in a task: titles, steps and details are names, counts and words.
"""

import contextlib
import datetime as dt
import logging
import threading
import time

from sqlalchemy import and_, delete, literal_column, or_, select, text, update

from . import db
from .tables import Task, new_id, now

log = logging.getLogger("itfactory")
KEEPING = 704_312_002  # any number: the lock of what a reading writes (alone)
LEASE = dt.timedelta(minutes=3)  # a job not heard of for longer was left by a server that stopped
BEAT = 20  # seconds: a job says it is alive at least this often
WRITE = 2.0  # seconds: progress is written at most this often
KEEP = dt.timedelta(days=7)
# run by the updater of a server, outside the app: followed by itfactory/relay.py, also after IT Factory restarts. 2.5e: ha and logs too, as in relay.KINDS
# (adding a server restarts IT Factory, and its task was said lost, so that the page never heard of its end)
RELAY = ("update", "addon", "ha", "logs", "run")
RELAY_LEASE = dt.timedelta(minutes=95)  # the updater stops a job after 80 minutes; an install restarts the app itself  # finished jobs kept for the panel and for the time left of the next ones
LIVE = ("queued", "running")
WORDS = {"scan": "Scan", "prism": "Prism reading", "automation": "Automation", "autotest": "Automation test", "deploy": "Cluster deployment",
         "subnetprism": "Create in Prism", "s3": "Export to S3", "update": "Update", "addon": "Add-on", "ha": "Deployment and recovery",
         "logs": "Logs", "ndb": "NDB reading", "nsx": "NSX reading", "images": "Container images",
         "nkp": "Kubernetes change",  # 2.7b
         "nkpbox": "Machine for nkp"}  # 2.7d
HANDLERS: dict = {}  # kind: fn(row) called once by the server that finds the job lost; registered by each module
# 2.7b (Jerem, 23 December 2026, 21:19: "add to queue to avoid kill a task running"): what an update waits for, because a restart would cut it in the middle.
# Not here: scans, readings and exports, which start again by themselves, and builds, which go on inside their VM and are followed again.
WHOLE = {"automation", "autotest", "deploy", "dr", "itops", "subnetprism", "library", "images", "ndb-make", "ndb-delete", "ndb-storage", "nkpbox"}  # 2.7d: the set-up of a machine, over SSH
INSTALLING = dt.timedelta(minutes=60)  # an install handed to its updater longer ago than this holds nothing any more
STOPPABLE = {"scan", "prism", "automation", "deploy", "images"}  # the kinds that look at "Stop after this step"


def me() -> str:
    """This server: ITFACTORY_COPY_NAME, or the name of its host."""
    from .replication import me as name
    return name()


def begin(s, kind: str, ref: str, title: str, by: str = "", by_name: str = "", steps: int = 0, total: int = 0, args: dict | None = None,
          see: str = "admin", state: str = "running", ends: bool = False) -> str:
    """A new job on this server, in the session of the caller (it is saved with the caller's commit). Gives its id.

    2.6d: none while all of IT Factory is closed by the red team. 2.7b: nor long work while an update waits (ends: it ends something begun before).
    """
    from . import red
    red.starts_nothing(s)
    if kind in WHOLE and not ends:
        free_to_start(s)
    t = now()
    x = Task(id=new_id(), kind=kind, ref=ref[:64], title=title[:200], server=me(), state=state, steps=steps, total=total, by=by, by_name=by_name,
             see=see, args=args or {}, started=t, beat=t)
    s.add(x)
    return x.id


def update_on(s) -> Task | None:
    """2.7b: the update that waits for the end of what runs, or that its updater installs now."""
    for x in s.scalars(select(Task).where(Task.kind == "update", Task.state.in_(LIVE))):
        a = x.args or {}
        if x.state == "queued" and a.get("held"):
            return x
        if a.get("given") and dt.datetime.fromisoformat(a["given"]) > now() - INSTALLING:
            return x
    return None


def free_to_start(s) -> None:
    """Long work does not start when an update would cut it."""
    from .core import Stop
    x = update_on(s)
    if x is not None:
        why = "the update waits for the end of what runs now." if x.state == "queued" else "it restarts soon."
        raise Stop(409, f"IT Factory is about to be updated: {why} Start this in a few minutes, after it.")


def whole(s) -> list[dict]:
    """2.7b: what runs now and would be cut by a restart, on every server: the title, how far, the time left."""
    from .tables import KubeChange
    t = now()
    rows = list(s.scalars(select(Task).where(Task.kind.in_(WHOLE), Task.state.in_(LIVE), Task.beat > t - LEASE).order_by(Task.started)))
    usual = durations(s, {x.kind for x in rows})
    out = [{"what": WORDS.get(x.kind, x.kind), "title": x.title, "pct": percent(x), "left": left(x, usual, t), "server": x.server} for x in rows]
    # a change of NKP has no task: only its writing, some seconds, must not be cut; then NKP works alone and is read again
    for k in s.scalars(select(KubeChange).where(KubeChange.st == "running", KubeChange.kind != "first")):
        at = (k.info or {}).get("written")
        if at and k.steps and k.steps[0].get("st") == "run" and dt.datetime.fromisoformat(at) > t - dt.timedelta(minutes=15):
            out.append({"what": WORDS["nkp"], "title": k.title, "pct": None, "left": None, "server": ""})
    return out


def live(s, kind: str, ref: str) -> Task | None:
    """The job of this kind on this ref that is queued or running and still heard of, if any."""
    return s.scalars(select(Task).where(Task.kind == kind, Task.ref == ref, Task.state.in_(LIVE), Task.beat > now() - LEASE)
                     .order_by(Task.started.desc())).first()


def last(s, kind: str, ref: str) -> Task | None:
    """The newest job of this kind on this ref, whatever its state."""
    return s.scalars(select(Task).where(Task.kind == kind, Task.ref == ref).order_by(Task.started.desc())).first()


class Work:
    """The handle of the thread that runs a job: progress, steps, beats, the end. Each write is its own short transaction.

    A write that finds the job no longer running on this server (another server marked it lost) sets self.lost: the
    thread should stop at its next step, as with Stop after this step.
    """

    def __init__(self, task_id: str):
        self.id, self.lost, self.stop = task_id, False, False
        self._at, self._lock = 0.0, threading.Lock()

    def _write(self, **values) -> None:
        values["beat"] = now()
        with self._lock, db.session() as s:
            row = s.execute(update(Task).where(Task.id == self.id, Task.server == me(), Task.state.in_(LIVE)).values(**values)
                            .returning(Task.stop)).first()
            s.commit()
        self._at = time.monotonic()
        if row is None:
            self.lost = True
        elif row[0]:
            self.stop = True

    def start(self) -> None:
        """A queued job begins."""
        self._write(state="running")

    def step(self, name: str, i: int | None = None, steps: int | None = None) -> bool:
        """A new step: its name, and its number when known. Gives True when the job should stop here (asked, or lost)."""
        values = {"step_name": name[:200]}
        if i is not None:
            values["step"] = i
        if steps is not None:
            values["steps"] = steps
        self._write(**values)
        return self.stop or self.lost

    def next(self, name: str) -> bool:
        """The next step, counted. Gives True when the job should stop here."""
        with db.session() as s:
            n = (s.scalar(select(Task.step).where(Task.id == self.id)) or 0) + 1
        return self.step(name, n)

    def count(self, done: int, total: int | None = None, force: bool = False) -> None:
        """How many of the total are done; written at most every WRITE seconds."""
        if force or time.monotonic() - self._at >= WRITE:
            self._write(done=done, **({"total": total} if total is not None else {}))

    def beat(self) -> None:
        """Alive, while waiting; written at most every BEAT/2 seconds."""
        if time.monotonic() - self._at >= BEAT / 2:
            self._write()

    def end(self, state: str, detail: str = "", **values) -> None:
        """done, failed or stopped, with a few words (no secret)."""
        with self._lock, db.session() as s:
            s.execute(update(Task).where(Task.id == self.id, Task.state.in_(LIVE))
                      .values(state=state, detail=detail[:600], ended=now(), beat=now(), **values))
            s.commit()


SOURCES = 5  # 2.6a: sources read at the same time by one server: each keeps a connection of the database while it is read


def side_by_side(todo: list[tuple], run, name: str) -> None:
    """Run queued jobs a few at a time, each in its own thread: run(task id, ...) for each. Those that wait their turn are said alive."""
    todo = list(todo)
    if not todo:
        return
    lock = threading.Lock()

    def work() -> None:
        while True:
            with lock:
                if not todo:
                    return
                x = todo.pop(0)
            try:
                run(*x)
            except Exception:  # noqa: BLE001  a database that moves, a source that hangs: the next scan tries again, and the others go on
                log.exception("%s: one was not read", name)

    def go() -> None:
        hands = [threading.Thread(target=work, name=f"{name}-{i + 1}", daemon=True) for i in range(min(SOURCES, len(todo)))]
        for h in hands:
            h.start()
        for h in hands:
            while h.is_alive():
                h.join(BEAT)
                with contextlib.suppress(Exception):
                    beat_all([x[0] for x in list(todo)])
    threading.Thread(target=go, name=name, daemon=True).start()


def alone(s) -> None:
    """2.6a: one reading at a time writes what it found: wait for the others, on every server, until this transaction is saved.

    Two Prism Centrals can have the same address, or bring the same subnet. What this session knew is read again, as the others left it.
    """
    s.execute(text("SELECT pg_advisory_xact_lock(:n)"), {"n": KEEPING})
    s.expire_all()


def beat_all(ids: list[str]) -> None:
    """Several queued jobs of one thread are alive (a list of scans waiting their turn)."""
    if not ids:
        return
    with db.session() as s:
        s.execute(update(Task).where(Task.id.in_(ids), Task.server == me(), Task.state.in_(LIVE)).values(beat=now()))
        s.commit()


def sweep(t: dt.datetime | None = None, mine: bool = False) -> list[dict]:
    """Mark lost the jobs nobody heard of within LEASE (or, at start-up, every job of this server), then repair them.

    One UPDATE ... RETURNING: when two servers sweep at once, each row goes to one of them only. Old finished jobs are
    deleted. Gives the jobs marked lost.
    """
    t = t or now()
    with db.session() as s:
        if mine:  # at start-up: what this server's app was running died with it, but not what its updater runs
            cond = and_(Task.server == me(), Task.kind.notin_(RELAY))
        else:
            cond = or_(and_(Task.kind.notin_(RELAY), Task.beat < t - LEASE), and_(Task.kind.in_(RELAY), Task.beat < t - RELAY_LEASE))
        rows = s.execute(update(Task).where(Task.state.in_(LIVE), cond)
                         .values(state="lost", ended=t, detail=literal_column("'Its server ' || server || ' stopped during: ' || COALESCE(NULLIF(step_name, ''), title)"))
                         .returning(Task.id, Task.kind, Task.ref, Task.title, Task.server, Task.step, Task.step_name, Task.args, Task.by, Task.by_name)).all()
        s.execute(delete(Task).where(Task.state.notin_(LIVE), Task.beat < t - KEEP))
        s.commit()
    lost = [dict(r._mapping) for r in rows]
    for x in lost:
        fn = HANDLERS.get(x["kind"])
        if fn is None:
            continue
        try:
            fn(x)
        except Exception:  # noqa: BLE001  one repair that fails must not stop the others; it is written in the log
            log.exception("A lost %s job could not be repaired", x["kind"])
    return lost


# ---------- what the pages show

def _secs(a: dt.datetime | None, b: dt.datetime | None) -> float:
    return (b - a).total_seconds() if a and b else 0.0


def durations(s, kinds: set[str]) -> dict:
    """The usual length of each kind (and of each kind on one ref), from the last finished runs: for the time left."""
    out: dict = {}
    rows = s.execute(select(Task.kind, Task.ref, Task.started, Task.ended).where(Task.kind.in_(kinds), Task.state == "done", Task.ended.is_not(None))
                     .order_by(Task.ended.desc()).limit(200)).all()
    for k, ref, a, b in rows:
        out.setdefault((k, ref), []).append(_secs(a, b))
        out.setdefault((k, ""), []).append(_secs(a, b))
    return {key: sorted(v[:5])[len(v[:5]) // 2] for key, v in out.items()}


def percent(x: Task) -> int | None:
    """How far it got: from the counts, else from the steps; None when unknown."""
    if x.total:
        return max(0, min(100, int(100 * x.done / x.total)))
    if x.steps:
        return max(0, min(99, int(100 * max(0, x.step - 1) / x.steps)))
    return None


def left(x: Task, usual: dict, t: dt.datetime) -> int | None:
    """Seconds left, estimated: from the progress once it is past 5 %, else from how long the last runs took."""
    spent = _secs(x.started, t)
    p = percent(x)
    if p is not None and p >= 5:
        return max(0, int(spent * (100 - p) / p))
    u = usual.get((x.kind, x.ref)) or usual.get((x.kind, ""))
    return int(u - spent) if u and spent < u else None  # 2.6d: past its usual length, "late" says it instead of "0 s left"


def late(x: Task, usual: dict, t: dt.datetime) -> int | None:
    """2.6d: the usual length of a job that runs longer, in seconds (Jerem, 21 December 2026, 07:28: "0 s left" on a reading of vCenter that went on)."""
    p, u = percent(x), usual.get((x.kind, x.ref)) or usual.get((x.kind, ""))
    return int(u) if u and (p is None or p < 5) and _secs(x.started, t) >= u else None


FAILED = ("failed", "lost")


def summary(s, t: dt.datetime | None = None) -> dict:
    """2.3: for Logs and monitoring and /metrics: jobs queued and running, by kind; failed and lost in the last day."""
    t = t or now()
    live: dict[tuple, int] = {}
    for kind, state, n in s.execute(select(Task.kind, Task.state, literal_column("count(*)")).where(Task.state.in_(LIVE)).group_by(Task.kind, Task.state)):
        live[(kind, state)] = n
    failed: dict[str, dict] = {}
    for x in s.scalars(select(Task).where(Task.state.in_(FAILED), Task.ended > t - dt.timedelta(days=1)).order_by(Task.ended.desc())):
        f = failed.setdefault(x.kind, {"kind": x.kind, "what": WORDS.get(x.kind, x.kind), "n": 0, "lost": 0, "last": None})
        f["n"] += 1
        f["lost"] += x.state == "lost"
        if f["last"] is None:
            f["last"] = {"title": x.title, "detail": x.detail, "at": x.ended.isoformat(timespec="seconds"), "server": x.server, "state": x.state}
    done = dict(s.execute(select(Task.kind, literal_column("count(*)")).where(Task.state == "done", Task.ended > t - dt.timedelta(days=1)).group_by(Task.kind)).all())
    return {"live": [{"kind": k, "what": WORDS.get(k, k), "state": st, "n": n} for (k, st), n in sorted(live.items())],
            "failed": sorted(failed.values(), key=lambda f: f["last"]["at"], reverse=True),
            "done": [{"kind": k, "what": WORDS.get(k, k), "n": n} for k, n in sorted(done.items())]}


def view(x: Task, usual: dict, t: dt.datetime) -> dict:
    """One job as the panel shows it."""
    alive = x.state in LIVE
    return {"id": x.id, "kind": x.kind, "what": WORDS.get(x.kind, x.kind), "ref": x.ref, "title": x.title, "server": x.server, "state": x.state,
            "step": x.step, "steps": x.steps, "stepName": x.step_name, "done": x.done, "total": x.total, "pct": percent(x),
            "left": left(x, usual, t) if alive else None, "late": late(x, usual, t) if alive else None, "by": x.by_name or "", "detail": x.detail, "started": x.started.isoformat(timespec="seconds"),
            "ended": x.ended.isoformat(timespec="seconds") if x.ended else "", "stop": x.stop, "canStop": alive and x.kind in STOPPABLE and not x.stop}


def visible(s, me_: str, is_admin: bool, maint: bool = False, limit: int = 30) -> dict:
    """The jobs a person may see: admins see the jobs of admins, maintenance admins also theirs, everyone sees their own."""
    t = now()
    q = select(Task).order_by(Task.started.desc()).limit(300)
    out = []
    for x in s.scalars(q):
        if x.by == me_ or (is_admin and x.see == "admin") or (maint and x.see == "maint"):
            out.append(x)
    usual = durations(s, {x.kind for x in out})
    running = [view(x, usual, t) for x in out if x.state in LIVE]
    recent = [view(x, usual, t) for x in out if x.state not in LIVE][:limit]
    return {"running": running, "recent": recent, "at": t.isoformat(timespec="seconds")}
