"""2.5f: Maintenance, Restore to any minute: the database of any second of the last 30 days, beside the one in use.

Asked for 2.3 (item 7, 16 December; the sample is demo-2.3, Maintenance). pgBackRest keeps in a bucket of Nutanix Objects,
encrypted, a full backup each week, a differential each night and every change (WAL) as it happens. Maintenance admins only.

The page asks; the updater of the server that holds the moving address does the work with scripts/pitr.sh, from its fixed list
(routes/ha.py hands it over). The bucket's keys and the key of its encryption cross over once as a one-shot file, and are kept sealed
in the setting "pitr"; the break-glass file carries them, because without the encryption key nobody opens the bucket.

A restored minute goes into a new database first, never over the one in use: the page compares the two, then keeps it as a backup
file, switches everyone to it, or drops it. Only the database that comes with IT Factory: your own PostgreSQL is backed up there.
"""

import datetime as dt
import json
import os
import re
import secrets
import ssl
from urllib.parse import urlsplit

from fastapi import Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, text

from ..answer import APIRouter
from .. import config, relay, replication, s3, web
from ..core import Ctx, Stop, get_setting, maint, put_setting, secret_setting
from ..net import Refused
from ..tables import Task, now
from . import ha

router = APIRouter(prefix="/api")
KEY = "pitr"
BUCKET = "it-factory-pitr"
WHEN = re.compile(r"^20\d\d-[01]\d-[0-3]\dT[0-2]\d:[0-5]\d:[0-5]\dZ$")
FILE = re.compile(r"^it-factory-minute-\d{4}-\d{2}-\d{2}-\d{6}\.dump$")
OPS = {"pitr-on", "pitr-off", "pitr-backup", "pitr-restore", "pitr-keep", "pitr-switch", "pitr-drop"}
COUNTS = (("account", "Vault accounts"), ("element", "Components"), ("demand", "IT demands"), ("audit", "Lines of Activity"))
OWN = "IT Factory uses your own PostgreSQL: back it up there. Restore to any minute is for the database that comes with IT Factory."


def mode() -> str:
    """Where the data is: builtin (one or two servers), patroni (three), external (your own PostgreSQL)."""
    on = ha._hello().get("profiles") or []
    return "patroni" if "ha3" in on else "builtin" if "builtin-db" in on else "external"


def state() -> dict:
    """What the script of this server says: is it on, its backups, the restored minute, the files."""
    st = ha._hello().get("pitr")
    return st if isinstance(st, dict) else {}


def kept(s) -> tuple[dict, dict]:
    """The bucket, and what is sealed: its secret key and the key of its encryption."""
    raw = secret_setting(s, KEY)
    return get_setting(s, KEY), json.loads(raw) if raw else {}


def folder() -> str:
    """Where the script puts the backup file of a minute for the page: readable by IT Factory only, kept one day."""
    return os.path.join(config.UPDATES_DIR, "minutes")


def _files() -> list[dict]:
    try:
        found = [e for e in os.scandir(folder()) if FILE.match(e.name) and e.is_file(follow_symlinks=False)]
    except OSError:
        return []
    rows = [{"name": e.name, "size": e.stat().st_size, "at": dt.datetime.fromtimestamp(e.stat().st_mtime, dt.timezone.utc).isoformat(timespec="seconds")} for e in found]
    return sorted(rows, key=lambda x: x["at"], reverse=True)


def _archived(c: Ctx) -> dict:
    """The last change that PostgreSQL gave to the bucket, and the last one it could not give."""
    row = c.s.execute(text("SELECT last_archived_time, last_failed_time, failed_count FROM pg_stat_archiver")).one()
    at, bad = row[0], row[1]
    return {"at": at.isoformat(timespec="seconds") if at else "", "bad": bad.isoformat(timespec="seconds") if bad and (at is None or bad > at) else ""}


def _now(c: Ctx) -> dict:
    return {k: c.s.execute(text(f"SELECT count(*) FROM {k}")).scalar() for k, _ in COUNTS}  # noqa: S608  the four names above


def view(c: Ctx) -> dict:
    """What the page shows."""
    ha._ends(c)
    cfg, sec = kept(c.s)
    exp, exp_sec = replication.s3_settings(c.s)
    st, m = state(), mode()
    sw = st.get("switched") or {}
    if sw.get("at") and str(cfg.get("said") or "") < sw["at"]:  # this database came with a switch: the one that asked for it is the other one
        c.audit("Everyone on a restored minute", str(sw.get("when", "")), f"The database before is in {sw.get('before', '')} on the server")
        cfg = cfg | {"said": sw["at"]}
        put_setting(c.s, KEY, cfg)
        c.s.commit()
    why = OWN if m == "external" else ha.can_ask()
    busy = ha._busy(c)
    last = c.s.scalars(select(Task).where(Task.kind == "ha").order_by(Task.started.desc()).limit(40)).all()
    mine = next((x for x in last if ((x.args or {}).get("request") or {}).get("op") in OPS), None)
    op = ((mine.args or {}).get("request") or {}).get("op", "") if mine is not None else ""
    got = (relay.status(c.s, mine.id) or {}) if mine is not None else {}
    return {"ready": not why, "why": why, "mode": m, "on": bool(st.get("on")), "state": st, "archived": _archived(c) if st.get("on") else {}, "now": _now(c), "files": _files(),
            "words": dict(COUNTS),
            "cfg": {k: cfg.get(k, "") for k in ("endpoint", "bucket", "region", "access", "at", "by")} | {"hasSecret": bool(sec.get("secret")), "export": bool(cfg.get("export"))},
            "export": {"endpoint": exp["endpoint"], "region": exp["region"], "access": exp["access"], "bucket": exp["bucket"], "hasSecret": bool(exp_sec.get("secret"))},
            "running": {"id": busy.id, "title": busy.title, "op": ((busy.args or {}).get("request") or {}).get("op", "")} if busy else None,
            "last": {"id": mine.id, "op": op, "title": mine.title, "state": got.get("state") or mine.state, "error": str(got.get("error") or "")[:400],
                     "ended": mine.ended.isoformat(timespec="seconds") if mine.ended else ""} if mine is not None else None}


@router.get("/pitr")
def pitr(c: Ctx = Depends(maint)):
    """Restore to any minute: GET /api/pitr. Maintenance admins only."""
    return view(c)


class OnIn(BaseModel):
    """What the browser sends to POST /api/pitr/on. An empty secret keeps the one saved."""
    export: bool = False  # the address and the keys of the S3 export (Maintenance, Replication)
    endpoint: str = Field("", max_length=200)
    bucket: str = Field(BUCKET, max_length=63)
    region: str = Field("us-east-1", max_length=32)
    access: str = Field("", max_length=128)
    secret: str = Field("", max_length=256)


def _cas(c: Ctx) -> str:
    """The certificate authorities that pgBackRest trusts: those published in IT Factory, and the public ones, as every call of IT Factory."""
    path = ssl.get_default_verify_paths().cafile or ""
    public = ""
    if path and os.path.isfile(path):
        with open(path, encoding="utf-8", errors="replace") as f:
            public = f.read()
    return (web.published_cas(c.s).strip() + "\n" + public).strip() + "\n"


def _here(c: Ctx) -> None:
    if mode() == "external":
        raise Stop(409, OWN)
    if not state().get("on"):
        raise Stop(409, "Restore to any minute is not on.")


@router.post("/pitr/on")
def turn_on(body: OnIn, c: Ctx = Depends(maint)):
    """Turn it on: POST /api/pitr/on. Maintenance admins only.

    The bucket is tried first, with a small file. Then pgBackRest on every server, archiving on (PostgreSQL restarts once), the first
    full backup. Activity: "Restore to any minute asked", then "Restore to any minute turned on" or "... not turned on" with the reason.
    """
    if mode() == "external":
        raise Stop(409, OWN)
    if state().get("on"):
        raise Stop(409, "Restore to any minute is on already.")
    was, sec = kept(c.s)
    if body.export:
        exp, exp_sec = replication.s3_settings(c.s)
        if not exp["endpoint"] or not exp_sec.get("secret"):
            raise Stop(409, "The export to S3 has no address or no keys yet: Maintenance, Replication. Or give those of this bucket.")
        endpoint, region, access, secret = exp["endpoint"], exp["region"], exp["access"], exp_sec["secret"]
    else:
        endpoint, region, access = body.endpoint.strip().rstrip("/"), body.region.strip() or "us-east-1", body.access.strip()
        secret = body.secret.strip() or sec.get("secret", "")
    bucket = body.bucket.strip()
    if re.fullmatch(r"[\d.]+", urlsplit(endpoint).hostname or ""):  # the database reaches it by its name (scripts/pitr.sh, way_out)
        raise Stop(400, "Give the name of Nutanix Objects, as in its certificate, not its address.")
    try:
        b = s3.Bucket(endpoint, bucket, access, secret, region, web.published_cas(c.s))
        key = f"it-factory-test-{secrets.token_hex(4)}.txt"
        b.put(key, b"IT Factory test, deleted at once.\n")
        found = any(x["key"] == key for x in b.list(key))
        b.delete(key)
    except Refused as e:
        raise Stop(400, str(e)) from None
    if not found:
        raise Stop(400, "The test file was written but the bucket does not list it.")
    # the same bucket again: the key of its encryption stays, else its backups could not be read any more
    same = (was.get("endpoint"), was.get("bucket")) == (endpoint, bucket) and sec.get("pass")
    lock = sec["pass"] if same else secrets.token_hex(32)
    p = urlsplit(endpoint)
    job = ha._ask(c, "pitr-on", [], "Turn on Restore to any minute", ext="s3", secret=json.dumps(
        {"endpoint": p.hostname, "port": str(p.port or 443), "region": region, "bucket": bucket, "access": access, "secret": secret, "pass": lock, "ca": _cas(c)}))
    put_setting(c.s, KEY, {"endpoint": endpoint, "bucket": bucket, "region": region, "access": access, "export": body.export, "at": now().isoformat(timespec="seconds"),
                           "by": c.name or c.me}, json.dumps({"secret": secret, "pass": lock}))
    c.audit("Restore to any minute asked", f"{bucket} on {endpoint}")
    c.s.commit()
    return {"id": job, **view(c)}


class ConfirmIn(BaseModel):
    """A word typed to confirm."""
    confirm: str = Field("", max_length=20)


@router.post("/pitr/off")
def turn_off(body: ConfirmIn, c: Ctx = Depends(maint)):
    """Turn it off: POST /api/pitr/off. What is in the bucket stays there. Maintenance admins only."""
    _here(c)
    if body.confirm.strip().lower() != "off":
        raise Stop(400, "Type off to confirm.")
    job = ha._ask(c, "pitr-off", [], "Turn off Restore to any minute")
    c.s.commit()
    return {"id": job, **view(c)}


class BackupIn(BaseModel):
    """What the browser sends to POST /api/pitr/backup."""
    kind: str = Field("diff", pattern="^(full|diff)$")


@router.post("/pitr/backup")
def backup(body: BackupIn, c: Ctx = Depends(maint)):
    """Back up now, in full or the differences: POST /api/pitr/backup. Maintenance admins only."""
    _here(c)
    job = ha._ask(c, "pitr-backup", [body.kind], "Full backup" if body.kind == "full" else "Differential backup")
    c.s.commit()
    return {"id": job, **view(c)}


class WhenIn(BaseModel):
    """What the browser sends to POST /api/pitr/restore: a second, in UTC, such as 2026-12-16T09:41:00Z."""
    when: str = Field(max_length=20)


@router.post("/pitr/restore")
def restore(body: WhenIn, c: Ctx = Depends(maint)):
    """Restore a minute into a new database: POST /api/pitr/restore. Nothing changes in the one in use. Maintenance admins only."""
    _here(c)
    if not WHEN.match(body.when):
        raise Stop(400, "Give a day and a time, to the second.")
    try:
        t = dt.datetime.fromisoformat(body.when)
    except ValueError:
        raise Stop(400, "This day does not exist.") from None
    if t > now():
        raise Stop(400, "That minute is still to come.")
    first = state().get("from") or ""
    if not first:
        raise Stop(409, "There is no backup in the bucket yet.")
    if t < dt.datetime.fromisoformat(first):
        raise Stop(400, "That minute is before the oldest backup.")
    job = ha._ask(c, "pitr-restore", [body.when], f"Restore {body.when[:10]} {body.when[11:19]} UTC beside the database")
    c.s.commit()
    return {"id": job, **view(c)}


def _copy(c: Ctx) -> str:
    _here(c)
    when = str((state().get("copy") or {}).get("when") or "")
    if not when:
        raise Stop(409, "There is no restored minute: restore one first.")
    return when


@router.post("/pitr/keep")
def keep(c: Ctx = Depends(maint)):
    """The restored minute as a backup file, on the server and for download: POST /api/pitr/keep. Maintenance admins only."""
    when = _copy(c)
    job = ha._ask(c, "pitr-keep", [], f"Keep {when[:10]} {when[11:19]} UTC as a backup file")
    c.s.commit()
    return {"id": job, **view(c)}


@router.post("/pitr/switch")
def switch(body: ConfirmIn, c: Ctx = Depends(maint)):
    """Everyone on the restored minute: POST /api/pitr/switch. The database in use is saved first (backup.sh). Maintenance admins only.

    Activity here: "Switch to a restored minute asked". The database that says it is the one that leaves: the one that comes says
    "Everyone on a restored minute" at its first page (view), from what the script wrote.
    """
    when = _copy(c)
    if body.confirm.strip().lower() != "switch":
        raise Stop(400, "Type switch to confirm.")
    job = ha._ask(c, "pitr-switch", [], f"Switch to {when[:10]} {when[11:19]} UTC")
    c.audit("Switch to a restored minute asked", when)
    c.s.commit()
    return {"id": job, **view(c)}


@router.post("/pitr/drop")
def drop(c: Ctx = Depends(maint)):
    """Drop the restored minute: POST /api/pitr/drop. The database in use is not touched. Maintenance admins only."""
    when = _copy(c)
    job = ha._ask(c, "pitr-drop", [], f"Drop the restored {when[:10]} {when[11:19]} UTC")
    c.s.commit()
    return {"id": job, **view(c)}


@router.get("/pitr/file/{name}")
def take(name: str, c: Ctx = Depends(maint)):
    """The backup file of a minute: GET /api/pitr/file/{name}. Maintenance admins only. Activity: "Restored minute downloaded"."""
    path = os.path.join(folder(), name)
    if not FILE.match(name) or not os.path.isfile(path):
        raise Stop(404, "This file is gone: it is kept one day for the page. The one in backups, on the server, stays.")
    c.audit("Restored minute downloaded", name)
    c.s.commit()
    return FileResponse(path, media_type="application/octet-stream", filename=name, headers={"Cache-Control": "no-store"})
