"""Scan a subnet: ping, then try the usual ports of each family.

Nothing is ever freed or overwritten: a silent address may sit behind a firewall. Ping uses the Linux "ping socket", which needs no special right when net.ipv4.ping_group_range allows it.
"""

import asyncio
import datetime as dt
import contextvars
import ipaddress
import logging
import socket
import struct
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select, update

from . import db, dnsq, envlines, tasks
from .core import get_setting, put_setting, record
from .tables import Subnet, Task, now

PORT_NAMES = {1521: "Oracle", 5432: "PostgreSQL", 1433: "SQL Server", 3306: "MySQL", 27017: "MongoDB", 6379: "Redis", 80: "HTTP", 443: "HTTPS", 8080: "HTTP",
              8443: "HTTPS", 53: "DNS", 88: "Kerberos", 389: "LDAP", 636: "LDAPS", 22: "SSH", 3389: "RDP", 5985: "WinRM", 5986: "WinRM", 9440: "Prism",
              8006: "Proxmox", 902: "ESXi", 445: "SMB", 2049: "NFS", 3260: "iSCSI"}
FAMILIES = [
    {"name": "Databases", "ports": [1521, 5432, 1433, 3306, 27017, 6379]},
    {"name": "Web apps", "ports": [80, 443, 8080, 8443]},
    {"name": "Directory", "ports": [53, 88, 389, 636]},
    {"name": "Remote access", "ports": [22, 3389, 5985, 5986]},
    {"name": "Virtualization", "ports": [9440, 8006, 902]},
    {"name": "Storage", "ports": [445, 2049, 3260]},
]
MAX_ADDRESSES = 1024  # a /22 at most
AT_ONCE = 200  # connection tries at the same time: gentle enough for firewalls and intrusion detection
LOCK = threading.Lock()
log = logging.getLogger("itfactory")


class NoPing(Exception):
    pass


def _checksum(b: bytes) -> int:
    if len(b) % 2:
        b += b"\0"
    s = sum(struct.unpack(f"!{len(b) // 2}H", b))
    s = (s >> 16) + (s & 0xFFFF)
    return ~(s + (s >> 16)) & 0xFFFF


def ping(ip: str, timeout: float = 1.0) -> bool:
    try:
        sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)
    except (PermissionError, OSError) as e:
        raise NoPing(str(e)) from None
    with sk:
        body = b"itfactory"
        packet = struct.pack("!BBHHH", 8, 0, 0, 0, 1) + body
        packet = struct.pack("!BBHHH", 8, 0, _checksum(packet), 0, 1) + body
        end = time.monotonic() + timeout
        try:
            sk.sendto(packet, (ip, 0))
            while (left := end - time.monotonic()) > 0:
                sk.settimeout(left)
                data, addr = sk.recvfrom(1024)
                if addr[0] == ip and data[:1] == b"\0":  # echo reply
                    return True
        except (socket.timeout, OSError):
            return False
    return False


async def _port(ip: str, port: int, gate: asyncio.Semaphore) -> bool:
    async with gate:
        try:
            _, w = await asyncio.wait_for(asyncio.open_connection(ip, port), 0.8)
            w.close()
            return True
        except (OSError, asyncio.TimeoutError):
            return False


# Pings and DNS lookups block, so each runs in a thread. They have pools of their own: Python's shared pool has
# only a few threads on a small server, and lookups queued behind 250 pings ran out of time before they started.
PINGS = ThreadPoolExecutor(64, thread_name_prefix="ping")
LOOKUPS = ThreadPoolExecutor(32, thread_name_prefix="dns")
NAME_TIMEOUT = 3.0  # seconds for one reverse lookup, counted from when it starts
_free = contextvars.ContextVar("free lookup threads")


async def _name(ip: str, servers: list[str] | None = None) -> str:
    """The reverse DNS name of an address, or "". It waits for a free thread first: the time limit counts the lookup only.

    2.3: a subnet in a DNS namespace asks that namespace's servers (Administration, DNS), not the server's own resolver.
    """
    free: asyncio.Semaphore = _free.get()
    if servers:
        async with free:
            try:
                return await asyncio.wait_for(dnsq.ptr(ip, servers, NAME_TIMEOUT / 2), NAME_TIMEOUT)
            except asyncio.TimeoutError:
                return ""
    await free.acquire()
    lookup = asyncio.get_running_loop().run_in_executor(LOOKUPS, socket.gethostbyaddr, ip)
    lookup.add_done_callback(lambda _: free.release())  # the thread is free again only when the lookup really ends
    try:
        return (await asyncio.wait_for(asyncio.shield(lookup), NAME_TIMEOUT))[0].lower()
    except (OSError, asyncio.TimeoutError):
        return ""


async def scan(hosts: list[str], do_ping: bool, ports: list[int], job: dict) -> tuple[list[dict], bool]:
    gate, threads, no_ping = asyncio.Semaphore(AT_ONCE), asyncio.Semaphore(64), False

    async def one(ip: str) -> dict | None:
        nonlocal no_ping
        alive = False
        if do_ping and not no_ping:
            async with threads:
                try:
                    alive = await asyncio.get_running_loop().run_in_executor(PINGS, ping, ip)
                except NoPing:
                    no_ping = True
        found = [p for p, ok in zip(ports, await asyncio.gather(*(_port(ip, p, gate) for p in ports)), strict=True) if ok]
        job["done"] += 1
        if not alive and not found:
            return None
        return {"ip": ip, "ping": alive, "ports": found, "name": ""}

    out = [r for r in await asyncio.gather(*(one(h) for h in hosts)) if r]
    # Then the names of what answered, once the pings are done.
    _free.set(asyncio.Semaphore(LOOKUPS._max_workers))
    dns = job.get("dns")  # 2.3a: the servers of the subnet's DNS namespace, if it has one
    for r, name in zip(out, await asyncio.gather(*(_name(r["ip"], dns) if dns else _name(r["ip"]) for r in out)), strict=True):
        r["name"] = name
    return out, no_ping


def hosts_of(cidr: str) -> list[str]:
    n = ipaddress.ip_network(cidr, strict=False)
    return [str(h) for h in n.hosts()]


def _run(subnet_id: str, hosts: list[str], do_ping: bool, ports: list[int], work: tasks.Work, who: str, name: str, ip: str, report: bool = False,
         rest: list[str] | None = None) -> int:
    """One scan, its progress written in its task. Gives how many addresses answered."""
    t0 = time.monotonic()
    with db.session() as s:
        from .routes.dns import for_subnet
        ns = for_subnet(s, subnet_id)
    job = {"done": 0, "dns": ns["servers"] if ns else []}

    async def follow() -> tuple[list[dict], bool]:
        async def ticker() -> None:
            while True:
                await asyncio.sleep(tasks.WRITE)
                await asyncio.to_thread(_progress, work, job, len(hosts), rest or [])
        tk = asyncio.create_task(ticker())
        try:
            return await scan(hosts, do_ping, sorted(set(ports)), job)
        finally:
            tk.cancel()

    results, no_ping = asyncio.run(follow())
    with db.session() as s:
        x = s.get(Subnet, subnet_id)
        if x is not None:
            before = {r["ip"] for r in ((x.scan or {}).get("results") or [])} if report and x.scan else None
            x.scan = {"at": now().isoformat(), "by": name, "secs": round(time.monotonic() - t0), "total": len(hosts), "ping": do_ping and not no_ping,
                      "noPing": do_ping and no_ping, "ports": sorted(set(ports)), "results": results}
            record(s, who, ip, "Subnet scanned", x.name, f"{len(results)} answered, {len(hosts) - len(results)} silent")
            if before is not None:  # What answers for the first time, or stops answering, since the last scan
                now_ = {r["ip"] for r in results}
                for a in sorted(now_ - before, key=ipaddress.ip_address):
                    record(s, who, ip, "Address answers", f"{a} in {x.name}", "for the first time since the last scan")
                for a in sorted(before - now_, key=ipaddress.ip_address):
                    record(s, who, ip, "Address silent", f"{a} in {x.name}", "it answered at the last scan")
            s.commit()
            try:  # 2.5c: the DNS servers and the domain controllers it found come in Environments
                envlines.from_scan(s, x, results, who, ip)
                s.commit()
            except Exception:  # noqa: BLE001  the scan itself is kept, whatever one answer does
                log.exception("Scan of %s: what it found was not added in Environments", x.name)
                s.rollback()
    return len(results)


def _progress(work: tasks.Work, job: dict, total: int, rest: list[str]) -> None:
    work.count(job["done"], total)
    tasks.beat_all(rest)


def queue(s, subnets: list[tuple[str, str]], do_ping: bool, ports: list[int], who: str, name: str, report: bool = False) -> list[tuple[str, list[str], str]]:
    """A task for each subnet to scan, in the session of the caller: (subnet id, addresses, task id). Subnets already being scanned are left out."""
    todo = []
    names = {x.id: x.name for x in s.scalars(select(Subnet).where(Subnet.id.in_([i for i, _ in subnets])))}
    for subnet_id, cidr in subnets:
        if tasks.live(s, "scan", subnet_id) or any(t[0] == subnet_id for t in todo):
            continue
        hosts = hosts_of(cidr)
        tid = tasks.begin(s, "scan", subnet_id, f"Scan of {names.get(subnet_id, cidr)} ({cidr})", who, name, total=len(hosts),
                          args={"ping": do_ping, "ports": sorted(set(ports)), "report": report}, state="queued")
        todo.append((subnet_id, hosts, tid))
    return todo


def launch(todo: list[tuple[str, list[str], str]], do_ping: bool, ports: list[int], who: str, name: str, ip: str, report: bool = False) -> int:
    """Run the queued scans one after another, in one background thread, so that a CSV import does not flood the network."""
    def run() -> None:
        ids = [t for _, _, t in todo]
        for k, (subnet_id, hosts, tid) in enumerate(todo):
            work = tasks.Work(tid)
            work.start()
            if work.stop or work.lost:  # Stop asked while it waited its turn
                work.end("stopped", "Stopped before it started")
                continue
            try:
                found = _run(subnet_id, hosts, do_ping, ports, work, who, name, ip, report, ids[k + 1:])
            except Exception as e:  # noqa: BLE001  never leave a scan "running": say it failed, and why
                work.end("failed", f"Stopped: {type(e).__name__}.")
                continue
            work.end("done", f"{found} answered, {len(hosts) - found} silent", done=len(hosts), args={"ping": do_ping, "ports": ports, "report": report,
                                                                                                    "found": found})
            if work.stop and k + 1 < len(todo):  # Stop after this step: the scans still waiting are not run
                with db.session() as s:
                    s.execute(update(Task).where(Task.id.in_(ids[k + 1:]), Task.state == "queued").values(state="stopped", ended=now(),
                                                                                                         detail="Stopped before it started"))
                    s.commit()
                return

    if todo:
        threading.Thread(target=run, name=f"scan-{todo[0][0]}", daemon=True).start()
    return len(todo)


def start(subnet_id: str, cidr: str, do_ping: bool, ports: list[int], who: str, name: str, ip: str) -> bool:
    """Run in the background. False when a scan of this subnet is already running."""
    return start_many([(subnet_id, cidr)], do_ping, ports, who, name, ip) == 1


def start_many(subnets: list[tuple[str, str]], do_ping: bool, ports: list[int], who: str, name: str, ip: str, report: bool = False) -> int:
    """Scan several subnets one after another. Subnets already being scanned are left out. Gives the number of scans queued."""
    with LOCK, db.session() as s:
        todo = queue(s, subnets, do_ping, ports, who, name, report)
        s.commit()
    return launch(todo, do_ping, ports, who, name, ip, report)


def progress(s, subnet_id: str) -> dict:
    """The last scan of a subnet: running, addresses done, total, found."""
    x = tasks.last(s, "scan", subnet_id)
    if x is None:
        return {"running": False, "done": 0, "total": 0, "found": 0}
    return {"running": x.state in tasks.LIVE, "done": x.done, "total": x.total, "found": int((x.args or {}).get("found", 0)), "task": x.id, "state": x.state}


def _taken_over(row: dict) -> None:
    """A scan left by a server that stopped: scan it again here. A scan only reads."""
    with db.session() as s:
        x = s.get(Subnet, row["ref"])
        if x is None or x.hi - x.lo + 1 > MAX_ADDRESSES:
            return
        a = row["args"] or {}
        todo = queue(s, [(x.id, x.cidr)], bool(a.get("ping", True)), list(a.get("ports", [])), row["by"] or SYSTEM, row["by_name"] or SYSTEM, bool(a.get("report")))
        for _, _, tid in todo:
            s.execute(update(Task).where(Task.id == tid).values(title=(row["title"] + f" (taken over from {row['server']})")[:200]))
        s.commit()
    launch(todo, bool(a.get("ping", True)), list(a.get("ports", [])), row["by"] or SYSTEM, row["by_name"] or SYSTEM, "", bool(a.get("report")))


tasks.HANDLERS["scan"] = _taken_over


# ---------- scans by themselves, every few hours

AUTO = {"on": False, "every": 6, "at": "02", "which": "all", "ids": [], "report": True, "since": "", "last": ""}
SYSTEM = "Automatic scan"


def slot(every: int, at: str, t: dt.datetime) -> dt.datetime:
    """The last time a scan was due at or before t: every few hours from the hour "at", on the server's clock."""
    local = t.astimezone()
    start = local.replace(hour=int(at), minute=0, second=0, microsecond=0)
    while start > local:
        start -= dt.timedelta(days=1)
    k = int((local - start).total_seconds() // (every * 3600))
    return start + dt.timedelta(hours=every * k)


def next_slot(cfg: dict, t: dt.datetime) -> dt.datetime:
    return slot(cfg["every"], cfg["at"], t) + dt.timedelta(hours=cfg["every"])


def due(s, t: dt.datetime | None = None) -> list[tuple[str, str]]:
    """The subnets to scan now, and the setting marked as run, in one transaction: two copies of IT Factory never both start it."""
    from .tables import Setting
    t = t or now()
    row = s.scalars(select(Setting).where(Setting.key == "autoscan").with_for_update()).first()
    cfg = {**AUTO, **(row.value if row else {})}
    if not cfg["on"]:
        return []
    last_slot = slot(cfg["every"], cfg["at"], t)
    done_ = max([dt.datetime.fromisoformat(v) for v in (cfg["last"], cfg["since"]) if v] or [dt.datetime.min.replace(tzinfo=dt.timezone.utc)])
    if last_slot <= done_:
        return []
    put_setting(s, "autoscan", {**cfg, "last": t.isoformat()})
    subs = [x for x in s.scalars(select(Subnet).order_by(Subnet.lo)) if x.hi - x.lo + 1 <= MAX_ADDRESSES and (cfg["which"] == "all" or x.id in cfg["ids"])]
    return [(x.id, x.cidr) for x in subs]


def tick(t: dt.datetime | None = None) -> int:
    """Called every minute: starts the automatic scan when it is due. Gives the number of subnets queued.

    The slot, its scans and its Prism readings are saved in one transaction: if this server stops in the middle,
    another one finds the tasks lost and takes them over.
    """
    from . import prism, vcenter
    from .routes.network import families
    t = t or now()
    with LOCK, db.session() as s:
        from . import red
        if red.closed_all(s):  # 2.6d: no scan and no reading while the red team has closed IT Factory
            return 0
        subs = due(s, t)
        ports = [p for f in families(s) for p in f["ports"]]
        cfg = {**AUTO, **get_setting(s, "autoscan")}
        todo = queue(s, subs, True, ports, SYSTEM, SYSTEM, cfg["report"]) if subs else []
        reads = prism.queue(s) if cfg["last"] == t.isoformat() else []  # this slot started now: read every Prism that asks for it, too
        vreads = vcenter.queue(s) if cfg["last"] == t.isoformat() else []  # 2.4a: and every vCenter
        from . import ndb, nsx
        ndbs = ndb.wanted(s) if cfg["last"] == t.isoformat() else []  # 2.3c: and every NDB server
        nsxs = nsx.wanted(s) if cfg["last"] == t.isoformat() else []  # 2.5e: and every NSX Manager
        s.commit()
    prism.launch(reads)
    vcenter.launch(vreads)
    ndb.launch(ndbs)
    ndb.launch(nsxs, "nsx", "NSX", nsx.run_one)
    if cfg["last"] == t.isoformat():  # 2.4c: and every Kubernetes cluster of Security, one after the other, away from the slot's thread
        threading.Thread(target=_k8s_quiet, args=(t,), name="k8s-reading", daemon=True).start()
    return launch(todo, True, ports, SYSTEM, SYSTEM, "", cfg["report"])


def _k8s_quiet(t: dt.datetime) -> None:
    """2.4c: every Kubernetes cluster of Security, at the scan slot."""
    from . import k8s
    try:
        with db.session() as s:
            k8s.read_due(s, t)
            s.commit()
    except Exception:  # noqa: BLE001  a reading that fails is said on its source; the next slot tries again
        import logging
        logging.getLogger("itfactory").exception("Kubernetes reading")


def scheduler() -> None:
    """The background loop of the server: one tick a minute. Not started by the tests."""
    from . import replication

    def loop() -> None:
        try:  # 2.5c: the DNS servers and the directories saved before it, once
            envlines.catch_up()
        except Exception:  # noqa: BLE001  the next start tries again
            log.exception("DNS servers and directories: not added in Environments")
        while True:
            # jobs left by a server that stopped; scans and Prism readings; this copy is alive, S3 export; requests for this server's updater; PostgreSQL;
            # 2.6e: the backups kept after a database is deleted; 2.6g: the disk of the Software library; 2.6j: the DevOps tools;
            # 2.6k: the DNS records of Active Directory, every night; 2.7a: the state of the Kubernetes nodes, every minute; 2.7c: live monitoring
            from . import pgcare
            from .routes.addons import sync_keep
            from . import adrecords, devops, library, live, ndbmake, nkp, nkpbox, nkpfirst, nkpmake, registry
            for job in (tasks.sweep, tick, replication.tick, sync_keep, pgcare.tick, ndbmake.tick, library.tick, devops.tick, adrecords.tick, nkp.tick, registry.tick, nkpmake.tick,
                        nkpfirst.tick, live.tick, nkpbox.tick):
                try:
                    job()
                except Exception:  # noqa: BLE001, S110  a database that is moving or down: try again in a minute
                    pass
            time.sleep(60)
    threading.Thread(target=loop, name="autoscan", daemon=True).start()
