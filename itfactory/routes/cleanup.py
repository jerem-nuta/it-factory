"""2.5g: Clean up by owner, the side of the owners: the questions they answer, under IT demands, To answer. See cleanask.py."""

from fastapi import Depends
from pydantic import BaseModel, ConfigDict, Field

from ..answer import APIRouter
from .. import cleanask
from ..core import Ctx, signed_in

router = APIRouter(prefix="/api/cleanup")


class AnswerIn(BaseModel):
    """Delete it (go) or Keep it (keep, with a note) for some items of a question."""

    model_config = ConfigDict(extra="forbid")
    answers: list[dict] = Field(min_length=1, max_length=300)


@router.get("/asks")
def asks(c: Ctx = Depends(signed_in)):
    """The open questions this person answers, as their owner or one of their team: GET /api/cleanup/asks."""
    return {"asks": cleanask.to_answer(c)}


@router.get("/asks/{ask_id}")
def ask(ask_id: str, c: Ctx = Depends(signed_in)):
    """One question, for its owner, its team or an admin."""
    return cleanask.show(cleanask.one(c, ask_id))


@router.put("/asks/{ask_id}")
def answer(ask_id: str, body: AnswerIn, c: Ctx = Depends(signed_in)):
    """The owner answers: PUT /api/cleanup/asks/{ask_id} {answers: [{key, answer: go|keep, note}]}. Nothing is deleted."""
    got = cleanask.answer(c, ask_id, body.answers)
    c.s.commit()
    return got
