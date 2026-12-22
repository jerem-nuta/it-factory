"""The web application."""
import asyncio

import importlib
import logging
import pathlib
import pkgutil

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse, Response
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError, TimeoutError as PoolTimeout

from . import __version__, aside, config, crypto, db, pageproc, routes, tasks, webfiles
from .core import Stop
from .net import Refused

log = logging.getLogger("itfactory")
STATIC = pathlib.Path(__file__).parent / "static"

HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; connect-src 'self'; "
                               "base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin", "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

# 2.6a: the readings made of PostgreSQL and of the memory alone
PAGES = ("/api/state", "/api/map/", "/api/vms", "/api/clusters/", "/api/storage", "/api/backups", "/api/dr", "/api/security/map", "/api/security/find", "/api/business", "/api/tasks")
LOCKED_OK = ("/api/readonly/here", "/api/public")  # 2.4b: what a locked read-only server answers

def _given(status: int, headers: list, body: bytes) -> Response:
    """What a page process answered, as it is."""
    r = Response(body, status_code=status)
    r.raw_headers = [(k, v) for k, v in headers if k.lower() != b"content-length"] + [(b"content-length", str(len(body)).encode())]
    return r


# Set by serve.py from the settings: None, or the port people use for HTTPS.
redirect_to: dict = {"https": None}


def create(pages: bool = True) -> FastAPI:
    """The whole application. pages: the readings that only compute may go to the page processes (pageproc.py); in one of them, they do not."""
    app = FastAPI(title="IT Factory", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)

    # A queue at the door. A request takes its database connection in one step and does its work in a second step,
    # and each step needs a free thread. Without a limit, a crowd of new requests can take every thread while
    # waiting for connections that are held by requests waiting for a thread, and nothing moves any more.
    # So only a few requests work at once (fewer than the connections); the others wait here, holding nothing.
    # 2.6a: the readings that only compute (PAGES) share one processor: a few at a time, they are all sooner done than 20 at once. The others
    # may wait for a Prism Central or a directory: they keep their own places, so that they never hold up the pages.
    gates = {"sign-in": asyncio.Semaphore(10), "work": asyncio.Semaphore(20), "pages": asyncio.Semaphore(config.PAGES_AT_ONCE)}

    @app.middleware("http")
    async def queue(request, call_next):
        path = request.url.path
        if not path.startswith(("/api/", "/sso/")) or path == "/api/public":
            return await call_next(request)
        if pages and request.method == "GET" and path.startswith(PAGES) and pageproc.pool.usable():
            out = await pageproc.pool.ask(request.scope)  # 2.6a: they wait for a free process there, and hold nothing here
            if out is not None:
                return _given(*out)
        async with gates["sign-in" if path.startswith(("/api/login", "/sso/")) else "pages" if request.method == "GET" and path.startswith(PAGES) else "work"]:
            return await call_next(request)
    for part in sorted(pkgutil.iter_modules(routes.__path__), key=lambda m: m.name):
        module = importlib.import_module(f"{routes.__name__}.{part.name}")
        if hasattr(module, "router"):
            app.include_router(module.router)

    @app.middleware("http")
    async def locked(request: Request, call_next):
        """2.4b: a locked read-only server answers only its locked page, until its keys come."""
        path = request.url.path
        if config.READONLY and not crypto.is_open() and path.startswith(("/api/", "/sso/")) and not path.startswith(LOCKED_OK):
            return JSONResponse({"error": f"{config.READONLY_NAME or 'This read-only server'} is locked: a maintenance admin opens it from the primary.", "locked": True},
                                status_code=423, headers={"Cache-Control": "no-store"})
        return await call_next(request)

    @app.middleware("http")
    async def every_answer(request: Request, call_next):
        port = redirect_to["https"]
        if port and request.url.scheme == "http" and request.url.path != "/health":
            host = request.headers.get("host", config.HOST).rpartition(":")[0] if ":" in request.headers.get("host", "").rpartition("]")[2] else request.headers.get("host", config.HOST)
            query = f"?{request.url.query}" if request.url.query else ""
            return RedirectResponse(f"https://{host}{'' if str(port) == '443' else f':{port}'}{request.url.path}{query}", status_code=308)
        out = await call_next(request)
        for k, v in HEADERS.items():
            out.headers.setdefault(k, v)
        if request.url.path.startswith(("/api", "/sso")):
            if not (request.url.path.startswith("/api/icon/") and request.method == "GET" and out.status_code == 200):  # 2.6j: an icon is no secret, and its address changes with it
                out.headers["Cache-Control"] = "no-store"
        return out

    @app.exception_handler(Stop)
    async def stopped(_, e: Stop):
        return JSONResponse({"error": e.message, **e.more}, status_code=e.status)

    @app.exception_handler(Refused)
    async def refused(_, e: Refused):
        return JSONResponse({"error": str(e)}, status_code=400)

    @app.exception_handler(RequestValidationError)
    async def invalid(_, e: RequestValidationError):
        return JSONResponse({"error": invalid_words(e.errors()[0] if e.errors() else {}, e.body)}, status_code=400)

    @app.exception_handler(crypto.KeyProblem)
    async def key_problem(_, e: crypto.KeyProblem):
        if config.READONLY:  # 2.4b: the vault of a read-only server closed, or a limit of its keeper: said, not an error
            log.warning("%s", e)
            return JSONResponse({"error": str(e)}, status_code=423)
        log.error("%s", e)
        return JSONResponse({"error": str(e)}, status_code=500)

    @app.exception_handler(IntegrityError)
    async def conflict(_, e: IntegrityError):
        log.warning("Conflict: %s", e.orig)
        return JSONResponse({"error": "Someone else changed this at the same time. Try again."}, status_code=409)

    @app.exception_handler(PoolTimeout)
    async def busy(_, e: PoolTimeout):
        log.warning("Busy: no free database connection")
        return JSONResponse({"error": "IT Factory is busy. Try again in a moment."}, status_code=503)

    @app.exception_handler(DBAPIError)
    async def database_down(_, e: DBAPIError):
        log.error("Database: %s", e.orig)
        return JSONResponse({"error": "The database does not answer. Try again in a moment."}, status_code=503)

    @app.exception_handler(HTTPException)
    async def other(_, e: HTTPException):
        return JSONResponse({"error": "Nothing here." if e.status_code == 404 else str(e.detail)}, status_code=e.status_code)

    @app.get("/health")
    def health(n: str = ""):
        """For Docker, HAProxy and Keepalived.

        2.3: a database that is read-only (a standby, or a Patroni replica) is not healthy: the moving address must go
        to a server whose database takes changes. 2.5f: with n, 32 characters, the other one of two servers asks whose turn
        it is, and gets an answer signed with the master key (aside.py).
        """
        try:
            with db.session() as s:
                ro = s.execute(text("SELECT pg_is_in_recovery() OR current_setting('transaction_read_only') = 'on'")).scalar()
                turn = aside.asked(s, n) if n and not ro and not config.READONLY else {}
        except Exception:
            return JSONResponse({"status": "database not available"}, status_code=503)
        if config.READONLY:  # 2.4b: a read-only server answers its own health: its copy answers; locked or not is said
            return {"status": "ok", "version": __version__, "server": tasks.me(), "readonly": True, "locked": not crypto.is_open()}
        if ro:
            return JSONResponse({"status": "database is read-only", "version": __version__, "server": tasks.me()}, status_code=503)
        return {"status": "ok", "version": __version__, "server": tasks.me(), **turn}

    @app.get("/")
    def home(request: Request):
        return webfiles.answer(STATIC, "index.html", request.headers)

    @app.get("/static/{name:path}")
    def static(name: str, request: Request):
        """2.5g: a file of the interface: compressed, and kept by the browser for good when its name carries its hash (webfiles.py)."""
        return webfiles.answer(STATIC, name, request.headers)

    app.add_middleware(webfiles.ApiGzip)  # 2.5g: the outermost: what a reading of the API answers, compressed
    return app


WORDS = {"nodes": "", "ctls": "", "net": "network", "nics": "NIC", "access": "access", "ips": "address", "headers": "header", "steps": "step", "fields": "field"}
SECRET = ("password", "secret", "key", "token", "pem", "pfx", "cert")


def invalid_words(err: dict, body) -> str:
    """A refused value, in words: where it is (a node by its name, then network 1, NIC 2, port), why, and the value.

    1.x said only "This value is not valid: port.", which did not tell which of 26 changes was refused. A value that
    may be a secret is never repeated.
    """
    loc = [x for x in err.get("loc", []) if x != "body"]
    parts, node = [], body
    for i, x in enumerate(loc):
        nxt = node[x] if isinstance(node, dict) and isinstance(x, str) and x in node else node[x] if isinstance(node, list) and isinstance(x, int) and x < len(node) else None
        if isinstance(x, int):
            name = next((nxt[k] for k in ("name", "nic", "label") if isinstance(nxt, dict) and isinstance(nxt.get(k), str) and nxt[k].strip()), "")
            word = WORDS.get(str(loc[i - 1]), str(loc[i - 1])) if i else ""
            parts.append(name or (f"{word} {x + 1}".strip() if word else f"item {x + 1}"))
        elif i + 1 < len(loc) and isinstance(loc[i + 1], int):
            pass  # the list name is said with its index, or by the name of the item
        else:
            parts.append(str(x))
        node = nxt
    where = ", ".join(p for p in parts if p) or "a value"
    msg = str(err.get("msg", "")).replace("Input should be ", "it should be ").replace("String should have ", "it should have ").replace("Value error, ", "")
    value = err.get("input")
    shown = ""
    if isinstance(value, (str, int, float)) and not isinstance(value, bool) and not any(s in where.lower() for s in SECRET):
        shown = f' ("{str(value)[:60]}")'
    return f"This value is not valid: {where}" + (f": {msg}" if msg else "") + shown + "."
