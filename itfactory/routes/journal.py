"""2.6k: the journal of a project, written by people (Jerem, 22 December 2026, 22:13: "today I did blabla, a ticket is open with, it works, plan to do some stuff").

Everyone sees the projects, so everyone reads the journal. Its owner, the people of its team and the admins write in it. The texts are encrypted
in the database. A text that looks like a password is refused: the vault is the place for it. The History of a project stays what IT Factory writes.
"""

import datetime as dt
import re

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from .. import access, lint
from ..answer import APIRouter
from ..core import Ctx, Stop, signed_in
from ..tables import Project, ProjectNote, now
from .workflows import _project

router = APIRouter(prefix="/api/projects")
KINDS = {"done": "Done", "ticket": "Ticket", "works": "It works", "problem": "Problem", "plan": "Planned"}
URL = re.compile(r"https?://[^\s\"'<>]{3,490}")
NEW = 40  # so many lines of a project go with the page; the older ones on demand. What is open always goes


class NoteIn(BaseModel):
    """One line of the journal."""

    kind: str = Field(max_length=7)
    text: str = Field(max_length=1000)
    party: str = Field("", max_length=80)
    num: str = Field("", max_length=60)
    url: str = Field("", max_length=500)
    day: str = Field("", max_length=10)


class DoneIn(BaseModel):
    """A ticket closed or a planned line done; false opens it again."""

    done: bool = True


def view(x: ProjectNote, me: str, name) -> dict:
    """A line, for the pages."""
    return {
        "id": x.id,
        "at": access.ms(x.at),
        "by": name(x.by),
        "me": x.by == me,
        "kind": x.kind,
        "text": x.text,
        "party": x.party,
        "num": x.num,
        "url": x.url,
        "day": x.day.isoformat() if x.day else "",
        "closed": access.ms(x.closed) if x.closed else 0,
        "closedBy": name(x.closed_by) if x.closed_by else "",
        "closedMe": bool(x.closed_by) and x.closed_by == me,
    }


def lines(s, me: str, name) -> dict[str, dict]:
    """For every project: {"notes": what is open and the newest, "older": how many more}. Newest first."""
    every: dict[str, list[ProjectNote]] = {}
    for x in s.scalars(select(ProjectNote).order_by(ProjectNote.at.desc(), ProjectNote.id)):
        every.setdefault(x.project_id, []).append(x)
    out = {}
    for pid, xs in every.items():
        keep = [x for i, x in enumerate(xs) if i < NEW or (x.kind in ("ticket", "plan") and x.closed is None)]
        out[pid] = {"notes": [view(x, me, name) for x in keep], "older": len(xs) - len(keep)}
    return out


def _clean(body: NoteIn) -> dict:
    """The line, checked."""
    if body.kind not in KINDS:
        raise Stop(400, "Choose what kind of line it is.")
    text = re.sub(r"[ \t]+", " ", body.text).strip()
    if len(text) < 2:
        raise Stop(400, "Write what happened.")
    if any(p["level"] == "error" for p in lint.secrets(f"{text}\n{body.url}\n{body.num}")):
        raise Stop(400, "This looks like a password or a key. Everyone who opens Projects can read the journal: keep it in the vault.")
    out = {"kind": body.kind, "text": text, "party": "", "num": "", "url": "", "day": None}
    if body.kind == "ticket":
        out |= {"party": body.party.strip(), "num": body.num.strip(), "url": body.url.strip()}
        if not out["party"]:
            raise Stop(400, "Say with whom the ticket is open, such as Nutanix or the network team.")
        if out["url"] and not URL.fullmatch(out["url"]):
            raise Stop(400, "Enter an address that starts with https://")
    if body.kind == "plan":
        try:
            out["day"] = dt.date.fromisoformat(body.day)
        except ValueError:
            raise Stop(400, "Choose the day it is planned for.") from None
        if not dt.date.today() - dt.timedelta(days=1) <= out["day"] <= dt.date.today() + dt.timedelta(days=730):
            raise Stop(400, "Choose a day from today on, within two years.")
    return out


def _line(c: Ctx, p: Project, note_id: str) -> ProjectNote:
    x = c.s.get(ProjectNote, note_id, with_for_update=True)
    if x is None or x.project_id != p.id:
        raise Stop(404, "This line does not exist any more.")
    return x


@router.post("/{project_id}/notes")
def add(project_id: str, body: NoteIn, c: Ctx = Depends(signed_in)):
    """Write in the journal of a project: POST /api/projects/{project_id}/notes. Its owner, its team and the admins. Activity: "Project journal"."""
    p = _project(c, project_id)
    x = ProjectNote(project_id=p.id, by=c.me, **_clean(body))
    c.s.add(x)
    c.audit("Project journal", p.title, KINDS[x.kind] + (f", with {x.party}" + (f", {x.num}" if x.num else "") if x.kind == "ticket" else f" for {x.day:%-d %B %Y}" if x.day else ""))
    return c.done()


@router.put("/{project_id}/notes/{note_id}")
def close(project_id: str, note_id: str, body: DoneIn, c: Ctx = Depends(signed_in)):
    """Close a ticket, or say that a planned line is done; or open it again: PUT /api/projects/{project_id}/notes/{note_id}. Activity: "Project journal"."""
    p = _project(c, project_id)
    x = _line(c, p, note_id)
    if x.kind not in ("ticket", "plan"):
        raise Stop(400, "Only a ticket is closed, and only a planned line is done.")
    x.closed, x.closed_by = (now(), c.me) if body.done else (None, "")
    what = ("Ticket closed" if x.kind == "ticket" else "Planned, now done") if body.done else ("Ticket open again" if x.kind == "ticket" else "Planned again")
    c.audit("Project journal", p.title, what + (f", with {x.party}" + (f", {x.num}" if x.num else "") if x.kind == "ticket" else ""))
    return c.done()


@router.delete("/{project_id}/notes/{note_id}")
def remove(project_id: str, note_id: str, c: Ctx = Depends(signed_in)):
    """Take a line out: DELETE /api/projects/{project_id}/notes/{note_id}. Who wrote it, or an admin. Activity: "Project journal"."""
    p = _project(c, project_id)
    x = _line(c, p, note_id)
    if x.by != c.me and not c.is_admin:
        raise Stop(403, "Only who wrote this line, or an admin, takes it out.")
    c.s.delete(x)
    c.audit("Project journal", p.title, f"A line taken out: {KINDS.get(x.kind, x.kind)}")
    return c.done()


@router.get("/{project_id}/notes")
def older(project_id: str, c: Ctx = Depends(signed_in)):
    """The whole journal of a project: GET /api/projects/{project_id}/notes. Everyone signed in, as the projects."""
    if c.s.get(Project, project_id) is None:
        raise Stop(404, "This project does not exist any more.")
    cache: dict = {}
    xs = c.s.scalars(select(ProjectNote).where(ProjectNote.project_id == project_id).order_by(ProjectNote.at.desc(), ProjectNote.id))
    return {"notes": [view(x, c.me, lambda p: access.name_of(c.s, p, cache)) for x in xs]}
