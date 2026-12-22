"""2.6k: the DNS records that an Active Directory keeps, read and changed over LDAPS.

Jerem, 22 December 2026, 21:52: "possible to update / remove hostname and ips on active directory or scan add to fill our network reference".

A zone of an Active Directory is a folder of the directory (dnsZone), a host name is an object in it (dnsNode), and its records are the values of
dnsRecord: a small binary form that Microsoft publishes (MS-DNSP, 2.3.2.2). So LDAPS is enough: nothing to install on a domain controller, no
PowerShell from afar, no new package.

Reading: the account that reads the directory already. Zones, host names, reverse records, the subnets of AD Sites and Services, the computers.
Writing: another account, with rights on the zones only, never a Domain Admin (dsacls() gives the commands for a domain controller).

A change gives each value it takes away, as it was read: when somebody changed the record meanwhile, the directory refuses, and nothing is lost.
What each record was is kept with the change, for Undo. The last record of a name leaves a tombstone, as the DNS console of Windows does.

Never touched: domain controllers, names that start with _, the top of a zone (@), wildcards, and every record that is not A or PTR.
"""

import contextlib
import datetime as dt
import ipaddress
import re
import socket
import struct
import time

from ldap3 import BASE, LEVEL, MODIFY_ADD, MODIFY_DELETE, MODIFY_REPLACE, SUBTREE
from ldap3.core.exceptions import LDAPException, LDAPNoSuchObjectResult
from ldap3.utils.conv import escape_filter_chars

from . import net
from .directory import Directory, DirectoryProblem, _search

A, NS, CNAME, SOA, PTR, AAAA, TOMB = 1, 2, 5, 6, 12, 28, 0
TTL = 3600
LABELS = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))*$")
SKIP = re.compile(r"^(rootdnsservers|\.\.trustanchors|_msdcs\..*|\.\.cache)$", re.I)
EPOCH = dt.datetime(1601, 1, 1, tzinfo=dt.timezone.utc)
MOST = 60_000  # host names of one directory


class Refused(Exception):
    """What cannot be done, in words for the page."""


# ---------- one record


def name_bytes(name: str) -> bytes:
    """A name as dnsRecord keeps it: its length, how many labels, the labels, a zero."""
    parts = [p.encode("idna") if not p.isascii() else p.encode() for p in name.rstrip(".").split(".")]
    raw = b"".join(bytes([len(p)]) + p for p in parts) + b"\0"
    return bytes([len(raw), len(parts)]) + raw


def name_text(b: bytes) -> str:
    """The name in a record: small letters, no dot at the end."""
    out, i = [], 2
    for _ in range(b[1]):
        n = b[i]
        out.append(b[i + 1 : i + 1 + n].decode("ascii", "replace"))
        i += n + 1
    return ".".join(out).lower()


def record(kind: int, data: bytes, serial: int, ttl: int = TTL) -> bytes:
    """One value of dnsRecord, static (no date): a record made by hand never ages."""
    return struct.pack("<HHBBHI", len(data), kind, 5, 0xF0, 0, serial & 0xFFFFFFFF) + struct.pack(">I", ttl) + struct.pack("<II", 0, 0) + data


def a_record(ip: str, serial: int, ttl: int = TTL) -> bytes:
    """An address."""
    return record(A, socket.inet_aton(ip), serial, ttl)


def ptr_record(fqdn: str, serial: int, ttl: int = TTL) -> bytes:
    """A reverse record: the name of an address."""
    return record(PTR, name_bytes(fqdn), serial, ttl)


def tombstone(serial: int) -> bytes:
    """What is left of a name without a record: the DNS servers see it, forget the name, and clear it some days later."""
    return record(TOMB, struct.pack("<Q", int((time.time() + 11644473600) * 10**7)), serial, 0)


def read(b: bytes) -> dict:
    """A value of dnsRecord: {"k": kind, "v": address or name, "ttl", "serial", "at": when its computer wrote it, "" when static}."""
    if len(b) < 24:
        return {"k": -1, "v": "", "ttl": 0, "serial": 0, "at": ""}
    size, kind = struct.unpack("<HH", b[:4])
    serial, ttl, hours, x = struct.unpack("<I", b[8:12])[0], struct.unpack(">I", b[12:16])[0], struct.unpack("<I", b[20:24])[0], b[24 : 24 + size]
    v = ""
    with contextlib.suppress(Exception):  # an odd record is kept as it is, and not shown
        v = socket.inet_ntoa(x) if kind == A else str(ipaddress.IPv6Address(x)) if kind == AAAA else name_text(x) if kind in (NS, CNAME, PTR) else ""
        if kind == SOA:
            serial = struct.unpack(">I", x[:4])[0]
    return {"k": kind, "v": v, "ttl": ttl, "serial": serial, "at": (EPOCH + dt.timedelta(hours=hours)).isoformat() if hours else ""}


# ---------- the zones


def places(d: Directory) -> list[str]:
    """Where an Active Directory keeps its zones: the domain, the forest, and the old place of Windows 2000."""
    forest = d.config.get("forest") or d.base
    return [f"CN=MicrosoftDNS,DC=DomainDnsZones,{d.base}", f"CN=MicrosoftDNS,DC=ForestDnsZones,{forest}", f"CN=MicrosoftDNS,CN=System,{d.base}"]


def _raw(r: dict, name: str) -> list[bytes]:
    v = (r.get("raw_attributes") or {}).get(name) or []
    return [bytes(x) for x in v]


def _text(r: dict, name: str) -> str:
    v = _raw(r, name)
    return v[0].decode("utf-8", "replace") if v else ""


def zones(conn, d: Directory) -> list[dict]:
    """The zones, forward and reverse: [{"n": name, "dn", "rev"}]. A place that does not exist is passed over."""
    out, seen, err = [], set(), None
    for base in places(d):
        try:
            rows = _search(conn, base, "(objectClass=dnsZone)", ["name"], scope=LEVEL)
        except DirectoryProblem as e:
            err = e
            continue
        for r in rows:
            n = _text(r, "name").lower()
            if n and not SKIP.match(n) and n not in seen:
                seen.add(n)
                out.append({"n": n, "dn": r["dn"], "rev": n.endswith(".in-addr.arpa")})
    if not out and err is not None:
        raise Refused(f"{d.name} shows no DNS zone to this account ({str(err)[:160]}). Is its DNS on the domain controllers, and kept in the directory?")
    return sorted(out, key=lambda z: (z["rev"], z["n"]))


def _dead(r: dict) -> bool:
    return _text(r, "dNSTombstoned").upper() == "TRUE"


def ip_of(zone: str, node: str) -> str:
    """The address of a reverse record: 21 in 2.0.192.in-addr.arpa is 192.0.2.21; "" when it is not a whole address."""
    parts = [*([] if node == "@" else node.split(".")), *zone.removesuffix(".in-addr.arpa").split(".")]
    ip = ".".join(reversed(parts))
    return ip if net.is_v4(ip) else ""


def controllers(conn, d: Directory) -> set[str]:
    """The names of the domain controllers, read-only ones too."""
    q = "(&(objectCategory=computer)(|(userAccountControl:1.2.840.113556.1.4.803:=8192)(userAccountControl:1.2.840.113556.1.4.803:=67108864)))"
    out = {h.partition(":")[0].lower() for h in d.config.get("servers") or []}
    with contextlib.suppress(DirectoryProblem):
        out |= {_text(r, "dNSHostName").lower() for r in _search(conn, d.base, q, ["dNSHostName"])}
    return {x for x in out if x and not net.is_ip(x)}


def _when(ticks: str) -> str:
    """A date of Active Directory (100 ns since 1601)."""
    with contextlib.suppress(ValueError, OverflowError):
        if int(ticks) > 0:
            return (EPOCH + dt.timedelta(microseconds=int(ticks) // 10)).date().isoformat()
    return ""


def reading(conn, d: Directory) -> dict:
    """Everything the pages need, with one connection: zones, host names, reverse records, subnets of AD Sites and Services, computers."""
    zs, hosts, back, more = zones(conn, d), [], {}, {}
    dcs = controllers(conn, d)
    for i, z in enumerate(zs):
        n = 0
        for r in _search(conn, z["dn"], "(objectClass=dnsNode)", ["name", "dnsRecord", "dNSTombstoned"], scope=LEVEL, limit=MOST):
            node = _text(r, "name").lower()
            if _dead(r) or not node:
                continue
            recs = [read(b) for b in _raw(r, "dnsRecord")]
            if z["rev"]:
                ip = ip_of(z["n"], node)
                names = [x["v"] for x in recs if x["k"] == PTR and x["v"]]
                if ip and names:
                    back[ip] = sorted(set(back.get(ip, []) + names))
                    n += 1
                continue
            fqdn = z["n"] if node == "@" else f"{node}.{z['n']}"
            if node == "@":
                dcs |= {x["v"] for x in recs if x["k"] == NS}
            for x in recs:
                if x["k"] == A and node != "@" and not node.startswith("_"):
                    hosts.append([node, i, x["v"], x["at"][:10]])
                    n += 1
                elif x["k"] in (AAAA, CNAME) and node != "@" and x["v"]:
                    more.setdefault(fqdn, []).append(("IPv6 " if x["k"] == AAAA else "alias of ") + x["v"])
        z["c"] = n
    subnets, conf = [], "CN=Configuration," + (d.config.get("forest") or d.base)
    with contextlib.suppress(DirectoryProblem):
        for r in _search(conn, f"CN=Subnets,CN=Sites,{conf}", "(objectClass=subnet)", ["name", "siteObject", "description"]):
            site = re.match(r"CN=([^,]+)", _text(r, "siteObject"))
            subnets.append({"cidr": _text(r, "name"), "site": site[1] if site else "", "about": _text(r, "description")[:80]})
    computers = {}
    with contextlib.suppress(DirectoryProblem):
        for r in _search(conn, d.base, "(objectCategory=computer)", ["dNSHostName", "operatingSystem", "lastLogonTimestamp", "userAccountControl"], limit=MOST):
            fqdn = _text(r, "dNSHostName").lower()
            if fqdn:
                off = bool(int(_text(r, "userAccountControl") or 0) & 2)
                computers[fqdn] = {"last": _when(_text(r, "lastLogonTimestamp")), "os": _text(r, "operatingSystem")[:60], "off": off}
    return {"zones": zs, "hosts": sorted(hosts), "back": back, "more": more, "subnets": subnets, "computers": computers, "dcs": sorted(dcs)}


# ---------- a change


def forward(zs: list[dict], fqdn: str) -> tuple[dict, str]:
    """The zone that holds a full name, and its name in it."""
    hit = [z for z in zs if not z["rev"] and fqdn.endswith("." + z["n"])]
    if not hit:
        raise Refused(f"No zone of this Active Directory holds {fqdn}.")
    z = max(hit, key=lambda z: len(z["n"]))
    return z, fqdn.removesuffix("." + z["n"])


def backward(zs: list[dict], ip: str) -> tuple[dict | None, str]:
    """The reverse zone of an address and its name in it; (None, "") when there is no such zone."""
    p = ip.split(".")
    for n in (3, 2, 1):
        z = next((z for z in zs if z["n"] == ".".join(reversed(p[:n])) + ".in-addr.arpa"), None)
        if z is not None:
            return z, ".".join(reversed(p[n:]))
    return None, ""


def guard(fqdn: str, node: str, dcs) -> None:
    """Names that are never made, changed or removed here."""
    if node in ("", "@") or "*" in node or any(p.startswith("_") for p in node.split(".")):
        raise Refused(f"{fqdn} belongs to Active Directory or to the zone itself: it is never changed here.")
    if fqdn in dcs:
        raise Refused(f"{fqdn} is a domain controller: its records are never changed here.")
    if not LABELS.match(node) or len(fqdn) > 253:
        raise Refused(f"{fqdn} is not a host name: letters, digits and hyphens, in each part.")


class Edit:
    """One host name (or one reverse name) of a zone: what it was, and what it becomes."""

    def __init__(self, conn, zone: dict, node: str):
        self.zone, self.node, self.dn = zone, node, f"DC={node},{zone['dn']}"
        rows = _search(conn, zone["dn"], f"(&(objectClass=dnsNode)(name={escape_filter_chars(node)}))", ["dnsRecord", "dNSTombstoned"], scope=LEVEL)
        self.there = bool(rows)
        if rows:
            self.dn = rows[0]["dn"]
        self.was, self.dead = (_raw(rows[0], "dnsRecord"), _dead(rows[0])) if rows else ([], False)
        self.now = [] if self.dead else [b for b in self.was if read(b)["k"] != TOMB]

    def has(self, kind: int) -> list[str]:
        """The addresses or the names it has now."""
        return [read(b)["v"] for b in self.now if read(b)["k"] == kind]

    def drop(self, kind: int, value: str) -> int:
        """Take a record away. Gives its TTL, 0 when it was not there."""
        hit = [b for b in self.now if (r := read(b))["k"] == kind and r["v"] == value]
        self.now = [b for b in self.now if b not in hit]
        return read(hit[0])["ttl"] or TTL if hit else 0

    def put(self, kind: int, value: str, serial: int, ttl: int = TTL) -> bool:
        """Add a record, unless it is there."""
        if value in self.has(kind):
            return False
        self.now.append(a_record(value, serial, ttl) if kind == A else ptr_record(value, serial, ttl))
        return True

    @property
    def moves(self) -> bool:
        """Something changes."""
        return sorted(self.now) != sorted([] if self.dead else [b for b in self.was if read(b)["k"] != TOMB])


def serial_of(conn, zone: dict) -> int:
    """The next number of the zone."""
    rows = _search(conn, zone["dn"], "(&(objectClass=dnsNode)(name=@))", ["dnsRecord"], scope=LEVEL)
    found = [read(b)["serial"] for r in rows for b in _raw(r, "dnsRecord")]
    return max(found or [0]) + 1


class Batch:
    """The names one change touches, each read once; then written, all or none."""

    def __init__(self, conn, d: Directory, zs: list[dict] | None = None, dcs=None):
        self.conn, self.d = conn, d
        self.zs = zs if zs is not None else zones(conn, d)
        self.dcs = set(dcs) if dcs is not None else controllers(conn, d)
        self.edits: dict[str, Edit] = {}
        self.serials: dict[str, int] = {}
        self.said: list[str] = []  # good to know

    def edit(self, zone: dict, node: str) -> Edit:
        """The name, read once."""
        k = f"{node}|{zone['n']}"
        if k not in self.edits:
            self.edits[k] = Edit(self.conn, zone, node)
        return self.edits[k]

    def serial(self, zone: dict) -> int:
        """The number of this change in a zone."""
        if zone["n"] not in self.serials:
            self.serials[zone["n"]] = serial_of(self.conn, zone)
        return self.serials[zone["n"]]

    def add(self, fqdn: str, ip: str, back: bool = True, ttl: int = TTL) -> None:
        """A host name with an address, and the reverse record of this address."""
        z, node = forward(self.zs, fqdn)
        guard(fqdn, node, self.dcs)
        e = self.edit(z, node)
        if e.has(CNAME):
            raise Refused(f"{fqdn} is an alias of {e.has(CNAME)[0]}: a name cannot be both.")
        if e.has(A) and ip not in e.has(A):
            self.said.append(f"{fqdn} has {', '.join(e.has(A))} too: the DNS gives one or the other.")
        e.put(A, ip, self.serial(z), ttl)
        if not back:
            return
        rz, rn = backward(self.zs, ip)
        if rz is None:
            self.said.append(f"There is no reverse zone for {ip} in this Active Directory: only the host name is written.")
            return
        r = self.edit(rz, rn)
        for old in r.has(PTR):
            if old != fqdn:
                if old in self.dcs:
                    raise Refused(f"The reverse record of {ip} says {old}, a domain controller.")
                r.drop(PTR, old)
                self.said.append(f"The reverse record of {ip} said {old}: it says {fqdn} from now on.")
        r.put(PTR, fqdn, self.serial(rz), ttl)

    def remove(self, fqdn: str, ip: str, back: bool = True) -> int:
        """Take the address of a host name away, and the reverse record that says this name. Gives the TTL it had."""
        z, node = forward(self.zs, fqdn)
        guard(fqdn, node, self.dcs)
        e = self.edit(z, node)
        ttl = e.drop(A, ip)
        if not ttl:
            raise Refused(f"{fqdn} does not have {ip} any more: read the records again.")
        if back:
            rz, rn = backward(self.zs, ip)
            if rz is not None:
                self.edit(rz, rn).drop(PTR, fqdn)
        return ttl

    def steps(self) -> list[dict]:
        """What is written, in words: [{"what", "detail"}]."""
        out = []
        for e in self.edits.values():
            if not e.moves:
                continue
            kind, rev = (PTR, True) if e.zone["rev"] else (A, False)
            old = [] if e.dead else [read(b)["v"] for b in e.was if read(b)["k"] == kind]
            new = e.has(kind)
            what = f"Reverse record of {ip_of(e.zone['n'], e.node)}" if rev else f"{e.node}.{e.zone['n']}"
            detail = f"{', '.join(old)} becomes {', '.join(new)}" if old and new else f"{', '.join(new)}, new" if new else f"{', '.join(old)} removed"
            out.append({"what": what, "detail": detail, "zone": e.zone["n"]})
        return out

    def nodes(self) -> list[dict]:
        """What each name was and becomes, kept with the change: hexadecimal."""
        out = []
        for e in self.edits.values():
            if e.moves:
                now = e.now or [tombstone(self.serial(e.zone))]
                out.append({"dn": e.dn, "zone": e.zone["n"], "node": e.node, "there": e.there, "dead": e.dead, "was": [b.hex() for b in e.was], "now": [b.hex() for b in now], "end": not e.now})
        return out


def write(conn, nodes: list[dict]) -> None:
    """Write these names, one after the other. When one is refused, those before it are put back, and the reason is said."""
    done = []
    for n in nodes:
        try:
            _put(conn, n["dn"], n["there"], [bytes.fromhex(x) for x in n["was"]], [bytes.fromhex(x) for x in n["now"]], n["dead"], n["end"])
            done.append(n)
        except LDAPException as e:
            for p in reversed(done):
                with contextlib.suppress(LDAPException):
                    _put(conn, p["dn"], True, [bytes.fromhex(x) for x in p["now"]], [bytes.fromhex(x) for x in p["was"]] or [bytes.fromhex(p["now"][0])], p["end"], p["dead"] or not p["there"])
            raise Refused(why(e, n) + (f" The {len(done)} written before it were put back." if done else " Nothing was written.")) from None


def _put(conn, dn: str, there: bool, was: list[bytes], now: list[bytes], dead: bool, end: bool) -> None:
    if not there:
        conn.add(dn, ["top", "dnsNode"], {"dnsRecord": now})
        return
    gone, new = [b for b in was if b not in now], [b for b in now if b not in was]
    ops = {}
    if gone or new:  # the values as they were read: a record that somebody changed meanwhile is refused by the directory
        ops["dnsRecord"] = [*([(MODIFY_DELETE, gone)] if gone else []), *([(MODIFY_ADD, new)] if new else [])]
    if dead != end:
        ops["dNSTombstoned"] = [(MODIFY_REPLACE, ["TRUE" if end else "FALSE"])]
    if ops:
        conn.modify(dn, ops)


def why(e: LDAPException, n: dict) -> str:
    """Why the directory refused, in words."""
    name, kind = f"{n['node']}.{n['zone']}", type(e).__name__
    if "InsufficientAccess" in kind:
        return f"The account that writes has no right on {name}: Administration, Directories, DNS gives the commands for a domain controller."
    if "NoSuchAttribute" in kind or "AttributeOrValueExists" in kind or "EntryAlreadyExists" in kind or isinstance(e, LDAPNoSuchObjectResult):
        return f"{name} was changed meanwhile by somebody else, or by its own computer: read the records again."
    return f"The directory refused {name} ({kind.removeprefix('LDAP').removesuffix('Result')})."


def undo(nodes: list[dict]) -> list[dict]:
    """The names of a change, the other way round. A name that did not exist is left as a tombstone."""
    out = []
    for n in reversed(nodes):
        fresh = not n["there"]
        gone = fresh or n["dead"] or not n["was"]
        was = [tombstone(max([read(bytes.fromhex(x))["serial"] for x in n["now"]] or [0]) + 1).hex()] if fresh else n["was"]
        out.append(n | {"there": True, "dead": n["end"], "was": n["now"], "now": was, "end": gone})
    return out


# ---------- the account that writes


def rights(conn, d: Directory) -> list[dict]:
    """What the account signed in may do in each zone, as the directory itself says it: [{"zone", "dn", "make", "change"}]."""
    out = []
    for z in zones(conn, d):
        conn.search(z["dn"], "(objectClass=*)", search_scope=BASE, attributes=["allowedChildClassesEffective"])
        rows = [r for r in conn.response or [] if r.get("type") == "searchResEntry"]
        make = bool(rows) and b"dnsnode" in [x.lower() for x in _raw(rows[0], "allowedChildClassesEffective")]
        conn.search(z["dn"], "(&(objectClass=dnsNode)(!(name=@)))", search_scope=SUBTREE, attributes=["allowedAttributesEffective", "name"], size_limit=0, paged_size=3)
        rows = [r for r in conn.response or [] if r.get("type") == "searchResEntry"]
        change = all(b"dnsrecord" in [x.lower() for x in _raw(r, "allowedAttributesEffective")] for r in rows) if rows else None
        out.append({"zone": z["n"], "dn": z["dn"], "make": make, "change": change})
    return out


def dsacls(dn: str, account: str, domain: str) -> list[str]:
    """The commands that give an account its rights on one zone, to run on a domain controller as a domain admin."""
    who = account if "@" in account or "\\" in account else f"{account}@{domain}"
    return [f'dsacls "{dn}" /G "{who}:CC;dnsNode"', f'dsacls "{dn}" /I:S /G "{who}:RPWP;dnsRecord;dnsNode" "{who}:RPWP;dNSTombstoned;dnsNode"']
