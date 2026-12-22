"""A small Active Directory in memory, for the DNS records (tests/test_2_6k_dns.py): the calls of addns.py, answered as a domain controller does.

The same code ran against a real Samba Active Directory with its own DNS (docs/ARCHITECTURE.md, 2.6k).
"""

import contextlib
import re

from ldap3.core.exceptions import LDAPEntryAlreadyExistsResult, LDAPInsufficientAccessRightsResult, LDAPNoSuchAttributeResult, LDAPNoSuchObjectResult

from itfactory import addns

BASE = "DC=lab,DC=test"
ZONES = f"CN=MicrosoftDNS,DC=DomainDnsZones,{BASE}"


class FakeAd:
    """The directory: {dn: {attribute: [bytes]}}. rights: what each account may do in the zones."""

    def __init__(self, domain: str = "lab.test", net: str = "192.0.2"):
        self.domain, self.net, self.base = domain, net, BASE
        self.zones, self.rev = f"CN=MicrosoftDNS,DC=DomainDnsZones,{self.base}", ".".join(reversed(net.split("."))) + ".in-addr.arpa"
        self.d: dict[str, dict[str, list[bytes]]] = {}
        self.rights = {"svc-read": set(), "svc-dns@lab.test": {"make", "change"}}
        self.signed: list[tuple[str, bool]] = []
        self.serial = 7
        self.zone(domain)
        self.zone(self.rev)
        self.zone(f"_msdcs.{domain}")
        self.site(f"{net}.0/24", "Paris", "Lab servers")
        self.computer("dc1", dc=True)
        self.host("dc1", f"{net}.10")

    def put(self, dn: str, **attrs) -> None:
        self.d[dn] = {k: [x if isinstance(x, bytes) else str(x).encode() for x in (v if isinstance(v, list) else [v])] for k, v in attrs.items()}

    def site(self, cidr: str, site: str, about: str = "") -> None:
        self.put(f"CN={cidr},CN=Subnets,CN=Sites,CN=Configuration,{self.base}", objectClass="subnet", name=cidr, siteObject=f"CN={site},CN=Sites,CN=Configuration,{self.base}", description=about)

    def zone(self, name: str) -> None:
        dn = f"DC={name},{self.zones}"
        self.put(dn, objectClass="dnsZone", name=name)
        soa = addns.record(addns.SOA, self.serial.to_bytes(4, "big") + b"\0" * 16, self.serial)
        self.put(f"DC=@,{dn}", objectClass="dnsNode", name="@", dnsRecord=[soa, addns.record(addns.NS, addns.name_bytes(f"dc1.{self.domain}"), 7)])

    def computer(self, name: str, dc: bool = False, last: int = 0, off: bool = False) -> None:
        self.put(f"CN={name},OU=Servers,{self.base}", objectCategory="computer", dNSHostName=f"{name}.{self.domain}", operatingSystem="Windows Server 2025", lastLogonTimestamp=last,
                 userAccountControl=(8192 if dc else 4096) + (2 if off else 0))

    def host(self, node: str, ip: str, back: str | None = "", hours: int = 0) -> None:
        """A host name, and its reverse record: back says another name, None makes none. hours: written by its computer."""
        b = bytearray(addns.a_record(ip, 3))
        b[20:24] = hours.to_bytes(4, "little")
        dn = f"DC={node},DC={self.domain},{self.zones}"
        if dn in self.d:
            self.d[dn]["dnsRecord"].append(bytes(b))
        else:
            self.put(dn, objectClass="dnsNode", name=node, dnsRecord=[bytes(b)])
        if back is not None and ip.startswith(self.net + "."):
            last = ip.rpartition(".")[2]
            self.put(f"DC={last},DC={self.rev},{self.zones}", objectClass="dnsNode", name=last, dnsRecord=[addns.ptr_record(back or f"{node}.{self.domain}", 3)])

    def says(self, node: str, zone: str = "lab.test") -> list[str]:
        """What the DNS would answer."""
        x = self.d.get(f"DC={node},DC={zone},{ZONES}")
        if x is None or x.get("dNSTombstoned") == [b"TRUE"]:
            return []
        return [r["v"] for b in x["dnsRecord"] if (r := addns.read(b))["k"] in (addns.A, addns.PTR)]

    @contextlib.contextmanager
    def service(self, d, write=False, user=None, password=None, first=None):
        self.signed.append((user or "svc-read", write))
        yield Conn(self, self.rights.get(user or "svc-read", set()))


class Conn:
    """One connection of ldap3."""

    def __init__(self, ad: FakeAd, may: set[str]):
        self.ad, self.may, self.response, self.result = ad, may, [], {}

    def search(self, base, query, search_scope="SUBTREE", attributes=(), paged_size=None, paged_cookie=None, size_limit=0):
        if not any(dn == base or dn.endswith("," + base) for dn in self.ad.d):
            raise LDAPNoSuchObjectResult()
        want = {k: v for k, v in re.findall(r"\((objectClass|objectCategory|name)=([^)]*)\)", query.replace("(!(name=@))", ""))}
        out = []
        for dn, a in self.ad.d.items():
            under = dn == base if search_scope == "BASE" else dn.partition(",")[2] == base if search_scope == "LEVEL" else dn.endswith(base)
            if not under or ("(!(name=@))" in query and a.get("name") == [b"@"]):
                continue
            if "803:=8192" in query and not int((a.get("userAccountControl") or [b"0"])[0]) & 8192:
                continue
            if any(v != "*" and v.lower().encode() not in [x.lower() for x in a.get(k, [])] for k, v in want.items()):
                continue
            more = {"allowedChildClassesEffective": [b"dnsNode"] if "make" in self.may else [], "allowedAttributesEffective": [b"dnsRecord"] if "change" in self.may else []}
            out.append({"type": "searchResEntry", "dn": dn, "attributes": {}, "raw_attributes": {k: (a | more).get(k, []) for k in attributes}})
        self.response = out

    def add(self, dn, classes, attrs):
        if "make" not in self.may:
            raise LDAPInsufficientAccessRightsResult()
        if dn in self.ad.d:
            raise LDAPEntryAlreadyExistsResult()
        self.ad.put(dn, objectClass="dnsNode", name=re.match("DC=([^,]+)", dn)[1], dnsRecord=list(attrs["dnsRecord"]))

    def modify(self, dn, ops):
        if "change" not in self.may:
            raise LDAPInsufficientAccessRightsResult()
        new = {k: list(v) for k, v in self.ad.d[dn].items()}
        for k, todo in ops.items():
            for how, values in todo:
                values = [v if isinstance(v, bytes) else v.encode() for v in values]
                if how == "MODIFY_REPLACE":
                    new[k] = values
                elif how == "MODIFY_ADD":
                    new[k] = [*new.get(k, []), *values]
                else:
                    if any(v not in new.get(k, []) for v in values):
                        raise LDAPNoSuchAttributeResult()
                    new[k] = [v for v in new[k] if v not in values]
        self.ad.d[dn] = new


def play(monkeypatch, *modules, **more) -> FakeAd:
    """Put it in place of the directory."""
    ad = FakeAd(**more)
    for m in modules:
        monkeypatch.setattr(m, "service", ad.service)
    return ad


