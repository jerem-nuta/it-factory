"""Database connection, and the switch from one PostgreSQL server to another."""

import base64
import json
import os
import pathlib

from alembic import command
from alembic.config import Config as AlembicConfig
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from . import config, crypto

PLACE = "database address"
MIGRATIONS = pathlib.Path(__file__).parent / "migrations"
BASELINE_LOCK = 704_312_001  # any number: only one IT Factory upgrades the tables at a time


class Database:
    engine: Engine | None = None
    make = sessionmaker(expire_on_commit=False)


db = Database()


def sqlalchemy_url(dsn: str):
    url = make_url(dsn)
    if not url.drivername.startswith("postgres"):
        raise ValueError("IT Factory only works with PostgreSQL.")
    return url.set(drivername="postgresql+psycopg")


def make_engine(dsn: str, timeout: int = 8) -> Engine:
    engine = create_engine(
        sqlalchemy_url(dsn), pool_pre_ping=True, pool_size=20, max_overflow=30, pool_timeout=10,
        connect_args={"connect_timeout": timeout, "application_name": "itfactory", "client_encoding": "utf8"},
    )

    @event.listens_for(engine, "connect")
    def _utc(connection, _):
        with connection.cursor() as cur:
            cur.execute("SET TIME ZONE 'UTC'")
        connection.commit()

    return engine


# ---------- which database is in use

def _file() -> pathlib.Path:
    return pathlib.Path(config.DATA_DIR) / "database.json"


def _read() -> dict:
    try:
        sealed = json.loads(_file().read_text())["sealed"]
    except FileNotFoundError:
        return {}
    return json.loads(crypto.box().unseal(base64.b64decode(sealed), PLACE))


def _write(value: dict) -> None:
    path = _file()
    path.parent.mkdir(parents=True, exist_ok=True)
    sealed = base64.b64encode(crypto.box().seal(json.dumps(value), PLACE)).decode()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"sealed": sealed}))
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def current_dsn() -> str:
    return _read().get("current") or config.DATABASE_URL


def previous_dsn() -> str:
    """Address of the database in use before the last move, or an empty string."""
    data = _read()
    if not data.get("has_previous"):
        return ""
    return data.get("previous") or config.DATABASE_URL


def switch_to(dsn: str) -> None:
    """Use another database from now on. The present one is remembered so that we can go back."""
    old, new = current_dsn(), make_engine(dsn)
    _write({"current": dsn if dsn != config.DATABASE_URL else None, "has_previous": True,
            "previous": old if old != config.DATABASE_URL else None})
    former, db.engine = db.engine, new
    db.make.configure(bind=new)
    if former is not None:
        former.dispose()


def forget_previous() -> None:
    data = _read()
    data.pop("previous", None)
    data["has_previous"] = False
    _write(data)


# ---------- start-up

def connect() -> Engine:
    dsn = current_dsn()
    if not dsn:
        raise RuntimeError("No database is configured. Set ITFACTORY_DATABASE_URL.")
    db.engine = make_engine(dsn)
    db.make.configure(bind=db.engine)
    return db.engine


def session():
    return db.make()


def _alembic(connection) -> AlembicConfig:
    cfg = AlembicConfig()
    cfg.set_main_option("script_location", str(MIGRATIONS))
    cfg.attributes["connection"] = connection
    return cfg


def newest_revision() -> str:
    return ScriptDirectory(str(MIGRATIONS)).get_current_head()


def revision(engine: Engine) -> str | None:
    with engine.connect() as c:
        return MigrationContext.configure(c).get_current_revision()


def migrate(engine: Engine) -> None:
    """Create or upgrade the tables. Safe to run when several copies of IT Factory start together."""
    with engine.begin() as c:
        c.execute(text("SELECT pg_advisory_xact_lock(:n)"), {"n": BASELINE_LOCK})
        have = MigrationContext.configure(c).get_current_revision()
        known = {r.revision for r in ScriptDirectory(str(MIGRATIONS)).walk_revisions()}
        if have and have not in known:
            raise RuntimeError("This database was upgraded by a newer version of IT Factory. Install that version, or restore a backup.")
        if have != newest_revision():
            command.upgrade(_alembic(c), "head")


def check_key(engine: Engine) -> None:
    """Refuse to start with a master key that does not open the content of this database."""
    box = crypto.box()
    with engine.begin() as c:
        row = c.execute(text("SELECT secret FROM setting WHERE key = 'keycheck'")).first()
        if row is None:
            c.execute(text("INSERT INTO setting (key, value, secret) VALUES ('keycheck', '{}', :s) ON CONFLICT DO NOTHING"),
                      {"s": box.seal("itfactory", "keycheck")})
            return
    try:
        box.unseal(row[0], "keycheck")
    except crypto.KeyProblem:
        raise crypto.KeyProblem("The master key does not match this database. Put back the key that was used when it was created.") from None
