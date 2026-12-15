"""Move, back up and restore everything IT Factory holds."""

import base64
import datetime as dt
import gzip
import hashlib
import json

from sqlalchemy import Column, Engine, MetaData, Table, func, insert, select, text
from sqlalchemy.exc import DBAPIError, OperationalError, ProgrammingError

from . import crypto, db
from .net import Refused
from .sealed import Name, Names, Sealed, raw_type
from .tables import CONTENT, TEMPORARY, Base

RAW = MetaData()


def _raw(t: Table) -> Table:
    """The same table, read and written as stored: encrypted names, text and files are copied as they are, never opened."""
    if t.name in RAW.tables:
        return RAW.tables[t.name]
    return Table(t.name, RAW, *[Column(c.name, raw_type(c.type), primary_key=c.primary_key) for c in t.columns])


TABLES = [_raw(m.__table__) for m in CONTENT]
SEEDED_PRODUCTS = ("w22std", "w22dc", "w25std", "w25dc", "vcenter", "esxi", "nutanix")


def _plain(v):
    if isinstance(v, (bytes, memoryview)):
        return {"b64": base64.b64encode(bytes(v)).decode()}
    if isinstance(v, dt.datetime):
        return {"time": v.astimezone(dt.timezone.utc).isoformat()}
    if isinstance(v, dt.date):  # project and booking dates; after datetime, which is a date too
        return {"date": v.isoformat()}
    return v


def _back(v):
    if isinstance(v, dict) and set(v) == {"b64"}:
        return base64.b64decode(v["b64"])
    if isinstance(v, dict) and set(v) == {"time"}:
        return dt.datetime.fromisoformat(v["time"])
    if isinstance(v, dict) and set(v) == {"date"}:
        return dt.date.fromisoformat(v["date"])
    return v


def _line(row) -> str:
    return json.dumps([_plain(v) for v in row], sort_keys=True, ensure_ascii=False)


def fingerprint(connection) -> dict[str, tuple[int, str]]:
    """Number of rows and checksum of each table, to compare two databases."""
    out = {}
    for t in TABLES:
        h, n = hashlib.sha256(), 0
        for row in connection.execution_options(yield_per=500).execute(select(t).order_by(*t.primary_key.columns)):
            h.update(_line(row).encode() + b"\n")
            n += 1
        out[t.name] = (n, h.hexdigest())
    return out


def empty(connection) -> bool:
    """True when the database holds no IT Factory content. A key check alone does not count."""
    for t in TABLES:
        if not connection.dialect.has_table(connection, t.name):
            continue
        n = connection.scalar(select(func.count()).select_from(t))
        if t.name == "setting":
            n -= connection.scalar(select(func.count()).select_from(t).where(t.c.key == "keycheck"))
        if t.name == "licence_product":  # the usual products, put there by the 1.4 migration
            n -= connection.scalar(select(func.count()).select_from(t).where(t.c.id.in_(SEEDED_PRODUCTS)))
        if n:
            return False
    return True


def wipe(connection) -> None:
    for m in reversed(CONTENT + TEMPORARY):
        connection.execute(m.__table__.delete())


def _explain(e: Exception) -> str:
    t = str(getattr(e, "orig", e) or e).lower()
    if "certificate verify failed" in t or "root certificate" in t:
        return "Its certificate is not signed by a trusted CA. Publish that CA under Certificates first."
    if "does not match host name" in t or "hostname" in t and "match" in t:
        return "Its certificate is for another name."
    if "does not support ssl" in t or "server does not support" in t:
        return "It does not accept encrypted connections."
    if "password authentication failed" in t or "no pg_hba.conf entry" in t or "role" in t and "does not exist" in t:
        return "It refused the user name or the password."
    if "database" in t and "does not exist" in t:
        return "This database does not exist on that server. Create it first."
    if "translate host name" in t or "name or service" in t or "getaddrinfo" in t or "resolve" in t:
        return "Its name is unknown to the DNS."
    if "permission denied" in t:
        return "This user may not create tables in this database."
    return "It does not answer."


CHECKS = ("Reach the server", "Check its certificate", "Sign in to the database", "Check the PostgreSQL version", "Check the database is empty")


def check(dsn: str, encrypted: bool) -> list[dict]:
    """Try a database before moving to it. Returns the steps shown on the page."""
    steps = [{"t": t, "s": "Waiting", "ok": None} for t in CHECKS]
    if not encrypted:
        steps[1]["t"] = "No encryption was chosen"
    engine = db.make_engine(dsn, timeout=6)
    try:
        with engine.connect() as c:
            for i in (0, 1, 2):
                steps[i].update(s="Passed", ok=True)
            version = c.scalar(text("SHOW server_version_num"))
            ok = int(version) >= 130000
            utf8 = c.scalar(text("SHOW server_encoding")) == "UTF8"
            said = "Too old. Use PostgreSQL 13 or later." if not ok else "Create this database again, with the UTF8 encoding." if not utf8 else f"PostgreSQL {int(version) // 10000}"
            steps[3].update(s=said, ok=ok and utf8)
            here = {t for t in Base.metadata.tables if c.dialect.has_table(c, t)}
            other = c.scalar(text("SELECT count(*) FROM information_schema.tables WHERE table_schema = current_schema()")) - len(here) - (1 if c.dialect.has_table(c, "alembic_version") else 0)
            if other:
                steps[4].update(s="It holds tables of something else. Use a database made for IT Factory.", ok=False)
            elif not empty(c):
                steps[4].update(s="It already holds IT Factory content. Use an empty database.", ok=False)
            else:
                c.execute(text("CREATE TABLE itfactory_try (x int)"))
                c.rollback()
                steps[4].update(s="Passed", ok=True)
    except (OperationalError, ProgrammingError, DBAPIError) as e:
        why = _explain(e)
        at = 1 if "certificate" in why or "encrypted" in why else 2 if "refused" in why or "exist" in why else 4 if "tables" in why else 0
        for s in steps[:at]:
            s.update(s="Passed", ok=True)
        steps[at].update(s=why, ok=False)
    finally:
        engine.dispose()
    return steps


class Different(Exception):
    pass


def copy(source: Engine, dsn: str) -> dict[str, int]:
    """Copy everything into another, empty database, then compare both. Nothing is changed in the source."""
    target = db.make_engine(dsn)
    try:
        db.migrate(target)
        with source.connect().execution_options(isolation_level="REPEATABLE READ") as a, target.begin() as b:
            if not empty(b):
                raise Refused("The new database is not empty.")
            wipe(b)
            for t in TABLES:
                batch = []
                for row in a.execution_options(yield_per=500).execute(select(t)):
                    batch.append(dict(row._mapping))
                    if len(batch) == 500:
                        b.execute(insert(t), batch)
                        batch = []
                if batch:
                    b.execute(insert(t), batch)
            first, second = fingerprint(a), fingerprint(b)
            if first != second:
                raise Different(", ".join(k for k in first if first[k] != second[k]))
        return {k: v[0] for k, v in first.items()}
    finally:
        target.dispose()


# ---------- backup file

def backup(engine: Engine, password: str) -> bytes:
    """Everything, in one file protected by a password. Secrets inside stay encrypted with the master key too."""
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as c:
        content = {t.name: {"columns": [x.name for x in t.columns], "rows": [[_plain(v) for v in row] for row in c.execute(select(t))]} for t in TABLES}
    data = {"app": "itfactory", "made": dt.datetime.now(dt.timezone.utc).isoformat(), "revision": db.revision(engine),
            "key": crypto.box().key_id.hex(), "content": content}
    return crypto.lock(gzip.compress(json.dumps(data, ensure_ascii=False).encode(), 6), password)


def read_backup(data: bytes, password: str) -> dict:
    try:
        out = json.loads(gzip.decompress(crypto.unlock(data, password)))
    except crypto.WrongPassword as e:
        raise Refused(str(e)) from None
    except (ValueError, OSError, EOFError):
        raise Refused("This is not an IT Factory backup file.") from None
    if out.get("key") != crypto.box().key_id.hex():
        raise Refused("This backup was made with another master key. Install that key first, then restore.")
    if out.get("revision") != db.newest_revision():
        raise Refused("This backup was made by another version of IT Factory. Restore it with that version, then update.")
    return out


def restore(engine: Engine, data: bytes, password: str) -> dict[str, int]:
    """Replace everything with the content of a backup file. All or nothing."""
    content = read_backup(data, password)["content"]
    counts = {}
    with engine.begin() as c:
        wipe(c)
        for t in TABLES:
            part = content.get(t.name, {"columns": [], "rows": []})
            rows = [dict(zip(part["columns"], (_back(v) for v in row), strict=True)) for row in part["rows"]]
            for i in range(0, len(rows), 500):
                c.execute(insert(t), rows[i:i + 500])
            counts[t.name] = len(rows)
    return counts


# ---------- change of master key

PLACES = {  # how each encrypted value is tied to the place it is stored in
    "setting": lambda r: r["key"] if r["key"] == "keycheck" else f"setting:{r['key']}",
    "directory": lambda r: f"directory:{r['id']}",
    "account": lambda r: f"account key:{r['id']}",
    "account_password": lambda r: f"account password:{r['account_id']}:{r['env']}",
    "personal_secret": lambda r: f"personal secret:{r['id']}",
    "pending_sign_in": lambda r: "pending_sign_in.secret",
}


def _again(t: Table, row: dict, old: crypto.Box, new: crypto.Box) -> dict:
    """The encrypted values of one row, encrypted again with the new key."""
    out = {}
    for col in t.columns:
        v, typ = row[col.name], col.type
        if v is None:
            continue
        if isinstance(typ, Name):
            out[col.name] = new.name(old.unname(v))
        elif isinstance(typ, Names):
            out[col.name] = [new.name(old.unname(x)) for x in v]
        elif isinstance(typ, Sealed):
            out[col.name] = new.seal(old.unseal(v, typ.place), typ.place)
    if t.name == "person_code":  # tied to the person, whose name is itself encrypted
        who = old.unname(row["person"])
        for col, place in (("secret", f"person_code:{who}"), ("next", f"person_code.next:{who}")):
            if row.get(col) is not None:
                out[col] = new.seal(old.unseal(row[col], place), place)
    elif "secret" in t.c and row.get("secret") is not None:
        out["secret"] = new.seal(old.unseal(row["secret"], PLACES[t.name](row)), PLACES[t.name](row))
    for table, col, place in (("project_file", "data", "project file"), ("project_request_file", "data", "request file"), ("licence", "file_data", "licence file")):
        if t.name == table and row.get(col) is not None:
            out[col] = new.seal_bytes(old.unseal_bytes(row[col], f"{place}:{row['id']}"), f"{place}:{row['id']}")
    if t.name == "audit":
        out["words"] = new.words(old.unname(row["who"]), row["action"], old.unseal(row["target"], "audit.target"), old.unseal(row["detail"], "audit.detail"), row["ip"])
    return out


def _opens(box: crypto.Box, check: bytes) -> bool:
    try:
        box.unseal(check, "keycheck")
        return True
    except crypto.KeyProblem:
        return False


def from_strongbox(engine: Engine, old_key: bytes, new: crypto.Box) -> int:
    """Make a database of Strongbox 1.0c or older, already restored here, readable by IT Factory.

    Everything is encrypted again with the new key, sessions are dropped, the former name is replaced. Refused when the old key does not open it.
    """
    old = crypto.Box(old_key, b"strongbox")
    with engine.connect() as c:
        check = c.execute(text("SELECT secret FROM setting WHERE key = 'keycheck'")).scalar()
    if check is None:
        raise crypto.KeyProblem("This database holds nothing from Strongbox.")
    if _opens(new, check):
        raise crypto.KeyProblem("This database is already readable by IT Factory. Nothing was changed.")
    try:
        old.unseal(check, "keycheck")
    except crypto.KeyProblem:
        raise crypto.KeyProblem("This key does not open this Strongbox database. Use /etc/strongbox/master.key of the same server.") from None
    n = change_key(engine, old, new)
    with engine.begin() as c:
        for table in ("session", "sso_state", "login_attempt"):
            c.execute(text(f'DELETE FROM "{table}"'))  # noqa: S608  table names come from the code (TEMPORARY), never from a request
        c.execute(text("""UPDATE setting SET value = jsonb_set(value, '{name}', '"IT Factory"') WHERE key = 'general' AND value->>'name' = 'Strongbox'"""))
    return n


def change_key(engine: Engine, old: crypto.Box, new: crypto.Box) -> int:
    """Encrypt everything again with a new master key: secrets, user names, text and files. All or nothing."""
    n = 0
    with engine.begin() as c:
        for model in Base.metadata.sorted_tables:
            raw = _raw(model)
            encrypted = [x for x in model.columns if isinstance(x.type, (Name, Names, Sealed))] or model.name in ("project_file", "project_request_file", "audit", "licence") or "secret" in model.c
            if not encrypted:
                continue
            for row in c.execute(select(raw)).mappings().all():
                values = _again(model, dict(row), old, new)
                if values:
                    c.execute(raw.update().where(*[k == row[k.name] for k in raw.primary_key.columns]).values(**values))
                    n += 1
    return n
