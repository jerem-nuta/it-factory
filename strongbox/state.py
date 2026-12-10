"""What one person sees: everything the pages show, without a single password or private key."""

import datetime as dt
import os
import zoneinfo

from sqlalchemy import func, select

from . import config, db, net
from .core import Ctx, general, get_setting, maintenance
from .tables import (Account, AccountPassword, AccountServer, ApiCall, ApiEnvironment, ApiForm, ApiModel, Certificate, CertRequest, Dependency, Directory,
                     Element, GroupRight, IpAddress, Person, PersonalSecret, Server, Subnet)

try:
    ZONE: dt.tzinfo = zoneinfo.ZoneInfo(os.environ.get("TZ") or "UTC")
except (zoneinfo.ZoneInfoNotFoundError, ValueError):
    ZONE = dt.timezone.utc


def day(t: dt.datetime) -> str:
    t = t.astimezone(ZONE)
    return f"{t.day} {t:%B} {t.year}"


def moment(t: dt.datetime) -> str:
    return f"{day(t)}, {t.astimezone(ZONE):%H:%M}"


def soon(t: dt.datetime) -> str:
    left = (t - dt.datetime.now(dt.timezone.utc)).days
    return "Expired" if left < 0 else "Expires today" if left == 0 else f"{left} day{'s' if left > 1 else ''} left" if left < 45 else ""


def accounts(c: Ctx) -> list[dict]:
    s = c.s
    links, keys = {}, {}
    for x in s.scalars(select(AccountServer)):
        links.setdefault(x.account_id, []).append(x.server_id)
    for account_id, env in s.execute(select(AccountPassword.account_id, AccountPassword.env)):
        keys.setdefault(account_id, []).append(env)
    out = []
    for a in s.scalars(select(Account).order_by(func.lower(Account.name))):
        if a.restricted and not c.is_admin:
            continue
        out.append({"id": a.id, "name": a.name, "desc": a.descr, "cats": a.cats, "restricted": a.restricted, "pwMode": a.pw_mode, "has": keys.get(a.id, []),
                    "key": a.public_key, "hasKey": a.secret is not None, "srv": links.get(a.id, [])})
    return out


def certificate(x: Certificate, who: dict[str, str]) -> dict:
    return {"id": x.id, "reqId": x.request_id, "who": who.get(x.request_id or "", ""), "name": x.name, "kind": x.kind, "root": x.is_root, "hidden": x.hidden,
            "aliases": x.aliases, "ips": x.ips, "exp": day(x.expires), "soon": soon(x.expires)}


def hidden(c: Ctx) -> set[str]:
    """The components this person may not see."""
    return set() if c.is_admin else set(c.s.scalars(select(Element.id).where(Element.restricted)))


def needs(start: str, links: dict[str, dict[str, str]], unseen: set[str]) -> dict[str, str]:
    """What a component needs. A hidden one is replaced by what it needs itself, so that the map stays true without naming it."""
    found: dict[str, str] = {}
    passed: dict[str, str] = {}
    todo = [(start, "stop")]
    while todo:
        at, so_far = todo.pop()
        for other, kind in links.get(at, {}).items():
            k = "stop" if so_far == kind == "stop" else "limit"
            if other in unseen:
                if passed.get(other) not in ("stop", k):
                    passed[other] = k
                    todo.append((other, k))
            elif other != start and found.get(other) != "stop":
                found[other] = k
    return found


def components(c: Ctx) -> list[dict]:
    unseen, links = hidden(c), {}
    for d in c.s.scalars(select(Dependency).order_by(Dependency.kind.desc(), Dependency.needs_id)):
        links.setdefault(d.element_id, {})[d.needs_id] = d.kind
    return [{"id": e.id, "name": e.name, "kind": e.kind, "desc": e.descr, "env": e.env, "fqdns": e.fqdns, "ips": e.ips, "restricted": e.restricted, "all": e.everything,
             "deps": [{"id": i, "k": k} for i, k in needs(e.id, links, unseen).items()]}
            for e in c.s.scalars(select(Element).order_by(func.lower(Element.name))) if e.id not in unseen]


def subnets(c: Ctx) -> list[dict]:
    unseen = hidden(c)
    ips: dict[str, list] = {}
    for i in c.s.scalars(select(IpAddress)):
        ips.setdefault(i.subnet_id, []).append({"ip": i.ip, "host": i.host, "fqdn": i.fqdn, "fn": i.fn, "owner": i.owner})
    out = []
    for x in c.s.scalars(select(Subnet).order_by(Subnet.lo, Subnet.name)):
        my = net.right_on(x, c.me, c.role, c.groups)
        if my:
            out.append({"id": x.id, "name": x.name, "cidr": x.cidr, "gw": x.gw, "vlan": x.vlan, "who": x.who, "groups": x.groups, "user": x.person,
                        "right": x.right, "my": my, "envs": x.envs, "els": [e for e in x.els if e not in unseen],
                        "ranges": [r | {"el": ""} if r.get("el") in unseen else r for r in x.ranges], "ips": ips.get(x.id, [])})
    return out


def directories(c: Ctx) -> list[dict]:
    out = []
    for d in c.s.scalars(select(Directory).order_by(Directory.created)):
        x = {"id": d.id, "name": d.name, "type": d.type, "on": d.on}
        if c.is_admin:
            x |= {"servers": d.config.get("servers", []), "enc": d.config.get("enc", ""), "hasPass": d.secret is not None, "seen": d.config.get("seen", []),
                  "config": {k: v for k, v in d.config.items() if k not in ("idp", "seen")}}
        out.append(x)
    return out


def database(dsn: str, kind: str) -> dict:
    u = db.sqlalchemy_url(dsn)
    return {"kind": kind, "host": u.host or "", "port": str(u.port or 5432), "name": u.database or ""}


def kind_of(dsn: str) -> str:
    if db.sqlalchemy_url(dsn).host == config.BUILTIN_DB:
        return {"docker": "Built in, on Docker", "kubernetes": "Built in, on Kubernetes"}.get(config.PLATFORM, "PostgreSQL server")
    return "External PostgreSQL server"


def build(c: Ctx) -> dict:
    s, mine = c.s, c.is_admin
    g = general(s)
    names = {d.id: d.name for d in s.scalars(select(Directory))}
    who = dict(s.execute(select(CertRequest.id, CertRequest.who)).all())
    visible = lambda x: mine or x.shared or x.owner == c.me  # noqa: E731
    models = s.execute(select(ApiModel.id, ApiModel.name, ApiModel.ver, ApiModel.titles).order_by(func.lower(ApiModel.name))).all()
    titles = {m.id: m.titles for m in models}
    out = {
        "me": {"id": c.me, "name": c.name, "emergency": c.row.dir_id == "local"},
        "role": c.role, "app": g["name"], "envNames": config.ENVIRONMENTS,
        "maint": maintenance(s),
        "servers": [{"id": x.id, "f": x.f, "ip": x.ip, "env": x.env, "cats": x.cats} for x in s.scalars(select(Server).order_by(Server.f))],
        "accounts": accounts(c),
        "secrets": [{"id": x.id, "name": x.name, "type": x.type, "pub": x.public, "keyOf": x.key_of, "added": day(x.added)}
                    for x in s.scalars(select(PersonalSecret).where(PersonalSecret.owner == c.me).order_by(PersonalSecret.added.desc()))],
        "certs": [certificate(x, who) for x in s.scalars(select(Certificate).order_by(Certificate.kind != "CA", Certificate.is_root.desc(), func.lower(Certificate.name)))
                  if mine or not x.hidden],
        "reqs": [{"id": r.id, "who": r.who, "type": r.type, "name": r.name, "aliases": r.aliases, "ips": r.ips, "kind": r.kind, "sent": day(r.sent), "why": r.why,
                  "key": "From a CSR" if r.own_key else "RSA 4096, created here", "status": r.status, "reason": r.reason}
                 for r in s.scalars(select(CertRequest).order_by(CertRequest.sent.desc())) if mine or r.who == c.me],
        "elements": components(c),
        "subnets": subnets(c),
        "dirs": directories(c),
        "groupNames": {f"{r.dir_id}|{r.name}": names.get(r.dir_id, "") for r in s.scalars(select(GroupRight))} if mine else {},
        "map": {f"{r.dir_id}|{r.name}": r.right for r in s.scalars(select(GroupRight).order_by(GroupRight.right, GroupRight.name))} if mine else {},
        "people": list(s.scalars(select(Person.id).order_by(Person.id))) if mine else [],
        "models": [{"id": m.id, "name": m.name, "ver": m.ver, "n": len(m.titles)} for m in models],
        "apiEnvs": [{"id": x.id, "model": x.model, "name": x.name, "url": x.url, "login": x.login, "realm": x.realm, "shared": x.shared, "owner": x.owner}
                    for x in s.scalars(select(ApiEnvironment).order_by(func.lower(ApiEnvironment.name))) if visible(x)],
        "forms": [{"id": x.id, "name": x.name, "model": x.model, "op": x.op, "act": titles.get(x.model, {}).get(x.op, ""), "shared": x.shared, "owner": x.owner, "fields": x.fields}
                  for x in s.scalars(select(ApiForm).order_by(func.lower(ApiForm.name))) if visible(x)],
        "calls": [{"id": x.id, "when": moment(x.at), "form": x.form, "env": x.env, "by": x.by, "account": x.account, "result": x.result, "req": x.req, "resp": x.resp}
                  for x in s.scalars((select(ApiCall) if mine else select(ApiCall).where(ApiCall.by == c.me)).order_by(ApiCall.at.desc()).limit(200))],
    }
    if mine:
        tls = get_setting(s, "tls")
        here, before = db.current_dsn(), db.previous_dsn()
        out |= {
            "web": {"mode": g["mode"], "http": str(g["http"]), "https": str(g["https"]), "cert": g["cert"], "selfExp": tls.get("exp", ""), "host": config.HOST,
                    "behind": not config.TLS, "envHttp": config.HTTP_PORT, "envHttps": config.HTTPS_PORT, "platform": config.PLATFORM},
            "emergency": {k: v for k, v in get_setting(s, "emergency", {"on": False, "changed": ""}).items() if k != "hash"},
            "db": database(here, kind_of(here)), "prevDb": database(before, kind_of(before)) if before else None,
            "totals": {"personal secret": s.scalar(select(func.count()).select_from(PersonalSecret))},
        }
    return out


def public(s) -> dict:
    """What the sign-in page needs, before anyone signed in."""
    m = maintenance(s)
    e = get_setting(s, "emergency", {"on": False})
    return {"app": general(s)["name"], "maint": {"on": m["on"], "mode": m["mode"], "msg": m["msg"], "until": m["until"]},
            "dirs": [{"id": d.id, "name": d.name, "type": d.type} for d in s.scalars(select(Directory).where(Directory.on).order_by(Directory.created))],
            "emergency": bool(e.get("on"))}
