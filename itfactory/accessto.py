"""2.7a: the accounts a person may use on a thing: the card Access of a component, an application, a VM, a row of Environments, an environment.

Jerem, 23 December 2026, 08:13: "When the password / username and people are authorized, can it be available on the server object or the app or
environment ?" The samples 8 to 11 of demo-2.7.

**It gives no right.** An account shows here only when access.can_see says so for this person, as in the vault, and its password is asked with the
same call (POST /api/accounts/<id>/reveal), with the approval and the line in Activity. An account is on a thing when:

- it was linked to it (account_place), or its For is this component (accfor.words): "Prism Central pc-1" shows on pc-1;
- it was linked to a row of Environments (account_server) that has the name or an address of the thing;
- it was linked to an application, and the thing is one of its servers; or to an environment, and the thing is one of its servers.

The servers of an application are the rows of Environments of its VMs (the category AppType), and of the servers it needs.
"""

import re

from sqlalchemy import select

from . import access, accfor, apps, config, menus, state, vmlists
from .core import Ctx, Stop
from .tables import AccessRequest, Account, AccountPassword, AccountPlace, AccountServer, Dependency, Element, Server, Team, now

MOST = 6  # server names written on one line


def _ips(x: Server) -> list[str]:
    return [i for i in re.split(r"[\s,;]+", x.ip or "") if i]


def _names(xs: list[Server]) -> str:
    said = sorted({x.f.partition(".")[0] for x in xs})
    return ", ".join(said[:MOST]) + (f" and {len(said) - MOST} more" if len(said) > MOST else "")


class Access:
    """What one person may use, read once for one page."""

    def __init__(self, c: Ctx):
        self.c, s = c, c.s
        self.unseen = state.hidden(c)
        self.els = {e.id: e for e in s.scalars(select(Element))}
        secret = {n.lower() for e in self.els.values() if e.restricted for n in (e.name, *(e.fqdns or []))} if not c.is_admin else set()
        self.rows = {x.id: x for x in s.scalars(select(Server).order_by(Server.f)) if x.f.lower() not in secret}
        self.accs = {a.id: a for a in sorted(s.scalars(select(Account)), key=lambda a: (a.name.lower(), a.use.lower())) if access.can_see(c, a)}
        self.on_row: dict[str, list[str]] = {}
        for x in s.scalars(select(AccountServer)):
            if x.account_id in self.accs:
                self.on_row.setdefault(x.server_id, []).append(x.account_id)
        self.on_el: dict[str, list[str]] = {}
        self.on_env: dict[str, list[str]] = {}
        for p in s.scalars(select(AccountPlace)):
            if p.account_id in self.accs:
                (self.on_el if p.element_id else self.on_env).setdefault(p.element_id or p.env, []).append(p.account_id)
        self.pw: dict[str, set[str]] = {}
        for aid, env in s.execute(select(AccountPassword.account_id, AccountPassword.env)):
            self.pw.setdefault(aid, set()).add(env)
        access.settle(s)
        self.asks: dict[str, AccessRequest] = {}
        for r in s.scalars(select(AccessRequest).where(AccessRequest.who == c.me, AccessRequest.status.in_(["wait", "open"]))):
            self.asks[r.account_id] = r
        self.seen: set[str] = set()  # an account is once on a page, at its first place

    # ---------- one account
    def one(self, aid: str, where: str, env: str = "") -> dict:
        """An account as the card shows it: where it comes from, the password to ask for, and whether someone must agree first."""
        a, c = self.accs[aid], self.c
        has = self.pw.get(aid, set())
        key = "" if a.pw_mode == "one" else env if env in has else next(iter(sorted(has)), "")
        r, st, until = self.asks.get(aid), "ok", None
        if access.must_ask(c, a):
            st = "ask" if r is None else "wait" if r.status == "wait" else "open"
            until = access.ms(r.until) if r is not None and r.status == "open" and r.until and r.until > now() else None
        return {"id": aid, "name": a.name, "use": a.use, "desc": a.descr, "where": where, "env": key, "has": key in has, "key": a.secret is not None, "st": st, "until": until,
                "max": (a.approval or {}).get("max", 4) if st == "ask" else 0, "by": self.by(a)}

    def by(self, a: Account) -> str:
        """Who answers a request for this account."""
        t = self.c.s.get(Team, (a.approval or {}).get("by") or "") if a.approval else None
        return t.name if t is not None else "Admins"

    def take(self, ids: list[str], where, env: str = "") -> list[dict]:
        """These accounts, those that are not on the page yet; where: the words, or a function of the account."""
        out = []
        for i in sorted(set(ids), key=list(self.accs).index):
            if i not in self.seen:
                self.seen.add(i)
                out.append(self.one(i, where(i) if callable(where) else where, env))
        return out

    # ---------- which ones
    def named(self, e: Element) -> list[str]:
        """Linked to this component, or whose For is this component."""
        w = accfor.words(e.kind, e.name).lower()
        return self.on_el.get(e.id, []) + [a.id for a in self.accs.values() if a.use.lower() == w or a.use.lower().startswith(w + ", ")]

    def rows_of(self, names: list[str], ips: list[str]) -> list[Server]:
        """The rows of Environments with one of these names or addresses."""
        n, i = {x.lower() for x in names if x}, {str(x).lower() for x in ips if x}
        return [x for x in self.rows.values() if x.f.lower() in n or any(a.lower() in i for a in _ips(x))]

    def rows_of_vm(self, v: dict) -> list[Server]:
        """The rows of a VM: one of its addresses; without a known address, its name."""
        ips = {str(a) for a in v.get("ips") or []}
        return [x for x in self.rows.values() if any(a in ips for a in _ips(x)) or (not ips and x.f.partition(".")[0].lower() == v["n"].lower())]

    def apps_of(self, vms: list[dict], els: list[Element]) -> list[Element]:
        """The applications these VMs (by AppType) and these components (an application needs them) are part of."""
        types, ids = {apps.app_of(v).lower() for v in vms} - {""}, {e.id for e in els}
        needs: dict[str, set[str]] = {}
        for d in self.c.s.scalars(select(Dependency).where(Dependency.needs_id.in_(ids))) if ids else []:
            needs.setdefault(d.element_id, set()).add(d.needs_id)
        return [e for e in self.els.values() if apps.is_app(e) and (str(apps.src(e).get("app") or e.name).lower() in types or e.id in needs)]

    def vms_at(self, rows: list[Server]) -> list[dict]:
        """The VMs of these rows."""
        ips, names = {a for x in rows for a in _ips(x)}, {x.f.partition(".")[0].lower() for x in rows}
        out = []
        for kept in vmlists.every(self.c.s).values():
            if any(kept.has_ip(a) for a in ips) or any(kept.called(n) for n in names):
                out += [v for v in kept.vms if ips & {str(a) for a in v.get("ips") or []} or (not v.get("ips") and v["n"].lower() in names)]
        return out

    def said(self, e: Element) -> str:
        """Where an account comes from; an application this person may not see is not named."""
        return f"Comes from {e.name}" if e.id not in self.unseen else "Comes from an application"

    # ---------- the things
    def servers(self, rows: list[Server], vms: list[dict], els: list[Element], env: str = "") -> list[dict]:
        """What shows on a server: its own accounts, those of its applications, those of its environment."""
        out = []
        for x in rows:
            out += self.take(self.on_row.get(x.id, []), "For this server", x.env)
        for a in self.apps_of(vms, els):
            out += self.take(self.on_el.get(a.id, []), self.said(a), env or (rows[0].env if rows else a.env))
        for at in dict.fromkeys([x.env for x in rows] + [env]):
            out += self.take(self.on_env.get(at, []) if at else [], f"Every server of {at}", at)
        return out

    def element(self, e: Element) -> list[dict]:
        """A component: what is linked to it, then what shows on its server."""
        if apps.is_app(e):
            return self.application(e)
        rows = self.rows_of(e.fqdns or [], e.ips or [])
        out = self.take(self.named(e), "", e.env)
        return [{"title": "", "rows": out + self.servers(rows, self.vms_at(rows) if rows else [], [e])}]

    def application(self, e: Element) -> list[dict]:
        """The application, its databases, its servers."""
        kind = str(apps.src(e).get("app") or e.name).lower()
        vms = [v for kept in vmlists.every(self.c.s).values() for v in kept.vms if apps.app_of(v).lower() == kind]
        needs = [self.els[d.needs_id] for d in self.c.s.scalars(select(Dependency).where(Dependency.element_id == e.id)) if d.needs_id in self.els and d.needs_id not in self.unseen]
        out = [{"title": "The application", "rows": self.take(self.named(e), "", e.env)}]
        for x in sorted((x for x in needs if apps.is_db(x)), key=lambda x: x.name.lower()):
            ids = self.named(x) + [i for r in self.rows_of(x.fqdns or [], x.ips or []) for i in self.on_row.get(r.id, [])]
            out.append({"title": f"Its database, {x.name}", "rows": self.take(ids, "", x.env)})
        rows = {r.id: r for v in vms for r in self.rows_of_vm(v)}
        for x in needs:
            if x.kind in ("Server", "VM"):  # not the DNS or the registry it uses: their accounts are not those of the application
                rows |= {r.id: r for r in self.rows_of(x.fqdns or [], x.ips or [])}
        at: dict[str, list[Server]] = {}
        for r in rows.values():
            for i in self.on_row.get(r.id, []):
                at.setdefault(i, []).append(r)
        got = []
        for i in sorted(at, key=list(self.accs).index):
            got += self.take([i], _names(at[i]), at[i][0].env)
        return [g for g in [*out, {"title": "Its servers", "rows": got}] if g["rows"]]

    def vm(self, v: dict) -> list[dict]:
        """A VM of the last reading."""
        rows = self.rows_of_vm(v)
        said = next((x.split(": ", 1)[1] for x in v.get("cats") or [] if x.startswith("Environment: ")), "")
        env = next((e for e in config.ENVIRONMENTS if e.lower() == said.lower()), "")
        return [{"title": "", "rows": self.servers(rows, [v], [], env)}]

    def environment(self, env: str) -> list[dict]:
        """A whole environment: the accounts linked to it, not those of each server."""
        n = sum(x.env == env for x in self.rows.values())
        return [{"title": "", "rows": self.take(self.on_env.get(env, []), {0: "On its servers, none yet", 1: "On its server"}.get(n, f"On its {n} servers"), env)}]


def of(c: Ctx, ref: str) -> dict:
    """The card of one thing: c:<component>, v:<cluster>:<VM>, s:<row of Environments>, e:<environment>. What the person may not see does not exist."""
    kind, _, rest = ref.partition(":")
    gone = Stop(404, "This does not exist, or you may not see it.")
    if kind in ("s", "e") and not menus.sees(c, "environments"):
        raise gone
    x = Access(c)
    if kind == "c":
        e = x.els.get(rest)
        if e is None or e.id in x.unseen:
            raise gone
        groups = x.element(e)
    elif kind == "s":
        r = x.rows.get(rest)
        if r is None:
            raise gone
        same = [e for e in x.els.values() if e.id not in x.unseen and r.f.lower() in {str(f).lower() for f in e.fqdns or []}]
        got = [y for e in same if not apps.is_app(e) for y in x.take(x.named(e), "", r.env)]
        groups = [{"title": "", "rows": got + x.servers([r], x.vms_at([r]), same)}]
    elif kind == "v":
        cl, _, vid = rest.partition(":")
        kept = vmlists.every(c.s).get(cl)
        v = next((v for v in kept.vms if (v.get("id") or v["n"]) == vid), None) if kept is not None and cl in x.els and cl not in x.unseen else None
        if v is None:
            raise gone
        groups = x.vm(v)
    elif kind == "e" and rest in config.ENVIRONMENTS:
        groups = x.environment(rest)
    else:
        raise gone
    return {"of": ref, "n": sum(len(g["rows"]) for g in groups), "groups": [g for g in groups if g["rows"]]}
