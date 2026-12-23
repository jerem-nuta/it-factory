"""2.7c: Live monitoring, and its part of Administration: what is read, the limits, HYCU. See live.py and livepages.py.

Who sees the menu sees what is on their own VMs; admins, and who manages the menu, see everything. Nothing here writes in Prism Central,
in vCenter or in HYCU.
"""

import datetime as dt
import re

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from .. import accfor, hycu, live, livepages, menus
from ..answer import APIRouter
from ..automation import _account
from ..core import Ctx, Stop, get_setting, put_setting, signed_in
from ..net import Refused
from ..tables import Element, now

router = APIRouter(prefix="/api")
KIND = "Backup"  # the type of component HYCU is


class SeenIn(BaseModel):
    """Someone is on it, or not any more."""

    on: bool = True


class RefIn(BaseModel):
    """A VM: v:<cluster>:<id>."""

    ref: str = Field(max_length=200)


class LiveIn(BaseModel):
    """Administration, Live monitoring."""

    on: bool | None = None
    off: list[str] | None = Field(None, max_length=200)
    rules: dict[str, list[int]] | None = None
    days: dict[str, int] | None = None
    backup: dict[str, int] | None = None


class OwnIn(BaseModel):
    """The limits of one cluster; empty: those of everybody."""

    rules: dict[str, list[int]] = Field(default_factory=dict)


class HycuIn(BaseModel):
    """How to read a HYCU controller."""

    id: str = Field("", max_length=32)  # a component, or a new one
    name: str = Field("", max_length=63)
    url: str = Field(min_length=8, max_length=300)
    acc: str = Field(min_length=1, max_length=32)
    env: str = Field("", max_length=40)
    way: str = Field("key", pattern="^(key|password)$")
    ends: str = Field("", max_length=10)


def manager(c: Ctx = Depends(signed_in)) -> Ctx:
    """An admin, or someone who manages the menu."""
    if not menus.manages(c, "live"):
        raise Stop(403, "Only an admin, or a group that manages Live monitoring.")
    return c


@router.get("/live")
def now_(c: Ctx = Depends(signed_in)):
    """What to look at now, and what just happened: GET /api/live."""
    return livepages.page_now(c)


@router.get("/live/clusters")
def clusters(c: Ctx = Depends(signed_in)):
    """Every cluster with its numbers of now: GET /api/live/clusters."""
    return livepages.page_clusters(c)


@router.get("/live/cluster")
def cluster(id: str, hours: int = 6, c: Ctx = Depends(signed_in)):  # noqa: A002  the name in the address
    """One cluster: GET /api/live/cluster?id=<cluster>&hours=6."""
    return livepages.page_cluster(c, id, hours if hours in livepages.HOURS else 6)


@router.get("/live/vms")
def vms(view: str = "look", q: str = "", sort: str = "", up: bool = False, page: int = 0, c: Ctx = Depends(signed_in)):
    """The VMs of this person with their numbers, 100 in a page: GET /api/live/vms?view=look|all|prod|mine|big|off&q=<words>&sort=cpu."""
    return livepages.page_vms(c, view, q[:100], sort, up, max(0, page))


@router.get("/live/vm")
def vm(ref: str, hours: int = 6, c: Ctx = Depends(signed_in)):
    """One VM: GET /api/live/vm?ref=v:<cluster>:<id>&hours=6."""
    return livepages.page_vm(c, ref, hours if hours in livepages.HOURS else 6)


@router.post("/live/vm/now")
def vm_now(body: RefIn, c: Ctx = Depends(signed_in)):
    """This VM read now, while its page is open: POST /api/live/vm/now. Asked once in 15 seconds, however many people look."""
    return livepages.vm_now(c, body.ref)


@router.get("/live/backups")
def backups(c: Ctx = Depends(signed_in)):
    """The jobs of HYCU, the last good backup of each VM, its targets: GET /api/live/backups."""
    return livepages.page_backups(c)


@router.get("/live/history")
def history(days: int = 1, what: str = "all", q: str = "", c: Ctx = Depends(signed_in)):
    """The alerts and what happened: GET /api/live/history?days=1&what=all|alerts|events&q=<words>."""
    return livepages.page_history(c, days if days in (1, 7, 30, 90) else 1, what, q[:100])


@router.post("/live/alerts/{alert_id}/seen")
def seen(alert_id: str, body: SeenIn, c: Ctx = Depends(signed_in)):
    """Someone is on it: POST /api/live/alerts/{id}/seen."""
    return livepages.seen(c, alert_id, body.on)


# ---------- Administration

@router.get("/admin/live")
def settings(c: Ctx = Depends(manager)):
    """What is read, how often, and what is worth an alert: GET /api/admin/live."""
    return livepages.page_settings(c)


def _rules(got: dict[str, list[int]]) -> dict[str, list[int]]:
    out = {}
    for k, v in got.items():
        if k not in live.RULES or len(v) != 3 or any(x < 0 or x > 100_000 for x in v):
            raise Stop(400, "A limit is three numbers: a warning from, critical from, for how many minutes.")
        if k in ("hostCpu", "hostMem", "store", "vmCpu", "vmMem", "vmReady") and max(v[:2]) > 100:
            raise Stop(400, "A percentage goes from 0 to 100.")
        if v[1] and (v[1] < v[0] if k != "end" else v[1] > v[0]):
            raise Stop(400, "Critical comes after the warning." if k != "end" else "Critical comes with fewer days left than the warning.")
        if not v[0]:
            raise Stop(400, "A warning needs a number above 0.")
        if v[2] > 240:
            raise Stop(400, "At most 240 minutes.")
        out[k] = v
    return out


@router.put("/admin/live")
def save(body: LiveIn, c: Ctx = Depends(manager)):
    """Change what is read, or the limits: PUT /api/admin/live."""
    x = dict(get_setting(c.s, live.KEY, {}) or {})
    said = []
    if body.on is not None and body.on != bool(x.get("on")):
        x["on"] = body.on
        said.append("started" if body.on else "stopped")
    if body.off is not None:
        ids = {e.id: e.name for e in live.sources(c.s)}
        x["off"] = sorted(i for i in set(body.off) if i in ids)
        said.append("not read: " + (", ".join(ids[i] for i in x["off"]) or "none"))
    if body.rules is not None:
        x["rules"] = _rules(body.rules)
        said.append("limits: " + ", ".join(f"{k} {v[0]}/{v[1]} for {v[2]} min" for k, v in x["rules"].items() if v != live.RULES[k]))
    if body.days is not None:
        m, h = body.days.get("m", 7), body.days.get("h", 90)
        if not (1 <= m <= 31 and 7 <= h <= 730):
            raise Stop(400, "By the minute from 1 to 31 days, by the hour from 7 to 730 days.")
        x["days"] = {"m": m, "h": h}
        said.append(f"kept {m} days by the minute, {h} days by the hour")
    if body.backup is not None:
        if any(not 0 <= v <= 24 * 90 for v in body.backup.values()) or len(body.backup) > 50:
            raise Stop(400, "A good backup in the last 1 to 2160 hours, or 0 when nothing is asked.")
        x["backup"] = {k[:40]: v for k, v in body.backup.items() if v}
        said.append("backups: " + ", ".join(f"{k} {v} h" for k, v in sorted(x["backup"].items())))
    put_setting(c.s, live.KEY, x)
    c.audit("Live monitoring set", "Live monitoring", "; ".join(said))
    c.s.commit()
    return livepages.page_settings(c)


@router.put("/admin/live/own/{component_id}")
def own(component_id: str, body: OwnIn, c: Ctx = Depends(manager)):
    """The limits of one cluster: PUT /api/admin/live/own/{id}. None: those of everybody."""
    e = c.s.get(Element, component_id)
    if e is None:
        raise Stop(404, "This cluster does not exist any more.")
    x = dict(get_setting(c.s, live.KEY, {}) or {})
    mine = {**(x.get("own") or {})}
    mine.pop(e.id, None)
    if body.rules:
        mine[e.id] = _rules(body.rules)
    put_setting(c.s, live.KEY, x | {"own": mine})
    c.audit("Limits of live monitoring set", e.name, ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in body.rules.items()) or "those of everybody")
    c.s.commit()
    return {"ok": True}


@router.post("/admin/live/read")
def read(c: Ctx = Depends(manager)):
    """Look at every source now: POST /api/admin/live/read."""
    if not live.config(c.s)["on"]:
        raise Stop(400, "Start live monitoring first.")
    live.read_all(force=True)
    c.s.rollback()
    return livepages.page_settings(c)


@router.post("/admin/live/hycu")
def set_hycu(body: HycuIn, c: Ctx = Depends(manager)):
    """Read a HYCU controller: POST /api/admin/live/hycu. It is asked once before it is kept."""
    url = body.url.strip().rstrip("/")
    if not re.fullmatch(r"https://[A-Za-z0-9.\-\[\]:]+", url):
        raise Stop(400, "Give the address of HYCU, such as https://hycu.lab.example:8443")
    if body.ends and live.when(body.ends) is None:
        raise Stop(400, "The date the key ends, as 2027-06-30, or nothing.")
    e = c.s.get(Element, body.id) if body.id else None
    name = body.name.strip()
    if e is None:
        if not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9.-]{0,61}[A-Za-z0-9])?", name):
            raise Stop(400, "Give it a name: letters, digits, dots and dashes.")
        e = c.s.scalars(select(Element).where(Element.name == name)).first() or Element(name=name, kind=KIND, meta={})
    try:
        login, password = _account(c.s, {"acc": body.acc, "env": body.env, "name": "HYCU"})
        from ..web import published_cas
        job = live.Job("", "hycu", e.name, url, login, password, published_cas(c.s), now(), live.config(c.s), more={"way": body.way})
        got = hycu.look(job)
    except Refused as x:
        raise Stop(400, str(x)) from None
    fresh = e.id is None
    if fresh:
        c.s.add(e)
        c.s.flush()
    e.meta = {**(e.meta or {}), "hycu": {"url": url, "acc": body.acc, "env": body.env, "way": body.way, "ends": body.ends}}
    accfor.fill(c, body.acc, e)
    b = got.backup or {}
    words = [f"HYCU {b['ver']}" if b.get("ver") else "HYCU answered", f"{len(b.get('vms') or [])} VMs", f"{len(b.get('jobs') or [])} jobs in the last day", f"{len(b.get('targets') or [])} targets"]
    words += [f"not read, {k}: {v}" for k, v in got.no.items()]
    c.audit("HYCU reading set", e.name, f"{url}, " + ", ".join(words))
    c.s.commit()
    return livepages.page_settings(c) | {"lines": words}


@router.delete("/admin/live/hycu/{component_id}")
def forget_hycu(component_id: str, c: Ctx = Depends(manager)):
    """Stop reading a HYCU controller: DELETE /api/admin/live/hycu/{id}. The component stays."""
    e = c.s.get(Element, component_id)
    if e is None or "hycu" not in (e.meta or {}):
        raise Stop(404, "This HYCU is not read any more.")
    e.meta = {k: v for k, v in e.meta.items() if k != "hycu"}
    put_setting(c.s, live.state_key(e.id), {})
    live._gone(c.s, [x.id for x in live.sources(c.s) if x.id != e.id], dt.datetime.now(dt.UTC))
    c.audit("HYCU reading removed", e.name)
    c.s.commit()
    return livepages.page_settings(c)
