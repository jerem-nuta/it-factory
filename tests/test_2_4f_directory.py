"""2.4f: Test connection of a directory, and its line in the list of directories, answer again.

`directory.test` zipped its four steps with three lists of results, `strict=True` (2.2), so as soon as a directory had a server
both POST /api/dirs/test and GET /api/dirs/{id}/status ended in a 500 (Jerem's first install, 18 December 12:56:
"ValueError: zip() argument 2 is shorter than argument 1"). The tests of 2.2 against Samba signed in and read groups, but never
pressed Test connection. Here the servers are played; test_2_2_ad_samba.py presses it on a real Samba AD when one is given.

And the certificate check of a directory is the one of every other call: a published sub CA is enough (13:02, below).
"""

import contextlib
import datetime as dt
import socket
import ssl
import threading
from types import SimpleNamespace

import pytest
from conftest import DIR
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from itfactory import crypto, db, directory
from itfactory.tables import Directory

AD_BODY = {"id": DIR, "name": "lab.test", "type": "Active Directory", "servers": ["dc1.lab.test", "dc2.lab.test"], "enc": "LDAPS",
           "user": "svc-it-factory@lab.test", "password": "played"}


class _Conn:
    def unbind(self):
        return True


@pytest.fixture
def played(monkeypatch):
    """Two domain controllers that answer, trust, sign in and find people and groups."""
    tried = []

    def _open(d, host, port, user, password, write=False):
        tried.append((host, port))
        return _Conn()

    @contextlib.contextmanager
    def _service(d, **kw):
        yield _Conn()

    monkeypatch.setattr(directory, "_open", _open)
    monkeypatch.setattr(directory, "service", _service)
    monkeypatch.setattr(directory, "_search", lambda conn, base, query, attributes, **kw: [{"type": "searchResEntry"}] * (3 if "person" in query.lower() else 2))
    return tried


def test_test_connection_gives_its_four_steps(admin, played):
    r = admin.post("/api/dirs/test", json=AD_BODY)
    assert r.status_code == 200, r.text
    steps = r.json()["steps"]
    assert [x["t"] for x in steps] == ["Reach every server", "Check their certificates", "Sign in with the service account", "Find users and groups"]
    assert [x["ok"] for x in steps] == [True, True, True, True] and steps[0]["s"] == "Passed"
    assert played == [("dc1.lab.test", 636), ("dc2.lab.test", 636)]


def test_a_refused_certificate_is_said_not_a_500(admin, monkeypatch):
    def _open(d, host, port, user, password, write=False):
        raise directory.LDAPCertificateError("certificate verify failed: unable to get local issuer certificate")

    monkeypatch.setattr(directory, "_open", _open)
    steps = admin.post("/api/dirs/test", json=AD_BODY).json()["steps"]
    assert steps[1]["ok"] is False and "dc1.lab.test: its certificate is not signed by a trusted CA" in steps[1]["s"]
    assert steps[3]["ok"] is None  # nothing to search without a server that signed in


def test_the_line_in_the_list_of_directories(admin, played):
    with db.session() as s:
        d = s.get(Directory, DIR)
        d.config = {"servers": ["dc1.lab.test"], "enc": "LDAPS", "user": "svc-it-factory@lab.test"}
        s.commit()
        r = admin.get(f"/api/dirs/{DIR}/status")
        assert r.json() == {"status": "Type the service account and its password"}  # 2.5c: saved without its password
        d.secret = crypto.box().seal("played", f"directory:{DIR}")
        s.commit()
    r = admin.get(f"/api/dirs/{DIR}/status")
    assert r.status_code == 200, r.text
    assert r.json() == {"status": "The server answers"}


# ---------- 13:02: "adds01.emeagso2026.local: its certificate is not signed by a trusted CA", with its sub CA published

def _cert(name, key, issuer, issuer_key, ca):
    now = dt.datetime.now(dt.UTC)
    b = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)]))
         .issuer_name(issuer.subject if issuer else x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)]))
         .public_key(key.public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(now - dt.timedelta(days=1)).not_valid_after(now + dt.timedelta(days=30))
         .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
         .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False))
    if issuer:
        b = b.add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(issuer_key.public_key()), critical=False)
    if ca:
        b = b.add_extension(x509.KeyUsage(True, False, False, False, False, True, True, False, False), critical=True)
    else:
        b = (b.add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]), critical=False)
             .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False))
    return b.sign(issuer_key or key, hashes.SHA256())


def _pem(cert):
    return cert.public_bytes(serialization.Encoding.PEM).decode()


def _exactly(s, n):
    out = b""
    while len(out) < n:
        got = s.recv(n - len(out))
        if not got:
            return b""
        out += got
    return out


def _message(s):
    """One LDAP message: its id, and the tag of its operation."""
    head = _exactly(s, 2)
    if not head:
        return None
    size = head[1] if head[1] < 0x80 else int.from_bytes(_exactly(s, head[1] & 0x7F), "big")
    body = _exactly(s, size)
    return body[2:2 + body[1]], body[2 + body[1]]


def _answer(mid, op):
    inner = bytes([2, len(mid)]) + mid + op
    return bytes([0x30, len(inner)]) + inner


BIND_OK = bytes([0x61, 7, 0x0A, 1, 0, 4, 0, 4, 0])
STARTTLS_OK = bytes([0x78, 31, 0x0A, 1, 0, 4, 0, 4, 0, 0x8A, 22]) + b"1.3.6.1.4.1.1466.20037"


class _Ldaps:
    """A domain controller on 127.0.0.1 that sends its certificate and the sub CA, as AD does, and says yes to any bind."""

    def __init__(self, certfile, keyfile, starttls):
        self.ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.ctx.load_cert_chain(certfile, keyfile)
        self.starttls, self.sock = starttls, socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            try:
                raw, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._one, args=(raw,), daemon=True).start()

    def _one(self, raw):
        with contextlib.suppress(OSError, ssl.SSLError), raw:
            if self.starttls:
                got = _message(raw)
                if not got or got[1] != 0x77:
                    return
                raw.sendall(_answer(got[0], STARTTLS_OK))
            s = self.ctx.wrap_socket(raw, server_side=True)
            while (got := _message(s)) and got[1] == 0x60:
                s.sendall(_answer(got[0], BIND_OK))


@pytest.fixture
def lab(tmp_path):
    """The two levels of an AD CS lab: ROOTCA-CA signs the sub CA, which signs the certificate of the domain controller."""
    root_key, sub_key, dc_key = (ec.generate_private_key(ec.SECP256R1()) for _ in range(3))
    root = _cert("ROOTCA-CA", root_key, None, None, True)
    sub = _cert("lab-SUBCA2026-CA", sub_key, root, root_key, True)
    (tmp_path / "dc.key").write_bytes(dc_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                           serialization.NoEncryption()))
    started = []

    def server(name="localhost", starttls=False):
        (tmp_path / "dc.pem").write_text(_pem(_cert(name, dc_key, sub, sub_key, False)) + _pem(sub))
        started.append(_Ldaps(tmp_path / "dc.pem", tmp_path / "dc.key", starttls))
        return started[-1].port

    yield SimpleNamespace(root=_pem(root), sub=_pem(sub), server=server)
    for x in started:
        x.sock.close()


def _dir(port, cas, enc="LDAPS"):
    """A directory as sign-in builds it: its own CA field empty, then the CAs published in IT Factory."""
    return directory.Directory(DIR, "lab.test", directory.AD, {"servers": [f"localhost:{port}"], "enc": enc,
                                                               "user": "svc-it-factory@lab.test"}, "played", cas)


def test_a_published_sub_ca_is_enough_for_a_directory(lab):
    """Jerem's lab: Trust the CA of a server published the sub CA that adds01 sends, and its root is not published."""
    with directory.service(_dir(lab.server(), lab.sub)) as conn:
        assert conn.bound
    with directory.service(_dir(lab.server(starttls=True), lab.sub, "StartTLS")) as conn:
        assert conn.bound
    with directory.service(_dir(lab.server(), lab.sub + lab.root)) as conn:  # with its root too, as before
        assert conn.bound


def test_the_directory_still_checks_the_ca_and_the_name(lab):
    with pytest.raises(directory.DirectoryProblem, match="^localhost: its certificate is not signed by a trusted CA$"):
        with directory.service(_dir(lab.server(), "")):
            pass
    with pytest.raises(directory.DirectoryProblem, match="^localhost: its certificate is for another name$"):
        with directory.service(_dir(lab.server("dc9.other.test"), lab.sub)):
            pass


def test_a_database_asks_for_its_root_ca():
    """PostgreSQL (libpq) cannot stop at a sub CA as web.tls and the directory do: moving the database asks for the root CA."""
    from itfactory import dbmove
    assert "Publish its root CA" in dbmove._explain(Exception("SSL error: certificate verify failed"))
