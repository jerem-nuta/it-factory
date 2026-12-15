"""2.2: Ask for a subnet. Subnets are handed out only from the free ones, already on the switches.

A person cannot know the VLAN or the range (Jerem, 15 December), so the form never asks for them. They say:
- the environment;
- one site, or stretched across two sites;
- for each site, a region (the region of a Prism Central), then the clusters of that region to apply it to;
- what it is for, about how many machines, cluster pool or fixed addresses, firewall openings, and why.

IT Factory never computes a new range or VLAN (Jerem's choice). An admin marks subnets Free; a stretched subnet is defined
by an admin too: its two sites, the clusters it reaches on each, and how it is stretched. After the manager approves, the
team that answers gets the free subnets that fit, the smallest first, gives one, and the demand is done.

What fits a demand:
- free, and not given;
- of its environment (a subnet with no environment fits any);
- stretched when the demand is stretched, one site when it is not: a stretched subnet is never proposed for a one-site
  demand (they are kept for those who need them), though the team can choose any free subnet by hand;
- it reaches every cluster chosen (Used on, its names on the clusters, and its stretched sites);
- room for the machines and a fifth more to grow: its size less the network, broadcast and gateway addresses.

A free subnet cannot have addresses taken in it (routes/network.py), and is marked free only with no address taken.
"""

import datetime as dt
import ipaddress
import json
import math
import re

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .. import config, net, prism
from ..core import Ctx, Stop, admin, get_setting, put_setting, signed_in
from ..tables import Demand, Element, IpAddress, Setting, Subnet, Team, now
from . import demands

router = APIRouter(prefix="/api")

FORM_ID = "subnet"  # demands sent with Ask for a subnet; no form row: the form is built in
FORM_NAME = "Ask for a subnet"
NOREG = "Without a region"  # clusters whose Prism Central has no region (2.1, Edit, On the map by levels)
ASK = {"on": False, "approve": True, "team": "", "time": "2 working days"}
GROW = 1.2  # room for a fifth more machines
HOW = {"fvn": "Flow Virtual Networking layer-2 stretch", "fabric": "the VLAN on both fabrics"}
IP = {"pool": "From the cluster pool (IPAM)", "fixed": "Fixed: set on each VM"}
# The plain questions: checked like the fields of any IT demand form (routes/demands.py)
FIELDS = [
    {"id": "what", "kind": "text", "label": "What it is for", "req": True, "max": 80},
    {"id": "n", "kind": "number", "label": "About how many machines", "req": True, "min": 1, "max": 4000},
    {"id": "fw", "kind": "table", "label": "Firewall openings", "rows": 20,
     "cols": [{"id": "to", "label": "To", "kind": "text", "opts": []}, {"id": "port", "label": "Port", "kind": "number", "opts": [], "min": 1, "max": 65535},
              {"id": "proto", "label": "Protocol", "kind": "list", "opts": ["TCP", "UDP"]}]},
    {"id": "why", "kind": "long", "label": "Why", "req": True, "min": 10},
]


# ---------- where clusters are, and what a subnet reaches

def clusters(s, hidden: set[str] | None = None) -> dict[str, dict]:
    """Every Nutanix cluster with its region: the region of the Prism Central that manages it, else Without a region."""
    hidden = hidden or set()
    els = list(s.scalars(select(Element).where(Element.kind.in_((*prism.NX_KINDS, "Prism Central")))))
    pcs = {e.id: e for e in els if e.kind == "Prism Central"}
    out = {}
    for e in sorted(els, key=lambda e: e.name.lower()):
        if e.kind == "Prism Central" or e.id in hidden:
            continue
        pc = pcs.get((e.meta or {}).get("pc", ""))
        out[e.id] = {"id": e.id, "name": e.name, "pc": pc.name if pc else "", "region": ((pc.meta or {}).get("region") if pc else "") or NOREG}
    return out


def regions(cls: dict[str, dict]) -> list[dict]:
    """The regions, each with its clusters; Without a region last."""
    by: dict[str, list] = {}
    for x in cls.values():
        by.setdefault(x["region"], []).append(x)
    return [{"name": r, "clusters": by[r]} for r in sorted(by, key=lambda r: (r == NOREG, r.lower()))]


def room(x: Subnet) -> int:
    """Addresses for machines: all of it, less the network, broadcast and gateway addresses."""
    return max(0, x.hi - x.lo + 1 - 3)


def need(n: float) -> int:
    """Addresses needed for about n machines, with a fifth more to grow."""
    return math.ceil(max(1, n) * GROW)


def reach(x: Subnet) -> set[str]:
    """The clusters a subnet works on: Used on, its names on the clusters, and its stretched sites."""
    out = set(x.els or []) | {a.get("cl") for a in (x.aliases or []) if a.get("cl")}
    if (x.stretch or {}).get("on"):
        out |= {c for site in x.stretch.get("sites", []) for c in site.get("cls", [])}
    return out


def stretched(x: Subnet) -> bool:
    """Whether an admin defined it as stretched across two sites."""
    return bool((x.stretch or {}).get("on"))


def fits(x: Subnet, ask: dict) -> bool:
    """Whether a subnet fits a demand (see the top of this file)."""
    chosen = {c for site in ask.get("sites", []) for c in site.get("cls", [])}
    return (x.free and not x.given and (not x.envs or ask.get("env") in x.envs) and stretched(x) == bool(ask.get("st"))
            and room(x) >= need(ask.get("n", 1)) and chosen <= reach(x))


def fitting(s, ask: dict) -> list[Subnet]:
    """The free subnets that fit, the smallest first, then by range."""
    return sorted((x for x in s.scalars(select(Subnet).where(Subnet.free)) if fits(x, ask)), key=lambda x: (room(x), x.lo))


def prism_vms(s) -> tuple[set[int], set[str]]:
    """The addresses of the VMs Prism Central gave (2.1, setting vms:<cluster id>), and the ranges of their subnets."""
    ips, cidrs = set(), set()
    for row in s.scalars(select(Setting).where(Setting.key.like("vms:%"))):
        for v in (row.value or {}).get("vms", []):
            ips.update(net.num(a) for a in v.get("ips", []) if net.is_v4(a))
            cidrs.update(x.get("cidr") for x in v.get("subs", []) if x.get("cidr"))
    return ips, cidrs


def busy(s, x: Subnet, vms: tuple[set[int], set[str]] | None = None) -> str:
    """Why a subnet is in use, or "": an address taken, or a VM in Prism in it."""
    taken = s.scalar(select(func.count()).select_from(IpAddress).where(IpAddress.subnet_id == x.id)) or 0
    if taken:
        return f"{taken} address{'es' if taken > 1 else ''} taken"
    ips, cidrs = vms if vms is not None else prism_vms(s)
    if x.cidr in cidrs or any(x.lo <= i <= x.hi for i in ips):
        return "VMs in Prism use it"
    return ""


def _excluded(s, x: Subnet) -> bool | None:
    """Whether the range is among the prefixes kept out of BGP (VPCs and overlay, Underlay); None when no underlay is set."""
    u = get_setting(s, "underlay", {})
    if not (u.get("tep") or u.get("excl")):
        return None
    me = ipaddress.ip_network(x.cidr)
    for p in re.findall(r"\d+\.\d+\.\d+\.\d+/\d+", u.get("excl", "")):
        try:
            if me.subnet_of(ipaddress.ip_network(p, strict=False)):
                return True
        except ValueError:
            continue
    return False


def checks(s, x: Subnet, cls: dict[str, dict]) -> list[dict]:
    """What is checked on a stretched subnet, shown in Network: ok or not, in plain words."""
    st = x.stretch or {}
    if not st.get("on"):
        return []
    sites = st.get("sites", [])
    out = [{"ok": len(sites) == 2 and all(site.get("cls") for site in sites), "text": "Reaches a cluster on each site"},
           {"ok": all(cls.get(c, {}).get("region") == site.get("region") for site in sites for c in site.get("cls", [])),
            "text": "Each cluster is in the region of its site"}]
    ex = _excluded(s, x)
    if ex is not None:
        out.append({"ok": ex, "text": "Kept out of BGP in the underlay (VPCs and overlay)" if ex else "Not in the prefixes kept out of BGP (VPCs and overlay, Underlay)"})
    return out


# ---------- what the pages read

def view(c: Ctx) -> dict:
    """For IT demands: the built-in form, its regions and clusters, and what the free subnets are like (no range, no VLAN)."""
    s = c.s
    cfg = get_setting(s, "subnetask", ASK)
    hidden = set() if c.is_admin else set(s.scalars(select(Element.id).where(Element.restricted)))
    cls = clusters(s, hidden)
    team = s.get(Team, cfg.get("team", "")) if cfg.get("team") else None
    free = [{"room": room(x), "st": stretched(x), "envs": x.envs or [], "reach": sorted(reach(x) - hidden)}
            for x in s.scalars(select(Subnet).where(Subnet.free)) if not x.given]
    out = {"on": bool(cfg.get("on")), "approve": bool(cfg.get("approve", True)), "team": team.id if team else "", "teamName": team.name if team else "",
           "time": cfg.get("time", ""), "regions": regions(cls), "envs": config.ENVIRONMENTS, "free": free, "grow": GROW}
    return out


def subnet_extra(s, x: Subnet, cls: dict[str, dict]) -> dict:
    """What state.py adds to each subnet: free, stretched, given."""
    st = x.stretch or {}
    return {"free": bool(x.free), "freeAt": x.free_at.date().isoformat() if x.free_at else "", "room": room(x),
            "stretch": {"on": bool(st.get("on")), "how": st.get("how", ""), "howText": HOW.get(st.get("how", ""), ""),
                        "sites": [{"region": site.get("region", ""), "cls": site.get("cls", []), "names": [cls[i]["name"] for i in site.get("cls", []) if i in cls]}
                                  for site in st.get("sites", [])]} if st.get("on") else {"on": False},
            "given": {k: x.given.get(k, "") for k in ("num", "to", "at", "by")} if x.given else {}, "checks": checks(s, x, cls)}


# ---------- admins: the built-in form, free subnets, stretched subnets

class AskIn(BaseModel):
    """What the browser sends to PUT /api/subnet-ask."""
    on: bool = False
    approve: bool = True
    team: str = Field("", max_length=32)
    time: str = Field("", max_length=40)


@router.put("/subnet-ask")
def save_ask(body: AskIn, c: Ctx = Depends(admin)):
    """Ask for a subnet in IT demands: offered or not, a manager first or not, the team that answers. Admins only.

    Activity: "Ask for a subnet changed".
    """
    if body.team and c.s.get(Team, body.team) is None:
        raise Stop(400, "This team does not exist any more.")
    if body.on and body.approve and not demands._managers_exist(c):
        raise Stop(409, "No group has the Manager right: nobody could approve. Give it to a group in Groups and rights, or untick A manager approves first.")
    put_setting(c.s, "subnetask", {"on": body.on, "approve": body.approve, "team": body.team, "time": body.time.strip()})
    c.audit("Ask for a subnet changed", "IT demands", ("offered" if body.on else "not offered") + (", a manager approves first" if body.approve else ""))
    return c.done()


class FreeIn(BaseModel):
    """What the browser sends to PUT /api/free-subnets."""
    ids: list[str] = Field(min_length=1, max_length=500)
    free: bool


@router.put("/free-subnets")
def mark_free(body: FreeIn, c: Ctx = Depends(admin)):
    """Mark subnets free, ready to give through Ask for a subnet, or not free any more. Admins only.

    A subnet is marked free only when no address is taken in it and it was not given through a demand (Release it first).
    Activity: "Subnets marked free" or "Subnets not free any more".
    """
    rows = [x for x in c.s.scalars(select(Subnet).where(Subnet.id.in_(body.ids)).with_for_update())]
    if not rows:
        raise Stop(404, "These subnets do not exist any more.")
    if body.free:
        for x in rows:
            if x.given:
                raise Stop(409, f"{x.name} was given by {x.given.get('num', 'a demand')}: use Release when it is not used any more.")
            taken = c.s.scalar(select(func.count()).select_from(IpAddress).where(IpAddress.subnet_id == x.id)) or 0
            if taken:
                raise Stop(409, f"{x.name}: {taken} address{'es are' if taken > 1 else ' is'} taken in it. A free subnet has none.")
    changed = [x for x in rows if x.free != body.free]
    for x in changed:
        x.free, x.free_at = body.free, now() if body.free else None
    c.audit("Subnets marked free" if body.free else "Subnets not free any more", ", ".join(x.name for x in changed)[:300], f"{len(changed)} subnet{'s' if len(changed) != 1 else ''}")
    return c.done()


@router.get("/free-subnets/suggest")
def suggest(c: Ctx = Depends(admin)):
    """The subnets that look free: not free yet, no address taken, no VM in Prism, and nothing answered their last scan. Admins only."""
    s, vms = c.s, prism_vms(c.s)
    out, unscanned = [], 0
    for x in s.scalars(select(Subnet).where(~Subnet.free).order_by(Subnet.lo)):
        if x.given or busy(s, x, vms):
            continue
        scan = x.scan or {}
        if not scan:
            unscanned += 1
            continue
        if scan.get("results"):
            continue
        out.append({"id": x.id, "name": x.name, "cidr": x.cidr, "vlan": x.vlan, "why": f"No VM in Prism, no address taken, nothing answered the scan of {str(scan.get('at', ''))[:10]}"})
    return {"list": out, "unscanned": unscanned}


class SiteIn(BaseModel):
    """Part of what the browser sends."""
    region: str = Field(max_length=80)
    cls: list[str] = Field(default_factory=list, max_length=40)


class StretchIn(BaseModel):
    """What the browser sends to PUT /api/subnets/{subnet_id}/stretch."""
    on: bool
    how: str = Field("fvn", pattern="^(fvn|fabric)$")
    sites: list[SiteIn] = Field(default_factory=list, max_length=2)


@router.put("/subnets/{subnet_id}/stretch")
def save_stretch(subnet_id: str, body: StretchIn, c: Ctx = Depends(admin)):
    """Stretched across two sites, or not: its two regions, the clusters it reaches on each, and how. Admins only.

    Activity: "Subnet stretched" or "Subnet on one site".
    """
    x = c.s.get(Subnet, subnet_id, with_for_update=True)
    if x is None:
        raise Stop(404, "This subnet does not exist any more.")
    if x.given and body.on != stretched(x):
        raise Stop(409, f"{x.name} was given by {x.given.get('num', 'a demand')}: release it before you change where it works.")
    if not body.on:
        x.stretch = {}
        c.audit("Subnet on one site", x.name)
        return c.done()
    cls = clusters(c.s)
    if len(body.sites) != 2 or body.sites[0].region == body.sites[1].region:
        raise Stop(400, "A stretched subnet works on two sites: choose two different regions.")
    sites = []
    for i, site in enumerate(body.sites, 1):
        ids = list(dict.fromkeys(site.cls))
        if not ids:
            raise Stop(400, f"Site {i}: tick at least one cluster it reaches.")
        wrong = [i_ for i_ in ids if cls.get(i_, {}).get("region") != site.region]
        if wrong:
            raise Stop(400, f"Site {i}: {', '.join(cls[w]['name'] if w in cls else 'a cluster that is gone' for w in wrong)} is not in {site.region}.")
        sites.append({"region": site.region, "cls": ids})
    x.stretch = {"on": True, "how": body.how, "sites": sites}
    c.audit("Subnet stretched", x.name, f"{sites[0]['region']} and {sites[1]['region']}, {HOW[body.how]}")
    return c.done()


@router.post("/subnets/{subnet_id}/release")
def release(subnet_id: str, c: Ctx = Depends(admin)):
    """Put a subnet back to Free: only once no address is taken in it and Prism shows no VM in it. Admins only.

    Its owner goes back to everyone; its name stays. Activity: "Subnet released".
    """
    x = c.s.get(Subnet, subnet_id, with_for_update=True)
    if x is None:
        raise Stop(404, "This subnet does not exist any more.")
    why = busy(c.s, x)
    if why:
        raise Stop(409, f"{x.name} is still in use: {why}.")
    was = x.given.get("num", "") if x.given else ""
    x.free, x.free_at, x.given = True, now(), {}
    x.who, x.groups, x.person, x.right = "all", [], "", "take"
    c.audit("Subnet released", x.name, f"given by {was}" if was else "")
    return c.done()


# ---------- people: asking

class AskSiteIn(BaseModel):
    """Part of what the browser sends."""
    region: str = Field(max_length=80)
    cls: list[str] = Field(min_length=1, max_length=20)


class RequestIn(BaseModel):
    """What the browser sends to POST /api/subnet-requests."""
    env: str = Field(max_length=40)
    st: bool = False
    sites: list[AskSiteIn] = Field(min_length=1, max_length=2)
    ip: str = Field("pool", pattern="^(pool|fixed)$")
    answers: dict = Field(default_factory=dict)  # what, n, fw, why: checked like any IT demand form
    needed: dt.date | None = None


@router.post("/subnet-requests")
def ask(body: RequestIn, c: Ctx = Depends(signed_in)):
    """Send Ask for a subnet: a demand for a free subnet. Anyone signed in, when admins offer it.

    Activity: "IT demand sent".
    """
    s = c.s
    cfg = get_setting(s, "subnetask", ASK)
    if not cfg.get("on"):
        raise Stop(404, "Ask for a subnet is not offered.")
    if body.env not in config.ENVIRONMENTS:
        raise Stop(400, "Choose the environment.")
    if len(body.sites) != (2 if body.st else 1):
        raise Stop(400, "A stretched subnet needs two sites, each with its region and its clusters." if body.st else "Choose one region and its clusters.")
    if body.st and body.sites[0].region == body.sites[1].region:
        raise Stop(400, "The two sites must be in two different regions.")
    hidden = set() if c.is_admin else set(s.scalars(select(Element.id).where(Element.restricted)))
    cls = clusters(s, hidden)
    sites = []
    for i, site in enumerate(body.sites, 1):
        ids = list(dict.fromkeys(site.cls))
        if any(cls.get(x, {}).get("region") != site.region for x in ids):
            raise Stop(400, f"{'Site ' + str(i) if body.st else 'Site'}: choose clusters of {site.region} only.")
        sites.append({"region": site.region, "cls": ids})
    answers, _ = demands.check_answers(c, {"fields": FIELDS}, body.answers)
    n = next(a["v"] for a in answers if a["f"] == "n")
    where = [{"f": "env", "label": "Environment", "kind": "text", "show": body.env, "v": body.env},
             {"f": "where", "label": "Where it must work", "kind": "text", "show": "Stretched across two sites" if body.st else "On one site",
              "v": "Stretched across two sites" if body.st else "On one site"}]
    for i, site in enumerate(sites, 1):
        text = f"{site['region']}: {', '.join(cls[x]['name'] for x in site['cls'])}"
        where.append({"f": f"site{i}", "label": f"Site {i}" if body.st else "Site", "kind": "text", "show": text, "v": text})
    where.append({"f": "ip", "label": "Addresses of the VMs", "kind": "text", "show": IP[body.ip], "v": IP[body.ip]})
    if body.needed and body.needed < dt.date.today():
        raise Stop(400, "The date it is needed by is in the past.")
    team = s.get(Team, cfg.get("team", "")) if cfg.get("team") else None
    num = (s.scalar(select(func.max(Demand.num))) or 0) + 1
    d = Demand(num=num, form_id=FORM_ID, form_name=FORM_NAME, icon="net", who=c.me, who_name=c.name, answers=json.dumps(where + answers),
               needed=body.needed, approve=bool(cfg.get("approve", True)), team=team.id if team else "", tname=team.name if team else "",
               st="wait" if cfg.get("approve", True) else "todo", ask={"env": body.env, "st": body.st, "sites": sites, "n": n, "ip": body.ip})
    demands._note(c, d, "Sent" + ("; a manager approves first" if d.approve else ""))
    s.add(d)
    try:
        s.flush()
    except IntegrityError:  # two demands at the same moment: the number is unique
        raise Stop(409, "Someone sent a demand at the same moment. Send it again.") from None
    left = len(fitting(s, d.ask))
    c.audit("IT demand sent", f"{demands.label(d)} {FORM_NAME}", ("waits for a manager" if d.approve else f"to {d.tname or 'the admins'}") + f"; {left} free subnet{'s' if left != 1 else ''} fit")
    return c.done(id=d.id, num=demands.label(d), fit=left)


# ---------- the team: giving one

def _demand(c: Ctx, demand_id: str) -> Demand:
    d = c.s.get(Demand, demand_id, with_for_update=True)
    if d is None or d.form_id != FORM_ID or not demands.can_see(c, d):
        raise Stop(404, "This demand does not exist.")
    return d


def _row(x: Subnet, cls: dict[str, dict], best: bool = False) -> dict:
    st = x.stretch or {}
    names = sorted({cls[i]["name"] for i in reach(x) if i in cls})
    return {"id": x.id, "name": x.name, "cidr": x.cidr, "vlan": x.vlan, "gw": x.gw, "room": room(x), "st": stretched(x), "how": HOW.get(st.get("how", ""), ""),
            "sites": [site.get("region", "") for site in st.get("sites", [])] if st.get("on") else [], "reach": names, "envs": x.envs or [], "best": best}


@router.get("/demands/{demand_id}/subnets")
def choices(demand_id: str, c: Ctx = Depends(signed_in)):
    """The free subnets that fit an Ask for a subnet demand, the smallest first, and the other free ones to choose by hand.

    For the team that answers and admins.
    """
    d = _demand(c, demand_id)
    if not demands.can_work(c, d):
        raise Stop(403, "Only the team that answers sees the subnets to give.")
    cls = clusters(c.s)
    fit = fitting(c.s, d.ask)
    ids = {x.id for x in fit}
    others = [_row(x, cls) for x in c.s.scalars(select(Subnet).where(Subnet.free).order_by(Subnet.lo)) if not x.given and x.id not in ids]
    return {"fits": [_row(x, cls, i == 0) for i, x in enumerate(fit)], "others": others, "need": need(d.ask.get("n", 1)), "ask": d.ask,
            "given": d.ask.get("given") or None}


class GiveIn(BaseModel):
    """What the browser sends to POST /api/demands/{demand_id}/subnet."""
    subnet: str = Field(max_length=32)
    name: str = Field(min_length=1, max_length=40)
    owner: str = Field("asker", pattern="^(asker|team|all)$")
    by_hand: bool = Field(False, alias="byHand")


@router.post("/demands/{demand_id}/subnet")
def give(demand_id: str, body: GiveIn, c: Ctx = Depends(signed_in)):
    """Give a free subnet for an Ask for a subnet demand; the demand is then done. The team that answers, or admins.

    A subnet that does not fit (another size, stretched or not, another environment, not on the clusters chosen) is
    given only when chosen by hand. Activity: "Subnet given" and "IT demand done".
    """
    d = _demand(c, demand_id)
    if not demands.can_work(c, d):
        raise Stop(403, "Only the team that answers can give a subnet.")
    if d.st not in ("todo", "doing"):
        raise Stop(409, "This demand is not waiting for the team.")
    x = c.s.get(Subnet, body.subnet, with_for_update=True)
    if x is None or not x.free or x.given:
        raise Stop(409, "This subnet is not free any more. Choose another.")
    fitted = fits(x, d.ask)
    if not fitted and not body.by_hand:
        raise Stop(409, f"{x.name} does not fit this demand. Choose it by hand to give it anyway.")
    if busy(c.s, x):
        raise Stop(409, f"{x.name} is in use: {busy(c.s, x)}. Choose another.")
    ask = dict(d.ask)
    team = c.s.get(Team, d.team) if d.team else None
    x.name = body.name.strip()
    if body.owner == "asker":
        x.who, x.person, x.groups, x.right = "user", d.who, [], "manage"
    elif body.owner == "team" and team and team.groups:
        x.who, x.person, x.groups, x.right = "group", "", list(team.groups), "manage"
    else:
        x.who, x.person, x.groups, x.right = "all", "", [], "take"
    chosen = [i for site in ask.get("sites", []) for i in site.get("cls", [])]
    x.els = list(dict.fromkeys((x.els or []) + [i for i in chosen if c.s.get(Element, i) is not None]))
    if ask.get("env") and ask["env"] not in (x.envs or []):
        x.envs = [e for e in config.ENVIRONMENTS if e in (x.envs or []) + [ask["env"]]]
    x.free, x.free_at = False, None
    x.given = {"demand": d.id, "num": demands.label(d), "to": d.who_name or d.who, "at": now().date().isoformat(), "by": c.name}
    ask["given"] = {"subnet": x.id, "name": x.name, "cidr": x.cidr, "vlan": x.vlan, "gw": x.gw, "byHand": not fitted}
    d.ask = ask
    text = f"Given: {x.name}, " + (f"VLAN {x.vlan}, " if x.vlan else "") + x.cidr + (f", gateway {x.gw}" if x.gw else "") + (", chosen by hand" if ask["given"]["byHand"] else "")
    d.st, d.taker, d.reason = "done", d.taker or c.me, text
    demands._note(c, d, text)
    c.audit("Subnet given", x.name, f"{x.cidr} for {demands.label(d)}" + (", chosen by hand" if ask["given"]["byHand"] else ""))
    c.audit("IT demand done", f"{demands.label(d)} {FORM_NAME}", text)
    return c.done()
