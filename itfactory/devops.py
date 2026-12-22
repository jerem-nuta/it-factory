"""2.6j: Applications, DevOps tools (Jerem, 22 December 2026, 18:38 and 18:43).

The tools of a team: whether they answer, their version, their certificate, who opens them and how. Samples 1 and 2 of 2.6j; running a job
(sample 3) comes later.

A tool is a line of its own (table devops_tool): what it is, its address, the account IT Factory reads it with, the one people open it with, and
who sees it. IT Factory only asks (GET, HTTPS, a trusted certificate). What each kind of tool answers is in PROBES; an address that is outside
the lab is a link, and is never called. A tool with no account is read as far as it says things without one.
"""

import datetime as dt
import re
import ssl
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import httpx
from cryptography import x509
from sqlalchemy import select, text

from . import access, accfor, db, menus, web
from .core import Ctx, Stop, get_setting, record
from .net import Refused
from .tables import Account, DevopsTool, Element, new_id, now

KEY = "devops"  # the setting: {"every": minutes}
GROUPS = {"auto": "Automation", "code": "Code and pipelines", "registry": "Registries", "watch": "Deploy and watch", "other": "Other tools"}
# label, group, what it is, how it is read ("" for a link only), what an account adds
TOOLS: dict[str, dict] = {
    "awx": {"label": "AWX", "group": "auto", "about": "Ansible playbooks, run and followed", "probe": "awx", "adds": "Its job templates and its last jobs"},
    "ascender": {"label": "Ascender", "group": "auto", "about": "CIQ's own AWX", "probe": "awx", "adds": "Its job templates and its last jobs"},
    "gitlab": {"label": "GitLab", "group": "code", "about": "Code, merge requests and pipelines", "probe": "gitlab", "adds": "Its version and its projects, with a token (read_api) as the password"},
    "gitea": {"label": "Gitea, Forgejo", "group": "code", "about": "Code and reviews", "probe": "gitea", "adds": ""},
    "github": {"label": "GitHub", "group": "code", "about": "Outside the lab: a link, never called", "probe": "", "adds": ""},
    "jenkins": {"label": "Jenkins", "group": "code", "about": "Pipelines", "probe": "jenkins", "adds": ""},
    "sonarqube": {"label": "SonarQube", "group": "code", "about": "The quality of the code", "probe": "sonarqube", "adds": ""},
    "harbor": {"label": "Harbor", "group": "registry", "about": "Container images and Helm charts", "probe": "harbor", "adds": "Its projects, its repositories and its disk"},
    "nexus": {"label": "Nexus Repository", "group": "registry", "about": "Packages and images", "probe": "nexus", "adds": ""},
    "argocd": {"label": "Argo CD", "group": "watch", "about": "Kubernetes from Git", "probe": "argocd", "adds": ""},
    "grafana": {"label": "Grafana", "group": "watch", "about": "Dashboards", "probe": "grafana", "adds": ""},
    "prometheus": {"label": "Prometheus", "group": "watch", "about": "Metrics", "probe": "prometheus", "adds": ""},
    "vault": {"label": "Vault, OpenBao", "group": "watch", "about": "Secrets of applications", "probe": "vault", "adds": ""},
    "authentik": {"label": "Authentik", "group": "watch", "about": "One sign-in for every tool", "probe": "authentik", "adds": ""},
    "other": {"label": "Another tool", "group": "other", "about": "Any page over HTTPS", "probe": "page", "adds": ""},
}
CLI = ("ansible", "opentofu", "terraform", "packer", "kubectl", "helm")  # the command line tools: files of the Software library
DEFAULTS = {"every": 5}
MOST = 200  # tools
SOON = 30  # days: a certificate that ends
NAME = re.compile(r"^[^\x00-\x1f<>]{1,80}$")
_busy = threading.Lock()


class Bad(Exception):
    """The tool answers, but not as it should: said on its line."""


# ---------- how each tool is read


def fetch(cl: httpx.Client, url: str, auth=None, headers: dict | None = None) -> tuple[int, dict, object]:
    """One GET: its status, its headers (small letters), its JSON or None. The tests replace it."""
    r = cl.get(url, auth=auth, headers={"Accept": "application/json"} | (headers or {}))
    try:
        body = r.json() if r.content and "json" in r.headers.get("content-type", "") else None
    except ValueError:
        body = None
    return r.status_code, {k.lower(): v for k, v in r.headers.items()}, body


class Look:
    """One reading: calls below one address, and what was found."""

    def __init__(self, cl: httpx.Client, base: str, login: str = "", password: str = "") -> None:
        self.cl, self.base, self.login, self.password = cl, base.rstrip("/"), login, password
        self.ver, self.warn = "", ""
        self.facts: list[list[str]] = []
        self.lists: dict[str, list[dict]] = {}

    def get(self, path: str, signed: bool = False, headers: dict | None = None) -> tuple[int, dict, object]:
        """A GET below the address of the tool; signed: with the account."""
        auth = httpx.BasicAuth(self.login, self.password) if signed and headers is None else None
        return fetch(self.cl, self.base + path, auth, headers)

    def up(self, path: str, good: tuple[int, ...] = (200, 204)) -> object:
        """The address that says the tool is alive."""
        st, _, body = self.get(path)
        if st not in good:
            raise Bad(f"It answered {st} to {path}.")
        return body

    def doc(self, path: str, signed: bool = False, headers: dict | None = None) -> dict:
        """A JSON object; an account refused is said, and the rest of the reading stays."""
        st, _, body = self.get(path, signed, headers)
        if st in (401, 403) and (signed or headers):
            self.warn = "It refused the account IT Factory reads it with."
        return body if st == 200 and isinstance(body, dict) else {}

    def fact(self, what: str, value: object) -> None:
        """One line of the page of the tool."""
        if value not in (None, ""):
            self.facts.append([what, str(value)[:200]])


def _n(x: object) -> int:
    try:
        return int(x)  # type: ignore[call-overload]
    except (TypeError, ValueError):
        return 0


def _awx(k: Look) -> None:
    """AWX and Ascender: /api/v2/ping/ says the version to everyone; the templates and the jobs need an account that sees them."""
    ping = k.up("/api/v2/ping/")
    if not isinstance(ping, dict) or "version" not in ping:
        raise Bad("This address is not an AWX.")
    k.ver = str(ping["version"])
    if not k.login:
        return
    t = k.doc("/api/v2/job_templates/?page_size=200&order_by=name", True)
    if not t:
        return
    k.fact("Job templates", t.get("count"))
    of = lambda x, name: ((x.get("summary_fields") or {}).get(name) or {})  # noqa: E731
    k.lists["templates"] = [
        {"id": _n(x.get("id")), "name": str(x.get("name") or "")[:120], "desc": str(x.get("description") or "")[:200], "on": str(of(x, "inventory").get("name") or "")[:120],
         "st": str(x.get("status") or ""), "at": str(x.get("last_job_run") or "")}
        for x in t.get("results") or [] if isinstance(x, dict)
    ]
    j = k.doc("/api/v2/jobs/?page_size=20&order_by=-finished&finished__isnull=false", True)
    k.lists["jobs"] = [
        {"id": _n(x.get("id")), "name": str(x.get("name") or "")[:120], "st": str(x.get("status") or ""), "at": str(x.get("finished") or ""), "s": round(float(x.get("elapsed") or 0)),
         "by": str(of(x, "created_by").get("username") or x.get("launch_type") or "")[:80]}
        for x in j.get("results") or [] if isinstance(x, dict)
    ]
    k.fact("Hosts", k.doc("/api/v2/hosts/?page_size=1", True).get("count"))


def _gitlab(k: Look) -> None:
    """GitLab says its version only to an access token; without one, its sign-in page says it is alive."""
    k.up("/users/sign_in", (200, 302))
    if not k.password:
        return
    token = {"PRIVATE-TOKEN": k.password}
    k.ver = str(k.doc("/api/v4/version", headers=token).get("version") or "")
    if k.ver:
        st, head, _ = k.get("/api/v4/projects?per_page=1&simple=true", headers=token)
        if st == 200:
            k.fact("Projects this token sees", head.get("x-total"))


def _gitea(k: Look) -> None:
    v = k.up("/api/v1/version")
    k.ver = str(v.get("version") or "") if isinstance(v, dict) else ""


def _jenkins(k: Look) -> None:
    """Jenkins gives its version in a header, even on the page that asks to sign in."""
    st, head, _ = k.get("/login")
    if "x-jenkins" not in head:
        raise Bad("It does not come up yet." if st == 503 else "This address is not a Jenkins.")
    k.ver = head["x-jenkins"]


def _sonarqube(k: Look) -> None:
    v = k.up("/api/system/status")
    v = v if isinstance(v, dict) else {}
    k.ver = str(v.get("version") or "")
    if v.get("status") not in ("UP", None):
        raise Bad(f"It says {v.get('status')}.")


def _harbor(k: Look) -> None:
    """Harbor: its health part by part; its version and its disk need an account."""
    h = k.up("/api/v2.0/health")
    parts = [str(x.get("name")) for x in (h.get("components") or []) if isinstance(x, dict) and x.get("status") != "healthy"] if isinstance(h, dict) else []
    if parts:
        k.warn = "Not healthy: " + ", ".join(parts[:8]) + "."
    k.ver = str(k.doc("/api/v2.0/systeminfo", bool(k.login)).get("harbor_version") or "").removeprefix("v").split("-")[0]
    if not k.login:
        return
    n = k.doc("/api/v2.0/statistics", True)
    k.fact("Projects", n.get("total_project_count"))
    k.fact("Repositories", n.get("total_repo_count"))
    disks = [x for x in k.doc("/api/v2.0/systeminfo/volumes", True).get("storage") or [] if isinstance(x, dict) and _n(x.get("total"))]
    if disks:
        used = 100 - round(100 * _n(disks[0].get("free")) / _n(disks[0]["total"]))
        k.fact("Its disk", f"{used} % used")
        if used >= 85 and not k.warn:
            k.warn = f"Its disk is {used} % full."


def _nexus(k: Look) -> None:
    """Nexus says its version and its edition in the header Server."""
    st, head, _ = k.get("/service/rest/v1/status")
    if st != 200:
        raise Bad("It is up, but not ready to serve." if st == 503 else f"It answered {st} to /service/rest/v1/status.")
    m = re.match(r"Nexus/(\S+)(?: \((\w+)\))?", head.get("server", ""))
    if m:
        k.ver = m.group(1).split("-")[0]
        k.fact("Edition", (m.group(2) or "").capitalize())


def _argocd(k: Look) -> None:
    v = k.up("/api/version")
    k.ver = str(v.get("Version") or "").removeprefix("v").split("+")[0] if isinstance(v, dict) else ""


def _grafana(k: Look) -> None:
    v = k.up("/api/health")
    v = v if isinstance(v, dict) else {}
    k.ver = str(v.get("version") or "")
    if v.get("database") not in ("ok", None):
        k.warn = "It does not reach its database."


def _prometheus(k: Look) -> None:
    k.up("/-/healthy")
    k.ver = str((k.doc("/api/v1/status/buildinfo").get("data") or {}).get("version") or "")


def _vault(k: Look) -> None:
    """Vault and OpenBao: the answer has a body whatever the state, when it is asked so."""
    v = k.up("/v1/sys/health?standbyok=true&perfstandbyok=true&sealedcode=200&uninitcode=200")
    v = v if isinstance(v, dict) else {}
    k.ver = str(v.get("version") or "")
    if v.get("initialized") is False:
        k.warn = "It is not set up yet."
    elif v.get("sealed"):
        k.warn = "Sealed: no application can read a secret until it is unsealed."


def _authentik(k: Look) -> None:
    k.up("/-/health/live/")
    if k.get("/-/health/ready/")[0] not in (200, 204):
        k.warn = "It is alive, but not ready: look at its database."


def _page(k: Look) -> None:
    st, _, _ = k.get("/")
    if st >= 500:
        raise Bad(f"It answered {st}.")


PROBES: dict[str, Callable[[Look], None]] = {
    "awx": _awx, "gitlab": _gitlab, "gitea": _gitea, "jenkins": _jenkins, "sonarqube": _sonarqube, "harbor": _harbor, "nexus": _nexus, "argocd": _argocd,
    "grafana": _grafana, "prometheus": _prometheus, "vault": _vault, "authentik": _authentik, "page": _page,
}


def certificate(url: str) -> dict:
    """Until when its certificate is good, and who signed it: read, not trusted (the calls check it). The tests replace it."""
    from .routes.certificates import _chain

    u = urlsplit(url)
    look = ssl.create_default_context()
    look.check_hostname, look.verify_mode = False, ssl.CERT_NONE
    try:
        chain = _chain(u.hostname or "", u.port or 443, look, web.name_for(u.hostname or ""))
        leaf = x509.load_der_x509_certificate(chain[0])
    except (OSError, ssl.SSLError, IndexError, ValueError):
        return {}
    cn = leaf.issuer.get_attributes_for_oid(x509.NameOID.COMMON_NAME)
    return {"until": leaf.not_valid_after_utc.date().isoformat(), "issuer": str(cn[0].value)[:120] if cn else leaf.issuer.rfc4514_string()[:120]}


def probe(key: str, url: str, login: str, password: str, cas: str) -> dict:
    """Ask the tool. No database here: several are asked at once."""
    how = TOOLS[key]["probe"]
    if not how:
        return {"st": "link", "why": "", "ver": "", "facts": [], "lists": {}, "cert": {}}
    k = None
    try:
        web.check_target(url)
        with web.client(cas, timeout=8) as cl:
            k = Look(cl, url, login, password)
            PROBES[how](k)
        st, why = ("warn", k.warn) if k.warn else ("up", "")
    except Bad as e:
        st, why = "warn", str(e)
    except (Refused, httpx.HTTPError) as e:
        st, why = "down", str(e) if isinstance(e, Refused) else web.why(e)
    except (ValueError, KeyError, TypeError, AttributeError):  # an answer no version of this tool gives
        st, why = "warn", "It answers, but not as this tool does: check its address and its kind."
    return {"st": st, "why": why[:300], "ver": (k.ver if k else "")[:40], "facts": k.facts if k else [], "lists": k.lists if k else {}, "cert": certificate(url) if st != "down" else {}}


# ---------- reading, and keeping what was read


def account(s, x: DevopsTool) -> tuple[str, str]:
    """The user name and the password IT Factory reads it with, or two empty words."""
    if not x.reader:
        return "", ""
    from .automation import _account

    return _account(s, {"acc": x.reader, "env": x.env, "name": x.name})


def keep(s, x: DevopsTool, got: dict, who: str = "IT Factory") -> None:
    """What was read. Activity says a tool that stops answering (the second time, so that one lost call is not a fault), and when it is back."""
    was, t = x.read or {}, now().isoformat(timespec="seconds")
    miss = was.get("miss", 0) + 1 if got["st"] == "down" else 0
    if got["st"] == "down":  # the last things known stay on the page
        got = got | {k: was.get(k) or got[k] for k in ("ver", "facts", "lists", "cert")}
    x.read = got | {"at": t, "since": was.get("since") if was.get("st") == got["st"] and was.get("since") else t, "miss": miss}
    x.at = now()
    if miss == 2:
        record(s, who, "", "Tool does not answer", x.name, f"{TOOLS[x.key]['label']}, {x.url}: {got['why']}")
    elif not miss and was.get("miss", 0) >= 2:
        record(s, who, "", "Tool answers again", x.name, f"{TOOLS[x.key]['label']}, {x.url}")


def read(s, x: DevopsTool) -> dict:
    """Read one tool now."""
    try:
        login, password = account(s, x)
    except Refused as e:
        got = probe(x.key, x.url, "", "", web.published_cas(s))
        if got["st"] == "up":
            got |= {"st": "warn", "why": str(e)[:300]}
        keep(s, x, got)
        return x.read
    keep(s, x, probe(x.key, x.url, login, password, web.published_cas(s)))
    return x.read


def every(s) -> int:
    """Minutes between two readings by themselves."""
    return int((DEFAULTS | get_setting(s, KEY, {}))["every"])


def read_due() -> int:
    """The tools whose reading is due, on one server at a time; asked side by side, kept one after the other."""
    with db.session() as s:
        if not s.scalar(text("SELECT pg_try_advisory_xact_lock(:n)"), {"n": 7061205}):
            return 0
        late = now() - dt.timedelta(minutes=every(s)) + dt.timedelta(seconds=20)
        due = [x for x in s.scalars(select(DevopsTool).where(DevopsTool.on, DevopsTool.at < late).order_by(DevopsTool.at).limit(60)) if TOOLS.get(x.key, {}).get("probe")]
        if not due:
            return 0
        cas, asked = web.published_cas(s), []
        for x in due:
            try:
                asked.append((x, *account(s, x), ""))
            except Refused as e:
                asked.append((x, "", "", str(e)))
        with ThreadPoolExecutor(max_workers=8) as pool:
            got = list(pool.map(lambda a: probe(a[0].key, a[0].url, a[1], a[2], cas), asked))
        for (x, _l, _p, why), g in zip(asked, got, strict=True):
            keep(s, x, g | {"st": "warn", "why": why[:300]} if why and g["st"] == "up" else g)
        s.commit()
        return len(due)


def _quiet() -> None:
    try:
        read_due()
    except Exception:  # noqa: BLE001, S110  a database that is moving, or down: the next minute tries again
        pass
    finally:
        _busy.release()


def tick() -> None:
    """Each minute: the readings that are due, in a thread of their own, so that a tool that does not answer holds nothing else."""
    if _busy.acquire(blocking=False):
        threading.Thread(target=_quiet, name="devops-reading", daemon=True).start()


# ---------- who sees what, and the lines of the page


def sees(c: Ctx, x: DevopsTool) -> bool:
    """Everyone with the menu, or one of the AD groups of the tool. Who manages the menu sees every tool."""
    if menus.manages(c, "devops"):
        return True
    mine = {g.partition("|")[2].lower() for g in c.groups}
    return "*" in (x.groups or []) or bool(mine & {str(g).lower() for g in x.groups or []})


def of(c: Ctx, tool_id: str) -> DevopsTool:
    """A tool this person sees."""
    x = c.s.get(DevopsTool, tool_id)
    if x is None or not sees(c, x):
        raise Stop(404, "This tool is not in the list.")
    return x


def _seen_account(c: Ctx, i: str) -> dict | None:
    a = c.s.get(Account, i) if i else None
    return {"id": a.id, "name": a.name, "label": a.label, "ask": bool(a.approval) and access.must_ask(c, a)} if a is not None and access.can_see(c, a) else None


def view(c: Ctx, x: DevopsTool, whole: bool = False) -> dict:
    """One tool, as this person may see it."""
    r, boss = x.read or {}, menus.manages(c, "devops")
    cert = dict(r.get("cert") or {})
    if cert.get("until"):
        cert["days"] = (dt.date.fromisoformat(cert["until"]) - now().date()).days
    e = c.s.get(Element, x.el) if x.el else None
    out = {
        "id": x.id, "key": x.key, "name": x.name, "url": x.url, "about": x.about, "sso": x.sso, "on": x.on, "st": r.get("st") or ("todo" if TOOLS[x.key]["probe"] else "link"),
        "why": r.get("why", ""), "ver": r.get("ver", ""), "at": r.get("at", ""), "since": r.get("since", ""), "cert": cert, "facts": r.get("facts") or [],
        "account": _seen_account(c, x.acc), "comp": {"id": e.id, "name": e.name} if e is not None and (c.is_admin or not e.restricted) else None,
        "env": x.env, "templates": len((r.get("lists") or {}).get("templates") or []), "last": next(iter((r.get("lists") or {}).get("jobs") or []), None),
    }
    if whole:
        out["lists"] = r.get("lists") or {}
    if boss:
        reader = _seen_account(c, x.reader)
        out |= {"groups": x.groups or [], "reader": reader or ({"id": x.reader, "name": "", "label": "An account you do not see", "ask": False} if x.reader else None)}
    return out


# ---------- adding, changing, removing


def boss(c: Ctx) -> None:
    """Changes are for who manages the menu."""
    if not menus.manages(c, "devops"):
        raise Stop(403, "Your groups see the DevOps tools, and do not manage them.")


def address(key: str, url: str) -> str:
    """The address of a tool: https, a name, perhaps a port and a path; no user, no question."""
    url = url.strip().rstrip("/")
    if url and "://" not in url:
        url = "https://" + url
    u = urlsplit(url)
    try:
        ok = u.scheme == "https" and bool(u.hostname) and not u.username and not u.query and not u.fragment and len(url) <= 300 and (u.port or 443) > 0
    except ValueError:
        ok = False
    if not ok or not re.fullmatch(r"https://[A-Za-z0-9.\-\[\]:]+(/[A-Za-z0-9._~/-]*)?", url):
        raise Stop(400, f"Give the address of {TOOLS[key]['label']} over HTTPS, such as https://{'awx' if key == 'other' else key}.lab.example.")
    return url


def fill(c: Ctx, x: DevopsTool, f: dict) -> None:
    """The form of a tool, field by field."""
    key = str(f.get("key") or x.key or "")
    if key not in TOOLS:
        raise Stop(400, "Choose what the tool is.")
    name = " ".join(str(f.get("name") or "").split()) or TOOLS[key]["label"]
    if not NAME.match(name):
        raise Stop(400, "Give a name of 80 characters at most.")
    url = address(key, str(f.get("url") or ""))
    for other in c.s.scalars(select(DevopsTool).where(DevopsTool.id != (x.id or ""))):
        if other.url.lower() == url.lower() and other.key == key:
            raise Stop(409, f"{other.name} is this tool already: {other.url}.")
        if other.name.lower() == name.lower():
            raise Stop(409, f"A tool is called {name} already.")
    link = not TOOLS[key]["probe"]
    reader, acc = "" if link else str(f.get("reader") or ""), str(f.get("acc") or "")
    for i, what in ((reader, "read it with"), (acc, "open it with")):
        a = c.s.get(Account, i) if i else None
        if i and (a is None or not access.can_see(c, a)):
            # an account chosen by an admin stays, but never goes to an address chosen by someone who does not see it
            if a is None or i not in (x.reader, x.acc) or (key, url) != (x.key, x.url):
                raise Stop(400, f"Choose the account to {what} again: you do not see the one it has, so its password cannot go to another address.")
        if i and what == "read it with" and a is not None and a.approval:
            raise Stop(400, f"{a.label} needs an approval to open: IT Factory cannot read with it by itself. Choose an account that does not.")
    el = str(f.get("el") or "")
    e = c.s.get(Element, el) if el else None
    if el and (e is None or (e.restricted and not c.is_admin)):
        raise Stop(400, "Choose the component again: it is not there any more.")
    gs = list(dict.fromkeys(str(g).strip()[:200] for g in f.get("groups") or [] if str(g).strip()))[:50]
    x.key, x.name, x.url, x.reader, x.acc, x.el = key, name, url, reader, acc, el
    x.env, x.about = str(f.get("env") or "")[:40], str(f.get("about") or "").strip()[:300]
    x.sso, x.on, x.groups = bool(f.get("sso")), bool(f.get("on", True)) and not link, ["*"] if "*" in gs else gs
    a = c.s.get(Account, acc) if acc else None
    if a is not None and not a.use and accfor.OWN.search(a.name) and c.is_admin:  # 2.6h: the admin of this tool says it
        use = accfor.clean(f"{TOOLS[key]['label']} {name}" if name.lower() != TOOLS[key]["label"].lower() else name)
        others = c.s.scalar(select(DevopsTool.id).where(DevopsTool.acc == acc, DevopsTool.id != (x.id or "")))
        if not others and accfor.find(c.s, a.name, use) is None:
            a.use = use
            c.audit("Account changed", a.label, "what it is for, filled from the DevOps tool it opens")


def add(c: Ctx, f: dict) -> DevopsTool:
    """A new tool, read at once."""
    boss(c)
    if len(c.s.scalars(select(DevopsTool.id)).all()) >= MOST:
        raise Stop(409, f"There are {MOST} tools already.")
    x = DevopsTool(id=new_id(), key="", name="", url="", reader="", acc="", el="", read={}, at=now(), by=c.me)
    with c.s.no_autoflush:
        fill(c, x, f)
    c.s.add(x)
    c.s.flush()
    c.audit("Tool added", x.name, f"{TOOLS[x.key]['label']}, {x.url}")
    if TOOLS[x.key]["probe"]:
        read(c.s, x)
    return x


def change(c: Ctx, x: DevopsTool, f: dict) -> None:
    """Another address, another account: read again."""
    boss(c)
    before = (x.key, x.url, x.reader, x.env)
    with c.s.no_autoflush:
        fill(c, x, f)
    c.audit("Tool changed", x.name, f"{TOOLS[x.key]['label']}, {x.url}")
    if (x.key, x.url, x.reader, x.env) != before:
        x.read = {}
        if TOOLS[x.key]["probe"]:
            read(c.s, x)


def remove(c: Ctx, x: DevopsTool) -> None:
    """Out of the list. The tool itself, its accounts and its component stay as they are."""
    from .tables import AppIcon

    boss(c)
    c.audit("Tool removed", x.name, f"{TOOLS[x.key]['label']}, {x.url}: out of the list, nothing else is touched")
    if (i := c.s.get(AppIcon, f"tool-{x.id}")) is not None:
        c.s.delete(i)
    c.s.delete(x)
