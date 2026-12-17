"""2.4c: kubeconfigs in My secrets (Jerem, 17 December 16:06: "Possible to store in vault (personal only) k8s config file ?").

A kubeconfig is a My secret of type kubeconfig: seen by its owner only, sealed whole (with the vault key once the vault has its own),
each Show, Copy or Download in the owner's Activity and in syslog, never what it holds. What it says without opening it is kept beside it
(public): its clusters and addresses, its contexts and the current one, how each user signs in, the expiry of the CAs and certificates
(the nearest in personal_secret.expires, for the reminder 30 days before), and a warning for a client certificate in system:masters.

Never run, never used: a command it holds (kubelogin, a cloud CLI) stays text; IT Factory never reads a cluster with a person's
kubeconfig (decision 15).
"""

import base64
import datetime as dt
import json

import yaml
from cryptography import x509
from cryptography.x509.oid import NameOID

from .core import Stop

MOST = 256 * 1024
HIDDEN = "•••••••• hidden until Show the key"
SECRET_KEYS = ("client-key-data", "client-key", "token", "password", "tokenFile")


def parse(text: str) -> dict:
    """The kubeconfig, checked: YAML or JSON, kind Config, each context with its cluster and its user."""
    if len(text.encode()) > MOST:
        raise Stop(400, "A kubeconfig of 256 KB at most.")
    try:
        cfg = yaml.safe_load(text)
    except yaml.YAMLError as e:
        line = getattr(getattr(e, "problem_mark", None), "line", None)
        raise Stop(400, "This is not YAML or JSON" + (f" (line {line + 1})" if line is not None else "") + ".") from None
    if not isinstance(cfg, dict) or cfg.get("kind") != "Config":
        raise Stop(400, "This is not a kubeconfig: it has no kind: Config.")
    clusters = {x.get("name"): x.get("cluster") or {} for x in cfg.get("clusters") or [] if isinstance(x, dict)}
    users = {x.get("name"): x.get("user") or {} for x in cfg.get("users") or [] if isinstance(x, dict)}
    contexts = [x for x in cfg.get("contexts") or [] if isinstance(x, dict)]
    if not contexts:
        raise Stop(400, "This kubeconfig has no context.")
    for x in contexts:
        c = x.get("context") or {}
        if c.get("cluster") not in clusters:
            raise Stop(400, f"Context {x.get('name')}: its cluster {c.get('cluster')} is not in the file.")
        if c.get("user") and c.get("user") not in users:
            raise Stop(400, f"Context {x.get('name')}: its user {c.get('user')} is not in the file.")
        if not (clusters[c.get("cluster")] or {}).get("server"):
            raise Stop(400, f"Cluster {c.get('cluster')} has no server address.")
    return cfg


def _certs(data: str | None) -> list[x509.Certificate]:
    if not data:
        return []
    try:
        return x509.load_pem_x509_certificates(base64.b64decode(data))
    except ValueError:
        return []


def _user(u: dict) -> dict:
    """How a user signs in, without its secret."""
    out = {"how": "none", "until": "", "masters": False, "cn": ""}
    if u.get("exec"):
        ex = u["exec"] or {}
        cmd = " ".join([str(ex.get("command", ""))] + [str(a) for a in ex.get("args") or []]).strip()
        name = "kubelogin (OIDC)" if "oidc-login" in cmd or "kubelogin" in cmd else "a command"
        out |= {"how": "command", "cmd": cmd[:300], "words": f"{name}, run by kubectl: no secret kept"}
    elif u.get("auth-provider"):
        out |= {"how": "provider", "words": f"auth provider {((u.get('auth-provider') or {}).get('name') or '')}"}
    elif u.get("client-certificate-data") or u.get("client-certificate"):
        certs = _certs(u.get("client-certificate-data"))
        out["how"], out["words"] = "certificate", "Client certificate"
        if certs:
            c = certs[0]
            orgs = [a.value for a in c.subject.get_attributes_for_oid(NameOID.ORGANIZATION_NAME)]
            cns = [a.value for a in c.subject.get_attributes_for_oid(NameOID.COMMON_NAME)]
            out |= {"until": c.not_valid_after_utc.isoformat(timespec="minutes"), "masters": "system:masters" in orgs, "cn": (cns or [""])[0], "groups": orgs}
        elif u.get("client-certificate"):
            out["words"] = "Client certificate, in a file on the PC that used it"
    elif u.get("token") or u.get("tokenFile"):
        out |= {"how": "token", "words": "A token" + (", in a file on the PC that used it" if u.get("tokenFile") else "")}
    elif u.get("username"):
        out |= {"how": "basic", "words": "A user name and password"}
    return out


def summary(cfg: dict) -> dict:
    """What the kubeconfig says, without its secrets: kept beside it, shown without opening it."""
    clusters, users = [], []
    for x in cfg.get("clusters") or []:
        c = x.get("cluster") or {}
        cas = _certs(c.get("certificate-authority-data"))
        clusters.append({"name": x.get("name", ""), "server": c.get("server", ""), "caUntil": cas[0].not_valid_after_utc.isoformat(timespec="minutes") if cas else "",
                         "insecure": bool(c.get("insecure-skip-tls-verify"))})
    for x in cfg.get("users") or []:
        users.append({"name": x.get("name", ""), **_user(x.get("user") or {})})
    cur = cfg.get("current-context") or ""
    contexts = [{"name": x.get("name", ""), "cluster": (x.get("context") or {}).get("cluster", ""), "user": (x.get("context") or {}).get("user", ""),
                 "ns": (x.get("context") or {}).get("namespace", ""), "current": x.get("name") == cur} for x in cfg.get("contexts") or []]
    dates = [x["caUntil"] for x in clusters if x["caUntil"]] + [x["until"] for x in users if x["until"]]
    return {"clusters": clusters, "users": users, "contexts": contexts, "current": cur, "expires": min(dates) if dates else "",
            "masters": any(x.get("masters") for x in users)}


def expires(s: dict) -> dt.datetime | None:
    """The nearest expiry a summary names, as a date."""
    return dt.datetime.fromisoformat(s["expires"]) if s.get("expires") else None


def cut(cfg: dict, context: str) -> str:
    """One context, its cluster and its user, as a kubeconfig of its own."""
    ctx = next((x for x in cfg.get("contexts") or [] if x.get("name") == context), None)
    if ctx is None:
        raise Stop(404, f"There is no context {context} in this kubeconfig.")
    c = ctx.get("context") or {}
    out = {"apiVersion": cfg.get("apiVersion", "v1"), "kind": "Config", "preferences": cfg.get("preferences") or {},
           "clusters": [x for x in cfg.get("clusters") or [] if x.get("name") == c.get("cluster")],
           "users": [x for x in cfg.get("users") or [] if x.get("name") == c.get("user")],
           "contexts": [ctx], "current-context": context}
    return yaml.safe_dump(out, sort_keys=False, default_flow_style=False, allow_unicode=True, width=4096)


def hidden(cfg: dict) -> str:
    """The kubeconfig with its keys, tokens and passwords hidden: what the page shows before Show the key."""
    out = json.loads(json.dumps(cfg))
    for x in out.get("users") or []:
        u = x.get("user") or {}
        for k in SECRET_KEYS:
            if u.get(k):
                u[k] = HIDDEN
        if u.get("auth-provider"):
            conf = (u["auth-provider"] or {}).get("config") or {}
            for k in list(conf):
                if "token" in k or "secret" in k:
                    conf[k] = HIDDEN
    for x in out.get("clusters") or []:
        c = x.get("cluster") or {}
        if c.get("certificate-authority-data"):
            c["certificate-authority-data"] = c["certificate-authority-data"][:32] + "…"
    for x in out.get("users") or []:
        u = x.get("user") or {}
        if u.get("client-certificate-data"):
            u["client-certificate-data"] = u["client-certificate-data"][:32] + "…"
    return yaml.safe_dump(out, sort_keys=False, default_flow_style=False, allow_unicode=True, width=4096)
