"""2.5f: with two servers, the one whose work the other took over steps aside.

A failover (scripts/standby.sh failover, or the drill) makes the replica the primary. When the VM of the old primary comes back, and Nutanix starts a
lost VM again by itself, its IT Factory starts too, on its database of before: two servers would take changes and run their schedules. So the work has a
turn, a number kept in the database, and in a file of its server: it goes up when IT Factory starts on a database that was promoted since. Each of the two
servers asks the other one's turn, before its first schedule and then every ten seconds, and the one with the lower turn steps aside: every page says where
IT Factory is now, /health says no, so that the moving address stays away, no schedule runs and nothing is written. It stays so after a restart, even when
the other one does not answer, until Bring it back on the page of the other one makes it follow again (scripts/ha.sh rejoin), or until someone gives it the
work back because the other one is lost for good (python -m itfactory take-work).

The answer is signed with the master key, which only the servers of IT Factory have: nobody else can make one step aside. With three servers, or your own
PostgreSQL, the servers share one database: none of this runs.
"""

import html
import http.client
import json
import logging
import os
import re
import secrets
import signal
import threading
import time

from sqlalchemy import text

from . import __version__, config, crypto, db, tasks
from .core import get_setting, put_setting, record

log = logging.getLogger("itfactory")
EVERY = 10  # seconds between two looks at the other server
KEY, ASIDE = "turn", "aside"  # settings: {"n", "timeline"}, and who took the work: {"name", "ip", "turn", "since"}
NONCE = re.compile(r"^[a-f0-9]{32}$")


def _hello() -> dict:
    """What the updater of this server last said: its addresses, the servers of IT Factory."""
    try:
        with open(os.path.join(config.UPDATES_DIR, "updater.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def others() -> list[dict]:
    """The other server of two; nothing with one server, with three (Patroni), or with your own PostgreSQL."""
    h = _hello()
    ha, ips = h.get("ha") or {}, set(h.get("ips") or [])
    sv = [x for x in ha.get("servers") or [] if isinstance(x, dict) and x.get("ip") and x.get("role") != "joining"]
    if ha.get("mode") or not any(x["ip"] in ips for x in sv):
        return []
    return [x for x in sv if x["ip"] not in ips]


# ---------- the turn

def _file() -> str:
    return os.path.join(config.DATA_DIR, "turn")


def _kept() -> int:
    """The turn this server last had, apart from its database: a restored backup brings back an older one."""
    try:
        with open(_file(), encoding="ascii") as f:
            return int(f.read(20))
    except (OSError, ValueError):
        return 0


def _keep(n: int) -> None:
    try:
        with open(_file() + ".part", "w", encoding="ascii") as f:
            f.write(str(n))
        os.replace(_file() + ".part", _file())
    except OSError:
        log.warning("The turn of this server is not kept in %s", config.DATA_DIR)


def turn(s) -> int:
    """The turn of this server: how many times the work came to its database, or the one it had before an older backup was restored."""
    return max(int(get_setting(s, KEY, {"n": 0}).get("n") or 0), _kept())


def start(s) -> None:
    """At each start, on a database that takes changes: the turn goes up when it was promoted since the last one (PostgreSQL's timeline changed)."""
    if (_hello().get("ha") or {}).get("mode"):
        return
    tl = s.execute(text("SELECT CASE WHEN pg_is_in_recovery() THEN '' ELSE substr(pg_walfile_name(pg_current_wal_lsn()), 1, 8) END")).scalar()
    if not tl:
        return
    was = get_setting(s, KEY, {"n": 0, "timeline": ""})
    now = {"n": turn(s) + (1 if was.get("timeline") and was["timeline"] != tl else 0), "timeline": tl}
    if now != was:
        put_setting(s, KEY, now)
    _keep(now["n"])


def _proof(server: str, n: int, nonce: str) -> str:
    return crypto.box().token_hash(f"aside|{server}|{n}|{nonce}")


def asked(s, nonce: str) -> dict:
    """What /health adds when another server asks (?n=, 32 characters of its own): the turn, signed."""
    if not NONCE.match(nonce or "") or not crypto.is_open():
        return {}
    n = turn(s)
    return {"turn": n, "proof": _proof(tasks.me(), n, nonce)}


def ask(ip: str, timeout: float = 3) -> dict | None:
    """The answer of another server: {"status", "server", "version", "turn"}; the turn only when the answer is signed with the master key.

    {} when its machine answers and IT Factory does not run there. None when nothing answers.
    """
    nonce = secrets.token_hex(16)
    try:
        c = http.client.HTTPConnection(ip, int(config.HTTP_PORT), timeout=timeout)
        c.request("GET", f"/health?n={nonce}")
        d = json.loads(c.getresponse().read(4000))
    except (ConnectionRefusedError, ValueError):
        return {}
    except (OSError, http.client.HTTPException):
        return None
    if not isinstance(d, dict):
        return {}
    said = {k: str(d.get(k, ""))[:64] for k in ("status", "server", "version")}
    n = d.get("turn")
    signed = isinstance(n, int) and secrets.compare_digest(str(d.get("proof", "")), _proof(said["server"], n, nonce))
    return {**said, "turn": n} if signed else said


SEEN: dict[str, tuple[float, dict | None]] = {}


def seen(ip: str) -> dict | None:
    """What a server answered within the last five seconds, for the page, which asks often: one that is lost takes a second to say nothing."""
    at, d = SEEN.get(ip, (0.0, None))
    if time.monotonic() - at > 5 or not at:
        d = ask(ip, timeout=1)
        SEEN[ip] = (time.monotonic(), d)
    return d


# ---------- which of the two has the work

def _took(s) -> dict:
    """Who took the work of this server, as it is kept here.

    It counts as long as that turn is above this server's own: this database is the older one, whether the other server answers or not. A backup of
    that time, restored later, does not count.
    """
    was = get_setting(s, ASIDE)
    return was if int(was.get("turn") or 0) > turn(s) else {}


def behind(tries: int = 1) -> dict:
    """The other server when it has the work, else {}. It is kept in this database, which nothing else writes from then on."""
    for x in others():
        d = None
        for i in range(tries):
            d = ask(x["ip"])
            if d is not None or i + 1 == tries:  # its machine answers: no need to ask again
                break
            time.sleep(1)
        with db.session() as s:
            if d and d["status"] == "ok" and d.get("turn", -1) > turn(s):
                was = _took(s)
                now = {"name": str(x.get("name", "")), "ip": x["ip"], "turn": d["turn"], "since": was.get("since") or tasks.now().isoformat(timespec="seconds")}
                if now != was:
                    put_setting(s, ASIDE, now)
                    if not was:
                        record(s, "IT Factory", "", "Stepped aside", tasks.me(), f"{now['name']} has the work")
                    s.commit()
                return now
    with db.session() as s:
        return _took(s)


def take(s) -> dict:
    """The other server is lost for good: this one takes the work back, with its own data. If the other one comes back, it steps aside."""
    was = _took(s)
    if not was:
        return {}
    n = int(was["turn"]) + 1
    put_setting(s, KEY, {**get_setting(s, KEY, {"n": 0, "timeline": ""}), "n": n})
    put_setting(s, ASIDE, {})
    _keep(n)
    record(s, "IT Factory", "", "Took the work back", tasks.me(), f"{was.get('name', '')} is lost; what was changed there since {was.get('since', '')[:16]} is not here")
    return was


# ---------- while IT Factory runs, and while it is aside

def _watch(look) -> None:
    """Every ten seconds, until look says that this server changes side: IT Factory ends, and Docker starts it again at once (serve.main chooses)."""
    def run() -> None:
        while True:
            time.sleep(EVERY)
            try:
                why = look()
            except Exception:  # noqa: BLE001  a look that fails says nothing: the next one is in ten seconds
                log.exception("The other server could not be looked at")
                continue
            if why:
                log.warning("%s", why)
                os.kill(os.getpid(), signal.SIGTERM)
                return
    threading.Thread(target=run, name="aside", daemon=True).start()


def loop() -> None:
    """While IT Factory runs here."""
    _watch(lambda: (d := behind()) and f"{d['name']} took the work of this server: IT Factory stops here, and steps aside")


def wait() -> None:
    """While this server is aside."""
    _watch(lambda: "" if behind() else "This server does not have to step aside any more: IT Factory starts here")


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>IT Factory is on another server</title></head>
<body style="margin: 0; min-height: 100vh; display: flex; align-items: center; justify-content: center; background: #f3f8f7; color: #10201f; font: 17px/1.5 system-ui, sans-serif">
<main style="max-width: 640px; margin: 24px; padding: 28px; border: 1px solid #d5e4e2; border-radius: 16px; background: #fff">
<h1 style="margin: 0 0 12px; font-size: 26px">IT Factory is on {other} now</h1>
<p style="margin: 0 0 12px">{other} took the work of {me} on {since}. Nothing runs and nothing can be changed here, so that the two never hold different data.</p>
<p style="margin: 0 0 12px"><a href="{url}" style="color: #0f5c56; font-weight: 600">Open IT Factory</a></p>
<p style="margin: 0; color: #4f6563">For a maintenance admin: Deployment and recovery, <b>Bring {me} back</b> makes it follow {other}.</p>
</main></body></html>"""


def create(d: dict):
    """The application of a server that stepped aside: one page, and /health that says no."""
    from fastapi.responses import HTMLResponse, JSONResponse
    from starlette.applications import Starlette
    from starlette.routing import Route

    def health(request):
        out = {"status": "stepped aside", "version": __version__, "server": tasks.me(), "work": str(d.get("name", ""))}
        with db.session() as s:
            return JSONResponse({**out, **asked(s, request.query_params.get("n", ""))}, status_code=503)

    def page(request):
        host = re.sub(r"[^A-Za-z0-9.-]", "", config.HOST or "")
        at = html.escape(str(d.get("since", ""))[:16].replace("T", " at "))
        body = PAGE.format(other=html.escape(str(d.get("name", "")) or "the other server"), me=html.escape(tasks.me()), since=at, url=f"https://{host}" if host else "/")
        return HTMLResponse(body, status_code=503, headers={"Cache-Control": "no-store", "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'"})

    return Starlette(routes=[Route("/health", health), Route("/{rest:path}", page, methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"])])
