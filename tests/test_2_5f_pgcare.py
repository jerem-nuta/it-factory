"""2.5f: the place of a removed server, and the minute after a clean start. Both were seen on real servers on 19 December: removing the second server left
its replication slot on the primary, where PostgreSQL then kept every change until the disk is full, and the first changes after a restart waited up to
five minutes before they went to the bucket of Restore to any minute."""

import pathlib
import re
import shutil
import subprocess
from types import SimpleNamespace

import pytest
from conftest import URL, sql
from sqlalchemy import select, text
from sqlalchemy.engine import make_url

from itfactory import __main__ as cli
from itfactory import db, pgcare, replication
from itfactory.core import get_setting, put_setting
from itfactory.tables import Audit

HERE = pathlib.Path(__file__).resolve().parent.parent
NAME = "place_" + (make_url(URL).database or "")  # a slot is of the whole PostgreSQL, not of one database


def slots() -> list[str]:
    return [x[0] for x in sql("SELECT slot_name FROM pg_replication_slots WHERE slot_name = :n", n=NAME)]


@pytest.fixture
def place(monkeypatch):
    """The place of a second server, in the database of the tests."""
    monkeypatch.setattr(pgcare, "SLOT", NAME)
    monkeypatch.setattr(pgcare, "_empty", 0)
    with db.session() as s:
        if not s.execute(text("SELECT rolreplication OR rolsuper FROM pg_roles WHERE rolname = current_user")).scalar():
            pytest.skip("the test role may not make a replication slot (ALTER ROLE itfactory REPLICATION)")
        s.execute(text("SELECT pg_create_physical_replication_slot(:n, true)"), {"n": NAME})
        s.commit()
    yield
    with db.session() as s:
        s.execute(text("SELECT pg_drop_replication_slot(slot_name) FROM pg_replication_slots WHERE slot_name = :n"), {"n": NAME})
        s.commit()


def test_the_place_of_a_removed_server_goes_after_ten_minutes(place, monkeypatch):
    monkeypatch.setattr(pgcare, "ours", lambda: True)
    monkeypatch.setattr(pgcare, "wake", lambda s: False)
    for _ in range(pgcare.SURE - 1):
        pgcare.tick()
    assert slots() == [NAME]  # replica.sh makes it some seconds before the settings of a primary: not at once
    pgcare.tick()
    assert slots() == []
    with db.session() as s:
        a = s.scalars(select(Audit).where(Audit.action == "Place of a removed server freed")).one()
        assert re.fullmatch(r"PostgreSQL kept \d+ MB of changes for it", a.detail)
    pgcare.tick()


def test_a_place_that_comes_back_into_use_starts_the_count_again(place, monkeypatch):
    with db.session() as s:
        for _ in range(pgcare.SURE - 1):
            assert pgcare.free(s) == 0
        s.execute(text("SELECT pg_drop_replication_slot(:n)"), {"n": NAME})
        assert pgcare.free(s) == 0 and pgcare._empty == 0
        s.execute(text("SELECT pg_create_physical_replication_slot(:n, true)"), {"n": NAME})
        assert pgcare.free(s) == 0 and pgcare._empty == 1
        s.commit()
    assert slots() == [NAME]


def test_only_the_database_that_comes_with_it_factory(place, monkeypatch):
    monkeypatch.setattr(pgcare, "SURE", 1)
    pgcare.tick()  # the database of the tests is at 127.0.0.1: somebody's own PostgreSQL
    assert slots() == [NAME]
    monkeypatch.setattr(db, "current_dsn", lambda: "postgresql://itfactory:x@db:5432/itfactory")
    assert pgcare.ours() is True
    monkeypatch.setattr(db, "current_dsn", lambda: "postgresql://itfactory:x@10.0.0.11:5432,10.0.0.12:5432,10.0.0.13:5432/itfactory?target_session_attrs=read-write")
    assert pgcare.ours() is False  # under Patroni


def test_a_start_is_told_once_and_only_when_it_archives(monkeypatch):
    monkeypatch.setattr(pgcare, "_told", "")
    said, now = [], ["2026-12-19 05:49:22", True]

    def execute(q, *_):
        said.append(str(q))
        return SimpleNamespace(one=lambda: tuple(now), scalar=lambda: True)
    s = SimpleNamespace(execute=execute)
    assert pgcare.wake(s) is True and "pg_reload_conf" in said[-1]
    assert pgcare.wake(s) is False  # once for each start
    now[0] = "2026-12-19 09:00:00"
    assert pgcare.wake(s) is True
    now[:] = ["2026-12-20 01:00:00", False]
    n = len([x for x in said if "pg_reload_conf" in x])
    assert pgcare.wake(s) is False and len([x for x in said if "pg_reload_conf" in x]) == n
    with db.session() as real:
        pgcare._told = ""
        assert pgcare.wake(real) is False  # the PostgreSQL of the tests archives nothing: the question itself is right


def test_psql_never_gets_a_variable_in_c():
    """psql reads :'name' on its standard input and in a file, never in -c: there it is an error, which || true had hidden since 2.0."""
    bad = [f"{f.name}: {line.strip()[:120]}" for f in sorted((HERE / "scripts").glob("*.sh")) for line in f.read_text().splitlines()
           if re.search(r"""-c\s+["'][^"]*:'[a-z]""", line) and not line.lstrip().startswith("#")]
    assert bad == []


@pytest.mark.skipif(not shutil.which("psql"), reason="psql is not here")
def test_replica_sh_takes_the_place_out(place, tmp_path):
    """The words of scripts/replica.sh through the real psql."""
    src = (HERE / "scripts" / "replica.sh").read_text()
    free = "free_b() {" + src.split("\nfree_b() {")[1].split("\n}\n")[0] + "\n}\n"
    off = src.split("\noff() {")[1].split("\n}\n")[0]
    assert off.count("free_b") == 2 and off.index("wait_db") < off.rindex("free_b")  # after the database started without its port: server B is not there any more
    u = make_url(URL)
    (tmp_path / "t.sh").write_text(f'set -euo pipefail\nSLOT={NAME}\nsql() {{ psql -X -h {u.host} -p {u.port} -U {u.username} -d {u.database} -v ON_ERROR_STOP=1 -Atq "$@"; }}\n{free}free_b\nfree_b\n')
    r = subprocess.run([shutil.which("bash") or "/bin/bash", str(tmp_path / "t.sh")], env={"PATH": "/usr/bin:/bin:/usr/local/bin", "PGPASSWORD": u.password or ""},
                       capture_output=True, text=True, timeout=60)
    assert (r.returncode, r.stdout, r.stderr) == (0, "", "")
    assert slots() == []


def test_a_removed_server_is_forgotten():
    with db.session() as s:
        replication.heartbeat(s)
        put_setting(s, "copies", {**get_setting(s, "copies"), "itf-2": {"v": "2.5f", "seen": "2026-12-19T05:49:00+00:00", "since": ""}, "itf-3": {"v": "2.5f", "seen": "2026-12-19T05:49:00+00:00", "since": ""}})
        s.commit()
    cli.forget_server(SimpleNamespace(name="ITF-2"))
    cli.forget_server(SimpleNamespace(name="itf-9"))
    with db.session() as s:
        assert set(get_setting(s, "copies")) == {replication.me(), "itf-3"}


def test_a_server_removed_from_three_is_gone_from_patroni_too(tmp_path):
    """A stopped member stays in Patroni's list until its key in etcd ends (30 s): Remove waits for it, as real servers showed on 19 December."""
    from test_2_3b_ha3 import sh
    from test_2_5e_servers import KEYED, THREE

    (tmp_path / "ssh").mkdir()
    (tmp_path / "ssh" / "known_hosts").write_text(f"10.0.0.11 ssh-ed25519 {KEYED}\n")
    listed = ('pl() { n=$(cat plc 2> /dev/null || echo 0); n=$((n + 1)); echo $n > plc; if [ $n -le 2 ]; then echo \'[{"Member": "itf-1"}, {"Member": "itf-2"}]\';'
              ' else echo \'[{"Member": "itf-2"}]\'; fi; }; sleep() { :; }; forget() { echo "forget $1 after $(cat plc)" >> calls; };')
    r = sh(THREE + listed + "held() { true; }; remove itf-1", tmp_path)
    assert r.returncode == 0 and 'RESULT {"removed": "itf-1"}' in r.stdout, r.stdout + r.stderr
    assert "forget itf-1 after 4" in (tmp_path / "calls").read_text().splitlines()
    assert "Patroni still lists" not in r.stdout   # two readings found it, the third did not, the fourth is the last look
