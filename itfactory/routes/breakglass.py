"""2.3c: the break-glass export (itfactory/breakglass.py), on the Maintenance view."""

from fastapi import Depends, Response
from pydantic import BaseModel, Field

from ..answer import APIRouter
from .. import breakglass
from ..core import Ctx, maint

router = APIRouter(prefix="/api/break-glass")


@router.get("")
def view(c: Ctx = Depends(maint)):
    """The accounts, those in the kit, what changed since the last file: GET /api/break-glass. Maintenance admins."""
    return breakglass.view(c)


class MakeIn(BaseModel):
    """What the browser sends to make the file. The passwords are never kept, logged or shown."""

    ids: list[str] = Field(default_factory=list, max_length=200)
    master: bool = True
    password: str = Field(max_length=300)
    again: str = Field(max_length=300)
    emergency: str = Field("", max_length=300)
    code: str = Field("", max_length=12)


@router.post("")
def make(body: MakeIn, c: Ctx = Depends(maint)):
    """Make the file: POST /api/break-glass. Maintenance admins, with a phone code. Activity: "Break-glass file made"."""
    name, page = breakglass.make(c, body.model_dump())
    return Response(page, media_type="text/html; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})
