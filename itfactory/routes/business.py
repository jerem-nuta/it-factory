"""2.3c: the Business view (itfactory/business.py), for the members of a group with the Business right."""

from fastapi import Depends
from pydantic import BaseModel, Field

from ..answer import APIRouter
from .. import business
from ..core import Ctx, Stop, signed_in

router = APIRouter(prefix="/api/business")


def member(c: Ctx = Depends(signed_in)) -> Ctx:
    """Only the members of a group with the Business right (Jerem: "business group only")."""
    if not c.is_business:
        raise Stop(403, "This view is for the members of the business group.")
    return c


@router.get("")
def view(c: Ctx = Depends(member)):
    """The applications and projects, read-only, and my business use cases: GET /api/business."""
    return business.view(c)


class UseIn(BaseModel):
    """A new business use case."""

    what: str = Field(max_length=200)
    who: str = Field(max_length=400)
    rto: str = Field(max_length=40)
    rpo: str = Field(max_length=40)
    envs: list[str] = Field(default_factory=list, max_length=6)
    needed: str = Field(max_length=10)
    why: str = Field(max_length=600)


@router.post("/requests")
def ask(body: UseIn, c: Ctx = Depends(member)):
    """Ask for a new business use case: POST /api/business/requests. An admin approves it in Approvals before it becomes a project."""
    r = business.ask(c, body.model_dump())
    c.s.commit()
    return {"id": r.id, "business": business.view(c)}
