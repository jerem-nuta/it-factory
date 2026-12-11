"""Teams, requests to see a password, and projects with their requests."""

import datetime as dt

import re

from fastapi import APIRouter, Depends, File, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .. import access, crypto
from ..core import Ctx, Stop, admin, signed_in
from ..tables import AccessRequest, Account, Person, Project, ProjectFile, ProjectLink, ProjectLog, ProjectRequest, Server, Team, new_id, now

router = APIRouter(prefix="/api")
HOURS = (1, 4, 8, 24, 168)
STATUS = {"todo": "To do", "doing": "In progress", "wait": "Waiting", "done": "Done"}


# ---------- teams (admins)

class TeamIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    groups: list[str] = Field(min_length=1, max_length=50)


def _team(c: Ctx, t: Team, body: TeamIn, new: bool) -> None:
    t.name, t.groups = body.name.strip(), list(dict.fromkeys(g.strip()[:300] for g in body.groups if "|" in g))
    if not t.name or not t.groups:
        raise Stop(400, "Give the team a name and at least one group.")
    if new:
        c.s.add(t)
    try:
        c.s.flush()
    except IntegrityError:
        raise Stop(409, "Another team already has this name.") from None
    c.audit("Team created" if new else "Team changed", t.name, ", ".join(g.partition("|")[2] for g in t.groups))


@router.post("/teams")
def create_team(body: TeamIn, c: Ctx = Depends(admin)):
    t = Team()
    _team(c, t, body, True)
    return c.done(id=t.id)


@router.put("/teams/{team_id}")
def change_team(team_id: str, body: TeamIn, c: Ctx = Depends(admin)):
    t = c.s.get(Team, team_id)
    if t is None:
        raise Stop(404, "This team does not exist.")
    _team(c, t, body, False)
    return c.done()


@router.delete("/teams/{team_id}")
def delete_team(team_id: str, c: Ctx = Depends(admin)):
    t = c.s.get(Team, team_id)
    if t is None:
        raise Stop(404, "This team does not exist.")
    # deleting a team in use would show its accounts to everyone, or leave projects without owner
    used = [a.name for a in c.s.scalars(select(Account)) if team_id in (a.teams or []) or (a.approval or {}).get("by") == team_id]
    used += [p.title for p in c.s.scalars(select(Project).where(Project.owner_team == team_id))]
    if used:
        raise Stop(409, f"Used by {', '.join(used[:5])}. Change {'it' if len(used) == 1 else 'them'} first.")
    c.audit("Team deleted", t.name)
    c.s.delete(t)
    return c.done()


# ---------- asking to see a password

class AskIn(BaseModel):
    account: str = Field(max_length=32)
    why: str = Field(min_length=1, max_length=200)
    hours: int


@router.post("/asks")
def ask(body: AskIn, c: Ctx = Depends(signed_in)):
    a = c.s.get(Account, body.account)
    if a is None or not access.can_see(c, a):
        raise Stop(404, "This account does not exist.")
    if not access.must_ask(c, a):
        raise Stop(400, "This account opens without asking.")
    if body.hours not in HOURS or body.hours > a.approval.get("max", 4):
        raise Stop(400, "Choose a shorter time.")
    if not body.why.strip():
        raise Stop(400, "Say why you need it.")
    access.settle(c.s)
    if c.s.scalar(select(AccessRequest).where(AccessRequest.account_id == a.id, AccessRequest.who == c.me, AccessRequest.status.in_(["wait", "open"]))):
        raise Stop(409, "You already asked for this account.")
    c.s.add(AccessRequest(account_id=a.id, who=c.me, why=body.why.strip(), hours=body.hours))
    c.audit("Access asked", a.name, f"{body.hours} h: {body.why.strip()}")
    return c.done()


def _ask_row(c: Ctx, ask_id: str) -> tuple[AccessRequest, Account]:
    x = c.s.get(AccessRequest, ask_id, with_for_update=True)  # two people answering at once: only the first answer counts
    a = c.s.get(Account, x.account_id) if x else None
    if x is None or a is None:
        raise Stop(404, "This request does not exist any more.")
    return x, a


class Answer(BaseModel):
    note: str = Field("", max_length=200)


@router.post("/asks/{ask_id}/approve")
def approve(ask_id: str, c: Ctx = Depends(signed_in)):
    x, a = _ask_row(c, ask_id)
    if not access.can_answer(c, x, a):
        raise Stop(403, "You cannot answer this request.")
    if x.status != "wait":
        raise Stop(409, "Someone already answered this request.")
    x.status, x.by, x.until = "open", c.me, now() + dt.timedelta(hours=x.hours)
    c.audit("Access approved", a.name, f"for {x.who}, {x.hours} h")
    return c.done()


@router.post("/asks/{ask_id}/refuse")
def refuse(ask_id: str, body: Answer, c: Ctx = Depends(signed_in)):
    x, a = _ask_row(c, ask_id)
    if not access.can_answer(c, x, a):
        raise Stop(403, "You cannot answer this request.")
    if x.status != "wait":
        raise Stop(409, "Someone already answered this request.")
    x.status, x.by, x.note = "refused", c.me, body.note.strip()
    c.audit("Access refused", a.name, f"for {x.who}: {x.note}")
    return c.done()


@router.post("/asks/{ask_id}/cancel")
def cancel(ask_id: str, c: Ctx = Depends(signed_in)):
    x, a = _ask_row(c, ask_id)
    if x.who != c.me or x.status != "wait":
        raise Stop(409, "This request cannot be cancelled.")
    x.status = "cancelled"
    c.audit("Access request cancelled", a.name)
    return c.done()


@router.post("/asks/{ask_id}/close")
def close(ask_id: str, c: Ctx = Depends(signed_in)):
    x, a = _ask_row(c, ask_id)
    if not (x.who == c.me or access.can_answer(c, x, a)):
        raise Stop(403, "You cannot close this access.")
    if x.status != "open":
        raise Stop(409, "This access is already closed.")
    x.status, x.how, x.until = "ended", f"closed by {c.name}", now()
    c.audit("Access closed", a.name, f"for {x.who}")
    return c.done()


# ---------- projects

class ProjectIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    why: str = Field(min_length=1, max_length=300)
    start: dt.date
    due: dt.date
    links: list[str] = Field(default_factory=list, max_length=50)


def _checked(c: Ctx, body: ProjectIn) -> list[str]:
    if not body.title.strip() or not body.why.strip():
        raise Stop(400, "Enter a name and say why.")
    if body.due < body.start:
        raise Stop(400, "The due date is before the start.")
    out = []
    for k in dict.fromkeys(body.links):
        kind, _, key = k.partition("|")
        a = c.s.get(Account, key) if kind == "a" else None
        if (kind == "a" and a is not None and access.can_see(c, a)) or (kind == "s" and c.s.get(Server, key) is not None):
            out.append(k)
    return out


def _log(c: Ctx, p: Project, text: str) -> None:
    c.s.add(ProjectLog(project_id=p.id, by=c.me, text=text[:300]))


@router.post("/projects")
def create_project(body: ProjectIn, c: Ctx = Depends(admin)):
    p = Project(title=body.title.strip(), why=body.why.strip(), owner_user=c.me, admin=c.me, start=body.start, due=body.due, links=_checked(c, body), past=[])
    c.s.add(p)
    c.s.flush()
    _log(c, p, f"Created by {c.name}")
    c.audit("Project created", p.title)
    return c.done(id=p.id)


@router.post("/project-requests")
def ask_project(body: ProjectIn, c: Ctx = Depends(signed_in)):
    r = ProjectRequest(who=c.me, title=body.title.strip(), why=body.why.strip(), start=body.start, due=body.due, links=_checked(c, body))
    c.s.add(r)
    c.audit("Project asked", r.title)
    return c.done()


def _preq(c: Ctx, request_id: str) -> ProjectRequest:
    r = c.s.get(ProjectRequest, request_id, with_for_update=True)
    if r is None:
        raise Stop(404, "This request does not exist any more.")
    return r


@router.post("/project-requests/{request_id}/approve")
def approve_project(request_id: str, c: Ctx = Depends(admin)):
    r = _preq(c, request_id)
    if r.who == c.me:
        raise Stop(403, "Nobody answers their own request.")
    if r.status != "wait":
        raise Stop(409, "Someone already answered this request.")
    p = Project(title=r.title, why=r.why, owner_user=r.who, admin=c.me, start=r.start, due=r.due, links=r.links, past=[])
    c.s.add(p)
    c.s.flush()
    asker = c.s.get(Person, r.who)
    c.s.add(ProjectLog(project_id=p.id, by=r.who, at=r.at, text=f"Asked for by {asker.name if asker and asker.name else r.who}"))
    _log(c, p, f"Approved by {c.name}")
    r.status, r.by, r.project_id = "approved", c.me, p.id
    c.audit("Project approved", r.title, f"for {r.who}")
    return c.done(id=p.id)


@router.post("/project-requests/{request_id}/refuse")
def refuse_project(request_id: str, body: Answer, c: Ctx = Depends(admin)):
    r = _preq(c, request_id)
    if r.status != "wait":
        raise Stop(409, "Someone already answered this request.")
    r.status, r.by, r.note = "refused", c.me, body.note.strip()
    c.audit("Project refused", r.title, f"for {r.who}: {r.note}")
    return c.done()


@router.post("/project-requests/{request_id}/cancel")
def cancel_project(request_id: str, c: Ctx = Depends(signed_in)):
    r = _preq(c, request_id)
    if r.who != c.me or r.status != "wait":
        raise Stop(409, "This request cannot be cancelled.")
    r.status = "cancelled"
    c.audit("Project request cancelled", r.title)
    return c.done()


def _project(c: Ctx, project_id: str) -> Project:
    p = c.s.get(Project, project_id, with_for_update=True)
    if p is None:
        raise Stop(404, "This project does not exist any more.")
    if not access.can_change(c, p):
        raise Stop(403, "Only its owner and the admins can change this project.")
    return p


class StatusIn(BaseModel):
    status: str = Field(pattern="^(todo|doing|wait|done)$")


@router.put("/projects/{project_id}/status")
def project_status(project_id: str, body: StatusIn, c: Ctx = Depends(signed_in)):
    p = _project(c, project_id)
    if p.status != body.status:
        p.status = body.status
        _log(c, p, f"Moved to {STATUS[body.status]} by {c.name}")
        c.audit("Project changed", p.title, STATUS[body.status])
    return c.done()


class GiveIn(BaseModel):
    to: str = Field(max_length=340)  # "u|person" or "t|team id"


@router.post("/projects/{project_id}/give")
def give(project_id: str, body: GiveIn, c: Ctx = Depends(signed_in)):
    p = _project(c, project_id)
    kind, _, key = body.to.partition("|")
    if kind == "t":
        t = c.s.get(Team, key)
        if t is None:
            raise Stop(404, "This team does not exist.")
        p.owner_user, p.owner_team, to = "", t.id, "the team " + t.name
    elif kind == "u":
        who = c.s.get(Person, key)
        if who is None or (c.row.dir_id != "local" and who.dir_id != c.row.dir_id):
            raise Stop(400, "Choose someone of your directory who signed in at least once.")
        p.owner_user, p.owner_team, to = who.id, "", who.name or who.id
    else:
        raise Stop(400, "Choose a person or a team.")
    if not access.can_change(c, p) and c.me not in p.past:
        p.past = p.past + [c.me]  # they still see it, but cannot change it
    _log(c, p, f"Given to {to} by {c.name}")
    c.audit("Project given", p.title, to)
    return c.done()


@router.delete("/projects/{project_id}")
def delete_project(project_id: str, c: Ctx = Depends(admin)):
    p = _project(c, project_id)
    c.audit("Project deleted", p.title)
    c.s.delete(p)
    return c.done()


class PrefsIn(BaseModel):
    projects: str = Field(pattern="^(v|h)$")


@router.put("/me/prefs")
def prefs(body: PrefsIn, c: Ctx = Depends(signed_in)):
    p = c.s.get(Person, c.me)
    if p is not None:
        p.prefs = {**(p.prefs or {}), "projects": body.projects}
    return c.done()


# ---------- links and files of a project

FILE_MAX = 10 * 1024 * 1024
FILE_KINDS = ("pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "vsd", "vsdx", "drawio", "png", "jpg", "jpeg", "svg", "txt", "md", "csv")


class LinkIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=8, max_length=500)


@router.post("/projects/{project_id}/links")
def add_link(project_id: str, body: LinkIn, c: Ctx = Depends(signed_in)):
    p = _project(c, project_id)
    url = body.url.strip()
    if not re.fullmatch(r"https?://[^\s<>\"']+", url):
        raise Stop(400, "Enter an address that starts with https://")
    c.s.add(ProjectLink(project_id=p.id, name=body.name.strip(), url=url, by=c.me))
    _log(c, p, f"Link added by {c.name}: {body.name.strip()}")
    c.audit("Project link added", p.title, url)
    return c.done()


@router.delete("/projects/{project_id}/links/{link_id}")
def remove_link(project_id: str, link_id: str, c: Ctx = Depends(signed_in)):
    p = _project(c, project_id)
    x = c.s.get(ProjectLink, link_id)
    if x is None or x.project_id != p.id:
        raise Stop(404, "This link does not exist any more.")
    _log(c, p, f"Link removed by {c.name}: {x.name}")
    c.audit("Project link removed", p.title, x.url)
    c.s.delete(x)
    return c.done()


@router.post("/projects/{project_id}/files")
def add_file(project_id: str, file: UploadFile = File(), c: Ctx = Depends(signed_in)):
    p = _project(c, project_id)
    name = re.sub(r"[^\w .()-]+", "_", (file.filename or "file").rsplit("/", 1)[-1].rsplit("\\", 1)[-1]).strip()[:200] or "file"
    if name.rpartition(".")[2].lower() not in FILE_KINDS:
        raise Stop(400, "Use a document or a diagram: PDF, Word, Excel, PowerPoint, Visio, draw.io, PNG, JPG, SVG, text or CSV.")
    data = file.file.read(FILE_MAX + 1)
    if len(data) > FILE_MAX:
        raise Stop(400, "This file is larger than 10 MB.")
    if not data:
        raise Stop(400, "This file is empty.")
    file_id = new_id()  # each file is encrypted and tied to its own record
    c.s.add(ProjectFile(id=file_id, project_id=p.id, name=name, size=len(data), data=crypto.box().seal_bytes(data, f"project file:{file_id}"), by=c.me))
    _log(c, p, f"File added by {c.name}: {name}")
    c.audit("Project file added", p.title, f"{name}, {len(data)} bytes")
    return c.done()


@router.get("/projects/{project_id}/files/{file_id}")
def get_file(project_id: str, file_id: str, c: Ctx = Depends(signed_in)):
    x = c.s.get(ProjectFile, file_id)
    if x is None or x.project_id != project_id:
        raise Stop(404, "This file does not exist any more.")
    # always a download, never shown here: an SVG or HTML file cannot run anything in Strongbox's pages
    return Response(crypto.box().unseal_bytes(x.data, f"project file:{x.id}"), media_type="application/octet-stream", headers={"Content-Disposition": f'attachment; filename="{x.name}"', "X-Content-Type-Options": "nosniff"})


@router.delete("/projects/{project_id}/files/{file_id}")
def remove_file(project_id: str, file_id: str, c: Ctx = Depends(signed_in)):
    p = _project(c, project_id)
    x = c.s.get(ProjectFile, file_id)
    if x is None or x.project_id != p.id:
        raise Stop(404, "This file does not exist any more.")
    _log(c, p, f"File removed by {c.name}: {x.name}")
    c.audit("Project file removed", p.title, x.name)
    c.s.delete(x)
    return c.done()
