"""Outgoing HTTPS calls. The server's certificate is always checked, with the system CAs and the CAs published in IT Factory."""

import ipaddress
import socket
import ssl
from urllib.parse import urlsplit

import httpx
from sqlalchemy import select

from .net import Refused
from .tables import Certificate


def published_cas(s) -> str:
    return "\n".join(s.scalars(select(Certificate.pem).where(Certificate.kind == "CA")))


def tls(cas: str) -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    # Private CAs often miss details that the strict mode of recent Python versions requires.
    ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
    if cas.strip():
        ctx.load_verify_locations(cadata=cas)
    return ctx


def client(cas: str, timeout: float = 20, proxies: bool = False) -> httpx.Client:
    return httpx.Client(verify=tls(cas), timeout=timeout, follow_redirects=False, trust_env=proxies)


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
