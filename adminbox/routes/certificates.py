"""Certificates: people ask for them, admins have them signed and publish them."""

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select

from .. import crypto, net, pki, state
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
