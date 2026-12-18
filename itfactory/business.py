"""2.3c: the Business view.

Jerem, 16 December 13:55: "a business case view, just the visibility of projects (applications) or ask for a new business use
case", "business group only"; in 2.3c since 17 December 08:12.

For the members of a directory group with the Business right (Administration, Groups and rights). Read-only: every application
(an Application component, or the VMs of an AppType) with what it is for, its owner, where it runs, its databases (NDB), whether it
starts on the other site after a disaster (a recovery plan) and its last test; every project. And Ask for a new business use case:
what it is for, who uses it, how long it may stop, how much recent work may be lost, environments, needed by, and why for the
business. It is a project request: an admin approves it (Approvals) before it becomes a project.

What the view shows is what anyone may know of the applications: no address, no account, no host.
"""

import datetime as dt

from sqlalchemy import select

from . import dr
from .companymap import World
from .core import Ctx, Stop
from .tables import Project, ProjectRequest, new_id

RTO = ["15 minutes", "1 hour", "4 hours", "1 day", "1 week"]
RPO = ["Nothing", "15 minutes", "1 hour", "1 day"]


def view(c: Ctx) -> dict:
    """GET /api/business."""
    w = World(c)
    w.admin = True  # every application, as a business person sees them: names and where, never an address
    lab = dr.Lab(c)
    plan_of = {}
    for _pc, p in lab.plans():
        for e, v, _i in dr.members(lab, p, []):
            plan_of[(e.id, v.get("id") or v["n"])] = p["name"]
    apps: dict[str, dict] = {}
    for ref, (e, v) in w.vms.items():
        app = next((x.split(": ", 1)[1] for x in v.get("cats") or [] if x.startswith("AppType: ")), "")
        if not app:
            continue
        a = apps.setdefault(app.lower(), {"name": app, "what": "", "owner": set(), "where": set(), "vms": 0, "inPlan": 0, "plans": set(), "protected": 0, "dbs": set(), "env": set()})
        a["vms"] += 1
        site = w.site_of(e)
        a["where"].add(((w.place(site) or {}).get("name", "") + " · " if site else "") + e.name)
        if v.get("pj"):
            a["owner"].add(w.vm_team(v))
        plan = plan_of.get((e.id, v.get("id") or v["n"]))
        if plan:
            a["inPlan"] += 1
            a["plans"].add(plan)
        if w.protected(e, v):
            a["protected"] += 1
        env = next((x.split(": ", 1)[1] for x in v.get("cats") or [] if x.startswith("Environment: ")), "")
        if env:
            a["env"].add(env)
        for d in w.dbs().databases(ref):
            a["dbs"].add(f"{d['name']} ({d['engine']})")
    for e in w.els.values():
        if e.kind == "Application" and not e.restricted:
            app = str(((e.meta or {}).get("src") or {}).get("app") or e.name)  # 2.5e: one made from an AppType is this AppType, whatever its name here
            a = apps.setdefault(app.lower(), {"name": e.name, "what": "", "owner": set(), "where": set(), "vms": 0, "inPlan": 0, "plans": set(), "protected": 0, "dbs": set(), "env": set()})
            a["what"] = e.descr or a["what"]
            if w.el_team(e):
                a["owner"].add(w.el_team(e))
            site = w.site_of(e)
            if site:
                a["where"].add((w.place(site) or {}).get("name", ""))
            if e.env:
                a["env"].add(e.env)
    rows = []
    for a in sorted(apps.values(), key=lambda x: x["name"].lower()):
        dr_state = "all" if a["vms"] and a["inPlan"] == a["vms"] else "some" if a["inPlan"] else "none"
        where = sorted(x for x in a["where"] if x and not any(y.startswith(x + " · ") for y in a["where"]))
        rows.append({"name": a["name"], "what": a["what"], "owner": sorted(x for x in a["owner"] if x), "where": where, "vms": a["vms"],
                     "env": sorted(a["env"]), "dbs": sorted(a["dbs"]), "dr": dr_state, "plans": sorted(a["plans"]), "protected": a["protected"], "test": ""})
    projects = [{"title": p.title, "why": p.why, "objective": p.objective, "status": p.status, "due": p.due.isoformat(), "critical": p.critical}
                for p in c.s.scalars(select(Project).order_by(Project.due))]
    asks = [{"id": r.id, "title": r.title, "status": r.status, "note": r.note, "at": r.at.isoformat(timespec="seconds"), "use": r.use}
            for r in c.s.scalars(select(ProjectRequest).where(ProjectRequest.use != {}).order_by(ProjectRequest.at.desc()).limit(500)) if r.who == c.me]
    return {"apps": rows, "projects": projects, "asks": asks, "rto": RTO, "rpo": RPO}


def ask(c: Ctx, body: dict) -> ProjectRequest:
    """A new business use case: a project request, approved by an admin before it becomes a project."""
    what, who, why = (" ".join(str(body.get(k) or "").split()) for k in ("what", "who", "why"))
    if not 3 <= len(what) <= 80:
        raise Stop(400, "Say what it is for, in a few words (80 characters at most).")
    if len(who) < 3:
        raise Stop(400, "Say who uses it: a team, a department, customers.")
    if body.get("rto") not in RTO or body.get("rpo") not in RPO:
        raise Stop(400, "Choose how long it may stop, and how much recent work may be lost.")
    if len(why) < 20:
        raise Stop(400, "Say why, for the business: what it brings, what it costs not to have it.")
    try:
        needed = dt.date.fromisoformat(str(body.get("needed") or ""))
    except ValueError:
        raise Stop(400, "Give the date it is needed by.") from None
    if needed < dt.date.today():
        raise Stop(400, "The date it is needed by is in the past.")
    envs = [str(x)[:40] for x in body.get("envs") or [] if str(x).strip()][:6]
    use = {"what": what, "who": who[:300], "rto": body["rto"], "rpo": body["rpo"], "envs": envs, "needed": needed.isoformat()}
    lose = "nothing" if body["rpo"] == "Nothing" else body["rpo"] + " of recent work"
    objective = f"Business use case. Used by {who}. May stop {body['rto']} at most; may lose {lose}. Environments: {', '.join(envs) or 'to choose'}."
    r = ProjectRequest(id=new_id(), who=c.me, title=what, why=why[:300], objective=objective, start=dt.date.today(), due=needed, links=[], urls="[]", use=use)
    c.s.add(r)
    c.audit("Business use case asked", what, f"for {who[:200]}; stop {body['rto']}, lose {body['rpo'].lower()}; needed by {needed.isoformat()}")
    return r
