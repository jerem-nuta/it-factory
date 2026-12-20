"""2.6a: the VMs of every cluster, as the last readings kept them, held in the memory of this process.

The VMs of a cluster are one setting (prism.vms_key): a reading writes them all at once, every few hours, and most pages read them all:
the dependency map, Backups, Disaster recovery, Storage, Security, Clean up. With 10,000 VMs, reading and parsing them took 130 to 200 ms
of every request. Now each request asks PostgreSQL only which lists changed (the transaction that wrote each row), and reads those.

What is given here is shared by every request: **never change it**. Copy a VM before adding something to it. The tests check it
(tests/conftest.py). A session that has written something keeps what it reads to itself: the others must not see it before it is saved.
"""

import functools
import threading

from sqlalchemy import func, literal_column, select

from .tables import Setting

# The row as PostgreSQL knows it: the transaction that wrote it, and its place. Both change at each write, and are read without the value.
MARK = literal_column("setting.xmin::text || ' ' || setting.ctid::text")
WROTE = func.pg_current_xact_id_if_assigned().isnot(None)


@functools.lru_cache(8192)
def login_of(x: str) -> str:
    r"""The login part of a name: jeremie.moreau of EXAMPLE\\jeremie.moreau, jeremie.moreau@lab.example or jeremie.moreau."""
    return str(x or "").strip().lower().rpartition("\\")[2].partition("@")[0]


class Kept:
    """The VMs of one cluster: the setting itself, and its VMs with their reference ("v:<cluster>:<id>")."""
    __slots__ = ("mark", "value", "rows", "_words", "_who", "_ips", "_names", "_low")

    def __init__(self, cluster: str, mark: str, value: dict):
        self.mark, self.value = mark, value or {}
        self.rows = [(f"v:{cluster}:{v.get('id') or v['n']}", v) for v in self.value.get("vms") or []]
        self._words: list[str] | None = None
        self._who: tuple[dict, dict] | None = None
        self._ips: set[str] | None = None
        self._names: dict[str, int] | None = None
        self._low: list[str] | None = None

    @property
    def vms(self) -> list[dict]:
        """The VMs, in the order of the reading (by name)."""
        return self.value.get("vms") or []

    def of(self, login: str, teams) -> list[dict]:
        """The VMs whose owner has this login, or whose project has the name of one of these teams (small letters), in their order."""
        if self._who is None:
            owner, project = {}, {}
            for i, v in enumerate(self.vms):
                owner.setdefault(login_of(v.get("o", "")), []).append(i)
                project.setdefault(str(v.get("pj") or "").lower(), []).append(i)
            self._who = (owner, project)
        hit = set(self._who[0].get(login, ())) if login else set()
        for t in teams:
            hit.update(self._who[1].get(t, ()))
        return [self.vms[i] for i in sorted(hit)]

    def has_ip(self, a: str) -> bool:
        """One of its VMs has this address."""
        if self._ips is None:
            self._ips = {str(x) for v in self.vms for x in v.get("ips") or []}
        return a in self._ips

    def called(self, name: str) -> int:
        """How many of its VMs have this name (small letters)."""
        if self._names is None:
            self._names = {}
            for v in self.vms:
                self._names[v["n"].lower()] = self._names.get(v["n"].lower(), 0) + 1
        return self._names.get(name, 0)

    @property
    def low(self) -> list[str]:
        """The name of each VM in small letters, to sort by."""
        if self._low is None:
            self._low = [v["n"].lower() for v in self.vms]
        return self._low

    @property
    def words(self) -> list[str]:
        """What a search looks in, for each VM: its name, addresses, owner, project, system and subnets. Made at the first search."""
        if self._words is None:
            self._words = ["\n".join([v["n"], *map(str, v.get("ips") or []), str(v.get("o") or ""), str(v.get("pj") or ""), *(v.get("ost") or []),
                                      *(f"{x.get('name', '')} {x.get('cidr', '')}" for x in v.get("subs") or [])]).lower() for v in self.vms]
        return self._words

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
