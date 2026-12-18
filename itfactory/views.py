"""2.5e: the Management view and the Application view of the components.

Jerem, 18 December 13:50: "ndb is not a component of prism central or prism element so it should be here. I propose of have a management view
and an application view. NDB is management view, oracle deployed by ndb is in application". The sample was validated the same day at 21:52.

- **Management:** what runs the platform: Prism Central with its clusters, vCenter, NDB, the Kubernetes clusters, the network, the storage, DNS and
  directories, power. Jerem, 21:46: "you open the cluster, you see the cvms list. Then you open the cvm, you see the host it is attached too";
  21:47: an ESXi cluster on Nutanix has CVMs too. Only a VMware cluster with no Nutanix under it opens on its hosts.
- **Application:** what runs for people: the databases by engine, the applications, the namespaces of Kubernetes.

A component is in one view only: the one of its type. An admin can move a type (Administration, Component types).

look() gives what the component itself does not say: under which one it sits, its lines of words, its state, and the rows under it that are no
components (the VMs of a database, of an application, of an NDB). Every word comes from the last readings: nothing is asked when a page opens,
and a state is said only when a reading gave it.
"""

import datetime as dt

from sqlalchemy import select

from . import apps, k8s, k8sinv, ndb, ndbform, nsx, prism, vcenter
from .companymap import CLUSTERS, HOST_KINDS, World, _time, merge_locked
from .core import Ctx, get_setting
from .tables import SecSource, now

MANAGEMENT, APPLICATION = "management", "application"
# the types of the Application view, until an admin moves them; every other type is in Management
APPS = ("Application", *apps.DATABASES)
OK, WARN, BAD, INFO, GREY = "ok", "warn", "bad", "info", "grey"
ENV = {"Production": INFO}  # its colour; the other environments are grey
LABEL = {"Nutanix ESXi cluster": "ESXi on Nutanix", "Nutanix Hyper-V cluster": "Hyper-V on Nutanix", "VMware cluster": "VMware cluster, not on Nutanix"}
VMWARE = {"CONNECTED": [OK, "Running"], "DISCONNECTED": [BAD, "Disconnected"], "NOT_RESPONDING": [BAD, "Not responding"]}
OLD = dt.timedelta(hours=26)  # an automatic scan each night, and a little more


def chosen(names: dict) -> dict[str, str]:
    """{type: view}: every type of the Application view, and the types an admin moved. names: the setting names.type."""
    return dict.fromkeys(APPS, APPLICATION) | (names.get("views") or {})


def view_of(names: dict, kind: str) -> str:
    """The view of a component type."""
    return chosen(names).get(kind, MANAGEMENT)


def words(xs, most: int = 4) -> str:
    """a, b and c; beyond a few: a, b, c, d and 5 more."""
    xs = [str(x) for x in xs]
    if len(xs) > most + 1:
        return f"{', '.join(xs[:most])} and {len(xs) - most} more"
    return xs[0] if len(xs) == 1 else f"{', '.join(xs[:-1])} and {xs[-1]}" if xs else ""


def n_of(n: int, one: str, many: str = "") -> str:
    """1 VM, 2 VMs."""
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def dots(*xs) -> str:
    """The parts that say something, with a dot between them."""
    return " · ".join(str(x) for x in xs if x)


def version(e, product: str) -> str:
    """AOS 7.3, when the component has that version."""
    v = next((x["version"] for x in (e.meta or {}).get("vers") or [] if x["product"] == product), "")
    return f"{product} {v}" if v else ""


def vm_state(v: dict) -> list[str]:
    """A VM, as its last reading said it."""
    p = str(v.get("p") or "").upper().removeprefix("POWERED_")
    return [OK, "Running"] if p == "ON" else [GREY, "Off"] if p == "OFF" else [GREY, p.capitalize()] if p else []


def env_of(name: str) -> list[str]:
    """The environment, where nothing says a state."""
    return [ENV.get(name, GREY), name] if name else []


def aged(st: list[str], at: str) -> list[str]:
    """A state, with the day of its reading once that is older than a day: what ran then may not run now."""
    t = _time(at) if st else None
    return [GREY, st[1], at] if t is not None and now() - t > OLD else st


def read_state(e, part: str) -> list[str]:
    """What is read over the network: when, or that it is not."""
    x = (e.meta or {}).get(part) or {}
    if x.get("err"):
        return [BAD, "Not read"]
    return aged([OK, "Read", x["at"]], x["at"]) if x.get("at") else [GREY, "Not read yet"] if x.get("url") else []


class Look:
    """What the pages say of each component, for admins: everything is read once."""

    def __init__(self, c: Ctx, w: World | None = None):
        self.c, self.s, self.w = c, c.s, w or World(c)
        w = self.w
        self.parts: dict[str, list] = {}
        self.down: dict[str, list] = {}  # a manager -> what it manages
        self.users: dict[str, list] = {}  # a component -> what needs it
        self.needs: dict[str, list] = {}
        for e in w.els.values():
            if e.part:
                self.parts.setdefault(e.part, []).append(e)
            for m in w.managers(e):
                self.down.setdefault(m.id, []).append(e)
        for a, b, _k in w.deps:
            self.users.setdefault(b, []).append(w.els[a])
            self.needs.setdefault(a, []).append(w.els[b])
        self.ndbs = {e.id: (e, kept) for e, kept in ndb.everything(self.s) if e.id in w.els}
        self.dbs = {i: {d["id"]: d for d in ndb.Index.databases_of(kept)} for i, (_e, kept) in self.ndbs.items()}
        self.vms_of: dict[str, list[str]] = {}  # an AppType in small letters -> its VMs
        self.written: dict[str, str] = {}  # and as they write it
        for ref, (_e, v) in w.vms.items():
            app = apps.app_of(v)
            if app:
                self.vms_of.setdefault(app.lower(), []).append(ref)
                self.written.setdefault(app.lower(), app)
        self.k8s = {x.id: (x, get_setting(self.s, k8sinv.key(x.id), {}) or {}) for x in self.s.scalars(select(SecSource).where(SecSource.kind == "k8s"))}
        self.esx = self._esx()
        self.ns = self.namespaces()

    def run(self, e) -> list[str]:
        """The state that the last reading of its Prism wrote on a cluster, a node or a CVM."""
        st = (e.meta or {}).get("run") or []
        if not st:
            return []
        whole = self.w.els.get(e.part or "") or e
        pc = next((m for m in self.w.managers(whole) if m.kind == "Prism Central"), None) or whole
        return aged(st, ((pc.meta or {}).get("prism") or {}).get("at", ""))

    # ---------- what is where
    def up(self, e) -> str:
        """The component this one sits under in its view: a cluster under its Prism Central, else its vCenter; a host under its CVM; a part under its whole."""
        w = self.w
        if e.kind == "Kubernetes" or e.kind in CLUSTERS:
            over = w.managers(e)
            first = next((m for m in over if m.kind in ("Prism Central", "Kubernetes")), None) or next(iter(over), None)
            return first.id if first is not None else ""
        if e.kind in HOST_KINDS and e.part in w.els:
            cvm = next((x for x in self.parts.get(e.part, []) if x.kind == "CVM" and w.stands(x).get("id") == e.id), None)
            return cvm.id if cvm is not None else e.part
        return e.part if e.part in w.els and e.part != e.id else ""

    def row(self, ref: str, kind: str, host: bool = False) -> dict | None:
        """A VM under a component, when a reading has it."""
        hit = self.w.vms.get(ref)
        if hit is None:
            return None
        cl, v = hit
        where = f"On {cl.name}" + (f", {v['host']}" if host and v.get("host") else "")
        st = aged(vm_state(v), self.w.vms_at.get(cl.id, ""))
        return {"key": ref, "vm": {"cl": cl.id, "id": v.get("id") or v["n"]}, "name": v["n"], "as": kind, "a": where, "m": (v.get("ips") or [""])[0], "st": st}

    def rows(self, refs, kind: str) -> list[dict]:
        """Some VMs, by name."""
        return sorted((r for r in (self.row(x, kind) for x in refs) if r), key=lambda r: r["name"].lower())

    # ---------- Management
    def manager(self, e) -> dict:
        """A Prism Central, a vCenter or a Nutanix Central: what it manages."""
        mine = sorted((x for x in self.down.get(e.id, [])), key=lambda x: x.name.lower())
        if e.kind == "vCenter":
            on, alone = [x.name for x in mine if x.kind in prism.NX_KINDS], [x.name for x in mine if x.kind not in prism.NX_KINDS]
            said = ", and ".join([f"the ESXi of {words(on)}"] * bool(on) + [words(alone)] * bool(alone))
            return {"as": dots("vCenter", version(e, "vCenter").removeprefix("vCenter ")), "a": f"Manages {said}" if said else "Manages no cluster of Components", "st": read_state(e, "vc")}
        names = [x.name for x in mine]
        return {"as": dots(e.kind, version(e, "Prism Central").removeprefix("Prism Central ")), "st": read_state(e, "prism"),
                "a": f"Manages {words(names)}" if names else "Manages no cluster of Components"}

    def nsx_manager(self, e) -> dict:
        """An NSX Manager: its gateways and its segments, and the vCenters it works with."""
        kept = get_setting(self.s, nsx.key(e), {})
        segs = [x for x in kept.get("segs") or [] if not x["vlans"]]
        host = lambda x: {a.lower() for a in (x.name, *(x.fqdns or []), *(x.ips or []))}  # noqa: E731
        vcs = [next((x.name for x in self.w.els.values() if x.kind == "vCenter" and a.lower() in host(x)), a) for a in kept.get("vcs") or []]
        return {"as": dots("NSX", version(e, "NSX").removeprefix("NSX ")), "st": read_state(e, "nsx"),
                "a": f"{n_of(len(kept.get('t1s') or []), 'Tier-1 gateway')}, {n_of(len(segs), 'segment')}" if kept else "", "b": f"Works with {words(vcs)}" if vcs else ""}

    def cluster(self, e) -> dict:
        """A cluster, with what it opens on (Jerem, 18 December 21:46 and 21:47)."""
        parts = self.parts.get(e.id, [])
        cvms, hosts = [x for x in parts if x.kind == "CVM"], [x for x in parts if x.kind in HOST_KINDS]
        x: dict = {"as": dots(LABEL.get(e.kind, e.kind), n_of(len(hosts), "node" if e.kind in prism.NX_KINDS else "host") if hosts else ""), "st": self.run(e)}
        if e.kind in prism.NX_KINDS:
            each = ", one on each ESXi host" if e.kind == "Nutanix ESXi cluster" and cvms and len(cvms) == len(hosts) else ""
            vc = next((m.name for m in self.w.managers(e) if m.kind == "vCenter"), "")
            return x | {"a": dots(version(e, "AOS"), n_of(len(cvms), "CVM") + each if cvms else ""), "b": f"Its ESXi is managed by {vc}" if vc else "",
                        "st": x["st"] or read_state(e, "prism")}
        if e.kind == "VMware cluster":
            states = [self.esx.get(h.id) for h in hosts]
            bad = sum(1 for st in states if st and st[0] in (WARN, BAD))
            return x | {"a": f"No CVM: it opens on its {n_of(len(hosts), 'host')}" if hosts else "", "b": version(e, "ESXi"),
                        "st": [WARN, f"{n_of(bad, 'host')} to look at"] if bad else next((st for st in states if st[0] == GREY), [OK, "Running"]) if states and all(states) else []}
        return x

    def host(self, e) -> dict:
        """A node or an ESXi host: its addresses, its version, its place in the rack."""
        ipmi = next((a for a, r in (e.roles or {}).items() if r == "IPMI"), "")
        main = next((a for a in e.ips or [] if a != ipmi), "")
        over = self.w.els.get(self.up(e))
        return {"as": "The host it runs on" if over is not None and over.kind == "CVM" else e.kind, "m": " · IPMI ".join(x for x in (main, ipmi) if x),
                "b": dots(version(e, "AHV") or version(e, "ESXi") or version(e, "Hyper-V"), self.place(e)), "st": self.esx.get(e.id) or self.run(e)}

    def place(self, e) -> str:
        """Paris DC1, rack A12, U20."""
        at = self.w.path(self.w.place_of(e)) if self.w.place_of(e) else []
        site = " ".join(p["name"] for p in at if p["kind"] in ("region", "site"))
        named = lambda p: p["name"] if p["name"].lower().startswith(p["kind"]) else f"{p['kind']} {p['name']}"  # noqa: E731  rack A12, and not rack Rack A12
        return ", ".join(x for x in (site, *(named(p) for p in at if p["kind"] in ("room", "rack")), f"U{e.u}" if e.u else "") if x)

    def ndb_server(self, e) -> dict:
        """An NDB: its form, its VMs, what it deployed."""
        kept = self.ndbs[e.id][1]
        f = ndbform.form(self.w, e, kept)
        n = len(self.dbs[e.id])
        own, agents = [v for r in f["roles"] if r["id"] != "agent" for v in r["vms"]], [v["on"] for r in f["roles"] if r["id"] == "agent" for v in r["vms"]]
        where = f" on {words(sorted({v['on'] for v in own}))}" if own and not agents else ""
        rows = [r for r in (self.row(v["ref"], f"{role['one']} of NDB", True) for role in f["roles"] for v in role["vms"]) if r]
        # it answered at its last reading: Running when its VMs say so too
        st, down = read_state(e, "ndb"), sum(1 for r in rows if r["st"] and r["st"][1] == "Off")
        if st and st[0] == OK and rows and all(r["st"] and len(r["st"]) < 3 for r in rows):
            st = [WARN, f"{n_of(down, 'VM')} off"] if down else [OK, "Running"]
        return {"as": dots("NDB", f["name"]), "a": f"{n_of(n, 'database')} deployed" if kept.get("at") else "Not read yet",
                "b": (n_of(len(own), "VM") + where if own else "Its VMs are not known") + (f", and an agent on {words(sorted(set(agents)))}" if agents else ""), "st": st, "rows": rows,
                "start": [x["name"] for x in f["start"]]}  # for Start order on the map

    def _unread(self, src, inv: dict) -> list[str]:
        """The clusters that a management cluster deployed and that Components has not: nobody added them in Security. It does not say itself."""
        rows = inv.get("capi") or []
        known = {str(a).lower() for e in self.w.els.values() if e.kind == "Kubernetes" and rows for a in (e.name, *(e.ips or []), *(e.fqdns or []))}
        if src is not None:
            known.add(apps.host_of((src.meta or {}).get("url", "")))
        return sorted({r["name"] for r in rows if r.get("name") and r["name"].lower() not in known and str(r.get("host") or "-").lower() not in known}, key=str.lower)

    def kubernetes(self, e) -> dict:
        """A Kubernetes cluster: what it manages, its nodes."""
        mine = sorted((x.name for x in self.down.get(e.id, []) if x.kind == "Kubernetes"), key=str.lower)
        src, inv = self.k8s.get(apps.k8s_source(e), (None, {}))
        called = "NKP" if (e.meta or {}).get("nkp") else "Kubernetes"
        more = mine + [f"{n} (not in Security yet)" for n in self._unread(src, inv)]
        x: dict = {"as": dots(f"{called} management cluster" if mine or inv.get("capi") else f"{called} cluster", inv.get("version", "")), "a": f"Manages {words(more)}" if more else ""}
        if src is None:
            return x | {"as": dots(x["as"], version(e, "Kubernetes").removeprefix("Kubernetes ")), "st": env_of(e.env)}
        _site, vm = k8sinv.place(self.w, src, inv)
        nodes = inv.get("nodes") or []
        on = sorted({cl.name for hit in vm.values() if hit for cl in (hit[0],)})
        refs = {f"v:{hit[0].id}:{hit[1].get('id') or hit[1]['n']}" for hit in vm.values() if hit}
        st = [BAD, "Not read"] if (src.meta or {}).get("err") else aged([OK, "Read", inv["at"]], inv["at"]) if inv.get("at") else []
        if st and st[0] == OK and nodes:
            down = sum(1 for n in nodes if not n.get("ready"))
            st = [WARN, f"{n_of(down, 'node')} not ready"] if down else [OK, "Running"]
        return x | {"b": n_of(len(nodes), "node") + (f" on {words(on)}" if on else "") if nodes else "", "st": st, "rows": self.rows(refs, "Node · VM")}

    def other(self, e) -> dict:
        """A CVM, a switch, a DNS server: its state when a reading says it, what it runs on, its place."""
        run = self.run(e)
        if e.kind == "CVM":
            return {"st": run}
        on = self.w.stands(e)
        host = self.w.els.get(on.get("id") or "") if on["as"] == "vm" else None
        return {"st": run or env_of(e.env), "a": f"On {host.name}" if host is not None else self.place(e) if on["as"] == "device" else ""}

    # ---------- Application
    def database(self, e) -> dict:
        """A database: who deployed it, its DB servers, who uses it."""
        src, users = apps.src(e), sorted({u.name for u in self.users.get(e.id, [])}, key=str.lower)
        x = {"as": e.kind, "st": env_of(e.env), "b": f"Used by {words(users)}" if users else "Used by nobody yet"}
        if not src.get("ndb"):  # added by hand: its version and what it runs on, as the admin said them
            eng = next((k for k, kind in apps.ENGINES.items() if e.kind == kind), "Oracle" if e.kind == "Oracle RAC" else "")
            ver = version(e, "Oracle Database" if eng == "Oracle" else eng).rpartition(" ")[2] if eng else ""
            on = sorted({y.name for y in self.needs.get(e.id, []) if not apps.is_db(y)}, key=str.lower)
            return x | {"as": f"{eng} {ndb.release(eng, ver)}".strip() + (", RAC" if e.kind == "Oracle RAC" else "") if eng else e.kind, "a": "Not deployed by NDB",
                        "b": x["b"] if users else "Added by hand" + (f", on {words(on)}" if on else "")}
        if src["ndb"] not in self.ndbs:
            return x | {"a": "Its NDB is not in Components any more", "st": [WARN, "Gone"]}
        by, _kept = self.ndbs[src["ndb"]]
        d = self.dbs[by.id].get(src.get("id"))
        if d is None:
            return x | {"a": f"Not in {by.name} any more", "st": [WARN, "Gone"]}
        servers = d.get("servers") or []
        of = self.dbs[by.id].get(d.get("parent"), {}).get("name", "")
        called = {v["id"]: v for v in self.ndbs[by.id][1].get("dbservers") or []}
        rows = []
        for i in servers:
            ref = self.w.dbs().vm.get((by.id, i), ("", ""))[0]
            y = called.get(i, {})
            rows.append(self.row(ref, "DB server · VM") or {"key": f"{e.id}|{i}", "name": y.get("name") or "DB server", "as": "DB server", "a": "No VM found",
                                                            "m": (y.get("ips") or [""])[0], "st": []})
        # the cluster of each one: the one of its VM, else the one NDB names
        where = [self.w.els[r["vm"]["cl"]].name if r.get("vm") else str(called.get(i, {}).get("cluster") or "") for i, r in zip(servers, rows, strict=True)]
        if d.get("clone") and d.get("fresh") and not users:
            x["b"] = f"Refreshed on {day(d['fresh'])}"
        return x | {"as": dots(form_of(d), f"a clone of {of or 'another database'}" if d.get("clone") else n_of(len(servers), "server") if servers else ""),
                    "a": "Deployed by" if d.get("own", True) else "Registered in", "by": {"id": by.id, "name": by.name}, "rows": rows, "servers": [r["name"] for r in rows],
                    "on": sorted(set(where) - {""})}

    def application(self, e) -> dict:
        """An application: its VMs (those of its AppType), its databases, its namespaces."""
        app = str(apps.src(e).get("app") or e.name)
        refs = self.vms_of.get(app.lower(), [])
        dbs = [x for x in self.needs.get(e.id, []) if apps.is_db(x)]
        ns = [n for n in self.ns if n["appId"] == e.id]
        said = [n_of(len(refs), "VM")] * bool(refs) + [n_of(len(dbs), "database")] * bool(dbs) + [n_of(len(ns), "namespace")] * bool(ns)
        team, gone = self.w.el_team(e), bool(apps.src(e)) and not refs
        app = self.written.get(app.lower(), app)
        why = f"No VM has the category AppType: {app} any more" if gone else f"From the category AppType: {app}" if refs else "Added by hand"
        return {"as": ", ".join(said) or "No VM, no database", "a": f"Team {team}" if team else "No team yet", "b": why, "st": [WARN, "Gone"] if gone else env_of(e.env),
                "rows": self.rows(refs, "VM"), "els": [x.id for x in sorted(dbs, key=lambda x: x.name.lower())], "ns": [n["key"] for n in ns]}

    def namespaces(self) -> list[dict]:
        """The namespaces of every Kubernetes cluster that Security reads, but those of the cluster and of its platform (k8sinv.own): the map has them all."""
        named = {x.name.lower(): x for x in self.w.els.values() if apps.is_app(x)} | {str(apps.src(x)["app"]).lower(): x for x in self.w.els.values() if apps.src(x).get("app")}
        comp = {apps.k8s_source(x): x for x in self.w.els.values() if x.kind == "Kubernetes" and apps.k8s_source(x)}
        out = []
        for sid, (src, inv) in self.k8s.items():
            runs: dict[str, dict] = {}
            for p in inv.get("pods") or []:
                y = runs.setdefault(p["ns"], {}).setdefault((p["kind"], p["wl"]), [0, 0])
                y[0] += 1
                y[1] += p["phase"] == "Running"
            teams, over = k8sinv.ns_teams(self.s, sid, inv, self.w.teams), comp.get(sid)
            for x in inv.get("namespaces") or []:
                name, labels = x["name"], {k: str(v) for k, v in (x.get("labels") or {}).items()}
                said = next((t for t in (labels.get("app.kubernetes.io/part-of"), labels.get("apptype"), name, name.rpartition("-")[0]) if t and t.lower() in named), "")
                app, mine = named.get(said.lower()), runs.get(name, {})
                if k8sinv.own(name) and app is None and not teams.get(name):
                    continue
                env = next((v.capitalize() for k in ("environment", "env") if (v := labels.get(k))), "") or (over.env if over is not None else "")
                wls = [{"key": f"k:{sid}:{name}:{kind}:{wl}", "name": wl, "as": k8s.KIND_WORDS.get(kind, "Workload"), "a": n_of(n, "pod") if up == n else f"{up} of {n_of(n, 'pod')} running",
                        "st": [OK, "Running"] if up == n else [WARN, "Not all running"] if up else [BAD, "Not running"]} for (kind, wl), (n, up) in sorted(mine.items(), key=lambda y: y[0][1])]
                out.append({"key": f"k:{sid}:{name}", "k8s": {"sid": sid, "ns": name}, "name": name, "as": dots("Namespace", n_of(len(mine), "workload")), "a": f"On {src.name}",
                            "b": f"Part of {app.name}" if app is not None else "Part of no application yet", "st": env_of(env), "rows": wls, "appId": app.id if app is not None else "",
                            "team": self.w.teams.get(teams.get(name, ""), "")})
        return sorted(out, key=lambda x: (x["name"].lower(), x["a"].lower()))

    def _esx(self) -> dict[str, list[str]]:
        """The state of each ESXi host, as its vCenter says it."""
        out, hosts = {}, [e for e in self.w.els.values() if e.kind in HOST_KINDS]
        names = {n.lower(): e for e in hosts for n in (e.name, *(e.fqdns or []), *map(str, e.ips or []))}
        known = {(x["vc"], x.get("id")): e for e in hosts if (x := (e.meta or {}).get("vcsrc") or {}).get("vc")}
        for vc in [e for e in self.w.els.values() if e.kind == "vCenter"]:
            inv = get_setting(self.s, vcenter.inv_key(vc), {}) or {}
            for h in inv.get("hosts") or []:
                e = known.get((vc.id, h["id"])) or names.get(h["name"].lower()) or names.get(h["name"].lower().split(".")[0]) or names.get(str(h.get("mgmt") or "-"))
                if e is not None and h.get("state"):
                    st = VMWARE.get(str(h["state"]).upper(), [])
                    out[e.id] = aged([WARN, "In maintenance"] if h.get("maint") and st and st[0] == OK else st, inv.get("at", ""))
        return out

    def of(self, e) -> dict:
        """The words of one component."""
        fn = (self.manager if e.kind in ("Prism Central", "Nutanix Central", "vCenter") else self.ndb_server if e.id in self.ndbs else self.kubernetes if e.kind == "Kubernetes"
              else self.nsx_manager if e.kind == nsx.KIND else self.cluster if e.kind in CLUSTERS else self.host if e.kind in HOST_KINDS
              else self.database if apps.is_db(e) else self.application if apps.is_app(e) else self.other)
        return {k: v for k, v in fn(e).items() if v not in ("", [], None)}

    def all(self) -> dict:
        """Every component, and the namespaces."""
        return {"els": {e.id: self.of(e) | {"up": self.up(e)} for e in self.w.els.values()}, "ns": self.ns}


def look(c: Ctx) -> dict:
    """GET /api/components/views, for admins."""
    return Look(c).all()


def deployed(c: Ctx, w: World, x) -> list[dict]:
    """What an NDB deployed, for its page: each database with its component, its DB servers and its clusters."""
    at, kept = Look(c, w), next((k for e, k in ndb.everything(c.s) if e.id == x.id), {})
    by = {apps.src(e).get("id"): e for e in w.els.values() if apps.src(e).get("ndb") == x.id}
    out, idx = [], w.dbs()
    for d in ndb.Index.databases_of(kept):
        e = by.get(d["id"])
        if e is not None:
            y = at.database(e)
            out.append({"id": e.id, "name": e.name, "engine": y["as"], "servers": y.get("servers") or [], "on": y.get("on") or [], "env": e.env, "team": w.el_team(e), "users": y["b"]})
        else:  # its component was deleted, or it was never added
            refs = [idx.vm.get((x.id, i), ("", ""))[0] for i in d.get("servers") or []]
            out.append({"id": "", "name": d["name"], "engine": form_of(d), "servers": [w.vms[r][1]["n"] for r in refs if r], "on": sorted({w.vms[r][0].name for r in refs if r}),
                        "env": "", "team": "", "users": ""})
    return sorted(out, key=lambda r: r["name"].lower())


# ---------- the Application view on the map, for everyone: what is theirs in full, the rest as locked boxes

def names(s) -> dict:
    """The list of the component types, with the views an admin chose."""
    return get_setting(s, "names.type", {})


def servers(w: World, e) -> list[tuple[str, dict]]:
    """The DB servers of a database of NDB: [(the reference of its VM or "", the DB server)]."""
    src = apps.src(e)
    by = w.els.get(src.get("ndb") or "")
    kept = next((k for x, k in w.dbs().all if by is not None and x.id == by.id), {})
    d = next((d for d in ndb.Index.databases_of(kept) if d["id"] == src.get("id")), {})
    called = {v["id"]: v for v in kept.get("dbservers") or []}
    return [(w.dbs().vm.get((by.id, i), ("", ""))[0], called.get(i, {})) for i in d.get("servers") or []]


def vms_of(w: World, e) -> list[str]:
    """The VMs a component of the Application view is made of: the DB servers of a database, the VMs of an application."""
    if apps.is_db(e):
        return [ref for ref, _v in servers(w, e) if ref]
    if apps.is_app(e):
        app = str(apps.src(e).get("app") or e.name).lower()
        return [ref for ref, (_cl, v) in w.vms.items() if apps.app_of(v).lower() == app]
    return []


def addresses(w: World, e) -> list[str]:
    """The addresses of those VMs: who talks to a database, or to an application, is who talks to them."""
    return [str(a) for ref in vms_of(w, e)[:2000] for a in w.vms[ref][1].get("ips") or [] if a]


def why(w: World, e, x) -> str:
    """What a manager does for a component."""
    if x.kind == "Database service":
        d = described(w, e) or {"own": True, "made": ""}
        return "it is registered there" if not d["own"] else f"deployed it on {d['made']}" if d["made"] else "deployed it"
    below = [w.els[i] for i in apps.src(e).get("on") or [] if i in w.els] if e.kind != "Kubernetes" else []
    its = [b.name for b in below if x in w.managers(b) and (w.admin or w.el_mine(b))]
    return f"manages {words(its)}" if its else "manages it"


def described(w: World, e) -> dict | None:
    """A database of NDB in words, for its panel: its engine, every name, its time machine, where it comes from."""
    src, hit = apps.src(e), servers(w, e)
    by = w.els.get(src.get("ndb") or "")
    kept = next((k for x, k in w.dbs().all if by is not None and x.id == by.id), {})
    d = next((d for d in ndb.Index.databases_of(kept) if d["id"] == src.get("id")), None)
    if d is None:
        return None
    row = w.dbs()._row(by, d, hit[0][1] if hit and hit[0][1] else {"id": "", "name": ""})
    more = {"form": form_of(d), "own": d.get("own", True), "made": day(d.get("made", "")), "fresh": day(d.get("fresh", "")) if d.get("clone") else ""}
    return {k: row[k] for k in ("name", "db", "inside", "engine", "ver", "status", "tm", "sla", "clone", "ndb")} | more


def form_of(d: dict) -> str:
    """A database of NDB: Oracle 19c, RAC; PostgreSQL 18, high availability; SQL Server 2022."""
    eng = ndb.engine(d.get("engine", ""))
    return ndb.named(d) + (f", {apps.MANY[eng]}" if len(d.get("servers") or []) > 1 and eng in apps.MANY else "")


def day(iso: str) -> str:
    """4 March, with its year when it is not this one."""
    t = _time(iso.replace(" ", "T")) if iso else None
    return f"{t.day} {t:%B}" + (f" {t.year}" if t.year != now().year else "") if t is not None else ""


def built(w: World, e) -> list[dict]:
    """The VMs an NDB runs on, by what each does, for the map."""
    kept = next((k for x, k in w.dbs().all if x.id == e.id), {})
    f = ndbform.form(w, e, kept)
    return [{"name": r["name"], "boxes": [w.vm_box(*w.vms[v["ref"]], r["one"]) for v in r["vms"]]} for r in f["roles"] if r["vms"]]


def around(w: World, e, ins: list[dict], outs: list[dict]) -> dict:
    """Focus in the Application view: what it runs on, what it is made of, who needs it. ins and outs: those of Focus, its flows among them."""
    refs = vms_of(w, e)
    on = [w.els[i] for i in apps.src(e).get("on") or [] if i in w.els] or [w.els[b] for a, b, _k in w.deps if a == e.id and w.els[b].kind in CLUSTERS]
    on = list({x.id: x for x in (*on, *(w.vms[r][0] for r in refs))}.values())
    db = apps.is_db(e)
    parts = [w.vm_box(*w.vms[r], "DB server" if db else "") for r in sorted(refs, key=lambda r: w.vms[r][1]["n"].lower())]
    for x in parts:  # its size, as the page of the VM says it
        if x.get("ref"):
            x["cpu"], x["mem"] = w.vms[x["ref"]][1].get("cpu"), w.vms[x["ref"]][1].get("mem")
    if w.admin:
        parts += [{"ref": "", "name": v.get("name") or "DB server", "kind": "DB server", "health": "ok", "notes": ["no VM found"]} for ref, v in servers(w, e) if not ref]
    needs = merge_locked(w.needs(e, {x.id for x in on}))
    said = {x["ref"]: x for x in needs if x.get("ref")}
    made = {(src["ndb"], src["id"]): x for x in w.els.values() if (src := apps.src(x)).get("ndb") and x is not e}
    for x in outs:  # its VMs talked to a DB server of a database: it needs it, as far as the traffic says
        for d in w.dbs().databases(x.get("ref", "")) if x.get("flow") else []:
            y = made.get((d["ndbId"], d["id"]))
            if y is None or not w.el_mine(y):
                continue
            row = said.get(f"c:{y.id}")
            if row is None:
                needs.append(row := w.el_box(y) | {"flow": True})
                said[row["ref"]] = row
            row["ports"] = list(dict.fromkeys([*(row.get("ports") or []), *(x.get("ports") or [])]))
            row["n"], row["blocked"] = row.get("n", 0) + x.get("n", 0), row.get("blocked", 0) + x.get("blocked", 0)
    by_app = {str(apps.src(x).get("app") or x.name).lower(): x for x in w.els.values() if apps.is_app(x)}
    users: dict[str, dict] = {}
    for x in ins:
        app = by_app.get(str(x.get("app") or "").lower()) if x.get("flow") and x.get("kind") == "VM" else None
        if app is not None and app is not e:  # the VMs of an application are this application
            x = w.el_box(app) | {k: x[k] for k in ("flow", "ports", "n", "blocked") if k in x}
        k = x.get("ref") or f"{x.get('kind')}|{x.get('name') or x.get('team')}"
        was = users.get(k)
        if was is None:
            users[k] = dict(x)
        else:
            was["ports"] = list(dict.fromkeys([*(was.get("ports") or []), *(x.get("ports") or [])]))
            was["n"], was["blocked"] = was.get("n", 0) + x.get("n", 0), was.get("blocked", 0) + x.get("blocked", 0)
    for x in users.values():  # an application, with how many VMs it has here
        y = w.els.get(x.get("ref", "")[2:]) if x.get("ref", "").startswith("c:") else None
        if y is not None and apps.is_app(y) and (n := sum(1 for r in vms_of(w, y) if w.vm_mine(w.vms[r][1]))):
            x["vms"] = n
    return {"on": merge_locked([w.cluster_box(x) for x in sorted(on, key=lambda x: x.name.lower())]), "parts": merge_locked(parts), "partsName": "DB servers" if db else "Its VMs",
            "needs": needs, "users": list(users.values()), "db": described(w, e) if db and w.el_mine(e) else None,
            "ns": [] if db else [n | {"rows": []} for n in _spaces(w.c, w) if n["appId"] == e.id]}


def board(c: Ctx) -> dict:
    """Everything of the Application view, to choose from: the databases by engine, the applications, the namespaces."""
    w, n = World(c), names(c.s)
    mine = sorted((e for e in w.els.values() if view_of(n, e.kind) == APPLICATION), key=lambda e: e.name.lower())
    over = lambda e: w.els.get(apps.src(e).get("ndb") or "")  # noqa: E731
    box = lambda e: w.el_box(e) | ({"by": over(e).name} if over(e) is not None and w.admin else {})  # noqa: E731
    groups: dict[str, list] = {}
    for e in mine:
        if apps.is_db(e):
            groups.setdefault("Oracle" if e.kind.startswith("Oracle") else e.kind, []).append(box(e))
    return {"dbs": [{"name": k, "rows": merge_locked(v)} for k, v in sorted(groups.items())], "apps": merge_locked([box(e) for e in mine if not apps.is_db(e)]),
            "ns": [x | {"rows": []} for x in _spaces(c, w)], "admin": w.admin}


def _spaces(c: Ctx, w: World) -> list[dict]:
    """The namespaces this person may see: every one for admins, those of their teams for the others."""
    x = Look.__new__(Look)
    x.c, x.s, x.w = c, c.s, w
    x.k8s = {y.id: (y, get_setting(c.s, k8sinv.key(y.id), {}) or {}) for y in c.s.scalars(select(SecSource).where(SecSource.kind == "k8s"))}
    return [n for n in x.namespaces() if w.admin or n["team"].lower() in w.my_names]


def with_states(w: World, form: dict) -> dict:
    """The form of an NDB (ndbform.form), with the state of each of its VMs at the last reading."""
    for role in form["roles"]:
        for x in role["vms"]:
            x["st"] = aged(vm_state(w.vms[x["ref"]][1]), w.vms_at.get(x["cl"], ""))
    return form
