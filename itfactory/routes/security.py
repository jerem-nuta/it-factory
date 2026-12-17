"""2.4a: Security, the protections IT Factory reads (security.py). Reading only: nothing here changes a rule anywhere.

Everyone signed in reaches the Map and Protections, cut by the server: admins and the Security right see everything, a user the rules
that touch their own VMs. Sources and changes, and Read now, are for admins and the Security right.
"""

from fastapi import APIRouter, Depends, Query

from .. import prism, security, tasks
from ..core import Ctx, Stop, client_ip, signed_in
from ..tables import Element, SecSource

router = APIRouter(prefix="/api")


def full(c: Ctx = Depends(signed_in)) -> Ctx:
    """Admins and the Security right."""
    if not (c.is_admin or c.is_security):
        raise Stop(403, "Only admins and the Security right see where Security reads.")
    return c


@router.get("/security/map")
def security_map(ref: str = Query("", max_length=200), c: Ctx = Depends(signed_in)):
    """The Map: GET /api/security/map?ref=wl:<id> | cat:<source>:<category> | net:<cidr>. Empty: where to start."""
    return security.focus(c, ref)


@router.get("/security/find")
def security_find(q: str = Query("", max_length=80), c: Ctx = Depends(signed_in)):
    """Go to: GET /api/security/find?q=web. VMs, applications and categories, subnets, as this person may see them."""
    return security.find(c, q)


@router.get("/security/protections")
def security_protections(c: Ctx = Depends(signed_in)):
    """Protections: every policy this person may see, and Only what needs me."""
    return security.protections(c)


@router.get("/security/policies/{policy_id}")
def security_policy(policy_id: str, c: Ctx = Depends(signed_in)):
    """One policy with its rules and what Flow logs saw on each in 24 hours."""
    return security.policy(c, policy_id)


@router.get("/security/sources")
def security_sources(c: Ctx = Depends(full)):
    """Sources and changes: where Security reads, the last reading, and what each reading changed. Admins and the Security right."""
    return security.sources(c)


@router.post("/security/sources/{source_id}/read")
def security_read(source_id: str, c: Ctx = Depends(full)):
    """Read now: the Prism Central of a source is read again, as at the automatic scan. Admins and the Security right.

    Activity: "Security read now", then what the reading says (Versions read from Prism, Security rules changed).
    """
    x = c.s.get(SecSource, source_id)
    e = c.s.get(Element, x.ref) if x is not None and x.ref else None
    if e is None or not ((e.meta or {}).get("prism") or {}).get("url"):
        raise Stop(404, "This source is not read any more.")
    if tasks.live(c.s, "prism", e.id):
        raise Stop(409, f"{e.name} is being read now. Wait for the end: the Running tasks panel shows it.")
    c.audit("Security read now", e.name)
    tid = prism.reading(c.s, e, c.me, c.name, work=False)
    c.s.commit()
    work = tasks.Work(tid)
    try:
        lines = prism.read_with(work, prism.run_one, c.s, e, c.me, client_ip(c.request))
    except prism.Refused as err:
        c.s.commit()
        work.end("stopped" if work.stop else "failed", str(err))
        return {"ok": False, "error": str(err), **security.sources(c)}
    c.s.commit()
    work.end("done", "; ".join(lines)[:600] or "no change")
    return {"ok": True, "lines": lines, **security.sources(c)}
