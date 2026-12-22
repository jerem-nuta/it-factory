"""Outgoing HTTPS calls. The server's certificate is always checked, with the system CAs and the CAs published in IT Factory."""

import ipaddress
import socket
import ssl
from urllib.parse import urlsplit

import httpx
from sqlalchemy import select

from .net import Refused
from .tables import Certificate


NAMES_KEY = "tlsnames"  # 2.6f: {address: name}: a server called by its address, its certificate checked for that name
NAMES: dict[str, str] = {}  # the same, as last read: every call reads the published CAs first, and this with them


def published_cas(s) -> str:
    read_names(s)
    return "\n".join(s.scalars(select(Certificate.pem).where(Certificate.kind == "CA")))


def read_names(s) -> dict[str, str]:
    """2.6f (Jerem, 22 December 2026, 06:51: "we may sometimes needs to use the ip and not fqdn"): the addresses an admin set in Certificates."""
    from .tables import Setting  # here: tables imports nothing of web, but keep web light for the scripts
    global NAMES  # replaced whole, never emptied in place: other threads read it while it changes
    row = s.get(Setting, NAMES_KEY)
    NAMES = {str(k).lower(): str(v).lower() for k, v in ((row.value if row else {}) or {}).items()}
    return dict(NAMES)


def concrete(name: str) -> str:
    """A name a certificate is checked for: *.nutanix.local (Jerem's NDB, 22 December 2026, 07:09) is checked as it-factory.nutanix.local."""
    return "it-factory" + name[1:] if name.startswith("*.") else name


def name_for(host: str) -> str:
    """The name its certificate is checked for: the one set for this address, else the address itself."""
    got = NAMES.get((host or "").lower().strip("[]"))
    return concrete(got) if got else host


def _named(request: httpx.Request) -> None:
    """An address set in Certificates: the certificate is checked for its name (sent as SNI too), the call still goes to the address."""
    name = NAMES.get(request.url.host.lower())
    if name:
        request.extensions["sni_hostname"] = concrete(name)


def tls(cas: str) -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    # Private CAs often miss details that the strict mode of recent Python versions requires.
    ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
    if cas.strip():
        ctx.load_verify_locations(cadata=cas)
    return ctx


def client(cas: str, timeout: float = 20, proxies: bool = False) -> httpx.Client:
    return httpx.Client(verify=tls(cas), timeout=timeout, follow_redirects=False, trust_env=proxies, event_hooks={"request": [_named]})


def why(e: Exception) -> str:
    text = str(e)
    if "CERTIFICATE_VERIFY_FAILED" in text or "certificate verify failed" in text:
        if "ostname mismatch" in text or "not valid for" in text:
            return "Its certificate is for another name."
        if "expired" in text:
            return "Its certificate has expired."
        return "Its certificate is not signed by a trusted CA. Publish that CA under Certificates first."
    if isinstance(e, httpx.TimeoutException):
        return "It does not answer."
    if isinstance(e, httpx.ConnectError):
        return "Its name is unknown to the DNS." if "Name or service" in text or "getaddrinfo" in text or "resolution" in text or "No address" in text else "It does not answer."
    return "The connection failed."


def check_target(url: str) -> None:
    """Refuse addresses that only this server can reach, so nobody uses IT Factory to talk to itself."""
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise Refused("Use https, so your password is encrypted on the network.")
    try:
        found = {i[4][0] for i in socket.getaddrinfo(parts.hostname, parts.port or 443, proto=socket.IPPROTO_TCP)}
    except (socket.gaierror, UnicodeError):
        raise Refused(f"The name {parts.hostname} is unknown to the DNS.") from None
    for a in found:
        ip = ipaddress.ip_address(a.partition("%")[0])
        if ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast:
            raise Refused(f"{parts.hostname} is not an address that IT Factory may call.")
