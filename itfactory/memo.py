"""2.6a: what many people ask and that seldom changes, made once: the components and the subnets of the state of a page.

200 people open the same 350 components and 300 subnets all day, and each page made them again. Now PostgreSQL is asked whether the
tables they come from changed since they were made (which transaction wrote each row, and where it is: read without the rows
themselves), and they are made again only then. The key holds everything else the answer depends on, such as what is hidden from this person.

What is given is shared by every request: **never change it**, copy it first. The tests check it (tests/conftest.py).
"""

import collections
import threading

from sqlalchemy import text

MOST = 64  # answers kept of each kind: people of the same teams share one
_made: dict[str, collections.OrderedDict] = {}
_of: list = [None]  # the database they come from
_lock = threading.Lock()
ROWS = "SELECT count(*)::text || ' ' || coalesce(sum(hashtextextended(x.xmin::text || x.ctid::text, 0)), 0)::text FROM {} x"


def version(s, tables: tuple[str, ...], settings: tuple[str, ...] = ()) -> tuple:
    """What tells that these tables did not change: it is another one after any change, saved or made in this session. settings: and the settings with these keys (% for any)."""
    parts = [f"({ROWS.format(t)})" for t in tables] + ([f"({ROWS.format('setting')} WHERE x.key LIKE ANY(:settings))"] if settings else [])  # noqa: S608  names written in this code
    return tuple(s.execute(text("SELECT " + ", ".join(parts)), {"settings": list(settings)} if settings else {}).one())  # noqa: S608


def once(s, what: str, key, tables: tuple[str, ...], make, settings: tuple[str, ...] = ()):
    """make(), or what it gave when it was last called with the same key and the same tables. Only to read."""
    s.flush()
    engine = s.get_bind().engine
    k = (key, version(s, tables, settings))
    with _lock:
        if _of[0] is not engine:
            _made.clear()
            _of[0] = engine
        kept = _made.setdefault(what, collections.OrderedDict())
        if k in kept:
            kept.move_to_end(k)
            return kept[k]
    out = make()
    with _lock:
        if _of[0] is engine:
            kept = _made.setdefault(what, collections.OrderedDict())
            kept[k] = out
            while len(kept) > MOST:
                kept.popitem(last=False)
    return out
