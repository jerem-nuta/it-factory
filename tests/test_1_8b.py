"""1.8b: the address of IT Factory (its FQDN) changed in General settings."""
import pytest
from cryptography import x509
from conftest import audit, sql

from itfactory import config, pki, serve
from itfactory.routes.settings import covers


@pytest.fixture
def host():
    """Puts the name of the test server back after each test: it is a setting of the whole process."""
    old = config.HOST
    yield old
    config.HOST = old


def cert_names(admin) -> list[str]:
    pem = sql("SELECT value FROM setting WHERE key = 'tls'")[0][0]["cert"]
    return pki.names_of(x509.load_pem_x509_certificates(pem.encode())[0])[1]


def test_change_the_address(admin, user, host):
    url = "/api/general/host"
    assert user.put(url, json={"name": "vault.emeagso2026.local"}).status_code == 403
    for bad in ("not a name", "vault", host):
        r = admin.put(url, json={"name": bad})
        assert r.status_code == 400, bad
    r = admin.put(url, json={"name": "Vault.EMEAGSO2026.local."})
    assert r.status_code == 200, r.text
    assert r.json()["host"] == "vault.emeagso2026.local" and r.json()["old"] == host and r.json()["own_ok"] is True
    assert config.HOST == "vault.emeagso2026.local" and admin.state()["web"]["host"] == "vault.emeagso2026.local"
    assert "vault.emeagso2026.local" in cert_names(admin)  # a self-signed certificate made for the new name
    assert any("Name of IT Factory changed" in x and f"{host} → vault.emeagso2026.local" in x for x in audit())
    # IT Factory starting again keeps the name from the settings, whatever ITFACTORY_HOST says
    config.HOST = host
    serve.prepare()
    assert config.HOST == "vault.emeagso2026.local"


def test_your_own_certificate_is_kept_with_a_warning(admin, host):
    cert, key, _ = pki.self_signed("it-factory.test")
    r = admin.post("/api/general", data={"name": "IT Factory", "mode": "https", "http": "80", "https": "443", "cert": "own"}, files={"cert_file": ("c.pem", cert), "key_file": ("k.pem", key)})
    assert r.status_code == 200, r.text
    r = admin.put("/api/general/host", json={"name": "vault.emeagso2026.local"})
    assert r.status_code == 200 and r.json()["own_ok"] is False
    assert cert_names(admin)[0] == "it-factory.test"  # kept: browsers warn until one for the new name is installed
    assert covers(cert, "it-factory.test") and not covers(cert, "vault.emeagso2026.local")
    wild, _, _ = pki.self_signed("*.emeagso2026.local")
    assert covers(wild, "vault.emeagso2026.local") and not covers(wild, "a.b.emeagso2026.local")
