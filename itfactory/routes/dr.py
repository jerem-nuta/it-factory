"""2.3c: Disaster recovery (itfactory/dr.py): everything in one read, requests, approvals, fixes, the owner's Take it out, settings."""

from fastapi import Depends
from pydantic import BaseModel, Field

from ..answer import APIRouter
from .. import dr
from ..core import Ctx, Stop, admin, put_setting, signed_in
from ..tables import Account, Subnet

router = APIRouter(prefix="/api/dr")


def _done(c: Ctx, **more) -> dict:
    c.s.commit()
    return {"dr": dr.everything(c), **more}


@router.get("")
def everything(c: Ctx = Depends(signed_in)):
    """GET /api/dr: admins get the overview, the plans and the subnet pairs; everyone their applications and requests."""
    return dr.everything(c)


class AskIn(BaseModel):
    """A new recovery plan, or VMs added to one."""

    kind: str = Field("new", pattern="^(new|add)$")
    plan: str = Field("", max_length=80)
    planId: str = Field("", max_length=64)  # noqa: N815  as the page sends it
    pc: str = Field(max_length=32)
    toPc: str = Field("", max_length=32)  # noqa: N815
    toCls: list[str] = Field(default_factory=list, max_length=20)  # noqa: N815
    cat: dict = Field(default_factory=dict)
    vms: list[dict] = Field(default_factory=list, max_length=500)
    order: str = Field("tier", pattern="^(tier|all)$")
    tests: bool = True
    policy: str = Field("", max_length=80)
    why: str = Field("", max_length=4000)
    dry: bool = False  # look first: what would be written, nothing kept


@router.post("/requests")
def ask(body: AskIn, c: Ctx = Depends(signed_in)):
    """Ask for a recovery plan: POST /api/dr/requests. Anyone, for their own VMs; an admin approves what a user asks.

    An admin's own request is written at once, unless another admin approves in the environment of its VMs: the option of IT operations (2.5c).
    With dry, the request is checked: its steps and who approves it are given back, and nothing is kept.
    """
    if body.dry:
        return dr.preview(c, body.kind, body.model_dump())
    r = dr.ask(c, body.kind, body.model_dump())
    return _done(c, request=r.id, num=dr.label(r), st=r.st)


class Reason(BaseModel):
    """A reason, in a few words."""

    reason: str = Field("", max_length=600)


@router.post("/requests/{request_id}/approve")
def approve(request_id: str, c: Ctx = Depends(admin)):
    """Approve, then write in Prism Central: POST /api/dr/requests/{id}/approve. Admins.

    Where another admin approves (the option of IT operations), neither the one who asked nor the emergency account.
    """
    dr.approve(c, request_id)
    return _done(c)


@router.post("/requests/{request_id}/refuse")
def refuse(request_id: str, body: Reason, c: Ctx = Depends(admin)):
    """Refuse, with a reason: POST /api/dr/requests/{id}/refuse. Admins."""
    dr.refuse(c, request_id, body.reason)
    return _done(c)


@router.post("/requests/{request_id}/again")
def again(request_id: str, c: Ctx = Depends(admin)):
    """Write again from the step that failed: POST /api/dr/requests/{id}/again. Admins."""
    dr.again(c, request_id)
    return _done(c)


@router.post("/requests/{request_id}/cancel")
def cancel(request_id: str, c: Ctx = Depends(signed_in)):
    """Cancel my request while it waits: POST /api/dr/requests/{id}/cancel."""
    dr.cancel(c, request_id)
    return _done(c)


class FixIn(BaseModel):
    """A recovery plan to fix: look first (write false), then write."""

    pc: str = Field(max_length=32)
    plan: str = Field(max_length=64)
    write: bool = False


@router.post("/fix")
def fix(body: FixIn, c: Ctx = Depends(admin)):
    """What IT Factory would write so that a plan recovers every subnet, then written: POST /api/dr/fix. Admins."""
    out = dr.fix(c, body.pc, body.plan, body.write)
    return _done(c, **out) if body.write else out


class OutIn(BaseModel):
    """A VM taken out of its recovery plan by its owner."""

    ref: str = Field(max_length=200)
    reason: str = Field("", max_length=600)


@router.post("/out")
def take_out(body: OutIn, c: Ctx = Depends(signed_in)):
    """Take my VM out of its recovery plan, with a reason, without approval: POST /api/dr/out.

    An admin takes out the VM of someone else too: it waits where another admin approves (2.5c).
    """
    r = dr.take_out(c, body.ref, body.reason)
    return _done(c, request=r.id, num=dr.label(r), st=r.st)


class SettingsIn(BaseModel):
    """The account of Disaster recovery and the first VLAN of the test subnets."""

    acc: str = Field("", max_length=32)
    testBase: int = Field(3000, ge=1, le=4000)  # noqa: N815


@router.put("/settings")
def settings(body: SettingsIn, c: Ctx = Depends(admin)):
    """PUT /api/dr/settings. Admins. The account must open without approval: IT Factory uses it by itself."""
    if body.acc:
        a = c.s.get(Account, body.acc)
        if a is None:
            raise Stop(400, "This vault account does not exist.")
        if a.approval:
            raise Stop(400, f"{a.label} needs an approval to open: choose an account without approval.")
    put_setting(c.s, "dr", {"acc": body.acc, "testBase": body.testBase})
    c.audit("Disaster recovery settings changed", c.s.get(Account, body.acc).label if body.acc else "no account", f"test VLANs from {body.testBase}")
    return _done(c)


class PairIn(BaseModel):
    """Where a subnet recovers, when its own range is not on the recovery site."""

    to: str = Field("", max_length=80)
    test: str = Field("", max_length=80)


@router.put("/pairs/{subnet_id}")
def pair(subnet_id: str, body: PairIn, c: Ctx = Depends(admin)):
    """Pair a subnet of Network with a subnet of the recovery cluster (by its name there): PUT /api/dr/pairs/{id}. Admins."""
    x = c.s.get(Subnet, subnet_id)
    if x is None:
        raise Stop(404, "This subnet does not exist.")
    to, test = " ".join(body.to.split()), " ".join(body.test.split())
    x.recovers = {"to": to, "test": test, "by": c.me} if to else {}
    c.audit("Subnet pair changed", x.name, f"recovers to {to}" + (f", tests on {test}" if test else "") if to else "pair removed")
    return _done(c)


