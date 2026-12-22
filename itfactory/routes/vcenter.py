"""2.4a: reading a vCenter (vcenter.py): how to read it, Read now, Look for clusters, Add the ticked clusters, Network, Port groups.

Admins only, as for Prism Central. The account comes from the vault and must open without approval; it should hold the vCenter role
Read-only, given at the top of the inventory and propagated. Nothing is ever written to vCenter.
"""

import re

from fastapi import Depends
from pydantic import BaseModel, Field

from ..answer import APIRouter
from .. import accfor, tasks, vcenter
from ..core import Ctx, Stop, admin, client_ip
from ..net import Refused
from ..tables import Element

router = APIRouter(prefix="/api")


class VcIn(BaseModel):
    """What the browser sends to PUT /api/components/{component_id}/vcenter."""
    url: str = Field(min_length=8, max_length=300)
    acc: str = Field(max_length=32)
    env: str = Field("", max_length=40)
    on: bool = True  # read again at each automatic scan
    add: bool = False  # 2.5a: at each reading, add its new clusters and hosts, and its subnets (adds.py)


class PickIn(BaseModel):
    """The clusters ticked: POST /api/components/{component_id}/vcenter/clusters/add."""
    keys: list[str] = Field(default_factory=list, max_length=100)


def _vc(c: Ctx, component_id: str) -> Element:
    x = c.s.get(Element, component_id)
    if x is None:
        raise Stop(404, "This component is not there any more.")
    if x.kind != "vCenter":
        raise Stop(400, "Only a component of type vCenter is read this way.")
    return x


def _now(c: Ctx, x: Element) -> dict:
    """Read now, in the request, as a task: the Running tasks panel shows it."""
    tid = vcenter.reading(c.s, x, c.me, c.name, work=False)
    c.s.commit()
    work = tasks.Work(tid)
    try:
        lines = vcenter.run_one(c.s, x, c.me, client_ip(c.request))
    except Refused as e:
        c.s.commit()
        work.end("failed", str(e))
        return c.done(ok=False, error=str(e))
    c.s.commit()
    work.end("done", "; ".join(lines)[:600])
    return c.done(ok=True, lines=lines)


@router.put("/components/{component_id}/vcenter")
def set_vcenter(component_id: str, body: VcIn, c: Ctx = Depends(admin)):
    """Choose how to read a vCenter, then read it at once so that the admin sees whether it works. Admins only.

    Activity: "vCenter reading set", then "vCenter read" or "vCenter not read".
    """
    x = _vc(c, component_id)
    url = body.url.strip().rstrip("/")
    if not re.fullmatch(r"https://[A-Za-z0-9.\-\[\]:]+(:\d{1,5})?", url):
        raise Stop(400, "Give the address of vCenter, such as https://vcenter.emeagso2026.local")
    cfg = {"url": url, "acc": body.acc, "env": body.env, "on": body.on, "add": body.add}
    try:
        vcenter.credentials(c.s, cfg)
    except Refused as e:
        raise Stop(400, str(e)) from None
    x.meta = {**(x.meta or {}), "vc": {**((x.meta or {}).get("vc") or {}), **cfg}}
    accfor.fill(c, body.acc, x)
    c.audit("vCenter reading set", x.name, f"{url}, {'at each automatic scan' if body.on else 'by hand only'}" + (", adding what the readings find" if body.add else ""))
    if tasks.live(c.s, "vcenter", x.id):
        raise Stop(409, f"{x.name} is being read now. Wait for the end: the Running tasks panel shows it.")
    return _now(c, x)


@router.post("/components/{component_id}/vcenter/read")
def read_vcenter(component_id: str, c: Ctx = Depends(admin)):
    """Read a vCenter now: POST /api/components/{component_id}/vcenter/read. Admins only."""
    x = _vc(c, component_id)
    if not ((x.meta or {}).get("vc") or {}).get("url"):
        raise Stop(400, "Choose first how to read this vCenter.")
    if tasks.live(c.s, "vcenter", x.id):
        raise Stop(409, f"{x.name} is being read now. Wait for the end: the Running tasks panel shows it.")
    return _now(c, x)


@router.delete("/components/{component_id}/vcenter")
def stop_vcenter(component_id: str, c: Ctx = Depends(admin)):
    """Stop reading a vCenter. What was read stays until the component is deleted. Admins only. Activity: "vCenter reading stopped"."""
    x = _vc(c, component_id)
    x.meta = {k: v for k, v in (x.meta or {}).items() if k != "vc"}
    c.audit("vCenter reading stopped", x.name)
    return c.done()


@router.post("/components/{component_id}/vcenter/clusters")
def look_clusters(component_id: str, c: Ctx = Depends(admin)):
    """Look for clusters: what the last reading has, new or already in Components, nothing changed. Admins only."""
    x = _vc(c, component_id)
    return {"clusters": vcenter.look(c, x, None)}


@router.post("/components/{component_id}/vcenter/clusters/add")
def add_clusters(component_id: str, body: PickIn, c: Ctx = Depends(admin)):
    """Add the ticked clusters with their ESXi hosts, through the cluster form. Admins only. Activity: "Clusters added from vCenter"."""
    x = _vc(c, component_id)
    res = vcenter.look(c, x, set(body.keys))
    done = [f"{r['as']}: " + ("; ".join(r["changes"]) or f"{len(r['hosts'])} host(s), {r['storage'] or 'storage not read'}") for r in res if r["done"]]
    if not done:
        return c.done(clusters=res)
    c.audit("Clusters added from vCenter", x.name, "; ".join(done)[:3000])
    # 2.5a: read again at once, so that their VMs and their versions are there (Jerem, 18 December 14:55); a reading that fails leaves the clusters
    if not ((x.meta or {}).get("vc") or {}).get("url") or tasks.live(c.s, "vcenter", x.id):
        return c.done(clusters=res)
    return _now(c, x) | {"clusters": res}


@router.get("/vcenter/portgroups")
def list_port_groups(c: Ctx = Depends(admin)):
    """Network, Port groups: every port group of every vCenter read, matched to Network by VLAN. Admins only."""
    return vcenter.port_groups(c.s)
