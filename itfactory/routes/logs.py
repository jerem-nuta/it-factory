"""2.3b: Maintenance, Logs: the logs of IT Factory and of its servers in one zip, for troubleshooting.

The app cannot read them itself: its container has no Docker and no journal. It leaves a request for the logs service of
this server (it-factory-logs.service: scripts/updater.py --logs, root, apart from the updater so that it answers while an
update or an op of Deployment and recovery runs), which runs scripts/logs.py: passwords, keys and tokens are masked. The zip
is readable by IT Factory only and kept one day. It goes only to the browser of a maintenance admin; Activity says who took
it. When the page does not answer, the same from the shell: cd /opt/it-factory && sudo bash scripts/logs.sh (--all).
"""

import datetime as dt
import os
import re
import secrets

from fastapi import Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..answer import APIRouter
from .. import config, relay, tasks
from ..core import Ctx, Stop, maint
from ..tables import Task, now
from . import updates

router = APIRouter()
JOB = re.compile(r"^[a-f0-9]{16}$")
FILE = re.compile(r"^it-factory-logs-[a-z0-9-]{1,40}-\d{8}-\d{4}\.zip$")
SINCE = {"1h": "the last hour", "24h": "the last 24 hours", "7d": "the last 7 days"}
WHICH = {"this": "this server", "all": "every server"}
WAIT = dt.timedelta(minutes=35)  # the logs service stops a zip after 30 minutes


def folder() -> str:
    """The folder of the logs service in the shared folder: its requests, and the zips (readable by IT Factory only)."""
    return os.path.join(config.UPDATES_DIR, "logs")


def why_not() -> str:
    """Why this server cannot make a zip of logs now, or ""."""
    req = os.path.join(folder(), "requests")
    if not os.path.isdir(req):
        return "The logs service is not installed on this server yet: cd /opt/it-factory && sudo bash scripts/install-updater.sh"
    if not os.access(req, os.W_OK):
        return "IT Factory cannot write in the folder of the logs service: cd /opt/it-factory && sudo bash scripts/install-updater.sh"
    return ""


def _servers() -> list[dict]:
    servers = ((updates._read("updater.json", {}) or {}).get("ha") or {}).get("servers") or []
    return [{"name": str(x.get("name", ""))[:32], "ip": str(x.get("ip", ""))[:15], "role": str(x.get("role", ""))[:12]} for x in servers if isinstance(x, dict)]


def _stale(x: Task) -> bool:
    """A request the logs service never answered (not installed on its server, or the server was down)."""
    return x.state in ("queued", "running") and x.started is not None and now() - x.started > WAIT


def _job(c: Ctx, x: Task, me: str) -> dict:
    st = relay.status(c.s, x.id) or {}
    req = (x.args or {}).get("request") or {}
    state = st.get("state") if st.get("state") in ("running", "done", "failed") else "failed" if _stale(x) else x.state
    error = st.get("error") or (x.detail if x.state == "failed" else "") or ("The logs service did not answer: cd /opt/it-factory && sudo bash scripts/install-updater.sh"
                                                                           if _stale(x) and not st else "")
    name = str(st.get("file") or "")
    here = x.server == me and os.path.isfile(os.path.join(folder(), x.id + ".zip"))
    return {"id": x.id, "state": state, "since": req.get("since", ""), "which": req.get("which", "this"), "by": x.by_name or x.by, "server": x.server,
            "started": x.started.isoformat(timespec="seconds") if x.started else "", "ended": x.ended.isoformat(timespec="seconds") if x.ended else "",
            "steps": st.get("steps") or [], "lines": (st.get("lines") or [])[-12:], "error": str(error)[:300], "missed": (st.get("result") or {}).get("missed") or [],
            "file": name if FILE.match(name) else "", "size": int(st.get("size") or 0), "ready": state == "done" and here,
            "elsewhere": state == "done" and x.server != me}


def view(c: Ctx) -> dict:
    """What the page shows: whether the service is here, the servers, the last zips."""
    me, h = tasks.me(), updates._read("updater.json", {}) or {}
    rows = c.s.scalars(select(Task).where(Task.kind == "logs").order_by(Task.started.desc()).limit(6)).all()
    return {"ready": not why_not(), "why": why_not(), "here": me, "servers": _servers(), "app": str(h.get("app") or "/opt/it-factory")[:200],
            "jobs": [_job(c, x, me) for x in rows], "keepHours": 24}


@router.get("/api/logs")
def logs(c: Ctx = Depends(maint)):
    """Logs: GET /api/logs. Maintenance admins only."""
    return view(c)


class LogsIn(BaseModel):
    """What the browser sends to POST /api/logs."""
    since: str = Field("24h", max_length=3)
    which: str = Field("this", max_length=4)


@router.post("/api/logs")
def make(body: LogsIn, c: Ctx = Depends(maint)):
    """Make a zip of logs: POST /api/logs. Maintenance admins only. Activity: "Logs asked"."""
    if body.since not in SINCE:
        raise Stop(400, "The period: 1h, 24h or 7d.")
    if body.which not in WHICH:
        raise Stop(400, "This server, or every server.")
    if why := why_not():
        raise Stop(503, why)
    if body.which == "all" and len(_servers()) < 2:
        raise Stop(409, "IT Factory runs on one server: choose this server.")
    me = tasks.me()
    busy = c.s.scalars(select(Task).where(Task.kind == "logs", Task.server == me, Task.state.in_(("queued", "running")))).all()
    if any(not _stale(x) for x in busy):
        raise Stop(409, "A zip of logs is being made: wait for it, about a minute.")
    for x in busy:
        x.state, x.ended, x.detail = "failed", now(), "The logs service did not answer."
    job = secrets.token_hex(8)
    title = f"Logs of {WHICH[body.which]}, {SINCE[body.since]}"
    relay.ask(c.s, me, "logs", job, {"id": job, "action": "logs", "since": body.since, "which": body.which, "by": c.name or c.me}, title, c.me, c.name)
    c.audit("Logs asked", WHICH[body.which], SINCE[body.since])
    c.s.commit()
    return {"id": job, **view(c)}


@router.get("/api/logs/{job_id}/zip")
def take(job_id: str, c: Ctx = Depends(maint)):
    """The zip: GET /api/logs/{job_id}/zip. Maintenance admins only. Activity: "Logs downloaded"."""
    x = c.s.get(Task, job_id) if JOB.match(job_id) else None
    if x is None or x.kind != "logs":
        raise Stop(404, "There is no such zip of logs.")
    if x.server != tasks.me():
        raise Stop(409, f"This zip was made on {x.server}: open IT Factory on that server to take it, or make a new one here.")
    path = os.path.join(folder(), job_id + ".zip")
    if not os.path.isfile(path):
        raise Stop(404, "This zip is gone: zips of logs are kept one day. Make a new one.")
    name = str((relay.status(c.s, job_id) or {}).get("file") or "")
    name = name if FILE.match(name) else f"it-factory-logs-{job_id}.zip"
    size = os.path.getsize(path)
    c.audit("Logs downloaded", name, f"{size / 1048576:.1f} MB" if size >= 1048576 else f"{size // 1024 or 1} KB")
    c.s.commit()
    return FileResponse(path, media_type="application/zip", filename=name)
