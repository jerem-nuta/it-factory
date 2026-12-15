"""API forms: turns a saved form and the values typed by a person into one HTTPS call, made with that person's own account."""

import json
import re
import uuid
from urllib.parse import quote, urlencode, urlsplit

import httpx

from . import web
from .net import Refused

MASK = "••••••"
MAX_ANSWER = 6000


def under(key: str, part: str) -> bool:
    return key == part or key.startswith(part + ".") or key.startswith(part + "[")


def check_url(url: str) -> str:
    """Only the start of an https address, such as https://pc.myhomelab.local:9440."""
    url = url.strip().rstrip("/")
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.password or p.path or p.query or p.fragment:
        raise Refused("Enter the start of the address only, with https, such as https://pc.myhomelab.local:9440.")
    try:
        p.port  # noqa: B018
    except ValueError:
        raise Refused("The port in this address is not valid.") from None
    return url


def _value(x: dict, values: dict):
    return x.get("value") if x.get("mode") == "fixed" else values.get(x["id"])


def _given(v) -> bool:
    return v is True or (isinstance(v, (str, int, float)) and not isinstance(v, bool) and str(v).strip() != "")


def _applies(fields: list[dict], spec: dict, values: dict) -> bool:
    """Some fields only exist for one type of object."""
    when = spec.get("when")
    if not when:
        return True
    x = next((f for f in fields if f["id"] == when["id"]), None)
    return bool(x) and _value(x, values) == when["is"]


def bad_value(spec: dict, v) -> str:
    t = "" if v is None else str(v).strip()
    if not t or spec.get("type") == "bool":
        return ""
    if spec.get("type") == "number":
        if not re.fullmatch(r"-?\d+(\.\d+)?", t) or (spec.get("int") and "." in t):
            return "Enter a number."
        if spec.get("min") is not None and float(t) < spec["min"]:
            return f"The smallest value is {spec['min']}."
        if spec.get("max") is not None and float(t) > spec["max"]:
            return f"The largest value is {spec['max']}."
    if spec.get("type") == "enum" and spec.get("enum") and t not in spec["enum"]:
        return "Choose one of the values in the list."
    if spec.get("maxLength") and len(t) > spec["maxLength"]:
        return f"Use at most {spec['maxLength']} characters."
    return ""


def _set(body: dict, key: str, value) -> None:
    parts = re.sub(r"\[(\d+)\]", r".\1", key).split(".")
    here = body
    for i, k in enumerate(parts):
        k = int(k) if isinstance(here, list) else k
        if isinstance(here, list):
            while len(here) <= k:
                here.append(None)
        if i == len(parts) - 1:
            here[k] = value
        else:
            if isinstance(here, list):
                if here[k] is None:
                    here[k] = [] if parts[i + 1].isdigit() else {}
            else:
                here.setdefault(k, [] if parts[i + 1].isdigit() else {})
            here = here[k]


def build(fields: list[dict], op: dict, values: dict, base: str) -> dict:
    """The call to make: address, headers and body, plus a text copy with every password masked."""
    specs = {f["id"]: f for f in op["fields"]}
    path, query, headers, body, shown = op["path"], [], {}, {}, {}
    for x in fields:
        spec = specs.get(x["id"])
        if not spec or not _applies(fields, spec, values):
            continue
        v = _value(x, values)
        needed = spec.get("required") or (spec.get("nf") and any(
            specs.get(y["id"]) and y["id"] != x["id"] and under(specs[y["id"]]["key"], spec["nf"]) and _applies(fields, specs[y["id"]], values)
            and _given(_value(y, values)) for y in fields))
        if not _given(v):
            if needed and spec.get("type") != "bool":
                raise Refused(f"Fill in {x.get('label') or spec['key']}.")
            if v is not False:
                continue
        wrong = bad_value(spec, v)
        if wrong:
            raise Refused(f"{x.get('label') or spec['key']}: {wrong}")
        kind = spec.get("type")
        if kind == "bool":
            v = v is True or v == "true"
        elif kind == "number":
            v = float(v) if "." in str(v) else int(str(v).strip())
        elif kind == "list":
            v = [z.strip() for z in str(v).split(",") if z.strip()]
        elif spec.get("in") != "body":
            v = str(v).strip()
        safe = MASK if spec.get("secret") else v
        where = spec.get("in", "body")
        if where == "path":
            path = path.replace("{" + spec["key"] + "}", quote(str(v), safe=""))
        elif where == "query":
            query.append((spec["key"], str(v).lower() if isinstance(v, bool) else str(v)))
        elif where == "header":
            if re.search(r"[\r\n]", str(v)) or not re.fullmatch(r"[A-Za-z0-9-]+", spec["key"]) or spec["key"].lower() in ("host", "authorization", "cookie", "content-length"):
                raise Refused(f"{spec['key']} cannot be sent.")
            headers[spec["key"]] = str(v)
        else:
            _set(body, spec["key"], v)
            _set(shown, spec["key"], safe)
    if "{" in path:
        raise Refused("Fill in every part of the address.")
    if op.get("auto"):
        headers[op["auto"]] = str(uuid.uuid4())
    url = base + path + ("?" + urlencode(query) if query else "")
    text = f"POST {url}" + "".join(f"\n{k}: {v}" for k, v in headers.items()) + ("\n\n" + json.dumps(shown, indent=2, ensure_ascii=False) if shown else "")
    return {"url": url, "headers": headers, "body": body, "text": text}


WORDS = {200: "Done", 201: "Created", 202: "Accepted", 204: "Done", 400: "Refused: the values are not valid", 401: "Refused: wrong user name or password",
         403: "Refused: this account is not allowed to do this", 404: "Refused: this action does not exist there", 409: "Refused: it already exists",
         412: "Refused: it already exists", 422: "Refused: the values are not valid", 429: "Refused: too many calls"}


def send(call: dict, login: str, kind: str, realm: str, password: str, cas: str) -> dict:
    """Make the call. kind: how this system wants the user name (full, short or pve)."""
    web.check_target(call["url"])
    short = login.partition("@")[0]
    headers = {"Accept": "application/json", **call["headers"]}
    try:
        with web.client(cas, timeout=60) as c:
            if kind == "pve":
                origin = "{0.scheme}://{0.netloc}".format(urlsplit(call["url"]))
                t = c.post(origin + "/api2/json/access/ticket", data={"username": f"{short}@{realm or 'pam'}", "password": password})
                if t.status_code != 200:
                    return {"status": t.status_code, "ok": False, "result": WORDS[401], "answer": ""}
                ticket = t.json()["data"]
                headers |= {"Cookie": f"PVEAuthCookie={ticket['ticket']}", "CSRFPreventionToken": ticket["CSRFPreventionToken"]}
                auth = None
            else:
                auth = httpx.BasicAuth(short if kind == "short" else login, password)
            r = c.post(call["url"], headers=headers, json=call["body"] if call["body"] else None, auth=auth)
    except httpx.HTTPError as e:
        raise Refused(f"{urlsplit(call['url']).netloc} cannot be reached. {web.why(e)}") from None
    except (ValueError, KeyError):
        raise Refused("The answer to the sign-in could not be read.") from None
    answer = r.text[:MAX_ANSWER].replace(password, MASK) if password else r.text[:MAX_ANSWER]
    try:
        answer = json.dumps(json.loads(answer), indent=2, ensure_ascii=False)
    except ValueError:
        pass
    ok = 200 <= r.status_code < 300
    words = WORDS.get(r.status_code) or ("Done" if ok else "Redirected, so nothing was done" if r.status_code < 400 else "Refused" if r.status_code < 500 else "The system reported a failure")
    return {"status": r.status_code, "ok": ok, "result": f"{words} ({r.status_code})", "answer": answer}
