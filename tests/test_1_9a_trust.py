"""1.9a: trust the CA of a server. IT Factory reads the certificates a server sends, says whether it trusts it, and publishes its CA when an admin asks."""

import datetime as dt
import ipaddress
import socket
import ssl
import threading

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from conftest import audit
from itfactory import web


def _cert(name, key, issuer, issuer_key, ca, sans=()):
    now = dt.datetime.now(dt.timezone.utc)
    b = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)]))
         .issuer_name(issuer).public_key(key.public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(now - dt.timedelta(days=1)).not_valid_after(now + dt.timedelta(days=365))
         .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True))
    if sans:
        b = b.add_extension(x509.SubjectAlternativeName(list(sans)), critical=False)
    return b.sign(issuer_key, hashes.SHA256())


@pytest.fixture
def lab_server(tmp_path, monkeypatch):
    """A TLS server on 127.0.0.1 with a certificate of a lab PKI: ROOTCA, then SUBCA2026, then the server. It sends the server and SUBCA2026."""
    rk, sk, lk = (ec.generate_private_key(ec.SECP256R1()) for _ in range(3))
    root_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "ROOTCA")])
    root = _cert("ROOTCA", rk, root_name, rk, True)
    sub = _cert("SUBCA2026", sk, root.subject, rk, True)
    leaf = _cert("prism.lab.test", lk, sub.subject, sk, False, [x509.DNSName("prism.lab.test"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))])
    pem = lambda c: c.public_bytes(serialization.Encoding.PEM)  # noqa: E731
    (tmp_path / "chain.pem").write_bytes(pem(leaf) + pem(sub))
    (tmp_path / "key.pem").write_bytes(lk.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(tmp_path / "chain.pem", tmp_path / "key.pem")
    srv = socket.create_server(("127.0.0.1", 0))
    stop = threading.Event()

    def serve():
        srv.settimeout(0.2)
        while not stop.is_set():
            try:
                conn, _ = srv.accept()
            except OSError:
                continue
            try:
                with ctx.wrap_socket(conn, server_side=True) as tls:
                    tls.recv(1)
            except (OSError, ssl.SSLError):
                pass
    threading.Thread(target=serve, daemon=True).start()
    monkeypatch.setattr(web, "check_target", lambda url: None)  # 127.0.0.1 is refused by default: only this server reaches it
    yield {"address": f"127.0.0.1:{srv.getsockname()[1]}", "root": pem(root).decode(), "sub": pem(sub).decode(), "leaf": pem(leaf).decode()}
    stop.set()
    srv.close()


def test_read_a_server_then_trust_its_ca(admin, user, lab_server):
    assert user.post("/api/certificates/inspect", json={"address": lab_server["address"]}).status_code == 403
    r = admin.post("/api/certificates/inspect", json={"address": "https://" + lab_server["address"] + "/console"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert not d["trusted"] and "trusted CA" in d["why"]
    assert [x["name"] for x in d["certs"]] == ["prism.lab.test", "SUBCA2026"]
    assert d["certs"][1]["ca"] and not d["certs"][0]["ca"] and d["certs"][0]["pem"] == "" and "127.0.0.1" in d["certs"][0]["names"]
    assert d["missing"] == "CN=ROOTCA" and not d["ownSigned"]

    # a server's own certificate is never trusted this way
    assert "not a certificate authority" in admin.post("/api/certificates/trust", json={"pem": lab_server["leaf"]}).json()["error"]
    assert user.post("/api/certificates/trust", json={"pem": d["certs"][1]["pem"]}).status_code == 403
    r = admin.post("/api/certificates/trust", json={"pem": d["certs"][1]["pem"], "source": lab_server["address"]})
    assert r.status_code == 200 and r.json()["names"] == ["SUBCA2026"], r.text
    assert admin.post("/api/certificates/trust", json={"pem": d["certs"][1]["pem"]}).status_code == 409

    d = admin.post("/api/certificates/inspect", json={"address": lab_server["address"]}).json()
    assert d["trusted"] and d["why"] == "" and d["certs"][1]["published"] and d["missing"] == ""
    assert any(c["name"] == "SUBCA2026" and c["kind"] == "CA" for c in admin.state()["certs"])
    log = "\n".join(audit())
    assert "Certificates of a server read" in log and "Certificate published SUBCA2026 read from 127.0.0.1" in log and "SHA-256" in log


def test_addresses_that_cannot_be_read(admin, monkeypatch):
    # the same outgoing rules as every other call: loopback is refused
    assert "may call" in admin.post("/api/certificates/inspect", json={"address": "127.0.0.1:9440"}).json()["error"]
    monkeypatch.setattr(web, "check_target", lambda url: None)
    assert "cannot be reached" in admin.post("/api/certificates/inspect", json={"address": "127.0.0.1:1"}).json()["error"]
    assert admin.post("/api/certificates/inspect", json={"address": "https://:9440"}).status_code in (400, 422)
