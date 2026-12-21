"""Who is asking, what they may do, and the record of everything they did."""

import contextlib
import datetime as dt
import math
import secrets
import threading
from urllib.parse import urlsplit

from fastapi import Depends, Request, Response
from sqlalchemy import delete, event, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session as DbSession

from . import config, crypto, db
from .tables import Audit, Directory, GroupRight, LoginAttempt, Person, Session, Setting, SignInCount, now

EMERGENCY = "emergency@local"
MAX_FAILURES, WINDOW = 5, dt.timedelta(minutes=15)  # this many wrong passwords or codes for one name within WINDOW: a pause
LONGEST_PAUSE = dt.timedelta(minutes=60)
MAX_FAILURES_IP = 40
MAINT_TEXT = "We are doing some maintenance. Please come back later."
# 2.3c: all that someone with only the Business right may reach: the Business view, the state of the page, their own settings
BUSINESS_PATHS = ("/api/business", "/api/state", "/api/logout", "/api/me/prefs", "/api/me/ad-password", "/api/code", "/api/tasks")  # 2.3c: the Business view, and the own links


class Stop(Exception):
    """Ends a request with a message for the person."""

    def __init__(self, status: int, message: str, **more):
        self.status, self.message, self.more = status, message, more


class _Moving:
    """True while the content is being copied to another database: nobody may change anything."""
    on = False
    lock = threading.Lock()


moving = _Moving()


# ---------- settings kept in the database

@contextlib.contextmanager
def settings_at_once(s: DbSession):
    """2.6a: for a short while, the settings are read in one question to PostgreSQL, where the state of a page asked 29.

    Those of a component ("vms:...", "pcnets:...") are not: some are large, and few are read. Short: another request may change one.
    """
    if "settings" in s.info:
        yield
        return
    rows = {x.key: x for x in s.scalars(select(Setting).where(Setting.key.not_like("%:%")))}  # held: the session then finds them by itself
    s.info["settings"] = rows
    try:
        yield
    finally:
        s.info.pop("settings", None)


def preload(s: DbSession, keys: tuple[str, ...]) -> None:
    """2.6d: these settings in one question, for each request; those not saved are known to be missing until put_setting."""
    found = {x.key for x in s.scalars(select(Setting).where(Setting.key.in_(keys)))}  # held: the session then finds them by itself
    s.info.setdefault("missing", set()).update(set(keys) - found)


def get_setting(s: DbSession, key: str, default: dict | None = None) -> dict:
    known = s.info.get("settings")
    if (known is not None and key not in known and ":" not in key) or key in s.info.get("missing", ()):
        return dict(default or {})
    row = s.get(Setting, key)
    return {**(default or {}), **(row.value if row else {})}


def put_setting(s: DbSession, key: str, value: dict, secret: str | None = None) -> None:
    s.info.get("missing", set()).discard(key)
    row = s.get(Setting, key)
    if row is None:
        row = Setting(key=key, value={})
        s.add(row)
        if "settings" in s.info:
            s.info["settings"][key] = row
    row.value = value
    if secret is not None:
        row.secret = crypto.box().seal(secret, f"setting:{key}")


def secret_setting(s: DbSession, key: str) -> str:
    row = s.get(Setting, key)
    return crypto.box().unseal(row.secret, f"setting:{key}") if row and row.secret else ""


def general(s: DbSession) -> dict:
    return get_setting(s, "general", {"name": config.DEFAULT_NAME, "mode": "https", "http": config.HTTP_PORT, "https": config.HTTPS_PORT, "cert": "self"})


MFA_RULES = {"no": "Nobody", "choose": "Each person chooses", "admin": "Admins", "all": "Everyone"}


def rules(s: DbSession) -> dict:
    """Administration, General settings, Sign-in: who needs a phone code, idle minutes before signing out, minutes to wait after wrong passwords."""
    return get_setting(s, "signin", {"mfa": "no", "idle": config.SESSION_IDLE_MINUTES, "pause": config.PAUSE_MINUTES})


def maintenance(s: DbSession) -> dict:
    m = get_setting(s, "maint", {"on": False, "mode": "closed", "msg": MAINT_TEXT, "until": "", "since": ""})
    if moving.on:
        m |= {"on": True, "mode": "ro", "msg": "IT Factory is moving to another database. You can look, but not change anything."}
    return m


# ---------- who is asking

def client_ip(request: Request) -> str:
    return (request.client.host if request.client else "")[:64]


class Ctx:
    """One request from someone who signed in."""

    def __init__(self, s: DbSession, request: Request, row: Session, role: str):
        self.s, self.request, self.row, self.role = s, request, row, role
        self.me, self.name, self.groups = row.person, row.name or row.person, list(row.groups or [])

    @property
    def is_admin(self) -> bool:
        return self.role == "Admin"

    @property
    def is_maint(self) -> bool:
        """2.3: a maintenance admin: the emergency account, a named local account, or a member of the maintenance group signed in with a phone code."""
        if not hasattr(self, "_maint"):
            p = self.row.person
            self._maint = p == EMERGENCY or is_local(p) or (bool(self.row.code) and in_maint_group(self.s, self.row.dir_id, self.groups))
        return self._maint

    @property
    def is_business(self) -> bool:
        """2.3c: in a directory group with the Business right: the Business view (applications and projects, read-only; a new use case).

        Alone, it lets its members sign in to that view only (role Business); on top of Admin or User, it adds the view.
        """
        if not hasattr(self, "_business"):
            names = [g.partition("|")[2].lower() for g in self.groups if g.startswith(self.row.dir_id + "|")]
            self._business = self.role == "Business" or (bool(names) and bool(self.s.scalar(select(func.count()).select_from(GroupRight).where(
                GroupRight.dir_id == self.row.dir_id, GroupRight.right == "Business", func.lower(GroupRight.name).in_(names)))))
        return self._business

    @property
    def is_security(self) -> bool:
        """2.4a: in a directory group with the Security right: every rule in Security, without being admin (decision 10, agreed 17 December).

        It comes on top of User; a group with only this right gives the User right to sign in. 2.6d: also a group that manages the menu
        Security (Administration, People, Menus and groups).
        """
        from . import menus
        return self.security_right or menus.manages(self, "security")

    @property
    def security_right(self) -> bool:
        """2.4a: the Security right of a directory group."""
        if not hasattr(self, "_security"):
            names = [g.partition("|")[2].lower() for g in self.groups if g.startswith(self.row.dir_id + "|")]
            self._security = bool(names) and bool(self.s.scalar(select(func.count()).select_from(GroupRight).where(
                GroupRight.dir_id == self.row.dir_id, GroupRight.right == "Security", func.lower(GroupRight.name).in_(names))))
        return self._security

    @property
    def is_manager(self) -> bool:
        """In a directory group that has the Manager right: marks projects critical and changes their due date.

        It comes on top of Admin or User; a group with only this right gives the User right to sign in.
        """
        if not hasattr(self, "_manager"):
            names = [g.partition("|")[2].lower() for g in self.groups if g.startswith(self.row.dir_id + "|")]
            self._manager = bool(names) and bool(self.s.scalar(select(func.count()).select_from(GroupRight).where(
                GroupRight.dir_id == self.row.dir_id, GroupRight.right == "Manager", func.lower(GroupRight.name).in_(names))))
        return self._manager

    def audit(self, action: str, target: str = "", detail: str = "") -> None:
        record(self.s, self.me, client_ip(self.request), action, target, detail)

    def done(self, **more) -> dict:
        """Save the changes, and give the browser its fresh view of everything."""
        from . import state
        self.s.commit()
        return {"state": state.build(self), **more}


def record(s: DbSession, who: str, ip: str, action: str, target: str = "", detail: str = "") -> None:
    who, target, detail = who[:320], target[:400], detail[:4000]
    s.add(Audit(who=who, ip=ip, action=action, target=target, detail=detail, words=crypto.box().words(who, action, target, detail, ip)))
    s.info.setdefault("syslog", []).append((now(), who, ip, action, target, detail))  # sent once saved: see _sent below


@event.listens_for(DbSession, "after_commit")
def _sent(s: DbSession) -> None:
    lines = s.info.pop("syslog", None)
    if lines:
        from . import syslog
        syslog.sender.add(lines)


@event.listens_for(DbSession, "after_rollback")
def _not_sent(s: DbSession) -> None:
    s.info.pop("syslog", None)


def count(s: DbSession, person: str, way: str, result: str, ip: str) -> None:
    """One more sign-in in the numbers of Logs and monitoring and Prometheus."""
    q = insert(SignInCount).values(person=person[:320], way=way, result=result, n=1, last=now(), ip=ip)
    s.execute(q.on_conflict_do_update(index_elements=["person", "way", "result"], set_={"n": SignInCount.n + 1, "last": q.excluded.last, "ip": q.excluded.ip}))


def maint_group(s: DbSession) -> dict:
    """2.3: the directory group whose members are maintenance admins: {"dir", "name"}, or {} before one is chosen."""
    g = get_setting(s, "maintgroup")
    return g if g.get("dir") and g.get("name") else {}


def in_maint_group(s: DbSession, dir_id: str, groups: list[str]) -> bool:
    g = maint_group(s)
    return bool(g) and g["dir"] == dir_id and g["name"].lower() in {x.partition("|")[2].lower() for x in groups if x.startswith(dir_id + "|")}


def is_local(person: str) -> bool:
    """A named local account (jeremie@local), not the emergency account."""
    return person.endswith("@local") and person != EMERGENCY


def role_for(s: DbSession, person: str, dir_id: str, groups: list[str]) -> str | None:
    """Admin, User, or None when this person may no longer come in. Looked up again at every request."""
    if person == EMERGENCY:
        return "Admin" if get_setting(s, "emergency", {"on": False}).get("on") else None
    if is_local(person):  # 2.3: a named local account works as the emergency account does, with a name and a phone code
        from .tables import LocalAccount
        a = s.get(LocalAccount, person.removesuffix("@local"))
        return "Admin" if a is not None and a.on else None
    directory = s.get(Directory, dir_id)
    if directory is None or not directory.on:
        return None
    names = [g.partition("|")[2] for g in groups if g.startswith(dir_id + "|")]
    rights = set(s.scalars(select(GroupRight.right).where(GroupRight.dir_id == dir_id, func.lower(GroupRight.name).in_([n.lower() for n in names]))))
    if not rights:
        from .access import teams_of
        if teams_of(s, [g for g in groups if g.startswith(dir_id + "|")]):
            rights = {"User"}  # being in a team also gives the User right
    if not rights and in_maint_group(s, dir_id, groups):
        rights = {"User"}  # 2.3: the maintenance group alone lets its members sign in
    if rights == {"Business"}:
        return "Business"  # 2.3c: the Business view, and nothing else
    return "Admin" if "Admin" in rights else "User" if rights else None


def start_session(s: DbSession, response: Response, request: Request, person: str, name: str, dir_id: str, groups: list[str], code: bool = False) -> None:
    token = secrets.token_urlsafe(32)
    s.execute(delete(Session).where(Session.created < now() - dt.timedelta(hours=config.SESSION_MAX_HOURS)))
    s.add(Session(token=crypto.box().token_hash(token), person=person, name=name[:200], dir_id=dir_id, groups=groups, code=code))
    if person != EMERGENCY:
        p = s.get(Person, person)
        if p is None:
            p = Person(id=person)
            s.add(p)
        p.name, p.dir_id, p.last_seen, p.role = name[:200], dir_id, now(), role_for(s, person, dir_id, groups) or ""
    response.set_cookie(config.COOKIE, token, httponly=True, samesite="lax", secure=request.url.scheme == "https", path="/")


def find_session(s: DbSession, request: Request) -> Session | None:
    token = request.cookies.get(config.COOKIE)
    if not token:
        return None
    row = s.get(Session, crypto.box().token_hash(token))
    if row is None:
        return None
    if now() - row.used > dt.timedelta(minutes=int(rules(s)["idle"])) or now() - row.created > dt.timedelta(hours=config.SESSION_MAX_HOURS):
        s.delete(row)
        s.commit()
        return None
    return row


def check_caller(request: Request) -> None:
    """Changes are only accepted from IT Factory's own pages: another site cannot add this header or fake the origin."""
    if request.method in ("GET", "HEAD"):
        return
    origin = request.headers.get("origin")
    if request.headers.get("x-it-factory") != "1" or (origin and urlsplit(origin).netloc != request.headers.get("host")):
        raise Stop(403, "This request did not come from IT Factory.")


# Asking to see something is sent as a change so that it never stays in a browser's history or a proxy's cache.
READING = ("/reveal", "/key", "/csr", "/logout", "/read-link")
READONLY_CHANGES: tuple[str, ...] = ()  # 2.4b: changes a read-only server would take besides reading and signing out: none in 2.4b


def signed_in(request: Request):
    check_caller(request)
    with db.session() as s:
        with settings_at_once(s):
            row = find_session(s, request)
            role = role_for(s, row.person, row.dir_id, row.groups) if row else None
            m = maintenance(s)
        if row is None or role is None:
            raise Stop(401, "Sign in first.")
        changing = request.method not in ("GET", "HEAD") and not request.url.path.endswith(READING)
        crypto.WHO.set(row.person)  # 2.4b: the keeper of a read-only server opens a vault value for a named person
        if config.READONLY and changing and request.url.path not in READONLY_CHANGES:
            raise Stop(423, f"This is a read-only server: changes are made on the primary, {config.PRIMARY_URL or 'the usual address of IT Factory'}.", readonly=True)
        if moving.on and changing:
            raise Stop(423, "IT Factory is moving to another database. Try again in a moment.")
        if m["on"] and role != "Admin":
            if m["mode"] == "closed":
                raise Stop(503, m["msg"], closed={"msg": m["msg"], "until": m["until"]})
            if changing:
                raise Stop(423, "Read only during maintenance")
        if role == "Business" and not request.url.path.startswith(BUSINESS_PATHS):
            raise Stop(403, "This page is not part of the Business view.")
        # 2.3: the Running tasks panel reads by itself; that is not someone working, so it does not keep the session open
        background = request.headers.get("X-It-Factory-Background") == "1" and request.method == "GET"
        c = Ctx(s, request, row, role)
        from . import menus, red
        preload(s, (red.KEY, red.TEAM, menus.KEY))  # one question for the three, at each request
        red.check(c)  # 2.6d: closed by the red team
        shut = menus.hidden_call(c)  # 2.6d: the calls of a menu this person does not see
        if shut:
            closed = red.closed_menu(s) == shut
            raise Stop(423 if closed else 403, f"{menus.MENUS[shut].label} is closed by the red team." if closed else f"{menus.MENUS[shut].label} is not shown to you.", menu=shut)
        if now() - row.used > dt.timedelta(minutes=1) and not moving.on and not background:
            row.used = now()
            s.commit()
            red.seen(c)
        yield c


def admin(c: Ctx = Depends(signed_in)) -> Ctx:
    """An admin; 2.6d: or someone whose group manages the menu of this call (Administration, People, Menus and groups)."""
    if not c.is_admin:
        from . import menus
        if not menus.managed_call(c, c.request.url.path):
            raise Stop(403, "Only an admin can do this.")
    return c


def maint(c: Ctx = Depends(signed_in)) -> Ctx:
    """2.3: the pages of the Maintenance view. Checked on every address, not only in the menu; a refusal is written in Activity."""
    if not c.is_maint:
        c.audit("Maintenance page refused", f"{c.request.method} {c.request.url.path}"[:200], "not a maintenance admin" if c.is_admin else "not an admin")
        c.s.commit()
        raise Stop(403, "This page is for maintenance admins.", maint=False)
    return c


# ---------- wrong passwords and wrong codes

def _until(times: list[dt.datetime], most: int, pause: dt.timedelta) -> dt.datetime | None:
    """End of the pause that started with the last time "most" failures fell within WINDOW."""
    end = None
    for i in range(most - 1, len(times)):
        if times[i] - times[i - most + 1] <= WINDOW:
            end = times[i] + pause
    return end


def wait_before(s: DbSession, name: str, ip: str) -> int:
    """Minutes to wait before another try, or 0. Keeps people's accounts from being locked in the directory.

    The pause lasts the whole time set in Sign-in (30 minutes by default) after the failure that started it.
    """
    pause = dt.timedelta(minutes=int(rules(s)["pause"]))
    since = now() - WINDOW - pause
    for key, most in ((f"name:{name}", MAX_FAILURES), (f"ip:{ip}", MAX_FAILURES_IP)):
        times = s.scalars(select(LoginAttempt.at).where(LoginAttempt.key == key, LoginAttempt.at > since).order_by(LoginAttempt.at)).all()
        end = _until(list(times), most, pause)
        if end and end > now():
            return max(1, math.ceil((end - now()).total_seconds() / 60))
    return 0


def paused_names(s: DbSession) -> list[tuple[str, int]]:
    """Names waiting now, with the minutes left: for Logs and monitoring."""
    pause = dt.timedelta(minutes=int(rules(s)["pause"]))
    seen: dict[str, list] = {}
    for key, at in s.execute(select(LoginAttempt.key, LoginAttempt.at).where(LoginAttempt.at > now() - WINDOW - pause).order_by(LoginAttempt.at)):
        if key.startswith("name:"):
            seen.setdefault(key[5:], []).append(at)
    out = []
    for name, times in seen.items():
        end = _until(times, MAX_FAILURES, pause)
        if end and end > now():
            out.append((name, max(1, math.ceil((end - now()).total_seconds() / 60))))
    return sorted(out)


def failed(s: DbSession, name: str, ip: str) -> None:
    s.execute(delete(LoginAttempt).where(LoginAttempt.at < now() - WINDOW - LONGEST_PAUSE))
    s.add_all([LoginAttempt(key=f"name:{name}"), LoginAttempt(key=f"ip:{ip}")])


def succeeded(s: DbSession, name: str) -> None:
    s.execute(delete(LoginAttempt).where(LoginAttempt.key == f"name:{name}"))
