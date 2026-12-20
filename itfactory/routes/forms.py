"""API forms: saved forms that call another system, always with the person's own directory account."""

import httpx
from fastapi import Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..answer import APIRouter
from .. import apiforms, directory, web
from ..core import Ctx, Stop, admin, client_ip, failed, signed_in, succeeded, wait_before
from ..tables import ApiCall, ApiEnvironment, ApiForm, ApiModel, Directory, new_id
from .sign_in import open_directory

router = APIRouter(prefix="/api")
LARGEST = 25_000_000


# ---------- API models (admins)

class ModelIn(BaseModel):
    """What the browser sends to POST /api/models."""
    id: str = Field("", max_length=32)  # empty: a new one
    name: str = Field("", max_length=60)
    ops: list[dict] = Field(min_length=1, max_length=3000)


@router.get("/models/{model_id}")
def model(model_id: str, c: Ctx = Depends(signed_in)):
    """Model: GET /api/models/{model_id}. Anyone signed in."""
    m = c.s.get(ApiModel, model_id)
    if m is None:
        raise Stop(404, "This API model does not exist.")
    return {"id": m.id, "name": m.name, "ver": m.ver, "ops": m.ops}


def _check_ops(ops: list[dict]) -> list[dict]:
    for o in ops:
        if not (isinstance(o.get("id"), str) and isinstance(o.get("title"), str) and isinstance(o.get("fields"), list)
                and isinstance(o.get("path"), str) and o["path"].startswith("/") and not o["path"].startswith("//") and ".." not in o["path"]):
            raise Stop(400, "This API model cannot be used.")
        if any(not isinstance(f, dict) or not isinstance(f.get("id"), str) or not isinstance(f.get("key"), str) for f in o["fields"]):
            raise Stop(400, "This API model cannot be used.")
    return ops


@router.post("/models")
def save_model(body: ModelIn, c: Ctx = Depends(admin)):
    """Save model: POST /api/models. Admins only.

    Activity: "API model added".
    """
    ops = _check_ops(body.ops)
    if body.id:
        m = c.s.get(ApiModel, body.id)
        if m is None:
            raise Stop(404, "This API model does not exist.")
        paths = {o["path"] for o in ops}
        m.ops = ops + [o for o in m.ops if o["path"] not in paths]
        m.ver += 1
    else:
        if not body.name.strip():
            raise Stop(400, "Enter a name.")
        m = ApiModel(id=new_id(), name=body.name.strip(), ops=ops)
        c.s.add(m)
    m.titles = {o["id"]: o["title"][:200] for o in m.ops}
    try:
        c.s.flush()
    except IntegrityError:
        raise Stop(409, "Another API model already has this name.") from None
    c.audit("API model added", m.name, f"{len(ops)} actions")
    return c.done(id=m.id)


@router.delete("/models/{model_id}")
def delete_model(model_id: str, c: Ctx = Depends(admin)):
    """Delete model: DELETE /api/models/{model_id}. Admins only.

    Activity: "API model deleted".
    """
    m = c.s.get(ApiModel, model_id)
    if m is None:
        raise Stop(404, "This API model does not exist.")
    c.audit("API model deleted", m.name)
    c.s.delete(m)
    return c.done()


class Link(BaseModel):
    """What the browser sends to POST /api/models/read-link."""
    url: str = Field(max_length=500)


@router.post("/models/read-link")
def read_link(body: Link, c: Ctx = Depends(admin)):
    """Fetch a model from its address. Only admins: the server itself makes this call."""
    web.check_target(body.url)
    try:
        with web.client(web.published_cas(c.s), timeout=60, proxies=True) as h, h.stream("GET", body.url) as r:
            if r.status_code != 200:
                raise Stop(400, f"That address answered {r.status_code}.")
            data = b""
            for part in r.iter_bytes():
                data += part
                if len(data) > LARGEST:
                    raise Stop(400, "This file is too large.")
    except httpx.HTTPError as e:
        raise Stop(400, "That address cannot be read. " + web.why(e)) from None
    return {"text": data.decode(errors="replace")}


# ---------- environments

class EnvIn(BaseModel):
    """What the browser sends to POST /api/envs."""
    model: str = Field(max_length=32)
    name: str = Field(min_length=1, max_length=60)
    url: str = Field(max_length=300)
    login: str = Field("full", pattern="^(full|short|pve)$")
    realm: str = Field("", max_length=60, pattern=r"^[A-Za-z0-9._-]*$")
    shared: bool = False


def _owned(c: Ctx, x):
    if x is None or not (x.shared or x.owner == c.me or c.is_admin):
        raise Stop(404, "This does not exist any more.")
    if x.owner != c.me and not c.is_admin:
        raise Stop(403, "Only its owner or an admin can change this.")
    return x


def _new_env(c: Ctx, body: EnvIn) -> ApiEnvironment:
    if c.s.get(ApiModel, body.model) is None:
        raise Stop(404, "This API model does not exist.")
    x = ApiEnvironment(id=new_id(), model=body.model, name=body.name.strip(), url=apiforms.check_url(body.url), login=body.login, realm=body.realm,
                       shared=body.shared and c.is_admin, owner=c.me)
    c.s.add(x)
    c.audit("API environment added", x.name, x.url)
    return x


@router.post("/envs")
def add_env(body: EnvIn, c: Ctx = Depends(signed_in)):
    """Add env: POST /api/envs. Anyone signed in."""
    x = _new_env(c, body)
    return c.done(id=x.id)


@router.post("/envs/{env_id}/share")
def share_env(env_id: str, c: Ctx = Depends(admin)):
    """Share env: POST /api/envs/{env_id}/share. Admins only.

    Activity: "API environment shared".
    """
    x = _owned(c, c.s.get(ApiEnvironment, env_id))
    x.shared = True
    c.audit("API environment shared", x.name)
    return c.done()


@router.delete("/envs/{env_id}")
def delete_env(env_id: str, c: Ctx = Depends(signed_in)):
    """Delete env: DELETE /api/envs/{env_id}. Anyone signed in.

    Activity: "API environment deleted".
    """
    x = _owned(c, c.s.get(ApiEnvironment, env_id))
    c.audit("API environment deleted", x.name)
    c.s.delete(x)
    return c.done()


# ---------- forms

class Field_(BaseModel):
    """Part of what the browser sends."""
    id: str = Field(max_length=400)
    label: str = Field(max_length=60)
    mode: str = Field(pattern="^(ask|fixed)$")
    value: str | bool | int | float | None = ""


class FormIn(BaseModel):
    """What the browser sends to POST /api/forms and PUT /api/forms/{form_id}."""
    name: str = Field(min_length=1, max_length=60)
    model: str = Field(max_length=32)
    op: str = Field(max_length=300)
    shared: bool = False
    fields: list[Field_] = Field(max_length=400)


def _op(c: Ctx, model_id: str, op_id: str) -> dict:
    m = c.s.get(ApiModel, model_id)
    op = next((o for o in m.ops if o["id"] == op_id), None) if m else None
    if op is None:
        raise Stop(404, "This action is no longer in the API model.")
    return op


def _fill(c: Ctx, f: ApiForm, body: FormIn) -> None:
    op = _op(c, body.model, body.op)
    specs = {x["id"]: x for x in op["fields"]}
    fields = [x.model_dump() for x in body.fields if x.id in specs]
    for x in fields:
        if x["mode"] == "fixed":
            if specs[x["id"]].get("secret"):
                raise Stop(400, "A password cannot be saved in a form. Let people type it.")
            wrong = apiforms.bad_value(specs[x["id"]], x["value"])
            if wrong:
                raise Stop(400, f"{x['label']}: {wrong}")
    f.name, f.model, f.op, f.fields = body.name.strip(), body.model, body.op, fields
    if c.is_admin:
        f.shared = body.shared


@router.post("/forms")
def create_form(body: FormIn, c: Ctx = Depends(signed_in)):
    """Create form: POST /api/forms. Anyone signed in.

    Activity: "API form created".
    """
    f = ApiForm(id=new_id(), owner=c.me, shared=False)
    _fill(c, f, body)
    c.s.add(f)
    c.audit("API form created", f.name)
    return c.done(id=f.id)


@router.put("/forms/{form_id}")
def change_form(form_id: str, body: FormIn, c: Ctx = Depends(signed_in)):
    """Change form: PUT /api/forms/{form_id}. Anyone signed in.

    Activity: "API form changed".
    """
    f = _owned(c, c.s.get(ApiForm, form_id))
    _fill(c, f, body)
    c.audit("API form changed", f.name)
    return c.done()


@router.delete("/forms/{form_id}")
def delete_form(form_id: str, c: Ctx = Depends(signed_in)):
    """Delete form: DELETE /api/forms/{form_id}. Anyone signed in.

    Activity: "API form deleted".
    """
    f = _owned(c, c.s.get(ApiForm, form_id))
    c.audit("API form deleted", f.name)
    c.s.delete(f)
    return c.done()


# ---------- calls

class CallIn(BaseModel):
    """What the browser sends to POST /api/calls."""
    form: str = Field(max_length=32)
    env: str = Field("", max_length=32)
    new: EnvIn | None = None  # a new environment, saved with this call
    values: dict[str, str | bool | int | float | None] = Field(default_factory=dict)
    account: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


@router.post("/calls")
def call(body: CallIn, request: Request, c: Ctx = Depends(signed_in)):
    """Call: POST /api/calls. Anyone signed in.

    Activity: "API call sent", "API call refused".
    """
    s = c.s
    f = s.get(ApiForm, body.form)
    if f is None or not (f.shared or f.owner == c.me or c.is_admin):
        raise Stop(404, "This form does not exist any more.")
    op = _op(c, f.model, f.op)
    if body.new:
        body.new.model = f.model
        env = _new_env(c, body.new)
    else:
        env = s.get(ApiEnvironment, body.env)
        if env is None or env.model != f.model or not (env.shared or env.owner == c.me or c.is_admin):
            raise Stop(404, "Choose an environment.")
    request_ = apiforms.build(f.fields, op, body.values, env.url)

    # Only accounts of a directory: never a local account, so that we always know who did what.
    login, _, domain = body.account.strip().lower().partition("@")
    d = next((x for x in s.scalars(select(Directory).where(Directory.on)) if x.type in (directory.AD, directory.LDAP) and x.name.lower() == domain), None)
    if d is None or not login:
        raise Stop(400, "Local accounts are refused. Use your directory account.")
    account, ip = f"{login}@{d.name.lower()}", client_ip(request)
    key = f"{d.id}|{login}"
    wait = wait_before(s, key, ip)
    if wait:
        raise Stop(429, f"Too many wrong passwords. Try again in {wait} minute{'s' if wait > 1 else ''}.")
    opened, env_name, url, how, realm, cas, form_name = open_directory(s, d), env.name, env.url, env.login, env.realm, web.published_cas(s), f.name
    s.commit()
    try:
        who = directory.sign_in(opened, login, body.password)
    except directory.DirectoryProblem:
        raise Stop(503, f"{d.name} cannot be reached, so your account cannot be checked. Nothing was sent.") from None
    except directory.MustChange:
        raise Stop(401, "Your directory password has expired. Change it first (My AD password, or at your next sign-in). Nothing was sent.") from None
    except directory.AccountRefused as e:
        raise Stop(401, f"{e} Nothing was sent.") from None
    if who is None:
        failed(s, key, ip)
        c.audit("API call refused", form_name, f"wrong password for {account}")
        s.commit()
        raise Stop(400, "Wrong user name or password. Nothing was sent.")
    succeeded(s, key)
    out = apiforms.send(request_, account, how, realm, body.password, cas)
    s.add(ApiCall(form=form_name, env=env_name, by=c.me, account=account, status=out["status"], result=out["result"], req=request_["text"], resp=out["answer"]))
    c.audit("API call sent", form_name, f"{env_name}, {url}, as {account}: {out['result']}")
    return c.done(ok=out["ok"], result=out["result"], answer=out["answer"])
