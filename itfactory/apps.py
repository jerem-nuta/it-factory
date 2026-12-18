"""2.5e: what the readings add to the two views of Components.

- each database and each clone of an NDB, at each reading of that NDB, in the Application view (chosen by Jerem, 18 December, 21:52);
- an application for each AppType of the VMs, at each reading of a Prism Central that adds what it finds, in the Application view;
- each Kubernetes cluster that Security reads, in the Management view.

As everywhere since 2.5a: only what is new is added, nothing is deleted, and what an admin deletes here is not added again (the setting
adds:<source> keeps what was offered once). What IT Factory wrote follows the readings (the name, the environment, the team, the clusters it
runs on); what an admin wrote stays. One that its source does not have any more is said ("Gone"), and an admin deletes it.

A component made here has meta.src: {"ndb", "id"} or {"app"} or {"k8s"}, and what was written: "name", "env", "team", "on" (the clusters).
A user sees it when one of their teams owns it, as the VMs of others are on the map (state.hidden).
"""

import logging
from urllib.parse import urlsplit

from sqlalchemy import delete, select

from . import config, k8sinv, ndb
from .adds import words
from .core import get_setting, put_setting, record
from .tables import Dependency, Element, SecSource, Setting, Team, new_id

log = logging.getLogger("itfactory")
ENGINES = {"Oracle": "Oracle database", "SQL Server": "SQL Server", "PostgreSQL": "PostgreSQL", "MySQL": "MySQL", "MariaDB": "MariaDB", "MongoDB": "MongoDB"}
DATABASES = (*ENGINES.values(), "Oracle RAC", "Database")
# several DB servers for one database, as each engine calls it
MANY = {"Oracle": "RAC", "SQL Server": "Always On", "PostgreSQL": "high availability", "MySQL": "high availability", "MariaDB": "high availability", "MongoDB": "replica set"}
NO_APP = {"", "default", "unclassified"}  # Default: the value of Prism Central that says nothing
APPS, K8S = "adds:apps", "adds:k8s"


def apart(s, what: str, f, *a) -> list[str]:
    """One of the parts below, after a reading is kept: an error nobody expected undoes this part only and is said; the reading is never lost."""
    sp = s.begin_nested()
    try:
        out = f(s, *a)
        s.flush()
    except Exception:  # noqa: BLE001
        log.exception("%s: not added", what)
        sp.rollback()
        return [f"{what}: an error that IT Factory did not expect. Send the lines of Maintenance, Logs at this time."]
    sp.commit()
    return out


def src(e: Element) -> dict:
    """What a component was made from; {} for one that a person made."""
    return (e.meta or {}).get("src") or {}


def is_db(e: Element) -> bool:
    """A database: by its type, or because a reading of NDB made it (its type may have another name since)."""
    return e.kind in DATABASES or bool(src(e).get("ndb"))


def is_app(e: Element) -> bool:
    """An application: by its type, or because the AppType of some VMs made it."""
    return e.kind == "Application" or bool(src(e).get("app"))


def is_kind(d: dict) -> str:
    """The component type of a database of NDB."""
    eng = ndb.engine(d.get("engine", ""))
    return "Oracle RAC" if eng == "Oracle" and len(d.get("servers") or []) > 1 else ENGINES.get(eng, "Database")


class Made:
    """The components there are, to add others and to keep in step those that were added."""

    def __init__(self, s, who: str, ip: str = ""):
        self.s, self.who, self.ip = s, who, ip
        self.every = {e.id: e for e in s.scalars(select(Element))}
        self.names = {e.name.lower() for e in self.every.values()}
        self.teams = {t.name.lower(): t.id for t in s.scalars(select(Team))}
        self.deps = {(d.element_id, d.needs_id): d.kind for d in s.scalars(select(Dependency))}
        self.vms: dict[str, tuple[Element, dict]] = {}
        for row in s.scalars(select(Setting).where(Setting.key.like("vms:%"))):
            e = self.every.get(row.key[4:])
            for v in (row.value or {}).get("vms") or [] if e is not None else []:
                self.vms[f"v:{e.id}:{v.get('id') or v['n']}"] = (e, v)

    # ---------- what the VMs say
    def env(self, refs: list[str], clusters: list[Element]) -> str:
        """The environment: the one of its VMs, else the one of the clusters it runs on. Two different ones: none."""
        said = {str(c.split(": ", 1)[1]).lower() for r in refs for c in self.vms[r][1].get("cats") or [] if c.startswith("Environment: ")}
        hit = {e for e in config.ENVIRONMENTS if e.lower() in said} or ({c.env for c in clusters} if not said else set())
        return next(iter(hit)) if len(hit) == 1 else ""

    def team(self, refs: list[str]) -> str:
        """The team: the one its VMs' Prism project is named after. Two different ones: none."""
        hit = {self.teams.get(str(self.vms[r][1].get("pj") or "").lower(), "") for r in refs}
        return next(iter(hit)) if len(hit) == 1 else ""

    # ---------- add, and keep in step
    def free(self, name: str, more: str) -> str:
        """A name nobody has: as it is, else with where it comes from."""
        name = " ".join(name.split())[:80] or more[:80]
        for n in (name, *(f"{name[:76 - len(more) - len(x)]} ({more}{x})" for x in ("", *(f" {i}" for i in range(2, 100))))):
            if n.lower() not in self.names:
                self.names.add(n.lower())
                return n
        return f"{name[:40]} {new_id()[:8]}"

    def add(self, name: str, more: str, kind: str, descr: str, where: dict, env: str, team: str, clusters: list[Element], **kw) -> Element:
        """A component made from a reading, with its dependencies on the clusters it runs on."""
        called = self.free(name, more)
        e = Element(id=new_id(), name=called, kind=kind, descr=descr[:300], env=env, team=team, fqdns=kw.get("fqdns", []), ips=kw.get("ips", []), part=None, groups=[], net=[],
                    roles={}, ranges=[], nets=[], access=[], meta={"src": {**where, "name": called, "env": env, "team": team, "on": []}} | kw.get("meta", {}))
        self.s.add(e)
        self.s.flush()
        self.every[e.id] = e
        self.runs_on(e, clusters)
        return e

    def step(self, e: Element, name: str, more: str, env: str, team: str, clusters: list[Element]) -> list[str]:
        """Follow the reading where IT Factory wrote it; what an admin wrote stays. Gives what changed."""
        said, was = [], dict(src(e))
        if e.name == was.get("name") and name and name != was.get("of", name):
            self.names.discard(e.name.lower())
            e.name = self.free(name, more)
            said.append(f"{was['name']} is {e.name} now")
            was["name"] = e.name
        for field, value in (("env", env), ("team", team)):
            if value and value != was.get(field) and getattr(e, field) in ("", was.get(field, "")):
                setattr(e, field, value)
                was[field] = value
        was.pop("gone", None)
        if was != src(e):
            e.meta = {**e.meta, "src": was}
        self.runs_on(e, clusters)
        return said

    def runs_on(self, e: Element, clusters: list[Element]) -> None:
        """It needs the cluster it runs on. On several, one of them is enough: a group, so it has limits without one and stops when none is left.

        Written once for each set of clusters: the lines an admin draws, changes or takes away stay as they are.
        """
        was = src(e)
        ids, old = sorted({c.id for c in clusters if c.id != e.id}), sorted(i for i in was.get("on") or [] if i in self.every)
        if not ids or ids == old:  # not known this time, or as before
            return
        if len(old) == 1 and self.deps.get((e.id, old[0])) == "stop":  # ours, and not changed since
            self.deps.pop((e.id, old[0]))
            self.s.execute(delete(Dependency).where(Dependency.element_id == e.id, Dependency.needs_id == old[0]))
        one_of = lambda x: {"ids": x, "need": 1, "k": "stop"}  # noqa: E731
        groups = [g for g in e.groups or [] if g != one_of(old)]
        if len(ids) > 1:
            groups.append(one_of(ids))
        elif (e.id, ids[0]) not in self.deps and not self._loops(ids[0], e.id):
            self.s.add(Dependency(element_id=e.id, needs_id=ids[0], kind="stop"))
            self.deps[(e.id, ids[0])] = "stop"
        e.groups = groups
        e.meta = {**e.meta, "src": {**was, "on": ids}}

    def _loops(self, a: str, b: str) -> bool:
        """The component a needs the component b already, directly or not."""
        todo, seen = [a], set()
        while todo:
            x = todo.pop()
            if x == b:
                return True
            if x not in seen:
                seen.add(x)
                todo += [n for (m, n) in self.deps if m == x]
        return False

    def said(self, action: str, name: str, detail: str) -> None:
        """One line in Activity."""
        record(self.s, self.who, self.ip, action, name, detail[:3000])


def _version(x: Element, d: dict, when: str) -> None:
    """The version of its engine, when NDB says it: in Versions in use, beside the others."""
    from .prism import _set
    eng = ndb.engine(d.get("engine", ""))
    if d.get("ver") and eng in ENGINES:
        _set(x, {"Oracle Database" if eng == "Oracle" else eng: (d["ver"], None)}, when, by="NDB")


def some(names: list[str], most: int = 12) -> str:
    """The first names, and how many more."""
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


# ---------- NDB: its databases and its clones

def from_ndb(s, e: Element, got: dict, when: str, who: str, ip: str = "") -> list[str]:
    """The databases of an NDB, after its reading is kept. Gives the words for the page."""
    if ((e.meta or {}).get("ndb") or {}).get("add") is False or (got.get("databases") is None and got.get("clones") is None):
        return []
    kept, m = get_setting(s, ndb.key(e), {}), Made(s, who, ip)
    idx = ndb.Index(s, [(ref, c, v) for ref, (c, v) in m.vms.items()])
    mine = {src(x)["id"]: x for x in m.every.values() if src(x).get("ndb") == e.id}
    clusters = {x.name.lower(): x for x in m.every.values() if x.kind.endswith("cluster")}
    at = {x["id"]: str(x.get("cluster") or "").lower() for x in kept.get("dbservers") or []}
    offered = get_setting(s, f"adds:{e.id}", {})
    seen, new, moved, every = set(offered.get("dbs") or []), [], [], ndb.Index.databases_of(kept)
    called = {d["id"]: d["name"] for d in every}
    for d in every:
        if not d["id"] or not (d["name"] or d["db"]):
            continue
        refs = [idx.vm[(e.id, i)][0] for i in d.get("servers") or [] if (e.id, i) in idx.vm]
        on = {c.id: c for c in (*(m.vms[r][0] for r in refs), *(clusters[at[i]] for i in d.get("servers") or [] if (e.id, i) not in idx.vm and at.get(i) in clusters))}
        name, env, team = d["name"] or d["db"], m.env(refs, list(on.values())), m.team(refs) if refs else ""
        x = mine.get(d["id"])
        if x is not None:
            moved += m.step(x, name, e.name, env, team, list(on.values()))
            if src(x).get("of") != name:
                x.meta = {**x.meta, "src": {**src(x), "of": name}}
            _version(x, d, when)
        elif d["id"] not in seen:
            eng, n = ndb.engine(d.get("engine", "")), len(d.get("servers") or [])
            what = f"{eng or 'Database'}{', ' + MANY[eng] if n > 1 and eng in MANY else ''}" + (f", a clone of {called.get(d.get('parent'), '') or 'another database'}" if d.get("clone") else "")
            x = m.add(name, e.name, is_kind(d), f"{what}, {'deployed by' if d.get('own', True) else 'registered in'} {e.name}", {"ndb": e.id, "id": d["id"], "of": name}, env, team, list(on.values()))
            _version(x, d, when)
            new.append(name)
        seen.add(d["id"])
    gone = []
    if got.get("databases") is not None and got.get("clones") is not None:
        there = {d["id"] for d in every}
        for i, x in mine.items():
            if i not in there and not src(x).get("gone"):
                x.meta = {**x.meta, "src": {**src(x), "gone": when}}
                gone.append(x.name)
    put_setting(s, f"adds:{e.id}", {**offered, "dbs": sorted(seen)[-20000:]})
    if new:
        m.said("Databases added from NDB", e.name, some(new, 60))
    if moved:
        m.said("Databases renamed in NDB", e.name, "; ".join(moved))
    if gone:
        m.said("Databases gone from NDB", e.name, f"{some(gone, 60)}. Their components stay until an admin deletes them.")
    s.flush()
    return ([f"added: {words(len(new), 'database')}"] if new else []) + ([f"gone: {some(gone, 4)}"] if gone else [])


# ---------- the applications, by the AppType of their VMs

def app_of(v: dict) -> str:
    """The AppType of a VM; "" when it has none, or only Default."""
    app = next((c.split(": ", 1)[1].strip() for c in v.get("cats") or [] if c.startswith("AppType: ")), "")
    return "" if app.lower() in NO_APP else app


def from_vms(s, pc: Element, add: bool, who: str, ip: str = "") -> list[str]:
    """An application for each AppType, after the VMs of a Prism Central are kept; add: with those of its clusters that are new. Gives the lines for the page.

    The databases of NDB follow too: an NDB read before the VMs had no cluster and no team to give them.
    """
    m, found = Made(s, who, ip), {}
    for ref, (_e, v) in m.vms.items():
        app = app_of(v)
        if app:
            found.setdefault(app.lower(), (app, []))[1].append(ref)
    offered = get_setting(s, APPS, {})
    seen, new = set(offered.get("ids") or []), []
    its = {x.id for x in m.every.values() if (x.meta or {}).get("pc") == pc.id}
    mine = {str(src(x)["app"]).lower(): x for x in m.every.values() if src(x).get("app")}
    by_hand = {x.name.lower() for x in m.every.values() if x.kind == "Application" and not src(x).get("app")}
    for low, (app, refs) in sorted(found.items()):
        env, team = m.env(refs, []), m.team(refs)
        on = list({m.vms[r][0].id: m.vms[r][0] for r in refs}.values())
        if low in mine:
            m.step(mine[low], app, "application", env, team, on)
        elif low in by_hand:
            seen.add(low)
        elif low not in seen and add and any(m.vms[r][0].id in its for r in refs):
            m.add(app, "application", "Application", f"The VMs with the category AppType: {app}", {"app": app, "of": app}, env, team, on)
            new.append(app)
            seen.add(low)
    if sorted(seen) != sorted(offered.get("ids") or []):
        put_setting(s, APPS, {"ids": sorted(seen)[-20000:]})
    if new:
        m.said("Applications added", pc.name, f"From the category AppType of their VMs: {some(new, 60)}")
    s.flush()
    for e, kept in ndb.everything(s):
        if kept.get("at"):
            from_ndb(s, e, kept, kept["at"], who, ip)
    return [f"Added: {words(len(new), 'application')} by AppType: {some(new, 6)}"] if new else []


# ---------- the Kubernetes clusters that Security reads

def k8s_source(e: Element) -> str:
    """The source of Security that a Kubernetes component is: made from it, or tied to it."""
    return str(src(e).get("k8s") or (e.meta or {}).get("k8s") or "")


def host_of(url: str) -> str:
    """The host in the address of an API server."""
    return (urlsplit(url or "").hostname or "").lower()


def from_k8s(s, source: SecSource, who: str = "automatic scan", ip: str = "") -> list[str]:
    """The component of a Kubernetes cluster, after its reading is kept, and those it manages (Cluster API). Gives the words for Activity."""
    m, inv, out = Made(s, who, ip), get_setting(s, k8sinv.key(source.id), {}) or {}, []
    host = host_of((source.meta or {}).get("url", ""))
    ips = {n["ip"] for n in inv.get("nodes") or [] if n.get("ip")}
    refs = [ref for ref, (_c, v) in m.vms.items() if ips & {str(a) for a in v.get("ips") or []}]
    on = list({m.vms[r][0].id: m.vms[r][0] for r in refs}.values())
    env, team = m.env(refs, on), m.team(refs)
    x = next((e for e in m.every.values() if k8s_source(e) == source.id), None)
    if x is None:  # one an admin made: the same name, or the address of its API server
        x = next((e for e in m.every.values() if e.kind == "Kubernetes" and not k8s_source(e)
                  and (e.name.lower() == source.name.lower() or (host and host in {str(a).lower() for a in (*(e.ips or []), *(e.fqdns or []))}))), None)
        if x is not None:
            x.meta = {**(x.meta or {}), "k8s": source.id}
    offered = get_setting(s, K8S, {})
    if x is not None:
        if src(x):
            m.step(x, source.name, "Kubernetes", env, team, on)
    elif source.id not in set(offered.get("ids") or []):
        taken = {str(a).lower() for e in m.every.values() for a in (*(e.ips or []), *(e.fqdns or []))}
        numeric = host.replace(".", "").isdigit()
        x = m.add(source.name, "Kubernetes", "Kubernetes", "A Kubernetes cluster that Security reads", {"k8s": source.id, "of": source.name}, env, team, on,
                  ips=[host] if host and numeric and host not in taken else [], fqdns=[host] if host and not numeric and host not in taken else [])
        m.said("Component added", x.name, "Kubernetes, read in Security")
        out.append(f"{x.name} added to Components")
    put_setting(s, K8S, {"ids": sorted({*(offered.get("ids") or []), source.id})[-2000:]})
    nkp = any(n.get("name") == k8sinv.FLEET for n in inv.get("namespaces") or [])
    if x is not None and inv.get("namespaces") and nkp != bool((x.meta or {}).get("nkp")):  # a cluster of Nutanix Kubernetes Platform: its words and its categories
        x.meta = {k: v for k, v in (x.meta or {}).items() if k != "nkp"} | ({"nkp": True} if nkp else {})
    if x is not None and inv.get("version"):
        from .prism import _set
        _set(x, {"Kubernetes": (inv["version"], None)}, inv.get("at", ""), by="Security")
    if x is not None and inv.get("capi"):
        _managed(m, x, inv["capi"], host, out)
    s.flush()
    return out


def _managed(m: Made, boss: Element, rows: list[dict], own: str, out: list[str]) -> None:
    """The clusters that a management cluster deployed, by the address of their API server, else by their name: meta.mgmt names it."""
    for r in rows:
        at, name = str(r.get("host") or "").lower(), str(r.get("name") or "").lower()
        if at and at == own:
            continue  # it manages itself
        x = next((e for e in m.every.values() if e.kind == "Kubernetes" and e.id != boss.id and at and at in {str(a).lower() for a in (*(e.ips or []), *(e.fqdns or []))}), None)
        x = x or next((e for e in m.every.values() if e.kind == "Kubernetes" and e.id != boss.id and e.name.lower() == name), None)
        was = (x.meta or {}).get("mgmt") if x is not None else None
        if x is not None and (was is None or (was and was not in m.every)) and (boss.meta or {}).get("mgmt") != x.id:  # "": an admin said that nothing manages it
            x.meta = {**(x.meta or {}), "mgmt": boss.id}
            out.append(f"{x.name} is managed by {boss.name}")


def forget_k8s(s, sid: str) -> None:
    """A cluster removed from Security: its component stays, as one that a person made."""
    for e in s.scalars(select(Element).where(Element.kind == "Kubernetes")):
        if k8s_source(e) == sid:
            e.meta = {k: v for k, v in (e.meta or {}).items() if k != "k8s"} | ({"src": {**src(e), "gone": "security"}} if src(e) else {})
