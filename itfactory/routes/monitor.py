"""Administration, Logs and monitoring: sign-ins, syslog, and the numbers that Prometheus reads at /metrics."""

import datetime as dt
import pathlib
import secrets
import threading
import time

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from fastapi import Depends, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from ..answer import APIRouter
from .. import __version__, config, crypto, db, flows, hoststats, syslog, tasks, web
from ..core import EMERGENCY, MFA_RULES, Ctx, Stop, admin, get_setting, paused_names, put_setting, rules, secret_setting
from ..tables import Audit, Directory, LibraryFile, Person, PersonCode, Session, SignInCount, now

router = APIRouter()
DASHBOARD = pathlib.Path(__file__).resolve().parent.parent / "monitoring" / "grafana-dashboard.json"
SIGNED_IN, REFUSED = ("Signed in", "Emergency sign-in"), ("Sign-in refused",)
PROVIDERS = ("SAML", "OpenID Connect")
WAY_NAMES = {"ad": "Active Directory", "ldap": "LDAP", "saml": "SAML", "oidc": "OpenID Connect", "emergency": "Emergency account"}


def _monitor(s) -> dict:
    return get_setting(s, "monitor", {"on": False, "hash": "", "made": ""})


def _open_sessions(s) -> dict[str, int]:
    idle = dt.timedelta(minutes=int(rules(s)["idle"]))
    late = now() - dt.timedelta(hours=config.SESSION_MAX_HOURS)
    out: dict[str, int] = {}
    for person in s.scalars(select(Session.person).where(Session.used > now() - idle, Session.created > late)):
        out[person] = out.get(person, 0) + 1
    return out


def _last_ok(s) -> dict[str, SignInCount]:
    last: dict[str, SignInCount] = {}
    for row in s.scalars(select(SignInCount).where(SignInCount.result == "ok")):
        if row.person not in last or row.last > last[row.person].last:
            last[row.person] = row
    return last


@router.get("/api/monitor")
def overview(period: str = "day", c: Ctx = Depends(admin)):
    """Overview: GET /api/monitor. Admins only."""
    s = c.s
    day = period != "week"
    local = dt.datetime.now().astimezone()
    if day:
        start = local.replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=23)
        slots = [start + dt.timedelta(hours=i) for i in range(24)]
    else:
        start = local.replace(hour=0, minute=0, second=0, microsecond=0) - dt.timedelta(days=6)
        slots = [start + dt.timedelta(days=i) for i in range(7)]
    bars = [{"at": x.isoformat(), "ok": 0, "no": 0} for x in slots]
    refused: dict[str, int] = {}
    emergency = 0
    for at, action, who in s.execute(select(Audit.at, Audit.action, Audit.who).where(Audit.at >= start, Audit.action.in_(SIGNED_IN + REFUSED))):
        at = at.astimezone(local.tzinfo)
        i = int((at - start).total_seconds() // (3600 if day else 86400))
        if not 0 <= i < len(bars):
            continue
        if action in SIGNED_IN:
            bars[i]["ok"] += 1
            emergency += action == "Emergency sign-in"
        else:
            bars[i]["no"] += 1
            refused[who] = refused.get(who, 0) + 1
    open_ = _open_sessions(s)
    last = _last_ok(s)
    dirs = {d.id: d for d in s.scalars(select(Directory))}
    codes = {p.person for p in s.scalars(select(PersonCode).where(PersonCode.on.is_(True)))}
    people = []
    for p in s.scalars(select(Person)):
        d, row = dirs.get(p.dir_id), last.get(p.id)
        provider = bool(d) and d.type in PROVIDERS
        people.append({"id": p.id, "name": p.name or p.id, "last": (row.last if row else p.last_seen).isoformat() if (row or p.last_seen) else "",
                       "ip": row.ip if row else "", "way": WAY_NAMES.get(row.way, row.way) if row else (d.type if d else ""),
                       "code": "provider" if provider else "on" if p.id in codes else "off", "refused": refused.get(p.id, 0), "sessions": open_.get(p.id, 0)})
    people.sort(key=lambda x: x["last"], reverse=True)
    names = {d.id: d.name.lower() for d in dirs.values()}
    paused = [{"name": f"{n.partition('|')[2]}@{names.get(n.partition('|')[0], 'local')}", "minutes": m} for n, m in paused_names(s)]
    conf = get_setting(s, "syslog", syslog.DEFAULT)
    m = _monitor(s)
    return {
        "signins": {"ok": sum(b["ok"] for b in bars), "refused": sum(b["no"] for b in bars), "now": sum(open_.values()), "emergency": emergency,
                    "bars": bars, "people": people, "paused": paused},
        "syslog": {**{k: conf.get(k, v) for k, v in syslog.DEFAULT.items()}, "hasKey": bool(secret_setting(s, "syslog")), "status": syslog.sender.status()},
        "monitor": {"on": m["on"], "made": m["made"], "url": f"https://{config.HOST}{'' if config.HTTPS_PORT == '443' else ':' + config.HTTPS_PORT}/metrics"},
    }


# ---------- 2.3: the servers and the jobs

def servers(s) -> list[dict]:
    """Each IT Factory server's last report, with the containers that report on it (the app, the Flow logs receiver)."""
    each = hoststats.reports(s)
    fl = flows.statuses(s)
    out = []
    for name, r in sorted(each.items()):
        last, a = r.get("last") or {}, hoststats.age(r.get("at", ""))
        ctrs = [{"name": "it-factory-app", **last["app"]}] if last.get("app") else []
        f = (fl.get(name) or {}).get("container")
        if f:
            ctrs.append({"name": "it-factory-flows", **f})
        out.append({"name": name, "at": r.get("at", ""), "age": a, "fresh": a is not None and a < hoststats.STALE, "cpus": r.get("cpus", 0),
                    "cpu": last.get("cpu"), "mem": last.get("mem") or {}, "disks": last.get("disks") or {}, "containers": ctrs,
                    "db": last.get("db") or {}, "hour": r.get("hour") or []})
    return out


@router.get("/api/monitor/servers")
def servers_and_jobs(c: Ctx = Depends(admin)):
    """The server, the database and the jobs: GET /api/monitor/servers. Admins only."""
    sv = servers(c.s)
    fresh = [x for x in sv if x["fresh"] and x["db"]]
    return {"servers": sv, "db": max(fresh, key=lambda x: x["at"])["db"] if fresh else {}, "jobs": tasks.summary(c.s), "every": hoststats.EVERY}


# ---------- syslog

class SyslogIn(BaseModel):
    """What the browser sends to PUT /api/syslog and POST /api/syslog/test."""
    on: bool
    host: str = Field(default="", max_length=253)
    port: int = Field(default=6514, ge=1, le=65535)
    proto: str = Field(default="tls", pattern="^(tls|tcp|udp)$")
    fac: str = Field(default="local0", max_length=10)
    what: str = Field(default="all", pattern="^(all|signin)$")
    cc: bool = False
    cert: str = Field(default="", max_length=20000)
    key: str = Field(default="", max_length=20000)  # only when changed: never sent back


def _settings(body: SyslogIn, c: Ctx) -> tuple[dict, str]:
    conf = {"on": body.on, "host": body.host.strip().lower(), "port": body.port, "proto": body.proto, "fac": body.fac, "what": body.what,
            "cc": body.cc and body.proto == "tls", "cert": body.cert.strip() if body.cc and body.proto == "tls" else ""}
    problem = syslog.check(conf)
    key = body.key.strip() or (secret_setting(c.s, "syslog") if conf["cc"] else "")
    if not problem and conf["on"] and conf["cc"]:
        try:
            cert = x509.load_pem_x509_certificate(conf["cert"].encode())
            private = serialization.load_pem_private_key(key.encode(), password=None)
            if cert.public_key().public_numbers() != private.public_key().public_numbers():
                problem = "This key does not go with this certificate."
        except ValueError:
            problem = "Add the client certificate and its private key, as PEM, without a password."
        except (TypeError, AttributeError):
            problem = "Use an RSA or EC key, without a password."
    if problem:
        raise Stop(400, problem)
    return conf, key


@router.put("/api/syslog")
def save_syslog(body: SyslogIn, c: Ctx = Depends(admin)):
    """Save syslog: PUT /api/syslog. Admins only.

    Activity: "Syslog settings changed".
    """
    conf, key = _settings(body, c)
    put_setting(c.s, "syslog", conf, secret=key if conf["cc"] else "")
    c.audit("Syslog settings changed", f"{conf['host']}:{conf['port']}" if conf["on"] else "", "On, " + conf["proto"].upper() if conf["on"] else "Off")
    out = c.done()  # saved first: the sender reads the settings from the database
    syslog.sender.reload()
    return out


@router.post("/api/syslog/test")
def test_syslog(body: SyslogIn, c: Ctx = Depends(admin)):
    """Test syslog: POST /api/syslog/test. Admins only.

    Activity: "Syslog test".
    """
    conf, key = _settings(body.model_copy(update={"on": True}), c)
    good, message = syslog.test(conf, key, web.published_cas(c.s))
    c.audit("Syslog test", f"{conf['host']}:{conf['port']}", message)
    c.s.commit()
    return {"ok": good, "message": message}


# ---------- Prometheus and Grafana

class MonitorIn(BaseModel):
    """What the browser sends to PUT /api/monitor."""
    on: bool


@router.put("/api/monitor")
def switch(body: MonitorIn, c: Ctx = Depends(admin)):
    """Switch: PUT /api/monitor. Admins only.

    Activity: "Monitoring on", "Monitoring off".
    """
    m = _monitor(c.s)
    put_setting(c.s, "monitor", {**m, "on": body.on})
    c.audit("Monitoring on" if body.on else "Monitoring off", "/metrics")
    return c.done()


@router.post("/api/monitor/token")
def new_token(c: Ctx = Depends(admin)):
    """Shown once. Only its keyed hash is kept; a new one replaces the old at once."""
    token = "itf_" + secrets.token_urlsafe(30)  # only its keyed hash is kept
    m = _monitor(c.s)
    put_setting(c.s, "monitor", {**m, "hash": crypto.box().token_hash(token), "made": now().date().isoformat()})
    c.audit("Monitoring token replaced" if m["hash"] else "Monitoring token made", "/metrics")
    return c.done(token=token)


@router.get("/api/monitor/dashboard.json")
def dashboard(c: Ctx = Depends(admin)):
    """Dashboard: GET /api/monitor/dashboard.json. Admins only."""
    return FileResponse(DASHBOARD, media_type="application/json", filename="it-factory-grafana-dashboard.json")


@router.get("/api/monitor/prometheus.yml")
def prometheus(c: Ctx = Depends(admin)):
    """Prometheus: GET /api/monitor/prometheus.yml. Admins only."""
    target = f"{config.HOST}:{config.HTTPS_PORT}"
    return PlainTextResponse(PROMETHEUS.format(host=config.HOST, target=target), media_type="text/yaml",
                             headers={"Content-Disposition": 'attachment; filename="it-factory-prometheus.yml"'})


PROMETHEUS = """# Prometheus: read IT Factory every 30 seconds.
# Put the token of Administration, Logs and monitoring in /etc/prometheus/it-factory.token (one line),
# and the CA that signed the certificate of {host} in /etc/prometheus/it-factory-ca.pem.
scrape_configs:
  - job_name: itfactory
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/it-factory.token
    tls_config:
      ca_file: /etc/prometheus/it-factory-ca.pem
      server_name: {host}
    static_configs:
      - targets: ['{target}']
"""


def _label(v) -> str:
    return str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


class _Cache:
    lock, text, at = threading.Lock(), "", 0.0


def numbers(s) -> str:
    """The text format of Prometheus (version 0.0.4)."""
    out: list[str] = []

    def metric(name: str, kind: str, about: str, rows: list[tuple[dict, float]]) -> None:
        out.append(f"# HELP {name} {about}")
        out.append(f"# TYPE {name} {kind}")
        for labels, value in rows:
            tags = ",".join(f'{k}="{_label(v)}"' for k, v in labels.items())
            out.append(f"{name}{{{tags}}} {value}" if tags else f"{name} {value}")

    known = set(s.scalars(select(Person.id))) | {EMERGENCY}
    counts = s.scalars(select(SignInCount)).all()
    total: dict[tuple, int] = {}
    per: dict[tuple, int] = {}
    for r in counts:
        total[(r.result, r.way)] = total.get((r.result, r.way), 0) + r.n
        key = (r.person if r.person in known else "(other names)", r.result)
        per[key] = per.get(key, 0) + r.n
    metric("itfactory_info", "gauge", "Version of IT Factory.", [({"version": __version__}, 1)])
    from .. import ndbmake  # 2.6e
    kept = [v for v in get_setting(s, ndbmake.KEY, {}).values() if v.get("state") == "backups kept"]
    metric("itfactory_database_backups_days_left", "gauge", "Days until the backups of a deleted database are deleted.",
           [({"name": v["name"], "tag": v.get("tag", ""), "owner": v.get("owner", ""), "until": v.get("until", "")}, ndbmake.days_left(v)) for v in kept])
    from .. import library  # 2.6g
    room = library.disk()
    if room["ok"]:
        metric("itfactory_library_disk_bytes", "gauge", "The disk of the Software library.", [({"part": k}, room[k]) for k in ("total", "used", "free")])
    states = s.execute(select(LibraryFile.state, func.count()).group_by(LibraryFile.state)).all()
    from ..tables import DevopsTool  # 2.6j
    metric("itfactory_devops_tool_up", "gauge", "A DevOps tool: 1 it answers, 0 it does not.",
           [({"tool": x.name, "kind": x.key, "version": (x.read or {}).get("ver", "")}, int(x.read["st"] != "down")) for x in s.scalars(select(DevopsTool).order_by(DevopsTool.name))
            if (x.read or {}).get("st") in ("up", "warn", "down")])
    metric("itfactory_library_files", "gauge", "Files of the Software library, by state.", [({"state": st}, n) for st, n in states])
    metric("itfactory_signins_total", "counter", "Sign-ins, by result and way.", [({"result": k[0], "way": k[1]}, v) for k, v in sorted(total.items())])
    metric("itfactory_person_signins_total", "counter", "Sign-ins of each person, by result. Names nobody uses are counted together.",
           [({"person": k[0], "result": k[1]}, v) for k, v in sorted(per.items())])
    last = _last_ok(s)
    metric("itfactory_person_last_signin_timestamp_seconds", "gauge", "Last sign-in that worked, with the address and the way.",
           [({"person": p, "ip": r.ip, "way": r.way}, round(r.last.timestamp(), 3)) for p, r in sorted(last.items())])
    open_ = _open_sessions(s)
    metric("itfactory_sessions_active", "gauge", "Open sessions.", [({}, sum(open_.values()))])
    metric("itfactory_person_sessions", "gauge", "Open sessions of each person.", [({"person": p}, n) for p, n in sorted(open_.items())])
    metric("itfactory_paused_names", "gauge", "Names that must wait after too many wrong passwords or codes.", [({}, len(paused_names(s)))])
    rule = rules(s)["mfa"]
    metric("itfactory_mfa_rule_info", "gauge", "Who needs a phone code.", [({"rule": MFA_RULES[rule]}, 1)])
    with_code = set(s.scalars(select(PersonCode.person).where(PersonCode.on.is_(True))))
    here = {d.id for d in s.scalars(select(Directory).where(Directory.type.in_(("Active Directory", "LDAP"))))}
    directory_people = set(s.scalars(select(Person.id).where(Person.dir_id.in_(here)))) if here else set()
    metric("itfactory_mfa_people", "gauge", "People who sign in with a password, with and without a phone code.",
           [({"state": "on"}, len(with_code & directory_people)), ({"state": "off"}, len(directory_people - with_code))])
    st, conf = syslog.sender.status(), get_setting(s, "syslog", syslog.DEFAULT)
    metric("itfactory_syslog_enabled", "gauge", "1 when the activity is sent to a syslog server.", [({}, int(bool(conf.get("on"))))])
    if conf.get("on"):
        metric("itfactory_syslog_up", "gauge", "1: the last line reached the syslog server. 0: it could not.", [({}, int(st["up"] is not False))])
        metric("itfactory_syslog_sent_total", "counter", "Lines sent since IT Factory started.", [({}, st["sent"])])
        metric("itfactory_syslog_waiting", "gauge", "Lines waiting for the syslog server.", [({}, st["waiting"])])
        metric("itfactory_syslog_dropped_total", "counter", "Lines dropped because too many were waiting.", [({}, st["dropped"])])
    # 2.0: replication and copies, so that Grafana or Alertmanager can warn before a copy is too old
    from .. import replication
    cps = replication.copies(s)
    metric("itfactory_copies", "gauge", "Copies of IT Factory on this database, by state.",
           [({"state": "running"}, sum(x["alive"] for x in cps)), ({"state": "stopped"}, sum(not x["alive"] for x in cps))])
    s3c, _ = replication.s3_settings(s)
    metric("itfactory_s3_export_enabled", "gauge", "1 when encrypted exports are sent to S3 on a schedule.", [({}, int(bool(s3c["on"])))])
    if s3c["lastOk"]:
        metric("itfactory_s3_export_last_success_timestamp_seconds", "gauge", "Last export that reached the bucket.",
               [({}, round(dt.datetime.fromisoformat(s3c["lastOk"]).timestamp(), 3))])
    sb = get_setting(s, "standby")
    if sb.get("at"):
        metric("itfactory_standby_last_copy_timestamp_seconds", "gauge", "Last copy sent to the standby server, and whether it worked.",
               [({"ok": "true" if sb.get("ok") else "false"}, round(dt.datetime.fromisoformat(sb["at"]).timestamp(), 3))])
    # 2.4b: the vault of each read-only server, for the alert of decision 1 (below 1800 for 1 minute)
    from .. import readonly
    from ..tables import ReadonlyServer
    ros = s.scalars(select(ReadonlyServer).order_by(ReadonlyServer.name)).all()
    if ros:
        metric("itfactory_readonly_vault_seconds_left", "gauge", "Seconds before the vault of each read-only server closes; 0 when it is closed.",
               [({"server": x.name}, readonly.seconds_left((x.meta or {}).get("status") or {})) for x in ros])
        metric("itfactory_readonly_locked", "gauge", "1 when a read-only server is locked (no key in its memory).",
               [({"server": x.name}, int(not ((x.meta or {}).get("status") or {}).get("open"))) for x in ros])
    reps = replication.streaming(s)["replicas"]
    if reps:
        metric("itfactory_replica_lag_bytes", "gauge", "How far behind each streaming replica is.", [({"replica": r["name"] or r["addr"]}, r["lagBytes"] or 0) for r in reps])
    # 2.2: the receiver of Flow logs (it-factory-flows) reports each minute
    each = flows.statuses(s)
    fl = flows.merged(each)
    if fl.get("at"):
        metric("itfactory_flows_last_report_timestamp_seconds", "gauge", "Last minute each flow log receiver reported.",
               [({"receiver": k}, round(dt.datetime.fromisoformat(x["at"]).timestamp(), 3)) for k, x in sorted(each.items()) if x.get("at")])
        metric("itfactory_flows_lines_total", "counter", "Hit log lines read since the receiver started.", [({}, fl.get("lines", 0))])
        metric("itfactory_flows_unreadable_total", "counter", "Hit log lines the receiver could not read.", [({}, fl.get("bad", 0))])
        metric("itfactory_flows_dropped_total", "counter", "Lines dropped: from other addresses, while off, or folded past the limit of totals.",
               [({"why": "other address"}, fl.get("others", 0)), ({"why": "off"}, fl.get("off", 0)), ({"why": "folded"}, fl.get("folded", 0))])
        metric("itfactory_flows_lines_per_second", "gauge", "Hit log lines a second, over the last minute.", [({}, fl.get("rate", 0))])
    # 2.3: each server's host and containers, the database, the jobs
    sv = [x for x in servers(s) if x["fresh"]]
    if sv:
        metric("itfactory_server_report_timestamp_seconds", "gauge", "Last sample each IT Factory server wrote (every minute).",
               [({"server": x["name"]}, round(dt.datetime.fromisoformat(x["at"]).timestamp(), 3)) for x in sv])
        metric("itfactory_host_cpu_percent", "gauge", "CPU used on the host, all cores, over the last 10 seconds.", [({"server": x["name"]}, x["cpu"]) for x in sv if x["cpu"] is not None])
        metric("itfactory_host_memory_bytes", "gauge", "Memory of the host.",
               [({"server": x["name"], "state": k}, x["mem"][k]) for x in sv for k in ("used", "available", "total") if k in x["mem"]])
        metric("itfactory_disk_iops", "gauge", "Reads and writes a second on each disk of the host.",
               [({"server": x["name"], "device": d, "op": op}, v[k]) for x in sv for d, v in sorted(x["disks"].items()) for op, k in (("read", "rio"), ("write", "wio"))])
        metric("itfactory_disk_bytes_per_second", "gauge", "Bytes read and written a second on each disk of the host.",
               [({"server": x["name"], "device": d, "op": op}, round(v[k] * 1e6)) for x in sv for d, v in sorted(x["disks"].items()) for op, k in (("read", "rmb"), ("write", "wmb"))])
        ctr = [(x["name"], cx) for x in sv for cx in x["containers"]]
        metric("itfactory_container_cpu_percent", "gauge", "CPU of each container, in percent of the whole server.", [({"server": n, "container": cx["name"]}, cx["cpu"]) for n, cx in ctr])
        metric("itfactory_container_memory_bytes", "gauge", "Memory of each container.", [({"server": n, "container": cx["name"]}, cx["mem"]) for n, cx in ctr])
        metric("itfactory_container_iops", "gauge", "Reads and writes a second of each container.",
               [({"server": n, "container": cx["name"], "op": op}, cx[k]) for n, cx in ctr for op, k in (("read", "rio"), ("write", "wio"))])
        dbx = max((x for x in sv if x["db"]), key=lambda x: x["at"], default=None)
        if dbx:
            d = dbx["db"]
            if "reads" in d:
                metric("itfactory_db_io_per_second", "gauge", "Reads and writes a second counted by PostgreSQL (pg_stat_io).", [({"op": "read"}, d["reads"]), ({"op": "write"}, d["writes"])])
            if "conns" in d:
                metric("itfactory_db_connections", "gauge", "Connections to the database of IT Factory.", [({}, d["conns"])])
                metric("itfactory_db_size_bytes", "gauge", "Size of the database of IT Factory.", [({}, d["size"])])
    from .. import live  # 2.7c
    for name, words, rows in live.metrics(s):
        metric(name, "gauge", words, rows)
    js = tasks.summary(s)
    metric("itfactory_jobs", "gauge", "Jobs queued and running, by kind.", [({"kind": j["kind"], "state": j["state"]}, j["n"]) for j in js["live"]])
    metric("itfactory_job_failures_last_day", "gauge", "Jobs failed or lost in the last 24 hours, by kind.", [({"kind": f["kind"]}, f["n"]) for f in js["failed"]])
    metric("itfactory_tasks_lost_last_day", "gauge", "Jobs left by a server that stopped, in the last 24 hours.", [({}, sum(f["lost"] for f in js["failed"]))])
    metric("itfactory_job_last_failure_timestamp_seconds", "gauge", "Last job that failed or was lost, by kind.",
           [({"kind": f["kind"]}, round(dt.datetime.fromisoformat(f["last"]["at"]).timestamp(), 3)) for f in js["failed"]])
    metric("itfactory_activity_total", "counter", "Lines of Activity, by action.",
           [({"action": a}, n) for a, n in s.execute(select(Audit.action, func.count()).group_by(Audit.action).order_by(Audit.action))])
    return "\n".join(out) + "\n"


@router.get("/metrics")
def metrics(request: Request):
    """Metrics: GET /metrics."""
    with db.session() as s:
        m = _monitor(s)
        if not m["on"]:
            raise Stop(404, "Nothing here.")
        given = request.headers.get("authorization", "")
        token = given[7:].strip() if given.lower().startswith("bearer ") else ""
        if not m["hash"] or not token or not secrets.compare_digest(crypto.box().token_hash(token), m["hash"]):
            raise Stop(401, "Send the token of Administration, Logs and monitoring.")
        with _Cache.lock:
            if time.monotonic() - _Cache.at > 15:
                _Cache.text, _Cache.at = numbers(s), time.monotonic()
            text = _Cache.text
    return PlainTextResponse(text, media_type="text/plain; version=0.0.4; charset=utf-8")
