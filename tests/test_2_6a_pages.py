"""2.6a: the readings that only compute, answered by processes of their own (itfactory/pageproc.py)."""

import os
import signal
import time

import pytest
from conftest import Browser, audit

from itfactory import app, config, core, db, pageproc, state
from itfactory.tables import Element


def wait_for(f, seconds=40):
    end = time.monotonic() + seconds
    while not f() and time.monotonic() < end:
        time.sleep(0.05)
    return f()


@pytest.fixture
def pool(monkeypatch):
    """One page process, as on a server of two processors."""
    p = pageproc.Pool()
    monkeypatch.setattr(pageproc, "pool", p)
    p.start(1)
    assert wait_for(lambda: p.ready)
    yield p
    p.stop()


def pids(p):
    return list(p._pool._processes)


def test_the_same_answer_from_a_page_process(pool, admin, user, anyone, monkeypatch):
    with db.session() as s:
        s.add_all([Element(name="sw-1", kind="Switch", ips=["10.1.1.1"]), Element(name="hidden-1", kind="Switch", restricted=True)])
        s.commit()
    here = {}
    with monkeypatch.context() as m:
        m.setattr(pool, "ready", False)  # answered here first
        for who, b in (("admin", admin), ("user", user)):
            here[who] = {path: b.get(path).json() for path in ("/api/state", "/api/map/world", "/api/storage", "/api/vms", "/api/dr", "/api/backups", "/api/vms/find?q=sw")}
    monkeypatch.setattr(state, "build", lambda c: {"made": "here"})
    for who, b in (("admin", admin), ("user", user)):
        for path, was in here[who].items():
            r = b.get(path)
            assert r.status_code == 200 and r.json() == was, path  # not {"made": "here"}: a page process made it
            assert r.headers["cache-control"] == "no-store" and r.headers["content-security-policy"] == app.HEADERS["Content-Security-Policy"]
    assert [e["name"] for e in user.get("/api/state").json()["elements"]] == ["sw-1"]  # the rights are the same there
    assert anyone.get("/api/state").status_code == 401
    assert user.get("/api/clusters/none/vms").status_code == 404
    r = admin.get("/api/state", headers={"Accept-Encoding": "gzip"})
    assert r.headers["content-encoding"] == "gzip" and r.json() == here["admin"]["/api/state"]
    # a change is made by the first process, and the next reading there has it
    assert admin.put("/api/me/prefs", json={"prefs": {"view": "v"}}).status_code in (200, 400, 422)
    with db.session() as s:
        s.add(Element(name="sw-2", kind="Switch"))
        s.commit()
    assert "sw-2" in [e["name"] for e in user.get("/api/state").json()["elements"]]
    assert user.post("/api/logout").status_code == 200 and user.get("/api/state").status_code == 401  # signed out there too


def test_one_that_dies_is_started_again_and_nobody_waits(pool, admin, monkeypatch, caplog):
    monkeypatch.setattr(pageproc, "AGAIN", 0)
    assert admin.get("/api/state").status_code == 200
    old = pids(pool)
    os.kill(old[0], signal.SIGKILL)
    for _ in range(3):
        assert admin.get("/api/state").status_code == 200  # the first process answers
    assert "A page process stopped" in caplog.text
    assert wait_for(lambda: admin.get("/api/tasks").status_code == 200 and pool.ready)
    assert pids(pool) != old and admin.get("/api/state").status_code == 200


def test_not_while_moving_to_another_database_and_again_after(pool, admin, monkeypatch):
    monkeypatch.setattr(core.moving, "on", True)
    assert not pool.usable()
    assert admin.get("/api/state").json()["maint"]["on"] is True  # said by the first process, which moves
    monkeypatch.setattr(core.moving, "on", False)
    assert pool.usable()
    old = pids(pool)
    db.switch_to(config.DATABASE_URL)  # another connection: they begin again on it
    assert not pool.usable()
    assert admin.get("/api/state").status_code == 200
    assert wait_for(lambda: pool.usable())
    assert pids(pool) != old


def test_how_many(monkeypatch):
    monkeypatch.setattr(os, "sched_getaffinity", lambda _: set(range(4)), raising=False)
    monkeypatch.delenv("ITFACTORY_PAGE_WORKERS", raising=False)
    assert pageproc.workers() == 3
    monkeypatch.setattr(os, "sched_getaffinity", lambda _: {0}, raising=False)
    assert pageproc.workers() == 0  # one processor: nothing to gain
    for said, n in (("0", 0), ("2", 2), ("99", 16), ("many", 0)):
        monkeypatch.setenv("ITFACTORY_PAGE_WORKERS", said)
        assert pageproc.workers() == n
    monkeypatch.setenv("ITFACTORY_PAGE_WORKERS", "3")
    monkeypatch.setattr(config, "READONLY", True)
    assert pageproc.workers() == 0


def test_the_connections_to_postgresql_stay_the_same(monkeypatch):
    monkeypatch.setenv("ITFACTORY_PAGE_WORKERS", "3")
    monkeypatch.setenv("ITFACTORY_DB_POOL", "10")
    monkeypatch.setenv("ITFACTORY_DB_OVERFLOW", "15")
    assert db.pool_sizes() == (10, 15) and db.own_pool() == (10, 9) and 10 + 9 + 3 * sum(pageproc.CONNECTIONS) == 25
    monkeypatch.setenv("ITFACTORY_DB_OVERFLOW", "2")
    assert db.own_pool() == (10, 0)


def test_none_started_the_pages_are_made_here(admin):
    p = pageproc.Pool()
    p.start(0)
    assert not p.usable() and p._pool is None
    assert Browser().get("/api/public").status_code == 200 and admin.get("/api/state").status_code == 200
    assert any("Signed in" in x for x in audit())
