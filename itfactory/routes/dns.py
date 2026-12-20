"""2.3: Administration, DNS. Namespaces: a domain and its DNS servers, and the subnets that use them.

A subnet in a namespace is scanned with that namespace's servers for its reverse names, and Create in Prism gives
its servers and domain to the AHV IPAM of the new subnet. A subnet in no namespace keeps the server's own resolver.
Only servers inside the lab: a public resolver is refused, so that no name of the lab is asked outside.
"""

import asyncio
import ipaddress
import re

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..answer import APIRouter
from .. import dnsq, envlines, net, tasks
from ..core import Ctx, Stop, admin, client_ip, get_setting, put_setting
from ..tables import Subnet, new_id

router = APIRouter()
KEY = "dns"
MAX_NS, MAX_SERVERS = 40, 4
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._()-]{0,39}$")


def namespaces(s) -> list[dict]:
    """The namespaces, as saved."""
    return list(get_setting(s, KEY, {"namespaces": []}).get("namespaces", []))


def for_subnet(s, subnet_id: str) -> dict | None:
    """The namespace a subnet uses, or None."""
    return next((n for n in namespaces(s) if subnet_id in n.get("subnets", [])), None)


def lab_only(ip: str) -> str:
    """Why a DNS server is refused, or ""."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return f"{ip} is not an address."
    if a.is_loopback or a.is_unspecified or a.is_multicast or a.is_link_local:
        return f"{ip} cannot be a DNS server of the lab."
    if not a.is_private:
        return f"{ip} is outside the lab: give the DNS servers of the lab, never a public resolver."
    return ""


class NamespaceIn(BaseModel):
    """One namespace in PUT /api/dns."""
    id: str = Field("", max_length=16)
    name: str = Field(max_length=40)
    domain: str = Field(max_length=200)
    servers: list[str] = Field(default_factory=list, max_length=MAX_SERVERS)
    subnets: list[str] = Field(default_factory=list, max_length=2000)


class DnsIn(BaseModel):
    """What the browser sends to PUT /api/dns."""
    namespaces: list[NamespaceIn] = Field(default_factory=list, max_length=MAX_NS)


class TestIn(BaseModel):
    """What the browser sends to POST /api/dns/test."""
    domain: str = Field(max_length=200)
    servers: list[str] = Field(max_length=MAX_SERVERS)


def _subnets(s) -> list[dict]:
    return [{"id": x.id, "name": x.name, "cidr": x.cidr} for x in s.scalars(select(Subnet).order_by(Subnet.lo))]


@router.get("/api/dns")
def show(c: Ctx = Depends(admin)):
    """The namespaces and the subnets to choose from: GET /api/dns. Admins only."""
    return {"namespaces": namespaces(c.s), "subnets": _subnets(c.s), "server": tasks.me()}


@router.put("/api/dns")
def save(body: DnsIn, c: Ctx = Depends(admin)):
    """Save every namespace: PUT /api/dns. Admins only. Activity: "DNS namespaces changed".

    2.5c: a new DNS server comes in Environments too (envlines.py). Activity: "Server added".
    """
    known = {x["id"]: x for x in _subnets(c.s)}
    out, names, taken = [], set(), {}
    for n in body.namespaces:
        name, domain = n.name.strip(), n.domain.strip().lower().rstrip(".")
        if not NAME.match(name):
            raise Stop(400, "Give each namespace a name: letters, digits, spaces, dots, dashes; 40 at most.")
        if name.lower() in names:
            raise Stop(400, f"Two namespaces are called {name}.")
        names.add(name.lower())
        if not net.is_fqdn(domain):
            raise Stop(400, f"{name}: give its domain, such as emeagso2026.local.")
        servers = list(dict.fromkeys(x.strip() for x in n.servers if x.strip()))
        if not servers:
            raise Stop(400, f"{name}: give at least one DNS server.")
        for ip in servers:
            why = lab_only(ip)
            if why:
                raise Stop(400, f"{name}: {why}")
        for sid in n.subnets:
            if sid not in known:
                raise Stop(400, f"{name}: a subnet chosen no longer exists. Read the page again.")
            if sid in taken:
                raise Stop(400, f"{known[sid]['name']} is in {taken[sid]} and in {name}: a subnet uses one namespace.")
            taken[sid] = name
        out.append({"id": n.id if re.fullmatch(r"[a-z0-9]{16}", n.id or "") else new_id(), "name": name, "domain": domain, "servers": servers,
                    "subnets": [sid for sid in known if sid in set(n.subnets)]})
    old = {n["id"]: n for n in namespaces(c.s)}
    put_setting(c.s, KEY, {"namespaces": out})
    said = [f"{n['name']} ({n['domain']}: {', '.join(n['servers'])}; {len(n['subnets'])} subnets)" for n in out]
    gone = [o["name"] for i, o in old.items() if i not in {n["id"] for n in out}]
    c.audit("DNS namespaces changed", "DNS", ("; ".join(said) + (f"; removed: {', '.join(gone)}" if gone else "")).strip("; ") or "none")
    c.s.commit()
    added = envlines.from_dns(c.s, out, c.me, client_ip(c.request))
    c.s.commit()
    return show(c) | {"added": added}


@router.post("/api/dns/test")
def test(body: TestIn, c: Ctx = Depends(admin)):
    """Test it: ask each DNS server for the domain, from this IT Factory server: POST /api/dns/test. Admins only."""
    domain = body.domain.strip().lower().rstrip(".")
    if not net.is_fqdn(domain):
        raise Stop(400, "Give the domain, such as emeagso2026.local.")
    servers = list(dict.fromkeys(x.strip() for x in body.servers if x.strip()))
    if not servers:
        raise Stop(400, "Give at least one DNS server.")
    for ip in servers:
        why = lab_only(ip)
        if why:
            raise Stop(400, why)
    return {"server": tasks.me(), "results": asyncio.run(dnsq.test(domain, servers))}
