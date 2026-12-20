"""2.3c: NDB (Nutanix Database Service) read into the map and the subnets.

Planned 15 December, chosen 16 December 11:05, in 2.3c since 17 December 08:12.

An NDB server is a component with a read-only vault account (meta.ndb: url, acc, env, on). At each automatic scan, or Read now,
IT Factory reads its API (https://<ndb>/era/v0.9, basic auth, GET only):
- /clusters: the Nutanix clusters NDB knows;
- /dbservers: the DB server VMs, their name in NDB and the name of their VM, its UUID, their addresses and cluster;
- /databases and /clones: each database, its name in NDB, its own name and those of the databases inside, its engine, its state, the DB
  servers it runs on (and the primary one), its time machine, what it is a clone of;
- /tms: the time machines and their SLA;
- /resources/networks: the VLANs NDB uses, each with how addresses are given (NDB's own IP pool, the cluster's IPAM, or DHCP),
  its range and its gateway.

What is read is kept in the setting ndb:<component id>. It shows on the map (Focus on a DB server VM, Focus on the NDB server),
on the subnet's page in Network, and counts as used in free and used subnets; NDB's own IP pools are checked against the IPAM
pools of the clusters and the addresses taken in Network. A part NDB does not give keeps what was kept before.

2.5d (Jerem, 18 December 20:35: "vmname can be see on ndb as well as database name, database name in ndb and so on and it can have a match on
the vm in the nutanix based cluster"): Index ties each DB server to its VM, for the page of the VM, the map, Go to, and the page of the NDB
server, which says the DB servers with no VM found too.

2.5e: each database is a component of the Application view, added at each reading (apps.py), and the NDB itself, with its VMs, is in the
Management view (ndbform.py). /clusters says the state of each cluster for NDB, and eraVersion of the DB servers the version of NDB on them.
"""

import ipaddress
import re
import threading

import httpx
from sqlalchemy import select

from . import db, tasks, web
from .core import get_setting, put_setting, record
from .net import Refused
from .tables import Element, IpAddress, Subnet, now

# 2.5d: in full, as Nutanix's own Terraform provider asks them (nutanix/sdks/v3/era): without detailed, a database comes without its DB servers
PATHS = {"clusters": "/era/v0.9/clusters",
         "dbservers": "/era/v0.9/dbservers?load-dbserver-cluster=false&load-databases=false&load-clones=false&detailed=false&load-metrics=false&time-zone=UTC",
         "databases": "/era/v0.9/databases?detailed=true&load-dbserver-cluster=false&order-by-dbserver-cluster=false",
         "clones": "/era/v0.9/clones?detailed=true&any-status=false&load-dbserver-cluster=false&order-by-dbserver-cluster=false&order-by-dbserver-logical-cluster=false&time-zone=UTC",
         "tms": "/era/v0.9/tms", "networks": "/era/v0.9/resources/networks?detailed=true"}
KEEP = 2000
# the databases an engine makes for itself: never shown as one of yours
SYSTEM = {"postgres", "template0", "template1", "master", "model", "msdb", "tempdb", "mysql", "information_schema", "performance_schema", "sys", "admin", "config", "local"}


def key(e: Element | str) -> str:
    """Where what was read of an NDB server is kept."""
    return f"ndb:{e if isinstance(e, str) else e.id}"


def _props(x: dict) -> dict:
    """NDB lists its properties as [{"name", "value"}]."""
    return {str(p.get("name") or ""): str(p.get("value") or "") for p in x.get("properties") or [] if isinstance(p, dict)}


def _ips(x) -> list[str]:
    out = []
    for a in x if isinstance(x, list) else []:
        a = a.get("ip") if isinstance(a, dict) else a
        try:
            out.append(str(ipaddress.ip_address(str(a))))
        except ValueError:
            continue
    return out[:8]


def _database(x: dict, clone: bool) -> dict:
    """One database or one clone: its name in NDB, its own name, the databases inside, and the DB servers it runs on."""
    nodes = [n for n in x.get("databaseNodes") or [] if isinstance(n, dict) and n.get("dbserverId")]
    inside = []
    for d in x.get("linkedDatabases") or []:
        name = str(d.get("databaseName") or d.get("name") or "")[:80] if isinstance(d, dict) else ""
        info = d.get("info") if isinstance(d, dict) else None
        info = (info.get("info") if isinstance(info.get("info"), dict) else info) if isinstance(info, dict) else {}
        if name and info.get("created_by") != "system" and name.lower() not in SYSTEM and name not in inside:
            inside.append(name)
    return {"id": str(x.get("id") or ""), "name": str(x.get("name") or "")[:80], "db": str(x.get("databaseName") or "")[:80], "inside": inside[:50],
            "engine": str(x.get("databaseType") or x.get("type") or ""), "status": str(x.get("status") or ""), "tm": str(x.get("timeMachineId") or ""),
            "clustered": bool(x.get("clustered")), "servers": [str(n["dbserverId"]) for n in nodes], "primary": [str(n["dbserverId"]) for n in nodes if n.get("primary")],
            "clone": clone or bool(x.get("clone")), "parent": str(x.get("parentDatabaseId") or x.get("parentSourceDatabaseId") or ""),
            # 2.5e, as the sample answers of Nutanix's own Ansible collection show them (ntnx_ndb_databases_info, ntnx_ndb_clones_info): its version is
            # one of its properties, a clone says the time machine it comes from and when it was refreshed, eraCreated is false for one registered
            "ver": _props(x).get("version", "")[:40], "made": str(x.get("dateCreated") or "")[:19], "own": x.get("eraCreated") is not False,
            "from": str(x.get("parentTimeMachineId") or ""), "fresh": str((x.get("metadata") or {}).get("lastRefreshTimestamp") or "")[:19] if isinstance(x.get("metadata"), dict) else ""}


def parse(raw: dict) -> dict:
    """The answers of NDB, in the shape IT Factory keeps. A part not given is None."""
    cls = {str(x.get("id")): str(x.get("name") or "")[:80] for x in raw.get("clusters") or [] if isinstance(x, dict)} if raw.get("clusters") is not None else {}
    out: dict = {k: None for k in PATHS}
    if raw.get("clusters") is not None:
        out["clusters"] = [{"id": str(x.get("id")), "name": str(x.get("name") or "")[:80], "status": str(x.get("status") or "")[:20]} for x in raw["clusters"] if isinstance(x, dict)][:100]
    if raw.get("dbservers") is not None:
        out["dbservers"] = [{"id": str(x.get("id") or ""), "name": str(x.get("name") or "")[:80], "ips": _ips(x.get("ipAddresses")),
                             "cluster": cls.get(str(x.get("nxClusterId") or ""), ""),
                             "vm": str(x.get("vmClusterName") or x.get("name") or "")[:80], "vmId": str(x.get("vmClusterUuid") or ""),
                             "status": str(x.get("status") or ""), "engine": str(x.get("databaseType") or ""), "era": str(x.get("eraVersion") or "")[:40],
                             "ver": _props(x).get("application_version", "")[:40]}
                            for x in raw["dbservers"] if isinstance(x, dict) and not x.get("placeholder")][:KEEP]
    for k in ("databases", "clones"):
        if raw.get(k) is not None:
            out[k] = [_database(x, k == "clones") for x in raw[k] if isinstance(x, dict) and not x.get("placeholder")][:KEEP]
    if raw.get("tms") is not None:
        out["tms"] = [{"id": str(x.get("id") or ""), "name": str(x.get("name") or "")[:80], "db": str(x.get("databaseId") or ""),
                       "sla": str((x.get("sla") or {}).get("name") or x.get("slaName") or ""),
                       "status": str(x.get("status") or "")} for x in raw["tms"] if isinstance(x, dict)][:KEEP]
    of = {t["id"]: t["db"] for t in out["tms"] or [] if t["id"]}
    vers = {(x["id"], engine(x["engine"])): x["ver"] for x in out["dbservers"] or [] if x["ver"]}  # of a server of the same engine only
    for d in Index.databases_of(out):
        d["parent"] = d["parent"] or (of.get(d["from"], "") if d["clone"] else "")
        d["ver"] = d["ver"] or next((vers[k] for i in d["servers"] if (k := (i, engine(d["engine"]))) in vers), "")
    if raw.get("networks") is not None:
        nets = []
        for x in raw["networks"]:
            if not isinstance(x, dict):
                continue
            p = _props(x)
            pools = [[str(r.get("startIP") or r.get("startIp") or ""), str(r.get("endIP") or r.get("endIp") or "")] for r in x.get("ipPools") or [] if isinstance(r, dict)]
            managed = bool(x.get("managed")) or bool(pools)
            kind = str(x.get("type") or "")
            how = "NDB's own IP pool" if managed else "DHCP" if kind.upper() == "DHCP" else "the cluster's IPAM"
            nets.append({"id": str(x.get("id") or ""), "name": str(x.get("name") or "")[:80], "cluster": cls.get(str(x.get("clusterId") or ""), ""), "type": kind, "how": how,
                         "pools": [r for r in pools if r[0] and r[1]][:8], "gw": p.get("VLAN_GATEWAY", ""), "mask": p.get("VLAN_SUBNET_MASK", "")})
        out["networks"] = nets[:500]
    return out


def read(url: str, login: str, password: str, cas: str) -> dict:
    """Read one NDB server, GET only. Gives what parse() gives."""
    web.check_target(url)
    base, auth = url.rstrip("/"), httpx.BasicAuth(login, password)
    raw = {}
    try:
        with web.client(cas, timeout=30) as c:
            for k, path in PATHS.items():
                st, body = fetch(c, base, path, auth)
                if st not in (200, 401) and "?" in path:  # an NDB that does not take these words: its plain list
                    st, body = fetch(c, base, path.partition("?")[0], auth)
                if st == 401:
                    raise Refused("NDB refused the user name or the password.")
                if st != 200:
                    if k == "clusters":
                        raise Refused(f"This does not answer like NDB (era/v0.9): {st}.")
                    continue
                rows = next((body[x] for x in (k, "entities") if isinstance(body.get(x), list)), []) if isinstance(body, dict) else body
                raw[k] = rows if isinstance(rows, list) else []
    except httpx.HTTPError as e:
        raise Refused(f"NDB cannot be reached. {web.why(e)}") from None
    return parse(raw)


def fetch(c: httpx.Client, base: str, path: str, auth) -> tuple[int, object]:
    """One GET. The tests replace this function with a stand-in NDB."""
    r = c.get(base + path, auth=auth, headers={"Accept": "application/json"})
    try:
        return r.status_code, r.json() if r.content else {}
    except ValueError:
        return r.status_code, {}


def _parts(v: str) -> list[int]:
    """2.10 is newer than 2.9."""
    return [int(x) for x in re.findall(r"\d+", v)]


def keep(s, e: Element, got: dict, when: str) -> list[str]:
    """Keep what was read; a part not given keeps what was kept before."""
    kept = get_setting(s, key(e), {})
    for k, v in got.items():
        if v is not None:
            kept[k] = v
    kept["at"] = when
    put_setting(s, key(e), kept)
    newest = max((x.get("era", "") for x in kept.get("dbservers") or []), key=_parts, default="")
    if newest:  # 2.5e: NDB does not say its own version here; its DB servers say the one they have from it
        from .prism import _set
        _set(e, {"NDB": (newest, "")}, when, by="NDB")
    words = (("databases", "database(s)"), ("clones", "clone(s)"), ("dbservers", "DB server(s)"), ("tms", "time machine(s)"), ("networks", "network(s)"))
    return [f"{len(got[k])} {w}" for k, w in words if got.get(k) is not None and (k != "clones" or got[k])]


def run_one(s, e: Element, who: str, ip: str = "") -> list[str]:
    """Read one NDB server now and keep it; Activity says what was read, or why not."""
    from . import apps
    from .automation import _account

    cfg = (e.meta or {}).get("ndb") or {}
    when = now().isoformat(timespec="seconds")
    try:
        login, password = _account(s, {"acc": cfg.get("acc", ""), "env": cfg.get("env", ""), "name": "NDB"})
        got = read(cfg.get("url", ""), login, password, web.published_cas(s))
    except Refused as x:
        e.meta = {**(e.meta or {}), "ndb": {**cfg, "err": str(x)[:300], "at": when}}
        record(s, who, ip, "NDB not read", e.name, str(x)[:300])
        raise
    tasks.alone(s)  # 2.6a
    words = keep(s, e, got, when)
    words += apps.apart(s, "Its databases", apps.from_ndb, e, got, when, who, ip)  # 2.5e: each is a component of the Application view
    e.meta = {**(e.meta or {}), "ndb": {**cfg, "err": "", "at": when, "seen": ", ".join(words)}}
    record(s, who, ip, "NDB read", e.name, ", ".join(words))
    return words


def wanted(s) -> list[str]:
    """The NDB servers read at each automatic scan."""
    return [e.id for e in s.scalars(select(Element)) if ((e.meta or {}).get("ndb") or {}).get("on")]


def launch(ids: list[str], kind: str = "ndb", what: str = "NDB", run=None) -> None:
    """Read these in the background, one task each: the NDB servers, and with their own run the NSX Managers (2.5e)."""
    for i in ids:
        threading.Thread(target=_bg, args=(i, kind, what, run or run_one), daemon=True).start()


def _bg(eid: str, kind: str, what: str, run) -> None:
    with db.session() as s:
        e = s.get(Element, eid)
        if e is None:
            return
        tid = tasks.begin(s, kind, e.id, f"Read {what} {e.name}", by="automatic scan")
        s.commit()
        work = tasks.Work(tid)
        try:
            words = run(s, e, "automatic scan")
            s.commit()
            work.end("done", ", ".join(words)[:600])
        except Refused as x:
            s.commit()
            work.end("failed", str(x)[:600])
        except Exception as x:  # noqa: BLE001  never leave the task running
            s.rollback()
            work.end("failed", f"IT Factory stopped: {x.__class__.__name__}")


# ---------- where NDB shows

def everything(s) -> list[tuple[Element, dict]]:
    """Each NDB server with what was read of it. 2.6a: PostgreSQL finds them, so that the other components are not read for it."""
    return [(e, get_setting(s, key(e), {})) for e in s.scalars(select(Element).where(Element.meta.op("?")("ndb"))) if (e.meta or {}).get("ndb")]


def engine(x: str) -> str:
    """postgres_database as people say it: PostgreSQL."""
    x = x.removesuffix("_database")
    return {"postgres": "PostgreSQL", "oracle": "Oracle", "sqlserver": "SQL Server", "mssql": "SQL Server", "mariadb": "MariaDB", "mysql": "MySQL", "mongodb": "MongoDB"}.get(x.lower(), x)


SQL_SERVER = {8: "2000", 9: "2005", 10: "2008", 11: "2012", 12: "2014", 13: "2016", 14: "2017", 15: "2019", 16: "2022", 17: "2025"}


def release(eng: str, v: str) -> str:
    """The version of an engine as people say it: 19.0.0.0 of Oracle is 19c, 16.0.1000.6 of SQL Server is 2022, 18.1 of PostgreSQL is 18."""
    m = re.search(r"(\d+)(?:\.(\d+))?", v or "")
    if not m:
        return ""
    first, second = int(m[1]), int(m[2] or 0)
    if eng == "Oracle":  # 23.26 and later is 26ai: https://docs.oracle.com/en/database/oracle/oracle-database/26/upgrd/oracle-database-release-numbers.html
        return f"{second}ai" if first == 23 and second >= 26 else f"{first}{'g' if first < 12 else 'c' if first < 23 else 'ai'}"
    if eng == "SQL Server":
        return str(first) if first >= 2000 else SQL_SERVER.get(first, "")
    return str(first) if eng == "PostgreSQL" and first >= 10 else m[0]


def named(d: dict) -> str:
    """The engine of a database with its version: Oracle 19c, PostgreSQL 18; the engine alone when NDB did not say the version."""
    eng = engine(d.get("engine", ""))
    return f"{eng} {release(eng, d.get('ver', ''))}".strip()


class Index:
    """2.5d: every DB server and database of NDB, with the VM each DB server is.

    The VM is found by its UUID, else by an address of the DB server, else by its name: on the cluster NDB names, or the only VM of that name.
    vms: (its reference, its cluster, the VM as its reading keeps it). Read once for a page: many VMs, then one look each.
    """

    def __init__(self, s, vms):
        self.all = [(e, kept) for e, kept in everything(s) if kept.get("dbservers") or kept.get("databases")]
        self.vm: dict[tuple[str, str], tuple[str, str]] = {}  # (NDB server, DB server) -> (VM, how it was found)
        self.at: dict[str, list] = {}  # VM -> its DB servers: (NDB server, DB server)
        self.vms: dict[str, tuple[Element, dict]] = {}
        self._tm, self._name, self._on = {}, {}, {}  # of each NDB server: its time machines, the names of its databases, the databases of each DB server
        if not self.all:
            return
        for e, kept in self.all:
            self._tm[e.id] = {t["id"]: t for t in kept.get("tms") or [] if t["id"]}
            self._name[e.id] = {d["id"]: d["name"] for d in self.databases_of(kept) if d["id"]}
            for d in self.databases_of(kept):
                for i in d.get("servers") or []:
                    self._on.setdefault((e.id, i), []).append(d)
        ids, ips, names, known = {}, {}, {}, set()
        for ref, e, v in vms:
            self.vms[ref] = (e, v)
            known.add(e.name.lower())
            ids[str(v.get("id") or "").lower()] = ref
            for a in v.get("ips") or []:
                ips.setdefault(str(a), ref)
            names.setdefault(v["n"].lower(), []).append((ref, e.name.lower()))
        for e, kept in self.all:
            for x in kept.get("dbservers") or []:
                hit, how = ids.get((x.get("vmId") or "-").lower(), ""), "its UUID"
                if not hit:
                    hit, how = next((ips[a] for a in x.get("ips") or [] if a in ips), ""), "its address"
                if not hit:
                    cl = str(x.get("cluster") or "").lower()
                    same = [r for n in dict.fromkeys(str(x.get(k) or "").lower() for k in ("vm", "name")) if n for r in names.get(n, [])]
                    mine = [r for r, at in same if at == cl] or ([same[0][0]] if cl not in known and len({r for r, _at in same}) == 1 else [])  # NDB may name the cluster its own way
                    hit, how = mine[0] if mine else "", "its name"
                if hit:
                    self.vm[(e.id, x["id"])] = (hit, how)
                    self.at.setdefault(hit, []).append((e, x))

    @staticmethod
    def databases_of(kept: dict) -> list[dict]:
        """The databases, then the clones."""
        return [*(kept.get("databases") or []), *(kept.get("clones") or [])]

    def _row(self, e: Element, d: dict, x: dict) -> dict:
        """A database with every name it has, on one of its DB servers."""
        tm, of = self._tm[e.id].get(d.get("tm"), {}), self._name[e.id].get(d.get("parent"), "")
        many = len(d.get("servers") or []) > 1
        return {"id": d["id"], "name": d["name"], "db": d.get("db", "") if d.get("db") != d["name"] else "", "inside": [n for n in d.get("inside") or [] if n != d["name"]],
                "engine": named(d), "ver": d.get("ver", ""), "status": d.get("status", ""), "tm": tm.get("name", ""), "sla": tm.get("sla", ""), "ndb": e.name, "ndbId": e.id,
                "server": x["name"], "role": "" if not many or not d.get("primary") else "primary" if x["id"] in d["primary"] else "replica",
                "nodes": len(d.get("servers") or []), "clone": (of or "another database") if d.get("clone") else ""}

    def databases(self, ref: str) -> list[dict]:
        """What NDB runs on a VM: its databases and its clones."""
        return [self._row(e, d, x) for e, x in self.at.get(ref, []) for d in self._on.get((e.id, x["id"]), [])]

    def servers(self, ref: str) -> list[dict]:
        """The DB servers that a VM is, under their name in NDB."""
        return [{"name": x["name"], "ndb": e.name, "ndbId": e.id, "status": x.get("status", ""), "engine": engine(x.get("engine", "")), "how": self.vm[(e.id, x["id"])][1]}
                for e, x in self.at.get(ref, [])]

    def table(self, e: Element) -> list[dict]:
        """Every DB server of an NDB server, with its VM when a reading has it, and what runs on it."""
        kept = next((k for x, k in self.all if x.id == e.id), {})
        out = []
        for x in kept.get("dbservers") or []:
            ref, how = self.vm.get((e.id, x["id"]), ("", ""))
            cl, v = self.vms.get(ref, (None, {}))
            out.append({"id": x["id"], "name": x["name"], "vmName": x.get("vm", ""), "ips": x.get("ips") or [], "engine": engine(x.get("engine", "")), "status": x.get("status", ""),
                        "cluster": x.get("cluster", ""), "ref": ref,
                        "vm": {"n": v["n"], "id": v.get("id") or v["n"], "cl": cl.id, "clName": cl.name, "how": how} if cl is not None else None,
                        "dbs": [self._row(e, d, x) for d in self._on.get((e.id, x["id"]), [])]})
        return sorted(out, key=lambda r: (r["vm"] is not None, r["name"].lower()))

    def find(self, q: str, mine, admin: bool) -> list[dict]:
        """The databases and the DB servers that one of their names finds, for Go to: {"name", "kind", "ref", "where"}.

        mine(v): a VM this person may open; the others are never named. One with no VM found opens its NDB server, for admins.
        """
        out = []
        for e, kept in self.all:
            servers = {x["id"]: x for x in kept.get("dbservers") or []}

            def place(ids, e=e, servers=servers):
                """The first of these DB servers that this person may open: (its reference, where it is)."""
                refs = [self.vm[(e.id, i)][0] for i in ids if (e.id, i) in self.vm]
                ref = next((r for r in refs if mine(self.vms[r][1])), "")
                if ref:
                    cl, v = self.vms[ref]
                    return ref, f"on {v['n']}, {cl.name}" + (f" and {len(ids) - 1} more" if len(ids) > 1 else "")
                if not admin:
                    return "", ""
                return f"c:{e.id}", f"on {servers[ids[0]]['name']}, no VM found" if ids else f"in {e.name}"

            for d in self.databases_of(kept):
                hit = next((n for n in (d["name"], d.get("db", ""), *(d.get("inside") or [])) if n and q in n.lower()), "")
                ref, at = place([i for i in dict.fromkeys([*(d.get("primary") or []), *(d.get("servers") or [])]) if i in servers]) if hit else ("", "")
                if ref:
                    said = [named(d), f"in {d['name']}" if hit != d["name"] else "", at]
                    out.append({"name": hit, "kind": "Clone" if d.get("clone") else "Database", "ref": ref, "where": " · ".join(t for t in said if t), "of": (e.id, d["id"])})
            for x in servers.values():
                called = self.vms[self.vm[(e.id, x["id"])][0]][1]["n"] if (e.id, x["id"]) in self.vm else ""
                ref, at = place([x["id"]]) if q in x["name"].lower() and x["name"].lower() != called.lower() else ("", "")  # else the VM is found by its own name
                if ref:
                    out.append({"name": x["name"], "kind": "DB server", "ref": ref, "where": f"{at}, NDB {e.name}" if called else f"no VM found, NDB {e.name}"})
        return out


def _net(x: Subnet) -> ipaddress.IPv4Network | None:
    try:
        return ipaddress.ip_network(x.cidr, strict=False)
    except ValueError:
        return None


def _in(a: str, n) -> bool:
    try:
        return n is not None and ipaddress.ip_address(a) in n
    except ValueError:
        return False


def on_subnet(s, x: Subnet, every: list | None = None) -> list[dict]:
    """The NDB networks on a subnet of Network: by name, a name it has on a cluster, its gateway or its pool.

    every: what everything() gave, read once by a page that shows many subnets (2.6a: 300 subnets read every component 600 times).
    """
    n, names = _net(x), {x.name} | {a.get("name") for a in x.aliases or []}
    out = []
    for e, kept in everything(s) if every is None else every:
        for net in kept.get("networks") or []:
            if net["name"] in names or _in(net.get("gw", ""), n) or any(_in(p[0], n) for p in net.get("pools") or []):
                out.append(net | {"ndb": e.name})
    return out


def checks(s, x: Subnet, nets: list[dict] | None = None) -> list[dict]:
    """NDB's own IP pools on this subnet against the IPAM pools of the clusters and the addresses taken in Network. nets: what on_subnet() gave."""
    out = []
    nets = on_subnet(s, x) if nets is None else nets
    if not any(n.get("pools") for n in nets):
        return out
    taken = [i.ip for i in s.scalars(select(IpAddress).where(IpAddress.subnet_id == x.id))]
    ipam = [(r.get("from", ""), r.get("to", "")) for r in x.ranges or [] if r.get("type") == "ipam"]

    def inside(a: str, lo: str, hi: str) -> bool:
        try:
            return ipaddress.ip_address(lo) <= ipaddress.ip_address(a) <= ipaddress.ip_address(hi)
        except ValueError:
            return False
    for net in nets:
        for lo, hi in net.get("pools") or []:
            over = [f"{a}-{b}" for a, b in ipam if inside(lo, a, b) or inside(hi, a, b) or inside(a, lo, hi)]
            used = [a for a in taken if inside(a, lo, hi)]
            out.append({"ok": not over and not used, "text": f"NDB pool {lo} to {hi} ({net['ndb']}, {net['name']})"
                        + (f": crosses the IPAM pool {', '.join(over)}" if over else "") + (f": {', '.join(used[:5])} taken in Network" if used else ": no other pool, no address taken")})
    return out
