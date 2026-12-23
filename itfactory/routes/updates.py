"""Administration, Updates: an admin uploads a signed update; the updater service of the server checks it, installs it, or goes back.

IT Factory only drops files in a folder it shares with the updater (config.UPDATES_DIR) and reads its answers. It never changes its own
code: the updater (scripts/updater.py, as root on the server) accepts nothing that is not signed by a key in /etc/it-factory/update-signers.
"""

import json
import os
import re
import secrets

from fastapi import Depends, File, UploadFile

from ..answer import APIRouter
from .. import __version__, config, relay, tasks
from ..core import Ctx, Stop, maint

router = APIRouter(prefix="/api")
MAX = 200 * 1024 * 1024
JOB = re.compile(r"^[a-f0-9]{16}$")


def _read(name: str, default):
    try:
        with open(os.path.join(config.UPDATES_DIR, name)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def ready() -> bool:
    """Whether the updater service is installed on this server."""
    u = config.UPDATES_DIR
    return os.path.exists(os.path.join(u, "updater.json")) and all(os.access(os.path.join(u, d), os.W_OK) for d in ("inbox", "requests"))


def target(c: Ctx, server: str | None) -> str:
    """2.3: the server whose updater gets a request: this one by default, or another one that said its updater is ready."""
    me = tasks.me()
    if not server or server == me:
        if not ready():
            raise Stop(503, "The updater is not installed on this server. See Administration, Updates.")
        return me
    u = relay.updaters(c.s).get(server)
    if u is None:
        raise Stop(404, f"No IT Factory server named {server[:80]} has reported its updater.")
    if not u.get("ready"):
        raise Stop(503, f"The updater is not installed on {server}: run sudo bash scripts/install-updater.sh there.")
    return server


TITLES = {"check": "Check of an update file", "install": "Install an update", "back": "Go back to the version before", "addon": "Add-on"}


def _ask(c: Ctx, job: str, action: str, server: str | None = None, data: bytes | None = None, title: str = "", wait: bool = False, **more) -> str:
    """Hand a request to the updater of a server (this one by default), through the database when it is another. Gives the server."""
    where = target(c, server)
    relay.ask(c.s, where, "addon" if action == "addon" else "update", job, {"id": job, "action": action, "by": c.me, **more},
              f"{title or TITLES.get(action, action)} on {where}", c.me, c.name, data, wait)
    return where


def _job(job_id: str, s=None) -> dict:
    if not JOB.match(job_id):
        raise Stop(404, "There is no such update.")
    if s is not None and (st := relay.held(s, job_id)):  # 2.7b: it waits for the end of what runs
        return st
    st = _read(os.path.join("status", job_id + ".json"), None)
    if st is None and s is not None:
        st = relay.status(s, job_id)
    return st or {"id": job_id, "state": "waiting"}


@router.get("/updates")
def updates(c: Ctx = Depends(maint)):
    """Updates: GET /api/updates. Maintenance admins only."""
    hello = _read("updater.json", {})
    jobs = []
    try:
        st = os.path.join(config.UPDATES_DIR, "status")
        jobs = sorted(os.listdir(st), key=lambda f: os.path.getmtime(os.path.join(st, f)))
    except OSError:
        pass
    last = _read(os.path.join("status", jobs[-1]), None) if jobs else None
    others = max(0, len([x for x in (hello.get("ha") or {}).get("servers") or [] if x.get("role") != "joining"]) - 1)  # 2.3b: they follow
    return {"version": __version__, "ready": ready(), "signers": hello.get("signers", []), "history": _read("history.json", []), "gone": _read("gone.json", []),
            "last": last if last and last.get("action") in ("install", "back") else None, "server": tasks.me(), "servers": relay.updaters(c.s),
            "others": others, "waits": relay.held(c.s, x.id) if (x := tasks.update_on(c.s)) is not None and x.state == "queued" else None}


@router.post("/updates")
def upload(file: UploadFile = File(), server: str | None = None, size: int | None = None, c: Ctx = Depends(maint)):
    """Upload: POST /api/updates. Maintenance admins only. 2.6g: size, the bytes the browser read: a file cut on its way is refused here.

    Activity: "Update file sent to check".
    """
    where = target(c, server)
    data = file.file.read(MAX + 1)
    if len(data) > MAX:
        raise Stop(400, "This file is larger than 200 MB.")
    if size is not None and len(data) != size:
        raise Stop(400, f"The file came cut: {len(data)} of {size} bytes. Choose it again.")
    job = secrets.token_hex(8)
    _ask(c, job, "check", where, data, f"Check of {(file.filename or 'an update file')[:100]}")
    c.audit("Update file sent to check", (file.filename or "")[:200], f"{len(data)} bytes")
    c.s.commit()
    return {"id": job}


@router.get("/updates/{job_id}")
def job(job_id: str, c: Ctx = Depends(maint)):
    """Job: GET /api/updates/{job_id}. Maintenance admins only. 2.3: also a job of another server, from its task."""
    return _job(job_id, c.s)


@router.post("/updates/{job_id}/install")
def install(job_id: str, when: str = "", c: Ctx = Depends(maint)):
    """Install: POST /api/updates/{job_id}/install. Maintenance admins only. On the server that checked the file.

    2.7b: when something runs that a restart would cut, nothing begins until the person chooses: ?when=end (it waits in a queue) or ?when=now.
    Activity: "Update asked", "Update waits".
    """
    x = c.s.get(relay.Task, job_id, with_for_update=True)
    st = _job(job_id, c.s)
    if st.get("state") != "checked" and not (st.get("state") == "queued" and when == "now"):
        raise Stop(409, "This file has not passed the checks." if st.get("state") != "queued" else "This update waits already.")
    busy, version = tasks.whole(c.s), st.get("version", "the update")
    if busy and when not in ("end", "now"):
        return {"id": job_id, "busy": busy}
    wait = bool(busy) and when == "end"
    old = (x.args or {}).get("status") or (x.args or {}).get("checked") if x else None  # another server's answer of the check: kept, to take the wait back
    _ask(c, job_id, "install", x.server if x else None, title=f"Install {version}", wait=wait)
    if wait and old and (x := c.s.get(relay.Task, job_id)) is not None:
        x.args = {**x.args, "checked": old}
    names = ", ".join(b["title"] for b in busy)
    if wait:
        c.audit("Update waits", version, f"for the end of: {names}")
    else:
        c.audit("Update asked", version, f"from {__version__}" + (f", cutting: {names}" if busy else ""))
    c.s.commit()
    return {"id": job_id, "queued": wait}


@router.post("/updates/{job_id}/cancel")
def cancel(job_id: str, c: Ctx = Depends(maint)):
    """Take back an install that waits: POST /api/updates/{job_id}/cancel. Maintenance admins only (2.7b). The file stays checked.

    Activity: "Update taken back".
    """
    x = c.s.get(relay.Task, job_id, with_for_update=True) if JOB.match(job_id) else None
    h = (x.args or {}).get("held") if x is not None and x.state == "queued" else None
    if not h:
        raise Stop(409, "This update does not wait any more.")
    x.args = {"request": {"id": job_id, "action": "check"}} | ({"status": x.args["checked"]} if x.args.get("checked") else {})
    x.state, x.ended = "stopped", tasks.now()
    c.audit("Update taken back", h["version"], "It waited for the end of what ran")
    c.s.commit()
    return {"id": job_id}


@router.post("/updates/back")
def go_back(server: str | None = None, c: Ctx = Depends(maint)):
    """Go back: POST /api/updates/back. Maintenance admins only.

    Activity: "Going back asked".
    """
    hist = _read("history.json", [])
    if not hist:
        raise Stop(409, "There is no earlier version to go back to.")
    job = secrets.token_hex(8)
    _ask(c, job, "back", server)
    c.audit("Going back asked", hist[0].get("ver", ""), "to the version before")
    c.s.commit()
    return {"id": job}
