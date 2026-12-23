"""2.4c: Kubernetes in Security (Jerem, 17 December 15:47), as the doc "Kubernetes in Security (2.4c)" and screens 12 and 13 have it.

A cluster is read with its own read-only ServiceAccount (the YAML below, applied once with kubectl), its token kept as a vault account.
Test it asks the cluster what the account may do (SelfSubjectRulesReview) and refuses one that can read Secrets or change anything
(decision 14). A reading is HTTPS GET only, with the same client as Prism (no new package): namespaces, pods and their owners, services,
NetworkPolicies; Calico, Cilium and AdminNetworkPolicies are counted. It is kept in the security model of 2.4a (sec_source of kind
k8s, sec_workload of kind deploy, sts, ds or pod, sec_policy of kind netpol): no new table. IT Factory never uses a person's kubeconfig.

How a NetworkPolicy reads: it secures the pods of its namespace that its podSelector selects ("namespace: shop" and "app: api");
each ingress or egress rule is a rule with its peers as far ends: a podSelector (in the policy's namespace), a namespaceSelector (the
pods of the namespaces with those labels, "ns <label>: <value>"), both, an ipBlock (its CIDR; 0.0.0.0/0 is anything), or nothing,
which is anything. namespaceSelector: {} is "every namespace". A policy that names Ingress (or Egress) in its policyTypes blocks
whatever its rules do not allow in (or out), for the pods it secures.
"""

import datetime as dt
import ipaddress
import time

import httpx
from sqlalchemy import delete, select

from . import apps, k8sinv, nkp, security, web
from .core import Stop
from .tables import SecChange, SecGroup, SecMember, SecPolicy, SecRule, SecSource, SecWorkload
from .tables import new_id, now

YAML = """apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: itfactory-security-read
rules:
- apiGroups: [""]
  resources: [namespaces, pods, services, nodes, persistentvolumes, persistentvolumeclaims]
  verbs: [get, list, watch]
- apiGroups: [storage.k8s.io]
  resources: [storageclasses, csidrivers]
  verbs: [get, list, watch]
- apiGroups: [metrics.k8s.io]
  resources: [nodes, pods]
  verbs: [get, list]
- apiGroups: [apps]
  resources: [deployments, statefulsets, daemonsets]
  verbs: [get, list, watch]
- apiGroups: [networking.k8s.io]
  resources: [networkpolicies]
  verbs: [get, list, watch]
- apiGroups: [policy.networking.k8s.io]
  resources: [adminnetworkpolicies, baselineadminnetworkpolicies]
  verbs: [get, list, watch]
- apiGroups: [crd.projectcalico.org]
  resources: [networkpolicies, globalnetworkpolicies, networksets, globalnetworksets]
  verbs: [get, list, watch]
- apiGroups: [cilium.io]
  resources: [ciliumnetworkpolicies, ciliumclusterwidenetworkpolicies]
  verbs: [get, list, watch]
- apiGroups: [cluster.x-k8s.io]
  resources: [clusters, machinedeployments, machines]
  verbs: [get, list, watch]
- apiGroups: [clusters.nkp.nutanix.com]
  resources: [nkpclusters]
  verbs: [get, list, watch]
- apiGroups: [upgrade.nkp.nutanix.com]
  resources: [upgradeplans]
  verbs: [get, list, watch]
- apiGroups: [policy]
  resources: [poddisruptionbudgets]
  verbs: [get, list, watch]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: itfactory-security-read
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: itfactory-security-read
subjects:
- kind: ServiceAccount
  name: itfactory-reader
  namespace: itfactory-read
---
apiVersion: v1
kind: Namespace
metadata:
  name: itfactory-read
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: itfactory-reader
  namespace: itfactory-read
---
apiVersion: v1
kind: Secret
metadata:
  name: itfactory-reader-token
  namespace: itfactory-read
  annotations:
    kubernetes.io/service-account.name: itfactory-reader
type: kubernetes.io/service-account-token
"""
TOKEN_CMD = "kubectl -n itfactory-read get secret itfactory-reader-token -o jsonpath='{.data.token}' | base64 -d"  # noqa: S105  a command, no secret
READ_VERBS = {"get", "list", "watch"}
SELF_REVIEWS = {"selfsubjectaccessreviews", "selfsubjectrulesreviews", "selfsubjectreviews"}
CHANGE_VERBS = {"create", "update", "patch", "delete", "deletecollection", "impersonate", "escalate", "bind", "approve", "sign", "*"}
LIMIT = 500  # items a page
MOST_PODS = 20000
EXTRAS = {  # what is counted, not drawn, in 2.4c
    "calico": ["/apis/crd.projectcalico.org/v1/networkpolicies", "/apis/crd.projectcalico.org/v1/globalnetworkpolicies"],
    "cilium": ["/apis/cilium.io/v2/ciliumnetworkpolicies", "/apis/cilium.io/v2/ciliumclusterwidenetworkpolicies"],
    "anp": ["/apis/policy.networking.k8s.io/v1alpha1/adminnetworkpolicies", "/apis/policy.networking.k8s.io/v1alpha1/baselineadminnetworkpolicies"],
}
KIND_WORDS = {"deploy": "Deployment", "sts": "StatefulSet", "ds": "DaemonSet", "pod": "Pod", "job": "Job"}
# 2.4d: what the Dependency map shows inside a cluster (k8sinv.py); each one is left out when the account may not list it, or the cluster
# does not have it (metrics.k8s.io comes with metrics-server)
INVENTORY = {"nodes": "/api/v1/nodes", "pvs": "/api/v1/persistentvolumes", "pvcs": "/api/v1/persistentvolumeclaims",
             "classes": "/apis/storage.k8s.io/v1/storageclasses", "csidrivers": "/apis/storage.k8s.io/v1/csidrivers",
             "node_metrics": "/apis/metrics.k8s.io/v1beta1/nodes", "pod_metrics": "/apis/metrics.k8s.io/v1beta1/pods"}
CAPI = ("/apis/cluster.x-k8s.io/v1beta1/clusters", "/apis/cluster.x-k8s.io/v1beta2/clusters")  # 2.5e: the clusters a management cluster deployed (Cluster API, as NKP)


class Refused(Exception):
    """The cluster said no, or did not answer: said in words, once."""


def http(method: str, url: str, token: str, cas: str, body: dict | list | None = None, timeout: float = 20, accept: str = "application/json",
         ctype: str = "") -> tuple[int, dict]:
    """One call to the API server: (status, JSON). ctype: a patch (2.7b, nkpmake.py). Replaced in the tests by a stand-in API server."""
    with web.client(cas, timeout=timeout) as c:
        r = c.request(method, url, headers={"Authorization": f"Bearer {token}", "Accept": accept} | ({"Content-Type": ctype} if ctype else {}), json=body)
    try:
        return r.status_code, (r.json() if r.content else {})
    except ValueError:
        return r.status_code, {}


class Api:
    """The API server of one cluster, with the account's token."""

    def __init__(self, url: str, cas: str, token: str):
        self.url, self.cas, self.token = url.rstrip("/"), cas, token
        self.calls = 0

    def call(self, method: str, path: str, body: dict | None = None, accept: str = "") -> tuple[int, dict]:
        """One call, counted; a 401 or no answer is said once."""
        self.calls += 1
        try:
            st, data = http(method, self.url + path, self.token, self.cas, body, **({"accept": accept, "timeout": 12} if accept else {}))
        except httpx.HTTPError as e:
            raise Refused(web.why(e)) from None
        if st == 401:
            raise Refused("The cluster refused the token: copy it again (step 2), or the ServiceAccount was removed.")
        return st, data

    def items(self, path: str) -> list[dict] | None:
        """Every item of a list, page by page; None when the cluster does not have it, or the account may not list it."""
        out, cont = [], ""
        while True:
            sep = "&" if "?" in path else "?"
            st, data = self.call("GET", f"{path}{sep}limit={LIMIT}" + (f"&continue={cont}" if cont else ""))
            if st in (403, 404):
                return None
            if st != 200:
                raise Refused(f"The cluster answered {st} to GET {path}.")
            out += data.get("items") or []
            cont = (data.get("metadata") or {}).get("continue") or ""
            if not cont or len(out) >= MOST_PODS:
                return out


def check_url(url: str) -> str:
    """The API address as typed: https only."""
    url = url.strip().rstrip("/")
    if not url.startswith("https://") or " " in url or len(url) > 300:
        raise Stop(400, "The API address of the cluster: https://name:6443, as in its kubeconfig (server:).")
    return url


def test(api: Api) -> dict:
    """Test it: who the account is, what it may do (asked of the cluster itself), and what the cluster has. ok False: refused."""
    who = ""
    st, data = api.call("POST", "/apis/authentication.k8s.io/v1/selfsubjectreviews", {"apiVersion": "authentication.k8s.io/v1", "kind": "SelfSubjectReview"})
    if st in (200, 201):
        who = ((data.get("status") or {}).get("userInfo") or {}).get("username", "")
    st, data = api.call("POST", "/apis/authorization.k8s.io/v1/selfsubjectrulesreviews",
                        {"apiVersion": "authorization.k8s.io/v1", "kind": "SelfSubjectRulesReview", "spec": {"namespace": "default"}})
    if st not in (200, 201):
        raise Refused(f"The cluster did not say what the account may do ({st}): it needs Kubernetes 1.8 or later.")
    rules = (data.get("status") or {}).get("resourceRules") or []
    problems = []
    for r in rules:
        verbs, res, groups = set(r.get("verbs") or []), set(r.get("resources") or []), set(r.get("apiGroups") or [])
        if res and res <= SELF_REVIEWS:  # every account may ask what it may do (system:basic-user): not a change
            continue
        what = ", ".join(sorted(res)) or "anything"
        if verbs & CHANGE_VERBS:
            problems.append(f"It may {', '.join(sorted(verbs & CHANGE_VERBS))} {what}.")
        core = "" in groups or "*" in groups
        if core and verbs & (READ_VERBS | {"*"}) and res & {"secrets", "configmaps", "*", "pods/exec"}:
            problems.append(f"It may read {', '.join(sorted(res & {'secrets', 'configmaps', '*', 'pods/exec'}))}.")
    lists = {name: api.items(path + "?limit=1") is not None for name, path in
             (("namespaces", "/api/v1/namespaces"), ("pods", "/api/v1/pods"), ("services", "/api/v1/services"),
              ("networkpolicies", "/apis/networking.k8s.io/v1/networkpolicies"))}
    found = {k: any(api.items(p + "?limit=1") is not None for p in paths) for k, paths in EXTRAS.items()}
    missing = [k for k, v in lists.items() if not v]
    if missing:
        problems.append("It may not list " + ", ".join(missing) + ": apply the YAML again (step 1).")
    more = {k: optional(api, INVENTORY[k] + "?limit=1") is not None for k in ("nodes", "pvs", "classes", "node_metrics")}  # 2.4d, not required
    return {"ok": not problems, "user": who, "problems": problems, "lists": lists, "found": found, "more": more}


def optional(api: Api, path: str) -> list | None:
    """A list the reading can do without: None when it cannot be read (not allowed, not there, or the metrics API not answering)."""
    try:
        return api.items(path)
    except Refused as e:
        if str(e).startswith("The cluster refused the token"):
            raise
        return None


def table(api: Api, path: str) -> dict | None:
    """2.7a: a list as the table that kubectl shows, a few short words for each line; None when the account may not list it."""
    st, data = api.call("GET", path, accept="application/json;as=Table;v=v1;g=meta.k8s.io,application/json")
    if st in (403, 404):
        return None
    if st != 200:
        raise Refused(f"The cluster answered {st} to GET {path.split('?', 1)[0]}.")
    return data


def fetch(api: Api) -> dict:
    """Everything a reading needs, GET only."""
    started = time.monotonic()
    got = {"namespaces": api.items("/api/v1/namespaces") or [], "pods": api.items("/api/v1/pods") or [], "services": api.items("/api/v1/services") or [],
           "deployments": api.items("/apis/apps/v1/deployments") or [], "statefulsets": api.items("/apis/apps/v1/statefulsets") or [],
           "daemonsets": api.items("/apis/apps/v1/daemonsets") or []}
    netpols = api.items("/apis/networking.k8s.io/v1/networkpolicies")
    if netpols is None:
        raise Refused("The account may not list NetworkPolicies: apply the YAML again.")
    got["netpols"] = netpols
    got["extras"] = {k: sum(len(api.items(p) or []) for p in paths) for k, paths in EXTRAS.items()}
    for k, path in INVENTORY.items():  # 2.4d
        got[k] = optional(api, path)
    got["capi"] = next((x for x in (optional(api, p) for p in CAPI) if x is not None), None)
    nkp.fetch(lambda p: optional(api, p), got)  # 2.7a: the machines of a management cluster, its upgrades, and what holds a node
    got["took"], got["calls"] = round(time.monotonic() - started, 1), api.calls
    return got


# ---------- what a reading says, in the security model

def _meta(x: dict) -> dict:
    return x.get("metadata") or {}


def _labels(d: dict | None) -> list[str]:
    return [f"{k}: {v}" for k, v in sorted((d or {}).items())]


def _selector(sel: dict | None) -> tuple[list[str], bool]:
    """A label selector as categories: (names, exact).

    In with several values reads as one key with several values; Exists, NotIn and DoesNotExist cannot: they are left out (exact
    False), so the group reads wider than it is.
    """
    sel = sel or {}
    names, exact = _labels(sel.get("matchLabels")), True
    for e in sel.get("matchExpressions") or []:
        if e.get("operator") == "In":
            names += [f"{e.get('key')}: {v}" for v in e.get("values") or []]
        else:
            exact = False
    return names, exact


def _ports(rule: dict) -> list[str]:
    out = []
    for p in rule.get("ports") or []:
        proto, port, end = (p.get("protocol") or "TCP").upper(), p.get("port"), p.get("endPort")
        out.append(f"{proto} {port}-{end}" if port is not None and end else f"{proto} {port}" if port is not None else f"{proto} any")
    return out or ["any"]


def _peers(peers: list | None, ns: str, has: bool) -> list[dict]:
    """The far ends of one ingress (from) or egress (to) rule."""
    if not has or not peers:
        return [{"k": "any", "v": "Anything"}]
    out = []
    for p in peers:
        if "ipBlock" in p:
            cidr = (p.get("ipBlock") or {}).get("cidr", "")
            out.append({"k": "any", "v": "Anything"} if cidr in security.ANY_NETS else {"k": "net", "v": cidr})
            continue
        pods, pexact = _selector(p.get("podSelector")) if "podSelector" in p else ([], True)
        if "namespaceSelector" in p:
            nsl, nexact = _selector(p.get("namespaceSelector"))
            if not nsl and not pods:
                out.append({"k": "allns", "v": "Every namespace"})
                continue
            names = [f"ns {x}" for x in nsl] + pods
            label = ("pods " + ", ".join(pods) + " in " if pods else "") + ("namespaces " + ", ".join(nsl) if nsl else "every namespace")
            out.append({"k": "cat", "v": label + ("" if pexact and nexact else " (and more conditions)"), "cats": names or [f"namespace: {ns}"]})
        else:
            names = [f"namespace: {ns}"] + pods
            out.append({"k": "cat", "v": (", ".join(pods) if pods else f"every pod of {ns}") + ("" if pexact else " (and more conditions)"), "cats": names})
    return out


def convert(raw: dict) -> tuple[list[dict], list[dict], list[tuple]]:
    """(policies, rules, workloads) as plain values: what keep() stores."""
    ns_labels = {_meta(n).get("name", ""): _labels(_meta(n).get("labels")) for n in raw.get("namespaces") or []}
    deps = {(_meta(d).get("namespace"), _meta(d).get("name")) for d in raw.get("deployments") or []}
    groups: dict[tuple[str, str, str], dict] = {}
    for p in raw.get("pods") or []:
        m = _meta(p)
        ns, name = m.get("namespace", ""), m.get("name", "")
        if (p.get("status") or {}).get("phase") in ("Succeeded", "Failed"):
            continue
        kind, owner = "pod", name
        for o in m.get("ownerReferences") or []:
            k, n = o.get("kind"), o.get("name", "")
            if k == "ReplicaSet":
                cand = [d for (dns, d) in deps if dns == ns and n.startswith(d + "-")]
                kind, owner = ("deploy", max(cand, key=len)) if cand else ("pod", n)
            elif k in ("StatefulSet", "DaemonSet", "Job"):
                kind, owner = {"StatefulSet": "sts", "DaemonSet": "ds", "Job": "job"}[k], n
        g = groups.setdefault((ns, kind, owner), {"ips": [], "labels": None, "pods": 0})
        g["pods"] += 1
        st = p.get("status") or {}
        for ip in [x.get("ip") for x in st.get("podIPs") or []] or [st.get("podIP")]:
            if ip and ip not in g["ips"]:
                g["ips"].append(ip)
        labels = _labels(m.get("labels"))
        g["labels"] = labels if g["labels"] is None else [x for x in g["labels"] if x in labels]  # what every pod of it has
    wls = []
    for (ns, kind, owner), g in sorted(groups.items()):
        cats = [f"namespace: {ns}"] + (g["labels"] or []) + [f"ns {x}" for x in ns_labels.get(ns, [])]
        wls.append((f"{ns}/{kind}/{owner}", owner, g["ips"][:16], cats[:40], kind, g["pods"]))
    pols, rules = [], []
    for np in raw.get("netpols") or []:
        m, spec = _meta(np), np.get("spec") or {}
        ns = m.get("namespace", "")
        sel, exact = _selector(spec.get("podSelector"))
        secures = [f"namespace: {ns}"] + sel
        types = spec.get("policyTypes") or (["Ingress", "Egress"] if "egress" in spec else ["Ingress"])
        key = f"{ns}/{m.get('name', '')}"
        pols.append({"ext": key, "name": m.get("name", ""), "ns": ns, "secures": secures, "types": types, "exact": exact})
        for i, r in enumerate(spec.get("ingress") or []):
            rules.append({"pol": key, "n": i, "dir": "in", "tier": secures, "src": _peers(r.get("from"), ns, "from" in r), "dst": [], "ports": _ports(r)})
        for i, r in enumerate(spec.get("egress") or []):
            rules.append({"pol": key, "n": 100 + i, "dir": "out", "tier": secures, "src": [], "dst": _peers(r.get("to"), ns, "to" in r), "ports": _ports(r)})
    return pols, rules, wls


def keep(s, src: SecSource, raw: dict) -> list[str]:
    """Keep what a reading of one cluster said, and what changed since the last one (sec_change, and Activity through s.info)."""
    pols_raw, rules_raw, wls_raw = convert(raw)
    first = src.at is None
    before = security._snapshot(s, src.id)
    for m in (SecRule, SecPolicy, SecGroup, SecMember, SecWorkload):
        s.execute(delete(m).where(m.source == src.id))
    groups: dict[str, SecGroup] = {}

    def group(names: list[str]) -> None:
        for x in names:
            groups.setdefault(x, SecGroup(id=new_id(), source=src.id, kind="category", name=x[:160]))
    pols, by_key = [], {}
    for p in pols_raw:
        pol = SecPolicy(id=new_id(), source=src.id, ext=p["ext"][:64], name=p["name"][:120], kind="netpol", mode="enforced", secures=p["secures"][:40],
                        meta={"ns": p["ns"], "types": p["types"], "exact": p["exact"]})
        old = before["pols"].get(pol.ext)
        if old is not None:
            pol.first, pol.changed, pol.since = old["first"], old["changed"], old["since"]
        group(p["secures"])
        pols.append(pol)
        by_key[p["ext"]] = pol
    rules = []
    for r in rules_raw:
        pol = by_key[r["pol"]]
        for e in r["src"] + r["dst"]:
            group(e.get("cats") or [])
        rules.append(SecRule(id=new_id(), policy=pol.id, source=src.id, n=r["n"], dir=r["dir"], tier=r["tier"][:40], src=r["src"], dst=r["dst"], ports=r["ports"][:24],
                             action="allow"))
    wls = [SecWorkload(id=new_id(), source=src.id, ext=ext[:64], kind=kind, name=name[:120], addrs=addrs, labels=labels, cluster=src.id)
           for ext, name, addrs, labels, kind, _n in wls_raw]
    pods = {ext: n for ext, _name, _a, _l, _k, n in wls_raw}
    group(sorted({x for w in wls for x in w.labels if x.startswith("namespace: ")}))  # every namespace: Go to finds one that no policy names
    by_label: dict[str, list[str]] = {}
    for w in wls:
        for x in w.labels:
            by_label.setdefault(x, []).append(w.id)
    members = [SecMember(grp=g.id, wl=wid, source=src.id) for name, g in groups.items() for wid in by_label.get(name, [])]
    changes = [] if first else security._diff(before, pols, rules)
    touched = {k for k, *_ in changes}
    for p in pols:
        if (p.ext or p.name) in touched:
            p.changed = now()
    s.add_all([*pols, *rules, *groups.values(), *wls])
    s.flush()
    s.add_all(members)
    for _k, name, what, lv in changes:
        s.add(SecChange(id=new_id(), source=src.id, policy=name[:120], what=what[:2000], level=lv))
    nss = {_meta(n).get("name") for n in raw.get("namespaces") or []}
    covered = {w.labels[0] for w in wls for p in pols if security.cat_match(p.secures, w.labels) and w.labels}
    bare = sorted(n for n in nss if f"namespace: {n}" not in covered and n not in SYSTEM_NS)
    src.at = now()
    src.took, src.calls = raw.get("took"), raw.get("calls")
    src.found = {"namespaces": len(nss), "pods": sum(pods.values()), "workloads": len(wls), "policies": len(pols), "rules": len(rules),
                 "extras": raw.get("extras") or {}, "bare": bare[:50], "first": first}
    if changes:
        s.info.setdefault("security", []).append((src.name, "; ".join(f"{n}: {w}" for _k, n, w, _lv in changes)[:3500]))
    k8sinv.keep(s, src, raw)  # 2.4d: the nodes, pods, storage and network, for the Dependency map
    made = apps.apart(s, "Its component", apps.from_k8s, src)  # 2.5e: a component of the Management view
    return [f"{len(nss)} namespaces, {sum(pods.values())} pods, {len(pols)} NetworkPolicies"] + ([f"{len(changes)} security change(s)"] if changes else []) + made


SYSTEM_NS = {"kube-system", "kube-public", "kube-node-lease"}


# ---------- a source of kind k8s: its address, its CA, its vault account

def cas_of(s, src_meta: dict) -> str:
    """The CA a cluster is checked with: its own, pasted, or the CAs published in Certificates."""
    return src_meta.get("ca") or web.published_cas(s)


def token_of(s, src_meta: dict) -> str:
    """The token of a cluster's account, from the vault."""
    from . import crypto
    from .tables import Account, AccountPassword
    acc = s.get(Account, src_meta.get("account") or "")
    row = s.get(AccountPassword, (acc.id, "")) if acc else None
    if row is None:
        raise Refused("The vault account of this cluster is gone: add the cluster again.")
    return crypto.box().unseal(row.secret, f"account password:{acc.id}:")


def read(s, src: SecSource) -> list[str]:
    """Read one cluster now; its error is kept on the source and said once."""
    meta = dict(src.meta or {})
    api = Api(meta["url"], cas_of(s, meta), token_of(s, meta))
    try:
        got = fetch(api)
    except Refused as e:
        src.meta = {**meta, "err": str(e), "tried": now().isoformat(timespec="minutes")}
        raise
    lines = keep(s, src, got)
    src.meta = {**meta, "err": "", "tried": now().isoformat(timespec="minutes")}
    return lines


def read_due(s, t: dt.datetime) -> list[str]:
    """At the automatic scan slot: every cluster, one after the other; a cluster that fails never stops the others."""
    out = []
    for src in s.scalars(select(SecSource).where(SecSource.kind == "k8s")):
        try:
            out += [f"{src.name}: " + "; ".join(read(s, src))]
        except Refused as e:
            out.append(f"{src.name}: {e}")
        s.commit()
    return out


def valid_ca(pem: str) -> str:
    """A pasted CA: PEM, or the certificate-authority-data of a kubeconfig (base64 of the PEM)."""
    import base64
    from cryptography import x509
    text = pem.strip()
    if text and "BEGIN CERTIFICATE" not in text:
        try:
            text = base64.b64decode(text, validate=True).decode()
        except (ValueError, UnicodeDecodeError):
            raise Stop(400, "Its CA: paste the certificate (BEGIN CERTIFICATE), or certificate-authority-data from its kubeconfig.") from None
    try:
        x509.load_pem_x509_certificates(text.encode())
    except ValueError:
        raise Stop(400, "Its CA is not a certificate.") from None
    return text


def address_ok(url: str) -> None:
    """The API address names a host: an IP address, or a name IT Factory resolves."""
    host = url.split("://", 1)[1].split("/", 1)[0].rsplit(":", 1)[0].strip("[]")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        if not host or not all(part.isalnum() or "-" in part for part in host.split(".")):
            raise Stop(400, "The API address of the cluster: https://name:6443.") from None


def words(kind: str) -> str:
    """A kind of workload in words."""
    return KIND_WORDS.get(kind, kind)
