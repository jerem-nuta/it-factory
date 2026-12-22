"""2.5e: how to read an NSX Manager (itfactory/nsx.py): its address, a read-only vault account, at each automatic scan or not, and what it has."""

import re

from fastapi import Depends
from pydantic import BaseModel, Field

from ..answer import APIRouter
from .. import accfor, nsx, prism, tasks
from ..automation import _account
from ..core import Ctx, Stop, admin, client_ip, get_setting, put_setting
from ..net import Refused
from ..tables import Element
from .ndb import _comp

router = APIRouter(prefix="/api")


class NsxIn(BaseModel):
    """How to read an NSX Manager."""

    url: str = Field(min_length=8, max_length=300)
    acc: str = Field(max_length=32)
    env: str = Field("", max_length=40)
    on: bool = True
    add: bool = True  # its Tier-1 gateways, segments, external networks and VLANs are added at each reading


def _read(c: Ctx, x: Element) -> dict:
    tid = tasks.begin(c.s, "nsx", x.id, f"Read NSX {x.name}", by=c.me, by_name=c.name)
    c.s.commit()
    work = tasks.Work(tid)
    try:
        words = nsx.run_one(c.s, x, c.me, client_ip(c.request))
    except Refused as e:
        c.s.commit()
        work.end("failed", str(e)[:600])
        return c.done(ok=False, error=str(e))
    c.s.commit()
    work.end("done", ", ".join(words)[:600])
    return c.done(ok=True, lines=words)


@router.put("/components/{component_id}/nsx")
def set_nsx(component_id: str, body: NsxIn, c: Ctx = Depends(admin)):
    """Read this component as an NSX Manager, then read it at once: PUT /api/components/{id}/nsx. Admins."""
    x = _comp(c, component_id)
    if x.kind != nsx.KIND:
        raise Stop(400, f"Only a component of the type {nsx.KIND} is read this way.")
    url = body.url.strip().rstrip("/")
    if not re.fullmatch(r"https://[A-Za-z0-9.\-\[\]:]+(:\d{1,5})?", url):
        raise Stop(400, "Give the address of NSX Manager, such as https://nsx.emeagso2026.local")
    try:
        _account(c.s, {"acc": body.acc, "env": body.env, "name": "NSX"})
    except Refused as e:
        raise Stop(400, str(e)) from None
    x.meta = {**(x.meta or {}), "nsx": {**((x.meta or {}).get("nsx") or {}), "url": url, "acc": body.acc, "env": body.env, "on": body.on, "add": body.add}}
    accfor.fill(c, body.acc, x)
    c.audit("NSX reading set", x.name, f"{url}, {'at each automatic scan' if body.on else 'by hand only'}, {'adds what it finds' if body.add else 'adds nothing'}")
    return _read(c, x)


@router.post("/components/{component_id}/nsx/read")
def read_nsx(component_id: str, c: Ctx = Depends(admin)):
    """Read NSX now: POST /api/components/{id}/nsx/read. Admins."""
    x = _comp(c, component_id)
    if not ((x.meta or {}).get("nsx") or {}).get("url"):
        raise Stop(400, "Choose first how to read this NSX Manager.")
    if tasks.live(c.s, "nsx", x.id):
        raise Stop(409, f"{x.name} is being read now.")
    return _read(c, x)


@router.get("/components/{component_id}/nsx")
def what(component_id: str, c: Ctx = Depends(admin)):
    """What an NSX Manager has: its gateways, its segments and its VLANs: GET /api/components/{id}/nsx. Admins."""
    x = _comp(c, component_id)
    kept = get_setting(c.s, nsx.key(x), {})
    t0s = {t["id"]: t["name"] for t in kept.get("t0s") or []}
    said = {t["id"]: t["said"] for t in kept.get("t1s") or []}
    where = lambda on: said.get(on) or t0s.get(on) or ("another gateway" if on else "")  # noqa: E731
    return {"at": kept.get("at", ""), "version": kept.get("version", ""), "vcs": kept.get("vcs") or [],
            "t0s": [{"name": t["name"], "asn": t["asn"], "up": t["up"], "peers": t["peers"]} for t in kept.get("t0s") or []],
            "t1s": [{"name": v["name"], "said": t["said"], "t0": v["t0"], "mode": v["mode"], "subnets": v["subnets"]} for v, t in zip(nsx.vpcs(kept), kept.get("t1s") or [], strict=True)],
            "alone": [{"name": s["name"], "cidr": s["cidr"], "on": where(s["on"])} for s in nsx.alone(kept)][:500],
            "vlans": [{"name": s["name"], "vlans": s["vlans"]} for s in kept.get("segs") or [] if s["vlans"]][:500]}


@router.delete("/components/{component_id}/nsx")
def forget_nsx(component_id: str, c: Ctx = Depends(admin)):
    """Stop reading NSX: DELETE /api/components/{id}/nsx. What was read goes with it; what it added stays. Admins."""
    x = _comp(c, component_id)
    x.meta = {k: v for k, v in (x.meta or {}).items() if k != "nsx"}
    for k in (nsx.key(x), prism.vpcs_key(x), prism.nets_key(x)):
        put_setting(c.s, k, {})
    c.audit("NSX reading removed", x.name)
    return c.done()
