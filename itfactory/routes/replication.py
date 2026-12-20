"""Administration, Replication (2.0). Maintenance admins only.

The copies of the app, the streaming replica, the standby from backups, and the encrypted export to S3.
See replication.py for the four designs.
"""

import json
import secrets

from fastapi import Depends
from pydantic import BaseModel, Field

from ..answer import APIRouter
from .. import replication
from ..core import Ctx, Stop, get_setting, maint, put_setting
from ..net import Refused
from ..tables import now

router = APIRouter(prefix="/api")


def view(c: Ctx) -> dict:
    """Everything the Replication page shows. The secrets are never sent: only whether they are set."""
    cfg, sec = replication.s3_settings(c.s)
    from ..scanner import next_slot
    nxt = next_slot({"every": int(cfg["every"]), "at": cfg["at"]}, now()).isoformat(timespec="minutes") if cfg["on"] else ""
    return {"copies": replication.copies(c.s), "me": replication.me(), "streaming": replication.streaming(c.s),
            "standby": get_setting(c.s, "standby"),
            "s3": {k: v for k, v in cfg.items() if k != "last"} | {"hasSecret": bool(sec.get("secret")), "hasPassword": bool(sec.get("password")), "next": nxt}}


@router.get("/replication")
def status(c: Ctx = Depends(maint)):
    """What the Replication page shows: copies, streaming replica, standby, S3 export. Maintenance admins only."""
    return view(c)


class S3In(BaseModel):
    """What the browser sends to PUT /api/replication/s3. An empty secret or password keeps the one saved."""
    on: bool = False
    endpoint: str = Field("", max_length=200)
    bucket: str = Field("", max_length=63)
    prefix: str = Field("itfactory/", max_length=100)
    region: str = Field("us-east-1", max_length=40)
    access: str = Field("", max_length=200)
    secret: str = Field("", max_length=300)
    password: str = Field("", max_length=200)
    every: int = Field(24, ge=1, le=168)
    at: str = Field("02", pattern=r"^([01]\d|2[0-3])$")
    keep: int = Field(14, ge=1, le=365)


def _settings(c: Ctx, body: S3In) -> tuple[dict, dict]:
    cfg, sec = replication.s3_settings(c.s)
    new_sec = {"secret": body.secret.strip() or sec.get("secret", ""), "password": body.password or sec.get("password", "")}
    if body.password and len(body.password) < 12:
        raise Stop(400, "The export password needs at least 12 characters.")
    new = {**cfg, "on": body.on, "endpoint": body.endpoint.strip().rstrip("/"), "bucket": body.bucket.strip(), "prefix": body.prefix.strip(),
           "region": body.region.strip() or "us-east-1", "access": body.access.strip(), "every": body.every, "at": body.at, "keep": body.keep}
    if body.on or new["endpoint"]:
        try:
            replication.s3.Bucket(new["endpoint"], new["bucket"], new["access"], new_sec["secret"], new["region"])
        except Refused as e:
            raise Stop(400, str(e)) from None
    if body.on and not new_sec["password"]:
        raise Stop(400, "Set the export password: the copies are locked with it. Keep it apart from the master key.")
    return new, new_sec


@router.put("/replication/s3")
def save_s3(body: S3In, c: Ctx = Depends(maint)):
    """Save the S3 export settings. Activity: "S3 export settings changed" (never the keys)."""
    new, sec = _settings(c, body)
    put_setting(c.s, "s3", new, json.dumps(sec))
    c.audit("S3 export settings changed", f"{new['bucket']} on {new['endpoint']}" if new["endpoint"] else "",
            ("on, every " + str(new["every"]) + " hours, keep " + str(new["keep"])) if new["on"] else "off")
    return c.done(repl=view(c))


@router.post("/replication/s3/test")
def test_s3(c: Ctx = Depends(maint)):
    """Write a small file in the bucket, list it, delete it: proves the address, the keys and the rights. Maintenance admins only."""
    cfg, _ = replication.s3_settings(c.s)
    try:
        b = replication.bucket(c.s)
        key = f"{replication.prefix(cfg)}it-factory-test-{secrets.token_hex(4)}.txt"
        b.put(key, b"IT Factory test, deleted at once.\n")
        found = any(x["key"] == key for x in b.list(key))
        b.delete(key)
    except Refused as e:
        c.audit("S3 export tested", cfg["bucket"], f"failed: {e}")
        c.s.commit()
        raise Stop(400, str(e)) from None
    if not found:
        raise Stop(400, "The test file was written but the bucket does not list it.")
    c.audit("S3 export tested", cfg["bucket"], "write, list and delete work")
    return c.done(ok=True)


@router.post("/replication/s3/export")
def export(c: Ctx = Depends(maint)):
    """Send an export now. Activity: "Export sent to S3" or "Export to S3 failed"."""
    who, ip = c.me, c.request.client.host if c.request.client else ""
    c.s.commit()
    try:
        res = replication.export_now(who, ip)
    except Refused as e:
        raise Stop(400, str(e)) from None
    c.s.expire_all()
    return c.done(repl=view(c), **res)


@router.post("/replication/s3/list")
def listing(c: Ctx = Depends(maint)):
    """The exports in the bucket, newest first. Maintenance admins only."""
    cfg, _ = replication.s3_settings(c.s)
    try:
        objs = replication.bucket(c.s).list(replication.prefix(cfg) + "it-factory-")
    except Refused as e:
        raise Stop(400, str(e)) from None
    return {"objects": [o for o in reversed(objs) if o["key"].endswith(".itfactory")]}
