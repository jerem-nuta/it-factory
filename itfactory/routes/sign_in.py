"""Sign-in and sign-out."""

import datetime as dt
import hmac
import secrets
from urllib.parse import quote

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, Request, Response
from fastapi.responses import PlainTextResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete

from ..answer import APIRouter
from .. import config, crypto, db, directory, sso, state, totp, web
from ..core import (EMERGENCY, Ctx, Stop, check_caller, client_ip, count, failed, find_session, general, get_setting, in_maint_group, put_setting, record, role_for, rules,
                    signed_in, start_session, succeeded, wait_before)
from ..tables import Directory, PendingSignIn, PersonCode, SsoState, now
from . import adpasswords, look

router = APIRouter()
hasher = PasswordHasher()
WRONG = "Wrong user name or password."
NO_RIGHT = "Your account is not in a group that may use this application. Ask an admin."
WAYS = {directory.AD: "ad", directory.LDAP: "ldap", sso.SAML: "saml", sso.OIDC: "oidc"}
REFUSED = {"775": "Locked in the directory", "533": "Disabled in the directory", "701": "Account expired in the directory"}  # 2.2, for Activity
PENDING, PENDING_COOKIE, CODE_TRIES = dt.timedelta(minutes=5), "itfactory_pending", 5


def open_directory(s, d: Directory, password: str | None = None, conf: dict | None = None) -> directory.Directory:
    """A connection to a directory, with its stored bind password unless another one is given."""
    if password is None:
        password = crypto.box().unseal(d.secret, f"directory:{d.id}") if d.secret else ""
    return directory.Directory(d.id, d.name, d.type, conf or d.config, password, web.published_cas(s))


class Login(BaseModel):
    """Part of what the browser sends."""
    dir: str = Field(max_length=32)
    user: str = Field(min_length=1, max_length=320)
    password: str = Field(min_length=1, max_length=1024)
    accepted: bool = False  # a script, or a page of 2.5c still open: the notice of the sign-in page is accepted in the same call


@router.get("/api/public")
def public():
    """Public: GET /api/public."""
    with db.session() as s:
        return state.public(s)


@router.post("/api/login")
def login(body: Login, request: Request, response: Response):
    """Login: POST /api/login. {"role"} when it is done; else what is missing: {"notice"}, {"code"} or {"change"}."""
    check_caller(request)
    ip, user = client_ip(request), body.user.strip()
    with db.session() as s:
        d = None if body.dir == "local" else s.get(Directory, body.dir)
        if body.dir != "local" and (d is None or not d.on or d.type not in (directory.AD, directory.LDAP)):
            raise Stop(400, "Choose a directory.")
        where = d.name if d else "emergency account" if user.lower().removesuffix("@local") == "emergency" else "local account"
        bare = user.lower().rpartition("\\")[2].removesuffix("@" + (d.name.lower() if d else "local"))
        name = f"{body.dir}|{bare}"
        way, typed = (WAYS[d.type], f"{bare}@{d.name.lower()}") if d else ("emergency", EMERGENCY)
        wait = wait_before(s, name, ip)
        if wait:
            count(s, typed, way, "paused", ip)
            s.commit()
            raise Stop(429, f"Too many wrong passwords. Try again in {wait} minute{'s' if wait > 1 else ''}.")
        found = None
        if d is None and bare != "emergency":  # 2.3: a named local account
            from ..tables import LocalAccount
            a = s.get(LocalAccount, bare[:32])
            way, typed = "local", f"{bare[:32]}@local"
            try:
                ok = a is not None and a.on and hasher.verify(a.hash, body.password)
            except (VerificationError, InvalidHashError):
                ok = False
            if ok:
                found = {"id": typed, "name": f"{bare[:32]} (local account)", "groups": []}
        elif d is None:
            e = get_setting(s, "emergency", {"on": False, "hash": ""})
            try:
                ok = bool(e.get("hash")) and hasher.verify(e["hash"], body.password)
            except (VerificationError, InvalidHashError):
                ok = False
            if ok and e.get("on") and hmac.compare_digest(bare.encode(), b"emergency"):
                found = {"id": EMERGENCY, "name": "Emergency account", "groups": []}
        else:
            conf = open_directory(s, d)
            s.commit()  # no database connection stays taken while the directory answers
            try:
                found = directory.sign_in(conf, user, body.password)
            except directory.DirectoryProblem as e:
                record(s, user[:60], ip, "Directory not available", where, str(e))
                count(s, typed, way, "directory_down", ip)
                s.commit()
                raise Stop(503, f"{d.name} cannot be reached at the moment. Try again later, or ask an admin.") from None
            except directory.MustChange as e:
                # The password is right but AD wants a new one (expired: 532, must change at this logon: 773). Nothing is kept:
                # the page sends the current password again with the new one (POST /api/login/new-password).
                record(s, typed, ip, "Sign-in: new password needed", where, "expired" if e.code == "532" else "must change at next logon")
                s.commit()
                if not adpasswords.cfg(s).get("expired"):
                    raise Stop(401, "Your password has expired. Change it in Windows (Ctrl+Alt+Del, Change a password), then sign in again.") from None
                return {"change": "expired" if e.code == "532" else "must"}
            except directory.AccountRefused as e:
                failed(s, name, ip)
                record(s, typed, ip, "Sign-in refused", where, REFUSED.get(e.code, "Refused by the directory"))
                count(s, typed, way, "wrong_password", ip)
                s.commit()
                raise Stop(401, str(e)) from None
        if found is None:
            failed(s, name, ip)
            record(s, typed, ip, "Sign-in refused", where, "Wrong user name or password")
            count(s, typed, way, "wrong_password", ip)
            s.commit()
            raise Stop(401, WRONG)
        return _go_on(s, request, response, found, body.dir, d, name, ip, way, where, body.accepted)


def _wait(s, request: Request, response: Response, p: PendingSignIn) -> None:
    """The password was right and something is missing, the notice or the phone code: five minutes to give it, with this cookie only."""
    token = secrets.token_urlsafe(32)
    s.execute(delete(PendingSignIn).where(PendingSignIn.created < now() - PENDING))
    p.token = crypto.box().token_hash(token)
    s.add(p)
    s.commit()
    response.set_cookie(PENDING_COOKIE, token, max_age=int(PENDING.total_seconds()), httponly=True, samesite="strict", secure=request.url.scheme == "https", path="/api/login")


def _go_on(s, request: Request, response: Response, found: dict, dir_id: str, d, name: str, ip: str, way: str, where: str, accepted: bool) -> dict:
    """The end of a sign-in once the password is right: the right, the notice (once for each text), the phone code, then the session."""
    groups = [f"{dir_id}|{g}" for g in found["groups"]]
    role = role_for(s, found["id"], dir_id, groups)
    if role is None:
        succeeded(s, name)
        record(s, found["id"], ip, "Sign-in refused", where, "In no group that has a right here")
        count(s, found["id"], way, "no_right", ip)
        s.commit()
        raise Stop(403, NO_RIGHT)
    if d is not None and d.type == directory.AD and "ends" in found:
        adpasswords.remember_end(s, found["id"], found["ends"])  # 2.2: for the banner before the password ends
    from .. import red
    if red.closed_all(s) and not (red.in_group(s, dir_id, groups) or red.is_member(s, found["id"], dir_id, groups, True)):  # 2.6d
        succeeded(s, name)
        record(s, found["id"], ip, "Sign-in refused", where, "IT Factory is closed by the red team")
        s.commit()
        raise Stop(423, "IT Factory is closed by the red team.", red={"on": True, "at": red.state(s).get("at", "")})
    notice = look.to_accept(s, found["id"])
    if notice and not accepted:  # 2.5d: read and accepted on its own page, then POST /api/login/accept comes back here
        _wait(s, request, response, PendingSignIn(person=found["id"], name=found["name"][:200], attempt=name, dir_id=dir_id, groups=groups, way=way))
        return {"notice": notice}
    if notice:
        look.accept(s, found["id"])
        record(s, found["id"], ip, "Notice accepted", where, "the notice of the sign-in page, as it is today")
    need = code_needed(s, found["id"], role, way, in_maint_group(s, dir_id, groups) or red.in_group(s, dir_id, groups))  # 2.6d: the red team too
    if need:
        # The password was right; the name stays counted until the code is right too.
        p = PendingSignIn(person=found["id"], name=found["name"][:200], attempt=name, dir_id=dir_id, groups=groups, way=way)
        out = {"code": need}
        if need == "setup":
            secret = totp.new_secret()
            p.secret = crypto.box().seal(secret, "pending_sign_in.secret")
            out |= {"key": secret, "uri": totp.uri(secret, found["id"], general(s)["name"])}
        _wait(s, request, response, p)
        return out
    succeeded(s, name)
    start_session(s, response, request, found["id"], found["name"], dir_id, groups)
    record(s, found["id"], ip, "Emergency sign-in" if found["id"] == EMERGENCY else "Signed in", where, role)
    count(s, found["id"], way, "ok", ip)
    s.commit()
    return {"role": role}


def _pending(s, request: Request) -> PendingSignIn:
    """The sign-in this browser began: its password was right, less than five minutes ago."""
    token = request.cookies.get(PENDING_COOKIE, "")
    p = s.get(PendingSignIn, crypto.box().token_hash(token)) if token else None
    if p is None or now() - p.created > PENDING:
        raise Stop(401, "This sign-in took too long. Enter your password again.", again=True)
    return p


@router.post("/api/login/accept")
def login_accept(request: Request, response: Response):
    """The notice is accepted: POST /api/login/accept, after the right password. Kept with the person: not asked again until its text changes.

    Activity: "Notice accepted". The answer is the one of POST /api/login: signed in, or the phone code is still asked.
    """
    check_caller(request)
    ip = client_ip(request)
    with db.session() as s:
        p = _pending(s, request)
        d = s.get(Directory, p.dir_id)
        where = d.name if d else "emergency account" if p.person == EMERGENCY else "local account"
        found = {"id": p.person, "name": p.name, "groups": [g.partition("|")[2] for g in p.groups]}
        s.delete(p)
        response.delete_cookie(PENDING_COOKIE, path="/api/login")
        return _go_on(s, request, response, found, p.dir_id, d, p.attempt, ip, p.way, where, True)


class NewPasswordIn(Login):
    """What the browser sends to POST /api/login/new-password: the sign-in again, with the new password."""
    new: str = Field(min_length=1, max_length=256)


@router.post("/api/login/new-password")
def login_new_password(body: NewPasswordIn, request: Request, response: Response):
    """Login new password: POST /api/login/new-password. Before sign-in.

    2.2: AD said the password is right but has expired, or must be changed at this logon. The page sends the current
    password again with the new one: nothing was kept between the two calls. IT Factory checks that AD still says so
    (532 or 773, given only when the password is right), sends a change, then signs the person in with the new password.
    Activity: "AD password changed at sign-in", then the usual sign-in lines.
    """
    check_caller(request)
    ip, user = client_ip(request), body.user.strip()
    with db.session() as s:
        if not adpasswords.cfg(s).get("expired"):
            raise Stop(404, "Changing an expired password here is not turned on. Change it in Windows, then sign in again.")
        d = s.get(Directory, body.dir)
        if d is None or not d.on or d.type != directory.AD:
            raise Stop(400, "Choose a directory.")
        where = d.name
        bare = user.lower().rpartition("\\")[2].removesuffix("@" + d.name.lower())
        name, way, typed = f"{body.dir}|{bare}", WAYS[d.type], f"{bare}@{d.name.lower()}"
        wait = wait_before(s, name, ip)
        if wait:
            count(s, typed, way, "paused", ip)
            s.commit()
            raise Stop(429, f"Too many wrong passwords. Try again in {wait} minute{'s' if wait > 1 else ''}.")
        conf = open_directory(s, d)
        s.commit()
        dn = ""
        try:
            found = directory.sign_in(conf, user, body.password)
        except directory.MustChange as e:
            found, dn = None, getattr(e, "dn", "")
        except directory.AccountRefused as e:
            raise Stop(401, str(e)) from None
        except directory.DirectoryProblem:
            raise Stop(503, f"{d.name} cannot be reached at the moment. Try again later, or ask an admin.") from None
        if found is None:
            if not dn:  # the current password is not right any more
                failed(s, name, ip)
                record(s, typed, ip, "Sign-in refused", where, "Wrong user name or password")
                count(s, typed, way, "wrong_password", ip)
                s.commit()
                raise Stop(401, WRONG)
            try:
                adpasswords.change_now(conf, dn, body.password, body.new)
            except adpasswords.adpw.Refused as e:
                record(s, typed, ip, "AD password not changed", where, "refused by AD")
                s.commit()
                raise Stop(400, str(e)) from None
            except directory.DirectoryProblem:
                raise Stop(503, f"{d.name} cannot be reached at the moment. Nothing was changed.") from None
            record(s, typed, ip, "AD password changed at sign-in", where, "")
            s.commit()
            try:
                found = directory.sign_in(conf, user, body.new)
            except (directory.MustChange, directory.AccountRefused, directory.DirectoryProblem):
                found = None
            if found is None:  # AD may need a moment on another domain controller
                raise Stop(409, "Your password is changed. Sign in again with the new one.")
        return _go_on(s, request, response, found, body.dir, d, name, ip, way, where, body.accepted)


def code_needed(s, person: str, role: str, way: str, person_in_maint: bool = False) -> str:
    """"ask" for the phone code, "setup" to make one now, or "" for none.

    Never for the emergency account (it must work when all else fails), nor after Authentik or another provider: it asks its own.
    """
    mine = s.get(PersonCode, person)
    if way == "local" or (way in ("ad", "ldap") and person_in_maint):  # 2.3: maintenance admins always give a phone code
        return "ask" if mine is not None and mine.on else "setup"
    rule = rules(s)["mfa"]
    if way not in ("ad", "ldap") or rule == "no":
        return ""
    if mine is not None and mine.on:
        return "ask"
    return "setup" if rule == "all" or (rule == "admin" and role == "Admin") else ""


class CodeIn(BaseModel):
    """What the browser sends to POST /api/login/code."""
    code: str = Field(min_length=1, max_length=20)
    recovery: bool = False


@router.post("/api/login/code")
def login_code(body: CodeIn, request: Request, response: Response):
    """Second step: the phone code, or a recovery code.

    When the code was set up during this sign-in, the answer holds the recovery codes, shown once.
    """
    check_caller(request)
    ip, box = client_ip(request), crypto.box()
    with db.session() as s:
        p = _pending(s, request)
        if not config.READONLY and look.to_accept(s, p.person):  # the page asks the notice first; a read-only server keeps nothing, and asked it just before
            raise Stop(401, "Accept the notice first. Enter your password again.", again=True)
        d = s.get(Directory, p.dir_id)
        where = d.name if d else p.dir_id
        wait = wait_before(s, p.attempt, ip)
        if wait:
            s.delete(p)
            count(s, p.person, p.way, "paused", ip)
            s.commit()
            raise Stop(429, f"Too many wrong codes. Try again in {wait} minute{'s' if wait > 1 else ''}.", again=True)
        role = role_for(s, p.person, p.dir_id, p.groups)
        if role is None:
            s.delete(p)
            s.commit()
            raise Stop(403, NO_RIGHT, again=True)
        mine, codes, how = s.get(PersonCode, p.person), [], "phone code"
        if p.secret:  # set up now
            if config.READONLY:  # 2.4b: a read-only server writes nothing into the copy of the database
                raise Stop(409, f"Set up your phone code on the primary first ({config.PRIMARY_URL or 'the usual address of IT Factory'}), then sign in here again.")
            secret = box.unseal(p.secret, "pending_sign_in.secret")
            step = totp.check(secret, body.code)
            if step is not None:
                codes = totp.recovery_codes()
                if mine is None:
                    mine = PersonCode(person=p.person)
                    s.add(mine)
                mine.secret, mine.next, mine.on, mine.last_step, mine.changed = box.seal(secret, f"person_code:{p.person}"), None, True, step, now()
                mine.recovery = [box.token_hash(totp.clean(c)) for c in codes]
                record(s, p.person, ip, "Phone code turned on", where, "At sign-in")
        elif mine is None or not mine.on:
            s.delete(p)
            s.commit()
            raise Stop(401, "Enter your password again.", again=True)
        elif body.recovery:
            hashed = box.token_hash(totp.clean(body.code))
            step = 0 if hashed in mine.recovery else None
            if step is not None:
                mine.recovery = [x for x in mine.recovery if x != hashed]
                how = f"recovery code, {len(mine.recovery)} left"
        else:
            secret = box.unseal(mine.secret, f"person_code:{p.person}")
            step = totp.check(secret, body.code, mine.last_step)
            if step is not None:
                mine.last_step = step
        off = None if step is not None or body.recovery else totp.apart(secret, body.code)  # 2.5g: the clocks, said, never a way in
        if step is None:
            p.tries += 1
            failed(s, p.attempt, ip)
            why = "Wrong recovery code" if body.recovery else "Wrong phone code" + (f" (the phone is {off:+d} s from the server)" if off else "")
            record(s, p.person, ip, "Sign-in refused", where, why)
            count(s, p.person, p.way, "wrong_code", ip)
            last = p.tries >= CODE_TRIES
            if last:
                s.delete(p)
            s.commit()
            said = totp.apart_words(off) if off else "Wrong code. Check the time on your phone, and try the next code."
            raise Stop(401, "Too many wrong codes. Enter your password again." if last else said, again=last)
        succeeded(s, p.attempt)
        s.delete(p)
        start_session(s, response, request, p.person, p.name, p.dir_id, p.groups, code=True)
        record(s, p.person, ip, "Signed in", where, f"{role}, {how}")
        count(s, p.person, p.way, "ok", ip)
        s.commit()
    response.delete_cookie(PENDING_COOKIE, path="/api/login")
    return {"role": role, "codes": codes}


@router.post("/api/logout")
def logout(request: Request, response: Response):
    """Logout: POST /api/logout."""
    check_caller(request)
    with db.session() as s:
        row = find_session(s, request)
        if row:
            record(s, row.person, client_ip(request), "Signed out")
            s.delete(row)
            s.commit()
    response.delete_cookie(config.COOKIE, path="/")
    return {}


@router.get("/api/state")
def everything(c: Ctx = Depends(signed_in)):
    """Everything: GET /api/state. Anyone signed in."""
    return state.build(c)


# ---------- Authentik and other providers

def origin_of(request: Request) -> str:
    """The address the browser used, to build the return address of single sign-on."""
    return f"{request.url.scheme}://{request.headers.get('host', config.HOST)}"


def _provider(s, dir_id: str) -> Directory:
    d = s.get(Directory, dir_id)
    if d is None or not d.on or d.type not in (sso.SAML, sso.OIDC):
        raise Stop(404, "This way to sign in does not exist.")
    return d


def _back(request: Request, message: str) -> RedirectResponse:
    """Back to the sign-in page with a message. It travels in a cookie: in the address, anyone could write a false one."""
    out = RedirectResponse("/#Login", status_code=303)
    out.set_cookie("itfactory_message", quote(message), max_age=60, samesite="lax", secure=request.url.scheme == "https", path="/")
    return out


@router.get("/sso/{dir_id}/start")
def sso_start(dir_id: str, request: Request, accepted: str = ""):
    """Sso start: GET /sso/{dir_id}/start. accepted: sent by a page of 2.5c still open; since 2.5d the notice comes after the provider."""
    with db.session() as s:
        d = _provider(s, dir_id)
        state_id = secrets.token_urlsafe(24)
        try:
            if d.type == sso.SAML:
                url, data = sso.saml_start(d.id, d.config["idp"], origin_of(request), state_id)
            else:
                url, data = sso.oidc_start(d.id, d.config, origin_of(request), state_id, web.published_cas(s))
        except (sso.SsoProblem, KeyError) as e:
            return _back(request, str(e) if isinstance(e, sso.SsoProblem) else "An admin must finish the settings of this directory first.")
        s.execute(delete(SsoState).where(SsoState.at < now() - dt.timedelta(minutes=10)))
        s.add(SsoState(id=state_id, dir_id=d.id, data=data))
        s.commit()
    out = RedirectResponse(url, status_code=303)
    https = request.url.scheme == "https"
    # SAML answers with a form sent from the provider's site, so this one cookie must cross sites.
    out.set_cookie("itfactory_sso", state_id, max_age=600, httponly=True, secure=https, samesite="none" if https and d.type == sso.SAML else "lax", path="/sso")
    return out


def _finish(request: Request, dir_id: str, state_id: str, check) -> RedirectResponse:
    ip = client_ip(request)
    with db.session() as s:
        d = _provider(s, dir_id)
        row = s.get(SsoState, state_id or "")
        cookie = request.cookies.get("itfactory_sso", "")
        if row is None or row.dir_id != dir_id or not secrets.compare_digest(cookie.encode(), state_id.encode()):
            return _back(request, "This sign-in took too long or was started somewhere else. Try again.")
        data = row.data
        s.delete(row)  # each answer works only once
        s.commit()
        try:
            found = check(s, d, data)
        except sso.SsoProblem as e:
            record(s, "", ip, "Sign-in refused", d.name, str(e))
            count(s, f"?@{d.name.lower()}", WAYS[d.type], "wrong_password", ip)
            s.commit()
            return _back(request, str(e))
        login = found["login"].strip().lower()
        if not login or any(x in login for x in "|\r\n") or len(login) > 200:
            return _back(request, "The provider did not send a usable user name.")
        login = login.removesuffix("@" + d.name.lower())
        person = f"{login}@{d.name.lower()}"
        names = sorted({g for g in found["groups"] if g and len(g) < 256})
        seen = sorted(set(d.config.get("seen", [])) | set(names))[:300]
        if seen != d.config.get("seen", []):  # an admin can then pick these groups in Groups and rights
            d.config = {**d.config, "seen": seen}
        groups = [f"{dir_id}|{g}" for g in names]
        role = role_for(s, person, dir_id, groups)
        if role is None:
            record(s, person, ip, "Sign-in refused", d.name, "In no group that has a right here. Groups sent: " + ", ".join(names))
            count(s, person, WAYS[d.type], "no_right", ip)
            s.commit()
            return _back(request, NO_RIGHT)
        if look.to_accept(s, person):  # 2.5d: once, before anything opens: the page Notice, then POST /api/login/accept
            out = RedirectResponse("/#Notice", status_code=303)
            _wait(s, request, out, PendingSignIn(person=person, name=found["name"][:200], attempt=f"{dir_id}|{login}", dir_id=dir_id, groups=groups, way=WAYS[d.type]))
            out.delete_cookie("itfactory_sso", path="/sso")
            return out
        out = RedirectResponse("/#Main", status_code=303)
        start_session(s, out, request, person, found["name"], dir_id, groups)
        record(s, person, ip, "Signed in", d.name, role)
        count(s, person, WAYS[d.type], "ok", ip)
        s.commit()
    out.delete_cookie("itfactory_sso", path="/sso")
    return out


@router.post("/sso/{dir_id}/acs")
async def saml_answer(dir_id: str, request: Request):
    """Saml answer: POST /sso/{dir_id}/acs."""
    from starlette.concurrency import run_in_threadpool
    form = await request.form()
    post = {k: str(v) for k, v in form.items() if k in ("SAMLResponse", "RelayState")}
    origin = origin_of(request)
    return await run_in_threadpool(_finish, request, dir_id, post.get("RelayState", ""),
                                   lambda s, d, data: sso.saml_finish(d.id, d.config["idp"], origin, post, data, d.config))


@router.get("/sso/{dir_id}/callback")
def oidc_answer(dir_id: str, request: Request, code: str = "", state: str = "", error: str = ""):
    """Oidc answer: GET /sso/{dir_id}/callback."""
    def check(s, d, data):
        if error or not code:
            raise sso.SsoProblem("The provider refused the sign-in.")
        secret = crypto.box().unseal(d.secret, f"directory:{d.id}") if d.secret else ""
        return sso.oidc_finish(d.id, d.config, secret, origin_of(request), code, data, web.published_cas(s))
    return _finish(request, dir_id, state, check)


@router.get("/sso/{dir_id}/metadata")
def saml_metadata(dir_id: str, request: Request):
    """Saml metadata: GET /sso/{dir_id}/metadata."""
    with db.session() as s:
        d = _provider(s, dir_id)
        if d.type != sso.SAML:
            raise Stop(404, "Nothing here.")
        return PlainTextResponse(sso.saml_metadata(d.id, d.config["idp"], origin_of(request)), media_type="application/xml")


# ---------- emergency account

class NewPassword(BaseModel):
    """Part of what the browser sends."""
    password: str = Field(min_length=16, max_length=200)
    on: bool = True


def set_emergency(s, password: str, on: bool = True) -> None:
    """Turn the emergency account on with this password (only its Argon2 hash is kept), or off."""
    put_setting(s, "emergency", {"on": on, "hash": hasher.hash(password), "changed": state.day(now())})


@router.put("/api/emergency")
def change_emergency(body: NewPassword, c: Ctx = Depends(signed_in)):
    """Change emergency: PUT /api/emergency. Anyone signed in.

    Activity: "Emergency password changed".
    """
    if not c.is_admin:
        raise Stop(403, "Only an admin can do this.")
    set_emergency(c.s, body.password)
    c.audit("Emergency password changed")
    return c.done()
