"""2.5c: the CA of a vCenter, read on the vCenter itself (Jerem, 18 December 17:42: "IT Factory does not trust vcenter.emeagso2026.local:443 yet ...
The server does not send the certificate authority that signed the last certificate"). Nothing is trusted until an admin presses Trust it."""

import datetime as dt
import http.server
import io
import ipaddress
import ssl
import threading
import zipfile

import pytest
from conftest import audit
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from itfactory import web
from itfactory.routes import certificates

PEM = serialization.Encoding.PEM


def name(cn, o="vcenter.lab.test", ou="VMware Engineering"):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn), x509.NameAttribute(NameOID.DOMAIN_COMPONENT, "vsphere"), x509.NameAttribute(NameOID.DOMAIN_COMPONENT, "local"),
                      x509.NameAttribute(NameOID.ORGANIZATION_NAME, o), x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, ou)])


def cert(subject, key, issuer, issuer_key, ca, sans=()):
    now = dt.datetime.now(dt.timezone.utc)
    b = (x509.CertificateBuilder().subject_name(subject).issuer_name(issuer).public_key(key.public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(now - dt.timedelta(days=1)).not_valid_after(now + dt.timedelta(days=3650)).add_extension(x509.BasicConstraints(ca=ca, path_length=0 if ca else None), critical=True))
    if sans:
        b = b.add_extension(x509.SubjectAlternativeName(list(sans)), critical=False)
    return b.sign(issuer_key, hashes.SHA256())


@pytest.fixture
def vcenter(tmp_path, monkeypatch):
    """A vCenter: it sends its own certificate only, signed by its CA, and gives that CA in a zip, as vSphere 8 does: lin, mac and win, with the revocation lists."""
    ck, lk, other = (rsa.generate_private_key(65537, 2048) for _ in range(3))
    ca = cert(name("CA"), ck, name("CA"), ck, True)
    leaf = cert(name("vcenter.lab.test"), lk, name("CA"), ck, False, [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))])
    liar = cert(name("CA"), other, name("CA"), other, True)  # the same name, another key
    now = dt.datetime.now(dt.timezone.utc)
    crl = x509.CertificateRevocationListBuilder().issuer_name(name("CA")).last_update(now).next_update(now + dt.timedelta(days=30)).sign(ck, hashes.SHA256())
    web_ = {"zip": None, "asked": [], "ca": ca.public_bytes(PEM).decode(), "fp": ca.fingerprint(hashes.SHA256()).hex(":").upper()}

    def packed(*certs):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for os_, end in (("lin", ""), ("mac", ""), ("win", ".crt")):
                z.writestr(f"certs/{os_}/4b63d11d.r0{'.crl' if end else ''}", crl.public_bytes(PEM))
                for i, x in enumerate(certs):
                    z.writestr(f"certs/{os_}/4b63d11d.{i}{end}", x.public_bytes(PEM))
        return out.getvalue()
    web_ |= {"zip": packed(liar, ca), "only_liar": packed(liar), "liar": liar}
    (tmp_path / "leaf.pem").write_bytes(leaf.public_bytes(PEM))
    (tmp_path / "key.pem").write_bytes(lk.private_bytes(PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))

    class Answer(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            web_["asked"].append(self.path)
            body = web_["zip"] if self.path == "/certs/download.zip" else None
            self.send_response(200 if body is not None else 404)
            self.end_headers()
            self.wfile.write(body or b"")

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Answer)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(tmp_path / "leaf.pem", tmp_path / "key.pem")
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True, do_handshake_on_connect=False)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(web, "check_target", lambda url: None)
    yield web_ | {"at": f"127.0.0.1:{srv.server_address[1]}", "set": lambda z: web_.update(zip=z)}
    srv.shutdown()


def look(admin, at):
    r = admin.post("/api/certificates/inspect", json={"address": at})
    assert r.status_code == 200, r.text
    return r.json()


def test_the_ca_is_found_shown_and_trusted_on_one_press(admin, vcenter):
    d = look(admin, vcenter["at"])
    assert not d["trusted"] and "OU=VMware Engineering" in d["missing"]
    f = d["found"]  # the one whose key signed the certificate, not the other one of the same name
    assert (f["fp"], f["pem"], f["name"], f["ca"], f["published"]) == (vcenter["fp"], vcenter["ca"], "CA of vcenter.lab.test", True, False)
    assert f["at"] == f"https://{vcenter['at']}/certs/download.zip" and not [c for c in admin.state()["certs"] if c["kind"] == "CA"]  # shown, not trusted
    r = admin.post("/api/certificates/trust", json={"pem": f["pem"], "source": f["at"]})
    assert r.status_code == 200 and r.json()["names"] == ["CA of vcenter.lab.test"], r.text
    d = look(admin, vcenter["at"])
    assert d["trusted"] and d["found"] is None and d["missing"] == ""
    assert vcenter["asked"] == ["/certs/download.zip"]  # asked once: a server that is trusted is not asked
    assert any(f"Certificate published CA of vcenter.lab.test read from https://{vcenter['at']}/certs/download.zip, SHA-256 {vcenter['fp']}" in x for x in audit())


@pytest.mark.parametrize("what", ["nothing", "not a zip", "another key", "too large", "a bomb"])
def test_what_is_not_its_ca_is_not_offered(admin, vcenter, what, monkeypatch):
    if what == "too large":
        monkeypatch.setattr(certificates, "ZIP_MAX", 100)
    if what == "a bomb":
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("certs/lin/0.0", b"\0" * 5_000_000)
        vcenter["set"](out.getvalue())
    if what in ("nothing", "not a zip", "another key"):
        vcenter["set"]({"nothing": None, "not a zip": b"<html>Sign in</html>", "another key": vcenter["only_liar"]}[what])
    d = look(admin, vcenter["at"])
    assert not d["trusted"] and d["found"] is None and d["missing"]
