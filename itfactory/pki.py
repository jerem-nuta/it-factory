"""Certificates: requests, files, and the chain up to the root CA."""

import datetime as dt
import ipaddress
import re

from cryptography import x509
from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa
from cryptography.hazmat.primitives.serialization import pkcs7, pkcs12
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from .net import Refused

PEM = serialization.Encoding.PEM


def pem(cert: x509.Certificate) -> str:
    return cert.public_bytes(PEM).decode()


def key_pem(key) -> str:
    return key.private_bytes(PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()


def _spki(key) -> bytes:
    return key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)


# ---------- SSH keys

def ssh_key(kind: str, comment: str) -> tuple[str, str]:
    """A new SSH key: (private, public)."""
    key = ed25519.Ed25519PrivateKey.generate() if kind == "ed25519" else rsa.generate_private_key(65537, 4096)
    private = key.private_bytes(PEM, serialization.PrivateFormat.OpenSSH, serialization.NoEncryption()).decode()
    public = key.public_key().public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH).decode()
    return private, f"{public} {comment}".strip()


def read_ssh_private(text: str, comment: str) -> tuple[str, str]:
    """Read a pasted private key: (private, public). Refuses keys protected by a password."""
    data = text.strip().encode() + b"\n"
    try:
        load = serialization.load_ssh_private_key if b"OPENSSH" in data else serialization.load_pem_private_key
        key = load(data, password=None)
    except TypeError:
        raise Refused("This private key is protected by a password. Remove the password first.") from None
    except (ValueError, UnsupportedAlgorithm):
        raise Refused("This is not a private key that IT Factory can read.") from None
    public = key.public_key().public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH).decode()
    return data.decode(), f"{public} {comment}".strip()


def check_ssh_public(text: str) -> str:
    line = " ".join(text.split())
    try:
        serialization.load_ssh_public_key(line.encode())
    except (ValueError, UnsupportedAlgorithm):
        raise Refused("This is not an SSH public key.") from None
    return line


# ---------- certificate requests

def _san(names: list[str], ips: list[str]) -> list[x509.GeneralName]:
    return [x509.DNSName(n) for n in names] + [x509.IPAddress(ipaddress.ip_address(i)) for i in ips]


def make_request(kind: str, name: str, aliases: list[str], ips: list[str]) -> tuple[str, str]:
    """A new RSA 4096 key and its certificate request: (private key, CSR)."""
    key = rsa.generate_private_key(65537, 4096)
    names = list(dict.fromkeys(([name] if kind == "server" else []) + aliases))
    b = x509.CertificateSigningRequestBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name[:64])]))
    san = _san(names, ips)
    if san:
        b = b.add_extension(x509.SubjectAlternativeName(san), critical=False)
    b = b.add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
    return key_pem(key), b.sign(key, hashes.SHA256()).public_bytes(PEM).decode()


def read_request(text: str) -> x509.CertificateSigningRequest:
    try:
        csr = x509.load_pem_x509_csr(text.strip().replace("NEW CERTIFICATE REQUEST", "CERTIFICATE REQUEST").encode())
    except ValueError:
        raise Refused("This is not a certificate request (CSR) in PEM format.") from None
    if not csr.is_signature_valid:
        raise Refused("The signature of this certificate request is not valid.")
    return csr


def names_of(item) -> tuple[str, list[str], list[str]]:
    """(common name, DNS names, IP addresses) of a certificate or a request."""
    cn = item.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    try:
        san = item.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        dns = [n.lower() for n in san.get_values_for_type(x509.DNSName)]
        ips = [str(i) for i in san.get_values_for_type(x509.IPAddress)]
    except x509.ExtensionNotFound:
        dns, ips = [], []
    return (str(cn[0].value) if cn else ""), dns, ips


# ---------- certificate files

def read_certificates(data: bytes) -> list[x509.Certificate]:
    """Every certificate in a PEM, CRT, CER (text or binary) or P7B file."""
    for read in (x509.load_pem_x509_certificates, lambda d: [x509.load_der_x509_certificate(d)],
                 pkcs7.load_pem_pkcs7_certificates, pkcs7.load_der_pkcs7_certificates):
        try:
            found = read(data)
        except (ValueError, TypeError, UnsupportedAlgorithm):
            continue
        if found:
            return found
    raise Refused("This file holds no certificate that IT Factory can read.")


def is_ca(cert: x509.Certificate) -> bool:
    try:
        return bool(cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca)
    except x509.ExtensionNotFound:
        return False


def is_root(cert: x509.Certificate) -> bool:
    return cert.subject == cert.issuer


def title(cert: x509.Certificate) -> str:
    cn, dns, ips = names_of(cert)
    if cn.strip().lower() == "ca":  # 2.5c: every vCenter calls its own CA "CA"; its organisation is the name of the vCenter
        o = cert.subject.get_attributes_for_oid(NameOID.ORGANIZATION_NAME)
        cn = f"CA of {o[0].value}" if o and str(o[0].value).strip() else cn
    return (cn or (dns + ips + [cert.subject.rfc4514_string() or "Certificate"])[0])[:253]


def same_key(cert: x509.Certificate, csr: x509.CertificateSigningRequest) -> bool:
    return _spki(cert.public_key()) == _spki(csr.public_key())


def chain_of(cert: x509.Certificate, cas: list[x509.Certificate]) -> list[x509.Certificate]:
    """The certificates above this one, nearest first."""
    chain: list[x509.Certificate] = []
    here = cert
    while not is_root(here) and len(chain) < 8:
        for ca in cas:
            if ca.subject == here.issuer and ca not in chain:
                try:
                    here.verify_directly_issued_by(ca)
                except (ValueError, TypeError, InvalidSignature):
                    continue
                chain.append(ca)
                here = ca
                break
        else:
            break
    return chain


def file_name(name: str) -> str:
    return re.sub(r"[^a-z0-9.]+", "-", name.lower()).strip("-.") or "certificate"


# ---------- the HTTPS certificate of IT Factory itself

def self_signed(host: str) -> tuple[str, str, dt.datetime]:
    """(certificate, private key, expiry date), valid one year."""
    key = ec.generate_private_key(ec.SECP256R1())
    names: list[x509.GeneralName] = [x509.DNSName("localhost")]
    try:
        names.insert(0, x509.IPAddress(ipaddress.ip_address(host)))
    except ValueError:
        if host != "localhost":
            names.insert(0, x509.DNSName(host))
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, host[:64])])
    start = dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=5)
    end = start + dt.timedelta(days=365)
    cert = (
        x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(start).not_valid_after(end)
        .add_extension(x509.SubjectAlternativeName(names), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .sign(key, hashes.SHA256())
    )
    return pem(cert), key_pem(key), end


def read_https(cert_file: bytes, key_file: bytes | None, password: str) -> tuple[str, str, dt.datetime]:
    """Read an uploaded HTTPS certificate, as PEM files or as one PFX: (certificates, private key, expiry)."""
    secret = password.encode() or None
    if key_file is None:
        try:
            key, cert, others = pkcs12.load_key_and_certificates(cert_file, secret)
        except ValueError:
            raise Refused("This PFX file cannot be opened. Check its password.") from None
        if key is None or cert is None:
            raise Refused("This PFX file must hold both a certificate and its private key.")
        certs = [cert, *others]
    else:
        certs = read_certificates(cert_file)
        try:
            key = serialization.load_pem_private_key(key_file, secret)
        except TypeError:
            raise Refused("This private key is protected by a password. Enter it, or use a key without one.") from None
        except (ValueError, UnsupportedAlgorithm):
            raise Refused("This private key cannot be read. It must be in PEM format.") from None
    mine = [c for c in certs if _spki(c.public_key()) == _spki(key.public_key())]
    if not mine:
        raise Refused("The certificate and the private key do not belong together.")
    leaf = mine[0]
    if leaf.not_valid_after_utc <= dt.datetime.now(dt.timezone.utc):
        raise Refused("This certificate has expired.")
    ordered = [leaf, *[c for c in chain_of(leaf, certs) if not is_root(c)]]
    return "".join(pem(c) for c in ordered), key_pem(key), leaf.not_valid_after_utc
