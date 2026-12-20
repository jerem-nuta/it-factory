"""2.6a: the VMs of every cluster, as the last readings kept them, held in the memory of this process.

The VMs of a cluster are one setting (prism.vms_key): a reading writes them all at once, every few hours, and most pages read them all:
the dependency map, Backups, Disaster recovery, Storage, Security, Clean up. With 10,000 VMs, reading and parsing them took 130 to 200 ms
of every request. Now each request asks PostgreSQL only which lists changed (the transaction that wrote each row), and reads those.

What is given here is shared by every request: **never change it**. Copy a VM before adding something to it. The tests check it
(tests/conftest.py). A session that has written something keeps what it reads to itself: the others must not see it before it is saved.
"""

import threading

from sqlalchemy import func, literal_column, select

from .tables import Setting

# The row as PostgreSQL knows it: the transaction that wrote it, and its place. Both change at each write, and are read without the value.
MARK = literal_column("setting.xmin::text || ' ' || setting.ctid::text")
WROTE = func.pg_current_xact_id_if_assigned().isnot(None)


class Kept:
    """The VMs of one cluster: the setting itself, and its VMs with their reference ("v:<cluster>:<id>")."""
    __slots__ = ("mark", "value", "rows")

    def __init__(self, cluster: str, mark: str, value: dict):
        self.mark, self.value = mark, value or {}
        self.rows = [(f"v:{cluster}:{v.get('id') or v['n']}", v) for v in self.value.get("vms") or []]

    @property
    def vms(self) -> list[dict]:
        """The VMs, in the order of the reading (by name)."""
        return self.value.get("vms") or []

    @property
    def at(self) -> str:
        """When they were read."""
        return str(self.value.get("at") or "")


_kept: dict[str, Kept] = {}
_of: list = [None]  # the database they come from: another one (Administration, Database) begins with nothing
_lock = threading.Lock()


def every(s) -> dict[str, Kept]:
    """The id of each cluster -> its VMs. Only to read."""
    engine = s.get_bind(Setting).engine
    marks, mine = {}, False
    for key, mark, wrote in s.execute(select(Setting.key, MARK, WROTE).where(Setting.key.like("vms:%")).order_by(Setting.key)):
        marks[key[4:]], mine = mark, wrote
    out = _known(engine, marks)
    if len(out) < len(marks):
        if mine:
            out |= _read(s, [k for k in marks if k not in out])
        else:
            with _lock:  # one request reads what changed, the others wait for it and find it
                out = _known(engine, marks)
                fresh = _read(s, [k for k in marks if k not in out]) if len(out) < len(marks) else {}
                if _of[0] is not engine:
                    _kept.clear()
                    _of[0] = engine
                _kept.update(fresh)
                out |= fresh
    if not mine and len(_kept) > len(marks):  # a cluster deleted from Components: its VMs leave the memory too
        with _lock:
            for k in [k for k in _kept if k not in marks and _of[0] is engine]:
                del _kept[k]
    return {k: out[k] for k in marks if k in out}


def _known(engine, marks: dict[str, str]) -> dict[str, Kept]:
    if _of[0] is not engine:
        return {}
    return {k: x for k, m in marks.items() if (x := _kept.get(k)) is not None and x.mark == m}


def _read(s, ids: list[str]) -> dict[str, Kept]:
    rows = s.execute(select(Setting.key, MARK, Setting.value).where(Setting.key.in_([f"vms:{i}" for i in ids])))
    return {key[4:]: Kept(key[4:], mark, value) for key, mark, value in rows}


def one(s, cluster: str) -> Kept:
    """The VMs of one cluster; an empty list when it was never read. Only to read."""
    return every(s).get(cluster) or Kept(cluster, "", {})
