import datetime as dt

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from itfactory import pki

name = lambda t: x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, t)])  # noqa: E731
NOW = dt.datetime.now(dt.timezone.utc)


class CA:
    def __init__(self, title, parent=None):
        self.key = ec.generate_private_key(ec.SECP256R1())
        issuer, key = (parent.cert.subject, parent.key) if parent else (name(title), self.key)
        self.cert = (x509.CertificateBuilder().subject_name(name(title)).issuer_name(issuer).public_key(self.key.public_key()).serial_number(x509.random_serial_number())
                     .not_valid_before(NOW).not_valid_after(NOW + dt.timedelta(days=900)).add_extension(x509.BasicConstraints(True, None), True).sign(key, hashes.SHA256()))
        self.pem = pki.pem(self.cert)

    def sign(self, csr_pem, days=90):
        csr = pki.read_request(csr_pem)
        b = (x509.CertificateBuilder().subject_name(csr.subject).issuer_name(self.cert.subject).public_key(csr.public_key()).serial_number(x509.random_serial_number())
             .not_valid_before(NOW - dt.timedelta(days=100)).not_valid_after(NOW + dt.timedelta(days=days)))
        for e in csr.extensions:
            b = b.add_extension(e.value, e.critical)
        return b.sign(self.key, hashes.SHA256())


@pytest.fixture
def cas(admin):
    root = CA("Test Root CA")
    sub = CA("Test Sub CA", root)
    for x in (root, sub):
        assert admin.post("/api/certs", files={"file": ("ca.crt", x.pem)}, data={"kind": "CA"}).status_code == 200
    return root, sub


def ask(who, **more):
    r = who.post("/api/requests", json={"type": "server", "name": "web01.lab.test", "aliases": ["www.lab.test"], "ips": ["10.0.0.1", "fd00::1"], "kind": "Linux", **more})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_the_whole_way(admin, user, carol, cas):
    root, sub = cas
    i = ask(user)
    csr = admin.post(f"/api/requests/{i}/csr").json()["value"]
    cn, dns, ips = pki.names_of(pki.read_request(csr))
    assert cn == "web01.lab.test" and dns == ["web01.lab.test", "www.lab.test"] and ips == ["10.0.0.1", "fd00::1"]
    r = admin.post(f"/api/requests/{i}/issue", files={"file": ("x.cer", sub.sign(csr).public_bytes(serialization.Encoding.DER))})
    assert r.status_code == 200 and r.json()["missing"] == []
    c = next(x for x in carol.state()["certs"] if x["name"] == "web01.lab.test")
    get = lambda part: carol.get(f"/api/certs/{c['id']}/files/{part}").json()["value"].count("BEGIN CERTIFICATE")
    assert [get(p) for p in ("cert", "full", "root", "chain")] == [1, 3, 1, 2]
    key = serialization.load_pem_private_key(user.post(f"/api/requests/{i}/key").json()["value"].encode(), None)
    assert pki._spki(key.public_key()) == pki._spki(pki.read_request(csr).public_key())


def test_the_key_is_only_for_the_person_who_asked(admin, user, carol, cas):
    i = ask(user)
    assert admin.post(f"/api/requests/{i}/key").status_code == 404 and carol.post(f"/api/requests/{i}/key").status_code == 404
    assert carol.post(f"/api/requests/{i}/csr").status_code == 404 and carol.state()["reqs"] == []


def test_a_certificate_for_another_key_is_refused(admin, user, cas):
    i, j = ask(user), ask(user, name="other.lab.test")
    other = cas[1].sign(admin.post(f"/api/requests/{j}/csr").json()["value"])
    assert admin.post(f"/api/requests/{i}/issue", files={"file": ("x.cer", pki.pem(other))}).status_code == 400


def test_an_expired_certificate_is_refused(admin, user, cas):
    i = ask(user)
    old = cas[1].sign(admin.post(f"/api/requests/{i}/csr").json()["value"], days=-1)
    assert admin.post(f"/api/requests/{i}/issue", files={"file": ("x.cer", pki.pem(old))}).status_code == 400


def test_a_request_is_answered_once(admin, user, cas):
    i = ask(user)
    assert admin.post(f"/api/requests/{i}/reject", json={"reason": "No"}).status_code == 200
    assert admin.post(f"/api/requests/{i}/reject", json={"reason": "No"}).status_code == 409
    assert user.state()["reqs"][0]["reason"] == "No"


def test_pasted_request_with_extra_names_is_pointed_out(admin, user):
    _, csr = pki.make_request("server", "web01.lab.test", ["www.lab.test", "bank.example.com"], [])
    i = ask(user, csr=csr)
    assert admin.get(f"/api/requests/{i}/names").json()["extra"] == ["bank.example.com"]
    assert user.post("/api/requests", json={"type": "server", "name": "x.lab.test", "kind": "Linux", "csr": "nope"}).status_code == 400


def test_names_are_checked(user):
    for bad in ({"name": "noname"}, {"aliases": ["a b"]}, {"ips": ["1.2.3"]}, {"type": "x"}):
        assert user.post("/api/requests", json={"type": "server", "name": "web01.lab.test", "kind": "Linux", **bad}).status_code == 400


def test_hidden_certificates(admin, user, cas):
    key = pki.ssh_key  # noqa: F841
    cert, _, _ = pki.self_signed("hidden.lab.test")
    admin.post("/api/certs", files={"file": ("h.crt", cert)}, data={"kind": "Other", "hidden": "true"})
    c = next(x for x in admin.state()["certs"] if x["name"] == "hidden.lab.test")
    assert "hidden.lab.test" not in user.get("/api/state").text and user.get(f"/api/certs/{c['id']}/files/cert").status_code == 404


def test_incomplete_chain_is_explained(admin, user):
    root = CA("Test Root CA")
    sub = CA("Test Sub CA", root)
    i = ask(user)
    admin.post(f"/api/requests/{i}/issue", files={"file": ("x.cer", pki.pem(sub.sign(admin.post(f"/api/requests/{i}/csr").json()["value"])))})
    c = user.state()["certs"][0]["id"]
    assert user.get(f"/api/certs/{c}/files/cert").status_code == 200 and "not published" in user.get(f"/api/certs/{c}/files/full").json()["error"]


def test_https_certificate_of_itfactory(admin):
    cert, key, _ = pki.self_signed("it-factory.test")
    _, other, _ = pki.self_signed("it-factory.test")
    send = lambda k: admin.post("/api/general", data={"name": "Vault", "mode": "https", "http": "80", "https": "443", "cert": "own"}, files={"cert_file": ("c.pem", cert), "key_file": ("k.pem", k)})
    assert send(other).status_code == 400 and send(key).status_code == 200
    assert admin.state()["app"] == "Vault"
