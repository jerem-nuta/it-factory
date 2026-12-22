"""2.4c: Clouds (Jerem, 17 December 15:47), as the doc "Clouds: the company's providers and each person's own (2.4c)" and screens 14, 15 have it.

Administration, Clouds (admins): the providers the company uses, and its cloud accounts: ids, regions, environments, the team that owns
each and who sees it, the console address, the vault accounts that hold its keys, its place on the map, and the subnets of Network that
are in it. My clouds (everyone): a person's own accounts, their keys in My secrets, seen by their owner only; admins see only that they
exist (provider, account id, owner, last change: decision 9). Share with my team; Ask to make it a company cloud, which an admin approves.

Typed and kept in 2.4c: IT Factory calls no cloud API, and nothing leaves the lab (decision 13). Reading AWS, Azure and Google Cloud comes
in 2.6, with their security.
"""

import re

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..answer import APIRouter
from .. import access
from ..core import Ctx, Stop, admin, get_setting, put_setting, signed_in
from ..tables import Account, CloudAccount, PersonalSecret, Place, Subnet, Team, now

router = APIRouter(prefix="/api")
PROVIDERS = [{"id": "aws", "name": "AWS", "how": "Typed; read from 2.6"}, {"id": "azure", "name": "Microsoft Azure", "how": "Typed; read from 2.6"},
             {"id": "gcp", "name": "Google Cloud", "how": "Typed; read from 2.6"}, {"id": "ovh", "name": "OVHcloud", "how": "Typed"},
             {"id": "scaleway", "name": "Scaleway", "how": "Typed"}, {"id": "nc2", "name": "Nutanix NC2", "how": "Read through its Prism Central"}]
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,28}$")
NAME = re.compile(r"^[^\x00-\x1f<>]{1,80}$")
SEEN_COMPANY = {"all", "team", "admins"}
SEEN_MINE = {"me", "team"}


def providers(s) -> list[dict]:
    """The providers, each on or off; the six of 2.4c, and those an admin added."""
    kept = get_setting(s, "clouds", {"providers": []}).get("providers") or []
    by = {x["id"]: x for x in kept}
    out = [{**p, "on": by.get(p["id"], {}).get("on", True)} for p in PROVIDERS]
    out += [x for x in kept if x["id"] not in {p["id"] for p in PROVIDERS}]
    return out


def _provider(s, pid: str, on_only: bool = True) -> dict:
    p = next((x for x in providers(s) if x["id"] == pid), None)
    if p is None:
        raise Stop(400, "Choose a provider of the list.")
    if on_only and not p.get("on", True):
        raise Stop(409, f"{p['name']} is turned off by the admins.")
    return p


def _subnets(s, cid: str) -> list[dict]:
    return [{"id": x.id, "cidr": x.cidr, "name": x.name, "vlan": x.vlan} for x in s.scalars(select(Subnet).where(Subnet.cloud == cid).order_by(Subnet.lo))]


def _full(s, x: CloudAccount) -> dict:
    """Everything about an account: for admins (company accounts), and for its owner (their own)."""
    vault = {a.id: a.label for a in s.scalars(select(Account).where(Account.id.in_(x.vault or [""])))}
    place = s.get(Place, x.place) if x.place else None
    return {"id": x.id, "provider": x.provider, "name": x.name, "ids": x.ids or {}, "regions": x.regions or [], "envs": x.envs or [], "team": x.team, "seen": x.seen,
            "console": x.console, "vault": [{"id": i, "name": vault.get(i, "an account removed")} for i in x.vault or []], "secrets": list(x.secrets or []),
            "place": x.place, "placeName": place.name if place else "", "purpose": x.purpose, "state": x.state, "at": x.at.isoformat(timespec="minutes"),
            "changed": x.changed.isoformat(timespec="minutes"), "by": x.by, "subnets": _subnets(s, x.id), "mine": False}


def _exists(x: CloudAccount) -> dict:
    """Only that it exists: what admins see of a person's own account (decision 9)."""
    first = next(iter((x.ids or {}).values()), "")
    return {"id": x.id, "provider": x.provider, "account": first, "owner": x.owner, "changed": x.changed.isoformat(timespec="minutes"), "state": x.state}


class CloudIn(BaseModel):
    """A cloud account, as typed."""
    provider: str = Field(max_length=30)
    name: str = Field(max_length=80)
    ids: dict[str, str] = Field(default_factory=dict)
    regions: list[str] = Field(default_factory=list, max_length=20)
    envs: list[str] = Field(default_factory=list, max_length=10)
    team: str = Field("", max_length=32)
    seen: str = Field("all", max_length=10)
    console: str = Field("", max_length=300)
    vault: list[str] = Field(default_factory=list, max_length=10)
    secrets: list[str] = Field(default_factory=list, max_length=10)
    place: str = Field("", max_length=32)
    purpose: str = Field("", max_length=200)


def _fill(c: Ctx, x: CloudAccount, body: CloudIn, mine: bool) -> None:
    s = c.s
    _provider(s, body.provider, on_only=mine)
    name = body.name.strip()
    if not NAME.match(name):
        raise Stop(400, "Give it a name, such as aws-prod.")
    ids = {k: v.strip()[:120] for k, v in body.ids.items() if k in ("account", "tenant", "subscription", "project") and v.strip()}
    if not ids:
        raise Stop(400, "Give its account id (or tenant and subscription, or project).")
    if body.console.strip() and not body.console.strip().startswith("https://"):
        raise Stop(400, "The console: an https:// address, for people. IT Factory calls nothing.")
    x.provider, x.name, x.ids, x.purpose, x.console = body.provider, name, ids, body.purpose.strip(), body.console.strip()
    x.regions = [r.strip()[:60] for r in body.regions if r.strip()]
    if mine:
        known = {p.id for p in s.scalars(select(PersonalSecret).where(PersonalSecret.owner == c.me))}
        if any(i not in known for i in body.secrets):
            raise Stop(400, "Keys: your own secrets only.")
        x.secrets = list(body.secrets)
        return
    if body.seen not in SEEN_COMPANY:
        raise Stop(400, "Who sees it: everyone, its team, or admins only.")
    if body.team and s.get(Team, body.team) is None:
        raise Stop(400, "This team does not exist any more.")
    if body.seen == "team" and not body.team:
        raise Stop(400, "Choose the team that sees it.")
    if any(s.get(Account, i) is None for i in body.vault):
        raise Stop(400, "A vault account you chose is not in the vault any more.")
    p = s.get(Place, body.place) if body.place else None
    if body.place and (p is None or p.kind != "site"):
        raise Stop(400, "Its place on the map: a site of Places and links, a cloud site in its region.")
    x.envs = [e for e in body.envs if e][:10]
    x.team, x.seen, x.vault, x.place = body.team, body.seen, list(body.vault), body.place


def _company(c: Ctx, cid: str) -> CloudAccount:
    x = c.s.get(CloudAccount, cid)
    if x is None or x.owner:
        raise Stop(404, "This cloud account is not there any more.")
    return x


# ---------- Administration, Clouds (admins)

@router.get("/clouds")
def clouds(c: Ctx = Depends(admin)):
    """Administration, Clouds: GET /api/clouds. Admins only. Every company account in full; of a person's own, only that it exists."""
    s = c.s
    rows = s.scalars(select(CloudAccount).order_by(CloudAccount.name)).all()
    return {"providers": providers(s), "accounts": [_full(s, x) for x in rows if not x.owner],
            "personal": [_exists(x) for x in rows if x.owner], "teams": [{"id": t.id, "name": t.name} for t in s.scalars(select(Team).order_by(Team.name))],
            "places": _sites(s), "vault": [{"id": a.id, "name": a.label} for a in s.scalars(select(Account).order_by(Account.name, Account.use))],
            "free": [{"id": n.id, "cidr": n.cidr, "name": n.name} for n in s.scalars(select(Subnet).where(Subnet.cloud == "").order_by(Subnet.lo).limit(2000))]}


def _sites(s) -> list[dict]:
    """The sites of Places and links, cloud sites first, each with its region: where a cloud account can sit on the map."""
    regions = {p.id: p.name for p in s.scalars(select(Place).where(Place.kind == "region"))}
    sites = s.scalars(select(Place).where(Place.kind == "site").order_by(Place.name)).all()
    out = [{"id": p.id, "name": p.name, "region": regions.get(p.parent, ""), "cloud": (p.meta or {}).get("type") == "cloud"} for p in sites]
    return sorted(out, key=lambda x: not x["cloud"])


class ProvidersIn(BaseModel):
    """The providers, on or off, and those an admin added."""
    on: dict[str, bool] = Field(default_factory=dict)
    add: str = Field("", max_length=40)


@router.put("/clouds/providers")
def set_providers(body: ProvidersIn, c: Ctx = Depends(admin)):
    """Turn providers on or off, add one: PUT /api/clouds/providers. Admins only. Activity: "Cloud providers changed"."""
    s = c.s
    cur = providers(s)
    out = [{**p, "on": body.on.get(p["id"], p.get("on", True))} for p in cur]
    if body.add.strip():
        name = body.add.strip()
        pid = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:28]
        if not SLUG.match(pid) or any(p["id"] == pid for p in out):
            raise Stop(400, f"{name}: a new name, of letters and digits.")
        out.append({"id": pid, "name": name[:40], "how": "Typed", "on": True})
    put_setting(s, "clouds", {"providers": [{"id": p["id"], "name": p["name"], "how": p.get("how", "Typed"), "on": p["on"]} for p in out]})
    c.audit("Cloud providers changed", "", ", ".join(f"{p['name']}: {'on' if p['on'] else 'off'}" for p in out))
    c.s.commit()
    return clouds(c)


@router.post("/clouds/accounts")
def add_account(body: CloudIn, c: Ctx = Depends(admin)):
    """Add a company cloud account: POST /api/clouds/accounts. Admins only. Activity: "Cloud account added"."""
    x = CloudAccount(owner="", state="company", by=c.name or c.me)
    _fill(c, x, body, mine=False)
    c.s.add(x)
    c.audit("Cloud account added", x.name, f"{x.provider}, {', '.join(f'{k} {v}' for k, v in x.ids.items())}")
    c.s.commit()
    return clouds(c)


@router.put("/clouds/accounts/{cloud_id}")
def change_account(cloud_id: str, body: CloudIn, c: Ctx = Depends(admin)):
    """Change a company cloud account: PUT /api/clouds/accounts/{cloud_id}. Admins only. Activity: "Cloud account changed"."""
    x = _company(c, cloud_id)
    _fill(c, x, body, mine=False)
    x.changed, x.by = now(), c.name or c.me
    c.audit("Cloud account changed", x.name)
    c.s.commit()
    return clouds(c)


@router.delete("/clouds/accounts/{cloud_id}")
def delete_account(cloud_id: str, c: Ctx = Depends(admin)):
    """Remove a company cloud account: DELETE /api/clouds/accounts/{cloud_id}. Its subnets stay in Network. Activity: "Cloud account removed"."""
    x = _company(c, cloud_id)
    for n in c.s.scalars(select(Subnet).where(Subnet.cloud == x.id)):
        n.cloud = ""
    c.s.delete(x)
    c.audit("Cloud account removed", x.name)
    c.s.commit()
    return clouds(c)


@router.post("/clouds/accounts/{cloud_id}/approve")
def approve(cloud_id: str, c: Ctx = Depends(admin)):
    """Make a person's own account a company cloud, as they asked: POST /api/clouds/accounts/{cloud_id}/approve. Admins only.

    Its keys stay in its owner's My secrets: add vault accounts for the company. Activity: "Cloud account made a company cloud".
    """
    x = c.s.get(CloudAccount, cloud_id)
    if x is None or x.state != "asked":
        raise Stop(409, "Nobody asks to make this account a company cloud now.")
    who = x.owner
    x.owner, x.state, x.secrets, x.seen, x.changed, x.by = "", "company", [], "admins", now(), c.name or c.me
    x.meta = {**(x.meta or {}), "from": who}
    c.audit("Cloud account made a company cloud", x.name, f"asked by {who}; seen by admins only until it is set")
    c.s.commit()
    return clouds(c)


@router.post("/clouds/accounts/{cloud_id}/refuse")
def refuse(cloud_id: str, c: Ctx = Depends(admin)):
    """Leave a person's account their own: POST /api/clouds/accounts/{cloud_id}/refuse. Admins only."""
    x = c.s.get(CloudAccount, cloud_id)
    if x is None or x.state != "asked":
        raise Stop(409, "Nobody asks to make this account a company cloud now.")
    x.state, x.changed = "personal", now()
    c.audit("Cloud account left personal", "", x.provider)
    c.s.commit()
    return clouds(c)


class SubnetLink(BaseModel):
    """A subnet of Network put in a company cloud account, or taken out."""
    subnet: str = Field(max_length=32)
    on: bool = True


@router.put("/clouds/accounts/{cloud_id}/subnets")
def link_subnet(cloud_id: str, body: SubnetLink, c: Ctx = Depends(admin)):
    """Put a subnet of Network in a company cloud account, or take it out: PUT /api/clouds/accounts/{cloud_id}/subnets. Admins only.

    The subnet stays in Network as it is; the map draws it inside the account. Activity: "Subnet put in a cloud account" or "taken out of".
    """
    x = _company(c, cloud_id)
    n = c.s.get(Subnet, body.subnet)
    if n is None:
        raise Stop(404, "This subnet is not in Network any more.")
    if body.on:
        if n.cloud and n.cloud != x.id:
            raise Stop(409, f"{n.cidr} is in another cloud account: take it out there first.")
        n.cloud = x.id
        c.audit("Subnet put in a cloud account", x.name, n.cidr)
    else:
        if n.cloud != x.id:
            raise Stop(409, f"{n.cidr} is not in {x.name}.")
        n.cloud = ""
        c.audit("Subnet taken out of a cloud account", x.name, n.cidr)
    c.s.commit()
    return clouds(c)


# ---------- My clouds (everyone)

def _visible_company(c: Ctx, x: CloudAccount) -> bool:
    if c.is_admin:
        return True
    return x.seen == "all" or (x.seen == "team" and x.team in access.my_team_ids(c))


@router.get("/my-clouds")
def my_clouds(c: Ctx = Depends(signed_in)):
    """My clouds: GET /api/my-clouds. Your own accounts, those of your team that were shared with it, and the company's you may see."""
    s = c.s
    teams = access.my_team_ids(c)
    rows = s.scalars(select(CloudAccount).order_by(CloudAccount.name)).all()
    mine = [_full(s, x) | {"mine": True} for x in rows if x.owner == c.me]
    shared = [_full(s, x) | {"secrets": [], "owner": x.owner} for x in rows if x.owner and x.owner != c.me and x.seen == "team" and x.team in teams]
    company = [{k: v for k, v in _full(s, x).items() if k not in ("vault",)} for x in rows if not x.owner and _visible_company(c, x)]
    keys = [{"id": p.id, "name": p.name, "type": p.type} for p in s.scalars(select(PersonalSecret).where(PersonalSecret.owner == c.me).order_by(PersonalSecret.name))]
    return {"mine": mine, "shared": shared, "company": company, "providers": [p for p in providers(s) if p.get("on", True)], "keys": keys,
            "teams": [{"id": t.id, "name": t.name} for t in s.scalars(select(Team).order_by(Team.name)) if t.id in teams]}


def _own(c: Ctx, cid: str) -> CloudAccount:
    x = c.s.get(CloudAccount, cid)
    if x is None or x.owner != c.me:
        raise Stop(404, "This cloud account is not one of yours.")
    return x


@router.post("/my-clouds")
def add_mine(body: CloudIn, c: Ctx = Depends(signed_in)):
    """Add one of your own cloud accounts: POST /api/my-clouds. Seen by you only. Activity: "My cloud added" (the provider only)."""
    x = CloudAccount(owner=c.me, state="personal", seen="me", by=c.name or c.me)
    _fill(c, x, body, mine=True)
    c.s.add(x)
    c.audit("My cloud added", "", x.provider)
    c.s.commit()
    return my_clouds(c)


@router.put("/my-clouds/{cloud_id}")
def change_mine(cloud_id: str, body: CloudIn, c: Ctx = Depends(signed_in)):
    """Change one of your own cloud accounts: PUT /api/my-clouds/{cloud_id}."""
    x = _own(c, cloud_id)
    _fill(c, x, body, mine=True)
    x.changed = now()
    c.audit("My cloud changed", "", x.provider)
    c.s.commit()
    return my_clouds(c)


@router.delete("/my-clouds/{cloud_id}")
def delete_mine(cloud_id: str, c: Ctx = Depends(signed_in)):
    """Remove one of your own cloud accounts: DELETE /api/my-clouds/{cloud_id}. Its keys stay in My secrets."""
    x = _own(c, cloud_id)
    c.s.delete(x)
    c.audit("My cloud removed", "", x.provider)
    c.s.commit()
    return my_clouds(c)


class ShareIn(BaseModel):
    """The team to share with; empty: stop sharing."""
    team: str = Field("", max_length=32)


@router.post("/my-clouds/{cloud_id}/share")
def share(cloud_id: str, body: ShareIn, c: Ctx = Depends(signed_in)):
    """Share with my team, or stop: POST /api/my-clouds/{cloud_id}/share. The team sees the account, never your keys."""
    x = _own(c, cloud_id)
    if body.team and body.team not in access.my_team_ids(c):
        raise Stop(400, "One of your own teams.")
    x.team, x.seen, x.changed = body.team, "team" if body.team else "me", now()
    c.audit("My cloud shared" if body.team else "My cloud no longer shared", "", x.provider)
    c.s.commit()
    return my_clouds(c)


@router.post("/my-clouds/{cloud_id}/ask")
def ask(cloud_id: str, c: Ctx = Depends(signed_in)):
    """Ask to make it a company cloud: POST /api/my-clouds/{cloud_id}/ask. An admin approves it in Administration, Clouds."""
    x = _own(c, cloud_id)
    if x.state == "asked":
        raise Stop(409, "You asked already: an admin answers in Administration, Clouds.")
    x.state, x.changed = "asked", now()
    c.audit("My cloud offered to the company", x.name, x.provider)
    c.s.commit()
    return my_clouds(c)
