"""2.6f (Jerem, 22 December 2026, 06:51): a server called by its address, its certificate checked for a name of it.

His NDB answers on its address with a certificate that names only its server: "we may sometimes needs to use the ip and not fqdn".
"""

import datetime as dt
import http.server
import ssl
import threading

import httpx
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from conftest import audit
from itfactory import db, web


def _cert(name, key, issuer, issuer_key, ca, sans=()):
    now = dt.datetime.now(dt.timezone.utc)
    b = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])).issuer_name(issuer).public_key(key.public_key())
         .serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(days=1)).not_valid_after(now + dt.timedelta(days=365))
         .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True))
    if sans:
        b = b.add_extension(x509.SubjectAlternativeName(list(sans)), critical=False)
    return b.sign(issuer_key, hashes.SHA256())


def _serve(tmp_path, monkeypatch, name):
    """An HTTPS server on 127.0.0.1 whose certificate, signed by LAB-CA, names one server only."""
    ck, lk = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())
    ca = _cert("LAB-CA", ck, x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "LAB-CA")]), ck, True)
    leaf = _cert(name, lk, ca.subject, ck, False, [x509.DNSName(name)])
    pem = lambda c: c.public_bytes(serialization.Encoding.PEM)  # noqa: E731
    (tmp_path / "chain.pem").write_bytes(pem(leaf) + pem(ca))
    (tmp_path / "key.pem").write_bytes(lk.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"[]")

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(tmp_path / "chain.pem", tmp_path / "key.pem")
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(web, "check_target", lambda url: None)  # 127.0.0.1 is refused by default
    return srv, {"address": f"127.0.0.1:{srv.server_address[1]}", "ca": pem(ca).decode()}


@pytest.fixture
def ndb_by_address(tmp_path, monkeypatch):
    srv, out = _serve(tmp_path, monkeypatch, "ndb01.lab.test")
    yield out
    srv.shutdown()
    web.NAMES = {}


def test_a_wildcard_certificate_is_checked_for_a_name_of_its_domain(tmp_path, monkeypatch, admin):
    """His NDB: its own certificate, *.nutanix.local, published in Certificates (07:09), called by its address."""
    srv, x = _serve(tmp_path, monkeypatch, "*.nutanix.local")
    try:
        assert admin.post("/api/certificates/trust", json={"pem": x["ca"], "source": x["address"]}).status_code == 200
        r = admin.post("/api/certificates/inspect", json={"address": x["address"]}).json()
        assert (r["trusted"], r["could"]) == (False, ["*.nutanix.local"])
        assert admin.post("/api/certificates/names", json={"address": x["address"], "name": "*.nutanix.local"}).status_code == 200
        assert admin.post("/api/certificates/inspect", json={"address": x["address"]}).json()["trusted"] is True
        assert _call(x["address"]) == 200
    finally:
        srv.shutdown()
        web.NAMES = {}


def _call(address):
    with db.session() as s:
        cas = web.published_cas(s)
    with web.client(cas, timeout=5) as c:
        return c.get(f"https://{address}/era/v0.9/clusters").status_code


def test_an_address_is_checked_for_the_name_its_certificate_has(ndb_by_address, admin, user):
    a = ndb_by_address["address"]
    assert admin.post("/api/certificates/trust", json={"pem": ndb_by_address["ca"], "source": a}).status_code == 200
    r = admin.post("/api/certificates/inspect", json={"address": a}).json()
    assert (r["trusted"], r["why"], r["could"], r["named"]) == (False, "Its certificate is for another name.", ["ndb01.lab.test"], "")
    with pytest.raises(httpx.ConnectError):  # every call refuses it, as before
        _call(a)
    assert user.post("/api/certificates/names", json={"address": a, "name": "ndb01.lab.test"}).status_code == 403
    bad = admin.post("/api/certificates/names", json={"address": a, "name": "other.lab.test"})
    assert bad.status_code == 400 and bad.json()["error"] == "Its certificate is not trusted for other.lab.test. It names ndb01.lab.test."
    assert admin.post("/api/certificates/names", json={"address": a, "name": "NDB01.lab.test."}).json()["name"] == "ndb01.lab.test"
    assert any("Certificate name set 127.0.0.1 its certificate checked for ndb01.lab.test" in x for x in audit())
    r = admin.post("/api/certificates/inspect", json={"address": a}).json()
    assert (r["trusted"], r["named"]) == (True, "ndb01.lab.test")
    assert _call(a) == 200  # the call goes to the address, its certificate checked for the name
    assert admin.get("/api/certificates/names").json() == {"names": [{"address": "127.0.0.1", "name": "ndb01.lab.test"}]}
    assert admin.delete("/api/certificates/names/127.0.0.1").status_code == 200
    with pytest.raises(httpx.ConnectError):
        _call(a)
    assert any("Certificate name removed 127.0.0.1 was checked for ndb01.lab.test" in x for x in audit())


def test_a_name_is_set_only_when_its_ca_is_trusted(ndb_by_address, admin):
    a = ndb_by_address["address"]
    r = admin.post("/api/certificates/inspect", json={"address": a}).json()
    assert r["trusted"] is False and r["could"] == []  # its CA is not published: the CA first
    assert admin.post("/api/certificates/names", json={"address": a, "name": "ndb01.lab.test"}).status_code == 400


# ---------- First start: an account of the vault, and an address typed as the name (Jerem, 22 December 2026, 06:40 and 06:51)

def test_first_start_reads_an_ndb_with_an_account_of_the_vault_and_by_its_address(admin, monkeypatch):
    import test_2_6c_first_start as fs
    from sqlalchemy import select

    from itfactory.tables import Account, Element, Server
    import httpx

    from itfactory import ndb
    seen = []

    def fetch(c, base, path, auth):  # the stand-in of test_2_6c_first_start: only itf-ndb-read with its password opens it
        seen.append(base + path)
        if auth._auth_header != httpx.BasicAuth("itf-ndb-read", fs.NDB_PW)._auth_header:
            return 401, {}
        plain = path.partition("?")[0]
        return 200, fs.n25.ANSWERS[next(k for k, p in ndb.PATHS.items() if p.partition("?")[0] == plain)]
    monkeypatch.setattr(ndb, "fetch", fetch)
    monkeypatch.setattr(web, "check_target", lambda url: None)
    acc = admin.post("/api/accounts", json={"name": "itf-ndb-read", "desc": "NDB, read", "passwords": {"": fs.NDB_PW}}).json()["id"]
    asks = admin.post("/api/accounts", json={"name": "itf-ndb-ask", "desc": "needs an approval", "approval": {"by": "", "max": 4}, "passwords": {"": "x-Passw0rd-1"}}).json()["id"]
    body = {"fqdn": "10.0.0.70", "env": "Production", "acc": acc, "add": True}
    assert admin.post("/api/first-start/ndb", json={**body, "acc": ""}).json()["error"] == "Type the user name and the password, or choose an account of the vault."
    r = admin.post("/api/first-start/ndb", json={**body, "acc": asks})
    assert r.status_code == 409 and "needs an approval" in r.json()["error"]
    r = admin.post("/api/first-start/ndb", json=body)
    assert r.status_code == 200 and r.json()["ok"], r.text
    assert all(u.startswith("https://10.0.0.70/") for u in seen)
    with db.session() as s:
        x = s.scalar(select(Element).where(Element.kind == "Database service"))
        assert (x.name, x.fqdns, x.ips, x.meta["ndb"]["acc"]) == ("10.0.0.70", [], ["10.0.0.70"], acc)  # named by its whole address, not "10"
        assert s.query(Account).count() == 2  # no third account: the one of the vault
        assert s.scalar(select(Server).where(Server.f == "10.0.0.70")) is not None
