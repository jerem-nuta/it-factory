"""2.5c: "Add what the readings find", in one press for every Prism and vCenter set before 2.5a (Administration, Components).

Jerem, 18 December 17:24: "prism central didn't bring all by default". 2.5a adds what it finds for a Prism or a vCenter whose form was
saved with 2.5a; those set before read their versions only, or their clusters only. Their form has no key "nets" (Prism), no key "add"
(vCenter): the page says which ones, and an admin turns it on for all of them, or leaves them as they are. Either way it is asked once.
"""

import threading

from fastapi import Depends
from pydantic import BaseModel
from sqlalchemy import select

from ..answer import APIRouter
from .. import prism, tasks, vcenter
from ..core import Ctx, Stop, admin, client_ip
from ..tables import Element

router = APIRouter(prefix="/api")


class AllIn(BaseModel):
    """What the browser sends to POST /api/readings/add-all: turn it on for all of them, or leave them as they are."""
    on: bool = True


def before_25a(s) -> list[tuple[str, Element]]:
    """The sources that are read and whose form was never saved with 2.5a, as ("prism" or "vc", component): the Prisms first."""
    out = []
    for e in s.scalars(select(Element).where(Element.kind.in_((*prism.KINDS, "vCenter"))).order_by(Element.name)):
        part, mark = ("vc", "add") if e.kind == "vCenter" else ("prism", "nets")
        cfg = (e.meta or {}).get(part) or {}
        if cfg.get("url") and mark not in cfg:
            out.append((part, e))
    return sorted(out, key=lambda x: (x[0] == "vc", x[1].kind != "Prism Central"))


def launch(todo: list[tuple], who: str, ip: str) -> None:
    """Read them one after another, in a thread: a Prism Central brings the clusters that a vCenter only names."""
    threading.Thread(target=lambda: [m.run_task(t, i, who, ip) for m, t, i in todo], name="readings-all", daemon=True).start()


@router.post("/readings/add-all")
def add_all(body: AllIn, c: Ctx = Depends(admin)):
    """Turn "Add what the readings find" on for every Prism and vCenter set before 2.5a, and read them now. Admins only.

    Activity: "Prism reading set" or "vCenter reading set" for each, then what each reading adds.
    """
    found = before_25a(c.s)
    if not found:
        raise Stop(409, "Nothing to turn on: every Prism and vCenter was set with 2.5a or later.")
    todo, busy = [], []
    for part, e in found:
        cfg = e.meta[part]
        new = {"add": body.on or bool(cfg.get("add"))} | ({"nets": body.on} if part == "prism" else {})
        e.meta = {**e.meta, part: {**cfg, **new}}
        c.audit("vCenter reading set" if part == "vc" else "Prism reading set", e.name, "adds what the readings find" if body.on else "left as it was: what the readings find is not added by itself")
        if not body.on:
            continue
        mod, kind = (vcenter, "vcenter") if part == "vc" else (prism, "prism")
        if tasks.live(c.s, kind, e.id):
            busy.append(e.name)
        else:
            todo.append((mod, mod.reading(c.s, e, c.me, c.name), e.id))
    out = c.done(reading=len(todo), busy=busy)
    if todo:
        launch(todo, c.me, client_ip(c.request))
    return out
