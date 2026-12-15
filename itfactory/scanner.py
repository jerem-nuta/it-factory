"""Scan a subnet: ping, then try the usual ports of each family.

Nothing is ever freed or overwritten: a silent address may sit behind a firewall. Ping uses the Linux "ping socket", which needs no special right when net.ipv4.ping_group_range allows it.
"""

import asyncio
import datetime as dt
import contextvars
import ipaddress
import socket
import struct
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select

from . import db
from .core import get_setting, put_setting, record
from .tables import Subnet, now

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
JOBS: dict[str, dict] = {}  # subnet id: progress of the scan running in this process
LOCK = threading.Lock()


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


async def _name(ip: str) -> str:
    """The reverse DNS name of an address, or "". It waits for a free thread first: the time limit counts the lookup only."""
    free: asyncio.Semaphore = _free.get()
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
    for r, name in zip(out, await asyncio.gather(*(_name(r["ip"]) for r in out)), strict=True):
        r["name"] = name
    return out, no_ping


def hosts_of(cidr: str) -> list[str]:
    n = ipaddress.ip_network(cidr, strict=False)
    return [str(h) for h in n.hosts()]


def _run(subnet_id: str, hosts: list[str], do_ping: bool, ports: list[int], job: dict, who: str, name: str, ip: str, report: bool = False) -> None:
    t0 = time.monotonic()
    try:
        results, no_ping = asyncio.run(scan(hosts, do_ping, sorted(set(ports)), job))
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
        job["found"] = len(results)
    finally:
        job["running"] = False


def start(subnet_id: str, cidr: str, do_ping: bool, ports: list[int], who: str, name: str, ip: str) -> bool:
    """Run in the background. False when a scan of this subnet is already running."""
    return start_many([(subnet_id, cidr)], do_ping, ports, who, name, ip) == 1


def start_many(subnets: list[tuple[str, str]], do_ping: bool, ports: list[int], who: str, name: str, ip: str, report: bool = False) -> int:
    """Scan several subnets one after another, in one background thread, so that a CSV import does not flood the network.

    Subnets already being scanned are left out. Gives the number of scans queued.
    """
    todo = []
    with LOCK:
        for subnet_id, cidr in subnets:
            if JOBS.get(subnet_id, {}).get("running"):
                continue
            hosts = hosts_of(cidr)
            job = JOBS[subnet_id] = {"running": True, "done": 0, "total": len(hosts), "found": 0}
            todo.append((subnet_id, hosts, job))

    def run() -> None:
        for subnet_id, hosts, job in todo:
            _run(subnet_id, hosts, do_ping, ports, job, who, name, ip, report)

    if todo:
        threading.Thread(target=run, name=f"scan-{todo[0][0]}", daemon=True).start()
    return len(todo)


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
    """Called every minute: starts the automatic scan when it is due. Gives the number of subnets queued."""
    from . import prism
    from .routes.network import families
    t = t or now()
    with db.session() as s:
        todo = due(s, t)
        fams = families(s)
        cfg = {**AUTO, **get_setting(s, "autoscan")}
        reads = cfg["last"] == t.isoformat() and prism.wanted(s)
        s.commit()
    if reads:  # this slot started now: read the versions of every Prism that asks for it, too
        prism.in_background()
    if not todo:
        return 0
    return start_many(todo, True, [p for f in fams for p in f["ports"]], SYSTEM, SYSTEM, "", cfg["report"])


def scheduler() -> None:
    """The background loop of the server: one tick a minute. Not started by the tests."""
    from . import replication

    def loop() -> None:
        while True:
            for job in (tick, replication.tick):  # scans and Prism readings; this copy is alive, S3 export
                try:
                    job()
                except Exception:  # noqa: BLE001, S110  a database that is moving or down: try again in a minute
                    pass
            time.sleep(60)
    threading.Thread(target=loop, name="autoscan", daemon=True).start()
