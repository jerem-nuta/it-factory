"""Administration, Updates: an admin uploads a signed update; the updater service of the server checks it, installs it, or goes back.

IT Factory only drops files in a folder it shares with the updater (config.UPDATES_DIR) and reads its answers. It never changes its own
code: the updater (scripts/updater.py, as root on the server) accepts nothing that is not signed by a key in /etc/it-factory/update-signers.
"""

import json
import os
import re
import secrets

from fastapi import APIRouter, Depends, File, UploadFile

from .. import __version__, config
from ..core import Ctx, Stop, admin

router = APIRouter(prefix="/api")
MAX = 100 * 1024 * 1024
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


def _ask(c: Ctx, job: str, action: str, **more) -> None:
    if not ready():
        raise Stop(503, "The updater is not installed on this server. See Administration, Updates.")
    path = os.path.join(config.UPDATES_DIR, "requests", job + ".json")
    with open(path + ".part", "w") as f:
        json.dump({"id": job, "action": action, "by": c.me, **more}, f)
    os.replace(path + ".part", path)


def _job(job_id: str) -> dict:
    if not JOB.match(job_id):
        raise Stop(404, "There is no such update.")
    return _read(os.path.join("status", job_id + ".json"), None) or {"id": job_id, "state": "waiting"}


@router.get("/updates")
def updates(c: Ctx = Depends(admin)):
    """Updates: GET /api/updates. Admins only."""
    hello = _read("updater.json", {})
    jobs = []
    try:
        st = os.path.join(config.UPDATES_DIR, "status")
        jobs = sorted(os.listdir(st), key=lambda f: os.path.getmtime(os.path.join(st, f)))
    except OSError:
        pass
    last = _read(os.path.join("status", jobs[-1]), None) if jobs else None
    return {"version": __version__, "ready": ready(), "signers": hello.get("signers", []), "history": _read("history.json", []), "gone": _read("gone.json", []),
            "last": last if last and last.get("action") in ("install", "back") else None}


@router.post("/updates")
def upload(file: UploadFile = File(), c: Ctx = Depends(admin)):
    """Upload: POST /api/updates. Admins only.

    Activity: "Update file sent to check".
    """
    if not ready():
        raise Stop(503, "The updater is not installed on this server. See Administration, Updates.")
    data = file.file.read(MAX + 1)
    if len(data) > MAX:
        raise Stop(400, "This file is larger than 100 MB.")
    job = secrets.token_hex(8)
    with open(os.path.join(config.UPDATES_DIR, "inbox", job + ".bundle"), "wb") as f:
        f.write(data)
    _ask(c, job, "check")
    c.audit("Update file sent to check", (file.filename or "")[:200], f"{len(data)} bytes")
    c.s.commit()
    return {"id": job}


@router.get("/updates/{job_id}")
def job(job_id: str, c: Ctx = Depends(admin)):
    """Job: GET /api/updates/{job_id}. Admins only."""
    return _job(job_id)


@router.post("/updates/{job_id}/install")
def install(job_id: str, c: Ctx = Depends(admin)):
    """Install: POST /api/updates/{job_id}/install. Admins only.

    Activity: "Update asked".
    """
    st = _job(job_id)
    if st.get("state") != "checked":
        raise Stop(409, "This file has not passed the checks.")
    _ask(c, job_id, "install")
    c.audit("Update asked", st.get("version", ""), f"from {__version__}")
    c.s.commit()
    return {"id": job_id}


@router.post("/updates/back")
def go_back(c: Ctx = Depends(admin)):
    """Go back: POST /api/updates/back. Admins only.

    Activity: "Going back asked".
    """
    hist = _read("history.json", [])
    if not hist:
        raise Stop(409, "There is no earlier version to go back to.")
    job = secrets.token_hex(8)
    _ask(c, job, "back")
    c.audit("Going back asked", hist[0].get("ver", ""), "to the version before")
    c.s.commit()
    return {"id": job}
