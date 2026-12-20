"""2.5a: the addresses of what people ask of IT operations, in IT demands. Anyone signed in, once an admin offers the form; see itopsask.py."""

from fastapi import Depends
from pydantic import BaseModel, ConfigDict, Field

from ..answer import APIRouter
from .. import itopsask
from ..core import Ctx, signed_in
from . import demands

router = APIRouter(prefix="/api/ops-ask")


class SeenIn(BaseModel):
    """The VMs ticked, with what each does."""
    vms: list[dict] = Field(default_factory=list, max_length=200)


class AskIn(BaseModel):
    """A form of people, checked by its own function (itopsask.MAKE)."""
    model_config = ConfigDict(extra="allow")
    why: str = Field("", max_length=2000)
    needed: str = Field("", max_length=10)


@router.get("/{kind}")
def page(kind: str, c: Ctx = Depends(signed_in)):
    """What a form shows this person, their own VMs only: GET /api/ops-ask/{kind} (policy, container, copies). Anyone signed in."""
    return itopsask.page(c, kind)


@router.post("/policy/seen")
def seen(body: SeenIn, c: Ctx = Depends(signed_in)):
    """Who reaches the VMs ticked, from Flow logs: POST /api/ops-ask/policy/seen. Anyone signed in, for their own VMs.

    The machines of other teams come without their name and their address.
    """
    return itopsask.seen(c, body.vms)


@router.post("/{kind}")
def send(kind: str, body: AskIn, c: Ctx = Depends(signed_in)):
    """Send a form to a manager: POST /api/ops-ask/{kind}. Anyone signed in. It writes nothing in Prism Central. Activity: "IT demand sent"."""
    d = itopsask.send(c, kind, body.model_dump())
    return c.done(id=d.id, num=demands.label(d))
