"""Teams, requests to see a password, and projects with their requests."""

import datetime as dt
import json

import re

from fastapi import Depends, File, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..answer import APIRouter
from .. import access, crypto, lint
from ..core import Ctx, Stop, admin, put_setting, signed_in
from ..tables import (AccessRequest, Account, DueRequest, Person, Project, ProjectFile, ProjectLink, ProjectLog, ProjectRequest, ProjectRequestFile, Server,
                      Team, new_id, now)

router = APIRouter(prefix="/api")
HOURS = (1, 4, 8, 24, 168)
STATUS = {"todo": "To do", "doing": "In progress", "wait": "Waiting", "done": "Done"}


# ---------- teams (admins)

class TeamIn(BaseModel):
    """What the browser sends to POST /api/teams and PUT /api/teams/{team_id}."""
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
    """Create team: POST /api/teams. Admins only."""
    t = Team()
    _team(c, t, body, True)
    return c.done(id=t.id)


@router.put("/teams/{team_id}")
def change_team(team_id: str, body: TeamIn, c: Ctx = Depends(admin)):
    """Change team: PUT /api/teams/{team_id}. Admins only."""
    t = c.s.get(Team, team_id)
    if t is None:
        raise Stop(404, "This team does not exist.")
    _team(c, t, body, False)
    return c.done()


@router.delete("/teams/{team_id}")
def delete_team(team_id: str, c: Ctx = Depends(admin)):
    """Delete team: DELETE /api/teams/{team_id}. Admins only.

    Activity: "Team deleted".
    """
    t = c.s.get(Team, team_id)
    if t is None:
        raise Stop(404, "This team does not exist.")
    # deleting a team in use would show its accounts to everyone, or leave projects without owner
    used = [a.label for a in c.s.scalars(select(Account)) if team_id in (a.teams or []) or team_id in ((a.approval or {}).get("by"), *((a.approval or {}).get("free") or []))]
    used += [p.title for p in c.s.scalars(select(Project).where(Project.owner_team == team_id))]
    if used:
        raise Stop(409, f"Used by {', '.join(used[:5])}. Change {'it' if len(used) == 1 else 'them'} first.")
    c.audit("Team deleted", t.name)
    c.s.delete(t)
    return c.done()


# ---------- asking to see a password

class AskIn(BaseModel):
    """What the browser sends to POST /api/asks."""
    account: str = Field(max_length=32)
    why: str = Field(min_length=1, max_length=200)
    hours: int


@router.post("/asks")
def ask(body: AskIn, c: Ctx = Depends(signed_in)):
    """Ask: POST /api/asks. Anyone signed in.

    Activity: "Access asked".
    """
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
    c.audit("Access asked", a.label, f"{body.hours} h: {body.why.strip()}")
    return c.done()


def _ask_row(c: Ctx, ask_id: str) -> tuple[AccessRequest, Account]:
    x = c.s.get(AccessRequest, ask_id, with_for_update=True)  # two people answering at once: only the first answer counts
    a = c.s.get(Account, x.account_id) if x else None
    if x is None or a is None:
        raise Stop(404, "This request does not exist any more.")
    return x, a


class Answer(BaseModel):
    """What the browser sends to POST /api/asks/{ask_id}/refuse and POST /api/project-requests/{request_id}/refuse and POST /api/due-requests/{request_id}/refuse."""
    note: str = Field("", max_length=200)


@router.post("/asks/{ask_id}/approve")
def approve(ask_id: str, c: Ctx = Depends(signed_in)):
    """Approve: POST /api/asks/{ask_id}/approve. Anyone signed in.

    Activity: "Access approved".
    """
    x, a = _ask_row(c, ask_id)
    if not access.can_answer(c, x, a):
        raise Stop(403, "You cannot answer this request.")
    if x.status != "wait":
        raise Stop(409, "Someone already answered this request.")
    x.status, x.by, x.until = "open", c.me, now() + dt.timedelta(hours=x.hours)
    c.audit("Access approved", a.label, f"for {x.who}, {x.hours} h")
    return c.done()


@router.post("/asks/{ask_id}/refuse")
def refuse(ask_id: str, body: Answer, c: Ctx = Depends(signed_in)):
    """Refuse: POST /api/asks/{ask_id}/refuse. Anyone signed in.

    Activity: "Access refused".
    """
    x, a = _ask_row(c, ask_id)
    if not access.can_answer(c, x, a):
        raise Stop(403, "You cannot answer this request.")
    if x.status != "wait":
        raise Stop(409, "Someone already answered this request.")
    x.status, x.by, x.note = "refused", c.me, body.note.strip()
    c.audit("Access refused", a.label, f"for {x.who}: {x.note}")
    return c.done()


@router.post("/asks/{ask_id}/cancel")
def cancel(ask_id: str, c: Ctx = Depends(signed_in)):
    """Cancel: POST /api/asks/{ask_id}/cancel. Anyone signed in.

    Activity: "Access request cancelled".
    """
    x, a = _ask_row(c, ask_id)
    if x.who != c.me or x.status != "wait":
        raise Stop(409, "This request cannot be cancelled.")
    x.status = "cancelled"
    c.audit("Access request cancelled", a.label)
    return c.done()


@router.post("/asks/{ask_id}/close")
def close(ask_id: str, c: Ctx = Depends(signed_in)):
    """Close: POST /api/asks/{ask_id}/close. Anyone signed in.

    Activity: "Access closed".
    """
    x, a = _ask_row(c, ask_id)
    if not (x.who == c.me or access.can_answer(c, x, a)):
        raise Stop(403, "You cannot close this access.")
    if x.status != "open":
        raise Stop(409, "This access is already closed.")
    x.status, x.how, x.until = "ended", f"closed by {c.name}", now()
    c.audit("Access closed", a.label, f"for {x.who}")
    return c.done()


# ---------- projects

URL = re.compile(r"https?://[^\s<>\"']+")
DOCS_MAX = 20  # links, and files, sent with a new project


class LinkIn(BaseModel):
    """What the browser sends to POST /api/projects/{project_id}/links."""
    name: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=8, max_length=500)


class ProjectIn(BaseModel):
    """What the browser sends to POST /api/projects and POST /api/project-requests."""
    title: str = Field(min_length=1, max_length=80)
    why: str = Field(min_length=1, max_length=100)
    objective: str = Field(min_length=1, max_length=500)
    start: dt.date
    due: dt.date  # the estimated due date
    links: list[str] = Field(default_factory=list, max_length=50)
    urls: list[LinkIn] = Field(default_factory=list, max_length=DOCS_MAX)


def _urls(body: ProjectIn) -> list[dict]:
    out = []
    for u in body.urls:
        url = u.url.strip()
        if not URL.fullmatch(url):
            raise Stop(400, f"The address of {u.name.strip()} must start with https:// or http://")
        out.append({"name": u.name.strip(), "url": url})
    return out


def _checked(c: Ctx, body: ProjectIn) -> list[str]:
    if not body.title.strip() or not body.why.strip() or not body.objective.strip():
        raise Stop(400, "Enter a name, say why, and give the objective.")
    if body.due < body.start:
        raise Stop(400, "The estimated due date is before the start.")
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
    """Create project: POST /api/projects. Admins only.

    Activity: "Project created".
    """
    p = Project(title=body.title.strip(), why=body.why.strip(), objective=body.objective.strip(), owner_user=c.me, admin=c.me, start=body.start, due=body.due,
                links=_checked(c, body), past=[])
    c.s.add(p)
    c.s.flush()
    for u in _urls(body):
        c.s.add(ProjectLink(project_id=p.id, name=u["name"], url=u["url"], by=c.me))
    _log(c, p, f"Created by {c.name}")
    c.audit("Project created", p.title)
    return c.done(id=p.id)


@router.post("/project-requests")
def ask_project(body: ProjectIn, c: Ctx = Depends(signed_in)):
    """Ask project: POST /api/project-requests. Anyone signed in.

    Activity: "Project asked".
    """
    r = ProjectRequest(id=new_id(), who=c.me, title=body.title.strip(), why=body.why.strip(), objective=body.objective.strip(), start=body.start, due=body.due,
                       links=_checked(c, body), urls=json.dumps(_urls(body)))
    c.s.add(r)
    c.audit("Project asked", r.title)
    return c.done(id=r.id)


def _preq(c: Ctx, request_id: str) -> ProjectRequest:
    r = c.s.get(ProjectRequest, request_id, with_for_update=True)
    if r is None:
        raise Stop(404, "This request does not exist any more.")
    return r


@router.post("/project-requests/{request_id}/approve")
def approve_project(request_id: str, c: Ctx = Depends(admin)):
    """Approve project: POST /api/project-requests/{request_id}/approve. Admins only.

    Activity: "Project approved".
    """
    r = _preq(c, request_id)
    if r.who == c.me:
        raise Stop(403, "Nobody answers their own request.")
    if r.status != "wait":
        raise Stop(409, "Someone already answered this request.")
    p = Project(title=r.title, why=r.why, objective=r.objective, owner_user=r.who, admin=c.me, start=r.start, due=r.due, links=r.links, past=[])
    c.s.add(p)
    c.s.flush()
    for u in json.loads(r.urls or "[]"):  # the links and documents sent with the request become the project's
        c.s.add(ProjectLink(project_id=p.id, name=u["name"], url=u["url"], by=r.who))
    for f in c.s.scalars(select(ProjectRequestFile).where(ProjectRequestFile.request_id == r.id)):
        file_id = new_id()
        data = crypto.box().unseal_bytes(f.data, f"request file:{f.id}")
        c.s.add(ProjectFile(id=file_id, project_id=p.id, name=f.name, size=f.size, data=crypto.box().seal_bytes(data, f"project file:{file_id}"), by=r.who))
        c.s.delete(f)
    asker = c.s.get(Person, r.who)
    c.s.add(ProjectLog(project_id=p.id, by=r.who, at=r.at, text=f"Asked for by {asker.name if asker and asker.name else r.who}"))
    _log(c, p, f"Approved by {c.name}")
    r.status, r.by, r.project_id = "approved", c.me, p.id
    c.audit("Project approved", r.title, f"for {r.who}")
    return c.done(id=p.id)


@router.post("/project-requests/{request_id}/refuse")
def refuse_project(request_id: str, body: Answer, c: Ctx = Depends(admin)):
    """Refuse project: POST /api/project-requests/{request_id}/refuse. Admins only.

    Activity: "Project refused".
    """
    r = _preq(c, request_id)
    if r.status != "wait":
        raise Stop(409, "Someone already answered this request.")
    r.status, r.by, r.note = "refused", c.me, body.note.strip()
    c.audit("Project refused", r.title, f"for {r.who}: {r.note}")
    return c.done()


@router.post("/project-requests/{request_id}/cancel")
def cancel_project(request_id: str, c: Ctx = Depends(signed_in)):
    """Cancel project: POST /api/project-requests/{request_id}/cancel. Anyone signed in.

    Activity: "Project request cancelled".
    """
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
    """What the browser sends to PUT /api/projects/{project_id}/status."""
    status: str = Field(pattern="^(todo|doing|wait|done)$")


@router.put("/projects/{project_id}/status")
def project_status(project_id: str, body: StatusIn, c: Ctx = Depends(signed_in)):
    """Project status: PUT /api/projects/{project_id}/status. Anyone signed in.

    Activity: "Project changed".
    """
    p = _project(c, project_id)
    if p.status != body.status:
        p.status = body.status
        _log(c, p, f"Moved to {STATUS[body.status]} by {c.name}")
        c.audit("Project changed", p.title, STATUS[body.status])
    return c.done()


class ObjectiveIn(BaseModel):
    """What the browser sends to PUT /api/projects/{project_id}/objective."""
    objective: str = Field(min_length=1, max_length=500)


@router.put("/projects/{project_id}/objective")
def project_objective(project_id: str, body: ObjectiveIn, c: Ctx = Depends(signed_in)):
    """Project objective: PUT /api/projects/{project_id}/objective. Anyone signed in.

    Activity: "Project changed".
    """
    p = _project(c, project_id)
    if not body.objective.strip():
        raise Stop(400, "Give the objective.")
    p.objective = body.objective.strip()
    _log(c, p, f"Objective changed by {c.name}")
    c.audit("Project changed", p.title, "objective")
    return c.done()


def mdy(d: dt.date | None) -> str:
    """A date as MM/DD/YYYY, as the Projects pages show dates."""
    return d.strftime("%m/%d/%Y") if d else ""


class DatesIn(BaseModel):
    """What the browser sends to PUT /api/projects/{project_id}/dates."""
    start: dt.date
    due: dt.date  # the estimated due date


@router.put("/projects/{project_id}/dates")
def project_dates(project_id: str, body: DatesIn, c: Ctx = Depends(signed_in)):
    """The start and the estimated due date: the owner and the admins change them at once."""
    p = _project(c, project_id)
    if body.due < body.start:
        raise Stop(400, "The estimated due date is before the start.")
    if p.critical and p.firm and body.start > p.firm:
        raise Stop(400, f"The start is after the due date, {mdy(p.firm)}. Only a manager changes the due date.")
    if (p.start, p.due) != (body.start, body.due):
        p.start, p.due = body.start, body.due
        _log(c, p, f"Dates changed by {c.name}: start {mdy(p.start)}, estimated due {mdy(p.due)}")
        c.audit("Project changed", p.title, f"start {mdy(p.start)}, estimated due {mdy(p.due)}")
    return c.done()


def manager(c: Ctx = Depends(signed_in)) -> Ctx:
    """Only for people with the Manager right."""
    if not c.is_manager:
        raise Stop(403, "Only a manager can do this.")
    return c


def _any_project(c: Ctx, project_id: str) -> Project:
    p = c.s.get(Project, project_id, with_for_update=True)
    if p is None:
        raise Stop(404, "This project does not exist any more.")
    return p


def _close_due_requests(c: Ctx, p: Project, how: str) -> None:
    for r in c.s.scalars(select(DueRequest).where(DueRequest.project_id == p.id, DueRequest.status == "wait")):
        r.status, r.by, r.note = "cancelled", c.me, how


class CriticalIn(BaseModel):
    """What the browser sends to PUT /api/projects/{project_id}/critical."""
    critical: bool
    firm: dt.date | None = None  # the due date, needed to mark a project critical


@router.put("/projects/{project_id}/critical")
def project_critical(project_id: str, body: CriticalIn, c: Ctx = Depends(manager)):
    """Project critical: PUT /api/projects/{project_id}/critical. Managers only (the Manager right).

    Activity: "Project marked critical", "Project no longer critical".
    """
    p = _any_project(c, project_id)
    if body.critical:
        if body.firm is None or body.firm < p.start:
            raise Stop(400, f"Give a due date on or after the start, {mdy(p.start)}.")
        if p.critical:
            raise Stop(409, "This project is already critical.")
        p.critical, p.firm = True, body.firm
        _log(c, p, f"Marked as critical by {c.name}, due {mdy(p.firm)}")
        c.audit("Project marked critical", p.title, f"due {mdy(p.firm)}")
    elif p.critical:
        _close_due_requests(c, p, "no longer critical")
        p.critical, p.firm = False, None
        _log(c, p, f"No longer critical, by {c.name}")
        c.audit("Project no longer critical", p.title)
    return c.done()


class FirmIn(BaseModel):
    """What the browser sends to PUT /api/projects/{project_id}/firm."""
    firm: dt.date


@router.put("/projects/{project_id}/firm")
def project_firm(project_id: str, body: FirmIn, c: Ctx = Depends(manager)):
    """A manager changes the due date of a critical project at once."""
    p = _any_project(c, project_id)
    if not p.critical:
        raise Stop(409, "This project is not critical: it has no due date, only an estimated one.")
    if body.firm < p.start:
        raise Stop(400, f"The due date is before the start, {mdy(p.start)}.")
    if body.firm != p.firm:
        _log(c, p, f"Due date moved from {mdy(p.firm)} to {mdy(body.firm)} by {c.name}, manager")
        c.audit("Project due date changed", p.title, f"{mdy(p.firm)} to {mdy(body.firm)}")
        p.firm = body.firm
        _close_due_requests(c, p, f"due date changed by {c.name}")
    return c.done()


class DueAskIn(BaseModel):
    """What the browser sends to POST /api/projects/{project_id}/due-requests."""
    firm: dt.date
    why: str = Field(min_length=1, max_length=100)


@router.post("/projects/{project_id}/due-requests")
def ask_due(project_id: str, body: DueAskIn, c: Ctx = Depends(signed_in)):
    """The owner (or an admin) of a critical project asks the managers to move its due date."""
    p = _project(c, project_id)
    if not p.critical:
        raise Stop(409, "This project is not critical: change its estimated due date directly.")
    if c.is_manager:
        raise Stop(400, "As a manager, change the due date directly.")
    if body.firm < p.start:
        raise Stop(400, f"The due date is before the start, {mdy(p.start)}.")
    if body.firm == p.firm:
        raise Stop(400, "This is already the due date.")
    if not body.why.strip():
        raise Stop(400, "Say why.")
    if c.s.scalar(select(DueRequest.id).where(DueRequest.project_id == p.id, DueRequest.status == "wait")):
        raise Stop(409, "A request to move this due date is already waiting.")
    c.s.add(DueRequest(project_id=p.id, who=c.me, old=p.firm, new=body.firm, why=body.why.strip()))
    _log(c, p, f"{c.name} asked to move the due date to {mdy(body.firm)}")
    c.audit("Due date asked", p.title, f"{mdy(p.firm)} to {mdy(body.firm)}: {body.why.strip()}")
    return c.done()


def _dreq(c: Ctx, request_id: str) -> DueRequest:
    r = c.s.get(DueRequest, request_id, with_for_update=True)
    if r is None:
        raise Stop(404, "This request does not exist any more.")
    if r.status != "wait":
        raise Stop(409, "Someone already answered this request.")
    return r


@router.post("/due-requests/{request_id}/approve")
def approve_due(request_id: str, c: Ctx = Depends(manager)):
    """Approve due: POST /api/due-requests/{request_id}/approve. Managers only (the Manager right).

    Activity: "Due date approved".
    """
    r = _dreq(c, request_id)
    if r.who == c.me:
        raise Stop(403, "Nobody answers their own request.")
    p = _any_project(c, r.project_id)
    if not p.critical:
        raise Stop(409, "This project is no longer critical.")
    asker = c.s.get(Person, r.who)
    _log(c, p, f"Due date moved from {mdy(p.firm)} to {mdy(r.new)}: asked by {asker.name if asker and asker.name else r.who}, approved by {c.name}, manager")
    c.audit("Due date approved", p.title, f"{mdy(p.firm)} to {mdy(r.new)}, for {r.who}")
    p.firm, r.status, r.by = r.new, "approved", c.me
    return c.done()


@router.post("/due-requests/{request_id}/refuse")
def refuse_due(request_id: str, body: Answer, c: Ctx = Depends(manager)):
    """Refuse due: POST /api/due-requests/{request_id}/refuse. Managers only (the Manager right).

    Activity: "Due date refused".
    """
    r = _dreq(c, request_id)
    if r.who == c.me:
        raise Stop(403, "Nobody answers their own request.")
    p = _any_project(c, r.project_id)
    r.status, r.by, r.note = "refused", c.me, body.note.strip()
    _log(c, p, f"Due date change refused by {c.name}" + (f": {r.note}" if r.note else ""))
    c.audit("Due date refused", p.title, f"for {r.who}: {r.note}")
    return c.done()


@router.post("/due-requests/{request_id}/cancel")
def cancel_due(request_id: str, c: Ctx = Depends(signed_in)):
    """Cancel due: POST /api/due-requests/{request_id}/cancel. Anyone signed in.

    Activity: "Due date request cancelled".
    """
    r = _dreq(c, request_id)
    if r.who != c.me:
        raise Stop(403, "Only the person who asked can cancel this request.")
    r.status = "cancelled"
    c.audit("Due date request cancelled", r.project_id)
    return c.done()


class GiveIn(BaseModel):
    """What the browser sends to POST /api/projects/{project_id}/give."""
    to: str = Field(max_length=340)  # "u|person" or "t|team id"


@router.post("/projects/{project_id}/give")
def give(project_id: str, body: GiveIn, c: Ctx = Depends(signed_in)):
    """Give: POST /api/projects/{project_id}/give. Anyone signed in.

    Activity: "Project given".
    """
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
    """Delete project: DELETE /api/projects/{project_id}. Admins only.

    Activity: "Project deleted".
    """
    p = _project(c, project_id)
    c.audit("Project deleted", p.title)
    c.s.delete(p)
    return c.done()


class TextIn(BaseModel):
    """Text size and font."""
    font: str = Field(pattern="^(onest|atkinson|system|mono)$")
    size: int = Field(ge=90, le=150)

    def model_post_init(self, _ctx) -> None:
        """Check the values once pydantic has read them."""
        if self.size not in TEXT_SIZES:
            raise ValueError("size")


TEXT_SIZES = (90, 100, 112, 125, 150)


class ColsIn(BaseModel):
    """The column widths of one table, in pixels; none to go back to the usual widths."""
    key: str = Field(min_length=1, max_length=120)
    widths: list[int] = Field(default_factory=list, max_length=40)


class PrefsIn(BaseModel):
    """What the browser sends to PUT /api/me/prefs."""
    projects: str | None = Field(None, pattern="^(v|h|d)$")
    text: TextIn | None = None
    cols: ColsIn | None = None


@router.put("/me/prefs")
def prefs(body: PrefsIn, c: Ctx = Depends(signed_in)):
    """Prefs: PUT /api/me/prefs. Anyone signed in."""
    p = c.s.get(Person, c.me)
    if p is not None:
        new = dict(p.prefs or {})
        if body.projects:
            new["projects"] = body.projects
        if body.cols:
            cols = {k: v for k, v in (new.get("cols") or {}).items() if k != body.cols.key}
            if body.cols.widths:
                if any(not 40 <= w <= 2000 for w in body.cols.widths):
                    raise Stop(400, "A column is between 40 and 2000 pixels wide.")
                cols[body.cols.key] = body.cols.widths
            new["cols"] = dict(list(cols.items())[-300:])  # the 300 tables changed last
        if "text" in body.model_fields_set:  # null: back to the default of everyone
            if body.text:
                new["text"] = body.text.model_dump()
            else:
                new.pop("text", None)
        p.prefs = new
    return c.done()


@router.put("/text-default")
def text_default(body: TextIn, c: Ctx = Depends(admin)):
    """Text default: PUT /api/text-default. Admins only.

    Activity: "Default text changed".
    """
    put_setting(c.s, "text", body.model_dump())
    c.audit("Default text changed", "", f"{body.font}, {body.size} %")
    return c.done()


# ---------- links and files of a project

FILE_MAX = 10 * 1024 * 1024
FILE_KINDS = ("pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "vsd", "vsdx", "drawio", "png", "jpg", "jpeg", "svg", "txt", "md", "csv", "sh", "yaml", "yml")
SCRIPTS = ("sh", "yaml", "yml")  # 2.7b (Jerem, 23 December 2026, 21:03): "add the possibility to upload .sh files or .yaml on project"


@router.post("/projects/{project_id}/links")
def add_link(project_id: str, body: LinkIn, c: Ctx = Depends(signed_in)):
    """Add link: POST /api/projects/{project_id}/links. Anyone signed in.

    Activity: "Project link added".
    """
    p = _project(c, project_id)
    url = body.url.strip()
    if not URL.fullmatch(url):
        raise Stop(400, "Enter an address that starts with https://")
    c.s.add(ProjectLink(project_id=p.id, name=body.name.strip(), url=url, by=c.me))
    _log(c, p, f"Link added by {c.name}: {body.name.strip()}")
    c.audit("Project link added", p.title, url)
    return c.done()


@router.delete("/projects/{project_id}/links/{link_id}")
def remove_link(project_id: str, link_id: str, c: Ctx = Depends(signed_in)):
    """Remove link: DELETE /api/projects/{project_id}/links/{link_id}. Anyone signed in.

    Activity: "Project link removed".
    """
    p = _project(c, project_id)
    x = c.s.get(ProjectLink, link_id)
    if x is None or x.project_id != p.id:
        raise Stop(404, "This link does not exist any more.")
    _log(c, p, f"Link removed by {c.name}: {x.name}")
    c.audit("Project link removed", p.title, x.url)
    c.s.delete(x)
    return c.done()


def _file(file: UploadFile) -> tuple[str, bytes]:
    """A document or a diagram up to 10 MB, with a safe name."""
    name = re.sub(r"[^\w .()-]+", "_", (file.filename or "file").rsplit("/", 1)[-1].rsplit("\\", 1)[-1]).strip()[:200] or "file"
    if name.rpartition(".")[2].lower() not in FILE_KINDS:
        raise Stop(400, "Use a document or a diagram: PDF, Word, Excel, PowerPoint, Visio, draw.io, PNG, JPG, SVG, text, CSV, or a .sh or .yaml file.")
    data = file.file.read(FILE_MAX + 1)
    if len(data) > FILE_MAX:
        raise Stop(400, "This file is larger than 10 MB.")
    if not data:
        raise Stop(400, "This file is empty.")
    if name.rpartition(".")[2].lower() in SCRIPTS:  # everybody who sees the project reads it: a password has its place in the vault
        try:
            text = data.decode()
        except UnicodeDecodeError:
            raise Stop(400, "This is not a text file.") from None
        found = next((x for x in lint.secrets(text) if x["level"] == "error"), None)
        if found:
            raise Stop(400, f"Line {found['line']}: {found['msg']} Everybody who sees the project would read it.")
    return name, data


@router.post("/projects/{project_id}/files")
def add_file(project_id: str, file: UploadFile = File(), c: Ctx = Depends(signed_in)):
    """Add file: POST /api/projects/{project_id}/files. Anyone signed in.

    Activity: "Project file added".
    """
    p = _project(c, project_id)
    name, data = _file(file)
    file_id = new_id()  # each file is encrypted and tied to its own record
    c.s.add(ProjectFile(id=file_id, project_id=p.id, name=name, size=len(data), data=crypto.box().seal_bytes(data, f"project file:{file_id}"), by=c.me))
    _log(c, p, f"File added by {c.name}: {name}")
    c.audit("Project file added", p.title, f"{name}, {len(data)} bytes")
    return c.done()


@router.get("/projects/{project_id}/files/{file_id}")
def get_file(project_id: str, file_id: str, c: Ctx = Depends(signed_in)):
    """Get file: GET /api/projects/{project_id}/files/{file_id}. Anyone signed in."""
    x = c.s.get(ProjectFile, file_id)
    if x is None or x.project_id != project_id:
        raise Stop(404, "This file does not exist any more.")
    # always a download, never shown here: an SVG or HTML file cannot run anything in IT Factory's pages
    headers = {"Content-Disposition": f'attachment; filename="{x.name}"', "X-Content-Type-Options": "nosniff"}
    return Response(crypto.box().unseal_bytes(x.data, f"project file:{x.id}"), media_type="application/octet-stream", headers=headers)


@router.delete("/projects/{project_id}/files/{file_id}")
def remove_file(project_id: str, file_id: str, c: Ctx = Depends(signed_in)):
    """Remove file: DELETE /api/projects/{project_id}/files/{file_id}. Anyone signed in.

    Activity: "Project file removed".
    """
    p = _project(c, project_id)
    x = c.s.get(ProjectFile, file_id)
    if x is None or x.project_id != p.id:
        raise Stop(404, "This file does not exist any more.")
    _log(c, p, f"File removed by {c.name}: {x.name}")
    c.audit("Project file removed", p.title, x.name)
    c.s.delete(x)
    return c.done()


# ---------- documents sent with a request for a project, before an admin answers

def _my_request(c: Ctx, request_id: str) -> ProjectRequest:
    r = _preq(c, request_id)
    if r.who != c.me or r.status != "wait":
        raise Stop(403, "Only the person who asked can add documents, while the request waits.")
    return r


@router.post("/project-requests/{request_id}/files")
def add_request_file(request_id: str, file: UploadFile = File(), c: Ctx = Depends(signed_in)):
    """Add request file: POST /api/project-requests/{request_id}/files. Anyone signed in.

    Activity: "Project request file added".
    """
    r = _my_request(c, request_id)
    if c.s.scalar(select(func.count()).select_from(ProjectRequestFile).where(ProjectRequestFile.request_id == r.id)) >= DOCS_MAX:
        raise Stop(400, f"Up to {DOCS_MAX} files.")
    name, data = _file(file)
    file_id = new_id()
    c.s.add(ProjectRequestFile(id=file_id, request_id=r.id, name=name, size=len(data), data=crypto.box().seal_bytes(data, f"request file:{file_id}")))
    c.audit("Project request file added", r.title, f"{name}, {len(data)} bytes")
    return c.done()


@router.get("/project-requests/{request_id}/files/{file_id}")
def get_request_file(request_id: str, file_id: str, c: Ctx = Depends(signed_in)):
    """Get request file: GET /api/project-requests/{request_id}/files/{file_id}. Anyone signed in."""
    r = c.s.get(ProjectRequest, request_id)
    x = c.s.get(ProjectRequestFile, file_id)
    if r is None or x is None or x.request_id != r.id or not (c.is_admin or r.who == c.me):
        raise Stop(404, "This file does not exist any more.")
    return Response(crypto.box().unseal_bytes(x.data, f"request file:{x.id}"), media_type="application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{x.name}"', "X-Content-Type-Options": "nosniff"})
