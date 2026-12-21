"""2.6d: Administration, People, Menus and groups; a person asks for a menu; Maintenance, Red team; the red button.

The rules are in itfactory/menus.py and itfactory/red.py.
"""

from fastapi import Depends
from pydantic import BaseModel, Field

from .. import breakglass, menus, red
from ..answer import APIRouter
from ..core import Ctx, Stop, admin, maint, signed_in

router = APIRouter()


class LinesIn(BaseModel):
    """What the browser sends to PUT /api/menus: for each group (dir|name), the level of each menu."""
    lines: dict[str, dict[str, str]] = Field(max_length=500)


@router.put("/api/menus")
def change_menus(body: LinesIn, c: Ctx = Depends(admin)):
    """Administration, People, Menus and groups: PUT /api/menus. Admins only. Activity: "Menus changed", what changed for each group."""
    if not c.is_admin:
        raise Stop(403, "Only an admin can do this.")
    said = menus.change(c, body.lines)
    for x in said:
        c.audit("Menus changed", x.partition(":")[0], x.partition(": ")[2])
    return c.done(changed=len(said))


class AskIn(BaseModel):
    """What the browser sends to POST /api/menus/ask."""
    menu: str = Field(min_length=1, max_length=20)
    why: str = Field("", max_length=300)


@router.post("/api/menus/ask")
def ask_menu(body: AskIn, c: Ctx = Depends(signed_in)):
    """A person asks for a menu their groups do not see: POST /api/menus/ask. The admins answer in Menus and groups."""
    if body.menu not in menus.MENUS or menus.MENUS[body.menu].later:
        raise Stop(400, "Choose a menu.")
    if menus.sees(c, body.menu):
        raise Stop(409, "This menu is in your menu already.")
    if not menus.WHY.match(body.why):
        raise Stop(400, "Write why on one line, 300 characters at most.")
    a = menus.ask(c, body.menu, body.why)
    if not a.get("already"):
        c.audit("Menu asked", menus.MENUS[body.menu].label, body.why.strip()[:200])
    return c.done()


class AnswerIn(BaseModel):
    """What the browser sends to POST /api/menus/asks/{ask_id}/answer."""
    said: str = Field("", max_length=300)


@router.post("/api/menus/asks/{ask_id}/answer")
def answer_ask(ask_id: str, body: AnswerIn, c: Ctx = Depends(admin)):
    """An admin closes an ask, with a few words for the person: POST /api/menus/asks/{ask_id}/answer. Admins only."""
    if not c.is_admin:
        raise Stop(403, "Only an admin can do this.")
    a = menus.answer(c, ask_id, body.said)
    if a is None:
        raise Stop(404, "This ask is answered already.")
    c.audit("Menu ask answered", f"{a['name']}: {menus.MENUS[a['menu']].label}", body.said.strip()[:200])
    return c.done()


class TeamIn(BaseModel):
    """What the browser sends to PUT /api/red/team."""
    dir: str = Field("", max_length=32)
    name: str = Field("", max_length=256)
    locals: list[str] = Field(default_factory=list, max_length=20)
    code: str = Field("", max_length=12)


@router.put("/api/red/team")
def set_red_team(body: TeamIn, c: Ctx = Depends(maint)):
    """Maintenance, Red team: PUT /api/red/team. A maintenance admin, with a fresh phone code. Activity and syslog: "Red team changed"."""
    if red.state(c.s).get("on"):
        raise Stop(409, "The red team is frozen while IT Factory is closed.")
    breakglass.fresh_code(c, body.code, "Changing the red team", "Red team not changed")
    t = red.set_team(c, body.dir, body.name, body.locals)
    c.audit("Red team changed", t["name"] or "no group", ", ".join(f"{n}@local" for n in t["locals"]) or "no local account")
    return c.done()


class CloseIn(BaseModel):
    """What the browser sends to POST /api/red/close: all of IT Factory (menu ""), or one menu."""
    menu: str = Field("", max_length=20)
    why: str = Field(min_length=1, max_length=1000)
    code: str = Field("", max_length=12)


@router.post("/api/red/close")
def red_close(body: CloseIn, c: Ctx = Depends(signed_in)):
    """The red button: POST /api/red/close. A member of the red team, with a fresh phone code."""
    if not red.member(c):
        raise Stop(403, "Only the red team presses it.")
    breakglass.fresh_code(c, body.code, "Closing IT Factory", "Red button refused")
    red.close(c, body.menu, body.why)
    return c.done()


class OpenIn(BaseModel):
    """What the browser sends to POST /api/red/open."""
    code: str = Field("", max_length=12)


@router.post("/api/red/open")
def red_open(body: OpenIn, c: Ctx = Depends(signed_in)):
    """Open again: POST /api/red/open. Two members of the red team, each with a fresh phone code; the second within 30 minutes."""
    if not red.member(c):
        raise Stop(403, "Only the red team opens it again.")
    breakglass.fresh_code(c, body.code, "Opening IT Factory again", "Red team: not opened")
    out = red.open_again(c)
    return c.done(**out)
