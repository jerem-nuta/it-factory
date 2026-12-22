"""Certificates: people ask for them, admins have them signed and publish them."""

import io
import socket
import ssl
import zipfile
import zlib
from urllib.parse import urlsplit

import httpx
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from fastapi import Depends, File, Form, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..answer import APIRouter
from .. import crypto, net, pki, state, web
from ..core import Ctx, Stop, admin, signed_in
from ..tables import Certificate, CertRequest, PersonalSecret, new_id, now
from .vault import store

router = APIRouter(prefix="/api")
LARGEST = 1024 * 1024


class RequestIn(BaseModel):
    """What the browser sends to POST /api/requests."""
    type: str = Field(pattern="^(server|app)$")
    name: str = Field(min_length=1, max_length=253)
    aliases: list[str] = Field(default_factory=list, max_length=100)
    ips: list[str] = Field(default_factory=list, max_length=100)
    kind: str = Field(pattern="^(Linux|Windows|Other)$")
    csr: str = Field("", max_length=20000)
    why: str = Field("", max_length=500)


def read(upload: UploadFile) -> bytes:
    """The bytes of an uploaded file, refused when it is too large."""
    data = upload.file.read(LARGEST + 1)
    if len(data) > LARGEST:
        raise Stop(400, "This file is too large.")
    return data


@router.post("/requests")
def ask(body: RequestIn, c: Ctx = Depends(signed_in)):
    """Ask: POST /api/requests. Anyone signed in.

    Activity: "Certificate requested".
    """
    server = body.type == "server"
    name = body.name.strip().lower() if server else body.name.strip()[:64]
    if server and not net.is_fqdn(name):
        raise Stop(400, "Enter the full name, such as web01.myhomelab.local.")
    aliases = list(dict.fromkeys(a.strip().lower() for a in body.aliases if a.strip()))
    if any(not net.is_name(a) for a in aliases):
        raise Stop(400, "One of the aliases is not a valid name.")
    if any(not net.is_ip(i) for i in body.ips):
        raise Stop(400, "One of the IP addresses is not valid.")
    r = CertRequest(id=new_id(), who=c.me, type=body.type, name=name, aliases=[a for a in aliases if a != name], ips=list(dict.fromkeys(body.ips)),
                    kind=body.kind, why=body.why.strip() or "No reason given", own_key=bool(body.csr.strip()))
    if r.own_key:
        pki.read_request(body.csr)
        r.csr = body.csr.strip() + "\n"
    else:
        key, r.csr = pki.make_request(r.type, r.name, r.aliases, r.ips)
        store(c, f"Key for {name}", "Certificate key", key, key_of=r.id)
    c.s.add(r)
    c.audit("Certificate requested", name)
    return c.done(id=r.id)


def _request(c: Ctx, request_id: str) -> CertRequest:
    r = c.s.get(CertRequest, request_id)
    if r is None or not (c.is_admin or r.who == c.me):
        raise Stop(404, "This request does not exist.")
    return r


@router.post("/requests/{request_id}/csr")
def download_csr(request_id: str, c: Ctx = Depends(signed_in)):
    """Download csr: POST /api/requests/{request_id}/csr. Anyone signed in.

    Activity: "Certificate request downloaded".
    """
    r = _request(c, request_id)
    c.audit("Certificate request downloaded", r.name)
    c.s.commit()
    return {"name": pki.file_name(r.name) + ".csr", "value": r.csr}


@router.post("/requests/{request_id}/key")
def download_key(request_id: str, c: Ctx = Depends(signed_in)):
    """The private key: only for the person who asked for the certificate."""
    x = c.s.scalar(select(PersonalSecret).where(PersonalSecret.key_of == request_id, PersonalSecret.owner == c.me))
    if x is None:
        raise Stop(404, "The private key is only available to the person who requested this certificate.")
    r = c.s.get(CertRequest, request_id)
    c.audit("Private key downloaded", x.name)
    c.s.commit()
    return {"name": pki.file_name(r.name if r else x.name) + ".key", "value": crypto.box().unseal(x.secret, f"personal secret:{x.id}")}


class Reason(BaseModel):
    """What the browser sends to POST /api/requests/{request_id}/reject."""
    reason: str = Field(min_length=1, max_length=500)


def _waiting(c: Ctx, request_id: str) -> CertRequest:
    r = c.s.get(CertRequest, request_id, with_for_update=True)
    if r is None:
        raise Stop(404, "This request does not exist.")
    if r.status != "Waiting":
        raise Stop(409, "Another admin already answered this request.")
    return r


@router.post("/requests/{request_id}/reject")
def reject(request_id: str, body: Reason, c: Ctx = Depends(admin)):
    """Reject: POST /api/requests/{request_id}/reject. Admins only.

    Activity: "Certificate request rejected".
    """
    r = _waiting(c, request_id)
    r.status, r.reason = "Rejected", body.reason.strip()
    c.audit("Certificate request rejected", r.name, r.reason)
    return c.done()


@router.get("/requests/{request_id}/names")
def names_in_request(request_id: str, c: Ctx = Depends(admin)):
    """What the certificate request itself holds, to compare with what the person typed."""
    r = _request(c, request_id)
    cn, dns, ips = pki.names_of(pki.read_request(r.csr))
    asked = {n.lower() for n in ([r.name] if r.type == "server" else []) + r.aliases}
    inside = set(dns) | ({cn.lower()} if net.is_fqdn(cn) else set())
    extra = sorted(inside - asked) + sorted(set(ips) - set(r.ips))
    return {"cn": cn, "extra": extra}


@router.post("/requests/{request_id}/issue")
def issue(request_id: str, file: UploadFile = File(), c: Ctx = Depends(admin)):
    """The admin signed the request with the PKI, and uploads the certificate."""
    r = _waiting(c, request_id)
    found = pki.read_certificates(read(file))
    csr = pki.read_request(r.csr)
    cert = next((x for x in found if pki.same_key(x, csr)), None)
    if cert is None:
        raise Stop(400, "This certificate does not belong to this request. Sign the request you downloaded here.")
    if cert.not_valid_after_utc <= now():
        raise Stop(400, "This certificate has expired.")
    _, dns, ips = pki.names_of(cert)
    wanted = {n.lower() for n in ([r.name] if r.type == "server" else []) + r.aliases} | set(r.ips)
    missing = sorted(wanted - set(dns) - set(ips))
    for old in c.s.scalars(select(Certificate).where(Certificate.name == r.name, Certificate.kind == r.kind)):
        c.s.delete(old)
    c.s.add(Certificate(request_id=r.id, name=r.name, kind=r.kind, aliases=r.aliases, ips=r.ips, pem=pki.pem(cert), expires=cert.not_valid_after_utc))
    added = _add_cas(c, [x for x in found if pki.is_ca(x)])
    r.status = "Issued"
    c.audit("Certificate issued", r.name, f"expires {state.day(cert.not_valid_after_utc)}" + (f", missing in the certificate: {', '.join(missing)}" if missing else ""))
    return c.done(missing=missing, cas=added)


def _add_cas(c: Ctx, certs) -> list[str]:
    """Keep the CA certificates that came in the same file, if they are not published yet."""
    have, added = set(c.s.scalars(select(Certificate.pem).where(Certificate.kind == "CA"))), []
    for x in certs:
        if pki.pem(x) not in have:
            have.add(pki.pem(x))
            added.append(pki.title(x))
            c.s.add(Certificate(name=pki.title(x), kind="CA", is_root=pki.is_root(x), pem=pki.pem(x), expires=x.not_valid_after_utc))
    return added


# ---------- published certificates

@router.post("/certs")
def publish(file: UploadFile = File(), kind: str = Form(pattern="^(CA|Linux|Windows|Other)$"), hidden: bool = Form(False), c: Ctx = Depends(admin)):
    """Publish: POST /api/certs. Admins only.

    Activity: "Certificate published".
    """
    found = pki.read_certificates(read(file))
    if kind == "CA":
        cas = [x for x in found if pki.is_ca(x)]
        if not cas:
            raise Stop(400, "This file holds no certificate authority. Choose another type.")
        names = _add_cas(c, cas)
        if not names:
            raise Stop(409, "This certificate authority is already published.")
    else:
        leaf = next((x for x in found if not pki.is_ca(x)), found[0])
        _, dns, ips = pki.names_of(leaf)
        name = pki.title(leaf)
        c.s.add(Certificate(name=name, kind=kind, hidden=hidden, aliases=[d for d in dns if d != name.lower()], ips=ips, pem=pki.pem(leaf), expires=leaf.not_valid_after_utc))
        _add_cas(c, [x for x in found if pki.is_ca(x)])
        names = [name]
    c.audit("Certificate published", ", ".join(names))
    return c.done(names=names)


def _cert(c: Ctx, cert_id: str) -> Certificate:
    x = c.s.get(Certificate, cert_id)
    if x is None or (x.hidden and not c.is_admin):
        raise Stop(404, "This certificate does not exist.")
    return x


@router.put("/certs/{cert_id}/file")
def replace(cert_id: str, file: UploadFile = File(), c: Ctx = Depends(admin)):
    """Replace: PUT /api/certs/{cert_id}/file. Admins only.

    Activity: "Certificate replaced".
    """
    x = _cert(c, cert_id)
    found = pki.read_certificates(read(file))
    pick = [k for k in found if pki.is_ca(k) == (x.kind == "CA")]
    if not pick:
        raise Stop(400, "This file does not hold the same type of certificate.")
    if x.kind == "CA":
        x.name, x.is_root = pki.title(pick[0]), pki.is_root(pick[0])
    else:
        _, dns, x.ips = pki.names_of(pick[0])
        x.aliases = [d for d in dns if d != x.name.lower()]
    x.pem, x.expires = pki.pem(pick[0]), pick[0].not_valid_after_utc
    c.audit("Certificate replaced", x.name)
    return c.done()


@router.delete("/certs/{cert_id}")
def withdraw(cert_id: str, c: Ctx = Depends(admin)):
    """Withdraw: DELETE /api/certs/{cert_id}. Admins only.

    Activity: "Certificate withdrawn".
    """
    x = _cert(c, cert_id)
    c.audit("Certificate withdrawn", x.name)
    c.s.delete(x)
    return c.done()


@router.get("/certs/{cert_id}/files/{part}")
def download(cert_id: str, part: str, c: Ctx = Depends(signed_in)):
    """part: cert (only this certificate), full (with every CA above it), root, or chain (the CAs only)."""
    x = _cert(c, cert_id)
    cas = [pki.read_certificates(p.encode())[0] for p in c.s.scalars(select(Certificate.pem).where(Certificate.kind == "CA"))]
    cert = pki.read_certificates(x.pem.encode())[0]
    chain = pki.chain_of(cert, cas)
    above = ([cert] if x.kind == "CA" else []) + chain
    base = pki.file_name(x.name)
    roots = [k for k in above if pki.is_root(k)]
    if part == "cert":
        picked, name = [cert], f"{base}.crt"
    elif part == "full":
        picked, name = [cert, *chain], f"{base}-full-chain.crt"
    elif part == "root":
        picked, name = roots, pki.file_name(pki.title(roots[0])) + ".crt" if roots else ""
    elif part == "chain":
        picked, name = above, (pki.file_name(pki.title(roots[0])).removesuffix("-root-ca") + "-ca-chain.crt") if roots else "ca-chain.crt"
    else:
        raise Stop(404, "Nothing here.")
    if not picked or (part in ("full", "chain") and not pki.is_root((picked)[-1])):
        raise Stop(409, "The CA that signed this certificate is not published yet. Ask an admin to publish it.")
    return {"name": name, "value": "".join(pki.pem(k) for k in picked)}


# ---------- trust the CA of a server

class InspectIn(BaseModel):
    """What the browser sends to POST /api/certificates/inspect."""
    address: str = Field(min_length=3, max_length=300)


def _host_port(address: str) -> tuple[str, int]:
    """A host and a port from what an admin typed: a name, name:port, or an https address. Port 443 when none."""
    a = address.strip()
    parts = urlsplit(a if "://" in a else "https://" + a)
    if not parts.hostname:
        raise Stop(400, "Type a name, such as pc-anna.emeagso2026.local:9440, or its https address.")
    try:
        return parts.hostname, parts.port or 443
    except ValueError:
        raise Stop(400, "The port must be a number from 1 to 65535.") from None


def _chain(host: str, port: int, ctx: ssl.SSLContext, name: str = "") -> list[bytes]:
    """The certificates the server sends, as DER, in its order: its own first. Raises if ctx refuses them (checked for name, else host)."""
    with socket.create_connection((host, port), timeout=10) as raw, ctx.wrap_socket(raw, server_hostname=name or host) as tls:
        return tls.get_unverified_chain() or []


def _fingerprint(cert) -> str:
    """SHA-256 fingerprint as openssl shows it (AB:CD:…), to compare with the PKI."""
    return cert.fingerprint(hashes.SHA256()).hex(":").upper()


VMCA = "/certs/download.zip"  # where a vCenter gives its own CA (Broadcom KB 330833)
ZIP_MAX, ENTRY_MAX, ENTRIES_MAX = 2 * 1024 * 1024, 64 * 1024, 200


def _own_ca(host: str, port: int, ctx: ssl.SSLContext, last: x509.Certificate) -> x509.Certificate | None:
    """2.5c: the CA that signed this certificate, when the server gives it itself: a vCenter signs with its own CA and does not send it.

    Read without trust, as the certificates above it: only a CA whose key really signed the certificate is kept, and it is trusted only when
    an admin presses Trust it, its fingerprint shown.
    """
    data = b""
    try:
        with httpx.Client(verify=ctx, timeout=10, follow_redirects=False, trust_env=False) as w, w.stream("GET", f"https://{f'[{host}]' if ':' in host else host}:{port}{VMCA}") as r:
            if r.status_code != 200:
                return None
            for part in r.iter_bytes():
                data += part
                if len(data) > ZIP_MAX:
                    return None
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for i in z.infolist()[:ENTRIES_MAX]:
                if i.is_dir() or i.file_size > ENTRY_MAX:
                    continue
                with z.open(i) as f:
                    text = f.read(ENTRY_MAX + 1)
                try:
                    found = pki.read_certificates(text)
                except net.Refused:  # a revocation list
                    continue
                for x in found:
                    if pki.is_ca(x) and x.subject == last.issuer and _signed(last, x):
                        return x
    except (httpx.HTTPError, httpx.InvalidURL, OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError, zlib.error):
        pass
    return None


def _signed(cert: x509.Certificate, ca: x509.Certificate) -> bool:
    try:
        cert.verify_directly_issued_by(ca)
        return True
    except (ValueError, TypeError, InvalidSignature):
        return False


@router.post("/certificates/inspect")
def inspect(body: InspectIn, c: Ctx = Depends(admin)):
    """Look at the certificates a server sends, and say whether IT Factory trusts it now. Admins only.

    Nothing is trusted by this call: it only reads. The connection does not check the certificate (that is what is
    being looked at); a second one checks it the way every call of IT Factory does, with the published CAs.
    Activity: "Certificates of a server read".
    """
    host, port = _host_port(body.address)
    try:
        web.check_target(f"https://{host}:{port}/")
    except web.Refused as e:
        raise Stop(400, str(e)) from None
    look = ssl.create_default_context()
    look.check_hostname, look.verify_mode = False, ssl.CERT_NONE  # noqa: S323  reading what the server sends, not trusting it
    try:
        chain = [x509.load_der_x509_certificate(d) for d in _chain(host, port, look)]
    except (OSError, ssl.SSLError) as e:
        raise Stop(400, f"{host}:{port} cannot be reached. {web.why(e)}") from None
    if not chain:
        raise Stop(400, f"{host}:{port} sent no certificate.")
    cas = web.published_cas(c.s)
    named = web.NAMES.get(host.lower(), "")
    try:
        _chain(host, port, web.tls(cas), web.concrete(named) if named else "")
        trusted, why = True, ""
    except (OSError, ssl.SSLError) as e:
        trusted, why = False, web.why(e)
    # 2.6f: signed by a trusted CA, but for a name and not this address: the names it may be checked for
    could = [] if trusted else _names_ok(host, port, cas, chain[0])
    published = set(c.s.scalars(select(Certificate.pem).where(Certificate.kind == "CA")))  # kept as pki.pem() writes them
    subjects = {x509.load_pem_x509_certificate(p.encode()).subject for p in published}

    def row(x: x509.Certificate) -> dict:
        _, dns, ips = pki.names_of(x)
        ca = pki.is_ca(x)
        return {"name": pki.title(x), "issuer": x.issuer.rfc4514_string(), "until": x.not_valid_after_utc.date().isoformat(), "ca": ca, "selfSigned": x.subject == x.issuer,
                "names": dns + ips, "fp": _fingerprint(x), "published": pki.pem(x) in published, "pem": pki.pem(x) if ca else ""}
    rows = [row(x) for x in chain]
    last = chain[-1]
    missing = "" if trusted or last.subject == last.issuer or last.issuer in subjects else last.issuer.rfc4514_string()
    own = _own_ca(host, port, look, last) if missing else None  # 2.5c: a vCenter gives its CA on its own page
    leaf = chain[0]
    c.audit("Certificates of a server read", f"{host}:{port}", "trusted" if trusted else why)
    return c.done(host=host, port=port, trusted=trusted, why=why, certs=rows, missing=missing, could=could, named=named, found=row(own) | {"at": f"https://{host}:{port}{VMCA}"} if own else None,
                  ownSigned=leaf.subject == leaf.issuer and not pki.is_ca(leaf))


class TrustIn(BaseModel):
    """What the browser sends to POST /api/certificates/trust."""
    pem: str = Field(min_length=100, max_length=20000)
    source: str = Field("", max_length=300)


@router.post("/certificates/trust")
def trust(body: TrustIn, c: Ctx = Depends(admin)):
    """Publish a certificate authority read from a server, so that IT Factory trusts what it signed. Admins only.

    Only a certificate authority: a server's own certificate is never trusted this way.
    Activity: "Certificate published".
    """
    try:
        found = pki.read_certificates(body.pem.encode())
    except net.Refused:
        raise Stop(400, "This is not a certificate.") from None
    cas = [x for x in found if pki.is_ca(x)]
    if not cas:
        raise Stop(400, "This is not a certificate authority. A server's own certificate is not trusted this way: give it one signed by your PKI.")
    names = _add_cas(c, cas)
    if not names:
        raise Stop(409, "This certificate authority is already published.")
    c.audit("Certificate published", ", ".join(names), f"read from {body.source[:200]}, SHA-256 {_fingerprint(cas[0])}" if body.source else f"SHA-256 {_fingerprint(cas[0])}")
    return c.done(names=names)



# ---------- 2.6f: a server called by its address, its certificate checked for a name of it

def _names_ok(host: str, port: int, cas: str, leaf: x509.Certificate) -> list[str]:
    """The DNS names of its certificate for which the whole chain is trusted (none when the CA is not trusted)."""
    _, dns, _ = pki.names_of(leaf)
    out = []
    for n in [d for d in dns if "*" not in d or (d.startswith("*.") and "*" not in d[2:])][:10]:  # a name, or *.domain
        try:
            _chain(host, port, web.tls(cas), web.concrete(n))
            out.append(n)
        except (OSError, ssl.SSLError):
            continue
    return out


class NameIn(BaseModel):
    """What the browser sends to POST /api/certificates/names."""
    address: str = Field(min_length=3, max_length=300)
    name: str = Field(min_length=1, max_length=253)


@router.get("/certificates/names")
def names(c: Ctx = Depends(admin)):
    """GET /api/certificates/names: the addresses whose certificate is checked for a name. Admins only."""
    return {"names": [{"address": k, "name": v} for k, v in sorted(web.read_names(c.s).items())]}


@router.post("/certificates/names")
def set_name(body: NameIn, c: Ctx = Depends(admin)):
    """POST /api/certificates/names: IT Factory calls this address, and checks its certificate for this name. Admins only.

    Only a name that its certificate has, and for which IT Factory trusts it now. Activity: "Certificate name set".
    """
    host, port = _host_port(body.address)
    name = body.name.strip().rstrip(".").lower()
    try:
        web.check_target(f"https://{host}:{port}/")
    except web.Refused as e:
        raise Stop(400, str(e)) from None
    look = ssl.create_default_context()
    look.check_hostname, look.verify_mode = False, ssl.CERT_NONE  # noqa: S323  reading what the server sends, not trusting it
    try:
        leaf = x509.load_der_x509_certificate(_chain(host, port, look)[0])
    except (OSError, ssl.SSLError, IndexError) as e:
        raise Stop(400, f"{host}:{port} cannot be reached. {web.why(e) if isinstance(e, Exception) else ''}") from None
    if name not in _names_ok(host, port, web.published_cas(c.s), leaf):
        _, dns, _ = pki.names_of(leaf)
        raise Stop(400, f"Its certificate is not trusted for {name}." + (f" It names {', '.join(dns[:5])}." if dns else " It names no server."))
    from ..core import get_setting, put_setting
    now_ = {**get_setting(c.s, web.NAMES_KEY, {}), host.lower(): name}
    put_setting(c.s, web.NAMES_KEY, now_)
    c.audit("Certificate name set", host, f"its certificate checked for {name}")
    web.read_names(c.s)
    return c.done(address=host, name=name)


@router.delete("/certificates/names/{address}")
def drop_name(address: str, c: Ctx = Depends(admin)):
    """DELETE /api/certificates/names/{address}: its certificate is checked for its address again. Activity: "Certificate name removed"."""
    from ..core import get_setting, put_setting
    now_ = get_setting(c.s, web.NAMES_KEY, {})
    if address.lower() not in now_:
        raise Stop(404, f"{address} is checked for its own address already.")
    name = now_.pop(address.lower())
    put_setting(c.s, web.NAMES_KEY, now_)
    c.audit("Certificate name removed", address, f"was checked for {name}")
    web.read_names(c.s)
    return c.done()
