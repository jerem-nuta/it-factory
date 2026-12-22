"""2.6k: Network, DNS records, and From Active Directory (adrecords.py). Admins only."""

from fastapi import Depends, Query
from pydantic import BaseModel, Field

from .. import adrecords
from ..answer import APIRouter
from ..core import Ctx, Stop, admin

router = APIRouter(prefix="/api/addns")


class FormIn(BaseModel):
    """A form of the pages: its fields are checked one by one in adrecords.py."""

    form: dict = Field(default_factory=dict)


class ReasonIn(BaseModel):
    """Why a change is refused."""

    reason: str = Field("", max_length=300)


class PickIn(BaseModel):
    """The lines ticked in From Active Directory."""

    keys: list[str] = Field(default_factory=list, max_length=20000)
    cidrs: list[str] = Field(default_factory=list, max_length=2000)


@router.get("")
def listing(dir: str = Query("", max_length=32), q: str = Query("", max_length=100), show: str = Query("all", pattern="^(all|look|net)$"), at: int = Query(0, ge=0), c: Ctx = Depends(admin)):  # noqa: A002
    """The host names of an Active Directory, 100 at a time, and the last changes: GET /api/addns?dir=...&q=...&show=all|look|net&at=0. Admins only."""
    return adrecords.listing(c, dir, q, show, at)


@router.post("/look")
def look(body: FormIn, c: Ctx = Depends(admin)):
    """What a change would write, looked at now in the directory: POST /api/addns/look. Admins only. It writes nothing."""
    return adrecords.look(c, body.form)


@router.post("/changes")
def submit(body: FormIn, c: Ctx = Depends(admin)):
    """Write in Active Directory: POST /api/addns/changes. Admins only.

    Where the environment of the subnet needs another admin, it waits. Activity: "DNS change asked", or one line for each record:
    "DNS record added", "DNS record changed", "DNS record removed".
    """
    x = adrecords.submit(c, body.form)
    c.s.commit()
    return adrecords.view(c, x)


@router.get("/changes/{change_id}")
def change(change_id: str, c: Ctx = Depends(admin)):
    """One change, and what each DNS server answers now: GET /api/addns/changes/{change_id}. Admins only."""
    return adrecords.follow(c, change_id)


@router.post("/changes/{change_id}/{what}")
def answer(change_id: str, what: str, body: ReasonIn, c: Ctx = Depends(admin)):
    """Approve, refuse or undo a change: POST /api/addns/changes/{change_id}/approve, /refuse or /undo. Admins only.

    Approve: never the one who asked, never the emergency account. Activity: "DNS change approved", "DNS change refused", "DNS record put back".
    """
    if what == "approve":
        x = adrecords.approve(c, change_id)
    elif what == "refuse":
        x = adrecords.refuse(c, change_id, body.reason)
    elif what == "undo":
        x = adrecords.undo(c, change_id)
    else:
        raise Stop(404, "There is no such answer.")
    c.s.commit()
    return adrecords.view(c, x)


@router.post("/{dir_id}/read")
def read(dir_id: str, c: Ctx = Depends(admin)):
    """Read the records now: POST /api/addns/{dir_id}/read. Admins only. Activity: "DNS records read"."""
    adrecords.read_now(c, dir_id)
    c.s.commit()
    return adrecords.listing(c, dir_id)


@router.put("/{dir_id}")
def save(dir_id: str, body: FormIn, c: Ctx = Depends(admin)):
    """The account that writes, and the addresses that come by themselves: PUT /api/addns/{dir_id}. Admins only. Activity: "DNS records changed"."""
    adrecords.save(c, dir_id, body.form)
    c.s.commit()
    return {"ok": True}


@router.post("/{dir_id}/check")
def check(dir_id: str, c: Ctx = Depends(admin)):
    """Test the account that writes, zone by zone: POST /api/addns/{dir_id}/check. Admins only. It writes nothing."""
    return adrecords.check(c, dir_id)


@router.get("/{dir_id}/network")
def compare(dir_id: str, c: Ctx = Depends(admin)):
    """The addresses and the subnets of Active Directory, compared with Network: GET /api/addns/{dir_id}/network. Admins only."""
    adrecords.opened(c.s, dir_id)
    return adrecords.compare(c.s, adrecords._kept(c.s, dir_id))


@router.post("/{dir_id}/network")
def add(dir_id: str, body: PickIn, c: Ctx = Depends(admin)):
    """Add the lines ticked to Network: POST /api/addns/{dir_id}/network. Admins only.

    Activity: "Subnets added from Active Directory", "Addresses added from Active Directory".
    """
    out = adrecords.add(c, dir_id, body.keys, body.cidrs)
    c.s.commit()
    return out
