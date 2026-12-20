"""Runs the web server: HTTPS and HTTP together, in one process."""

import asyncio
import logging
import os
import signal
import ssl
import tempfile

import uvicorn
from sqlalchemy.exc import SQLAlchemyError

from . import __version__, app as web_app, config, crypto, db, pageproc, pki, tags
from .core import general, get_setting, secret_setting
from .routes import look
from .routes.settings import put_tls

log = logging.getLogger("itfactory")


def prepare() -> None:
    """Check the master key, then create or upgrade the tables.

    2.4b: a read-only server has no key and never changes the tables: its copy of the database is read as it streams, and its
    sign-ins, sessions and Activity go to its local database (readonly.py).
    """
    if config.READONLY:
        from . import readonly
        if not config.LOCAL_DATABASE_URL:
            raise RuntimeError("A read-only server needs ITFACTORY_LOCAL_DATABASE_URL: its own database for sign-ins and Activity (scripts/ha.sh readonly-add sets it).")
        engine = db.connect()
        local = readonly.prepare_local(config.LOCAL_DATABASE_URL)
        db.db.make.configure(bind=engine, binds=readonly.binds(local))
        readonly.guard(db.db.make)
        with db.session() as s:
            host = get_setting(s, "host", {}).get("name")
            if host:
                config.HOST = host
        return
    crypto.box()
    engine = db.connect()
    db.migrate(engine)
    db.check_key(engine)
    with db.session() as s:
        if look.first_texts(s):  # 2.5c: a new IT Factory: its sign-in page says it is a beta, and who may use it
            s.commit()
        if tags.at_start(s):  # 2.5c: the components there before: Nutanix, AHV, ESXi, VMware
            s.commit()
        host = get_setting(s, "host", {}).get("name")
        if host:  # The name changed in General settings wins over ITFACTORY_HOST
            config.HOST = host
        if config.TLS and not get_setting(s, "tls"):
            put_tls(s, *pki.self_signed(config.HOST), False)
            s.commit()


def new_context(cert: str, key: str) -> ssl.SSLContext:
    """HTTPS settings with one certificate. A new one is made for each certificate: changing an existing one could keep the old certificate too."""
    ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    # Python only reads certificates from files, so these exist for an instant, readable by nobody else.
    with tempfile.TemporaryDirectory() as folder:
        paths = []
        for name, text in (("c", cert), ("k", key)):
            path = os.path.join(folder, name)
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600), "w") as f:
                f.write(text)
            paths.append(path)
        ctx.load_cert_chain(*paths)
    return ctx


def _settings() -> tuple[dict, dict, str]:
    if config.READONLY:  # 2.4b: its own name and certificate, files on its disk (scripts/ha.sh readonly-add): no key needed
        with open(config.READONLY_TLS_CERT, encoding="ascii") as f, open(config.READONLY_TLS_KEY, encoding="ascii") as k:
            cert, key = f.read(), k.read()
        return {"mode": "https", "https": config.HTTPS_PORT}, {"id": "readonly:" + str(hash(cert)), "cert": cert, "exp": ""}, key
    with db.session() as s:
        tls = get_setting(s, "tls")
        return general(s), tls, secret_setting(s, "tls") if tls else ""


async def run(app=None) -> None:
    app = app or web_app.create()
    # An ingress in front of IT Factory says who the visitor is; on Docker nothing is, so nothing is trusted.
    proxy = {"proxy_headers": not config.TLS, "forwarded_allow_ips": "*" if not config.TLS else "127.0.0.1"}
    # 2.6a: a browser keeps its connection between two clicks (after 5 seconds, until 2.5g, each click began with a new TLS greeting)
    proxy["timeout_keep_alive"] = 75
    common = {"app": app, "host": "0.0.0.0", "log_config": None, "access_log": False, "server_header": False, "timeout_graceful_shutdown": 10, **proxy}  # noqa: S104  in its container; Docker and the firewall decide what reaches it
    servers = [uvicorn.Server(uvicorn.Config(port=config.LISTEN_HTTP, **common))]
    current, loaded = None, ""  # the HTTPS settings with the certificate now in use

    def apply() -> None:
        nonlocal current, loaded
        g, tls, key = _settings()
        # On Docker the real port is the one in .env, even if another one was already chosen in General settings.
        port = config.HTTPS_PORT if config.PLATFORM == "docker" else g["https"]
        web_app.redirect_to["https"] = port if config.TLS and g["mode"] == "https" else None
        if config.TLS and tls.get("id") and tls["id"] != loaded:
            fresh = new_context(tls["cert"], key)
            current, loaded = fresh, tls["id"]
            log.info("HTTPS certificate loaded, valid until %s", tls.get("exp"))

    apply()
    if config.TLS:
        first = current

        def choose(connection, _name, _context) -> None:
            connection.context = current  # each new visitor gets the certificate now in use

        first.sni_callback = choose
        servers.append(uvicorn.Server(uvicorn.Config(port=config.LISTEN_HTTPS, ssl_context_factory=lambda *_: first, **common)))
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)

    async def follow() -> None:
        """A new certificate or a change from HTTP to HTTPS applies within seconds, without a restart."""
        while not stop.is_set():
            try:
                await asyncio.wait_for(stop.wait(), 3)
            except TimeoutError:
                try:
                    await asyncio.to_thread(apply)
                except (SQLAlchemyError, crypto.KeyProblem, ssl.SSLError, OSError) as e:
                    log.warning("Settings not read: %s", e)
        for server in servers:
            server.should_exit = True
        pageproc.pool.stop()

    for server in servers:
        server.capture_signals = _no_signals  # both servers stop together, from follow()
    log.info("IT Factory %s is ready: HTTP on %s%s", __version__, config.LISTEN_HTTP, f", HTTPS on {config.LISTEN_HTTPS}" if config.TLS else "")
    await asyncio.gather(follow(), *(server.serve() for server in servers))


class _no_signals:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    prepare()
    if config.READONLY:  # 2.4b: nothing that changes runs on a read-only server; it asks for its keys and reports
        from . import readonly
        readonly.start()
        asyncio.run(run())
        return
    from . import aside, hoststats, relay, scanner, tasks
    with db.session() as s:
        aside.start(s)
        s.commit()
    if other := aside.behind(tries=3):  # 2.5f: with two servers, the other one took the work: this one shows where IT Factory is, and nothing else
        log.warning("%s has the work of IT Factory: this server steps aside", other.get("name"))
        aside.wait()
        asyncio.run(run(aside.create(other)))
        return
    aside.loop()
    tasks.sweep(mine=True)  # what this server ran before it stopped: repaired, or taken over
    scanner.scheduler()  # Automatic scans, when an admin turns them on
    relay.loop()  # requests for this server's updater, wherever they were asked
    pageproc.pool.start()  # 2.6a: the pages, on the other processors
    hoststats.loop()  # 2.3: CPU, memory, disks, this container and the database, every 10 seconds
    asyncio.run(run())
