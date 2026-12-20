"""The demo: the real interface on sample data, opened from the menu in a window of its own.

GET /demo sends the page. The page reads GET /api/demo once, then answers every call of the interface itself, in the
browser: a reading gets the answer recorded from a sample lab (tests/make_demo.py), a change is shown as done but is
not sent and not saved. Nothing in the demo reaches the real data. Everyone gets the user view; an admin also the admin
view; a maintenance admin (2.3) also the maintenance view.
"""

import json
import pathlib
from functools import cache

from fastapi import Depends
from fastapi.responses import FileResponse

from ..answer import APIRouter
from ..core import Ctx, signed_in

router = APIRouter()
HERE = pathlib.Path(__file__).resolve().parent.parent
DATA, PAGE = HERE / "demo", HERE / "static" / "demo.html"


@cache
def recording(role: str) -> dict:
    """One recording, read once: what IT Factory answered to the sample admin or the sample user."""
    return json.loads((DATA / f"{role}.json").read_text(encoding="utf-8"))


@router.get("/demo", include_in_schema=False)
def page():
    """The demo page: the interface with the code that answers it in the browser (static/demo.js)."""
    return FileResponse(PAGE, headers={"Cache-Control": "no-cache"})


@router.get("/api/demo")
def data(c: Ctx = Depends(signed_in)):
    """The sample answers this person may replay: the user view, the admin view for an admin, the maintenance view (2.3)."""
    out = {"user": recording("user")}
    if c.is_admin:
        out["admin"] = recording("admin")
    if c.is_maint:
        out["maint"] = recording("maint")
    return out
