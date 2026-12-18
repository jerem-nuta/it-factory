"""2.5c: the DNS servers and the domain controllers come in Environments by themselves.

Jerem, 18 December 17:23: "if we add the dns or active directory, add automaticaly it in environment", then "this can be know during a scan".

    Administration, DNS, at Save         the servers of each namespace: category DNS
    Administration, Directories, Save    the servers of an Active Directory or an LDAP: category Directory
    a scan of a subnet                   an address that answers on 53: DNS; on 88 with 389 or 636, a domain controller: Directory

A line has its name, its address, its category, and the environment of its subnet (else of its component, else the first one). A server that
is both has one line with both categories; a line that is there already gets the category. The name is the one Components or Network has,
else its reverse name, else dns-10-0-0-53 until a name is known. Each is offered once (setting "envlines"): a line an admin deletes, or a category taken off it,
does not come back. What was saved before 2.5c is looked at once, when the server starts.
"""

import asyncio
import logging
import re
import socket
from concurrent.futures import ThreadPoolExecutor, wait

from sqlalchemy import select

from . import config, dnsq, net, tags
from .core import get_setting, put_setting, record
from .tables import Directory, Element, IpAddress, Server, Subnet, new_id

log = logging.getLogger("itfactory")
KEY, DNS, DIRECTORY, SYSTEM = "envlines", "DNS", "Directory", "IT Factory"
WAIT = 3.0  # seconds in all for the names or the addresses that only the network knows
LOOKUPS = ThreadPoolExecutor(8, thread_name_prefix="envlines")
MADE = re.compile(r"(dns|dc)(-\d+){4}")  # a name made here, until a real one is known


def addresses(names: list[str]) -> dict[str, str]:
    """The first IPv4 address of each name, asked to the resolver of this server. Names that do not answer in time are left out."""
    jobs = {LOOKUPS.submit(socket.getaddrinfo, n, None, socket.AF_INET, socket.SOCK_STREAM): n for n in names}
    done, _ = wait(jobs, timeout=WAIT) if jobs else (set(), set())
    return {jobs[j]: j.result()[0][4][0] for j in done if not j.exception() and j.result()}


def names(ips: list[str], servers: list[str]) -> dict[str, str]:
    """The reverse name of each address, asked to these DNS servers."""
    async def every() -> list[str]:
        return await asyncio.gather(*(dnsq.ptr(ip, servers, WAIT / 2) for ip in ips))
    try:
        found = asyncio.run(asyncio.wait_for(every(), WAIT)) if ips and servers else []
    except (TimeoutError, OSError):
        found = []
    return {ip: n for ip, n in zip(ips, found, strict=False) if n}


def offered(s) -> dict[str, list[str]]:
    """Each address offered once, with the categories it came with."""
    return dict(get_setting(s, KEY, {}).get("seen") or {})


def add(s, who: str, found: list[dict], why: str, ip: str = "") -> list[str]:
    """Put these servers in Environments: [{"ip", "name", "cat"}], each one offered once. Gives them in words, for the page and the scan."""
    seen, said = offered(s), []
    todo = [x for x in found if net.is_ip(x["ip"]) and x["cat"] not in seen.get(x["ip"], [])]
    if not todo:
        return []
    els = list(s.scalars(select(Element)))
    subnets = list(s.scalars(select(Subnet)))
    rows = list(s.scalars(select(Server)))
    called = tags.called(s)
    for x in todo:
        a, cat = x["ip"], called.get(x["cat"], x["cat"])
        e = next((y for y in els if a in (y.ips or [])), None)
        sub = next((y for y in subnets if net.is_v4(a) and y.lo <= net.num(a) <= y.hi), None)
        rec = s.get(IpAddress, (sub.id, a)) if sub else None
        known = [x["name"], *((e.fqdns or []) if e else []), e.name if e else "", *((rec.fqdn, rec.host) if rec else ())]
        none = f"{'dc' if x['cat'] == DIRECTORY else 'dns'}-{a.replace('.', '-').replace(':', '-')}"
        name = next((n.strip().lower().rstrip(".") for n in known if n and net.is_name(n.strip().rstrip("."))), none)
        row = next((r for r in rows if a in [p.strip() for p in (r.ip or "").split(",")]), None) or next((r for r in rows if r.f.lower() == name), None)
        seen[a] = [*seen.get(a, []), x["cat"]]
        if row is not None and MADE.fullmatch(row.f) and name != none and not any(r.f.lower() == name for r in rows):
            record(s, who, ip, "Server changed", name, f"{row.ip}, {row.env}; it was {row.f}, its name is known now ({why})")
            row.f = name
        if row is not None:
            if cat and cat not in (row.cats or []):
                row.cats = [*(row.cats or []), cat]
                record(s, who, ip, "Server changed", row.f, f"{row.ip}, {row.env}; categories added: {cat} ({why})")
                said.append(f"{row.f}: category {cat}")
            continue
        env = next((v for v in [*(sub.envs if sub else []), e.env if e else ""] if v in config.ENVIRONMENTS), config.ENVIRONMENTS[0])
        row = Server(id=new_id(), f=name[:253], ip=a, env=env, cats=[cat] if cat else [])
        s.add(row)
        rows.append(row)
        record(s, who, ip, "Server added", row.f, f"{a}, {env}" + (f", category {cat}" if cat else "") + f": {why}")
        said.append(f"{row.f}, {a}, in {env}")
    if said:
        tags.listed(s, [c for c in dict.fromkeys(called.get(x["cat"], x["cat"]) for x in todo) if c])
    put_setting(s, KEY, {"seen": seen})
    s.flush()
    return said


def from_dns(s, namespaces: list[dict], who: str, ip: str = "") -> list[str]:
    """The DNS servers of the namespaces of Administration, DNS."""
    seen, said = offered(s), []
    for n in namespaces:
        new = [a for a in n["servers"] if DNS not in seen.get(a, [])]
        found = names(new, n["servers"])
        said += add(s, who, [{"ip": a, "name": found.get(a, ""), "cat": DNS} for a in new], f"the DNS server of {n['domain']}, in Administration, DNS", ip)
    return said


def from_directory(s, d: Directory, who: str, ip: str = "") -> list[str]:
    """The servers of an Active Directory or an LDAP."""
    given = [x.rpartition(":")[0] if x.count(":") == 1 else x for x in (d.config or {}).get("servers") or []]
    at = addresses([x for x in given if not net.is_ip(x)])
    seen = offered(s)
    back = names([x for x in given if net.is_ip(x) and DIRECTORY not in seen.get(x, [])], next((n["servers"] for n in get_setting(s, "dns", {}).get("namespaces") or []), []))
    found = [{"ip": x, "name": back.get(x, ""), "cat": DIRECTORY} if net.is_ip(x) else {"ip": at.get(x, ""), "name": x, "cat": DIRECTORY} for x in given]
    return add(s, who, [x for x in found if x["ip"]], f"a server of the directory {d.name}", ip)


def from_scan(s, x: Subnet, results: list[dict], who: str, ip: str = "") -> list[str]:
    """What answered in a scan as a DNS server or a domain controller does."""
    found = []
    for r in results:
        ports = set(r.get("ports") or [])
        if 53 in ports:
            found.append({"ip": r["ip"], "name": r.get("name", ""), "cat": DNS})
        if 88 in ports and ports & {389, 636}:
            found.append({"ip": r["ip"], "name": r.get("name", ""), "cat": DIRECTORY})
    return add(s, who, found, f"it answered the scan of {x.name}", ip)


def catch_up() -> list[str]:
    """What was saved before 2.5c, once, when the server starts (in the thread of the automatic scans: the network may be slow)."""
    from . import db

    with db.session() as s:
        said = from_dns(s, get_setting(s, "dns", {}).get("namespaces") or [], SYSTEM)
        for d in s.scalars(select(Directory).where(Directory.type.in_(("Active Directory", "LDAP")))):
            said += from_directory(s, d, SYSTEM)
        s.commit()
    return said
