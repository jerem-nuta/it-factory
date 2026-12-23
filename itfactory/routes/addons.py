"""Administration, Add-ons (2.2): turn Flow logs and ZTF on or off, see how they are, and set Flow logs.

IT Factory never runs Docker. It asks the updater (scripts/updater.py, root on the server) through the folder they
share, as for updates: requests/<job>.json with the action "addon", the add-on and on or off. The updater runs only
the setup script of that add-on, from a fixed list, and writes what it prints in status/<job>.json. The page reads it.

Flow logs keep their setting in the database ("flows"): the receiver reads it again each minute, so a change here
needs no restart.
"""

import datetime as dt
import ipaddress
import os
import secrets
import time

from fastapi import Depends
from pydantic import BaseModel
from sqlalchemy import select, text

from ..answer import APIRouter
from .. import config, flows, tasks, ztf
from ..core import Ctx, Stop, get_setting, maint, put_setting, record
from ..tables import ClusterDef, Element, Setting, Task
from . import updates

router = APIRouter(prefix="/api")
ADDONS = {"flows": "Flow logs", "ztf": "ZTF", "registry": "Container registry"}  # registry: 2.7b, its button is in Administration, Software library too
SETTING = "addons"  # the last job of each add-on: {"flows": {"id", "turn", "by", "logged"}}
LATE = 120  # seconds: a request the updater has not taken by then is shown as not picked up
QUIET = 180  # seconds: a receiver that has not reported by then is shown as not reporting
MAX_ALLOW = 64


def _hello() -> dict:
    return updates._read("updater.json", {})


def can_ask() -> tuple[bool, str]:
    """Whether the updater of this server can turn add-ons on and off, and why not."""
    if not updates.ready():
        return False, "The updater is not installed on this server: see Administration, Updates."
    if "profiles" not in _hello():
        return False, "The updater of this server is older than 2.2: run sudo bash scripts/install-updater.sh again."
    return True, ""


def _job(j: dict | None, s=None) -> dict | None:
    """What the updater says of one add-on job: waiting (late after 2 minutes), running, done or failed. None once gone."""
    if not j or not updates.JOB.match(str(j.get("id", ""))):
        return None
    st = updates._read(os.path.join("status", j["id"] + ".json"), None)
    if st is None and s is not None and j.get("server") and j["server"] != tasks.me():  # 2.3: a job of another server, from its task
        x = s.get(Task, j["id"])
        st = (x.args or {}).get("status") if x else None
        if st is None and x is not None:
            age = (dt.datetime.now(dt.timezone.utc) - x.started).total_seconds()
            return {"id": j["id"], "addon": j.get("addon", ""), "turn": j.get("turn", ""), "state": "waiting", "late": x.state == "queued" and age > LATE,
                    "by": j.get("by", ""), "lines": [], "server": x.server}
    if st and st.get("action") == "addon":
        return {**st, "by": j.get("by", "")}
    try:
        age = time.time() - os.path.getmtime(os.path.join(config.UPDATES_DIR, "requests", j["id"] + ".json"))
    except OSError:
        return None
    return {"id": j["id"], "addon": j.get("addon", ""), "turn": j.get("turn", ""), "state": "waiting", "late": age > LATE, "by": j.get("by", ""), "lines": []}


def _jobs(s) -> dict:
    """The last job of each add-on. A finished one goes to Activity once, under the name of who asked."""
    saved = get_setting(s, SETTING)
    out, changed = {}, False
    for k in ADDONS:
        j = saved.get(k)
        st = _job(j, s)
        out[k] = st
        if st and st["state"] in ("done", "failed") and not j.get("logged"):
            ok = st["state"] == "done"
            last = next((x for x in reversed(st.get("lines") or []) if x.strip()), "")
            record(s, j.get("by", ""), "", f"Add-on turned {j['turn']}" if ok else "Add-on not changed", ADDONS[k],
                   "by the updater of the server" if ok else f"turning {j['turn']} failed: " + (st.get("error") or last or f"the script ended with {st.get('rc')}")[:300])
            saved[k] = {**j, "logged": True}
            changed = True
    if changed:
        put_setting(s, SETTING, saved)
        s.commit()
    return out


def busy(jobs: dict) -> str:
    """The add-on being turned on or off now, if any: one at a time."""
    return next((k for k, st in jobs.items() if st and (st["state"] == "running" or st["state"] == "waiting" and not st.get("late"))), "")


# ---------- Flow logs

def flows_cfg(s) -> dict:
    """The setting of Flow logs, with its defaults."""
    return {**flows.DEFAULTS, **get_setting(s, "flows")}


def _pcs(s) -> list[dict]:
    return [{"id": e.id, "name": e.name, "ips": [str(x) for x in e.ips or []]} for e in s.scalars(select(Element).where(Element.kind == "Prism Central").order_by(Element.name))]


def _size(s) -> int:
    try:
        return int(s.execute(text("SELECT COALESCE(pg_total_relation_size(to_regclass('flow_hour')), 0) + COALESCE(pg_total_relation_size(to_regclass('flow_day')), 0)")).scalar() or 0)
    except Exception:  # noqa: BLE001  a size is not worth an error on the page
        return 0


def _age(at: str) -> float | None:
    try:
        return (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(at)).total_seconds()
    except (TypeError, ValueError):
        return None


def flows_view(s, profiles: list[str], env: dict) -> dict:
    """Flow logs on the page: the setting, the last report of the receiver, the Prism Centrals, the size kept, where it listens."""
    st = flows.merged(flows.statuses(s))
    age = _age(st.get("at", "")) if st else None
    return {"cfg": flows_cfg(s), "status": st or None, "reporting": age is not None and age < QUIET, "age": age, "pcs": _pcs(s), "size": _size(s),
            "on": "flows" in profiles, "address": env.get("FLOWS_ADDRESS", ""), "port": env.get("FLOWS_PORT", "") or "5514"}


class FlowsIn(BaseModel):
    """What the browser sends to PUT /api/flows-settings."""
    on: bool = True
    tcp: bool = True
    udp: bool = True
    allow: list[str] = []
    vm: int = 14
    day: int = 90
    keep: bool = False
    fw: bool = False


def components_allow(s) -> list[str]:
    """2.3: the addresses of every Prism Central of Components (Keep in step with Components)."""
    return sorted({ip for p in _pcs(s) for ip in p["ips"] if flows._ip(ip)})


def firewall_everywhere(s, by: str, by_name: str) -> list[str]:
    """2.3: ask each server whose Flow logs are on to write the list in its firewall (DOCKER-USER). Gives the servers asked."""
    from .. import relay
    asked = []
    seen = relay.updaters(s)
    for server, u in sorted(seen.items()):
        if u.get("ready") and "flows" in (u.get("profiles") or []):
            job = secrets.token_hex(8)
            relay.ask(s, server, "addon", job, {"id": job, "action": "addon", "addon": "flows", "turn": "firewall", "by": by}, f"Flow logs firewall on {server}", by, by_name)
            asked.append(server)
    return asked


def sync_keep() -> bool:
    """2.3: each minute, with Keep in step with Components: the senders become the Prism Centrals of Components. True when changed."""
    from .. import db
    with db.session() as s:
        row = s.get(Setting, "flows", with_for_update=True)
        cfg = {**flows.DEFAULTS, **(row.value if row else {})}
        if not cfg.get("keep"):
            return False
        want = components_allow(s)
        if want == sorted(cfg.get("allow", [])):
            return False
        put_setting(s, "flows", {**cfg, "allow": want})
        record(s, "Flow logs", "", "Flow logs changed", "", f"kept in step with Components: from {', '.join(want) or 'nobody'}")
        if cfg.get("fw"):
            firewall_everywhere(s, "Flow logs", "Flow logs")
        s.commit()
        return True


@router.put("/flows-settings")
def flows_settings(body: FlowsIn, c: Ctx = Depends(maint)):
    """Flow logs: PUT /api/flows-settings. Maintenance admins only. The receiver takes it within a minute.

    Activity: "Flow logs changed".
    """
    allow = []
    for x in body.allow:
        try:
            ip = str(ipaddress.ip_address(x.strip()))
        except ValueError:
            raise Stop(400, f"{x[:60]} is not an address. Give the addresses of the Prism Centrals, such as 10.68.40.53.") from None
        if ip not in allow:
            allow.append(ip)
    if body.keep:  # 2.3: the list is the Prism Centrals of Components, kept so each minute
        allow = components_allow(c.s)
    if len(allow) > MAX_ALLOW:
        raise Stop(400, f"At most {MAX_ALLOW} addresses.")
    if not body.tcp and not body.udp:
        raise Stop(400, "Tick TCP, UDP or both.")
    if not 1 <= body.vm <= 31:
        raise Stop(400, "Detail per VM: 1 to 31 days.")
    if not 7 <= body.day <= 400:
        raise Stop(400, "Totals per day: 7 to 400 days.")
    old = flows_cfg(c.s)
    cfg = {**old, "on": body.on, "tcp": body.tcp, "udp": body.udp, "allow": allow, "vm": body.vm, "day": body.day, "keep": body.keep, "fw": body.fw}
    put_setting(c.s, "flows", cfg)
    fw = ""
    if body.fw or old.get("fw"):
        if body.fw != bool(old.get("fw")) or sorted(allow) != sorted(old.get("allow", [])):
            asked = firewall_everywhere(c.s, c.me, c.name)
            fw = f"; firewall {'on' if body.fw else 'off'}, asked to {', '.join(asked) or 'no server (no updater with Flow logs on)'}"
    names = {ip: p["name"] for p in _pcs(c.s) for ip in p["ips"]}
    c.audit("Flow logs changed", "", f"{'on' if body.on else 'off'}; {' and '.join(x for x, y in (('TCP', body.tcp), ('UDP', body.udp)) if y)}; "
            f"from {', '.join(f'{names[a]} ({a})' if a in names else a for a in allow) or 'nobody'}{' (kept in step with Components)' if body.keep else ''}; "
            f"detail per VM {body.vm} days, totals per day {body.day} days{fw}")
    c.s.commit()
    return view(c)


# ---------- ZTF

def ztf_view(s, profiles: list[str], env: dict) -> dict:
    """ZTF on the page: on or off, its answer, its token, where its image comes from, the clusters that use it."""
    try:
        h, why = ztf.health(), ""
    except ztf.ZtfError as e:
        h, why = None, str(e)
    used = [d.name for d in s.scalars(select(ClusterDef).where(ClusterDef.meth == "ztf").order_by(ClusterDef.name))]
    return {"on": "ztf" in profiles, "health": h, "why": why, "token": os.path.exists(ztf.TOKEN_FILE), "base": env.get("ZTF_BASE_IMAGE", ""),
            "image": env.get("ZTF_IMAGE", ""), "used": used}


# ---------- the page

def view(c: Ctx) -> dict:
    """The whole page of the add-ons."""
    hello = _hello()
    ok, why = can_ask()
    profiles, env = hello.get("profiles", []), hello.get("env", {})
    jobs = _jobs(c.s)
    return {"can": ok, "why": why, "app": hello.get("app", ""), "profiles": profiles, "monitoring": "monitoring" in profiles, "busy": busy(jobs), "jobs": jobs,
            "flows": flows_view(c.s, profiles, env), "ztf": ztf_view(c.s, profiles, env)}


@router.get("/addons")
def addons(c: Ctx = Depends(maint)):
    """Add-ons: GET /api/addons. Maintenance admins only."""
    return view(c)


class TurnIn(BaseModel):
    """What the browser sends to POST /api/addons/{name}. 2.3: server, the one whose updater does it (this one by default)."""
    turn: str
    server: str | None = None


@router.post("/addons/{name}")
def turn(name: str, body: TurnIn, c: Ctx = Depends(maint)):
    """Turn an add-on on or off: POST /api/addons/{name}. Maintenance admins only. The updater runs its setup script.

    Activity: "Add-on asked", then "Add-on turned on", "Add-on turned off" or "Add-on not changed".
    """
    if name not in ADDONS or body.turn not in ("on", "off"):
        raise Stop(404, "There is no such add-on.")
    ok, why = can_ask()
    if not ok:
        raise Stop(503, why)
    jobs = _jobs(c.s)
    now = busy(jobs)
    if now:
        raise Stop(409, f"{ADDONS[now]} is being changed: wait for its end.")
    if name == "ztf" and body.turn == "off":
        try:
            if ztf.health().get("running"):
                raise Stop(409, "A ZTF job is running: wait for its end before turning ZTF off.")
        except ztf.ZtfError:
            pass
    job = secrets.token_hex(8)
    where = updates._ask(c, job, "addon", body.server, title=f"Turn {body.turn} {ADDONS[name]}", addon=name, turn=body.turn)
    put_setting(c.s, SETTING, {**get_setting(c.s, SETTING), name: {"id": job, "addon": name, "turn": body.turn, "by": c.me, "logged": False, "server": where}})
    c.audit("Add-on asked", ADDONS[name], f"turn {body.turn}")
    c.s.commit()
    return {"id": job, **view(c)}


@router.get("/addons/jobs/{job_id}")
def job(job_id: str, c: Ctx = Depends(maint)):
    """One add-on job: GET /api/addons/jobs/{job_id}. Maintenance admins only."""
    saved = get_setting(c.s, SETTING)
    j = next((x for x in saved.values() if isinstance(x, dict) and x.get("id") == job_id), None)
    st = _job(j, c.s)
    if st is None:
        raise Stop(404, "There is no such job.")
    if st["state"] in ("done", "failed") and not j.get("logged"):
        _jobs(c.s)
    return st
