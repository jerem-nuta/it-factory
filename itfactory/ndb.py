"""2.3c: NDB (Nutanix Database Service) read into the map and the subnets.

Planned 15 December, chosen 16 December 11:05, in 2.3c since 17 December 08:12.

An NDB server is a component with a read-only vault account (meta.ndb: url, acc, env, on). At each automatic scan, or Read now,
IT Factory reads its API (https://<ndb>/era/v0.9, basic auth, GET only):
- /clusters: the Nutanix clusters NDB knows;
- /dbservers: the DB server VMs, their addresses and cluster;
- /databases: each database, its engine, its state, the DB servers it runs on, its time machine;
- /tms: the time machines and their SLA;
- /resources/networks: the VLANs NDB uses, each with how addresses are given (NDB's own IP pool, the cluster's IPAM, or DHCP),
  its range and its gateway.

What is read is kept in the setting ndb:<component id>. It shows on the map (Focus on a DB server VM, Focus on the NDB server),
on the subnet's page in Network, and counts as used in free and used subnets; NDB's own IP pools are checked against the IPAM
pools of the clusters and the addresses taken in Network. A part NDB does not give keeps what was kept before.
"""

import ipaddress
import threading

import httpx
from sqlalchemy import select

from . import db, tasks, web
from .core import get_setting, put_setting, record
from .net import Refused
from .tables import Element, IpAddress, Subnet, now

PATHS = {"clusters": "/era/v0.9/clusters", "dbservers": "/era/v0.9/dbservers", "databases": "/era/v0.9/databases", "tms": "/era/v0.9/tms",
         "networks": "/era/v0.9/resources/networks"}
KEEP = 2000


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


def parse(raw: dict) -> dict:
    """The answers of NDB, in the shape IT Factory keeps. A part not given is None."""
    cls = {str(x.get("id")): str(x.get("name") or "")[:80] for x in raw.get("clusters") or [] if isinstance(x, dict)} if raw.get("clusters") is not None else {}
    out: dict = {k: None for k in PATHS}
    if raw.get("clusters") is not None:
        out["clusters"] = [{"id": k, "name": v} for k, v in cls.items()][:100]
    if raw.get("dbservers") is not None:
        out["dbservers"] = [{"id": str(x.get("id") or ""), "name": str(x.get("name") or "")[:80], "ips": _ips(x.get("ipAddresses")),
                             "cluster": cls.get(str(x.get("nxClusterId") or ""), ""),
                             "vm": str(x.get("vmClusterName") or x.get("name") or "")[:80], "status": str(x.get("status") or ""), "engine": str(x.get("databaseType") or "")}
                            for x in raw["dbservers"] if isinstance(x, dict)][:KEEP]
    if raw.get("databases") is not None:
        out["databases"] = [{"id": str(x.get("id") or ""), "name": str(x.get("name") or "")[:80], "engine": str(x.get("databaseType") or x.get("type") or ""),
                             "status": str(x.get("status") or ""), "tm": str(x.get("timeMachineId") or ""), "clustered": bool(x.get("clustered")),
                             "servers": [str(n["dbserverId"]) for n in x.get("databaseNodes") or [] if isinstance(n, dict) and n.get("dbserverId")]}
                            for x in raw["databases"] if isinstance(x, dict)][:KEEP]
    if raw.get("tms") is not None:
        out["tms"] = [{"id": str(x.get("id") or ""), "name": str(x.get("name") or "")[:80], "db": str(x.get("databaseId") or ""),
                       "sla": str((x.get("sla") or {}).get("name") or x.get("slaName") or ""),
                       "status": str(x.get("status") or "")} for x in raw["tms"] if isinstance(x, dict)][:KEEP]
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
                if st == 401:
                    raise Refused("NDB refused the user name or the password.")
                if st != 200:
                    if k == "clusters":
                        raise Refused(f"This does not answer like NDB (era/v0.9): {st}.")
                    continue
                raw[k] = body if isinstance(body, list) else body.get("entities") if isinstance(body, dict) and isinstance(body.get("entities"), list) else []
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


def keep(s, e: Element, got: dict, when: str) -> list[str]:
    """Keep what was read; a part not given keeps what was kept before."""
    kept = get_setting(s, key(e), {})
    for k, v in got.items():
        if v is not None:
            kept[k] = v
    kept["at"] = when
    put_setting(s, key(e), kept)
    return [f"{len(got[k])} {w}" for k, w in (("databases", "database(s)"), ("dbservers", "DB server(s)"), ("tms", "time machine(s)"), ("networks", "network(s)")) if got.get(k) is not None]


def run_one(s, e: Element, who: str, ip: str = "") -> list[str]:
    """Read one NDB server now and keep it; Activity says what was read, or why not."""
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
    words = keep(s, e, got, when)
    e.meta = {**(e.meta or {}), "ndb": {**cfg, "err": "", "at": when, "seen": ", ".join(words)}}
    record(s, who, ip, "NDB read", e.name, ", ".join(words))
    return words


def wanted(s) -> list[str]:
    """The NDB servers read at each automatic scan."""
    return [e.id for e in s.scalars(select(Element)) if ((e.meta or {}).get("ndb") or {}).get("on")]


def launch(ids: list[str]) -> None:
    """Read these NDB servers in the background, one task each."""
    for i in ids:
        threading.Thread(target=_bg, args=(i,), daemon=True).start()


def _bg(eid: str) -> None:
    with db.session() as s:
        e = s.get(Element, eid)
        if e is None:
            return
        tid = tasks.begin(s, "ndb", e.id, f"Read NDB {e.name}", by="automatic scan")
        s.commit()
        work = tasks.Work(tid)
        try:
            words = run_one(s, e, "automatic scan")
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
    """Each NDB server with what was read of it."""
    return [(e, get_setting(s, key(e), {})) for e in s.scalars(select(Element)) if (e.meta or {}).get("ndb")]


def on_vm(s, name: str, ips: list[str]) -> list[dict]:
    """The databases NDB runs on a VM (matched by its addresses, else its name), with their time machine and SLA."""
    out = []
    for e, kept in everything(s):
        servers = [x for x in kept.get("dbservers") or [] if set(x.get("ips") or []) & set(ips) or (name and name in (x.get("vm"), x.get("name")))]
        ids = {x["id"] for x in servers}
        tms = {t["id"]: t for t in kept.get("tms") or []}
        for d in kept.get("databases") or []:
            if ids & set(d.get("servers") or []):
                tm = tms.get(d.get("tm", ""), {})
                out.append({"name": d["name"], "engine": d.get("engine", ""), "status": d.get("status", ""), "tm": tm.get("name", ""), "sla": tm.get("sla", ""), "ndb": e.name, "ndbId": e.id})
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


def on_subnet(s, x: Subnet) -> list[dict]:
    """The NDB networks on a subnet of Network: by name, a name it has on a cluster, its gateway or its pool."""
    n, names = _net(x), {x.name} | {a.get("name") for a in x.aliases or []}
    out = []
    for e, kept in everything(s):
        for net in kept.get("networks") or []:
            if net["name"] in names or _in(net.get("gw", ""), n) or any(_in(p[0], n) for p in net.get("pools") or []):
                out.append(net | {"ndb": e.name})
    return out


def checks(s, x: Subnet) -> list[dict]:
    """NDB's own IP pools on this subnet against the IPAM pools of the clusters and the addresses taken in Network."""
    out = []
    taken = [i.ip for i in s.scalars(select(IpAddress).where(IpAddress.subnet_id == x.id))]
    ipam = [(r.get("from", ""), r.get("to", "")) for r in x.ranges or [] if r.get("type") == "ipam"]

    def inside(a: str, lo: str, hi: str) -> bool:
        try:
            return ipaddress.ip_address(lo) <= ipaddress.ip_address(a) <= ipaddress.ip_address(hi)
        except ValueError:
            return False
    for net in on_subnet(s, x):
        for lo, hi in net.get("pools") or []:
            over = [f"{a}-{b}" for a, b in ipam if inside(lo, a, b) or inside(hi, a, b) or inside(a, lo, hi)]
            used = [a for a in taken if inside(a, lo, hi)]
            out.append({"ok": not over and not used, "text": f"NDB pool {lo} to {hi} ({net['ndb']}, {net['name']})"
                        + (f": crosses the IPAM pool {', '.join(over)}" if over else "") + (f": {', '.join(used[:5])} taken in Network" if used else ": no other pool, no address taken")})
    return out
