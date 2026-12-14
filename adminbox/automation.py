"""Automation of IT demands (1.9b): after a demand is approved, Adminbox calls other systems with its answers.

A published form may hold up to five steps, run in order; the first that fails stops the others. A step is one of:
    model  an action of an API model read from a Swagger (OpenAPI) file, as API forms use: each input is filled by a
           field of the form, a fixed value, a text with {{placeholders}}, or the password of the vault account
    http   a call written by hand, or read from a pasted curl command: method, path, headers and a JSON body with
           {{placeholders}}; a webhook is a POST of this kind, with no sign-in or a token from the vault
    awx    an Ansible AWX (or Automation Controller) job template, launched with extra vars, and optionally followed
           until the job ends

Rules that matter:
- The address of each step is fixed by an admin when designing the form. Answers only fill the path (URL-encoded),
  the headers and the body: a person cannot send Adminbox somewhere else.
- Calls sign in with an account of the vault that opens without approval (as Prism does). Its password is never in
  the form, never in the page, and masked in what is kept.
- HTTPS only, the published certificate authorities only, never an address only this server can reach.
- What was sent and what came back is kept with the demand, encrypted, for the team and the admins.
- A form says when it runs: when a person of the team presses Run, or by itself once the demand is approved (or
  sent, when nobody approves). It can also mark the demand done when every step succeeded.
"""

import json
import re
import threading
import time
import uuid
from urllib.parse import quote, urlsplit

import httpx
from sqlalchemy import select

from . import apiforms, crypto, db, web
from .core import Stop, record
from .net import Refused
from .tables import Account, AccountPassword, ApiModel, Demand, Element, Project, Server, Subnet, Team, now

SYSTEM = "IT demand automation"
HOWS = ("model", "http", "awx")
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
AUTHS = ("basic", "bearer", "none")
MAX_STEPS = 5
MAX_RUNS = 10
TIMEOUT = 30  # seconds for each call
AWX_WAIT = 600  # seconds to follow an AWX job at most
AWX_EVERY = 5  # seconds between two looks at the job
INLINE = False  # tests: run in the request instead of a thread
STEP_ID = re.compile(r"^s[1-5]$")
KEEP_NAME = re.compile(r"^[a-z][a-z0-9_]{0,23}$")
PATH = re.compile(r"^\$?(\.[A-Za-z0-9_$-]+|\[\d+\])*$")
HEADER = re.compile(r"^[A-Za-z0-9-]{1,60}$")
FORBIDDEN_HEADERS = {"host", "authorization", "cookie", "content-length", "transfer-encoding", "connection"}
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


def _check_refs(where: str, text: str, fields: dict, kept: dict[str, set]) -> None:
    for name, part in placeholders(text):
        if name == "demand":
            if part not in DEMAND_ATTRS:
                raise Refused(f"{where}: {{{{demand.{part}}}}} does not exist. Use one of " + ", ".join("demand." + a for a in DEMAND_ATTRS) + ".")
        elif STEP_ID.match(name):
            if name not in kept:
                raise Refused(f"{where}: {{{{{name}.{part}}}}} needs a value kept by an earlier step.")
            if part not in kept[name]:
                raise Refused(f"{where}: step {name[1:]} keeps no value called {part or '(none)'}.")
        elif name not in fields:
            raise Refused(f"{where}: {{{{{name}}}}} is not a field of this form.")
    rest = PH.sub("", text or "")
    if "{{" in rest or "}}" in rest:
        raise Refused(f"{where}: a placeholder is not closed or not valid. Write it as {{{{field}}}} or {{{{field.part}}}}.")


def _json_template(where: str, text: str) -> None:
    """A JSON body with placeholders must be JSON once filled."""
    if not (text or "").strip():
        return
    try:
        json.loads(PH.sub("1", text))
    except ValueError as e:
        raise Refused(f"{where} is not valid JSON: {e.msg}, line {e.lineno}.") from None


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
                _check_refs(f"{where}, header {k}", v, inputs, kept)
                heads.append({"k": k, "v": v})
            body = str(st.get("body", ""))[:20000]
            _check_refs(f"{where}, body", body, inputs, kept)
            _json_template(f"{where}, body", body)
            x |= {"method": method, "path": path, "headers": heads, "body": body}
        else:
            try:
                tpl = int(st.get("tpl"))
            except (TypeError, ValueError):
                raise Refused(f"{where}: give the number of the AWX job template.") from None
            if tpl < 1:
                raise Refused(f"{where}: give the number of the AWX job template.")
            vars_ = str(st.get("vars", ""))[:20000]
            _check_refs(f"{where}, extra vars", vars_, inputs, kept)
            _json_template(f"{where}, extra vars", vars_)
            if vars_.strip() and not PH.sub("1", vars_).strip().startswith("{"):
                raise Refused(f"{where}: the extra vars are a JSON object, such as {{\"vlan\": {{{{vlan}}}}}}.")
            x |= {"tpl": tpl, "vars": vars_, "wait": bool(st.get("wait", True))}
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
        if how == "awx" and not any(k["name"] == "job" for k in keep):
            keep.append({"name": "job", "path": "$.job"})
        x["keep"] = keep
        kept[sid] = {k["name"] for k in keep}
        out.append(x)
    if auto.get("on") and not out:
        raise Refused("Add a step, or turn the automation off.")
    return {"on": bool(auto.get("on")), "when": when, "done": bool(auto.get("done")), "steps": out}


def _account(s, st: dict) -> tuple[str, str]:
    """The user name and password of the vault account of a step."""
    a = s.get(Account, st.get("acc", ""))
    row = s.get(AccountPassword, (a.id, st.get("env", ""))) if a else None
    if a is None or row is None:
        raise Refused(f"{st.get('name', 'A step')}: the vault account, or its password for this environment, is not in the vault any more.")
    if a.approval:
        raise Refused(f"{st.get('name', 'A step')}: {a.name} needs an approval to open, so Adminbox cannot use it by itself. Choose an account without approval.")
    return a.name, crypto.box().unseal(row.secret, f"account password:{a.id}:{st.get('env', '')}")


def _op(s, st: dict) -> dict:
    m = s.get(ApiModel, st.get("model", ""))
    op = next((o for o in (m.ops if m else []) if o["id"] == st.get("op")), None)
    if op is None:
        raise Refused(f"{st.get('name', 'A step')}: its API model or action does not exist any more.")
    return op


def plan(auto: dict | None) -> list[str]:
    """What the automation will call, in words, for the manager and the team."""
    out = []
    for st in (auto or {}).get("steps") or []:
        if st["how"] == "model":
            what = f"POST {st['base']}, action {st.get('op', '')}"
        elif st["how"] == "http":
            what = f"{st['method']} {st['base']}{st['path']}"
        else:
            what = f"AWX job template {st['tpl']} on {st['base']}" + (", followed until it ends" if st.get("wait") else "")
        out.append(f"{st['name']}: {what}")
    return out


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
    """Every value a placeholder can use, read once from the answers and Adminbox, before any call is made.

    {name: {part: value}}: part "" is the value people chose, "json" the value as JSON, "id" what is stored, "label"
    what people read; lists of Adminbox data add the parts of what was chosen (a subnet's cidr, vlan, gateway…).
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
    """The parts of one choice of a list from Adminbox data."""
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


def fill(text: str, values: dict, kept: dict, how: str) -> str:
    """Put the values in a text. how: "path" (each value URL-encoded), "json" (inside a JSON body), "line" (a header)."""
    def one(m):
        name, part = m[1], m[2] or ""
        if STEP_ID.match(name):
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
                # what people chose: for a list of Adminbox data its name, for several choices "a, b" (a list input splits it)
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
        heads = {h["k"]: fill(h["v"], values, kept, "line") for h in st.get("headers", [])}
        raw = fill(st.get("body", ""), values, kept, "json").strip()
        try:
            body = json.loads(raw) if raw else None
        except ValueError as e:
            raise Refused(f"Once filled, the body is not valid JSON: {e.msg}. Check the answers put in it.") from None
        method = st["method"]
    else:
        url = f"{st['base']}/api/v2/job_templates/{st['tpl']}/launch/"
        raw = fill(st.get("vars", ""), values, kept, "json").strip()
        try:
            extra = json.loads(raw) if raw else {}
        except ValueError as e:
            raise Refused(f"Once filled, the extra vars are not valid JSON: {e.msg}.") from None
        heads, body, method = {}, {"extra_vars": extra} if extra else {}, "POST"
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


def _follow_awx(st: dict, job, login: str, password: str, cas: str) -> tuple[bool, str]:
    """Follow an AWX job until it ends, or until AWX_WAIT seconds."""
    url = f"{st['base']}/api/v2/jobs/{job}/"
    req = {"method": "GET", "url": url, "headers": {}, "body": None}
    end = time.monotonic() + AWX_WAIT
    while True:
        status, _, doc = _send(st, req, login, password, cas)
        state = (doc or {}).get("status", "") if isinstance(doc, dict) else ""
        if status >= 300:
            return False, f"AWX job {job}: its status cannot be read ({status})."
        if state == "successful":
            return True, f"AWX job {job} successful."
        if state in ("failed", "error", "canceled"):
            return False, f"AWX job {job} {state}. See its output in AWX."
        if time.monotonic() > end:
            return False, f"AWX job {job} still {state or 'running'} after {AWX_WAIT // 60} minutes: follow it in AWX."
        time.sleep(AWX_EVERY)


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
    """A run started less than 15 minutes ago and not finished. After that it was stopped by a restart."""
    r = (runs_of(d) or [{}])[-1]
    return r.get("state") == "running" and (time.time() - r.get("t", 0)) < 900


def begin(d: Demand, by: str, by_name: str) -> None:
    """Mark a run as started, in the request that starts it, so two runs never overlap."""
    rs = runs_of(d)
    rs.append({"state": "running", "at": now().isoformat(timespec="seconds"), "t": time.time(), "by": by_name, "steps": []})
    d.runs = json.dumps(rs[-MAX_RUNS:])


def start(demand_id: str, by: str, by_name: str, ip: str = "") -> None:
    """Run the automation of a demand, in a thread (the call may take minutes), once the request has saved begin()."""
    if INLINE:
        work(demand_id, by, by_name, ip)
        return
    threading.Thread(target=_quiet, args=(demand_id, by, by_name, ip), name="demand-automation", daemon=True).start()


def _quiet(*a) -> None:
    try:
        work(*a)
    except Exception as e:  # noqa: BLE001  never lose a run silently: say it on the demand
        _save(a[0], a[1], a[3], {"ok": False, "steps": [], "error": f"The automation stopped: {type(e).__name__}."})


def work(demand_id: str, by: str, by_name: str, ip: str = "") -> dict:
    """Make the calls of a demand, one step after the other, and keep what happened."""
    with db.session() as s:
        d = s.get(Demand, demand_id)
        auto = d.auto or {}
        steps = auto.get("steps") or []
        answers = json.loads(d.answers or "[]")
        fields = auto.get("fields") or []  # the fields of the form when it was sent: which lists come from Adminbox data
        values = snapshot(s, fields, answers, _demand_values(d))
        cas = web.published_cas(s)
        prepared, error = [], ""
        for st in steps:
            try:
                login, password = _account(s, st) if st["auth"] != "none" else ("", "")
                prepared.append((st, login, password, _op(s, st) if st["how"] == "model" else None))
            except Refused as e:
                error = str(e)
                break
        s.rollback()
    out: list[dict] = []
    kept: dict[str, dict] = {}
    ok = not error
    for st, login, password, _ in prepared if ok else []:
        one = {"name": st["name"], "how": st["how"], "req": "", "status": 0, "ok": False, "result": "", "answer": "", "kept": {}}
        out.append(one)
        try:
            with db.session() as s:
                req = _request(s, st, values, kept, password)
                s.rollback()
            one["req"] = req["text"]
            status, text, doc = _send(st, req, login, password, cas)
            good = any(lo <= status <= hi for lo, hi in _ranges(st.get("ok", "")))
            one |= {"status": status, "ok": good, "result": _words(status, good), "answer": text}
            if good:
                got = {}
                for k in st.get("keep", []):
                    v = _find(doc, k["path"]) if doc is not None else None
                    if v is None:
                        one |= {"ok": False, "result": one["result"] + f", but the answer has no {k['path']} to keep as {k['name']}"}
                        break
                    got[k["name"]] = _text(v)
                one["kept"] = got
                kept[st["id"]] = got
            if one["ok"] and st["how"] == "awx" and st.get("wait") and got.get("job"):
                good2, words = _follow_awx(st, got["job"], login, password, cas)
                one |= {"ok": good2, "result": one["result"] + ". " + words}
        except (Refused, web.Refused, Stop) as e:
            one |= {"ok": False, "result": str(getattr(e, "detail", e))}
        if not one["ok"]:
            ok = False
            break
    for st, *_ in prepared[len(out):] if not ok else []:
        out.append({"name": st["name"], "how": st["how"], "ok": False, "result": "Not run: an earlier step failed.", "req": "", "answer": "", "status": 0, "kept": {}})
    res = {"ok": ok, "steps": out, "error": error}
    _save(demand_id, by, ip, res)
    return res


def _save(demand_id: str, by: str, ip: str, res: dict) -> None:
    with db.session() as s:
        d = s.get(Demand, demand_id, with_for_update=True)
        if d is None:
            return
        rs = runs_of(d) or [{"by": by, "at": now().isoformat(timespec="seconds")}]
        last = rs[-1] if rs[-1].get("state") == "running" else {"by": by, "at": now().isoformat(timespec="seconds")}
        last |= {"state": "ok" if res["ok"] else "failed", "end": now().isoformat(timespec="seconds"), "steps": res["steps"], "error": res.get("error", "")}
        if rs[-1] is not last:
            rs.append(last)
        d.runs = json.dumps(rs[-MAX_RUNS:])
        lines = [f"{x['name']}: {x['result']}" for x in res["steps"]] + ([res["error"]] if res.get("error") else [])
        summary = ("Automation succeeded" if res["ok"] else "Automation failed") + (": " + "; ".join(lines) if lines else "")
        log = json.loads(d.log or "[]") + [[now().isoformat(timespec="seconds"), SYSTEM, summary[:1000], "event"]]
        auto = d.auto or {}
        if res["ok"] and auto.get("done") and d.st in ("todo", "doing"):
            d.st, d.reason = "done", "Done by the automation: " + "; ".join(lines)[:900]
            log.append([now().isoformat(timespec="seconds"), SYSTEM, "Done by the automation", "event"])
        d.log, d.changed = json.dumps(log[-200:]), now()
        accounts = sorted({st.get("acc", "") for st in auto.get("steps", []) if st.get("auth") != "none"} - {""})
        names = ", ".join(a.name for a in s.scalars(select(Account).where(Account.id.in_(accounts)))) if accounts else ""
        record(s, by, ip, "IT demand automation ran" if res["ok"] else "IT demand automation failed", f"DEM-{d.num:04d} {d.form_name}",
               "; ".join(lines)[:3500] + (f"; as {names}" if names else ""))
        s.commit()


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
