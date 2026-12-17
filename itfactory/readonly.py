"""2.4b: a read-only server: layers 1, 3, 4 and 6 of the protection of its passwords, agreed 17 December.

It starts locked: no key on its disk, swap and core dumps off (scripts/check.sh says so). Its copy of the database keeps streaming
from the primary while it is locked. It opens
  from the primary: it makes a one-time key pair in memory (keys.OneTime), shows its fingerprint and asks the primary, signed with
      its own identity key; a maintenance admin compares the fingerprint and approves with a fresh phone code; the answer, the
      master key alone (the inventory) or both keys (the vault too, for 12 or 4 hours), comes back through its copy of the database;
  or with two key shares, typed on its locked page, when the primary is gone (both keys, 12 hours).
The master key stays in its memory until it stops; the vault key goes to the keeper (keeper.py), which forgets it at the end of
the hours or past its limits. 30 minutes before, or once the vault closed, it asks again with a new one-time pair. It reports to
the primary every minute, which raises the alarms (decision 1). Every change is refused (core.signed_in); sign-ins, sessions,
sign-in counts and Activity go to a local database of its own (ITFACTORY_LOCAL_DATABASE_URL) and to syslog; a change of anything
else is dropped (guard), never written into the copy.
"""

import base64
import datetime as dt
import logging
import threading
import time

import httpx
from cryptography.hazmat.primitives import serialization
from sqlalchemy import event, select
from sqlalchemy.orm import Session as OrmSession

from . import __version__, config, crypto, keeper, keys
from .core import Stop
from .tables import now

LOG = logging.getLogger("itfactory.readonly")
LOCAL_TABLES = ("session", "pending_sign_in", "sign_in_count", "audit", "sso_state")
EVERY = 20  # seconds between two looks at the answer, the keeper and the clock
REPORT = 60  # seconds between two reports to the primary
SOON = 30 * 60  # decision 1: the alarm, and a new ask, 30 minutes before the vault closes
LOCKED_ALARM = 10 * 60  # decision 1: the alarm after 10 minutes locked
WRONG_MAX, WRONG_WINDOW = 5, 15 * 60  # wrong shares: five in 15 minutes, then the page waits


class Runtime:
    """What a read-only server knows about itself: locked or open, how, until when, what it asked, the shares typed."""

    def __init__(self, client=None):
        self.one: keys.OneTime | None = keys.OneTime()
        self.keeper = client or keeper.Client(config.KEEPER_SOCKET)
        self.locked_since = now()
        self.why = "start"  # what the next ask says: start, vault (closed or closing), refused
        self.how, self.until = "", ""  # how it was opened (primary, shares), until when the vault is open
        self.vault_closed = ""  # why the vault closed, while the inventory stays open
        self.asked: dict = {}
        self.shares: dict[int, tuple[str, str, dt.datetime]] = {}
        self.wrongs: list[float] = []
        self.reported = 0.0
        self.lock = threading.Lock()

    def inventory(self) -> bool:
        """The master key is in memory: sign-in, the inventory, the map."""
        return crypto.is_open()

    def vault_left(self) -> int:
        """Seconds the vault stays open, 0 when it is closed."""
        if not self.until or not self.inventory():
            return 0
        return max(0, int((dt.datetime.fromisoformat(self.until) - now()).total_seconds()))

    def view(self) -> dict:
        """What the locked page and the banner of the read-only server show."""
        return {"readonly": True, "name": config.READONLY_NAME, "primary": config.PRIMARY_URL, "open": self.inventory(), "how": self.how,
                "vault": {"open": self.vault_left() > 0, "until": self.until if self.vault_left() > 0 else "", "left": self.vault_left(), "closed": self.vault_closed},
                "fp": self.one.fp() if self.one else "", "asked": self.asked, "why": self.why,
                "lockedSince": "" if self.inventory() else self.locked_since.isoformat(timespec="seconds"),
                "shares": [{"n": n, "name": x[0], "at": x[2].isoformat(timespec="seconds")} for n, x in sorted(self.shares.items())],
                "paused": self.paused()}

    def paused(self) -> int:
        """Seconds the share form waits after five wrong shares in 15 minutes."""
        t = time.time()
        self.wrongs = [x for x in self.wrongs if x > t - WRONG_WINDOW]
        return int(self.wrongs[0] + WRONG_WINDOW - t) if len(self.wrongs) >= WRONG_MAX else 0

    def pause_check(self) -> None:
        """Refuse while the share form waits."""
        if (n := self.paused()) > 0:
            raise Stop(429, f"Five wrong shares in 15 minutes: wait {n // 60 + 1} minutes.")

    def wrong(self) -> None:
        """One wrong share more."""
        self.wrongs.append(time.time())


RT: Runtime | None = None


def runtime() -> Runtime:
    """The runtime of this read-only server, made at the first use."""
    global RT
    if RT is None:
        RT = Runtime()
    return RT


def say(action: str, who: str, detail: str) -> None:
    """An event while the server may be locked: in the container's log (the host's journal) and in syslog, never in the copy."""
    LOG.warning("read-only server %s: %s, %s: %s", config.READONLY_NAME, action, who, detail)
    from . import syslog
    syslog.sender.add([(now(), who[:320], "", action, config.READONLY_NAME, detail[:4000])])


def after_open(detail: str, ip: str = "") -> None:
    """Once the master key is in memory: the line in this server's Activity (its local database), and in syslog."""
    from . import db
    from .core import record
    with db.session() as s:
        record(s, f"read-only server {config.READONLY_NAME}", ip, "Read-only server opened", config.READONLY_NAME, detail)
        s.commit()


def open_with(master: bytes, vault: bytes | None, until: str, how: str, rt: Runtime | None = None) -> None:
    """The keys arrived: the master key in memory; the vault key, when it came, in the keeper until the time given."""
    rt = rt or runtime()
    with rt.lock:
        if vault:
            r = rt.keeper.ask({"op": "load", "key": base64.b64encode(vault).decode(), "until": until})
            if not r.get("ok"):
                raise crypto.KeyProblem("The keeper did not take the vault key: " + r.get("error", "no answer"))
        if not crypto.is_open():
            from . import db
            crypto.use_key(master, keeper=rt.keeper)
            try:
                db.check_key(db.db.engine)
            except Exception:
                crypto.forget()
                raise
        rt.how = how
        rt.until = until if vault else rt.until
        rt.vault_closed = "" if vault else rt.vault_closed or "only the inventory was opened"
        rt.one, rt.shares, rt.asked, rt.why = None, {}, {}, ""
    LOG.warning("read-only server %s opened (%s)%s", config.READONLY_NAME, how, f", vault until {until}" if vault else ", inventory only")


def close_vault(why: str, rt: Runtime | None = None) -> None:
    """The vault closes, the inventory stays open: the keeper forgets the vault key, a new one-time pair asks again."""
    rt = rt or runtime()
    with rt.lock:
        try:
            rt.keeper.ask({"op": "close", "why": why})
        except OSError:
            pass
        rt.until, rt.vault_closed, rt.why = "", why, "vault"
        if rt.one is None:
            rt.one, rt.asked = keys.OneTime(), {}
    say("Read-only vault closed", "", why)


def lock(why: str, rt: Runtime | None = None) -> None:
    """Forget both keys (a maintenance admin asked it, or a key problem): the server is locked again."""
    rt = rt or runtime()
    with rt.lock:
        crypto.forget()
        try:
            rt.keeper.ask({"op": "close", "why": why})
        except OSError:
            pass
        rt.one, rt.how, rt.until, rt.asked, rt.shares, rt.why = keys.OneTime(), "", "", {}, {}, "locked"
        rt.locked_since = now()
    say("Read-only server locked", "", why)


def identity():
    """The identity key of this read-only server, made when it was added (scripts/ha.sh readonly-add): it signs its asks."""
    with open(config.READONLY_IDENTITY, "rb") as f:
        return serialization.load_pem_private_key(f.read(), password=None)


def _cas() -> str:
    """The CA of the primary, copied when this server was added, and the CAs published in Certificates (from the copy)."""
    from . import db, web
    try:
        with open(config.PRIMARY_CA, encoding="ascii") as f:
            pem = f.read()
    except OSError:
        pem = ""
    try:
        with db.session() as s:
            pem += "\n" + web.published_cas(s)
    except Exception:  # noqa: BLE001, S110  the copy may not answer: the CA of the primary is enough
        pass
    return pem


def _post(path: str, body: dict) -> dict:
    """A signed message to the primary, over HTTPS checked with the primary's CA."""
    from . import web
    with httpx.Client(verify=web.tls(_cas()), timeout=15, trust_env=False) as c:
        r = c.post(config.PRIMARY_URL.rstrip("/") + path, json=keys.signed(identity(), body), headers={"X-It-Factory": "1"})
    try:
        return {"status": r.status_code, **(r.json() if r.content else {})}
    except ValueError:
        return {"status": r.status_code}


def ask(rt: Runtime | None = None) -> dict:
    """Ask the primary for the keys, with the one-time public keys."""
    rt = rt or runtime()
    if rt.one is None:
        return {}
    body = {"server": config.READONLY_NAME, "pub": rt.one.public(), "at": now().isoformat(timespec="seconds"), "why": rt.why, "version": __version__}
    try:
        said = _post("/api/readonly/ask", body)
    except (OSError, httpx.HTTPError, ValueError) as e:
        said = {"status": 0, "error": f"The primary does not answer: {type(e).__name__}."}
    rt.asked = {"at": now().isoformat(timespec="seconds"), "status": said.get("status"), "error": said.get("error", ""), "state": said.get("state", "")}
    return said


def look_for_answer(s, rt: Runtime | None = None) -> bool:
    """The primary's answer, in this server's copy of the database: open with it when it is there."""
    from .tables import ReadonlyAsk
    rt = rt or runtime()
    if rt.one is None:
        return False
    # only plain columns while locked: the name of who answered is sealed with the master key, read once it is in memory
    row = s.execute(select(ReadonlyAsk.id, ReadonlyAsk.state, ReadonlyAsk.answer).where(ReadonlyAsk.fp == rt.one.fp(), ReadonlyAsk.server == config.READONLY_NAME)
                    .order_by(ReadonlyAsk.at.desc())).first()
    if row is None:
        return False
    if row.state == "refused":
        rt.asked = {**rt.asked, "state": "refused"}
        return False
    if row.state != "sent" or not row.answer:
        return False
    master, vault, until = rt.one.open(row.answer)
    first = not crypto.is_open()
    open_with(master, vault, until, "primary", rt)
    by = s.scalar(select(ReadonlyAsk.by).where(ReadonlyAsk.id == row.id))
    if first:
        after_open(f"from the primary by {by}" + (f", the vault until {until[11:16]}" if vault else ", the inventory only"))
    return True


def report(rt: Runtime | None = None) -> dict:
    """Tell the primary what the vault does here: open or not, seconds left, why it closed, since when it is locked."""
    rt = rt or runtime()
    lag = None
    try:
        from sqlalchemy import text

        from . import db
        with db.session() as s:
            lag = s.execute(text("SELECT extract(epoch FROM now() - pg_last_xact_replay_timestamp())::float")).scalar()
    except Exception:  # noqa: BLE001, S110  the copy may not answer
        pass
    v = rt.view()
    body = {"server": config.READONLY_NAME, "open": v["open"], "vault": v["vault"]["open"], "left": v["vault"]["left"], "reason": v["vault"]["closed"],
            "lockedSince": v["lockedSince"], "how": rt.how, "at": now().isoformat(timespec="seconds"), "lag": lag, "version": __version__, "fp": v["fp"]}
    try:
        return _post("/api/readonly/status", body)
    except (OSError, httpx.HTTPError, ValueError):
        return {"status": 0}


def tick(s, rt: Runtime | None = None) -> None:
    """One look: the answer, the hours, the keeper, a new ask when needed, and the report every minute."""
    rt = rt or runtime()
    if crypto.is_open() and rt.until:
        if rt.vault_left() <= 0:
            close_vault("closed at " + dt.datetime.fromisoformat(rt.until).astimezone(_zone()).strftime("%H:%M"), rt)
        else:
            try:
                st = rt.keeper.ask({"op": "status"})
                if not st.get("open"):
                    close_vault(st.get("reason") or "the keeper closed it", rt)
            except OSError:
                close_vault("the keeper does not answer", rt)
            if rt.until and rt.vault_left() < SOON and rt.one is None:
                rt.one, rt.why = keys.OneTime(), "vault"  # asks to open it again before it closes
    if rt.one is not None:
        if not look_for_answer(s, rt):
            last = rt.asked.get("at")
            wait = 600 if rt.asked.get("state") == "refused" else 60
            if not last or (now() - dt.datetime.fromisoformat(last)).total_seconds() >= wait:
                if rt.asked.get("state") == "refused":
                    rt.one = keys.OneTime()
                ask(rt)
    if time.monotonic() - rt.reported >= REPORT:
        rt.reported = time.monotonic()
        report(rt)


def loop() -> None:
    """The thread of a read-only server: tick every 20 seconds."""
    from . import db
    while True:
        try:
            with db.session() as s:
                tick(s)
        except Exception:  # noqa: BLE001  a failing look must not stop the next
            LOG.exception("read-only server: a look failed")
        time.sleep(EVERY)


def start() -> None:
    """At start, on a read-only server only."""
    if config.READONLY:
        threading.Thread(target=loop, name="readonly", daemon=True).start()


# ---------- a password shown on a read-only server (layer 6): Activity and syslog first

def first_the_line(c, action: str, target: str = "", detail: str = "") -> None:
    """Write the line in this server's Activity, then hand it to syslog and wait for it: no syslog, no password."""
    from . import syslog
    from .core import client_ip
    rt = runtime()
    crypto.WHO.set(c.me)  # the keeper opens the value for this person (set here: the thread of the answer)
    if rt.vault_left() <= 0:
        raise Stop(423, f"The vault of this read-only server is closed ({rt.vault_closed or 'not opened'}): a maintenance admin opens it from the primary, {config.PRIMARY_URL}.")
    if not syslog.send_now(c.me, client_ip(c.request), action, target, detail + f" (read-only server {config.READONLY_NAME})"):
        raise Stop(503, "Syslog cannot take the line now, so this read-only server shows no password. Use the primary, or ask an admin to look at Logs and monitoring.")
    c.audit(action, target, detail)
    c.s.info.pop("syslog", None)  # sent already
    c.s.commit()


def opened_by(who: str) -> int:
    """How many vault values this person opened here in the last hour (the keeper counts them)."""
    try:
        return int(runtime().keeper.ask({"op": "status", "who": who}).get("mine") or 0)
    except OSError:
        return 0


# ---------- on the primary: the alarms to the admins group (decision 1)

def alarm_of(name: str, st: dict, t: dt.datetime | None = None) -> dict | None:
    """The alarm a read-only server's last status raises, or None: {"key", "text", "kind", "button"}."""
    t = t or now()
    try:
        at = dt.datetime.fromisoformat(st.get("at") or st.get("seen") or "")
    except ValueError:
        return None
    gone = (t - at).total_seconds()
    if gone > 3 * REPORT:
        return {"key": f"silent:{st.get('at')}", "text": f"{name} has said nothing since {at.astimezone(_zone()):%H:%M}: it may be stopped, or cut from the primary.",
                "kind": "silent", "button": ""}
    if not st.get("open"):
        since = dt.datetime.fromisoformat(st["lockedSince"]) if st.get("lockedSince") else at
        mins = int((t - since).total_seconds() // 60)
        if mins >= LOCKED_ALARM // 60:
            return {"key": f"locked:{st.get('lockedSince')}", "text": f"{name} has been locked for {mins} minutes, since {since.astimezone(_zone()):%H:%M}.",
                    "kind": "locked", "button": "Open it"}
        return None
    left = int(st.get("left") or 0) - int(gone)
    if st.get("vault") and 0 < left <= SOON:
        closes = t + dt.timedelta(seconds=left)
        return {"key": f"soon:{closes:%Y%m%d%H%M}", "text": f"{name}: its vault closes in {-(-left // 60)} minutes, at {closes.astimezone(_zone()):%H:%M}.",
                "kind": "soon", "button": "Open it again"}
    reason = st.get("reason") or ""
    if not st.get("vault") and reason and reason != "only the inventory was opened":
        text_ = f"{name}: its vault {reason}." if reason.startswith("closed at") else f"{name} closed its vault: {reason}."
        return {"key": f"closed:{reason}", "text": text_, "kind": "closed", "button": "Open it again"}
    return None


def _zone():
    from .state import ZONE
    return ZONE


def alarms(s, t: dt.datetime | None = None) -> list[dict]:
    """Every alarm of the read-only servers, for the banner on the primary's pages."""
    from .tables import ReadonlyServer
    out = []
    for x in s.scalars(select(ReadonlyServer).order_by(ReadonlyServer.name)):
        a = alarm_of(x.name, (x.meta or {}).get("status") or {}, t)
        if a:
            out.append({"server": x.name, **a})
    return out


def seconds_left(st: dict, t: dt.datetime | None = None) -> int:
    """For itfactory_readonly_vault_seconds_left: what the read-only server said, less the time since."""
    t = t or now()
    if not st.get("vault"):
        return 0
    try:
        gone = (t - dt.datetime.fromisoformat(st.get("at") or "")).total_seconds()
    except ValueError:
        return 0
    return max(0, int(st.get("left") or 0) - int(gone))


# ---------- the database of a read-only server: the copy for reading, a local one for sign-ins and Activity

def binds(local_engine) -> dict:
    """The tables written on a read-only server, bound to its local database."""
    from .tables import Base
    return {Base.metadata.tables[t]: local_engine for t in LOCAL_TABLES}


def prepare_local(dsn: str):
    """The local database of a read-only server: its tables made when missing; the engine."""
    from . import db
    from .tables import Base
    engine = db.make_engine(dsn)
    Base.metadata.create_all(engine, tables=[Base.metadata.tables[t] for t in LOCAL_TABLES])
    return engine


def guard(session_factory):
    """Drop what would be written to the copy (a "seen" mark, a phone code step, a setting): logged, never sent. Gives the listener."""
    @event.listens_for(session_factory, "before_flush")
    def _drop(session: OrmSession, ctx, instances) -> None:  # noqa: ARG001
        for obj in list(session.new) + list(session.dirty) + list(session.deleted):
            table = getattr(obj, "__tablename__", "")
            if table and table not in LOCAL_TABLES:
                LOG.info("read-only server: a change of %s is not written", table)
                if obj in session.new:
                    session.expunge(obj)
                else:
                    session.expire(obj)
    return _drop
