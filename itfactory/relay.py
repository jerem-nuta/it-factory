"""2.3: requests for the updater of one server, through the database.

With several servers behind the moving address, the page that asks for an update or an add-on may be served by any
of them, while each updater (scripts/updater.py, root) only reads the folder of its own server. So a request names its
server and is kept as a task (kind "update" or "addon", state queued, server = the one named). Every few seconds the
app of each server (tick) takes the requests addressed to it, writes them in its own folder for its updater, and
copies what the updater writes back (status/<job>.json) into the task, which every server's page can read. An update
file waits in the table relay_file until its server has taken it. Each server also says what its updater is
(setting updater:<server>), so the pages show every server, not only the one that answers.

The app never runs anything itself: the updater accepts only its fixed list of actions, as before.
"""

import datetime as dt
import json
import logging
import os
import threading
import time

from sqlalchemy import delete, select

from . import config, db, tasks
from .core import put_setting, record
from .tables import RelayFile, Task, now

log = logging.getLogger("itfactory")
KINDS = ("update", "addon", "ha", "logs", "run")  # 2.3b: ha, the ops of Deployment and recovery; logs, Maintenance, Logs; 2.7b: run, the scripts of NKP and of Docker Hub
END = {"checked": "done", "done": "done", "refused": "failed", "failed": "failed", "rolledback": "failed", "broken": "failed"}  # 2.6j: broken said Running for ever
EVERY = 3  # seconds between two looks
SILENT = 170 * 60  # 2.6j: seconds; the updater is stopped after 160 minutes, so a job it says nothing of for longer was cut (a server that restarted)
PATIENCE = dt.timedelta(hours=12)  # 2.7b: an install that waited longer gives up, so that it does not hold the work of everybody
LOCK = threading.Lock()


def ready() -> bool:
    """Whether the updater of this server is installed (its folder answers)."""
    u = config.UPDATES_DIR
    return os.path.exists(os.path.join(u, "updater.json")) and all(os.access(os.path.join(u, d), os.W_OK) for d in ("inbox", "requests"))


def _read(name: str):
    try:
        with open(os.path.join(config.UPDATES_DIR, name)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _write(job: str, request: dict, data: bytes | None) -> None:
    if data is not None:
        with open(os.path.join(config.UPDATES_DIR, "inbox", job + ".bundle"), "wb") as f:
            f.write(data)
    # 2.3b: a zip of logs goes to the logs service (logs/requests), which answers even while the updater works
    path = os.path.join(config.UPDATES_DIR, *(("logs", "requests") if request.get("action") == "logs" else ("requests",)), job + ".json")
    with open(path + ".part", "w") as f:
        json.dump(request, f)
    os.replace(path + ".part", path)


def ask(s, server: str, kind: str, job: str, request: dict, title: str, by: str, by_name: str, data: bytes | None = None, wait: bool = False) -> None:
    """A request for the updater of server, in the session of the caller. For this server it is written at once.

    2.7b, wait: the request is kept until nothing runs that a restart would cut (tick gives it to the updater then).
    """
    here = server == tasks.me() and not wait
    x = s.get(Task, job)  # the same job asked again (install after check): one task, its new request
    if x is None:
        x = Task(id=job, kind=kind, ref=server, server=server, see="maint", started=now())
        s.add(x)
    x.title, x.state, x.by, x.by_name, x.args, x.beat, x.ended, x.detail = title[:200], "running" if here else "queued", by, by_name, {"request": request}, now(), None, ""
    if request.get("action") in ("install", "back"):
        if wait:
            x.args = {**x.args, "held": {"at": now().isoformat(timespec="seconds"), "by": by_name, "version": title.removeprefix("Install ").partition(" on ")[0]}}
        else:
            x.args = {**x.args, "given": now().isoformat(timespec="seconds")}
    if here:
        _write(job, request, data)
    elif data is not None:
        s.add(RelayFile(id=job, data=data, at=now()))


def held(s, job: str) -> dict | None:
    """2.7b: an install that waits for the end of what runs, as the page shows it; or that waited too long."""
    x = s.get(Task, job)
    h = (x.args or {}).get("held") if x is not None and x.kind == "update" else None
    if not h:
        return None
    st = {"id": job, "action": "install", "version": h["version"], "at": h["at"], "by": h["by"], "server": x.server}
    return st | ({"state": "queued", "busy": tasks.whole(s)} if x.state == "queued" else {"state": "failed", "error": x.detail})


def status(s, job: str) -> dict | None:
    """What the updater said of a job, wherever it runs: the file of this server, else the copy kept in its task."""
    st = _read(os.path.join("status", job + ".json")) if len(job) == 16 and job.isalnum() else None
    if st:
        return st
    x = s.get(Task, job)
    if x is None or x.kind not in KINDS:
        return None
    return (x.args or {}).get("status") or {"id": job, "state": "waiting", "server": x.server}


def _say(x: Task, st: dict) -> None:
    """What the updater wrote of a job, in its task."""
    x.args = {**(x.args or {}), "status": {**st, "lines": (st.get("lines") or [])[-80:]}}
    steps = st.get("steps") or []
    if steps:
        x.steps = len(steps)
        x.step = 1 + max([i for i, y in enumerate(steps) if y.get("state")] or [0])
        x.step_name = str(next((y["label"] for y in steps if y.get("state") == "run"), x.step_name))[:200]
    if st.get("state") in END:
        x.state, x.ended = END[st["state"]], now()
        x.detail = (st.get("error") or st.get("version") or st.get("state", ""))[:600]


def _silent(job: str) -> bool:
    """Whether the updater wrote nothing about this job for so long that it cannot be running any more."""
    try:
        return time.time() - os.path.getmtime(os.path.join(config.UPDATES_DIR, "status", job + ".json")) > SILENT
    except OSError:
        return False


def tick() -> None:
    """Take the requests addressed to this server; copy back what its updater says; say what the updater is."""
    me = tasks.me()
    with LOCK, db.session() as s:
        for x in s.scalars(select(Task).where(Task.kind.in_(KINDS), Task.server == me, Task.state == "queued").with_for_update(skip_locked=True)):
            if not ready():
                x.state, x.ended, x.detail = "failed", now(), f"The updater is not installed on {me}: run sudo bash scripts/install-updater.sh there."
                continue
            if (x.args or {}).get("held"):
                x.beat = now()
                busy = tasks.whole(s)
                if busy and dt.datetime.fromisoformat(x.args["held"]["at"]) < now() - PATIENCE:
                    x.state, x.ended = "failed", now()
                    x.detail = f"Not installed: after {PATIENCE.seconds // 3600} hours, this still runs: {', '.join(b['title'] for b in busy)}"[:600]
                    record(s, x.by, "", "Update not installed", x.args["held"]["version"], x.detail)
                if busy:
                    continue
                x.args = {k: v for k, v in x.args.items() if k != "held"} | {"given": now().isoformat(timespec="seconds")}
            f = s.get(RelayFile, x.id)
            _write(x.id, (x.args or {}).get("request", {}), f.data if f else None)
            x.state, x.beat = "running", now()
        s.execute(delete(RelayFile).where(RelayFile.id.in_(select(Task.id).where(Task.state != "queued"))))
        for x in s.scalars(select(Task).where(Task.kind.in_(KINDS), Task.server == me, Task.state == "running")):
            st = _read(os.path.join("status", x.id + ".json"))
            x.beat = now()
            if st is not None and (x.args or {}).get("given") and st.get("action") not in ("install", "back"):
                st = None  # 2.7b: still the answer of the check: the updater has not taken the install yet
            if st is not None:
                _say(x, st)
                if x.state == "running" and _silent(x.id):
                    x.state, x.ended, x.detail = "lost", now(), f"The updater of {me} stopped during: {x.step_name or x.title}"[:600]
        # 2.5e: a job of a server that is not the primary any more (Make it the primary; 2.5f: the failover drill): it left the end here
        for x in s.scalars(select(Task).where(Task.kind.in_(KINDS), Task.server != me, Task.state.in_(("queued", "running", "lost")), Task.started > now() - dt.timedelta(days=1))):
            st = _read(os.path.join("status", x.id + ".json"))
            if st is not None and st.get("state") in END:
                _say(x, st)
        hello = _read("updater.json")
        said = {k: hello.get(k) for k in ("updater", "signers", "app", "profiles", "ha", "vip", "secrets", "runs")} if hello else {}  # 2.3b: ha, vip, secrets
        put_setting(s, f"updater:{me}"[:64], {"ready": ready(), "at": now().isoformat(timespec="seconds"), **said})
        s.commit()


def updaters(s) -> dict:
    """What each server said of its updater: {server: {ready, at, signers, profiles...}}."""
    from .tables import Setting
    return {r.key.partition(":")[2]: r.value for r in s.scalars(select(Setting).where(Setting.key.like("updater:%")))}


def loop() -> None:
    """The thread of each server: a look every few seconds. Not started by the tests."""
    def run() -> None:
        while True:
            try:
                tick()
            except Exception:  # noqa: BLE001  a database that is moving or down: try again
                log.debug("relay", exc_info=True)
            time.sleep(EVERY)
    threading.Thread(target=run, name="relay", daemon=True).start()
