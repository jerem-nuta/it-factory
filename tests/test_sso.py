"""Sign-in through a provider such as Authentik. The provider is played by the tests themselves."""

import base64
import datetime as dt
import json
import re
import time
import zlib
from urllib.parse import parse_qs, unquote, urlsplit

import httpx
import jwt
import pytest
from conftest import Browser, audit, sql
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from onelogin.saml2.utils import OneLogin_Saml2_Utils
from itfactory import crypto, db, pki, sso, web
from itfactory.tables import Directory, GroupRight

S, O, HOST = "5" * 16, "0" * 16, "https://it-factory.test"
IDP, AUDIENCE = "https://auth.lab.test", f"{HOST}/sso/{S}"


def make_pair():
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    key = rsa.generate_private_key(65537, 2048)
    now = dt.datetime.now(dt.timezone.utc)
    n = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "idp")])
    cert = x509.CertificateBuilder().subject_name(n).issuer_name(n).public_key(key.public_key()).serial_number(1).not_valid_before(now).not_valid_after(now + dt.timedelta(days=9)).sign(key, hashes.SHA256())
    return pki.key_pem(key), pki.pem(cert), key


KEY, CERT, RSA = make_pair()
OTHER_KEY, OTHER_CERT, OTHER_RSA = make_pair()
bare = lambda pem: "".join(x for x in pem.split("\n") if "-----" not in x)  # noqa: E731


@pytest.fixture(autouse=True)
def providers(fresh):
    with db.session() as s:
        s.add(Directory(id=S, name="Authentik", type="SAML", config={"idp": {"entityId": IDP, "sso": IDP + "/saml/", "certs": [bare(CERT)]}}))
        s.add(Directory(id=O, name="Authentik OIDC", type="OpenID Connect", config={"issuer": IDP + "/o/sb/", "client_id": "itfactory"}, secret=crypto.box().seal("client-secret", f"directory:{O}")))
        s.flush()
        s.add_all([GroupRight(dir_id=S, name="vault-admins", right="Admin"), GroupRight(dir_id=S, name="vault-users", right="User"), GroupRight(dir_id=O, name="vault-users", right="User")])
        s.commit()


def message(r):
    found = re.search(r'itfactory_message="?([^;"]*)', "; ".join(r.headers.get_list("set-cookie")))
    return unquote(found[1]) if found and r.headers["location"] == "/#Login" else ""


# ---------- SAML

def begin(b):
    r = b.get(f"/sso/{S}/start", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith(IDP + "/saml/?")
    q = parse_qs(urlsplit(r.headers["location"]).query)
    xml = zlib.decompress(base64.b64decode(q["SAMLRequest"][0]), -15).decode()
    assert f'AssertionConsumerServiceURL="{HOST}/sso/{S}/acs"' in xml and f">{AUDIENCE}</saml:Issuer>" in xml
    return re.search(r'ID="([^"]+)"', xml)[1], q["RelayState"][0]


def answer(request_id, groups=("vault-users",), user="Zoe", key=KEY, cert=CERT, audience=AUDIENCE, minutes=5, sign="assertion", recipient=f"{HOST}/sso/{S}/acs"):
    t = lambda m: (dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=m)).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    attrs = "".join(f'<saml:Attribute Name="{n}" NameFormat="urn:oasis:names:tc:SAML:2.0:attrname-format:uri">' + "".join(f"<saml:AttributeValue>{v}</saml:AttributeValue>" for v in vs) + "</saml:Attribute>"
                    for n, vs in (("http://schemas.goauthentik.io/2021/02/saml/username", [user]), ("http://schemas.xmlsoap.org/claims/Group", groups), ("http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name", ["Zoé Test"])) if vs)
    assertion = f'''<saml:Assertion xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion" ID="_a{time.time_ns()}" Version="2.0" IssueInstant="{t(0)}"><saml:Issuer>{IDP}</saml:Issuer><saml:Subject><saml:NameID Format="urn:oasis:names:tc:SAML:2.0:nameid-format:persistent">abc123</saml:NameID><saml:SubjectConfirmation Method="urn:oasis:names:tc:SAML:2.0:cm:bearer"><saml:SubjectConfirmationData InResponseTo="{request_id}" NotOnOrAfter="{t(minutes)}" Recipient="{recipient}"/></saml:SubjectConfirmation></saml:Subject><saml:Conditions NotBefore="{t(-10)}" NotOnOrAfter="{t(minutes)}"><saml:AudienceRestriction><saml:Audience>{audience}</saml:Audience></saml:AudienceRestriction></saml:Conditions><saml:AuthnStatement AuthnInstant="{t(0)}" SessionIndex="_s1"><saml:AuthnContext><saml:AuthnContextClassRef>urn:oasis:names:tc:SAML:2.0:ac:classes:PasswordProtectedTransport</saml:AuthnContextClassRef></saml:AuthnContext></saml:AuthnStatement><saml:AttributeStatement>{attrs}</saml:AttributeStatement></saml:Assertion>'''
    signed = lambda x: OneLogin_Saml2_Utils.add_sign(x, key, cert, sign_algorithm="http://www.w3.org/2001/04/xmldsig-more#rsa-sha256", digest_algorithm="http://www.w3.org/2001/04/xmlenc#sha256")  # noqa: E731
    if sign == "assertion":
        assertion = signed(assertion)
        assertion = assertion.decode() if isinstance(assertion, bytes) else assertion
    out = f'<samlp:Response xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol" xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion" ID="_r{time.time_ns()}" Version="2.0" IssueInstant="{t(0)}" Destination="{recipient}" InResponseTo="{request_id}"><saml:Issuer>{IDP}</saml:Issuer><samlp:Status><samlp:StatusCode Value="urn:oasis:names:tc:SAML:2.0:status:Success"/></samlp:Status>{re.sub(r"^<[?]xml[^>]*>", "", assertion)}</samlp:Response>'
    if sign == "message":
        out = signed(out)
        out = out.decode() if isinstance(out, bytes) else out
    return out


def finish(b, xml, relay):
    return b.post(f"/sso/{S}/acs", data={"SAMLResponse": base64.b64encode(xml.encode()).decode(), "RelayState": relay}, headers={"Origin": IDP, "X-It-Factory": ""}, follow_redirects=False)


@pytest.mark.parametrize("sign", ["assertion", "message"])
def test_saml(anyone, sign):
    i, relay = begin(anyone)
    r = finish(anyone, answer(i, sign=sign), relay)
    assert r.status_code == 303 and r.headers["location"] == "/#Main", message(r)
    assert anyone.state()["me"] == {"id": "zoe@authentik", "name": "Zoé Test", "emergency": False, "local": False} and anyone.state()["role"] == "User"
    assert any("zoe@authentik Signed in Authentik User" in x for x in audit())


def test_saml_admin(anyone):
    i, relay = begin(anyone)
    finish(anyone, answer(i, groups=("vault-users", "vault-admins")), relay)
    assert anyone.state()["role"] == "Admin"


def test_saml_without_a_group(anyone, admin):
    i, relay = begin(anyone)
    r = finish(anyone, answer(i, groups=("something", "else")), relay)
    assert "not in a group" in message(r) and anyone.get("/api/state").status_code == 401
    seen = admin.get(f"/api/dirs/{S}/groups").json()  # the admin can now pick these groups
    assert seen["sso"] and {"something", "else"} <= {g["n"] for g in seen["groups"]}


@pytest.mark.parametrize("change", [{"sign": ""}, {"key": OTHER_KEY, "cert": OTHER_CERT}, {"audience": "https://other.test"}, {"minutes": -5}, {"recipient": "https://other.test/acs"}])
def test_saml_refused(anyone, change):
    i, relay = begin(anyone)
    r = finish(anyone, answer(i, **change), relay)
    assert "refused" in message(r) and anyone.get("/api/state").status_code == 401


def test_saml_changed_after_signing(anyone):
    i, relay = begin(anyone)
    r = finish(anyone, answer(i).replace("vault-users", "vault-admins"), relay)
    assert "refused" in message(r) and anyone.get("/api/state").status_code == 401


def test_saml_answers_work_once_and_only_where_it_started(anyone):
    i, relay = begin(anyone)
    xml = answer(i)
    thief = Browser()
    assert "started somewhere else" in message(finish(thief, xml, relay)) and thief.get("/api/state").status_code == 401
    assert finish(anyone, xml, relay).headers["location"] == "/#Main"
    assert "started somewhere else" in message(finish(anyone, xml, relay))
    other = Browser()
    _, second = begin(other)
    assert "refused" in message(finish(other, xml, second))  # an answer to someone else's request


def test_saml_metadata(anyone):
    r = anyone.get(f"/sso/{S}/metadata")
    assert r.status_code == 200 and f'entityID="{AUDIENCE}"' in r.text and f"{AUDIENCE}/acs" in r.text
    assert anyone.get(f"/sso/{O}/metadata").status_code == 404 and anyone.get("/sso/nothing/start").status_code == 404


def test_provider_metadata_is_read():
    xml = f'''<md:EntityDescriptor xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata" entityID="{IDP}"><md:IDPSSODescriptor protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol"><md:KeyDescriptor use="signing"><ds:KeyInfo xmlns:ds="http://www.w3.org/2000/09/xmldsig#"><ds:X509Data><ds:X509Certificate>{bare(CERT)}</ds:X509Certificate></ds:X509Data></ds:KeyInfo></md:KeyDescriptor><md:SingleSignOnService Binding="{sso.POST}" Location="{IDP}/post/"/><md:SingleSignOnService Binding="{sso.REDIRECT}" Location="{IDP}/redirect/"/></md:IDPSSODescriptor></md:EntityDescriptor>'''
    assert sso.read_metadata(xml) == {"entityId": IDP, "sso": IDP + "/redirect/", "certs": [bare(CERT)]}
    for bad in ("nonsense", xml.replace("X509Certificate", "Nothing"), xml.replace(f"{IDP}/redirect", "http://auth.lab.test/redirect")):
        with pytest.raises(sso.SsoProblem):
            sso.read_metadata(bad)


# ---------- OpenID Connect

class Provider:
    """A small OpenID Connect provider."""

    def __init__(self):
        self.claims, self.key, self.kid, self.seen = {}, RSA, "k1", None

    def __call__(self, request):
        path = request.url.path
        if path.endswith("/.well-known/openid-configuration"):
            return httpx.Response(200, json={"issuer": IDP + "/o/sb/", "authorization_endpoint": IDP + "/authorize/", "token_endpoint": IDP + "/token/", "jwks_uri": IDP + "/jwks/", "userinfo_endpoint": IDP + "/userinfo/"})
        if path == "/jwks/":
            return httpx.Response(200, json={"keys": [json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(RSA.public_key())) | {"kid": "k1", "alg": "RS256", "use": "sig"}]})
        if path == "/token/":
            self.seen = parse_qs(request.content.decode())
            if request.headers["authorization"] != httpx.BasicAuth("itfactory", "client-secret")._auth_header:
                return httpx.Response(401)
            pem = self.key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
            return httpx.Response(200, json={"access_token": "at", "id_token": jwt.encode(self.claims, pem, algorithm="RS256", headers={"kid": self.kid})})
        return httpx.Response(404)


@pytest.fixture
def provider(monkeypatch):
    p = Provider()
    monkeypatch.setattr(web, "client", lambda cas, timeout=20, proxies=False: httpx.Client(transport=httpx.MockTransport(p)))
    return p


def oidc(b, p, **change):
    r = b.get(f"/sso/{O}/start", follow_redirects=False)
    q = {k: v[0] for k, v in parse_qs(urlsplit(r.headers["location"]).query).items()}
    assert q["redirect_uri"] == f"{HOST}/sso/{O}/callback" and q["code_challenge_method"] == "S256"
    now = int(time.time())
    p.claims = {"iss": IDP + "/o/sb/", "aud": "itfactory", "sub": "1", "iat": now, "exp": now + 300, "nonce": q["nonce"], "preferred_username": "Zoe", "name": "Zoé Test", "groups": ["vault-users"], **change}
    p.claims = {k: v for k, v in p.claims.items() if v is not None}
    return b.get(f"/sso/{O}/callback", params={"code": "c", "state": q["state"]}, follow_redirects=False), q


def test_oidc(anyone, provider):
    r, q = oidc(anyone, provider)
    assert r.headers["location"] == "/#Main", message(r)
    s = anyone.state()
    assert s["me"]["id"] == "zoe@authentik oidc" and s["role"] == "User"
    import hashlib
    assert base64.urlsafe_b64encode(hashlib.sha256(provider.seen["code_verifier"][0].encode()).digest()).rstrip(b"=").decode() == q["code_challenge"]


@pytest.mark.parametrize("change", [{"aud": "other"}, {"iss": "https://other.test/"}, {"exp": 1}, {"nonce": "other"}, {"nonce": None}, {"sub": None}])
def test_oidc_refused(anyone, provider, change):
    r, _ = oidc(anyone, provider, **change)
    assert message(r) and anyone.get("/api/state").status_code == 401


def test_oidc_signed_by_someone_else(anyone, provider):
    provider.key = OTHER_RSA
    assert "could not be checked" in message(oidc(anyone, provider)[0])
    provider.kid = "unknown"
    assert "unknown key" in message(oidc(anyone, provider)[0])


def test_oidc_unsigned(anyone, provider, monkeypatch):
    monkeypatch.setattr(jwt, "encode", lambda claims, *_, **__: jwt.api_jwt.PyJWT().encode(claims, None, algorithm="none", headers={"kid": "k1"}))
    assert "could not be checked" in message(oidc(anyone, provider)[0])


def test_oidc_state(anyone, provider):
    _, q = oidc(Browser(), provider)
    assert "started somewhere else" in message(anyone.get(f"/sso/{O}/callback", params={"code": "c", "state": q["state"]}, follow_redirects=False))


def test_no_group_no_entry(anyone, provider):
    assert "not in a group" in message(oidc(anyone, provider, groups=["other"])[0])


def test_a_provider_that_is_turned_off(anyone, provider):
    sql('UPDATE directory SET "on" = false')
    assert anyone.get(f"/sso/{S}/start").status_code == 404 and anyone.get(f"/sso/{O}/start").status_code == 404
