"""2.3c: how to read an NDB server (itfactory/ndb.py): its address, a read-only vault account, at each automatic scan or not."""

import re

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .. import ndb, tasks
from ..automation import _account
from ..companymap import World
from ..core import Ctx, Stop, admin, client_ip, get_setting
from ..net import Refused
from ..tables import Element

router = APIRouter(prefix="/api")


class NdbIn(BaseModel):
    """How to read an NDB server."""

    url: str = Field(min_length=8, max_length=300)
    acc: str = Field(max_length=32)
    env: str = Field("", max_length=40)
    on: bool = True


def _comp(c: Ctx, cid: str) -> Element:
    x = c.s.get(Element, cid)
    if x is None:
        raise Stop(404, "This component does not exist any more.")
    return x


def _read(c: Ctx, x: Element) -> dict:
    tid = tasks.begin(c.s, "ndb", x.id, f"Read NDB {x.name}", by=c.me, by_name=c.name)
    c.s.commit()
    work = tasks.Work(tid)
    try:
        words = ndb.run_one(c.s, x, c.me, client_ip(c.request))
    except Refused as e:
        c.s.commit()
        work.end("failed", str(e)[:600])
        return c.done(ok=False, error=str(e))
    c.s.commit()
    work.end("done", ", ".join(words)[:600])
    return c.done(ok=True, lines=words)


@router.put("/components/{component_id}/ndb")
def set_ndb(component_id: str, body: NdbIn, c: Ctx = Depends(admin)):
    """Read this component as an NDB server, then read it at once: PUT /api/components/{id}/ndb. Admins."""
    x = _comp(c, component_id)
    url = body.url.strip().rstrip("/")
    if not re.fullmatch(r"https://[A-Za-z0-9.\-\[\]:]+(:\d{1,5})?", url):
        raise Stop(400, "Give the address of NDB, such as https://ndb.emeagso2026.local")
    try:
        _account(c.s, {"acc": body.acc, "env": body.env, "name": "NDB"})
    except Refused as e:
        raise Stop(400, str(e)) from None
    x.meta = {**(x.meta or {}), "ndb": {**((x.meta or {}).get("ndb") or {}), "url": url, "acc": body.acc, "env": body.env, "on": body.on}}
    c.audit("NDB reading set", x.name, f"{url}, {'at each automatic scan' if body.on else 'by hand only'}")
    return _read(c, x)


@router.get("/components/{component_id}/ndb")
def names(component_id: str, c: Ctx = Depends(admin)):
    """2.5d: each DB server of an NDB server with its VM, or none found, and its databases with every name: GET /api/components/{id}/ndb. Admins."""
    x = _comp(c, component_id)
    cfg = (x.meta or {}).get("ndb") or {}
    kept = get_setting(c.s, ndb.key(x), {})
    rows = World(c).dbs().table(x)
    run = {d["id"] for r in rows for d in r["dbs"]}
    loose = [{"name": d["name"], "engine": ndb.engine(d.get("engine", ""))} for d in ndb.Index.databases_of(kept) if d["id"] not in run]
    return {"at": kept.get("at", ""), "err": cfg.get("err", ""), "servers": [{k: v for k, v in r.items() if k != "ref"} for r in rows], "loose": loose[:200],
            "noVm": sum(1 for r in rows if r["vm"] is None)}


@router.post("/components/{component_id}/ndb/read")
def read_ndb(component_id: str, c: Ctx = Depends(admin)):
    """Read NDB now: POST /api/components/{id}/ndb/read. Admins."""
    x = _comp(c, component_id)
    if not ((x.meta or {}).get("ndb") or {}).get("url"):
        raise Stop(400, "Choose first how to read this NDB server.")
    if tasks.live(c.s, "ndb", x.id):
        raise Stop(409, f"{x.name} is being read now.")
    return _read(c, x)


@router.delete("/components/{component_id}/ndb")
def forget_ndb(component_id: str, c: Ctx = Depends(admin)):
    """Stop reading NDB: DELETE /api/components/{id}/ndb. What was read goes with it. Admins."""
    from ..core import put_setting

    x = _comp(c, component_id)
    x.meta = {k: v for k, v in (x.meta or {}).items() if k != "ndb"}
    put_setting(c.s, ndb.key(x), {})
    c.audit("NDB reading removed", x.name)
    return c.done()
