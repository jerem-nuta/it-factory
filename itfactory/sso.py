"""Sign-in through an outside provider such as Authentik: SAML or OpenID Connect."""

import base64
import hashlib
import secrets
from urllib.parse import urlencode, urlsplit

import httpx
import jwt
from onelogin.saml2.auth import OneLogin_Saml2_Auth
from onelogin.saml2.idp_metadata_parser import OneLogin_Saml2_IdPMetadataParser
from onelogin.saml2.settings import OneLogin_Saml2_Settings

from . import web

SAML, OIDC = "SAML", "OpenID Connect"
POST = "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
REDIRECT = "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"
USER_KEYS = ["http://schemas.goauthentik.io/2021/02/saml/username", "username", "uid", "preferred_username",
             "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name"]
NAME_KEYS = ["http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name", "displayName", "name", "cn"]
GROUP_KEYS = ["http://schemas.xmlsoap.org/claims/Group", "groups", "Group", "http://schemas.microsoft.com/ws/2008/06/identity/claims/groups", "memberOf"]


class SsoProblem(Exception):
    """Sign-in failed. The message is shown to the person."""


def _first(values: dict, keys: list[str]) -> list[str]:
    for k in keys:
        if k and values.get(k):
            v = values[k]
            return [str(x) for x in v] if isinstance(v, (list, tuple)) else [str(v)]
    return []


# ---------- SAML

def read_metadata(xml: str) -> dict:
    """What we need from the provider's metadata file."""
    try:
        idp = OneLogin_Saml2_IdPMetadataParser.parse(xml, required_sso_binding=REDIRECT).get("idp") or {}
        if not idp.get("singleSignOnService"):
            idp = OneLogin_Saml2_IdPMetadataParser.parse(xml).get("idp") or {}
    except Exception:
        raise SsoProblem("The provider's metadata cannot be read.") from None
    multi = idp.get("x509certMulti", {}).get("signing", [])
    certs = [idp["x509cert"]] if idp.get("x509cert") else multi
    url = (idp.get("singleSignOnService") or {}).get("url", "")
    if not idp.get("entityId") or not url or not certs:
        raise SsoProblem("The provider's metadata lacks its address, its identifier or its signing certificate.")
    if urlsplit(url).scheme != "https":
        raise SsoProblem("The provider must use https.")
    return {"entityId": idp["entityId"], "sso": url, "certs": certs}


def saml_settings(dir_id: str, idp: dict, origin: str) -> dict:
    return {
        "strict": True, "debug": False,
        "sp": {"entityId": f"{origin}/sso/{dir_id}", "assertionConsumerService": {"url": f"{origin}/sso/{dir_id}/acs", "binding": POST},
               "NameIDFormat": "urn:oasis:names:tc:SAML:1.1:nameid-format:unspecified"},
        "idp": {"entityId": idp["entityId"], "singleSignOnService": {"url": idp["sso"], "binding": REDIRECT},
                "x509certMulti": {"signing": idp["certs"]}},
        # Nothing is accepted without a valid signature: the library refuses a response where neither
        # the message nor the assertion is signed.
        "security": {"wantNameId": False, "requestedAuthnContext": False, "rejectDeprecatedAlgorithm": True, "wantXMLValidation": True},
    }


def saml_metadata(dir_id: str, idp: dict, origin: str) -> str:
    out = OneLogin_Saml2_Settings(saml_settings(dir_id, idp, origin), sp_validation_only=True).get_sp_metadata()
    return out.decode() if isinstance(out, bytes) else out


def _saml(dir_id: str, idp: dict, origin: str, post: dict, get: dict) -> OneLogin_Saml2_Auth:
    parts = urlsplit(origin)
    request = {"https": "on" if parts.scheme == "https" else "off", "http_host": parts.netloc, "script_name": f"/sso/{dir_id}/acs",
               "get_data": get, "post_data": post}
    return OneLogin_Saml2_Auth(request, saml_settings(dir_id, idp, origin))


def saml_start(dir_id: str, idp: dict, origin: str, state: str) -> tuple[str, dict]:
    auth = _saml(dir_id, idp, origin, {}, {})
    return auth.login(return_to=state), {"request": auth.get_last_request_id()}


def saml_finish(dir_id: str, idp: dict, origin: str, post: dict, data: dict, config: dict) -> dict:
    auth = _saml(dir_id, idp, origin, post, {})
    try:
        auth.process_response(request_id=data["request"])
    except Exception:
        raise SsoProblem("The provider's answer cannot be read.") from None
    if auth.get_errors() or not auth.is_authenticated():
        raise SsoProblem("The provider's answer was refused: " + (auth.get_last_error_reason() or ", ".join(auth.get_errors()) or "not signed in"))
    values = {**auth.get_attributes()}
    login = (_first(values, [config.get("user_attr", ""), *USER_KEYS]) or [auth.get_nameid() or ""])[0]
    return {"login": login, "name": (_first(values, NAME_KEYS) or [login])[0], "groups": _first(values, [config.get("group_attr", ""), *GROUP_KEYS])}


# ---------- OpenID Connect

def discover(issuer: str, cas: str) -> dict:
    issuer = issuer.strip()
    url = issuer if issuer.endswith("/.well-known/openid-configuration") else issuer.rstrip("/") + "/.well-known/openid-configuration"
    if urlsplit(url).scheme != "https":
        raise SsoProblem("The provider must use https.")
    try:
        with web.client(cas) as c:
            r = c.get(url)
            r.raise_for_status()
            d = r.json()
        return {k: d[k] for k in ("issuer", "authorization_endpoint", "token_endpoint", "jwks_uri")} | {"userinfo_endpoint": d.get("userinfo_endpoint", "")}
    except httpx.HTTPStatusError as e:
        raise SsoProblem(f"The provider answered {e.response.status_code} to {url}.") from None
    except httpx.HTTPError as e:
        raise SsoProblem("The provider cannot be reached. " + web.why(e)) from None
    except (ValueError, KeyError):
        raise SsoProblem("This address is not an OpenID Connect provider.") from None


def oidc_start(dir_id: str, config: dict, origin: str, state: str, cas: str) -> tuple[str, dict]:
    d = discover(config["issuer"], cas)
    verifier, nonce = secrets.token_urlsafe(48), secrets.token_urlsafe(24)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    query = {"response_type": "code", "client_id": config["client_id"], "redirect_uri": f"{origin}/sso/{dir_id}/callback",
             "scope": config.get("scopes") or "openid profile email", "state": state, "nonce": nonce,
             "code_challenge": challenge, "code_challenge_method": "S256"}
    return d["authorization_endpoint"] + ("&" if "?" in d["authorization_endpoint"] else "?") + urlencode(query), {"verifier": verifier, "nonce": nonce}


def oidc_finish(dir_id: str, config: dict, secret: str, origin: str, code: str, data: dict, cas: str) -> dict:
    d = discover(config["issuer"], cas)
    try:
        with web.client(cas) as c:
            r = c.post(d["token_endpoint"], auth=(config["client_id"], secret), data={
                "grant_type": "authorization_code", "code": code, "redirect_uri": f"{origin}/sso/{dir_id}/callback", "code_verifier": data["verifier"]})
            if r.status_code != 200:
                raise SsoProblem("The provider refused to finish the sign-in. Check the client ID and the client secret.")
            answer = r.json()
            token = answer["id_token"]
            keys = jwt.PyJWKSet.from_dict(c.get(d["jwks_uri"]).json()).keys
            head = jwt.get_unverified_header(token)
            key = next((k for k in keys if not head.get("kid") or k.key_id == head["kid"]), None)
            if key is None:
                raise SsoProblem("The provider signed its answer with an unknown key.")
            claims = jwt.decode(token, key.key, algorithms=["RS256", "RS384", "RS512", "PS256", "ES256", "ES384", "EdDSA"],
                                audience=config["client_id"], issuer=d["issuer"], options={"require": ["exp", "iat", "sub", "aud", "iss"]}, leeway=60)
            if not secrets.compare_digest(str(claims.get("nonce", "")), data["nonce"]):
                raise SsoProblem("This sign-in was started somewhere else. Try again.")
            group_claim = config.get("group_attr") or "groups"
            if group_claim not in claims and d["userinfo_endpoint"]:
                more = c.get(d["userinfo_endpoint"], headers={"Authorization": f"Bearer {answer['access_token']}"})
                if more.status_code == 200 and more.json().get("sub") == claims["sub"]:
                    claims = {**more.json(), **claims}
    except (httpx.HTTPError, jwt.PyJWTError, ValueError, KeyError):
        raise SsoProblem("The provider's answer could not be checked.") from None
    login = (_first(claims, [config.get("user_attr", ""), "preferred_username", "upn", "email", "sub"]) or [""])[0]
    return {"login": login, "name": str(claims.get("name") or login), "groups": _first(claims, [group_claim])}


def test(kind: str, config: dict, cas: str) -> tuple[list[dict], dict]:
    """Try the provider. Returns the steps for the Connection page, and what was learnt."""
    names = ("Reach the provider", "Check its certificate", "Read its settings")
    steps = [{"t": t, "s": "Not tested", "ok": None} for t in names]
    try:
        if kind == OIDC:
            found = discover(config.get("issuer", ""), cas)
        elif config.get("metadata_xml", "").strip():
            found = read_metadata(config["metadata_xml"])
        else:
            url = config.get("metadata_url", "").strip()
            if urlsplit(url).scheme != "https":
                raise SsoProblem("The metadata address must start with https.")
            with web.client(cas) as c:
                r = c.get(url)
                if r.status_code in (301, 302, 303, 307, 308) and urlsplit(r.headers.get("location", "")).netloc in ("", urlsplit(url).netloc):
                    r = c.get(httpx.URL(url).join(r.headers["location"]))
            if r.status_code != 200:
                raise SsoProblem(f"The provider answered {r.status_code}.")
            found = read_metadata(r.text)
    except httpx.HTTPError as e:
        text = web.why(e)
        steps[1 if "certificate" in text else 0].update(s=text, ok=False)
        if "certificate" in text:
            steps[0].update(s="Passed", ok=True)
        return steps, {}
    except SsoProblem as e:
        text = str(e)
        at = 1 if "certificate" in text and "signing" not in text else 0 if "reached" in text or "https" in text else 2
        for s in steps[:at]:
            s.update(s="Passed", ok=True)
        steps[at].update(s=text, ok=False)
        return steps, {}
    for s in steps:
        s.update(s="Passed", ok=True)
    return steps, found
