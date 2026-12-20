"""2.4b: read-only servers, as agreed on 17 December (screens 6 to 11 of the 2.4 sample).

On the primary:
  POST /api/readonly/ask       a read-only server asks for its keys, signed with its own identity key (no session)
  POST /api/readonly/status    it says every minute what its vault does (no session); the primary raises the alarms
  POST /api/readonly/asks/{id}/open    a maintenance admin compares the fingerprint and opens it, with a fresh phone code
  POST /api/readonly/asks/{id}/refuse
On a read-only server, before anyone can sign in:
  GET  /api/readonly/here      the locked page: its fingerprint, its ask, its copy of the database
  POST /api/readonly/here/share  one key share, typed by its holder; two open it when the primary is gone
"""

import datetime as dt
import logging

from fastapi import Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, text

from ..answer import APIRouter
from .. import breakglass, config, db, keys, readonly
from ..core import Ctx, Stop, check_caller, client_ip, get_setting, maint, record
from ..tables import ReadonlyAsk, ReadonlyServer, now

router = APIRouter(prefix="/api/readonly")
LOG = logging.getLogger("itfactory.readonly")
SKEW = dt.timedelta(minutes=5)  # an ask or a status older than this, or from further in the future, is not taken
HOURS = (12, 4)  # decision 1: 12 hours at a time; 4 for a shorter need


class Signed(BaseModel):
    """A message of a read-only server, signed with its identity key."""
    body: dict
    sig: str = Field(max_length=200)


def _from_server(s, msg: Signed) -> tuple[ReadonlyServer, dict]:
    name = str(msg.body.get("server", ""))[:32]
    x = s.scalars(select(ReadonlyServer).where(ReadonlyServer.name == name)).first()
    if x is None or not x.idpub:
        raise Stop(403, "This read-only server is not known here.")
    body = keys.check_signed(x.idpub, msg.model_dump())
    try:
        at = dt.datetime.fromisoformat(str(body.get("at", "")))
    except ValueError:
        raise Stop(400, "The message has no time.") from None
    if abs(now() - at) > SKEW:
        raise Stop(400, "The clocks of the two servers differ by more than 5 minutes: set the time on the read-only server.")
    return x, body


def _not_here() -> None:
    if config.READONLY:
        raise Stop(409, "This is a read-only server: it asks the primary, it does not answer asks.")


@router.post("/ask")
def ask(msg: Signed, request: Request):
    """A read-only server asks for its keys: POST /api/readonly/ask. Signed with its identity key; no session.

    One ask waits for each one-time key pair; an older one waiting from the same server is put aside. With "Let the primary
    open its inventory by itself" on, a locked server gets its master key at once (never the vault key).
    """
    _not_here()
    with db.session() as s:
        x, body = _from_server(s, msg)
        pub = body.get("pub") or {}
        if not isinstance(pub, dict) or not {"x", "k", "fp"} <= pub.keys():
            raise Stop(400, "The ask has no one-time keys.")
        fp = str(pub["fp"])[:48]
        ip = client_ip(request)
        same = s.scalars(select(ReadonlyAsk).where(ReadonlyAsk.server == x.name, ReadonlyAsk.fp == fp)).first()
        if same is not None:
            if same.state == "wait":
                same.pub = {**same.pub, "seen": now().isoformat(timespec="seconds"), "from": ip}
            s.commit()
            return {"id": same.id, "state": same.state}
        for old in s.scalars(select(ReadonlyAsk).where(ReadonlyAsk.server == x.name, ReadonlyAsk.state == "wait")):
            old.state, old.done = "old", now()
        why = str(body.get("why", ""))[:40]
        a = ReadonlyAsk(server=x.name, pub={"x": pub["x"], "k": pub["k"], "fp": fp, "from": ip, "why": why, "version": str(body.get("version", ""))[:20]}, fp=fp)
        s.add(a)
        record(s, f"read-only server {x.name}", ip, "Read-only server asks for its keys", x.name, f"fingerprint {fp}" + (f", {why}" if why else ""))
        if (x.meta or {}).get("auto") and why in ("start", "restart"):
            a.answer = keys.seal_for(pub, vault=False)
            a.state, a.by, a.done = "sent", "the primary, by itself", now()
            record(s, "the primary, by itself", ip, "Read-only server opened", x.name, "the inventory, after a restart (no password)")
        s.commit()
        return {"id": a.id, "state": a.state}


@router.post("/status")
def status(msg: Signed, request: Request):
    """A read-only server says what its vault does: POST /api/readonly/status, every minute. Signed; no session."""
    _not_here()
    with db.session() as s:
        x, body = _from_server(s, msg)
        st = {k: body.get(k) for k in ("open", "vault", "left", "reason", "lockedSince", "how", "at", "lag", "version", "fp")}
        st["seen"] = now().isoformat(timespec="seconds")
        st["from"] = client_ip(request)
        meta = dict(x.meta or {})
        meta["status"] = st
        alarm = readonly.alarm_of(x.name, st)
        if alarm and alarm["key"] != meta.get("alarm"):
            record(s, f"read-only server {x.name}", st["from"], "Read-only server alarm", x.name, alarm["text"])
        meta["alarm"] = alarm["key"] if alarm else ""
        x.meta = meta
        s.commit()
        return {"ok": True}


class OpenIn(BaseModel):
    """What the browser sends to open a read-only server."""
    what: str = Field("both", pattern="^(inventory|both)$")
    hours: int = 12
    code: str = Field("", max_length=12)


def _ask_of(c: Ctx, ask_id: str) -> ReadonlyAsk:
    a = c.s.get(ReadonlyAsk, ask_id)
    if a is None:
        raise Stop(404, "This ask is gone. Read the page again.")
    if a.state != "wait":
        raise Stop(409, {"sent": "It was opened already.", "refused": "It was refused already.", "old": "A newer ask replaced this one: read the page again."}.get(a.state, "It is done."))
    return a


@router.post("/asks/{ask_id}/open")
def open_it(ask_id: str, body: OpenIn, c: Ctx = Depends(maint)):
    """Open a read-only server: POST /api/readonly/asks/{ask_id}/open. Maintenance admins, with a fresh phone code.

    Both keys, or the master key alone, sealed to the one-time pair in its memory; the answer reaches it through its copy of
    the database. Activity: "Read-only server opened".
    """
    _not_here()
    if body.hours not in HOURS:
        raise Stop(400, "The vault opens for 12 or 4 hours.")
    a = _ask_of(c, ask_id)
    vault = body.what == "both"
    if vault and not keys.state(c.s).get("on"):
        raise Stop(409, "The vault has no key of its own yet: give it one in Maintenance, Keys, or open the inventory only.")
    breakglass.fresh_code(c, body.code, "Opening a read-only server", "Read-only server not opened")
    a = _ask_of(c, ask_id)
    a.answer = keys.seal_for(a.pub, hours=body.hours, vault=vault)
    a.state, a.by, a.done = "sent", c.name or c.me, now()
    until = a.answer["until"]
    c.audit("Read-only server opened", a.server, f"the inventory and the vault, until {until[11:16]}" if vault else "the inventory only, no password")
    c.s.commit()
    return {"ok": True, "until": until if vault else ""}


@router.post("/asks/{ask_id}/refuse")
def refuse(ask_id: str, c: Ctx = Depends(maint)):
    """Refuse an ask: POST /api/readonly/asks/{ask_id}/refuse. Maintenance admins. Activity: "Read-only server refused"."""
    a = _ask_of(c, ask_id)
    a.state, a.by, a.done = "refused", c.name or c.me, now()
    c.audit("Read-only server refused", a.server, f"fingerprint {a.fp}")
    c.s.commit()
    return {"ok": True}


# ---------- on the read-only server itself

def _here() -> readonly.Runtime:
    if not config.READONLY:
        raise Stop(404, "Nothing here.")
    return readonly.runtime()


@router.get("/here")
def here():
    """The locked page of a read-only server: GET /api/readonly/here. No session."""
    rt = _here()
    out = rt.view()
    try:
        with db.session() as s:
            out["lag"] = s.execute(text("SELECT extract(epoch FROM now() - pg_last_xact_replay_timestamp())::float")).scalar()
            out["sharesMade"] = bool(get_setting(s, "unlock", None))
    except Exception:  # noqa: BLE001  the copy may not answer: the page says so
        out["lag"], out["copyDown"] = None, True
    return out


class ShareIn(BaseModel):
    """One key share, typed by its holder on the locked page. Never kept, never logged."""
    name: str = Field(min_length=1, max_length=80)
    share: str = Field(min_length=10, max_length=200)


@router.post("/here/share")
def share(body: ShareIn, request: Request):
    """One key share: POST /api/readonly/here/share. No session: the shares are the proof.

    A wrong share is named at once; five wrong ones in 15 minutes make the page wait. Each share typed goes to syslog: who and
    which one, never the share. Two different shares open both keys from the copy kept in the database, for 12 hours.
    """
    check_caller(request)
    rt = _here()
    ip = client_ip(request)
    rt.pause_check()
    with db.session() as s:
        try:
            n = keys.check_share(s, body.share)
        except Stop as e:
            rt.wrong()
            readonly.say("Key share refused", body.name.strip(), f"{e.message} (from {ip})")
            raise
        if n in rt.shares:
            raise Stop(409, f"Share {n} is in already. The second share comes from another holder.")
        rt.shares[n] = (body.name.strip(), body.share, now())
        readonly.say("Key share accepted", body.name.strip(), f"share {n}, from {ip}")
        if len(rt.shares) < 2:
            return rt.view()
        master, vault = keys.open_with_shares(s, [x[1] for x in rt.shares.values()])
    who = " and ".join(f"{x[0]} (share {k})" for k, x in sorted(rt.shares.items()))
    until = (now() + dt.timedelta(hours=keys.OPEN_HOURS)).isoformat(timespec="seconds")
    readonly.open_with(master, vault, until if vault else "", "shares", rt)
    readonly.after_open(f"opened with key shares by {who}", ip)
    return rt.view()
