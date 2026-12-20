"""2.6a: the readings that only compute, in processes of their own.

Python runs one thing at a time in a process, whatever the number of processors: with 200 people at once, the pages waited behind each other
while three processors of the server slept. The readings of app.PAGES, made of PostgreSQL and of the memory alone, go to a few processes
(ITFACTORY_PAGE_WORKERS: one less than the processors, 3 at most, 0 for none). Everything else stays in the first process: the changes, the
readings of the sources, the tasks, the passwords.

Each of these processes has the whole application and answers as the first one would: the same session, the same rights, the same limits. It
only gets the question (address, headers, who asks from where). When one dies, or before they are ready, the first process answers itself.
"""

import asyncio
import concurrent.futures
import logging
import multiprocessing
import os
import signal
import threading
import time

from . import config

log = logging.getLogger("itfactory")
CONNECTIONS = (1, 1)  # of PostgreSQL: those a process keeps, and those it may open on top
AGAIN = 30  # seconds before they are started again, after one died

_app = _loop = None  # in a page process


def workers() -> int:
    """How many: what ITFACTORY_PAGE_WORKERS says, else one less than the processors, 3 at most. None on a read-only server: its keys are in the memory of one process."""
    if config.READONLY:
        return 0
    said = os.environ.get("ITFACTORY_PAGE_WORKERS", "").strip()
    if said.isdigit():
        return min(16, int(said))
    cpus = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    return max(0, min(3, cpus - 1))


# ---------- in a page process

def _begin() -> None:
    """Once, when a page process starts."""
    global _app, _loop
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # the first process stops them
    os.environ["ITFACTORY_DB_POOL"], os.environ["ITFACTORY_DB_OVERFLOW"] = map(str, CONNECTIONS)
    from . import app, crypto, db
    crypto.box()
    db.connect()
    _app, _loop = app.create(pages=False), asyncio.new_event_loop()
    threading.Thread(target=_with_the_first, name="with-the-first", daemon=True).start()


def _with_the_first() -> None:
    """Ends with the first process, also when that one was killed and could not say it."""
    first = multiprocessing.parent_process()
    if first is not None:
        first.join()
        os._exit(0)


def _ready() -> bool:
    time.sleep(0.2)  # each process takes one of these, so that all of them are started
    return _app is not None


def _answer(scope: dict, host: str) -> tuple[int, list, bytes]:
    """The answer of the application to one GET: its status, its headers, its body."""
    config.HOST = host  # changed in General settings while it runs
    out: dict = {"status": 500, "headers": [], "body": []}

    async def receive() -> dict:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(m: dict) -> None:
        if m["type"] == "http.response.start":
            out["status"], out["headers"] = m["status"], [(bytes(k), bytes(v)) for k, v in m.get("headers", [])]
        elif m["type"] == "http.response.body":
            out["body"].append(m.get("body", b""))
    _loop.run_until_complete(_app(scope, receive, send))
    return out["status"], out["headers"], b"".join(out["body"])


# ---------- in the first process

class Pool:
    """The page processes."""

    def __init__(self):
        self.n, self.ready, self._pool, self._of, self._died = 0, False, None, None, 0.0
        self._lock = threading.Lock()

    def start(self, n: int | None = None) -> None:
        """Start them, away from what asks for it: the pages are answered here until they are ready."""
        from . import db
        n = workers() if n is None else n
        if n < 1:
            return
        with self._lock:
            if self._pool is not None:
                return
            pool = concurrent.futures.ProcessPoolExecutor(n, mp_context=multiprocessing.get_context("spawn"), initializer=_begin)
            self._pool, self._of = pool, db.db.engine

        def up() -> None:
            try:
                good = all(f.result(60) for f in [pool.submit(_ready) for _ in range(2 * n)])
            except Exception:  # noqa: BLE001  said, and the pages go on here
                log.exception("The page processes did not start: the pages are made by the first process")
                self._gone(pool)
                return
            with self._lock:
                if self._pool is pool:
                    self.n, self.ready = n, good
            log.info("%d page process%s ready", n, "es" if n > 1 else "")
        threading.Thread(target=up, name="page-processes", daemon=True).start()

    def stop(self) -> None:
        """Stop them."""
        with self._lock:
            pool, self._pool, self.ready = self._pool, None, False
        if pool is not None:
            pool.shutdown(wait=False, cancel_futures=True)

    def _gone(self, pool) -> None:
        with self._lock:
            if self._pool is not pool:
                return
            self._pool, self.ready, self._died = None, False, time.monotonic()
        pool.shutdown(wait=False, cancel_futures=True)

    def usable(self) -> bool:
        """They may answer now. After a move to another database, or when one died, they are started again."""
        from . import db
        from .core import moving
        if self._pool is None:
            if self.n and time.monotonic() - self._died > AGAIN:
                self.start(self.n)
            return False
        if self._of is not db.db.engine:
            self.stop()
            self.start(self.n or None)
            return False
        return self.ready and not moving.on

    async def ask(self, scope: dict) -> tuple[int, list, bytes] | None:
        """The answer of a page process; None when the first process must answer itself."""
        pool = self._pool
        if pool is None:
            return None
        given = {k: scope[k] for k in ("type", "http_version", "method", "scheme", "path", "raw_path", "query_string", "root_path", "headers", "client", "server") if k in scope}
        given |= {"asgi": {"version": "3.0"}, "headers": [(bytes(k), bytes(v)) for k, v in scope["headers"]]}
        try:
            return await asyncio.wrap_future(pool.submit(_answer, given, config.HOST))
        except (concurrent.futures.BrokenExecutor, RuntimeError):
            log.warning("A page process stopped: the pages are made by the first process, and they are started again in %d seconds", AGAIN)
            self._gone(pool)
        except Exception:  # noqa: BLE001  what failed there is tried here, where it is said as any other error
            log.exception("A page process could not answer %s", scope.get("path"))
        return None


pool = Pool()
