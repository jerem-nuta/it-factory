"""2.3b: Deployment and recovery: the servers of IT Factory, the moving address, and what happens if one is lost.

Maintenance admins only. The page asks; the updater of this server (the one that holds the moving address and served the
page) does the work with scripts/ha.sh, from its fixed list. A typed password and the servers' key cross over as one-shot
files in config.SECRETS_DIR (tmpfs), read once by ha.sh: never in the database, a task, Activity or a status file.

The servers' key (it-factory-servers, ed25519) is made here and kept sealed in the setting "ha_key"; a maintenance admin
may show it (Activity). A new key waits in "ha_key_new" until the updater has put it on every server.
"""

import base64
import hashlib
import ipaddress
import os
import re
import secrets

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select, text

from ..answer import APIRouter
from .. import aside, config, dbmove, pki, relay, tasks
from ..core import Ctx, Stop, get_setting, maint, put_setting, secret_setting
from ..tables import ReadonlyAsk, ReadonlyServer, Setting, Task, now
from . import settings, updates

router = APIRouter()
KEY, NEW_KEY, JOBS, DRILL = "ha_key", "ha_key_new", "ha_jobs", "ha_drill"
NAME = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
SITE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 .,()'-]{0,59}$")
FP = re.compile(r"^SHA256:[A-Za-z0-9+/]{43}$")
JOB = re.compile(r"^[a-f0-9]{16}$")
QUICK = {"hostkey", "check-key"}  # they may run while another op runs
WORDS = {"key-install": ("Servers' key installed", "Servers' key not installed"), "add": ("Server added", "Server not added"),
         "add-two": ("Two servers added", "Two servers not added"),
         "to-external": ("Every server moved to your PostgreSQL", "Every server not moved to your PostgreSQL"),
         "remove": ("Server removed", "Server not removed"), "primary": ("Primary changed", "Primary not changed"),
         "check-key": ("Servers' key checked", "Servers' key checked"),
         "readonly-add": ("Read-only server added", "Read-only server not added"), "readonly-remove": ("Read-only server removed", "Read-only server not removed"),
         "drill": ("Failover drill done", "Failover drill not done"), "rejoin": ("Server back", "Server not back"),  # 2.5f
         # 2.5f: Restore to any minute (routes/pitr.py)
         "pitr-on": ("Restore to any minute turned on", "Restore to any minute not turned on"), "pitr-off": ("Restore to any minute turned off", "Restore to any minute not turned off"),
         "pitr-backup": ("Backup made in the bucket", "Backup not made in the bucket"), "pitr-restore": ("Minute restored, beside the database", "Minute not restored"),
         "pitr-keep": ("Restored minute kept as a backup file", "Restored minute not kept"), "pitr-switch": ("Everyone on a restored minute", "No switch to the restored minute"),
         "pitr-drop": ("Restored minute dropped", "Restored minute not dropped")}
DNS = re.compile(r"^(?=.{1,253}$)[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$")


def _hello() -> dict:
    return updates._read("updater.json", {})


def can_ask() -> str:
    """Why the updater of this server cannot take an op now, or ""."""
    if not updates.ready():
        return "The updater is not installed on this server: see Maintenance, Updates."
    h = _hello()
    try:
        old = int(str(h.get("updater", "0"))) < 3
    except ValueError:
        old = True
    if old or not h.get("secrets"):
        return "The updater of this server is older than 2.3b: run sudo bash scripts/install-updater.sh again, then sudo docker compose up -d."
    if not os.access(config.SECRETS_DIR, os.W_OK):
        return f"IT Factory cannot write in {config.SECRETS_DIR}: run sudo bash scripts/install-updater.sh again, then sudo docker compose up -d."
    return ""


def fingerprint(pub: str) -> str:
    """SHA256:… of an OpenSSH public key, as ssh-keygen -l says it."""
    blob = base64.b64decode(pub.split()[1])
    return "SHA256:" + base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("=")


EXTERNAL_ADD = "The servers use your PostgreSQL: another one is installed as in DEPLOYMENT.md, 5.5 (the same DATABASE_URL and master key)."


def _mode() -> str:
    """The mode of the servers: patroni once Add two servers ended well (three servers, scenario 3), else empty."""
    return str((_hello().get("ha") or {}).get("mode") or "")


def _servers(c: Ctx | None = None) -> list[dict]:
    servers = (_hello().get("ha") or {}).get("servers") or []
    servers = servers or [{"name": tasks.me(), "ip": "", "site": "", "role": "primary", "added": "", "alone": True}]
    return _live(c, servers) if c is not None and _mode() == "patroni" else servers


def _live(c: Ctx, servers: list[dict]) -> list[dict]:
    """2.3b, three servers: the roles now, from PostgreSQL itself (Patroni changes them by itself).

    The leader is the server IT Factory's connection reached (its address takes the one that takes changes); the
    others are known from pg_stat_replication there (pg_monitor). A server that copies nothing now is "down".
    """
    try:
        leader = c.s.execute(text("SELECT host(inet_server_addr())")).scalar()
        rows = c.s.execute(text("SELECT host(client_addr), sync_state FROM pg_stat_replication WHERE state = 'streaming'")).all()
    except Exception:  # noqa: BLE001  not reachable now: the roles of the list
        c.s.rollback()
        return servers
    copies = {str(ip): str(st) for ip, st in rows if ip}
    for x in servers:
        if x.get("role") == "joining":
            continue
        ip = x.get("ip")
        x["role"] = "primary" if ip == leader else "sync" if copies.get(ip) in ("sync", "quorum") else "replica" if ip in copies else "down"
    return servers


def _lag(c: Ctx) -> dict:
    """How far behind each replica is, in bytes, from the primary's database (pg_monitor or the owner of the built-in one)."""
    try:
        rows = c.s.execute(text("SELECT host(client_addr), state, pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn) FROM pg_stat_replication")).all()
    except Exception:  # noqa: BLE001  not allowed, or not PostgreSQL 10+: no lag shown
        c.s.rollback()
        return {}
    return {str(ip): {"state": st, "bytes": int(b or 0)} for ip, st, b in rows if ip}


def _ends(c: Ctx) -> None:
    """Each op that ended since: once in Activity; a new key that is installed becomes the servers' key."""
    jobs = get_setting(c.s, JOBS)
    changed = False
    for job, j in jobs.items():
        if j.get("logged"):
            continue
        st = relay.status(c.s, job) or {}
        if st.get("state") not in ("done", "failed"):
            continue
        ok = st["state"] == "done"
        if j["op"] == "key-install":
            new = get_setting(c.s, NEW_KEY)
            if ok and new.get("pub"):
                put_setting(c.s, KEY, new, secret_setting(c.s, NEW_KEY))
            if (row := c.s.get(Setting, NEW_KEY)) is not None:
                c.s.delete(row)
        if j["op"] in WORDS:
            args = j.get("args") or []
            target = args[1] if j["op"] == "add" and len(args) > 1 else f"{args[1]}, {args[5]}" if j["op"] == "add-two" and len(args) > 5 else args[0] if args else ""
            said = ", ".join(args[0:1] + args[2:3]) if j["op"] == "add" else f"{args[0]}, {args[2]}; {args[4]}, {args[6]}" if j["op"] == "add-two" and len(args) > 6 else ""
            if j["op"] == "drill" and ok and isinstance(d := (st.get("result") or {}).get("drill"), dict):  # 2.5f: the last one stays on the page
                put_setting(c.s, DRILL, d)
                target, said = str(d.get("next", "")), drill_words(d)
            detail = said + ("" if ok else (" " if said else "") + str(st.get("error", ""))[:300])
            c.audit(WORDS[j["op"]][0 if ok else 1], target, detail.strip())
        j["logged"], changed = True, True
    if changed:
        put_setting(c.s, JOBS, jobs)
        c.s.commit()


def drill_words(d: dict) -> str:
    """itf-2 took over from itf-1 in 27 seconds. Nothing was lost."""
    gone = int(d.get("gone", -1))
    return (f"{d.get('next')} took over from {d.get('lost')} in {d.get('seconds')} seconds. "
            + ("Nothing was lost." if gone == 0 else f"The last {gone / 5:.1f} seconds of changes were lost." if gone > 0 else "What was lost could not be read.")
            + (f" {d['note']}" if d.get("note") else ""))


def _busy(c: Ctx) -> Task | None:
    return c.s.scalar(select(Task).where(Task.kind == "ha", Task.state.in_(("queued", "running"))).order_by(Task.started.desc()).limit(1))


def _ask(c: Ctx, op: str, args: list[str], title: str, secret: str | None = None, ext: str = "pw", more: dict[str, str] | None = None) -> str:
    """Hand one op to the updater of this server. A secret goes in a one-shot file, never in the request (more: others, by ending)."""
    why = can_ask()
    if why:
        raise Stop(503, why)
    if op not in QUICK and (x := _busy(c)) is not None and x.args and (x.args.get("request") or {}).get("op") not in QUICK:
        raise Stop(409, f"{x.title} is running: wait for its end (Running tasks).")
    job = secrets.token_hex(8)
    for end, value in (({ext: secret} if secret is not None else {}) | (more or {})).items():
        fd = os.open(os.path.join(config.SECRETS_DIR, f"{job}.{end}"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(value)
    relay.ask(c.s, tasks.me(), "ha", job, {"id": job, "action": "ha", "op": op, "args": args, "by": c.me}, title, c.me, c.name)
    jobs = get_setting(c.s, JOBS)
    put_setting(c.s, JOBS, {**dict(list(jobs.items())[-29:]), job: {"op": op, "args": args, "by": c.me, "logged": op == "hostkey"}})
    return job


def _back(ip: str) -> str:
    """2.5f: the old primary after a failover, as it answers now.

    "aside" (it stepped aside, and waits for Bring it back), "running" (it did not see yet that the other one has the work: a matter of seconds),
    "stopped" (its machine answers, IT Factory does not run there), or "" (nothing answers).
    """
    d = aside.seen(ip)
    return "" if d is None else {"stepped aside": "aside", "ok": "running"}.get(d.get("status", ""), "stopped")


def view(c: Ctx) -> dict:
    """What the page shows."""
    _ends(c)
    h = _hello()
    servers, k, new, lag = _servers(c), get_setting(c.s, KEY), get_setting(c.s, NEW_KEY), _lag(c)
    vip = h.get("vip") or {}
    for x in servers:
        if x.get("ip") in lag:
            x["lag"] = lag[x["ip"]]
        if not _mode() and (x["role"] == "down" or (x["role"] == "replica" and x["ip"] not in lag)):
            x["away"], x["back"] = True, _back(x["ip"])
    holder = (aside.seen(vip["address"]) or {}).get("server", "") if vip.get("address") and len(servers) > 1 else ""  # 2.5f: who answers on the moving address
    n = len([x for x in servers if not x.get("alone")])
    running = _busy(c)
    jobs = get_setting(c.s, JOBS)
    last = [{"id": j, "op": v["op"], "args": v.get("args", []), "state": (relay.status(c.s, j) or {}).get("state", "waiting")} for j, v in list(jobs.items())[-8:]]
    return {"ready": not can_ask(), "why": can_ask(), "here": tasks.me(), "vip": vip, "holder": holder, "servers": servers, "readonly": _readonly(c),
            "scenario": 4 if _mode() == "external" else 3 if _mode() == "patroni" else 1 if n < 2 else 2, "user": "sysadmin", "origin": str(h.get("origin") or "")[:300],
            "key": {x: k.get(x) for x in ("pub", "fp", "at", "by")} if k.get("pub") else None, "newKey": bool(new.get("pub")),
            "running": {"id": running.id, "title": running.title} if running else None, "jobs": last,
            "drill": (d := get_setting(c.s, DRILL)) and {**d, "words": drill_words(d)}}


def _readonly(c: Ctx) -> dict:
    """2.4b: the read-only servers, what each said last, and the asks waiting for a maintenance admin."""
    from .. import keys as keys_, readonly
    out = []
    for x in c.s.scalars(select(ReadonlyServer).order_by(ReadonlyServer.name)):
        st = (x.meta or {}).get("status") or {}
        out.append({"name": x.name, "ip": x.address, "site": (x.meta or {}).get("site", ""), "dns": (x.meta or {}).get("dns", ""), "auto": bool((x.meta or {}).get("auto")),
                    "status": st, "left": readonly.seconds_left(st), "alarm": readonly.alarm_of(x.name, st)})
    asks = [{"id": a.id, "server": a.server, "at": a.at.isoformat(timespec="seconds"), "fp": a.fp, "from": a.pub.get("from", ""), "why": a.pub.get("why", ""),
             "version": a.pub.get("version", ""), "address": next((x["ip"] for x in out if x["name"] == a.server), "")}
            for a in c.s.scalars(select(ReadonlyAsk).where(ReadonlyAsk.state == "wait").order_by(ReadonlyAsk.at))]
    return {"servers": out, "asks": asks, "vault": bool(keys_.state(c.s).get("on"))}


@router.get("/api/ha")
def ha(c: Ctx = Depends(maint)):
    """Deployment and recovery: GET /api/ha. Maintenance admins only."""
    return view(c)


@router.post("/api/ha/key")
def make_key(c: Ctx = Depends(maint)):
    """Make the servers' key, or a new one: POST /api/ha/key. Maintenance admins only.

    It is sealed here, then the updater puts it root-only on this server and, when servers were added, replaces the old
    one on each after checking the new one there. Activity: "Servers' key made", then "Servers' key installed".
    """
    private, pub = pki.ssh_key("ed25519", "it-factory-servers")
    fp = fingerprint(pub)
    job = _ask(c, "key-install", [], "Install the servers' key", secret=private, ext="key")
    put_setting(c.s, NEW_KEY, {"pub": pub, "fp": fp, "at": now().isoformat(timespec="seconds"), "by": c.name or c.me}, private)
    c.audit("Servers' key made", "it-factory-servers", fp)
    c.s.commit()
    return {"id": job, **view(c)}


@router.post("/api/ha/key/show")
def show_key(c: Ctx = Depends(maint)):
    """The private servers' key, to keep it or to reach a server by hand: POST /api/ha/key/show. Activity: "Servers' key shown"."""
    k = get_setting(c.s, KEY)
    if not k.get("pub"):
        raise Stop(404, "There is no servers' key yet.")
    c.audit("Servers' key shown", "it-factory-servers", k.get("fp", ""))
    c.s.commit()
    return {"private": secret_setting(c.s, KEY), "pub": k["pub"]}


class HostIn(BaseModel):
    """What the browser sends to POST /api/ha/hostkey."""
    ip: str = Field(max_length=15)


def _ip(ip: str) -> str:
    try:
        return str(ipaddress.IPv4Address(ip.strip()))
    except ValueError:
        raise Stop(400, f"{ip[:15]} is not an IPv4 address.") from None


@router.post("/api/ha/hostkey")
def hostkey(body: HostIn, c: Ctx = Depends(maint)):
    """Read the host key of a new server, for the person to compare with its console: POST /api/ha/hostkey."""
    ip = _ip(body.ip)
    job = _ask(c, "hostkey", [ip], f"Read the host key of {ip}")
    c.s.commit()
    return {"id": job}


class ServerIn(BaseModel):
    """What the browser sends to POST /api/ha/servers. The password is used once by the updater and kept nowhere."""
    ip: str = Field(max_length=15)
    name: str = Field(max_length=32)
    site: str = Field("", max_length=60)
    fp: str = Field(max_length=60)
    password: str = Field(min_length=1, max_length=1000)


def _one(ip: str, name: str, site: str, fp: str, who: str = "") -> list[str]:
    """One new server's address, name, site and host key, checked as ha.sh checks them (who: its name, with two)."""
    ip, name, site = _ip(ip), name.strip(), site.strip() or "Other site"
    if not NAME.match(name):
        raise Stop(400, "The name: small letters, digits and dashes, such as itf-2.")
    if not SITE.match(site):
        raise Stop(400, "The site: letters, digits, spaces and . , ( ) ' - only, such as Lyon DC2.")
    if not FP.match(fp):
        raise Stop(400, f"{who}: read its host key first, and compare it with the console of the VM." if who else "Read its host key first, and compare it with the console of the VM.")
    return [ip, name, site, fp]


@router.post("/api/ha/servers")
def add_server(body: ServerIn, c: Ctx = Depends(maint)):
    """Add one server, a streaming replica (scenario 2): POST /api/ha/servers. Maintenance admins only.

    With three servers (Patroni), it adds the third one back after one was removed. Activity: "Server being added", then
    "Server added" or "Server not added" with the reason.
    """
    ip, name, site, _fp = _one(body.ip, body.name, body.site, body.fp)
    if not get_setting(c.s, KEY).get("pub"):
        raise Stop(409, "Make the servers' key first.")
    servers = [x for x in _servers() if not x.get("alone")]
    if _mode() == "external":
        raise Stop(409, EXTERNAL_ADD)
    if half := next((x["name"] for x in servers if x["role"] == "joining" and (_mode() or x["name"] != name)), None):  # 2.5e: an earlier try stopped halfway
        raise Stop(409, f"{half} did not finish joining. Remove it first, then add a server.")
    servers = [x for x in servers if x["role"] != "joining"]  # the same one again, with two servers: it starts again from the first step
    if _mode() == "patroni":
        if len(servers) >= 3:
            raise Stop(409, "There are three servers already.")
        if any(x["name"] == name or x["ip"] == ip for x in servers):
            raise Stop(409, f"{name} or {ip} is one of the servers already.")
        job = _ask(c, "add", [ip, name, site, body.fp], f"Add {name} ({ip}) to the three servers", secret=body.password)
        c.audit("Server being added", name, f"{ip}, {site}")
        c.s.commit()
        return {"id": job, **view(c)}
    if len(servers) >= 2:
        raise Stop(409, "There are two servers already. A third one comes with Add two servers (Patroni and etcd).")
    if any(x["name"] == name or x["ip"] == ip for x in servers):
        raise Stop(409, f"{name} or {ip} is one of the servers already.")
    job = _ask(c, "add", [ip, name, site, body.fp], f"Add {name} ({ip})", secret=body.password)
    c.audit("Server being added", name, f"{ip}, {site}")
    c.s.commit()
    return {"id": job, **view(c)}


class ReadonlyIn(BaseModel):
    """What the browser sends to POST /api/ha/readonly. The password is used once by the updater and kept nowhere."""
    ip: str = Field(max_length=15)
    name: str = Field(max_length=32)
    site: str = Field("", max_length=60)
    fp: str = Field(max_length=60)
    dns: str = Field(max_length=253)
    auto: bool = False  # let the primary open its inventory by itself after a restart (never the vault)
    password: str = Field(min_length=1, max_length=1000)


@router.post("/api/ha/readonly")
def add_readonly(body: ReadonlyIn, c: Ctx = Depends(maint)):
    """2.4b: Add a read-only server: POST /api/ha/readonly. Maintenance admins only.

    A full IT Factory on its own VM, any subnet, with a live copy of the database and every change refused; no key on its disk.
    Only once the vault has its own key (Maintenance, Keys). Activity: "Read-only server being added", then "Read-only server
    added" or "Read-only server not added" with the reason.
    """
    from .. import keys as keys_
    ip, name, site, fp = _one(body.ip, body.name, body.site, body.fp)
    dns = body.dns.strip().lower()
    if not DNS.match(dns):
        raise Stop(400, "Its own name for people: a DNS name such as mirror-1.emeagso2026.local, never the moving address's.")
    if not keys_.state(c.s).get("on"):
        raise Stop(409, "Give the vault its own key first (Maintenance, Keys): a read-only server never gets a key file, only keys sealed for its memory.")
    if not get_setting(c.s, KEY).get("pub"):
        raise Stop(409, "Make the servers' key first.")
    if _mode() in ("external", "patroni"):
        raise Stop(409, "In 2.4b a read-only server copies the built-in database of one or two servers. With three servers or your own PostgreSQL, it comes once tried on the check cluster (ROADMAP).")
    if any(x["name"] == name or x.get("ip") == ip for x in _servers()) or c.s.scalars(select(ReadonlyServer).where(ReadonlyServer.name == name)).first():
        raise Stop(409, f"{name} or {ip} is one of the servers already.")
    job = _ask(c, "readonly-add", [ip, name, site, fp, dns, "yes" if body.auto else "no"], f"Add the read-only server {name} ({ip})", secret=body.password,
               more={"by": c.name or c.me})
    c.audit("Read-only server being added", name, f"{ip}, {site or 'Other site'}, {dns}")
    c.s.commit()
    return {"id": job, **view(c)}


class ConfirmIn(BaseModel):
    """What the browser sends to POST /api/ha/readonly/{name}/remove: the name, typed to confirm."""
    confirm: str = Field(max_length=32)


@router.post("/api/ha/readonly/{name}/remove")
def remove_readonly(name: str, body: ConfirmIn, c: Ctx = Depends(maint)):
    """2.4b: Remove a read-only server: POST /api/ha/readonly/{name}/remove. Its VM is not deleted. Maintenance admins only."""
    if c.s.scalars(select(ReadonlyServer).where(ReadonlyServer.name == name)).first() is None:
        raise Stop(404, f"There is no read-only server called {name}.")
    if body.confirm.strip() != name:
        raise Stop(400, f"Type {name} to confirm.")
    job = _ask(c, "readonly-remove", [name], f"Remove the read-only server {name}", more={"by": c.name or c.me})
    c.audit("Read-only server removal asked", name)
    c.s.commit()
    return {"id": job, **view(c)}


class OneIn(BaseModel):
    """One of the two servers of POST /api/ha/servers/two."""
    ip: str = Field(max_length=15)
    name: str = Field(max_length=32)
    site: str = Field("", max_length=60)
    fp: str = Field(max_length=60)


class TwoIn(BaseModel):
    """What the browser sends to POST /api/ha/servers/two. The passwords are used once by the updater and kept nowhere."""
    servers: list[OneIn] = Field(min_length=2, max_length=2)
    password: str = Field(min_length=1, max_length=1000)
    password2: str = Field("", max_length=1000)  # the second server's, when it is not the same


@router.post("/api/ha/servers/two")
def add_two(body: TwoIn, c: Ctx = Depends(maint)):
    """Add two servers: three servers with PostgreSQL under Patroni and etcd (scenario 3): POST /api/ha/servers/two.

    From one server only (or again, with the two an earlier try left as "joining"). The database moves into Patroni
    during a short stop. Activity: "Servers being added", then "Two servers added" or "Two servers not added".
    """
    a, b = (_one(x.ip, x.name, x.site, x.fp, who=x.name.strip()[:32] or "a server") for x in body.servers)
    if a[0] == b[0] or a[1] == b[1]:
        raise Stop(400, "The two servers need an address and a name each.")
    if not get_setting(c.s, KEY).get("pub"):
        raise Stop(409, "Make the servers' key first.")
    if _mode() == "patroni":
        raise Stop(409, "Three servers run already.")
    if _mode() == "external":
        raise Stop(409, EXTERNAL_ADD)
    for x in _servers():
        if x.get("alone") or x["role"] == "primary" or (x["name"] in (a[1], b[1]) and x["role"] == "joining"):
            continue
        raise Stop(409, "Add two servers starts from one server. With two, remove the replica first: its VM can be one of the two.")
    if any(x.get("ip") in (a[0], b[0]) for x in _servers() if x["role"] == "primary"):
        raise Stop(409, "That address is this server's.")
    job = _ask(c, "add-two", [*a, *b], f"Add {a[1]} and {b[1]}: three servers", secret=body.password,
               more={"pw2": body.password2} if body.password2 else None)
    c.audit("Servers being added", f"{a[1]}, {b[1]}", f"{a[0]}, {a[2]}; {b[0]}, {b[2]}")
    c.s.commit()
    return {"id": job, **view(c)}


@router.post("/api/ha/external")
def to_external(body: settings.Target, c: Ctx = Depends(maint)):
    """Every server on your own PostgreSQL: POST /api/ha/external. Maintenance admins only.

    Maintenance, Database sends it instead of Move everything when there are several servers: the new database is
    checked here, then the updater of this server stops IT Factory on every server, copies, and switches them all
    (ha.sh to-external). Its address, with its password, goes as a one-shot file. Activity: "Database move asked, every
    server", then "Every server moved to your PostgreSQL" or "Every server not moved to your PostgreSQL".
    """
    if len([x for x in _servers() if not x.get("alone")]) < 2:
        raise Stop(409, "With one server, use Move everything.")
    if _mode() == "external":
        raise Stop(409, "The servers use your PostgreSQL already.")
    dsn = settings._dsn(c, body)
    if not all(x["ok"] for x in dbmove.check(dsn, body.enc != "none")):
        raise Stop(400, "This server is not ready. Check it again.")
    job = _ask(c, "to-external", [], "Every server on your PostgreSQL", secret=dsn, ext="dsn")
    c.audit("Database move asked, every server", f"{body.host}:{body.port}/{body.name}")
    c.s.commit()
    return {"id": job}


def _known(name: str, c: Ctx | None = None) -> dict:
    x = next((x for x in _servers(c) if x["name"] == name and not x.get("alone")), None)
    if x is None:
        raise Stop(404, f"There is no server called {name[:32]}.")
    return x


@router.post("/api/ha/servers/{name}/primary")
def make_primary(name: str, c: Ctx = Depends(maint)):
    """Make a replica the primary, a planned switchover: POST /api/ha/servers/{name}/primary. Maintenance admins only."""
    x = _known(name, c)
    if _mode() == "patroni":
        if x["role"] != "sync":
            raise Stop(409, f"Only the synchronous standby has every change now, and {name} is not it: wait, or choose it.")
    elif x["role"] != "replica":
        raise Stop(409, f"{name} is not a replica now.")
    job = _ask(c, "primary", [name], f"Make {name} the primary")
    c.audit("Primary change asked", name)
    c.s.commit()
    return {"id": job, **view(c)}


@router.post("/api/ha/servers/{name}/rejoin")
def bring_back(name: str, c: Ctx = Depends(maint)):
    """2.5f: Bring it back, after a failover: POST /api/ha/servers/{name}/rejoin. Maintenance admins only.

    The old primary follows this server from now on (scripts/ha.sh rejoin): its IT Factory stops, its own database of before is kept in a file there,
    then it gets a live copy of this one and waits behind it for the moving address. The same for a replica that was away for too long to catch up.
    Activity: "Server asked back", then "Server back" or "Server not back" with the reason.
    """
    x = _known(name, c)
    if _mode():
        raise Stop(409, f"{name} works again by itself as soon as it is back." if _mode() == "external" else f"With three servers, {name} follows the others by itself as soon as it is back.")
    if x["role"] != "down" and (x["role"] != "replica" or x["ip"] in _lag(c)):
        raise Stop(409, f"{name} did not leave: there is nothing to bring back.")
    job = _ask(c, "rejoin", [name], f"Bring {name} back")
    c.audit("Server asked back", name, x.get("ip", ""))
    c.s.commit()
    return {"id": job, **view(c)}


class DrillIn(BaseModel):
    """What the browser sends to POST /api/ha/drill: the word, typed to confirm."""
    confirm: str = Field("", max_length=20)


@router.post("/api/ha/drill")
def drill(body: DrillIn, c: Ctx = Depends(maint)):
    """2.5f: the failover drill: POST /api/ha/drill. Maintenance admins only.

    The server whose database takes changes is stopped at once, as if its VM were lost; the other one takes over; the time and what was lost
    are measured (itfactory/drill.py); the stopped one comes back as a replica. Activity: "Failover drill asked", then "Failover drill done"
    with the time and what was lost, or "Failover drill not done" with the reason.
    """
    servers = [x for x in _servers(c) if not x.get("alone")]
    if _mode() == "external":
        raise Stop(409, "The servers use your PostgreSQL: its failover is yours to try.")
    if len([x for x in servers if x["role"] in ("primary", "replica", "sync")]) < 2:
        raise Stop(409, "The drill needs a second server that follows.")
    if body.confirm.strip().lower() != "drill":
        raise Stop(400, "Type drill to confirm.")
    job = _ask(c, "drill", [], "Failover drill")
    c.audit("Failover drill asked", ", ".join(x["name"] for x in servers))
    c.s.commit()
    return {"id": job, **view(c)}


class RemoveIn(BaseModel):
    """What the browser sends to POST /api/ha/servers/{name}/remove: the name, typed to confirm."""
    confirm: str = Field(max_length=32)


@router.post("/api/ha/servers/{name}/remove")
def remove_server(name: str, body: RemoveIn, c: Ctx = Depends(maint)):
    """Remove a server: POST /api/ha/servers/{name}/remove. Its VM is not deleted. Maintenance admins only."""
    x = _known(name, c)
    if body.confirm.strip() != name:
        raise Stop(400, f"Type {name} to confirm.")
    if x["role"] == "primary":
        raise Stop(409, f"{name} is the primary. Make another server the primary first.")
    if _mode() == "external" and name == tasks.me():
        raise Stop(409, f"{name} runs this page: on {name}, sudo systemctl stop keepalived sends the moving address to another server, then remove {name} from there.")
    job = _ask(c, "remove", [name], f"Remove {name}")
    c.audit("Server removal asked", name)
    c.s.commit()
    return {"id": job, **view(c)}


@router.post("/api/ha/check-key")
def check_key(c: Ctx = Depends(maint)):
    """Check the servers' key on every server: POST /api/ha/check-key. Maintenance admins only."""
    job = _ask(c, "check-key", [], "Check the servers' key on every server")
    c.s.commit()
    return {"id": job}


@router.get("/api/ha/jobs/{job_id}")
def job(job_id: str, c: Ctx = Depends(maint)):
    """One op: GET /api/ha/jobs/{job_id}. Maintenance admins only."""
    if not JOB.match(job_id) or job_id not in get_setting(c.s, JOBS):
        raise Stop(404, "There is no such job.")
    _ends(c)
    st = relay.status(c.s, job_id) or {"id": job_id, "state": "waiting"}
    return {k: v for k, v in st.items() if k in ("id", "op", "state", "steps", "lines", "fingerprint", "result", "error", "started", "ended", "startedAt", "endedAt")}
