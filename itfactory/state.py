"""What one person sees: everything the pages show, without a single password or private key."""

import datetime as dt
import json
import os
import types
import zoneinfo

from sqlalchemy import func, select

from . import __version__, access, breakglass, config, db, dr, icons, itops, itopsask, memo, menus, ndb, net, red, replication, scanner
from .core import EMERGENCY, Ctx, general, get_setting, in_maint_group, is_local, maintenance, rules, settings_at_once
from .routes import names as name_lists
from .routes import adpasswords, bookings, demands, firststart, freesubnets, licences, network, places, vpcs
from .routes.codes import my_code
from .routes.look import look, look_admin
from .tables import (AccessRequest, Account, LocalAccount, AccountPassword, AccountPlace, AccountServer, ApiCall, ApiEnvironment, ApiForm, ApiModel, CertRequest, Certificate, Dependency, Directory,
                     DueRequest, Element, GroupRight, IpAddress, Person, PersonalSecret, Project, ProjectFile, ProjectLink, ProjectLog,
                     ProjectRequest, ProjectRequestFile, Server, Subnet, Team)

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
    links, keys, places = {}, {}, {}
    for x in s.scalars(select(AccountServer)):
        links.setdefault(x.account_id, []).append(x.server_id)
    unseen = hidden(c)
    for p in s.scalars(select(AccountPlace)):  # 2.7a: a component this person may not see is not named
        if p.element_id not in unseen:
            places.setdefault(p.account_id, ([], []))[0 if p.element_id else 1].append(p.element_id or p.env)
    for account_id, env in s.execute(select(AccountPassword.account_id, AccountPassword.env)):
        keys.setdefault(account_id, []).append(env)
    out = []
    for a in sorted(s.scalars(select(Account)), key=lambda a: (a.name.lower(), a.use.lower())):  # names are encrypted: sorted here
        if not access.can_see(c, a):
            continue
        x = {"id": a.id, "name": a.name, "use": a.use, "desc": a.descr, "cats": a.cats, "restricted": a.restricted, "pwMode": a.pw_mode, "has": keys.get(a.id, []),
             "key": a.public_key, "hasKey": a.secret is not None, "srv": links.get(a.id, []), "teams": a.teams, "approval": a.approval,
             "ask": access.must_ask(c, a), "els": places.get(a.id, ([], []))[0], "envs": sorted(places.get(a.id, ([], []))[1])}
        if c.is_admin:
            x["seenNote"] = a.seen_note
        out.append(x)
    return out


def workflows(c: Ctx) -> dict:
    """Teams, requests to see a password, projects and requests for projects, as this person may see them."""
    s, names = c.s, {}
    nm = lambda p: access.name_of(s, p, names)  # noqa: E731
    access.settle(s)
    accs = {a.id: a for a in s.scalars(select(Account))}
    teams = list(s.scalars(select(Team).order_by(func.lower(Team.name))))
    asks = []
    for x in s.scalars(select(AccessRequest).order_by(AccessRequest.at.desc()).limit(500)):
        a = accs.get(x.account_id)
        if a is None:
            continue
        mine, answer = x.who == c.me, access.can_answer(c, x, a)
        if not (c.is_admin or mine or answer):
            continue
        asks.append({"id": x.id, "account": a.id, "acc": a.label, "who": x.who, "whoName": nm(x.who), "why": x.why, "hours": x.hours, "status": x.status, "by": x.by,
                     "byName": nm(x.by), "note": x.note, "how": x.how, "at": access.ms(x.at), "until": access.ms(x.until), "mine": mine, "canAnswer": answer,
                     "seeable": access.can_see(c, a)})
    seen = lambda k: k.startswith("s|") or (k[2:] in accs and access.can_see(c, accs[k[2:]]))  # noqa: E731
    projects = []
    logs: dict[str, list] = {}
    for g in s.scalars(select(ProjectLog).order_by(ProjectLog.at)):
        logs.setdefault(g.project_id, []).append({"at": access.ms(g.at), "text": g.text})
    plinks: dict[str, list] = {}
    pfiles: dict[str, list] = {}
    for x in s.scalars(select(ProjectLink).order_by(ProjectLink.at)):
        plinks.setdefault(x.project_id, []).append({"id": x.id, "name": x.name, "url": x.url})
    for x in s.execute(select(ProjectFile.id, ProjectFile.project_id, ProjectFile.name, ProjectFile.size, ProjectFile.by, ProjectFile.at).order_by(ProjectFile.at)):
        pfiles.setdefault(x.project_id, []).append({"id": x.id, "name": x.name, "size": x.size, "byName": nm(x.by), "at": access.ms(x.at)})
    from .routes import journal  # 2.6k: what people write themselves
    notes = journal.lines(s, c.me, nm)
    for p in s.scalars(select(Project).order_by(Project.due, Project.start)):
        projects.append({"id": p.id, "title": p.title, "why": p.why, "owner": {"t": p.owner_team} if p.owner_team else {"u": p.owner_user},
                         "ownerName": nm(p.owner_user) if p.owner_user else "",
                         "admin": p.admin, "adminName": nm(p.admin), "start": p.start.isoformat(), "due": p.due.isoformat(), "status": p.status,
                         "objective": p.objective, "critical": p.critical, "firm": p.firm.isoformat() if p.firm else "",
                         "links": [k for k in p.links if seen(k)], "past": p.past, "log": logs.get(p.id, []), "urls": plinks.get(p.id, []), "files": pfiles.get(p.id, []),
                         **(notes.get(p.id) or {"notes": [], "older": 0}), "canChange": bool(access.can_change(c, p))})
    rfiles: dict[str, list] = {}
    for x in s.execute(select(ProjectRequestFile.id, ProjectRequestFile.request_id, ProjectRequestFile.name, ProjectRequestFile.size).order_by(ProjectRequestFile.at)):
        rfiles.setdefault(x.request_id, []).append({"id": x.id, "name": x.name, "size": x.size})
    preqs = [{"id": r.id, "who": r.who, "whoName": nm(r.who), "title": r.title, "why": r.why, "objective": r.objective, "start": r.start.isoformat(), "due": r.due.isoformat(),
              "links": [k for k in r.links if seen(k)], "urls": json.loads(r.urls or "[]"), "files": rfiles.get(r.id, []),
              "status": r.status, "by": r.by, "byName": nm(r.by), "note": r.note, "at": access.ms(r.at)}
             for r in s.scalars(select(ProjectRequest).order_by(ProjectRequest.at.desc()).limit(300)) if c.is_admin or r.who == c.me]
    titles = {p["id"]: p["title"] for p in projects}
    dreqs = [{"id": r.id, "pid": r.project_id, "title": titles.get(r.project_id, ""), "who": r.who, "whoName": nm(r.who), "old": r.old.isoformat(), "new": r.new.isoformat(),
              "why": r.why, "status": r.status, "by": r.by, "byName": nm(r.by), "note": r.note, "at": access.ms(r.at)}
             for r in s.scalars(select(DueRequest).order_by(DueRequest.at.desc()).limit(300)) if c.is_manager or r.who == c.me]
    me = s.get(Person, c.me)
    return {"teams": [{"id": t.id, "name": t.name, "groups": t.groups if c.is_admin else []} for t in teams], "myTeams": sorted(access.my_team_ids(c)),
            "asks": asks, "projects": projects, "preqs": preqs, "dreqs": dreqs, "manager": c.is_manager, "prefs": (me.prefs if me else {}) or {}, "textDef": get_setting(s, "text", {}),
            "persons": [{"id": p.id, "name": p.name or p.id.split("@")[0], "dir": p.dir_id} for p in sorted(s.scalars(select(Person)), key=lambda p: (p.name or p.id).lower())]}


def certificate(x: Certificate, who: dict[str, str]) -> dict:
    return {"id": x.id, "reqId": x.request_id, "who": who.get(x.request_id or "", ""), "name": x.name, "kind": x.kind, "root": x.is_root, "hidden": x.hidden,
            "aliases": x.aliases, "ips": x.ips, "exp": day(x.expires), "soon": soon(x.expires)}


def servers(c: Ctx) -> list[dict]:
    """The rows of Environments. A row that is an Admins-only component (by its FQDN or name) is not shown to users.

    Its accounts keep their own rules: an account a user may see stays in the vault, without that server.
    """
    rows = c.s.scalars(select(Server).order_by(Server.f))
    if not c.is_admin:
        secret = {n.lower() for e in c.s.scalars(select(Element).where(Element.restricted)) for n in [e.name, *(e.fqdns or [])]}
        rows = [x for x in rows if x.f.lower() not in secret]
    return [{"id": x.id, "f": x.f, "ip": x.ip, "env": x.env, "cats": x.cats} for x in rows]


def hidden(c: Ctx) -> set[str]:
    """The components this person may not see: those for admins only; 2.5e: what a reading added for another team (a database of NDB, an application)."""
    if c.is_admin:
        return set()
    mine = access.my_team_ids(c)
    made = c.s.execute(select(Element.id, Element.team).where(Element.meta.op("?")("src")))
    return set(c.s.scalars(select(Element.id).where(Element.restricted))) | {i for i, team in made if not team or team not in mine}


def walk(start: str, links: dict[str, dict[str, str]], unseen: set[str]) -> tuple[dict[str, str], dict[str, str]]:
    """What a component needs, and the hidden ones it reaches through, with how strongly."""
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
    return found, passed


def needs(start: str, links: dict[str, dict[str, str]], unseen: set[str]) -> dict[str, str]:
    """What a component needs. A hidden one is replaced by what it needs itself, so that the map stays true without naming it."""
    return walk(start, links, unseen)[0]


def groups_of(e: Element) -> list[dict]:
    """Its groups, and its network as groups: a vswitch needs one of the switches its NICs go to."""
    return [dict(g) for g in e.groups] + [{"ids": list(dict.fromkeys(n["sw"] for n in v["nics"])), "need": 1, "k": "stop" if v["stop"] else "limit"} for v in e.net if v["nics"]]


def components(c: Ctx) -> list[dict]:
    """The components this person sees. 2.6a: made once for all those who see the same ones (memo.py)."""
    unseen = hidden(c)
    return memo.once(c.s, "components", (c.is_admin, frozenset(unseen)), ("element", "dependency"), lambda: _components(c, unseen))


def _components(c: Ctx, unseen: set[str]) -> list[dict]:
    links: dict[str, dict[str, str]] = {}
    for d in c.s.scalars(select(Dependency).order_by(Dependency.kind.desc(), Dependency.needs_id)):
        links.setdefault(d.element_id, {})[d.needs_id] = d.kind
    every = list(c.s.scalars(select(Element).order_by(func.lower(Element.name))))
    by = {e.id: e for e in every}
    out = []
    for e in every:
        if e.id in unseen:
            continue
        found, passed = walk(e.id, links, unseen)
        # A hidden one's groups and network pass to what needs it: they still decide whether it works.
        groups = [dict(g) for g in e.groups] + [{**g, "k": g["k"] if k == "stop" else "limit"} for h, k in passed.items() for g in groups_of(by[h])]
        groups = [{**g, "ids": ids, "need": min(g["need"], len(ids))} for g in groups if (ids := [i for i in g["ids"] if i not in unseen and i != e.id])]
        net = [{**v, "nics": [n for n in v["nics"] if n["sw"] not in unseen]} for v in e.net]
        out.append({"id": e.id, "name": e.name, "kind": e.kind, "desc": e.descr, "env": e.env, "fqdns": e.fqdns, "ips": e.ips, "restricted": e.restricted, "all": e.everything,
                    "part": "" if not e.part or e.part in unseen else e.part, "net": net, "deps": [{"id": i, "k": k} for i, k in found.items()] + groups,
                    "roles": e.roles or {}, "ranges": e.ranges or [], "nets": e.nets or [], "meta": e.meta or {}, "access": e.access or [],
                    # 2.3c: its team for everyone; where it is (a place, its units) for admins only: users see no rack
                    "team": e.team or "", **({"place": e.place or "", "u": e.u, "uh": e.uh or 1} if c.is_admin else {})})
    return out


def subnets(c: Ctx) -> list[dict]:
    """The subnets this person may use, with their right on each. 2.6a: the rest of each is made once for all those who see the same components."""
    unseen = hidden(c)
    rows = memo.once(c.s, "subnets", frozenset(unseen), ("subnet", "ip_address", "element"), lambda: _subnets(c, unseen), ("ndb:%", "underlay"))
    if not (c.is_admin or menus.manages(c, "network")):  # 2.6d: a group that manages Network sees every subnet, as in Subnets and VLANs
        rows = [(x, who) for x, who in rows if net.right_on(who, c.me, c.role, c.groups)]
    return [x | {"my": net.right_on(who, c.me, c.role, c.groups)} for x, who in rows]


def _subnets(c: Ctx, unseen: set[str]) -> list[tuple[dict, types.SimpleNamespace]]:
    """Every subnet as the pages take it, and what says who may use it."""
    ips: dict[str, list] = {}
    for i in c.s.scalars(select(IpAddress)):
        ips.setdefault(i.subnet_id, []).append({"ip": i.ip, "host": i.host, "fqdn": i.fqdn, "fn": i.fn, "owner": i.owner})
    out, cls, ndbs = [], freesubnets.clusters(c.s, unseen), ndb.everything(c.s)  # the NDB servers read once, not for each subnet
    for x in c.s.scalars(select(Subnet).order_by(Subnet.lo, Subnet.name)):
        who = types.SimpleNamespace(who=x.who, right=x.right, person=x.person, groups=x.groups)
        out.append((freesubnets.subnet_extra(c.s, x, cls, ndbs) | {"id": x.id, "name": x.name, "cidr": x.cidr, "gw": x.gw, "vlan": x.vlan, "cloud": x.cloud,  # 2.4c: its cloud account
                                                                  "who": x.who, "groups": x.groups, "user": x.person,
                    "right": x.right, "envs": x.envs, "els": [e for e in x.els if e not in unseen],
                    "ranges": [r | {"el": ""} if r.get("el") in unseen else r for r in x.ranges], "ips": ips.get(x.id, []), "scan": x.scan,
                    "aliases": x.aliases or []}, who))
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
    """Everything this person sees, for the browser."""
    with settings_at_once(c.s):
        return _build(c)


def _build(c: Ctx) -> dict:
    s, mine = c.s, c.is_admin
    g = general(s)
    names = {d.id: d.name for d in s.scalars(select(Directory))}
    who = dict(s.execute(select(CertRequest.id, CertRequest.who)).all())
    visible = lambda x: mine or x.shared or x.owner == c.me  # noqa: E731
    models = s.execute(select(ApiModel.id, ApiModel.name, ApiModel.ver, ApiModel.titles).order_by(func.lower(ApiModel.name))).all()
    titles = {m.id: m.titles for m in models}
    out = {
        "me": {"id": c.me, "name": c.name, "emergency": c.me == EMERGENCY, "local": is_local(c.me)},
        # 2.3: the Maintenance view; a member of its group signed in without a phone code is told to sign in again
        "mv": {"on": c.is_maint, "needCode": not c.is_maint and in_maint_group(s, c.row.dir_id, c.groups)},
        "code": my_code(c),
        "rules": rules(s),
        "role": c.role, "app": g["name"], "envNames": config.ENVIRONMENTS,
        "maint": maintenance(s),
        "ro": _readonly(c),  # 2.4b: on a read-only server its state; on the primary, the alarms of the read-only servers for the admins
        "servers": servers(c),
        "accounts": accounts(c),
        "secrets": [{"id": x.id, "name": x.name, "type": x.type, "pub": x.public, "keyOf": x.key_of, "added": day(x.added),
                     "user": x.public if x.type == "Password" else "",  # 2.6d: the user name of a password
                     "expires": x.expires.isoformat(timespec="minutes") if x.expires else ""}  # 2.4c: a kubeconfig's nearest expiry
                    for x in s.scalars(select(PersonalSecret).where(PersonalSecret.owner == c.me).order_by(PersonalSecret.added.desc()))],
        "certs": [certificate(x, who) for x in s.scalars(select(Certificate).order_by(Certificate.kind != "CA", Certificate.is_root.desc(), func.lower(Certificate.name)))
                  if mine or not x.hidden],
        "reqs": [{"id": r.id, "who": r.who, "type": r.type, "name": r.name, "aliases": r.aliases, "ips": r.ips, "kind": r.kind, "sent": day(r.sent), "why": r.why,
                  "key": "From a CSR" if r.own_key else "RSA 4096, created here", "status": r.status, "reason": r.reason}
                 for r in s.scalars(select(CertRequest).order_by(CertRequest.sent.desc())) if mine or r.who == c.me],
        "elements": components(c),
        "icons": icons.hashes(s),  # 2.6j: {key: hash}, the pictures of the tools and databases
        "names": {w: {k: v for k, v in name_lists.lists(s, w).items() if k != "had"} for w in ("cat", "type")},
        "tree": name_lists.tree(s),
        "subnets": subnets(c),
        "vlans": get_setting(s, "vlans", {"list": []}).get("list") or [],  # 2.1: VLANs Prism has without addresses
        "vpcFlows": vpcs.flows(s) if mine or vpcs.flows_for_users(s) else None,  # 2.1: Network, VPC traffic
        "dirs": directories(c),
        "groupNames": {f"{r.dir_id}|{r.name}": names.get(r.dir_id, "") for r in s.scalars(select(GroupRight))} if mine else {},
        "map": {f"{r.dir_id}|{r.name}": r.right for r in s.scalars(select(GroupRight).order_by(GroupRight.right, GroupRight.name))} if mine else {},
        "people": sorted(s.scalars(select(Person.id))) if mine else [],
        "models": [{"id": m.id, "name": m.name, "ver": m.ver, "n": len(m.titles)} for m in models],
        "apiEnvs": [{"id": x.id, "model": x.model, "name": x.name, "url": x.url, "login": x.login, "realm": x.realm, "shared": x.shared, "owner": x.owner}
                    for x in s.scalars(select(ApiEnvironment).order_by(func.lower(ApiEnvironment.name))) if visible(x)],
        "forms": [{"id": x.id, "name": x.name, "model": x.model, "op": x.op, "act": titles.get(x.model, {}).get(x.op, ""), "shared": x.shared, "owner": x.owner, "fields": x.fields}
                  for x in s.scalars(select(ApiForm).order_by(func.lower(ApiForm.name))) if visible(x)],
        **workflows(c),
        "book": bookings.everything(c),
        "dem": demands.everything(c) | {"subnetAsk": freesubnets.view(c), "opsAsk": itopsask.offered(c.s)},  # 2.2, 2.5a: the forms built in
        "adpw": adpasswords.view(c),  # 2.2: AD passwords
        "scanFamilies": get_setting(s, "scan", {"families": scanner.FAMILIES}).get("families") or scanner.FAMILIES, "portNames": scanner.PORT_NAMES,
        "calls": [{"id": x.id, "when": moment(x.at), "form": x.form, "env": x.env, "by": x.by, "account": x.account, "result": x.result, "req": x.req, "resp": x.resp}
                  for x in s.scalars((select(ApiCall) if mine else select(ApiCall).where(ApiCall.by == c.me)).order_by(ApiCall.at.desc()).limit(200))],
    }
    out["biz"] = c.is_business  # 2.3c: the Business view in the menu
    out["menus"] = menus.view(c)  # 2.6d: the menus of this person, and Menus and groups for admins
    out["red"] = red.view(c)  # 2.6d: the red button
    out["bgChanged"] = breakglass.changed(c) if c.is_maint else 0  # 2.3c: the break-glass file is out of date (Maintenance menu)
    out["opsN"] = itops.to_approve(c)  # 2.5a: changes of Prism Central this admin can approve (Administration, IT operations)
    out["drN"] = dr.to_answer(c)  # 2.5c: requests of Disaster recovery this admin can answer
    if not menus.sees(c, "secrets"):  # 2.6d: My secrets not given to this person's groups: what is inside stays, unseen
        out["secrets"] = []
    if not mine:  # 2.6d: what the part of Administration of a menu needs, for a group that manages it
        if menus.manages(c, "network"):
            out |= {"vpc": vpcs.everything(s), "autoscan": network.autoscan_view(s)}
        if menus.manages(c, "map"):
            out["places"] = places.view(s)
    if c.role == "Business":  # 2.3c: someone with only the Business right: the shape of the page, nothing of the lab
        out |= {"servers": [], "accounts": [], "secrets": [], "certs": [], "reqs": [], "elements": [], "subnets": [], "vlans": [], "vpcFlows": None, "calls": [],
                "forms": [], "apiEnvs": [], "models": [], "people": []}
    if mine:
        tls = get_setting(s, "tls")
        here, before = db.current_dsn(), db.previous_dsn()
        out |= {
            "web": {"mode": g["mode"], "http": str(g["http"]), "https": str(g["https"]), "cert": g["cert"], "selfExp": tls.get("exp", ""), "host": config.HOST,
                    "behind": not config.TLS, "envHttp": config.HTTP_PORT, "envHttps": config.HTTPS_PORT, "platform": config.PLATFORM},
            "emergency": {k: v for k, v in get_setting(s, "emergency", {"on": False, "changed": ""}).items() if k != "hash"},
            "db": database(here, kind_of(here)), "prevDb": database(before, kind_of(before)) if before else None,
            "totals": {"personal secret": s.scalar(select(func.count()).select_from(PersonalSecret))},
            "look": look_admin(s), "vpc": vpcs.everything(s), "lic": licences.everything(s),
            "autoscan": network.autoscan_view(s),
            "copies": replication.copies(s),  # 2.0: the copies of the app on this database, for Updates and Replication
            "firstStart": firststart.show(s),  # 2.3b: open First start after sign-in, until an admin hides it
            "places": places.view(s),  # 2.3c: Administration, Places and links
        }
    return out


def _readonly(c: Ctx) -> dict | None:
    from . import readonly
    if config.READONLY:
        return {"here": readonly.runtime().view(), "mine": readonly.opened_by(c.me), "most": 30}
    if c.is_admin or c.is_maint:
        alarms = readonly.alarms(c.s)
        return {"alarms": alarms} if alarms else None
    return None


def public(s) -> dict:
    """What the sign-in page needs, before anyone signed in."""
    m = maintenance(s)
    e = get_setting(s, "emergency", {"on": False})
    ro = None
    if config.READONLY:  # 2.4b: the sign-in page of a read-only server shows its state, and its locked page while it waits
        from . import readonly
        ro = readonly.runtime().view()
    return {"app": general(s)["name"], "version": __version__, "maint": {"on": m["on"], "mode": m["mode"], "msg": m["msg"], "until": m["until"]}, "readonly": ro,
            "dirs": [{"id": d.id, "name": d.name, "type": d.type} for d in s.scalars(select(Directory).where(Directory.on).order_by(Directory.created))],
            # 2.3: the sign-in page offers the local accounts when the emergency account is on, or a named local account exists
            "emergency": bool(e.get("on")) or bool(s.scalar(select(func.count()).select_from(LocalAccount).where(LocalAccount.on))), "look": look(s),
            "red": {"on": red.closed_all(s), "at": red.state(s).get("at", "") if red.closed_all(s) else ""}}  # 2.6d: the red page, before signing in
