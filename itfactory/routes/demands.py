"""IT demands (1.9): forms that admins design and publish, and the demands people send with them.

The flow of a demand:
    sent -> (a manager approves, if the form asks for it) -> the team takes it -> done
A manager can refuse with a reason; the team can refuse too, also with a reason. The person who asked can cancel
until it is done. Everyone involved can write messages.

Rules that matter:
- A manager never approves their own demand (separation of duties).
- People fill the published copy of a form (`DemandForm.live`), never the draft an admin is changing.
- A list from IT Factory data offers only what the person may see: the same rules as the pages.
- A list can let people type a new choice; it is then offered to the admins, who keep it in the list or not.
- The answers, names, reasons and messages are encrypted in the database (see tables.py).
"""

import datetime as dt
import json
import re
import secrets

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..answer import APIRouter
from .. import access, automation, config, net
from ..core import Ctx, Stop, admin, client_ip, get_setting, record, signed_in
from ..net import Refused
from ..tables import Demand, DemandForm, Element, GroupRight, Project, Server, Subnet, Team, now

router = APIRouter(prefix="/api")

KINDS = {"text", "long", "number", "date", "list", "multi", "yesno", "table", "heading", "help"}
INPUTS = KINDS - {"heading", "help"}  # the kinds that take an answer
SOURCES = {"envs", "servers", "ahv", "subnets", "kind", "comps", "projects", "teams"}  # lists from IT Factory data
ICONS = {"net", "fw", "dns", "vm", "app", "key", "db", "disk", "other"}
FIELD_ID = re.compile(r"^[a-z][a-z0-9_]{0,23}$")
LIVE = ("wait", "todo", "doing")  # not finished yet
MAX_FIELDS, MAX_OPTS, MAX_ROWS, MAX_COLS, MAX_LOG = 60, 200, 50, 8, 300


# ---------- what a form looks like

class ColIn(BaseModel):
    """One column of a table field."""
    id: str = Field(pattern=FIELD_ID.pattern)
    label: str = Field(min_length=1, max_length=40)
    kind: str = Field("text", pattern="^(text|number|list)$")
    opts: list[str] = Field(default_factory=list, max_length=MAX_OPTS)
    min: float | None = None
    max: float | None = None


class WhenIn(BaseModel):
    """Show the field only when another field, earlier in the form, has a value."""
    f: str = Field(pattern=FIELD_ID.pattern)
    op: str = Field("is", pattern="^(is|not|set|unset)$")
    v: str = Field("", max_length=80)


class FieldIn(BaseModel):
    """One field of a form, as the designer sends it."""
    id: str = Field(pattern=FIELD_ID.pattern)
    kind: str
    label: str = Field("", max_length=80)
    help: str = Field("", max_length=600)
    req: bool = False
    src: str = Field("own", pattern="^(own|ado)$")  # list and multi: choices typed by the admin, or IT Factory data
    opts: list[str] = Field(default_factory=list, max_length=MAX_OPTS)
    data: str = Field("", max_length=12)  # when src is ado: one of SOURCES
    of: str = Field("", max_length=60)  # data "kind": the component type; data "ahv": "booking" for those open to booking
    new: bool = False  # list: people may type a new choice
    min: float | None = None
    max: float | None = None
    pattern: str = Field("", max_length=200)
    default: str = Field("", max_length=200)
    when: WhenIn | None = None
    cols: list[ColIn] = Field(default_factory=list, max_length=MAX_COLS)
    rows: int = Field(10, ge=1, le=MAX_ROWS)


class WhoIn(BaseModel):
    """Part of what the browser sends."""
    mode: str = Field("all", pattern="^(all|teams|admins)$")
    teams: list[str] = Field(default_factory=list, max_length=50)


class FormIn(BaseModel):
    """What the browser sends to POST /api/demand-forms and PUT /api/demand-forms/{form_id}."""
    name: str = Field(min_length=1, max_length=80)
    cat: str = Field("", max_length=40)
    descr: str = Field("", max_length=300)
    icon: str = Field("other", max_length=12)
    fields: list[FieldIn] = Field(default_factory=list, max_length=MAX_FIELDS)
    who: WhoIn = Field(default_factory=WhoIn)
    approve: bool = True
    team: str = Field("", max_length=32)
    time: str = Field("", max_length=40)
    auto: dict = Field(default_factory=dict)  # see automation.py


def _clean_opts(opts: list[str], where: str) -> list[str]:
    out = list(dict.fromkeys(o.strip()[:80] for o in opts if o.strip()))
    if len({o.lower() for o in out}) != len(out):
        raise Stop(400, f"{where}: the same choice is in the list twice.")
    return out


def _check_fields(c: Ctx, fields: list[FieldIn]) -> list[dict]:
    """Check the fields of a form and return them as stored. Every rule here protects the people who fill it."""
    seen: dict[str, str] = {}
    types = {n.lower() for n in _type_names(c)}
    out = []
    for f in fields:
        name = f.label.strip() or f.kind
        if f.kind not in KINDS:
            raise Stop(400, f"{name}: this kind of field does not exist.")
        if f.id in seen:
            raise Stop(400, f"Two fields have the key {f.id}.")
        if f.kind == "help":
            if not f.help.strip():
                raise Stop(400, "A help text is empty: write it, or remove it.")
        elif not f.label.strip():
            raise Stop(400, "Give every field a label.")
        x = {"id": f.id, "kind": f.kind, "label": f.label.strip(), "help": f.help.strip(), "req": f.req and f.kind in INPUTS}
        if f.kind in ("list", "multi"):
            x["src"] = f.src
            if f.src == "own":
                x["opts"] = _clean_opts(f.opts, name)
                if not x["opts"] and not (f.kind == "list" and f.new):
                    raise Stop(400, f"{name}: type the choices, or let people type a new one.")
            else:
                if f.data not in SOURCES:
                    raise Stop(400, f"{name}: choose which IT Factory data gives the choices.")
                if f.data == "kind" and f.of.strip().lower() not in types:
                    raise Stop(400, f"{name}: choose a component type.")
                x |= {"data": f.data, "of": f.of.strip() if f.data in ("kind", "ahv") else ""}
            x["new"] = f.new and f.kind == "list"
        if f.kind in ("number", "text", "long"):
            if f.min is not None and f.max is not None and f.min > f.max:
                raise Stop(400, f"{name}: the minimum is above the maximum.")
            x |= {"min": f.min, "max": f.max}
        if f.kind == "text" and f.pattern:
            try:
                re.compile(f.pattern)
            except re.error:
                raise Stop(400, f"{name}: the pattern is not a valid regular expression.") from None
            x["pattern"] = f.pattern
        if f.kind == "table":
            if not f.cols:
                raise Stop(400, f"{name}: give the table at least one column.")
            if len({k.id for k in f.cols}) != len(f.cols):
                raise Stop(400, f"{name}: two columns have the same key.")
            x |= {"cols": [{"id": k.id, "label": k.label.strip(), "kind": k.kind, "opts": _clean_opts(k.opts, name) if k.kind == "list" else [], "min": k.min, "max": k.max}
                           for k in f.cols], "rows": f.rows}
            if any(k["kind"] == "list" and not k["opts"] for k in x["cols"]):
                raise Stop(400, f"{name}: a list column needs its choices.")
        if f.kind in INPUTS and f.default:
            x["default"] = f.default.strip()
        if f.when:
            if f.when.f not in seen:
                raise Stop(400, f"{name}: \"show when\" must use a field above it.")
            x["when"] = {"f": f.when.f, "op": f.when.op, "v": f.when.v.strip()}
        seen[f.id] = f.kind
        out.append(x)
    return out


def _type_names(c: Ctx) -> list[str]:
    """Every component type: the kept names and the ones components use."""
    from .names import lists
    return list(lists(c.s, "type").get("items", [])) + list(c.s.scalars(select(Element.kind).distinct()))


def _store(c: Ctx, x: DemandForm, body: FormIn) -> None:
    if body.icon not in ICONS:
        raise Stop(400, "Choose one of the icons.")
    if body.team and c.s.get(Team, body.team) is None:
        raise Stop(400, "This team does not exist any more. Choose another one.")
    teams = [t for t in dict.fromkeys(body.who.teams) if c.s.get(Team, t) is not None]
    if body.who.mode == "teams" and not teams:
        raise Stop(400, "Choose at least one team who can ask, or let everyone ask.")
    x.name, x.cat, x.descr, x.icon = body.name.strip(), body.cat.strip(), body.descr.strip(), body.icon
    x.fields = _check_fields(c, body.fields)
    x.who = {"mode": body.who.mode, "teams": teams if body.who.mode == "teams" else []}
    x.approve, x.team, x.time = body.approve, body.team, body.time.strip()
    if len(json.dumps(body.auto)) > 200_000:
        raise Stop(413, "This automation is too long.")
    try:
        x.auto = automation.clean(body.auto, x.fields, c.s)
    except Refused as e:
        raise Stop(400, str(e)) from None
    x.by, x.changed = c.me, now()


def _draft(x: DemandForm) -> dict:
    """The parts of a form that publishing copies to people."""
    return {"name": x.name, "cat": x.cat, "descr": x.descr, "icon": x.icon, "fields": x.fields, "who": x.who, "approve": x.approve, "team": x.team, "time": x.time,
            "auto": x.auto or {}}


def _changed_since(x: DemandForm) -> bool:
    """The draft differs from what is published. Forms published before 1.9b have no automation in their copy."""
    return bool(x.live) and {"auto": {}, **x.live} != _draft(x)


def _get_form(c: Ctx, form_id: str) -> DemandForm:
    x = c.s.get(DemandForm, form_id, with_for_update=True)
    if x is None:
        raise Stop(404, "This form does not exist any more.")
    return x


def _saved(c: Ctx) -> None:
    try:
        c.s.flush()
    except IntegrityError:
        raise Stop(409, "Another form already has this name.") from None


@router.post("/demand-forms")
def create_form(body: FormIn, c: Ctx = Depends(admin)):
    """Create a form, as a draft: nobody sees it in IT demands until it is published."""
    x = DemandForm()
    _store(c, x, body)
    c.s.add(x)
    _saved(c)
    c.audit("IT demand form created", x.name, f"{len(x.fields)} fields")
    return c.done(id=x.id)


@router.put("/demand-forms/{form_id}")
def change_form(form_id: str, body: FormIn, c: Ctx = Depends(admin)):
    """Save the draft. A published form keeps its published copy until the next publish."""
    x = _get_form(c, form_id)
    old = x.name
    _store(c, x, body)
    _saved(c)
    c.audit("IT demand form changed", x.name, f"was {old}" if old != x.name else f"{len(x.fields)} fields")
    return c.done()


def _managers_exist(c: Ctx) -> bool:
    return bool(c.s.scalar(select(func.count()).select_from(GroupRight).where(GroupRight.right == "Manager")))


@router.post("/demand-forms/{form_id}/publish")
def publish(form_id: str, c: Ctx = Depends(admin)):
    """Copy the draft to IT demands. Checked here so that no demand can get stuck."""
    x = _get_form(c, form_id)
    if not any(f["kind"] in INPUTS for f in x.fields):
        raise Stop(400, "Add at least one field that people fill before publishing.")
    if x.approve and not _managers_exist(c):
        raise Stop(400, "Nobody can approve yet: give a group the Manager right in Groups and rights, or untick \"A manager approves\".")
    if x.team and c.s.get(Team, x.team) is None:
        raise Stop(400, "The team that answers does not exist any more. Choose another one.")
    try:
        x.auto = automation.clean(x.auto, x.fields, c.s, strict=True)
    except Refused as e:
        raise Stop(400, f"Automation: {e}") from None
    first = x.live is None
    x.live, x.on, x.changed = _draft(x), True, now()
    c.audit("IT demand form published", x.name, "first time" if first else "new version")
    return c.done()


@router.post("/demand-forms/{form_id}/unpublish")
def unpublish(form_id: str, c: Ctx = Depends(admin)):
    """Hide the form from IT demands. Demands already sent go on."""
    x = _get_form(c, form_id)
    x.on, x.changed = False, now()
    c.audit("IT demand form hidden", x.name)
    return c.done()


@router.delete("/demand-forms/{form_id}")
def delete_form(form_id: str, c: Ctx = Depends(admin)):
    """Delete a form. Its demands keep their answers: each demand holds a copy."""
    x = _get_form(c, form_id)
    c.audit("IT demand form deleted", x.name)
    c.s.delete(x)
    return c.done()


class OfferIn(BaseModel):
    """What the browser sends to POST /api/demand-forms/{form_id}/offers."""
    id: str = Field(max_length=16)
    keep: bool


def _offers(x: DemandForm) -> list[dict]:
    try:
        return json.loads(x.offers or "[]")
    except ValueError:
        return []


@router.post("/demand-forms/{form_id}/offers")
def answer_offer(form_id: str, body: OfferIn, c: Ctx = Depends(admin)):
    """A choice someone typed in a list: keep it in the list (draft and published copy), or let it go."""
    x = _get_form(c, form_id)
    offers = _offers(x)
    o = next((o for o in offers if o["id"] == body.id), None)
    if o is None:
        raise Stop(404, "This choice was already answered.")
    if body.keep:
        def add(fields: list[dict]) -> list[dict]:
            return [f | {"opts": f.get("opts", []) + [o["v"]]} if f["id"] == o["f"] and f.get("src") == "own" and o["v"].lower() not in
                    {v.lower() for v in f.get("opts", [])} else f for f in fields]
        x.fields = add(x.fields)
        if x.live:
            x.live = x.live | {"fields": add(x.live["fields"])}
    x.offers = json.dumps([v for v in offers if v["id"] != body.id])
    c.audit("IT demand choice kept" if body.keep else "IT demand choice not kept", x.name, o["v"])
    return c.done()


# ---------- who can do what

def can_ask(c: Ctx, live: dict) -> bool:
    """Whether this person may send a demand with this published form."""
    who = live.get("who") or {}
    mode = who.get("mode", "all")
    return c.is_admin or mode == "all" or (mode == "teams" and bool(access.my_team_ids(c) & set(who.get("teams", []))))


def can_work(c: Ctx, d: Demand) -> bool:
    """The team that answers it, or the admins when no team answers (admins can always step in)."""
    return c.is_admin or (bool(d.team) and d.team in access.my_team_ids(c))


def can_approve(c: Ctx, d: Demand) -> bool:
    """A manager approves a waiting demand, never their own."""
    return d.st == "wait" and c.is_manager and d.who != c.me


def can_see(c: Ctx, d: Demand) -> bool:
    """Who sees a demand: the person who asked, admins, the team that answers, and managers when it needs approval."""
    return d.who == c.me or c.is_admin or can_work(c, d) or (c.is_manager and d.approve)


# ---------- choices from IT Factory data

def choices(c: Ctx, data: str, of: str = "") -> list[tuple[str, str]]:
    """(value, label) of a list from IT Factory data, for this person: the same as the pages show them."""
    s = c.s
    hidden = set() if c.is_admin else set(s.scalars(select(Element.id).where(Element.restricted)))
    els = lambda q: [(e.id, e.name) for e in s.scalars(q.order_by(func.lower(Element.name))) if e.id not in hidden]  # noqa: E731
    if data == "envs":
        return [(e, e) for e in config.ENVIRONMENTS]
    if data == "servers":
        return [(x.id, f"{x.f}, {x.env}") for x in s.scalars(select(Server).order_by(Server.f))]
    if data == "ahv":
        rows = els(select(Element).where(Element.kind == "AHV cluster"))
        if of == "booking":
            on = {k for k, v in get_setting(s, "booking", {"clusters": {}}).get("clusters", {}).items() if (v or {}).get("on")}
            rows = [r for r in rows if r[0] in on]
        return rows
    if data == "kind":
        return els(select(Element).where(func.lower(Element.kind) == of.lower()))
    if data == "comps":
        return [(i, f"{n}") for i, n in els(select(Element))]
    if data == "subnets":
        return [(x.id, f"{x.name}, {x.cidr}" + (f", VLAN {x.vlan}" if x.vlan else "")) for x in s.scalars(select(Subnet).order_by(Subnet.lo, Subnet.name))
                if net.right_on(x, c.me, c.role, c.groups)]
    if data == "projects":
        return [(p.id, p.title) for p in s.scalars(select(Project).order_by(func.lower(Project.title)))]
    if data == "teams":
        return [(t.id, t.name) for t in s.scalars(select(Team).order_by(func.lower(Team.name)))]
    return []


# ---------- checking the answers

def shown(f: dict, answers: dict) -> bool:
    """Whether a field is shown, from its "show when" rule. Hidden fields are neither required nor kept."""
    w = f.get("when")
    if not w:
        return True
    v = answers.get(w["f"])
    text = ", ".join(map(str, v)) if isinstance(v, list) else "yes" if v is True else "no" if v is False else str(v or "")
    if w["op"] == "set":
        return bool(text)
    if w["op"] == "unset":
        return not text
    same = text.lower() == w["v"].lower() or (isinstance(v, list) and w["v"].lower() in [str(x).lower() for x in v])
    return same if w["op"] == "is" else not same


def _number(f: dict, v, label: str) -> float:
    try:
        n = float(v)
    except (TypeError, ValueError):
        raise Stop(400, f"{label}: type a number.") from None
    if f.get("min") is not None and n < f["min"] or f.get("max") is not None and n > f["max"]:
        lo, hi = f.get("min"), f.get("max")
        raise Stop(400, f"{label}: " + (f"between {lo:g} and {hi:g}." if lo is not None and hi is not None else f"at least {lo:g}." if lo is not None else f"at most {hi:g}."))
    return int(n) if n.is_integer() else n


def _text(f: dict, v, label: str, longest: int) -> str:
    if not isinstance(v, str):
        raise Stop(400, f"{label}: type text.")
    v = v.strip()
    lo, hi = f.get("min"), f.get("max")
    if len(v) > min(longest, int(hi) if hi is not None else longest):
        raise Stop(400, f"{label}: at most {min(longest, int(hi) if hi is not None else longest)} characters.")
    if v and lo is not None and len(v) < lo:
        raise Stop(400, f"{label}: at least {lo:g} characters.")
    if v and f.get("pattern") and not re.fullmatch(f["pattern"], v):
        raise Stop(400, f"{label}: this is not in the expected form.")
    return v


def check_answers(c: Ctx, live: dict, given: dict) -> tuple[list[dict], list[tuple[str, str]]]:
    """Check every answer against its field. Returns the answers as stored, and the new choices typed in lists."""
    out, new, kept = [], [], {}
    for f in live["fields"]:
        if f["kind"] not in INPUTS:
            continue
        label = f["label"]
        if not shown(f, kept):
            continue
        v = given.get(f["id"])
        empty = v is None or v == "" or v == [] or (f["kind"] == "table" and not any(any(str(x).strip() for x in r.values()) for r in v if isinstance(r, dict)))
        if empty:
            if f.get("req"):
                raise Stop(400, f"{label}: this answer is needed.")
            continue
        k, show = f["kind"], ""
        if k in ("text", "long"):
            v = _text(f, v, label, 200 if k == "text" else 4000)
            show = v
        elif k == "number":
            v = _number(f, v, label)
            show = f"{v:g}" if isinstance(v, float) else str(v)
        elif k == "date":
            try:
                v = dt.date.fromisoformat(str(v)).isoformat()
            except ValueError:
                raise Stop(400, f"{label}: choose a date.") from None
            show = v
        elif k == "yesno":
            if not isinstance(v, bool):
                raise Stop(400, f"{label}: answer yes or no.")
            show = "Yes" if v else "No"
        elif k in ("list", "multi"):
            opts = [(o, o) for o in f.get("opts", [])] if f.get("src", "own") == "own" else choices(c, f.get("data", ""), f.get("of", ""))
            labels = dict(opts)
            vs = v if isinstance(v, list) else [v]
            if k == "list" and len(vs) != 1 or not all(isinstance(x, str) for x in vs):
                raise Stop(400, f"{label}: choose one.")
            bad = [x for x in vs if x not in labels]
            if bad and k == "list" and f.get("new") and f.get("src", "own") == "own":
                typed = bad[0].strip()[:80]
                same = next((o for o, _ in opts if o.lower() == typed.lower()), None)
                if same:
                    vs = [same]
                elif typed:
                    labels[typed] = typed
                    vs = [typed]
                    new.append((f["id"], typed))
                bad = []
            if bad:
                raise Stop(400, f"{label}: this choice is not in the list any more. Choose again.")
            v = vs[0] if k == "list" else list(dict.fromkeys(vs))
            show = ", ".join(labels[x] for x in (vs if k == "multi" else [v])) + (" (new)" if new and new[-1] == (f["id"], v) else "")
        elif k == "table":
            if not isinstance(v, list) or len(v) > f.get("rows", 10):
                raise Stop(400, f"{label}: at most {f.get('rows', 10)} rows.")
            rows = []
            for i, r in enumerate(v, 1):
                if not isinstance(r, dict) or not any(str(x).strip() for x in r.values()):
                    continue
                row = {}
                for col in f["cols"]:
                    cv, where = r.get(col["id"], ""), f"{label}, row {i}, {col['label']}"
                    if cv in ("", None):
                        row[col["id"]] = ""
                    elif col["kind"] == "number":
                        row[col["id"]] = _number(col, cv, where)
                    elif col["kind"] == "list":
                        if cv not in col["opts"]:
                            raise Stop(400, f"{where}: choose one of the list.")
                        row[col["id"]] = cv
                    else:
                        row[col["id"]] = _text({}, str(cv), where, 200)
                rows.append(row)
            v = rows
            show = "; ".join(", ".join(f"{col['label']} {r[col['id']]}" for col in f["cols"] if r[col["id"]] != "") for r in rows)
        kept[f["id"]] = v
        out.append({"f": f["id"], "label": label, "kind": k, "show": show, "v": v} | ({"cols": [{"id": x["id"], "label": x["label"]} for x in f["cols"]]} if k == "table" else {}))
    if not out:
        raise Stop(400, "Answer at least one question.")
    return out, new


# ---------- sending and following a demand

def _history(d: Demand) -> list:
    try:
        return json.loads(d.log or "[]")
    except ValueError:
        return []


def _note(c: Ctx, d: Demand, text: str, kind: str = "event") -> None:
    d.log = json.dumps((_history(d) + [[now().isoformat(timespec="seconds"), c.name, text[:1000], kind]])[-MAX_LOG:])
    d.changed = now()


def label(d: Demand) -> str:
    """The number people read, such as DEM-0012."""
    return f"DEM-{d.num:04d}"


class DemandIn(BaseModel):
    """What the browser sends to POST /api/demands."""
    form: str = Field(max_length=32)
    answers: dict = Field(default_factory=dict)
    needed: dt.date | None = None
    project: str = Field("", max_length=32)


@router.post("/demands")
def send(body: DemandIn, c: Ctx = Depends(signed_in)):
    """Send a demand with a published form."""
    x = c.s.get(DemandForm, body.form, with_for_update=True)
    if x is None or not x.on or not x.live or not can_ask(c, x.live):
        raise Stop(404, "This form is not offered any more.")
    if len(json.dumps(body.answers)) > 200_000:
        raise Stop(413, "These answers are too long.")
    live = x.live
    answers, new = check_answers(c, live, body.answers)
    if body.needed and body.needed < dt.date.today():
        raise Stop(400, "The date it is needed by is in the past.")
    if body.project and c.s.get(Project, body.project) is None:
        raise Stop(400, "This project does not exist any more.")
    team = c.s.get(Team, live["team"]) if live.get("team") else None
    num = (c.s.scalar(select(func.max(Demand.num))) or 0) + 1
    d = Demand(num=num, form_id=x.id, form_name=live["name"], icon=live.get("icon", "other"), who=c.me, who_name=c.name, answers=json.dumps(answers),
               needed=body.needed, project=body.project, approve=bool(live.get("approve")), team=team.id if team else "", tname=team.name if team else "",
               st="wait" if live.get("approve") else "todo")
    auto = live.get("auto") or {}
    if auto.get("on"):
        d.auto = {**auto, "fields": [{"id": f["id"], "kind": f["kind"], "src": f.get("src", "own"), "data": f.get("data", "")} for f in live["fields"]]}
    _note(c, d, "Sent" + ("; a manager approves first" if d.approve else ""))
    now_ = _auto_now(c, d, "by itself, when sent")
    c.s.add(d)
    if new:
        x.offers = json.dumps(_offers(x) + [{"id": secrets.token_hex(4), "f": f, "v": v, "num": num} for f, v in new])
    try:
        c.s.flush()
    except IntegrityError:
        raise Stop(409, "Someone sent a demand at the same moment. Send it again.") from None
    c.audit("IT demand sent", f"{label(d)} {d.form_name}", "waits for a manager" if d.approve else f"to {d.tname or 'the admins'}")
    out = c.done(id=d.id, num=label(d))
    if now_:
        automation.start(d.id, automation.SYSTEM, automation.SYSTEM, client_ip(c.request))
    return out


def _auto_now(c: Ctx, d: Demand, how: str) -> bool:
    """When the form runs its automation by itself and the demand is ready for the team: mark the run as started."""
    if not (d.auto or {}).get("on") or d.auto.get("when") != "approved" or d.st != "todo":
        return False
    automation.begin(d, automation.SYSTEM, how)
    _note(c, d, "Automation started by itself")
    return True


def _get(c: Ctx, demand_id: str) -> Demand:
    d = c.s.get(Demand, demand_id, with_for_update=True)  # two people answering at once: only the first answer counts
    if d is None or not can_see(c, d):
        raise Stop(404, "This demand does not exist.")
    return d


class Reason(BaseModel):
    """What the browser sends to POST /api/demands/{demand_id}/refuse and POST /api/demands/{demand_id}/done."""
    text: str = Field("", max_length=1000)


@router.post("/demands/{demand_id}/approve")
def approve(demand_id: str, c: Ctx = Depends(signed_in)):
    """Approve: POST /api/demands/{demand_id}/approve. Anyone signed in.

    Activity: "IT demand approved".
    """
    d = _get(c, demand_id)
    if not can_approve(c, d):
        raise Stop(403 if d.st == "wait" else 409, "Only a manager who did not ask can approve it." if d.st == "wait" else "Someone already answered this demand.")
    d.st, d.mgr = "todo", c.me
    _note(c, d, "Approved; " + (f"to the {d.tname}" if d.tname else "to the admins"))
    now_ = _auto_now(c, d, f"by itself, after approval by {c.name}")
    c.audit("IT demand approved", f"{label(d)} {d.form_name}")
    out = c.done()
    if now_:
        automation.start(d.id, automation.SYSTEM, automation.SYSTEM, client_ip(c.request))
    return out


@router.post("/demands/{demand_id}/refuse")
def refuse(demand_id: str, body: Reason, c: Ctx = Depends(signed_in)):
    """The manager refuses before the work, or the team refuses when it cannot be done. A reason is always needed."""
    d = _get(c, demand_id)
    why = body.text.strip()
    if not why:
        raise Stop(400, "Give the reason: the person who asked sees it.")
    if can_approve(c, d):
        d.mgr = c.me
        who = "the manager"
    elif d.st in ("todo", "doing") and can_work(c, d):
        d.taker = d.taker or c.me
        who = d.tname or "the admins"
    else:
        raise Stop(409, "This demand cannot be refused now.")
    d.st, d.reason = "refused", why
    _note(c, d, f"Refused by {who}: {why}")
    c.audit("IT demand refused", f"{label(d)} {d.form_name}", why)
    return c.done()


@router.post("/demands/{demand_id}/take")
def take(demand_id: str, c: Ctx = Depends(signed_in)):
    """Take: POST /api/demands/{demand_id}/take. Anyone signed in.

    Activity: "IT demand taken".
    """
    d = _get(c, demand_id)
    if not can_work(c, d):
        raise Stop(403, "Only the team that answers can take it.")
    if d.st != "todo":
        raise Stop(409, "Someone already took this demand." if d.st == "doing" else "This demand is not waiting for the team.")
    d.st, d.taker = "doing", c.me
    _note(c, d, f"Taken by {c.name}")
    c.audit("IT demand taken", f"{label(d)} {d.form_name}")
    return c.done()


@router.post("/demands/{demand_id}/done")
def done(demand_id: str, body: Reason, c: Ctx = Depends(signed_in)):
    """Done: POST /api/demands/{demand_id}/done. Anyone signed in.

    Activity: "IT demand done".
    """
    d = _get(c, demand_id)
    if not can_work(c, d):
        raise Stop(403, "Only the team that answers can mark it done.")
    if d.st not in ("todo", "doing"):
        raise Stop(409, "This demand is not waiting for the team.")
    d.st, d.taker, d.reason = "done", d.taker or c.me, body.text.strip()
    _note(c, d, "Done" + (f": {d.reason}" if d.reason else ""))
    c.audit("IT demand done", f"{label(d)} {d.form_name}", d.reason)
    return c.done()


def answered(s, d: Demand, who: str, who_name: str, text: str) -> None:
    """2.5a: IT operations wrote what the demand asks for: it is done, by the admin who wrote it."""
    d.st, d.taker, d.reason, d.changed = "done", who, text[:1000], now()
    d.log = json.dumps((_history(d) + [[now().isoformat(timespec="seconds"), who_name or who, f"Done: {text}"[:1000], "event"]])[-MAX_LOG:])
    record(s, who, "", "IT demand done", f"{label(d)} {d.form_name}", text)


@router.post("/demands/{demand_id}/cancel")
def cancel(demand_id: str, c: Ctx = Depends(signed_in)):
    """Cancel: POST /api/demands/{demand_id}/cancel. Anyone signed in.

    Activity: "IT demand cancelled".
    """
    d = _get(c, demand_id)
    if d.who != c.me or d.st not in LIVE:
        raise Stop(409, "This demand cannot be cancelled.")
    d.st = "cancelled"
    _note(c, d, "Cancelled by the person who asked")
    c.audit("IT demand cancelled", f"{label(d)} {d.form_name}")
    return c.done()


class RunIn(BaseModel):
    """What the browser may send to POST /api/demands/{demand_id}/run (2.0b). Nothing: a run with the vault accounts."""
    dry: bool = False  # only what reads is sent; see automation.py
    typed: bool = False  # sign in with the account below instead of the vault accounts, for this run only
    kind: str = Field(default="directory", max_length=20)  # directory (a Company ID, user@domain) or local
    login: str = Field(default="", max_length=200)
    password: str = Field(default="", max_length=500)


def _typed(body) -> tuple[str, str] | None:
    """The account typed for one run, checked, or None for the vault accounts. Never saved."""
    if not body or not body.typed:
        return None
    try:
        return automation.typed_account(body.kind, body.login, body.password)
    except Refused as e:
        raise Stop(400, str(e)) from None


@router.post("/demands/{demand_id}/run")
def run(demand_id: str, body: RunIn | None = None, c: Ctx = Depends(signed_in)):
    """Run the automation of the form now: the team that answers, or the admins, once approved.

    A dry run (2.0b) sends only what reads, never marks the demand done, and is allowed before approval too. The team
    may sign in with an account typed for this run instead of the vault accounts: it is never saved.
    The calls are made in a thread; the page follows the run. Activity: "IT demand automation started", then
    "IT demand automation ran" or "IT demand automation failed" (a dry run: "IT demand automation dry run").
    """
    body = body or RunIn()
    d = _get(c, demand_id)
    if not can_work(c, d):
        raise Stop(403, "Only the team that answers can run it.")
    if not (d.auto or {}).get("on"):
        raise Stop(400, "This form has no automation.")
    if d.st not in (("wait", "todo", "doing") if body.dry else ("todo", "doing")):
        raise Stop(409, "This demand is not waiting for the team.")
    if automation.running(d):
        raise Stop(409, "The automation is already running.")
    typed = _typed(body)
    if d.st == "todo" and not body.dry:
        d.st, d.taker = "doing", c.me
    automation.begin(d, c.me, c.name, body.dry)
    what = "Dry run" if body.dry else "Automation"
    _note(c, d, f"{what} started by {c.name}" + (f", as {typed[0] or 'a token typed'} (typed for this run)" if typed else ""))
    c.audit("IT demand automation started", f"{label(d)} {d.form_name}", f"{len(d.auto.get('steps', []))} steps" + (", dry run" if body.dry else "")
            + (f", as {typed[0] or 'a token typed'} (typed for this run)" if typed else ""))
    out = c.done()
    automation.start(d.id, c.me, c.name, client_ip(c.request), body.dry, typed)
    return out


class PreviewIn(BaseModel):
    """What the browser sends to POST /api/demand-forms/automation/preview: the design as it is on the screen."""
    fields: list[FieldIn] = Field(default_factory=list, max_length=MAX_FIELDS)
    auto: dict = Field(default_factory=dict)
    answers: dict = Field(default_factory=dict)


def _preview_answers(c: Ctx, fields: list[dict], given: dict) -> list[dict]:
    """The answers typed in the designer's Preview, as a demand keeps them."""
    answers = []
    for f in fields:
        if f["kind"] not in INPUTS or not shown(f, {a["f"]: a["v"] for a in answers}):
            continue
        v = given.get(f["id"], f.get("default", ""))
        if v in (None, "", []):
            continue
        show = v
        if f["kind"] in ("list", "multi") and f.get("src") == "ado":
            labels = dict(choices(c, f.get("data", ""), f.get("of", "")))
            show = ", ".join(labels.get(x, x) for x in (v if isinstance(v, list) else [v]))
        answers.append({"f": f["id"], "label": f["label"], "kind": f["kind"], "show": show if isinstance(show, str) else json.dumps(show), "v": v})
    return answers


@router.post("/demand-forms/automation/preview")
def preview(body: PreviewIn, c: Ctx = Depends(admin)):
    """Show the calls a demand with these answers would make. Nothing is sent. Admins only."""
    fields = _check_fields(c, body.fields)
    try:
        auto = automation.clean(body.auto, fields, c.s)
    except Refused as e:
        raise Stop(400, str(e)) from None
    answers = _preview_answers(c, fields, body.answers)
    demand = {"num": "DEM-0000", "who": c.me, "whoName": c.name, "needed": "", "project": "", "form": "Preview"}
    return {"calls": automation.preview(c.s, fields, auto, answers, demand) if auto else []}


class TestIn(PreviewIn):
    """What the browser sends to POST /api/demand-forms/automation/test (2.0b).

    The design, the answers of the preview, the mode, and the account to sign in with.
    """
    name: str = Field(default="", max_length=120)
    dry: bool = True
    sure: bool = False  # a test for real: the admin clicked twice
    typed: bool = False
    kind: str = Field(default="directory", max_length=20)
    login: str = Field(default="", max_length=200)
    password: str = Field(default="", max_length=500)


@router.post("/demand-forms/automation/test")
def test(body: TestIn, c: Ctx = Depends(admin)):
    """Test the automation of the design on the screen with the answers of the preview. Admins only.

    A dry run sends only what reads (see automation.py); a test for real sends every call and needs sure. It signs in
    with the vault accounts of the steps, or with an account typed for this test, never saved. It runs in a thread:
    the page asks GET /api/demand-forms/automation/test/{id}. Activity: "IT demand form tested".
    """
    fields = _check_fields(c, body.fields)
    try:
        auto = automation.clean(body.auto, fields, c.s)
    except Refused as e:
        raise Stop(400, str(e)) from None
    if not auto or not auto.get("steps"):
        raise Stop(400, "Add a step first.")
    if not body.dry and not body.sure:
        raise Stop(400, "A test for real sends every call: confirm it.")
    typed = _typed(body)
    answers = _preview_answers(c, fields, body.answers)
    demand = {"num": "DEM-0000", "who": c.me, "whoName": c.name, "needed": "", "project": "", "form": body.name or "Test"}
    test_id = automation.test_begin(c.s, body.name or "A form being designed", c.name, body.dry)
    c.audit("IT demand form test started", body.name or "A form being designed", ("dry run" if body.dry else "for real")
            + (f", as {typed[0] or 'a token typed'} (typed for this test)" if typed else ", with the vault accounts"))
    c.s.commit()
    automation.test_start(test_id, fields, auto, answers, demand, c.me, client_ip(c.request), body.dry, typed)
    return {"id": test_id}


@router.get("/demand-forms/automation/test/{test_id}")
def test_result(test_id: str, c: Ctx = Depends(admin)):
    """Where a test of the designer stands, and its steps once it ended. Admins only."""
    out = automation.test_result(c.s, test_id)
    if out is None:
        raise Stop(404, "This test is not kept any more.")
    return out


class MessageIn(BaseModel):
    """What the browser sends to POST /api/demands/{demand_id}/messages."""
    text: str = Field(min_length=1, max_length=1000)


@router.post("/demands/{demand_id}/messages")
def message(demand_id: str, body: MessageIn, c: Ctx = Depends(signed_in)):
    """Write to the person who asked, the manager or the team. Everyone who sees the demand sees the messages."""
    d = _get(c, demand_id)
    if not body.text.strip():
        raise Stop(400, "Write the message.")
    _note(c, d, body.text.strip(), "msg")
    c.audit("IT demand message", f"{label(d)} {d.form_name}")
    return c.done()


# ---------- what the pages see

def _automation_view(c: Ctx, d: Demand) -> dict:
    """The automation of a demand: what it calls for the manager, the team and admins; what was sent and answered for the team and admins only."""
    auto = d.auto or {}
    if not auto.get("on"):
        return {"auto": False}
    full = can_work(c, d)
    runs = automation.runs_of(d)
    if not full:
        runs = [{k: v for k, v in r.items() if k != "steps"} | {"steps": [{"name": x["name"], "ok": x["ok"], "result": x["result"]} for x in r.get("steps", [])]} for r in runs]
    return {"auto": True, "autoWhen": auto.get("when", "team"), "autoDone": bool(auto.get("done")), "plan": automation.plan(auto) if (full or can_approve(c, d) or c.is_manager) else [],
            "runs": runs, "running": automation.running(d), "canRun": full and d.st in ("todo", "doing") and not automation.running(d),
            "canDry": full and d.st in ("wait", "todo", "doing") and not automation.running(d), "signs": any(st.get("auth") != "none" for st in auto.get("steps", []))}


def everything(c: Ctx) -> dict:
    """The forms this person can ask with, the demands they may see, and for admins the drafts and new choices."""
    s, names = c.s, {}
    teams = {t.id: t.name for t in s.scalars(select(Team))}
    forms = [x for x in s.scalars(select(DemandForm).order_by(func.lower(DemandForm.name)))]
    offered = [{"id": x.id, "name": x.live["name"], "cat": x.live.get("cat") or "Other", "descr": x.live.get("descr", ""), "icon": x.live.get("icon", "other"),
                "fields": x.live["fields"], "approve": x.live.get("approve", False), "team": teams.get(x.live.get("team", ""), ""), "time": x.live.get("time", "")}
               for x in forms if x.on and x.live and can_ask(c, x.live)]
    mine_teams = access.my_team_ids(c)
    out = []
    for d in s.scalars(select(Demand).order_by(Demand.num.desc()).limit(1000)):
        if not can_see(c, d):
            continue
        out.append({"id": d.id, "num": label(d), "form": d.form_name, "formId": d.form_id, "icon": d.icon, "who": d.who, "whoName": d.who_name or d.who,
                    "answers": json.loads(d.answers or "[]"), "needed": d.needed.isoformat() if d.needed else "", "project": d.project, "approve": d.approve,
                    "team": d.tname, "st": d.st, "mgrName": access.name_of(s, d.mgr, names) if d.mgr else "", "takerName": access.name_of(s, d.taker, names) if d.taker else "",
                    "reason": d.reason, "log": _history(d), "at": access.ms(d.at), "changed": access.ms(d.changed),
                    "mine": d.who == c.me, "canApprove": can_approve(c, d), "canWork": can_work(c, d) and d.st in ("todo", "doing"),
                    "myTeam": bool(d.team) and d.team in mine_teams, "ask": ({"op": d.ask["op"]} if (d.ask or {}).get("op") else d.ask) or None, "canTeam": can_work(c, d)} | _automation_view(c, d))
    res = {"forms": offered, "list": out}
    if c.is_admin:
        counts = dict(s.execute(select(Demand.form_id, func.count()).group_by(Demand.form_id)).all())
        res["admin"] = {"managers": _managers_exist(c),
                        "forms": [{"id": x.id, **_draft(x), "on": x.on, "published": x.live is not None, "changedSince": _changed_since(x),
                                   "offers": _offers(x), "n": counts.get(x.id, 0), "changed": access.ms(x.changed)} for x in forms]}
    return res
