"""2.5a: what people ask of IT operations, in IT demands (Jerem, 18 December: admins create at once, users ask and a manager approves).

Three forms, built in, offered when an admin ticks them in IT operations, Settings:
- A security policy for my application: their VMs with what each does, and who must reach them, from what Flow logs saw;
- A storage container: its size, and on which clusters;
- Copies for my VMs: how often, and on which site.

Rules that matter:
- People see only their own VMs (their owner in Prism Central, or a project named after one of their teams), and what touches them.
- The machine of another team is shown as Security shows it: what it is and its team, never its name or its address. The person ticks it all
  the same; only the admins who open the demand in IT operations read which one it is. The page gets a keyed fingerprint in its place.
- A manager approves first, never the one who asks. Nothing is written by a demand: an admin opens the operation it fills in, reads what
  it would write, and presses the last button. The demand is done when the change is written.
"""

import datetime as dt
import ipaddress
import json
import re

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from . import crypto, itopsplan, net, prism, security
from .companymap import owners
from .core import Ctx, Stop, get_setting
from .itopsplan import words
from .tables import Demand

KINDS = {
    "policy": {
        "form": "ops-policy",
        "op": "policy",
        "name": "A security policy for my application",
        "icon": "fw",
        "cat": "My VMs",
        "descr": "Who may reach your VMs, proposed from the traffic seen on them. It starts in Monitor: nothing is cut.",
    },
    "container": {
        "form": "ops-container",
        "op": "container",
        "name": "A storage container",
        "icon": "disk",
        "cat": "My VMs",
        "descr": "A place of its own for the disks of your VMs: its size, and on which clusters.",
    },
    "copies": {
        "form": "ops-copies",
        "op": "protect",
        "name": "Copies for my VMs",
        "icon": "vm",
        "cat": "My VMs",
        "descr": "Copies of your VMs on another site, as often as you need, and their start there after a disaster.",
    },
}
EVERY = {3600: "Every hour", 14400: "Every 4 hours", 86400: "Every day"}  # what people choose from; an admin can choose any other
TIERS = ("Web", "App", "DB")
LATE = "2 working days"


def setting(s) -> dict:
    """Which forms are offered, and the time people read. At first, none."""
    cfg = get_setting(s, "itops", {}).get("ask") or {}
    return {**{k: bool(cfg.get(k)) for k in KINDS}, "time": cfg.get("time", LATE)}


def offered(s) -> list[dict]:
    """The forms in IT demands."""
    cfg = setting(s)
    return [{"kind": k, "name": x["name"], "cat": x["cat"], "descr": x["descr"], "icon": x["icon"], "time": cfg["time"]} for k, x in KINDS.items() if cfg[k]]


def _on(c: Ctx, kind: str) -> dict:
    if kind not in KINDS or not setting(c.s)[kind]:
        raise Stop(404, "The admins do not offer this form.")
    return KINDS[kind]


def _mine(lab) -> list[tuple]:
    """The AHV VMs of this person, admin or not: (ref, cluster, VM)."""
    return sorted([(k, e, v) for k, e, v in lab.vms_of() if lab.w.vm_own(v) and e.kind == prism.NX["AHV"][0] and lab.pc_of(e) is not None], key=lambda x: x[2]["n"].lower())


def _site(lab, e) -> str:
    """The region of a cluster, as people know it, else its name."""
    return (lab.pc_of(e).meta or {}).get("region", "") or e.name


def page(c: Ctx, kind: str) -> dict:
    """What a form shows this person."""
    _on(c, kind)
    lab = itopsplan.Lab(c)
    out = {"kind": kind, "time": setting(c.s)["time"]}
    if kind == "container":
        sites: dict[str, list] = {}
        for e in sorted(lab.cls, key=lambda e: e.name.lower()):
            if e.kind == prism.NX["AHV"][0] and lab.pc_of(e) is not None:
                sites.setdefault(_site(lab, e), []).append({"id": e.id, "name": e.name, "env": e.env or ""})
        return out | {"sites": [{"name": k, "clusters": v} for k, v in sorted(sites.items())]}
    rows = []
    for k, e, v in _mine(lab):
        x = itopsplan.vm_row(lab, k, e, v)
        rows.append(
            {
                "ref": k,
                "n": v["n"],
                "cl": e.name,
                "clId": e.id,
                "site": _site(lab, e),
                "app": x["app"],
                "tier": x["tier"],
                "gib": x["gib"],
                "sec": [y["name"] for y in x["sec"]],
                "pp": [y["name"] for y in x["pp"]],
            }
        )
    if kind == "policy":
        seen = {t.partition(": ")[2] for _k, _e, v in lab.vms_of() for t in v.get("cats") or [] if t.startswith("AppTier: ")}
        return out | {"vms": rows, "tiers": list(dict.fromkeys([*TIERS, *sorted(seen)]))[:20], "flow": security._has_flows(c)}
    to = {}
    for e in sorted(lab.cls, key=lambda e: e.name.lower()):
        if e.kind == prism.NX["AHV"][0] and lab.pc_of(e) is not None and (e.meta or {}).get("ext"):
            to.setdefault(_site(lab, e), []).append({"id": e.id, "pc": lab.pc_of(e).id})
    return out | {"vms": rows, "sites": [{"name": k, "clusters": v} for k, v in sorted(to.items())], "every": [[str(k), v] for k, v in EVERY.items()]}


# ---------- who reaches their VMs


def _picked(lab, rows) -> list[tuple]:
    """The VMs ticked, checked: (cluster, VM, "AppTier: Web"), all of this person, on one Prism Central."""
    own, out = {k: (e, v) for k, e, v in _mine(lab)}, []
    for x in (rows or [])[:200]:
        hit = own.get(str(x.get("ref") if isinstance(x, dict) else x))
        if hit is None:
            raise Stop(400, "A VM ticked is not yours, or is not in the last reading any more.")
        t = str(x.get("tier") or "").strip() if isinstance(x, dict) else ""
        if t and not itopsplan.VALUE.match(t):
            raise Stop(400, "What a VM does is a word, such as Web, App or DB.")
        out.append((*hit, f"AppTier: {t}" if t else ""))
    if not out:
        raise Stop(400, "Tick at least one of your VMs.")
    at = {lab.pc_of(e).id: _site(lab, e) for e, _v, _t in out}
    if len(at) > 1:
        raise Stop(400, f"These VMs run on {words(sorted(at.values()))}: send one demand for each.")
    return out


def _key(x: dict) -> str:
    """A line of traffic, without its address: the same line gives the same key, and nobody finds the address in it."""
    return crypto.box().fingerprint("itopsask|" + "|".join(str(x[k]) for k in ("dir", "tier", "far", "ip", "proto", "port")))


def _end(c: Ctx, lab, who: dict, x: dict) -> dict:
    """The far end of a line as this person may see it: {"t": its name or its address, "sub", "lock"}."""
    if x["far"] == "tier":
        return {"t": x["ip"].partition(": ")[2] or "Your VMs"}
    if x.get("many"):  # a whole range: its subnet when they may see it
        return {"t": x["ip"], "sub": f"{x['many']} addresses" + _net(c, lab, x)}
    b = security._box_ip(lab.sec, x["ip"], who)
    if b.get("locked"):
        team, kind = b.get("team") or "", {"VM": "VM", "Pods": "pods"}.get(b.get("kind"), "server")
        return {"t": "A shared service" if team == "shared service" else f"Another team’s {kind}", "sub": "" if team in ("shared service", "another team") else team, "lock": True}
    return {"t": b.get("name") or x["ip"], "sub": x["ip"] if b.get("name") and b["name"] != x["ip"] else "no name" + _net(c, lab, x)}


def _net(c: Ctx, lab, x: dict) -> str:
    """The subnet of an address, when this person sees it in Network."""
    try:
        n = ipaddress.ip_network(x["ip"], strict=False)
    except ValueError:
        return ""
    y = next((s for s in lab.subnets if n.version == 4 and s.lo <= int(n.network_address) <= s.hi), None)
    return f", in {y.name}" if y is not None and net.right_on(y, c.me, c.role, c.groups) else ""


def _service(x: dict) -> str:
    return f"{x['proto']} {x['port']}" if x.get("port") else x["proto"]


def _lines(c: Ctx, lab, vms: list[tuple]) -> list[tuple[dict, dict]]:
    """(the line as IT Factory knows it, the line as this person reads it)."""
    who, out = owners(lab.w), []
    for x in itopsplan.proposals(c, lab, vms):
        far, near = _end(c, lab, who, x), {"t": x["tier"].partition(": ")[2] or "Your VMs"}
        a, b = (far, near) if x["dir"] == "in" else (near, far)
        out.append(
            (
                x,
                {
                    "k": _key(x),
                    "from": a,
                    "to": b,
                    "what": _service(x),
                    "day": x["day"],
                    "on": x["far"] == "tier" or bool(far.get("lock")) or not str(far.get("sub", "")).startswith("no name") and not x.get("many"),
                },
            )
        )
    return out


def seen(c: Ctx, rows: list) -> dict:
    """What Flow logs saw on the VMs ticked, as this person may read it."""
    _on(c, "policy")
    lab = itopsplan.Lab(c)
    return {"rules": [y for _x, y in _lines(c, lab, _picked(lab, rows))]}


# ---------- sending


def _line(f: str, label: str, v, kind: str = "text") -> dict:
    return {"f": f, "label": label, "kind": kind, "show": str(v), "v": str(v)}


def _table(f: str, label: str, cols: list[tuple[str, str]], rows: list[dict]) -> dict:
    return {"f": f, "label": label, "kind": "table", "cols": [{"id": i, "label": t} for i, t in cols], "v": rows, "show": "; ".join(", ".join(str(r[i]) for i, _t in cols if r[i]) for r in rows)}


def _said(end: dict) -> str:
    return end["t"] + (f" ({end['sub']})" if end.get("sub") else "")


def _more(x: dict, tiers: set[str]) -> dict:
    """Someone else who must reach them, as the person wrote it."""
    who, port, proto, t = (str(x.get(k) or "").strip() for k in ("who", "port", "proto", "tier"))
    if not who or len(who) > 80:
        raise Stop(400, "Who else must reach them: a name or an address, 80 characters at most.")
    if not re.fullmatch(r"(\d{1,5}(-\d{1,5})?)(\s*,\s*\d{1,5}(-\d{1,5})?)*", port) or any(not 1 <= int(n) <= 65535 for n in re.findall(r"\d+", port)):
        raise Stop(400, f"{who}: give its port, such as 443, or 5000-5010.")
    if proto not in ("TCP", "UDP"):
        raise Stop(400, f"{who}: TCP or UDP.")
    if t and f"AppTier: {t}" not in tiers:
        raise Stop(400, f"{who}: no VM ticked is {t}.")
    out = {"who": who, "port": port.replace(" ", ""), "proto": proto, "tier": f"AppTier: {t}" if t else "", "ip": ""}
    try:
        out["ip"] = str(ipaddress.ip_network(who, strict=False))
    except ValueError:
        pass
    return out


def _policy(c: Ctx, lab, body: dict) -> tuple[list[dict], dict]:
    vms = _picked(lab, body.get("vms"))
    app = str(body.get("app") or "").strip()
    if not itopsplan.VALUE.match(app) or app.lower() == "unclassified":
        raise Stop(400, "The name of your application: letters, digits, spaces, dots or dashes, such as Web shop.")
    other = next((p.name for p in lab.sec.pols.values() if f"AppType: {app}".lower() in [str(x).lower() for x in p.secures]), "")
    if other:
        raise Stop(409, f"{app} has a security policy already. Give another name, or ask an admin to add your VMs to it.")
    tiers, want, rules, shown = {t for *_x, t in vms if t}, set(body.get("rules") or []), [], []
    for x, y in _lines(c, lab, vms):
        if y["k"] in want:
            rules.append({k: x[k] for k in ("dir", "tier", "far", "ip", "proto", "port")})
            shown.append({"from": _said(y["from"]), "to": _said(y["to"]), "what": y["what"], "day": f"{y['day']:,}"})
    more = [_more(x, tiers) for x in (body.get("more") or [])[:20]]
    for x in more:
        shown.append({"from": x["who"], "to": x["tier"].partition(": ")[2] or "Your VMs", "what": f"{x['proto']} {x['port']}", "day": "asked"})
    if not shown:
        raise Stop(400, "Tick or write who must reach your VMs: a policy with no rule lets nobody in.")
    slug = re.sub(r"[^a-z0-9]+", "-", app.lower()).strip("-")[:50]
    answers = [
        _line("app", "Your application", app),
        _table("vms", "Your VMs", [("vm", "VM"), ("tier", "What it does"), ("cl", "Runs on")], [{"vm": v["n"], "tier": t.partition(": ")[2], "cl": e.name} for e, v, t in vms]),
        _table("rules", "Who must reach them", [("from", "From"), ("to", "To"), ("what", "Service"), ("day", "Seen a day")], shown),
    ]
    return answers, {"value": app, "name": f"app-{slug}", "pc": lab.pc_of(vms[0][0]).id, "vms": [{"ref": _ref(e, v), "tier": t.partition(": ")[2]} for e, v, t in vms], "rules": rules, "more": more}


def _ref(e, v: dict) -> str:
    return f"v:{e.id}:{v.get('id') or v['n']}"


def _container(c: Ctx, lab, body: dict) -> tuple[list[dict], dict]:
    name = str(body.get("name") or "").strip()
    if not itopsplan.BOX_NAME.match(name):
        raise Stop(400, "A name of 1 to 75 letters, digits, dots, dashes or underscores, such as shop-data.")
    try:
        tib = round(float(str(body.get("tib") or "").replace(",", ".")), 2)
    except ValueError:
        tib = 0
    if not 0 < tib <= 10000:
        raise Stop(400, "About how much space, in TiB: a number, such as 5.")
    known = {x["id"]: (s["name"], x["name"]) for s in page(c, "container")["sites"] for x in s["clusters"]}
    ids = [i for i in dict.fromkeys(body.get("clusters") or []) if i in known][:20]
    if not ids:
        raise Stop(400, "Tick at least one cluster.")
    where = words(f"{known[i][1]} ({known[i][0]})" if known[i][0] != known[i][1] else known[i][1] for i in ids)
    return [_line("name", "Name", name), _line("tib", "Space", f"{tib:g} TiB"), _line("where", "On", where)], {"name": name, "tib": tib, "clusters": ids}


def _copies(c: Ctx, lab, body: dict) -> tuple[list[dict], dict]:
    vms = _picked(lab, body.get("vms"))
    cl = {e.id: e.name for e, _v, _t in vms}
    if len(cl) > 1:
        raise Stop(400, f"These VMs run on {words(sorted(cl.values()))}: send one demand for each cluster.")
    twice = [(v["n"], p["name"]) for e, v, _t in vms for _pc, p in lab.protected_by(e, v)]
    if twice:
        raise Stop(409, f"{twice[0][0]} has copies already ({twice[0][1]}).")
    app = str(body.get("app") or "").strip()
    slug = re.sub(r"[^a-z0-9]+", "-", app.lower()).strip("-")[:50]
    if len(slug) < 2:
        raise Stop(400, "The name of your application, such as Web shop.")
    every = int(body.get("every") or 0)
    if every not in EVERY:
        raise Stop(400, "Choose how often a copy is made.")
    src = vms[0][0]
    site = next((s for s in page(c, "copies")["sites"] if s["name"] == body.get("site")), None)
    to = next((x["id"] for x in sorted((site or {}).get("clusters") or [], key=lambda x: x["pc"] == lab.pc_of(src).id) if x["id"] != src.id), "")
    if not to:
        raise Stop(400, "Choose the site of the copies: another one than the site of your VMs.")
    start = bool(body.get("start"))
    answers = [
        _line("app", "Your application", app),
        _table("vms", "Your VMs", [("vm", "VM"), ("cl", "Runs on")], [{"vm": v["n"], "cl": e.name} for e, v, _t in vms]),
        _line("every", "A copy", EVERY[every]),
        _line("site", "On the site", site["name"]),
        _line("start", "After a disaster", "They start on that site" if start else "The copies are kept, and nothing starts by itself"),
    ]
    return answers, {"name": f"pp-{slug}", "vms": [{"ref": _ref(e, v)} for e, v, _t in vms], "to": to, "rpo": every, "plan": start}


MAKE = {"policy": _policy, "container": _container, "copies": _copies}


def send(c: Ctx, kind: str, body: dict) -> Demand:
    """A demand for a manager, then for the admins. Nothing is written in Prism Central. Activity: "IT demand sent"."""
    from .routes import demands

    k = _on(c, kind)
    if not demands._managers_exist(c):
        raise Stop(409, "Nobody can approve yet: no group has the Manager right. Tell an admin.")
    lab = itopsplan.Lab(c)
    answers, ask = MAKE[kind](c, lab, body)
    why = " ".join(str(body.get("why") or "").split())[:2000]
    if len(why) < 10:
        raise Stop(400, "What it is for: a sentence, ten characters or more.")
    answers.append(_line("why", "What it is for", why, "long"))
    needed = None
    if body.get("needed"):
        try:
            needed = dt.date.fromisoformat(str(body["needed"]))
        except ValueError:
            raise Stop(400, "Needed by: choose a date.") from None
        if needed < dt.date.today():
            raise Stop(400, "The date it is needed by is in the past.")
    num = (c.s.scalar(select(func.max(Demand.num))) or 0) + 1
    d = Demand(
        num=num,
        form_id=k["form"],
        form_name=k["name"],
        icon=k["icon"],
        who=c.me,
        who_name=c.name,
        answers=json.dumps(answers),
        needed=needed,
        approve=True,
        team="",
        tname="",
        st="wait",
        ask={"op": k["op"], **ask},
    )
    demands._note(c, d, "Sent; a manager approves first")
    c.s.add(d)
    try:
        c.s.flush()
    except IntegrityError:  # two demands at the same moment: the number is unique
        raise Stop(409, "Someone sent a demand at the same moment. Send it again.") from None
    c.audit("IT demand sent", f"{demands.label(d)} {k['name']}", "waits for a manager")
    return d


# ---------- the admin who answers: the operation, filled in


def asked(c: Ctx, demand_id: str) -> dict:
    """What the operation's form starts with. Admins only, once a manager approved."""
    from .routes import demands

    d = open_demand(c, demand_id)
    ask, lab = d.ask, itopsplan.Lab(c)
    out = {k: v for k, v in ask.items() if k != "vms"}
    if "vms" in ask:
        rows = [(x, lab.w.vms.get(x["ref"])) for x in ask["vms"]]
        out["vms"] = [itopsplan.vm_row(lab, x["ref"], *hit) | ({"tier": x["tier"]} if x.get("tier") else {}) for x, hit in rows if hit is not None]
        out["gone"] = sum(1 for _x, hit in rows if hit is None)
    why = next((a["v"] for a in json.loads(d.answers or "[]") if a["f"] == "why"), "")
    notes = [f"{x['who']} must reach {x['tier'].partition(': ')[2] or 'every VM'} on {x['proto']} {x['port']}" for x in ask.get("more") or [] if not x["ip"]]
    return {"id": d.id, "num": demands.label(d), "who": d.who_name or d.who, "op": ask["op"], "why": why, "needed": d.needed.isoformat() if d.needed else "", "notes": notes, "ask": out}


def open_demand(c: Ctx, demand_id: str, op: str = "") -> Demand:
    """The demand an operation answers: approved, not finished, and of this kind."""
    from .routes import demands

    d = c.s.get(Demand, demand_id)
    if d is None or not (d.ask or {}).get("op") or (op and d.ask["op"] != op):
        raise Stop(404, "This IT demand does not exist, or it asks for something else.")
    if d.st == "wait":
        raise Stop(409, f"{demands.label(d)} waits for a manager: nothing is written before.")
    if d.st not in ("todo", "doing"):
        raise Stop(409, f"{demands.label(d)} is finished.")
    return d


def taken(c: Ctx, d: Demand, change: str) -> None:
    """An admin wrote its operation: the person who asked sees who works on it, and the number of the change."""
    from .routes import demands

    d.st, d.taker = "doing", c.me
    demands._note(c, d, f"{c.name} works on it: {change}")


def save_setting(c: Ctx, body: dict) -> dict:
    """What people may ask for, from the settings page: gives the new setting, checked."""
    from .routes import demands

    new = {k: bool(body.get(k)) for k in KINDS} | {"time": str(body.get("time") or LATE).strip()[:40]}
    if any(new[k] for k in KINDS) and not demands._managers_exist(c):
        raise Stop(409, "No group has the Manager right: nobody could approve what people ask for. Give it to a group in People, Groups and rights.")
    return new


def said(cfg: dict) -> str:
    """For Activity."""
    on = [KINDS[k]["name"].lower() for k in KINDS if cfg.get(k)]
    return f"people may ask for {words(on)}" if on else "people may ask for nothing"
