"""Cluster booking (1.5). Everyone signed in asks for one or two Nutanix AHV clusters for some days.

No other booking on the same cluster on those dates: the booking is made at once.
The dates cross another booking (booked or waiting) on the same cluster: it waits for an admin, who is not the person who asked.
An admin approves (the bookings then share the cluster) or refuses with a reason.
The owner cancels before the start, or gives the clusters back early while using them.
Admins choose which AHV clusters can be booked, the longest booking and the list of deployment choices (setting "booking").
"""

import datetime as dt
import json

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..answer import APIRouter
from ..core import Ctx, Stop, admin, get_setting, put_setting, signed_in
from ..tables import Booking, ClusterDef, Element, now

router = APIRouter(prefix="/api")
KIND = "AHV cluster"
OPTS = ["NKP (Kubernetes)", "NDB (databases)", "Objects", "Files", "Flow Virtual Networking", "AOS or AHV upgrade tests", "Customer demo", "Other"]
DEFAULT = {"clusters": {}, "maxDays": 30, "opts": OPTS}
NETS = {"vlan": "a VLAN of the lab", "vpc": "an overlay VPC", "none": "no network"}
LIVE = ("booked", "wait")


def settings(s) -> dict:
    """The booking setting: which clusters can be booked, the longest booking and the deployment choices."""
    return get_setting(s, "booking", DEFAULT)


def today() -> dt.date:
    """Today on the server's clock (the tests replace it)."""
    return dt.date.today()


def clashes(s, b: Booking) -> list[Booking]:
    """Bookings still to come or running, booked or waiting, on one of the same clusters, whose dates cross."""
    rows = s.scalars(select(Booking).where(Booking.st.in_(LIVE), Booking.end >= today(), Booking.start <= b.end, Booking.end >= b.start, Booking.id != (b.id or "")))
    return [x for x in rows if set(x.clusters) & set(b.clusters)]


def history(x: Booking) -> list:
    """What happened to a booking, oldest first: [[ISO time, what happened], ...]."""
    try:
        return json.loads(x.log or "[]")
    except ValueError:
        return []


def note(x: Booking, what: str) -> None:
    """Add a line to the history of a booking."""
    x.log = json.dumps([*history(x), [now().isoformat(timespec="seconds"), what]])
    x.changed = now()


def everything(c: Ctx) -> dict:
    """For everyone signed in: the shared calendar. Clusters by name here, as a restricted cluster is not in a user's components."""
    from . import clusterdeploy  # 2.2: clusters to deploy; imported here, as it imports this module
    s, cfg = c.s, settings(c.s)
    ahv = {e.id: e for e in s.scalars(select(Element).where(Element.kind == KIND))}
    rows = list(s.scalars(select(Booking).order_by(Booking.start, Booking.at)))
    used = {i for x in rows for i in x.clusters}
    shown = [i for i in ahv if (cfg["clusters"].get(i) or {}).get("on") or i in used or c.is_admin]
    dv = clusterdeploy.view(c)
    defs = {d["id"]: d for d in dv["defs"]}
    return {
        "clusters": sorted(({"id": i, "name": ahv[i].name, "desc": ahv[i].descr if c.is_admin else "", "on": bool((cfg["clusters"].get(i) or {}).get("on")),
                             "note": (cfg["clusters"].get(i) or {}).get("note", "")} for i in shown), key=lambda x: x["name"].lower())
                    + [{"id": d["id"], "name": d["name"], "desc": d["where"], "on": not d["kept"], "def": True,
                        "note": f"To deploy: {d['n']} nodes {d['model']}, AOS {d['aos']}, AHV {d['ahv']}".replace("  ", " ")} for d in dv["defs"]],
        "maxDays": cfg["maxDays"], "opts": cfg["opts"], "today": today().isoformat(), "deploy": dv,
        "list": [{"id": x.id, "who": x.who, "whoName": x.who_name or x.who, "cl": x.clusters, "start": x.start.isoformat(), "end": x.end.isoformat(), "what": x.what,
                  "size": x.size, "cpu": x.cpu, "mem": x.mem, "disk": x.disk, "net": x.net, "netText": x.net_text, "rep": x.rep, "after": x.after, "why": x.why,
                  "st": x.st, "reason": x.reason, "log": history(x)} | ({"dep": clusterdeploy.dep_summary(x)} if (x.clusters or [""])[0] in defs else {}) for x in rows],
    }


# ---------- asking

class BookingIn(BaseModel):
    """What the browser sends to POST /api/bookings."""
    cl: list[str] = Field(min_length=1, max_length=2)
    start: dt.date
    end: dt.date
    what: str = Field(max_length=40)
    size: str = Field("whole", pattern="^(whole|part)$")
    cpu: str = Field("", pattern=r"^\d{0,4}$")
    mem: str = Field("", pattern=r"^\d{0,5}$")
    disk: str = Field("", pattern=r"^(\d{1,4}(\.\d)?)?$")
    net: str = Field("vlan", pattern="^(vlan|vpc|none)$")
    netText: str = Field("", max_length=120)
    rep: bool = False
    after: str = Field("clean", pattern="^(clean|keep)$")
    why: str = Field(max_length=500)


def name_of(s, ids) -> str:
    """The names of the clusters of a booking, for Activity."""
    return " and ".join(e.name for e in s.scalars(select(Element).where(Element.id.in_(ids)).order_by(Element.name)))


@router.post("/bookings")
def ask(body: BookingIn, c: Ctx = Depends(signed_in)):
    """Ask: POST /api/bookings. Anyone signed in.

    Activity: "Cluster booking asked", "Cluster booked".
    """
    s, cfg = c.s, settings(c.s)
    if len(set(body.cl)) != len(body.cl):
        raise Stop(400, "Choose one or two different clusters.")
    d = s.get(ClusterDef, body.cl[0])
    if d is not None or any(s.get(ClusterDef, i) for i in body.cl[1:]):  # 2.2: a cluster to deploy, booked alone
        if d is None or len(body.cl) != 1:
            raise Stop(400, "A cluster to deploy is booked alone.")
        if body.start < today():
            raise Stop(400, "The start date is in the past.")
        if body.end < body.start:
            raise Stop(400, "The end date is before the start date.")
        if body.what not in cfg["opts"]:
            raise Stop(400, "Choose what you will deploy in the list.")
        why = " ".join(body.why.split())
        if len(why) < 20:
            raise Stop(400, "Say why, in a sentence or two (at least 20 characters).")
        from . import clusterdeploy
        x = clusterdeploy.book(c, d, body.start, body.end, body.what, why, cfg["maxDays"])
        return c.done(id=x.id, st=x.st)
    for i in body.cl:
        e = s.get(Element, i)
        if not e or e.kind != KIND or not (cfg["clusters"].get(i) or {}).get("on"):
            raise Stop(400, "This cluster cannot be booked. An admin chooses the clusters in Cluster booking, Clusters.")
    if body.start < today():
        raise Stop(400, "The start date is in the past.")
    if body.end < body.start:
        raise Stop(400, "The end date is before the start date.")
    if (body.end - body.start).days + 1 > cfg["maxDays"]:
        raise Stop(400, f"A booking is at most {cfg['maxDays']} days.")
    if body.what not in cfg["opts"]:
        raise Stop(400, "Choose what you will deploy in the list.")
    if body.size == "part" and not any(v and float(v) > 0 for v in (body.cpu, body.mem, body.disk)):
        raise Stop(400, "Say how much of the cluster: CPU cores, memory or storage.")
    why = " ".join(body.why.split())
    if len(why) < 20:
        raise Stop(400, "Say why, in a sentence or two (at least 20 characters).")
    part = body.size == "part"
    x = Booking(who=c.me, who_name=c.name, clusters=body.cl, start=body.start, end=body.end, what=body.what, size=body.size,
                cpu=body.cpu if part else "", mem=body.mem if part else "", disk=body.disk if part else "", net=body.net,
                net_text=body.netText.strip() if body.net != "none" else "", rep=body.rep and len(body.cl) == 2, after=body.after, why=why)
    x.id = ""
    cx = clashes(s, x)
    x.id, x.st = None, "wait" if cx else "booked"
    note(x, f"asked by {c.name}" + (", waits for an admin (crosses " + ", ".join(sorted({y.who_name or y.who for y in cx})) + ")" if cx else ", booked at once"))
    s.add(x)
    s.flush()
    c.audit("Cluster booking asked" if cx else "Cluster booked", name_of(s, x.clusters),
            f"{x.start.isoformat()} to {x.end.isoformat()}, {x.what}" + (f"; waits, crosses {len(cx)} booking(s)" if cx else ""))
    return c.done(id=x.id, st=x.st)


# ---------- answers and changes

def _get(c: Ctx, booking_id: str) -> Booking:
    x = c.s.get(Booking, booking_id)
    if not x:
        raise Stop(404, "This booking no longer exists.")
    return x


class Reason(BaseModel):
    """What the browser sends to POST /api/bookings/{booking_id}/refuse."""
    reason: str = Field("", max_length=200)


@router.post("/bookings/{booking_id}/approve")
def approve(booking_id: str, c: Ctx = Depends(admin)):
    """Approve: POST /api/bookings/{booking_id}/approve. Admins only.

    Activity: "Cluster booking approved".
    """
    x = _get(c, booking_id)
    if x.st != "wait":
        raise Stop(400, "This booking does not wait for an answer.")
    if x.who == c.me:
        raise Stop(403, "Another admin answers your own booking.")
    if x.end < today():
        raise Stop(400, "The dates are over.")
    x.st, x.by = "booked", c.me
    note(x, f"approved by {c.name}")
    c.audit("Cluster booking approved", name_of(c.s, x.clusters), f"{x.who_name}, {x.start.isoformat()} to {x.end.isoformat()}")
    return c.done()


@router.post("/bookings/{booking_id}/refuse")
def refuse(booking_id: str, body: Reason, c: Ctx = Depends(admin)):
    """Refuse: POST /api/bookings/{booking_id}/refuse. Admins only.

    Activity: "Cluster booking refused".
    """
    x = _get(c, booking_id)
    if x.st != "wait":
        raise Stop(400, "This booking does not wait for an answer.")
    if x.who == c.me:
        raise Stop(403, "Another admin answers your own booking.")
    reason = " ".join(body.reason.split())
    if not reason:
        raise Stop(400, "Give the reason: the person sees it.")
    x.st, x.by, x.reason = "refused", c.me, reason
    note(x, f"refused by {c.name}")
    c.audit("Cluster booking refused", name_of(c.s, x.clusters), f"{x.who_name}, {x.start.isoformat()} to {x.end.isoformat()}: {reason}")
    return c.done()


@router.post("/bookings/{booking_id}/cancel")
def cancel(booking_id: str, c: Ctx = Depends(signed_in)):
    """Cancel: POST /api/bookings/{booking_id}/cancel. Anyone signed in.

    Activity: "Cluster booking cancelled".
    """
    x = _get(c, booking_id)
    if x.who != c.me and not c.is_admin:
        raise Stop(403, "Only the person who asked, or an admin, cancels a booking.")
    if x.st not in LIVE or x.start <= today():
        raise Stop(400, "Only a booking that has not started can be cancelled. Give the clusters back instead.")
    from .. import deploycl
    dep = deploycl.dep_of(x)
    if deploycl.running(dep) or deploycl.deployed(dep):
        raise Stop(409, "The cluster is deployed for this booking: an admin ends the booking (re-image or destroy).")
    x.st = "cancelled"
    note(x, f"cancelled by {c.name}")
    c.audit("Cluster booking cancelled", name_of(c.s, x.clusters), f"{x.who_name}, {x.start.isoformat()} to {x.end.isoformat()}")
    return c.done()


@router.post("/bookings/{booking_id}/end")
def give_back(booking_id: str, c: Ctx = Depends(signed_in)):
    """Give back: POST /api/bookings/{booking_id}/end. Anyone signed in.

    Activity: "Cluster booking ended early".
    """
    x = _get(c, booking_id)
    if x.who != c.me:
        raise Stop(403, "Only the person who booked gives the clusters back.")
    if x.st != "booked" or not (x.start <= today() <= x.end):
        raise Stop(400, "Only a booking in use can be given back.")
    x.end = today()
    note(x, f"given back by {c.name}")
    c.audit("Cluster booking ended early", name_of(c.s, x.clusters), f"{x.who_name}, ends {x.end.isoformat()}")
    return c.done()


# ---------- what admins choose

class ClusterIn(BaseModel):
    """Part of what the browser sends."""
    on: bool = False
    note: str = Field("", max_length=120)


class SettingsIn(BaseModel):
    """What the browser sends to PUT /api/booking-settings."""
    clusters: dict[str, ClusterIn]
    maxDays: int = Field(ge=1, le=365)
    opts: list[str] = Field(min_length=1, max_length=30)


@router.put("/booking-settings")
def change_settings(body: SettingsIn, c: Ctx = Depends(admin)):
    """Change settings: PUT /api/booking-settings. Admins only.

    Activity: "Cluster booking settings changed".
    """
    ahv = set(c.s.scalars(select(Element.id).where(Element.kind == KIND)))
    opts, seen = [], set()
    for o in body.opts:
        o = " ".join(o.split())
        if not o or len(o) > 40:
            raise Stop(400, "A deployment choice has 1 to 40 characters.")
        if o.lower() not in seen:
            seen.add(o.lower())
            opts.append(o)
    clusters = {i: {"on": v.on, "note": v.note.strip()} for i, v in body.clusters.items() if i in ahv}
    before = settings(c.s)
    put_setting(c.s, "booking", {"clusters": clusters, "maxDays": body.maxDays, "opts": opts})
    opened = sorted(i for i, v in clusters.items() if v["on"])
    if opened != sorted(i for i, v in before["clusters"].items() if v.get("on")) or body.maxDays != before["maxDays"] or opts != before["opts"]:
        c.audit("Cluster booking settings changed", "", f"{len(opened)} cluster(s) can be booked, at most {body.maxDays} days, {len(opts)} choices")
    return c.done()
