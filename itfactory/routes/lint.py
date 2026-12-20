"""2.3c: Check what people paste (itfactory/lint.py), as they type."""

from fastapi import Depends
from pydantic import BaseModel, Field

from ..answer import APIRouter
from .. import lint
from ..core import Ctx, signed_in

router = APIRouter(prefix="/api/lint")


class LintIn(BaseModel):
    """A pasted or uploaded text, and its kind (auto: guessed from its first lines)."""

    kind: str = Field("auto", max_length=20)
    text: str = Field(max_length=lint.MOST)
    data: bool = False  # New form from a sample: the values read, when the text is JSON or YAML with no error


@router.post("")
def check(body: LintIn, c: Ctx = Depends(signed_in)):
    """Check a text: POST /api/lint. Anyone signed in. The text is never run, kept or written in Activity."""
    r = lint.check(body.kind, body.text)
    if body.data and r["kind"] in ("json", "yaml") and not any(p["level"] == "error" and not p.get("secret") for p in r["problems"]):
        r["data"] = lint.values(r["kind"], body.text)  # the secrets in it: New form from a sample takes them out
    return r
