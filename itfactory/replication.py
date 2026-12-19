"""Replication and copies (2.0): what keeps IT Factory alive when its server is lost.

Four designs, which can be combined (see DEPLOYMENT.md, Part 5):
1. Standby from backups: scripts/standby.sh sends each backup to server B over SSH; B checks it and restores it,
   its app stopped. IT Factory only shows what the script reported (setting "standby").
2. Streaming replica: scripts/replica.sh sets up PostgreSQL streaming replication to server B over TLS. IT Factory
   reads pg_stat_replication to show each replica and its lag.
3. Both: the streaming replica for a fast failover, and the backup copies kept on B as a second safety net.
4. Two (or more) copies of the app on one highly available PostgreSQL (Patroni). Each copy says it is alive here
   (setting "copies"), so admins see the versions; the scheduler already takes a row lock so only one copy starts
   a slot (scans, Prism readings, S3 exports).

And an encrypted export to S3 (Nutanix Objects, MinIO, AWS): the backup file of the Database page, locked with an
export password and with every secret still encrypted with the master key, sent on a schedule; the oldest are
deleted. To restore: download it, then `python -m itfactory restore FILE` with the export password and the same
master key.
"""

import datetime as dt
import json
import os
import secrets
import socket
import threading

from sqlalchemy import select, text

from . import __version__, db, dbmove, s3, tasks, web
from .core import get_setting, put_setting, record, secret_setting
from .net import Refused
from .tables import Setting, now

SYSTEM = "S3 export"
S3 = {"on": False, "endpoint": "", "bucket": "", "prefix": "itfactory/", "region": "us-east-1", "access": "", "every": 24, "at": "02", "keep": 14,
      "last": "", "lastOk": "", "lastKey": "", "lastSize": 0, "lastErr": "", "lastTry": ""}
ALIVE = dt.timedelta(minutes=3)  # a copy that said nothing for longer is shown as stopped
FORGET = dt.timedelta(days=1)


def me() -> str:
    """The name of this copy of IT Factory: ITFACTORY_COPY_NAME, or the name of its host (the container on Docker)."""
    return (os.environ.get("ITFACTORY_COPY_NAME") or socket.gethostname())[:80]


# ---------- copies of the app on the same database (design 4)

def heartbeat(s, t: dt.datetime | None = None) -> None:
    """Say that this copy is alive, with its version. Locked, so that two copies never lose each other's line."""
    t = t or now()
    row = s.scalars(select(Setting).where(Setting.key == "copies").with_for_update()).first()
    seen = dict(row.value) if row else {}
    mine = seen.get(me(), {})
    from . import crypto
    vault = crypto.box().vault_id.hex() if crypto.is_open() or not crypto.config.READONLY else ""  # 2.4b: the vault key of this copy, by its id
    seen[me()] = {"v": __version__, "seen": t.isoformat(timespec="seconds"), "since": mine.get("since") if mine.get("v") == __version__ else t.isoformat(timespec="seconds"),
                  "vault": vault}
    seen = {k: v for k, v in seen.items() if t - dt.datetime.fromisoformat(v["seen"]) < FORGET}
    put_setting(s, "copies", seen)


def waiting() -> set[str]:
    """2.5e: with two servers, the names of those that follow: IT Factory is stopped there until a failover, so nobody hears of them."""
    from .routes import updates
    ha = updates._read("updater.json", {}).get("ha") or {}  # the list of servers, as the updater of this one gives it
    return set() if ha.get("mode") else {str(x.get("name", "")).lower() for x in ha.get("servers") or [] if x.get("role") == "replica"}


def copies(s, t: dt.datetime | None = None) -> list[dict]:
    """Every copy seen in the last day: name, version, last seen, alive, this one; waits: it follows, its IT Factory starts at a failover (2.5e)."""
    t = t or now()
    out, wait = [], waiting()
    for name, x in sorted(get_setting(s, "copies").items()):
        seen = dt.datetime.fromisoformat(x["seen"])
        out.append({"name": name, "v": x.get("v", ""), "seen": x["seen"], "since": x.get("since", ""), "alive": t - seen < ALIVE, "me": name == me(),
                    "vault": x.get("vault", ""), "waits": name.lower() in wait and name != me()})
    return out


# ---------- streaming replication (designs 2 and 3)

def streaming(s) -> dict:
    """The role of this database and its replicas, from PostgreSQL itself."""
    try:
        if s.execute(text("SELECT pg_is_in_recovery()")).scalar():
            return {"role": "replica", "replicas": [], "error": ""}
        rows = s.execute(text(
            "SELECT host(client_addr), application_name, state, sync_state, pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)::bigint,"
            " extract(epoch FROM replay_lag)::float FROM pg_stat_replication ORDER BY 1")).all()
    except Exception as e:  # noqa: BLE001  a database without these views (not PostgreSQL) or without the right
        s.rollback()
        return {"role": "unknown", "replicas": [], "error": f"The replication status cannot be read: {type(e).__name__}."}
    reps = [{"addr": r[0] or "", "name": r[1] or "", "state": r[2] or "", "sync": r[3] or "", "lagBytes": r[4], "lagSeconds": r[5]} for r in rows]
    hidden = any(not r["state"] for r in reps)
    return {"role": "primary" if reps else "alone", "replicas": reps,
            "error": "PostgreSQL hides the details from the itfactory user: run sudo bash scripts/replica.sh grant on the primary." if hidden else ""}


# ---------- standby from backups (designs 1 and 3)

def standby_note(s, ok: bool, to: str, mode: str, detail: str, who: str = "standby script") -> None:
    """Keep what scripts/standby.sh reports after each copy, and write it in Activity."""
    put_setting(s, "standby", {"at": now().isoformat(timespec="seconds"), "ok": ok, "to": to[:200], "mode": mode if mode in ("restore", "keep") else "restore",
                               "detail": detail[:500]})
    record(s, who, "", "Standby copy sent" if ok else "Standby copy failed", to[:200], detail[:500])


# ---------- encrypted export to S3

def s3_settings(s) -> tuple[dict, dict]:
    """The settings, and the secrets (the secret key and the export password)."""
    raw = secret_setting(s, "s3")
    try:
        sec = json.loads(raw) if raw else {}
    except ValueError:
        sec = {}
    return {**S3, **get_setting(s, "s3")}, sec


def bucket(s, cfg: dict | None = None, sec: dict | None = None) -> s3.Bucket:
    """The bucket of the settings saved (or given)."""
    if cfg is None or sec is None:
        cfg, sec = s3_settings(s)
    return s3.Bucket(cfg["endpoint"], cfg["bucket"], cfg["access"], sec.get("secret", ""), cfg["region"], web.published_cas(s))


def prefix(cfg: dict) -> str:
    """The folder of the exports in the bucket, ending with / (or nothing)."""
    p = cfg.get("prefix", "").strip().strip("/")
    return p + "/" if p else ""


def due(s, t: dt.datetime | None = None) -> bool:
    """Whether an export is due now; if so the slot is marked as taken, so two copies never both send it."""
    from .scanner import slot
    t = t or now()
    row = s.scalars(select(Setting).where(Setting.key == "s3").with_for_update()).first()
    cfg = {**S3, **(row.value if row else {})}
    if not cfg["on"]:
        return False
    last_slot = slot(int(cfg["every"]), cfg["at"], t)
    done_ = dt.datetime.fromisoformat(cfg["last"]) if cfg["last"] else dt.datetime.min.replace(tzinfo=dt.timezone.utc)
    if last_slot <= done_:
        return False
    row.value = {**cfg, "last": t.isoformat()}
    return True


def export_now(who: str, ip: str = "", task_id: str = "") -> dict:
    """Make the backup file, send it, and delete the oldest copies beyond "keep". Gives {key, size, deleted}."""
    work = tasks.Work(task_id) if task_id else None
    try:
        res = _export(who, ip, work)
    except Exception as e:
        if work:
            work.end("failed", str(e)[:600] if isinstance(e, Refused) else f"Stopped: {type(e).__name__}.")
        raise
    if work:
        work.end("done", f"{res['key']}, {res['size']} bytes")
    return res


def _export(who: str, ip: str, work) -> dict:
    with db.session() as s:
        cfg, sec = s3_settings(s)
        try:
            if not sec.get("password"):
                raise Refused("Set the export password first.")
            b = bucket(s, cfg, sec)
        except Refused as e:
            _note(s, cfg, who, ip, error=str(e))
            raise
        s.rollback()
    t = now()
    if work:
        work.step("Makes the backup file", 1, 2)
    key = f"{prefix(cfg)}it-factory-{t.astimezone():%Y-%m-%d-%H%M%S}-{secrets.token_hex(2)}.itfactory"  # sorts by date; never two with one name
    try:
        data = dbmove.backup(db.db.engine, sec["password"])
        if work:
            work.step(f"Sends {len(data) // 1024} KB to the bucket", 2, 2)
        b.put(key, data)
        mine = [x for x in b.list(prefix(cfg) + "it-factory-") if x["key"].endswith(".itfactory")]
        old = mine[: max(0, len(mine) - int(cfg["keep"]))]
        for x in old:
            b.delete(x["key"])
    except Refused as e:
        with db.session() as s:
            _note(s, s3_settings(s)[0], who, ip, error=str(e))
        raise
    res = {"key": key, "size": len(data), "deleted": len(old)}
    with db.session() as s:
        _note(s, s3_settings(s)[0], who, ip, ok=res)
    return res


def _note(s, cfg: dict, who: str, ip: str, ok: dict | None = None, error: str = "") -> None:
    row = s.scalars(select(Setting).where(Setting.key == "s3").with_for_update()).first()
    cur = {**S3, **(row.value if row else {})}
    t = now().isoformat(timespec="seconds")
    if ok:
        cur |= {"lastOk": t, "lastKey": ok["key"], "lastSize": ok["size"], "lastErr": "", "lastTry": t}
        record(s, who, ip, "Export sent to S3", f"{cfg.get('bucket', '')}/{ok['key']}", f"{ok['size']} bytes" + (f", {ok['deleted']} older deleted" if ok["deleted"] else ""))
    else:
        cur |= {"lastErr": error[:300], "lastTry": t}
        record(s, who, ip, "Export to S3 failed", cfg.get("bucket", ""), error[:500])
    put_setting(s, "s3", cur)
    s.commit()


def _quiet_export(task_id: str = "") -> None:
    try:
        export_now(SYSTEM, "", task_id)
    except Exception:  # noqa: BLE001, S110  already written in Activity and on the page; the next slot tries again
        pass


# ---------- each minute

def tick(t: dt.datetime | None = None) -> bool:
    """Called every minute by the scheduler: say this copy is alive, and start the S3 export when it is due."""
    t = t or now()
    with db.session() as s:
        heartbeat(s, t)
        go = due(s, t)
        tid = tasks.begin(s, "s3", "s3", "Export to S3", SYSTEM, SYSTEM) if go else ""  # saved with the slot: another server sees it if this one stops
        s.commit()
    if go:
        threading.Thread(target=_quiet_export, args=(tid,), name="s3-export", daemon=True).start()
    return go


def _lost_export(row: dict) -> None:
    """An export left by a server that stopped: said on the page; the next slot tries again."""
    with db.session() as s:
        _note(s, s3_settings(s)[0], SYSTEM, "", error=f"The export stopped: IT Factory stopped on {row['server']}. The next slot tries again, or press Export now.")


tasks.HANDLERS["s3"] = _lost_export
