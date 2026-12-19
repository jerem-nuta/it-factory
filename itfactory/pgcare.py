"""2.5f: two small cares of the PostgreSQL that comes with IT Factory, once a minute. Both come from real servers, on 19 December 2026.

1. After a clean start, PostgreSQL 15 and later sleeps until its first checkpoint, five minutes later, before it looks at archive_timeout: with Restore to
   any minute, the changes of these minutes would wait on the server. A reload of its settings wakes it at once: one minute, as the page promises.
2. Until 2.5e, removing the second server left its place (a replication slot) on the primary: PostgreSQL then keeps every change for it, until the disk
   is full. Where no server follows, that place serves nobody: it goes, and Activity says it.

Not for PostgreSQL under Patroni (a new leader always makes a checkpoint, and Patroni keeps its own slots), nor for your own PostgreSQL.
"""

import logging
from urllib.parse import urlsplit

from sqlalchemy import text

from . import db
from .core import record

SLOT = "itfactory_b"  # the second server's, made by scripts/replica.sh
SURE = 10  # minutes in a row: replica.sh makes the place some seconds before the settings of a primary
log = logging.getLogger("itfactory")
_told = ""  # the start of the database that was told
_empty = 0  # how many times in a row the place was seen with nobody to use it


def ours() -> bool:
    """The database that comes with IT Factory, on one or two servers: the service db of docker-compose.yml."""
    return urlsplit(db.current_dsn()).hostname == "db"


def wake(s) -> bool:
    """Tell PostgreSQL, once after each of its starts, to count archive_timeout from now on."""
    global _told
    start, on = s.execute(text("SELECT pg_postmaster_start_time()::text, current_setting('archive_mode') <> 'off' AND current_setting('archive_timeout') <> '0'")).one()
    if start == _told:
        return False
    _told = start
    return bool(on) and bool(s.execute(text("SELECT pg_reload_conf()")).scalar())


def free(s) -> int:
    """Drop the place of a second server that is not there any more: the bytes of changes that were kept for it, or 0."""
    global _empty
    row = s.execute(text(
        "SELECT pg_wal_lsn_diff(pg_current_wal_lsn(), coalesce(restart_lsn, pg_current_wal_lsn()))::bigint FROM pg_replication_slots"
        " WHERE slot_name = :n AND NOT active AND current_setting('max_slot_wal_keep_size') = '-1'"), {"n": SLOT}).first()  # a primary has 10 GB there
    _empty = _empty + 1 if row else 0
    if not row or _empty < SURE:
        return 0
    _empty = 0
    s.execute(text("SELECT pg_drop_replication_slot(:n)"), {"n": SLOT})
    size = max(1, int(row[0]))
    mb = size / 1048576
    record(s, "IT Factory", "", "Place of a removed server freed", "database",
           f"PostgreSQL kept {mb / 1024:.1f} GB of changes for it" if mb >= 1024 else f"PostgreSQL kept {mb:.0f} MB of changes for it")
    return size


def tick() -> None:
    """Called every minute by the scheduler."""
    if not ours():
        return
    with db.session() as s:
        if s.execute(text("SELECT pg_is_in_recovery()")).scalar():
            return
        wake(s)
        size = free(s)
        s.commit()
    if size:
        log.warning("The place of a second server that is not there any more is freed: PostgreSQL kept %s bytes of changes for it", size)
