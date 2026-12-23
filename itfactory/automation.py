"""Automation of IT demands (1.9b): after a demand is approved, IT Factory calls other systems with its answers.

A published form may hold up to five steps, run in order; the first that fails stops the others. A step is one of:
    model  an action of an API model read from a Swagger (OpenAPI) file, as API forms use: each input is filled by a
           field of the form, a fixed value, a text with {{placeholders}}, or the password of the vault account
    http   a call written by hand, or read from a pasted curl command: method, path, headers and a JSON body with
           {{placeholders}}; a webhook is a POST of this kind, with no sign-in or a token from the vault

The AWX job template step (1.9b to 2.1) was removed in 2.2: AWX has had no release since July 2024. A form or a demand
that still holds one keeps it as it is, but it cannot be saved, published or run until that step is changed.

Rules that matter:
- The address of each step is fixed by an admin when designing the form. Answers only fill the path (URL-encoded),
  the headers and the body: a person cannot send IT Factory somewhere else.
- Calls sign in with an account of the vault that opens without approval (as Prism does). Its password is never in
  the form, never in the page, and masked in what is kept.
- HTTPS only, the published certificate authorities only, never an address only this server can reach.
- What was sent and what came back is kept with the demand, encrypted, for the team and the admins.
- A form says when it runs: when a person of the team presses Run, or by itself once the demand is approved (or
  sent, when nobody approves). It can also mark the demand done when every step succeeded.

Dry runs and tests (2.0b):
- A dry run sends only what reads. A GET step is sent. A step that writes (POST, PUT, PATCH, DELETE, an action of a
  model) is not: by default IT Factory sends a GET to the same address instead, which proves the address, the
  certificate, the sign-in and that the thing exists; a step can say "send nothing" (a webhook) or "send it: it only
  reads" (a POST that lists, such as Prism's v3 .../list). A dry run never marks a demand done.
- The team (on a demand) and the admins (in the form designer) may sign in with an account typed for that run
  instead of the vault accounts: a Company ID (a directory account, user@domain) or a Nutanix local account. It is
  kept in memory for that run only, never saved, and masked in what is kept.
- Tests from the designer run in a thread too; their results are kept, encrypted, in a setting for a day.
"""

import json
import re
import secrets
import threading
import time
import uuid
from urllib.parse import quote, urlsplit

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import object_session

from . import apiforms, crypto, db, lint, tasks, web
from .core import Stop, put_setting, record, secret_setting
from .net import Refused
from .tables import Account, AccountPassword, ApiModel, Demand, Element, Project, Server, Setting, Subnet, Task, Team, now

SYSTEM = "IT demand automation"
HOWS = ("model", "http")
REMOVED = "AWX steps were removed in 2.2: AWX has had no release since July 2024"
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
AUTHS = ("basic", "bearer", "none")
DRYS = ("check", "skip", "send")  # what a step does in a dry run: a GET to its address instead, nothing, or the call itself (it only reads)
KINDS = ("directory", "local")  # an account typed for one run: a Company ID (user@domain), or a Nutanix local account
MARK = "\u2039"  # ‹: a value an earlier step would give, when that step was not sent
TEST_KEEP = 20  # tests of the designer kept, for a day at most
MAX_STEPS = 5
MAX_RUNS = 10
TIMEOUT = 30  # seconds for each call
INLINE = False  # tests: run in the request instead of a thread
STEP_ID = re.compile(r"^s[1-5]$")
KEEP_NAME = re.compile(r"^[a-z][a-z0-9_]{0,23}$")
PATH = re.compile(r"^\$?(\.[A-Za-z0-9_$-]+|\[\d+\])*$")
HEADER = re.compile(r"^[A-Za-z0-9-]{1,60}$")
FORBIDDEN_HEADERS = {"host", "authorization", "cookie", "content-length", "transfer-encoding", "connection"}
BROKEN_CLOSE = re.compile(r"\{\s*[A-Za-z][A-Za-z0-9_.]*\s*\}\}")
PH = re.compile(r"\{\{\s*([A-Za-z][A-Za-z0-9_]*)(?:\.([A-Za-z0-9_]+))?\s*\}\}")
DEMAND_ATTRS = ("num", "who", "whoName", "needed", "project", "form", "uuid")  # uuid: a new one for each call, as NTNX-Request-Id wants
INPUTS = {"text", "long", "number", "date", "list", "multi", "yesno", "table"}
MASK = apiforms.MASK


# ---------- checking what an admin designed

def _ranges(text: str) -> list[tuple[int, int]]:
    """Success codes such as "200-299, 404": the codes that count as success."""
    out = []
    for part in (text or "200-299").replace(" ", "").split(","):
        if not part:
            continue
        m = re.fullmatch(r"(\d{3})(?:-(\d{3}))?", part)
        if not m:
            raise Refused(f"Success codes: {part} is not a code such as 200 or a range such as 200-299.")
        lo, hi = int(m[1]), int(m[2] or m[1])
        if not 100 <= lo <= hi <= 599:
            raise Refused(f"Success codes: {part} is not a range of HTTP codes.")
        out.append((lo, hi))
    return out or [(200, 299)]


def placeholders(text: str) -> list[tuple[str, str]]:
    """The {{name}} and {{name.part}} in a text."""
    return [(m[1], m[2] or "") for m in PH.finditer(text or "")]


def _check_refs(where: str, text: str, fields: dict, kept: dict[str, set], vault: bool = False) -> None:
    for name, part in placeholders(text):
        if name == "vault":  # 2.3c: {{vault.password}}, the password of the step's vault account, in a body or a header
            if not vault or part != "password":
                raise Refused(f"{where}: {{{{vault.{part}}}}} is only {{{{vault.password}}}}, in a body or a header, with a vault account to sign in.")
        elif name == "demand":
            if part not in DEMAND_ATTRS:
                raise Refused(f"{where}: {{{{demand.{part}}}}} does not exist. Use one of " + ", ".join("demand." + a for a in DEMAND_ATTRS) + ".")
        elif STEP_ID.match(name):
            if name not in kept:
                raise Refused(f"{where}: {{{{{name}.{part}}}}} needs a value kept by an earlier step.")
            if part not in kept[name]:
                raise Refused(f"{where}: step {name[1:]} keeps no value called {part or '(none)'}.")
        elif name not in fields:
            raise Refused(f"{where}: {{{{{name}}}}} is not a field of this form.")
    # What is left once the valid placeholders are out: "{{" is always a broken one; "}}" only after a name,
    # such as {app}}. A JSON body that closes two objects at once ("...true}}") is fine (2.2).
    rest = PH.sub("", text or "")
    if "{{" in rest or BROKEN_CLOSE.search(rest):
        raise Refused(f"{where}: a placeholder is not closed or not valid. Write it as {{{{field}}}} or {{{{field.part}}}}.")


def _filled(text: str) -> str:
    """The text with each placeholder as 1 and spaces, so that lines and columns stay where they are."""
    return PH.sub(lambda m: "1" + " " * (len(m.group(0)) - 1), text)


def _json_template(where: str, text: str) -> None:
    """A JSON body with placeholders must be JSON once filled. 2.3c: strict, as Check what people paste (lint.py)."""
    if not (text or "").strip():
        return
    problems, _ = lint.check_json(_filled(text))
    if problems:
        p = problems[0]
        raise Refused(f"{where} is not valid JSON: line {p['line']}, column {p['col']}: {p['msg']}")


def _no_secret(where: str, text: str) -> None:
    """2.3c: a password, a token or a private key typed in a step is refused: the sign-in comes from the vault."""
    p = next((x for x in lint.secrets(text or "") if x["level"] == "error"), None)
    if p:
        raise Refused(f"{where}, line {p['line']}: {p['msg']}")


def clean(auto: dict | None, fields: list[dict], s=None, strict: bool = False) -> dict:
    """Check the automation of a form and return it as stored. strict: also what publishing needs (accounts, models)."""
    auto = auto or {}
    steps = auto.get("steps") or []
    if not auto.get("on") and not steps:
        return {}
    if not isinstance(steps, list) or len(steps) > MAX_STEPS:
        raise Refused(f"At most {MAX_STEPS} steps.")
    when = auto.get("when", "team")
    if when not in ("team", "approved"):
        raise Refused("Choose when it runs.")
    inputs = {f["id"]: f for f in fields if f.get("kind") in INPUTS}
    kept: dict[str, set] = {}
    out = []
    for i, st in enumerate(steps, 1):
        if not isinstance(st, dict):
            raise Refused("A step cannot be read.")
        sid, name = f"s{i}", str(st.get("name", "")).strip()[:60] or f"Step {i}"
        where = f"Step {i} ({name})"
        how = st.get("how")
        if how == "awx":
            raise Refused(f"{where}: {REMOVED}. Change this step: a call written by hand or an action of an API model.")
        if how not in HOWS:
            raise Refused(f"{where}: choose what it calls.")
        try:
            base = apiforms.check_url(str(st.get("base", "")))
        except Refused as e:
            raise Refused(f"{where}: {e}") from None
        auth = st.get("auth", "basic")
        if auth not in AUTHS or (how == "model" and auth == "none"):
            raise Refused(f"{where}: choose how it signs in.")
        x = {"id": sid, "name": name, "how": how, "base": base, "auth": auth, "acc": str(st.get("acc", ""))[:32], "env": str(st.get("env", ""))[:40],
             "login": "short" if st.get("login") == "short" else "full"}
        if auth != "none" and strict and s is not None:
            _account(s, x)
        if how == "model":
            x["model"], x["op"] = str(st.get("model", ""))[:32], str(st.get("op", ""))[:300]
            mp = st.get("map") or {}
            if not isinstance(mp, dict) or len(mp) > 300:
                raise Refused(f"{where}: the inputs cannot be read.")
            x["map"] = {}
            for k, m in mp.items():
                if not isinstance(m, dict) or m.get("m") not in ("field", "fixed", "text", "vault"):
                    continue
                v = str(m.get("v", ""))[:2000]
                if m["m"] == "field" and v not in inputs:
                    raise Refused(f"{where}: an input is filled by a field that is not in this form any more.")
                if m["m"] == "text":
                    _check_refs(f"{where}, input {k}", v, inputs, kept)
                if m["m"] in ("fixed", "text") and not v.strip():
                    continue
                x["map"][str(k)[:300]] = {"m": m["m"], "v": v}
            if strict:
                op = _op(s, x) if s is not None else None
                if op is not None:
                    for spec in op["fields"]:
                        if spec.get("required") and spec["id"] not in x["map"] and not spec.get("when"):
                            raise Refused(f"{where}: {spec.get('label') or spec['key']} is required by the API: fill it.")
                    for k, m in x["map"].items():
                        spec = next((f for f in op["fields"] if f["id"] == k), None)
                        if spec and m["m"] == "fixed" and spec.get("secret"):
                            raise Refused(f"{where}: {spec.get('label') or spec['key']} is a secret: take it from the vault, never type it in the form.")
        elif how == "http":
            method = str(st.get("method", "POST")).upper()
            if method not in METHODS:
                raise Refused(f"{where}: choose the method.")
            path = str(st.get("path", "/")).strip()[:500] or "/"
            if not path.startswith("/") or path.startswith("//") or ".." in path:
                raise Refused(f"{where}: the path starts with / and stays on {base}.")
            _check_refs(f"{where}, path", path, inputs, kept)
            heads = []
            for h in (st.get("headers") or [])[:10]:
                k, v = str(h.get("k", "")).strip(), str(h.get("v", ""))[:500]
                if not k:
                    continue
                if not HEADER.match(k) or k.lower() in FORBIDDEN_HEADERS:
                    raise Refused(f"{where}: the header {k} cannot be set here" + (": the sign-in comes from the vault account." if k.lower() in ("authorization", "cookie") else "."))
                if re.search(r"[\r\n]", v):
                    raise Refused(f"{where}: a header is on one line.")
                _check_refs(f"{where}, header {k}", v, inputs, kept, vault=auth != "none")
                heads.append({"k": k, "v": v})
            body = str(st.get("body", ""))[:20000]
            _check_refs(f"{where}, body", body, inputs, kept, vault=auth != "none")
            _json_template(f"{where}, body", body)
            for part, text in [("path", path), ("body", body)] + [(f"header {h['k']}", f"{h['k']}: {h['v']}") for h in heads]:
                _no_secret(f"{where}, {part}", text)
            x |= {"method": method, "path": path, "headers": heads, "body": body}
        x["dry"] = _dry(x | {"dry": st.get("dry")})
        try:
            _ranges(str(st.get("ok", "")))
        except Refused as e:
            raise Refused(f"{where}: {e}") from None
        x["ok"] = str(st.get("ok", "")).replace(" ", "")[:60] or "200-299"
        keep = []
        for k in (st.get("keep") or [])[:10]:
            kn, kp = str(k.get("name", "")).strip(), str(k.get("path", "")).strip()
            if not kn and not kp:
                continue
            if not KEEP_NAME.match(kn):
                raise Refused(f"{where}: name a kept value with small letters, digits and _, such as ext_id.")
            if not kp or not PATH.match(kp):
                raise Refused(f"{where}: {kp or 'a path'} is not a path in the answer, such as $.data.extId or $.items[0].id.")
            keep.append({"name": kn, "path": kp})
        x["keep"] = keep
        kept[sid] = {k["name"] for k in keep}
        out.append(x)
    if auto.get("on") and not out:
        raise Refused("Add a step, or turn the automation off.")
    return {"on": bool(auto.get("on")), "when": when, "done": bool(auto.get("done")), "steps": out}


def _account(s, st: dict) -> tuple[str, str]:
    """The user name and password of the vault account of a step."""
    a, env, who = s.get(Account, st.get("acc", "")), st.get("env", ""), st.get("name", "A step")
    if a is None:
        raise Refused(f"{who}: its account is not in the vault any more. Choose another one.")
    if a.pw_mode == "one":  # 2.7b (Jerem, 23 December 2026, 21:24): one password for every environment is kept under no name, whatever the environment of the tool
        env = ""
    row = s.get(AccountPassword, (a.id, env))
    if row is None:
        has = sorted(s.scalars(select(AccountPassword.env).where(AccountPassword.account_id == a.id)))
        said = f", it has one for {', '.join(has)}." if any(has) else " in the vault: type it there."
        raise Refused(f"{who}: {a.label} has no password{f' for {env}' if env else ' without an environment' if any(has) else ''}{said}")
    if a.approval:
        raise Refused(f"{who}: {a.label} needs an approval to open, so IT Factory cannot use it by itself. Choose an account without approval.")
    return a.name, crypto.box().unseal(row.secret, f"account password:{a.id}:{env}")


def _op(s, st: dict) -> dict:
    m = s.get(ApiModel, st.get("model", ""))
    op = next((o for o in (m.ops if m else []) if o["id"] == st.get("op")), None)
    if op is None:
        raise Refused(f"{st.get('name', 'A step')}: its API model or action does not exist any more.")
    return op


def _dry(st: dict) -> str:
    """What a step does in a dry run. A GET only reads: always sent. Forms of 1.9b and 2.0 have no choice: the default."""
    if st["how"] == "http" and st.get("method") == "GET":
        return "send"
    d = st.get("dry")
    if d in DRYS and not (d == "send" and st["how"] != "http"):
        return d
    return "skip" if st["how"] == "http" and st.get("auth") == "none" else "check"


def kind(st: dict) -> str:
    """What a step does to the other system, in a few words: the manager reads it before approving."""
    if st["how"] == "awx":  # kept in a form or demand of 2.1: shown, never run
        return "removed (AWX)"
    if st["how"] == "model":
        return "creates"
    m = st.get("method", "POST")
    if m == "GET" or _dry(st) == "send":
        return "only reads"
    return {"PUT": "changes", "PATCH": "changes", "DELETE": "deletes"}.get(m, "creates" if st.get("auth") != "none" else "sends a message")


def plan(auto: dict | None) -> list[str]:
    """What the automation will call, in words, for the manager and the team."""
    out = []
    for st in (auto or {}).get("steps") or []:
        if st["how"] == "model":
            what = f"POST {st['base']}, action {st.get('op', '')}"
        elif st["how"] == "http":
            what = f"{st['method']} {st['base']}{st['path']}"
        else:
            what = f"AWX job template {st.get('tpl', '')} on {st.get('base', '')}: {REMOVED}, so it will not run"
        out.append(f"{st['name']}: {what} ({kind(st)})")
    return out


def typed_account(kind_: str, login: str, password: str) -> tuple[str, str]:
    """An account typed for one run. A Company ID is a directory account and needs its domain: user@domain."""
    login, kind_ = (login or "").strip(), kind_ if kind_ in KINDS else "directory"
    if not password:
        raise Refused("Type the password (or the token) of the account.")
    if len(login) > 200 or len(password) > 500 or re.search(r"[\s:]", login):
        raise Refused("This user name cannot be used.")
    if kind_ == "directory" and login and "@" not in login:
        raise Refused(f"A Company ID is written with its domain, such as {login}@emeagso2026.local. For an account of Prism itself, such as admin, choose Nutanix local account.")
    return login, password


# ---------- the values of a demand

def _text(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def snapshot(s, fields: list[dict], answers: list[dict], demand: dict) -> dict:
    """Every value a placeholder can use, read once from the answers and IT Factory, before any call is made.

    {name: {part: value}}: part "" is the value people chose, "json" the value as JSON, "id" what is stored, "label"
    what people read; lists of IT Factory data add the parts of what was chosen (a subnet's cidr, vlan, gateway…).
    """
    defs = {f["id"]: f for f in fields}
    out: dict[str, dict] = {"demand": {k: _text(demand.get(k, "")) for k in DEMAND_ATTRS}}
    for f in fields:
        if f.get("kind") in INPUTS:
            out[f["id"]] = {"": "", "json": "null", "id": "", "label": ""}
    for a in answers:
        f, v = defs.get(a["f"]) or {}, a.get("v")
        parts = {"id": _text(v), "label": a.get("show", ""), "": _text(v), "json": json.dumps(v, ensure_ascii=False)}
        data = f.get("data") if f.get("src") == "ado" else ""
        if data:
            ids = v if isinstance(v, list) else [v]
            rows = [_entity(s, data, x) for x in ids]
            names = [r.get("name", "") for r in rows]
            parts[""] = ", ".join(names)
            parts["json"] = json.dumps(names if isinstance(v, list) else names[0], ensure_ascii=False)
            if not isinstance(v, list) and rows:
                parts |= {k: _text(x) for k, x in rows[0].items()}
        elif a.get("kind") == "multi":
            parts[""] = ", ".join(map(str, v or []))
        elif a.get("kind") == "table":
            parts[""] = a.get("show", "")
        out[a["f"]] = parts
    return out


def _entity(s, data: str, v: str) -> dict:
    """The parts of one choice of a list from IT Factory data."""
    if data == "subnets":
        x = s.get(Subnet, v)
        if x is None:
            return {"name": v}
        net_, _, prefix = x.cidr.partition("/")
        return {"name": x.name, "cidr": x.cidr, "network": net_, "prefix": prefix, "vlan": x.vlan, "gateway": x.gw}
    if data in ("kind", "comps", "ahv"):
        e = s.get(Element, v)
        if e is None:
            return {"name": v}
        return {"name": e.name, "fqdn": (e.fqdns or [""])[0], "ip": (e.ips or [""])[0], "env": e.env, "type": e.kind}
    if data == "servers":
        x = s.get(Server, v)
        return {"name": x.f, "fqdn": x.f, "ip": (x.ip or "").split(",")[0].strip(), "env": x.env} if x else {"name": v}
    if data == "projects":
        p = s.get(Project, v)
        return {"name": p.title if p else v}
    if data == "teams":
        t = s.get(Team, v)
        return {"name": t.name if t else v}
    return {"name": v}


def fill(text: str, values: dict, kept: dict, how: str, password: str = "") -> str:
    """Put the values in a text. how: "path" (each value URL-encoded), "json" (inside a JSON body), "line" (a header).

    password: for {{vault.password}} (2.3c), the password of the step's vault account; masked in what is kept.
    """
    def one(m):
        name, part = m[1], m[2] or ""
        if name == "vault" and part == "password" and how != "path":
            v = password
        elif STEP_ID.match(name):
            v = kept.get(name, {}).get(part)
            if v is None:
                raise Refused(f"{{{{{name}.{part}}}}}: the earlier step gave no such value.")
        elif name == "demand" and part == "uuid":
            v = str(uuid.uuid4())
        else:
            v = values.get(name, {}).get(part, "")
        if how == "path":
            return quote(v, safe="")
        if how == "json":
            return v if part == "json" else json.dumps(v, ensure_ascii=False)[1:-1]
        if re.search(r"[\r\n]", v):
            raise Refused("A value put in a header has more than one line.")
        return v
    return PH.sub(one, text or "")


def _find(doc, path: str):
    """A value of a JSON answer, from a path such as $.data.extId or $.items[0].id."""
    here = doc
    for key, idx in re.findall(r"\.([A-Za-z0-9_$-]+)|\[(\d+)\]", path):
        if idx:
            if not isinstance(here, list) or int(idx) >= len(here):
                return None
            here = here[int(idx)]
        else:
            if not isinstance(here, dict) or key not in here:
                return None
            here = here[key]
    return here


# ---------- one call

def _request(s, st: dict, values: dict, kept: dict, password: str) -> dict:
    """What one step sends: method, url, headers, body, and a copy to keep with secrets masked."""
    if st["how"] == "model":
        op = _op(s, st)
        specs = {f["id"]: f for f in op["fields"]}
        fields = []
        for k, m in st.get("map", {}).items():
            spec = specs.get(k)
            if spec is None:
                continue
            if m["m"] == "field":
                # what people chose: for a list of IT Factory data its name, for several choices "a, b" (a list input splits it)
                got = values.get(m["v"], {}).get("", "")
                v = got == "true" if spec.get("type") == "bool" else got
            elif m["m"] == "vault":
                v = password
            elif m["m"] == "text":
                v = fill(m["v"], values, kept, "line")
            else:
                v = m["v"]
            fields.append({"id": k, "mode": "fixed", "value": v, "label": spec.get("label") or spec["key"]})
        built = apiforms.build(fields, op, {}, st["base"])
        return {"method": "POST", "url": built["url"], "headers": built["headers"], "body": built["body"], "text": _mask(built["text"], password)}
    if st["how"] == "http":
        url = st["base"] + fill(st["path"], values, kept, "path")
        heads = {h["k"]: fill(h["v"], values, kept, "line", password) for h in st.get("headers", [])}
        raw = fill(st.get("body", ""), values, kept, "json", password).strip()
        try:
            body = json.loads(raw) if raw else None
        except ValueError as e:
            raise Refused(f"Once filled, the body is not valid JSON: {e.msg}. Check the answers put in it.") from None
        method = st["method"]
    else:
        raise Refused(f"{REMOVED}: this step was not run. Do it by hand, or change the form and send the demand again.")
    if urlsplit(url).netloc != urlsplit(st["base"]).netloc:
        raise Refused("The address changed once filled: nothing was sent.")
    shown = json.dumps(body, indent=2, ensure_ascii=False) if body is not None else ""
    text = f"{method} {url}" + "".join(f"\n{k}: {v}" for k, v in heads.items()) + (f"\n\n{shown}" if shown else "")
    return {"method": method, "url": url, "headers": heads, "body": body, "text": _mask(text, password)}


def _mask(text: str, password: str) -> str:
    return text.replace(password, MASK) if password and len(password) >= 4 else text


def _send(st: dict, req: dict, login: str, password: str, cas: str) -> tuple[int, str, object]:
    web.check_target(req["url"])
    headers = {"Accept": "application/json", **req["headers"]}
    auth = None
    if st["auth"] == "basic":
        auth = httpx.BasicAuth(login.partition("@")[0] if st.get("login") == "short" else login, password)
    elif st["auth"] == "bearer":
        headers["Authorization"] = f"Bearer {password}"
    try:
        with web.client(cas, timeout=TIMEOUT) as c:
            r = c.request(req["method"], req["url"], headers=headers, json=req["body"], auth=auth)
    except httpx.HTTPError as e:
        raise Refused(f"{urlsplit(req['url']).netloc} cannot be reached. {web.why(e)}") from None
    text = _mask(r.text[: apiforms.MAX_ANSWER], password)
    try:
        doc = r.json()
        text = _mask(json.dumps(doc, indent=2, ensure_ascii=False)[: apiforms.MAX_ANSWER], password)
    except ValueError:
        doc = None
    return r.status_code, text, doc


def _words(status: int, ok: bool) -> str:
    w = apiforms.WORDS.get(status) or ("Done" if ok else "Refused" if status < 500 else "The system reported a failure")
    if ok and not w.startswith(("Done", "Created", "Accepted")):
        w = "Done"
    return f"{w} ({status})"


# ---------- a run

def _demand_values(d: Demand) -> dict:
    return {"num": f"DEM-{d.num:04d}", "who": d.who, "whoName": d.who_name or d.who, "needed": d.needed.isoformat() if d.needed else "", "project": d.project,
            "form": d.form_name}


def runs_of(d: Demand) -> list[dict]:
    """The runs kept with a demand, oldest first."""
    try:
        return json.loads(d.runs or "[]")
    except ValueError:
        return []


def running(d: Demand) -> bool:
    """A run not finished.

    2.3: a run left by a server that stopped is marked stopped within 3 minutes (tasks.sweep); a run of 2.2, without
    its task, counts as stopped after 15 minutes.
    """
    r = (runs_of(d) or [{}])[-1]
    return r.get("state") == "running" and (bool(r.get("task")) or (time.time() - r.get("t", 0)) < 900)


def begin(d: Demand, by: str, by_name: str, dry: bool = False) -> None:
    """Mark a run as started, in the request that starts it, so two runs never overlap. Its task is saved with it."""
    s = object_session(d)
    tid = _new_task(s, d, by, by_name, dry) if s is not None and d.id and d.num else ""  # a demand being sent gets its task when the run starts
    rs = runs_of(d)
    rs.append({"state": "running", "at": now().isoformat(timespec="seconds"), "t": time.time(), "by": by_name, "steps": [], "dry": dry, "task": tid})
    d.runs = json.dumps(rs[-MAX_RUNS:])


def _new_task(s, d: Demand, by: str, by_name: str, dry: bool) -> str:
    return tasks.begin(s, "automation", d.id, f"DEM-{d.num:04d} {d.form_name}: " + ("dry run" if dry else "automation"), by, by_name,
                       steps=len((d.auto or {}).get("steps") or []))


def _task_of(demand_id: str) -> str:
    with db.session() as s:
        d = s.get(Demand, demand_id)
        return ((runs_of(d) or [{}])[-1].get("task") or "") if d else ""


def start(demand_id: str, by: str, by_name: str, ip: str = "", dry: bool = False, typed: tuple[str, str] | None = None) -> None:
    """Run the automation of a demand, in a thread (the call may take minutes), once the request has saved begin().

    typed: (user name, password) typed for this run instead of the vault accounts; kept in memory only.
    """
    if INLINE:
        work(demand_id, by, by_name, ip, dry, typed)
        return
    threading.Thread(target=_quiet, args=(demand_id, by, by_name, ip, dry, typed), name="demand-automation", daemon=True).start()


def _quiet(demand_id: str, by: str, by_name: str, ip: str, dry: bool, typed) -> None:
    try:
        work(demand_id, by, by_name, ip, dry, typed)
    except Exception as e:  # noqa: BLE001  never lose a run silently: say it on the demand
        _save(demand_id, by, ip, {"ok": False, "steps": [], "error": f"The automation stopped: {type(e).__name__}.", "dry": dry, "typed": _typed_name(typed)})
        tid = _task_of(demand_id)
        if tid:
            tasks.Work(tid).end("failed", f"The automation stopped: {type(e).__name__}.")


def _prepare(s, steps: list[dict], typed: tuple[str, str] | None) -> tuple[list[tuple], str]:
    """The account of each step: the vault, or the one typed for this run. An error stops before any call."""
    prepared = []
    for st in steps:
        try:
            if st["auth"] == "none":
                login, password = "", ""
            elif typed:
                login, password = typed
                st = {**st, "login": "full"}  # sent as typed: a Company ID keeps its domain
            else:
                login, password = _account(s, st)
            prepared.append((st, login, password))
        except Refused as e:
            return prepared, str(e)
    return prepared, ""


def _markers(st: dict) -> dict:
    return {k["name"]: f"{MARK}{st['id']}.{k['name']}\u203a" for k in st.get("keep", [])}


def _check_words(method: str, status: int, good: bool) -> str:
    """What a GET sent instead of a call that writes tells, in a dry run."""
    if status == 405:
        return f"The address answers (405: it does not take a GET). {method} not sent: nothing was changed."
    if good:
        return f"Checked with a GET instead of {method}: {apiforms.WORDS.get(status, 'Done')} ({status}). {method} not sent: nothing was changed."
    if status in (401, 403):
        return f"Checked with a GET: the sign-in was refused ({status}). Check the account, its kind (Company ID or local account) and its rights."
    if status == 404:
        return "Checked with a GET: not found (404). " + ("What it would change or delete does not exist, or the path is wrong." if method in ("PUT", "PATCH", "DELETE") else "The path is wrong.")
    return f"Checked with a GET: {_words(status, False)}."


def _steps(prepared: list[tuple], values: dict, cas: str, dry: bool, work: tasks.Work | None = None) -> tuple[bool, list[dict]]:
    """Make the calls, one step after the other; the first that fails stops the others. dry: only what reads is sent.

    2.3: each step is written in the task first; Stop after this step (or the task lost) ends the run before the next one.
    """
    out: list[dict] = []
    kept: dict[str, dict] = {}
    ok = True
    for i, (st, login, password) in enumerate(prepared):
        if work is not None and work.step(st["name"], i + 1):
            ok = False
            break
        one = {"name": st["name"], "how": st["how"], "req": "", "status": 0, "ok": False, "result": "", "answer": "", "kept": {}, "dry": ""}
        out.append(one)
        try:
            with db.session() as s:
                req = _request(s, st, values, kept, password)
                s.rollback()
            one["req"] = req["text"]
            mode = _dry(st) if dry else "send"
            if dry and (MARK in json.dumps(req["body"], ensure_ascii=False) or MARK in req["url"] or quote(MARK) in req["url"]):
                one |= {"ok": True, "dry": "not sent", "result": "Not sent in this dry run: it needs a value that an earlier step, not sent, would give."}
                kept[st["id"]] = _markers(st)
                continue
            if mode == "skip":
                one |= {"ok": True, "dry": "not sent", "result": f"Not sent in this dry run: it {kind(st)}."}
                kept[st["id"]] = _markers(st)
                continue
            if mode == "check":
                status, text, _ = _send(st, {**req, "method": "GET", "body": None}, login, password, cas)
                good = 200 <= status < 300 or status == 405
                one |= {"status": status, "ok": good, "dry": "checked", "answer": text, "result": _check_words(req["method"], status, good)}
                kept[st["id"]] = _markers(st)
                if not good:
                    ok = False
                    break
                continue
            status, text, doc = _send(st, req, login, password, cas)
            good = any(lo <= status <= hi for lo, hi in _ranges(st.get("ok", "")))
            one |= {"status": status, "ok": good, "result": _words(status, good), "answer": text}
            got: dict = {}
            if good:
                for k in st.get("keep", []):
                    v = _find(doc, k["path"]) if doc is not None else None
                    if v is None:
                        one |= {"ok": False, "result": one["result"] + f", but the answer has no {k['path']} to keep as {k['name']}"}
                        break
                    got[k["name"]] = _text(v)
                one["kept"] = got
                kept[st["id"]] = got
        except (Refused, web.Refused, Stop) as e:
            one |= {"ok": False, "result": str(getattr(e, "detail", e))}
        if not one["ok"]:
            ok = False
            break
    stopped = work is not None and (work.stop or work.lost) and (not out or out[-1]["ok"])
    for st, *_ in prepared[len(out):] if not ok else []:
        out.append({"name": st["name"], "how": st["how"], "ok": False, "result": "Not run: stopped after the previous step, as asked." if stopped else "Not run: an earlier step failed.",
                    "req": "", "answer": "", "status": 0, "kept": {}, "dry": ""})
    return ok, out


def work(demand_id: str, by: str, by_name: str, ip: str = "", dry: bool = False, typed: tuple[str, str] | None = None) -> dict:
    """Make the calls of a demand, one step after the other, and keep what happened."""
    with db.session() as s:
        d = s.get(Demand, demand_id)
        auto = d.auto or {}
        answers = json.loads(d.answers or "[]")
        fields = auto.get("fields") or []  # the fields of the form when it was sent: which lists come from IT Factory data
        values = snapshot(s, fields, answers, _demand_values(d))
        cas = web.published_cas(s)
        prepared, error = _prepare(s, auto.get("steps") or [], typed)
        s.rollback()
        rs = runs_of(d)
        tid = (rs or [{}])[-1].get("task") or ""
        if not tid and rs and rs[-1].get("state") == "running":
            d = s.get(Demand, demand_id, with_for_update=True)
            rs = runs_of(d)
            tid = rs[-1]["task"] = _new_task(s, d, by, by_name, dry)
            d.runs = json.dumps(rs)
            s.commit()
    w = tasks.Work(tid) if tid else None
    ok, out = _steps(prepared, values, cas, dry, w) if not error else (False, [])
    stopped = bool(w and w.stop and not ok and not error and all(x["ok"] or x["result"].startswith("Not run: stopped") for x in out))
    if stopped:
        error = "Stopped after a step, as asked."
    res = {"ok": ok and not error, "steps": out, "error": error, "dry": dry, "typed": _typed_name(typed)}
    _save(demand_id, by, ip, res)
    if w:
        w.end("done" if res["ok"] else "stopped" if stopped else "failed", ("Done" if res["ok"] else error or next((f"{x['name']}: {x['result']}" for x in out if not x["ok"]), ""))[:600])
    return res


def _typed_name(typed: tuple[str, str] | None) -> str:
    """How Activity names an account typed for one run: its user name, never its password."""
    return (typed[0] or "a token typed") if typed else ""


def _as(s, steps: list[dict], typed: str | None) -> str:
    """Which accounts signed in, for Activity."""
    if typed is not None and typed != "":
        return f"as {typed} (typed for this run)"
    accounts = sorted({st.get("acc", "") for st in steps if st.get("auth") != "none"} - {""})
    names = ", ".join(a.label for a in s.scalars(select(Account).where(Account.id.in_(accounts)))) if accounts else ""
    return f"as {names}" if names else ""


def _save(demand_id: str, by: str, ip: str, res: dict) -> None:
    dry = bool(res.get("dry"))
    with db.session() as s:
        d = s.get(Demand, demand_id, with_for_update=True)
        if d is None:
            return
        rs = runs_of(d) or [{"by": by, "at": now().isoformat(timespec="seconds")}]
        last = rs[-1] if rs[-1].get("state") == "running" else {"by": by, "at": now().isoformat(timespec="seconds")}
        last |= {"state": "ok" if res["ok"] else "failed", "end": now().isoformat(timespec="seconds"), "steps": res["steps"], "error": res.get("error", ""), "dry": dry,
                 "typed": res.get("typed", "")}
        if rs[-1] is not last:
            rs.append(last)
        d.runs = json.dumps(rs[-MAX_RUNS:])
        lines = [f"{x['name']}: {x['result']}" for x in res["steps"]] + ([res["error"]] if res.get("error") else [])
        head = ("Dry run succeeded" if res["ok"] else "Dry run failed") if dry else ("Automation succeeded" if res["ok"] else "Automation failed")
        summary = head + (": " + "; ".join(lines) if lines else "")
        log = json.loads(d.log or "[]") + [[now().isoformat(timespec="seconds"), SYSTEM, summary[:1000], "event"]]
        auto = d.auto or {}
        if res["ok"] and not dry and auto.get("done") and d.st in ("todo", "doing"):
            d.st, d.reason = "done", "Done by the automation: " + "; ".join(lines)[:900]
            log.append([now().isoformat(timespec="seconds"), SYSTEM, "Done by the automation", "event"])
        d.log, d.changed = json.dumps(log[-200:]), now()
        who = _as(s, auto.get("steps", []), res.get("typed", ""))
        action = ("IT demand automation dry run" if res["ok"] else "IT demand automation dry run failed") if dry else ("IT demand automation ran" if res["ok"] else "IT demand automation failed")
        record(s, by, ip, action, f"DEM-{d.num:04d} {d.form_name}", "; ".join(lines)[:3500] + (f"; {who}" if who else ""))
        s.commit()


# ---------- tests from the form designer

def _test_key(test_id: str) -> str:
    return f"autotest:{test_id}"


def test_begin(s, form: str, by_name: str, dry: bool) -> str:
    """Keep a test as started, and forget tests older than a day (or beyond the last TEST_KEEP). Returns its id."""
    old = s.scalars(select(Setting).where(Setting.key.like("autotest:%"))).all()
    old.sort(key=lambda r: (r.value or {}).get("t", 0), reverse=True)
    for i, r in enumerate(old):
        if i >= TEST_KEEP - 1 or time.time() - (r.value or {}).get("t", 0) > 86400:
            s.delete(r)
    test_id = secrets.token_hex(8)
    tid = tasks.begin(s, "autotest", test_id, f"Test of {form[:120]}" + (" (dry run)" if dry else ""), by_name=by_name)
    put_setting(s, _test_key(test_id), {"form": form[:120], "by": by_name, "at": now().isoformat(timespec="seconds"), "t": time.time(), "dry": dry, "state": "running",
                                        "task": tid}, secret=json.dumps({"steps": [], "error": ""}))
    return test_id


def test_start(test_id: str, fields: list[dict], auto: dict, answers: list[dict], demand: dict, by: str, ip: str, dry: bool, typed: tuple[str, str] | None) -> None:
    """Run a test of the designer in a thread; the page asks for its result."""
    args = (test_id, fields, auto, answers, demand, by, ip, dry, typed)
    if INLINE:
        _test_work(*args)
        return
    threading.Thread(target=_test_quiet, args=args, name="demand-automation-test", daemon=True).start()


def _test_quiet(*a) -> None:
    try:
        _test_work(*a)
    except Exception as e:  # noqa: BLE001
        _test_save(a[0], a[5], a[6], {"ok": False, "steps": [], "error": f"The test stopped: {type(e).__name__}."}, a[2], a[7], a[8])


def _test_work(test_id, fields, auto, answers, demand, by, ip, dry, typed) -> None:
    with db.session() as s:
        values = snapshot(s, fields, answers, demand)
        cas = web.published_cas(s)
        prepared, error = _prepare(s, auto.get("steps") or [], typed)
        s.rollback()
    ok, out = _steps(prepared, values, cas, dry) if not error else (False, [])
    _test_save(test_id, by, ip, {"ok": ok and not error, "steps": out, "error": error}, auto, dry, typed)


def _test_save(test_id: str, by: str, ip: str, res: dict, auto: dict, dry: bool, typed) -> None:
    with db.session() as s:
        row = s.get(Setting, _test_key(test_id), with_for_update=True)
        if row is None:
            return
        info = dict(row.value or {})
        info |= {"state": "ok" if res["ok"] else "failed", "end": now().isoformat(timespec="seconds")}
        put_setting(s, row.key, info, secret=json.dumps({"steps": res["steps"], "error": res.get("error", "")}))
        if info.get("task"):
            s.execute(update(Task).where(Task.id == info["task"], Task.state.in_(tasks.LIVE)).values(state="done" if res["ok"] else "failed", ended=now(), beat=now()))
        lines = [f"{x['name']}: {x['result']}" for x in res["steps"]] + ([res["error"]] if res.get("error") else [])
        who = _as(s, auto.get("steps", []), _typed_name(typed))
        record(s, by, ip, "IT demand form tested", info.get("form", ""), ("dry run" if dry else "for real") + ("; " + "; ".join(lines) if lines else "")[:3400] + (f"; {who}" if who else ""))
        s.commit()


def test_result(s, test_id: str) -> dict | None:
    """A test of the designer: its state and, once ended, its steps. None when it is not kept (any more)."""
    row = s.get(Setting, _test_key(test_id)) if re.fullmatch(r"[0-9a-f]{16}", test_id or "") else None
    if row is None:
        return None
    info = dict(row.value or {})
    if info.get("state") == "running" and not info.get("task") and time.time() - info.get("t", 0) > 900:
        info["state"] = "stopped"
    try:
        body = json.loads(secret_setting(s, row.key) or "{}")
    except ValueError:
        body = {}
    return info | {"steps": body.get("steps", []), "error": body.get("error", "")}


def preview(s, fields: list[dict], auto: dict, answers: list[dict], demand: dict) -> list[dict]:
    """The calls a demand with these answers would make, without sending anything. Values of earlier steps are shown as ‹s1.name›."""
    values = snapshot(s, fields, answers, demand)
    kept = {st["id"]: {k["name"]: f"‹{st['id']}.{k['name']}›" for k in st.get("keep", [])} for st in auto.get("steps", [])}
    out = []
    for st in auto.get("steps", []):
        try:
            out.append({"name": st["name"], "text": _request(s, st, values, kept, MASK)["text"], "error": ""})
        except (Refused, web.Refused) as e:
            out.append({"name": st["name"], "text": "", "error": str(e)})
    return out


# ---------- 2.3: runs left by a server that stopped

def _lost_run(row: dict) -> None:
    """The run of a demand whose server stopped: said stopped at its step. It may have sent something: never run again by itself."""
    where = f"step {row['step']} ({row['step_name']})" if row["step"] else "its first step"
    why = f"IT Factory stopped on {row['server']} during {where}. Nothing more was sent. Look at what that step did before running it again."
    with db.session() as s:
        d = s.get(Demand, row["ref"], with_for_update=True)
        if d is None:
            return
        rs = runs_of(d)
        r = rs[-1] if rs else {}
        if r.get("task") != row["id"] or r.get("state") != "running":
            return
        r |= {"state": "failed", "end": now().isoformat(timespec="seconds"), "error": why}
        d.runs = json.dumps(rs)
        log = json.loads(d.log or "[]") + [[now().isoformat(timespec="seconds"), SYSTEM, ("Dry run stopped: " if r.get("dry") else "Automation stopped: ") + why, "event"]]
        d.log, d.changed = json.dumps(log[-200:]), now()
        record(s, row["by"] or SYSTEM, "", "IT demand automation stopped", f"DEM-{d.num:04d} {d.form_name}", why)
        s.commit()


def _lost_test(row: dict) -> None:
    """A test of the designer whose server stopped: said so."""
    with db.session() as s:
        x = s.get(Setting, _test_key(row["ref"]), with_for_update=True)
        if x is None or (x.value or {}).get("state") != "running":
            return
        info = {**x.value, "state": "failed", "end": now().isoformat(timespec="seconds")}
        put_setting(s, x.key, info, secret=json.dumps({"steps": [], "error": f"IT Factory stopped on {row['server']} during the test. Run it again."}))
        s.commit()


tasks.HANDLERS["automation"] = _lost_run
tasks.HANDLERS["autotest"] = _lost_test
