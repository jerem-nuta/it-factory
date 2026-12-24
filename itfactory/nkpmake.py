"""2.7b: what IT Factory writes in NKP: the nodes of a pool, a new pool, an upgrade, a new cluster (samples 3 to 7 of demo-2.7).

Jerem, 23 December 2026, 07:58: "NKP" first; 11:24: "a solution to deploy an nkp cluster"; 12:00: "We Will start with 2.19": nothing is written when the
management cluster runs an older one.

- Only the API of the **management cluster** is written, with a second ServiceAccount (YAML below). It cannot read a Secret, and cannot delete.
- **Each write is first tried there without being written** (dryRun=All): the checks of NKP itself answer before anything changes.
- The nodes of a pool: one value of one object, NKPCluster, with a JSON Patch that also tests the name of the pool and the number it had: when somebody
  changed it meanwhile, NKP refuses. A new pool is a copy of one that works, with another name and size.
- An upgrade: one object, UpgradePlan (https://itcs.lu/blog/nkp-219-upgrade-workload-clusters). The management cluster itself is not upgraded from here.
- A new cluster: the program nkp prints its objects (--dry-run -o yaml), the page shows them without their passwords, and they are made one by one.
- Who may: RBAC settings by directory group, for all the clusters of a management cluster or for one. The approval by another person, by environment.
"""

import base64
import contextlib
import copy
import datetime as dt
import ipaddress
import json
import logging
import os
import re
import tempfile
import threading

import httpx
import yaml
from sqlalchemy import func, select, text

from . import access, apps, crypto, db, k8s, k8sinv, net, nkp, nkpbox, nkpcli, nkpform, registry, tasks, vmlists, web
from .approval import ENVS, NONE
from .core import Ctx, Stop, get_setting, put_setting, record
from .net import Refused
from .tables import Account, AccountPassword, Element, IpAddress, KubeChange, Person, SecSource, Subnet, new_id, now

log = logging.getLogger("itfactory")
KEY = "nkprbac"  # {"rows": {source: [{"group", "cluster", "may": [...]}]}, "approve": {environment: true}}
MAY = {"sees": "Sees them", "nodes": "Changes the nodes", "upgrade": "Upgrades", "new": "New cluster", "approve": "Approves"}
NEEDS = {"nodes": "nodes", "pool": "nodes", "upgrade": "upgrade", "cluster": "new", "first": "new"}
INLINE = False  # tests
LIVE = ("wait", "planned", "running")
NAME = re.compile(r"^[a-z0-9]([a-z0-9-]{0,38}[a-z0-9])?$")
GIB = 1024**3
TOPO = "/spec/capiCluster/topology"

YAML = """apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: itfactory-nkp-write
rules:
- apiGroups: [clusters.nkp.nutanix.com]
  resources: [nkpclusters]
  verbs: [get, list, watch, create, update, patch]
- apiGroups: [upgrade.nkp.nutanix.com]
  resources: [upgradeplans]
  verbs: [get, list, watch, create]
- apiGroups: [cluster.x-k8s.io]
  resources: [clusters]
  verbs: [get, list, watch, create]
- apiGroups: [""]
  resources: [secrets, configmaps]
  verbs: [create]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: itfactory-nkp-write
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: itfactory-nkp-write
subjects:
- kind: ServiceAccount
  name: itfactory-writer
  namespace: itfactory-write
---
apiVersion: v1
kind: Namespace
metadata:
  name: itfactory-write
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: itfactory-writer
  namespace: itfactory-write
---
apiVersion: v1
kind: Secret
metadata:
  name: itfactory-writer-token
  namespace: itfactory-write
  annotations:
    kubernetes.io/service-account.name: itfactory-writer
type: kubernetes.io/service-account-token
"""
TOKEN_CMD = "kubectl -n itfactory-write get secret itfactory-writer-token -o jsonpath='{.data.token}' | base64 -d"  # noqa: S105  a command, no secret


# ---------- who may do what


def rules(s) -> dict:
    """The setting: the rights of the groups by management cluster, and the environments where another person approves."""
    got = get_setting(s, KEY, {}) or {}
    return {"rows": got.get("rows") or {}, "approve": got.get("approve") or {}}


def may(c: Ctx, sid: str, cluster: str = "") -> set[str]:
    """What this person may do on a cluster of this management cluster. An admin: everything."""
    if c.is_admin:
        return set(MAY)
    mine = {g.partition("|")[2].lower() for g in c.groups}
    return {m for r in rules(c.s)["rows"].get(sid) or [] if r["group"].lower() in mine and r.get("cluster", "") in ("", cluster) for m in r["may"]}


def seen(c: Ctx) -> dict[str, set[str]]:
    """The clusters that RBAC settings show to this person beside those of their teams: {source: names, "" for all of them}."""
    if c.is_admin:
        return {}
    mine = {g.partition("|")[2].lower() for g in c.groups}
    out: dict[str, set[str]] = {}
    for sid, rows in rules(c.s)["rows"].items():
        for r in rows:
            if r["may"] and r["group"].lower() in mine:
                out.setdefault(sid, set()).add(r.get("cluster", ""))
    return out


def gate(s, env: str) -> bool:
    """Whether another person approves in this environment."""
    return bool(rules(s)["approve"].get(env or NONE))


# ---------- the account that writes


def writer(s, src: SecSource) -> k8s.Api:
    """The API of a management cluster, with the account that writes."""
    m = dict(src.meta or {})
    if not m.get("writer"):
        raise Refused(f"IT Factory has no account that writes on {src.name}: Administration, Kubernetes gives the file to apply there, once.")
    return k8s.Api(m["url"], k8s.cas_of(s, m), k8s.token_of(s, {"account": m["writer"]}))


def said(st: int, d: dict) -> str:
    """Why an API server refused, in its own words."""
    m = str((d or {}).get("message") or "")
    m = re.sub(r'^admission webhook "[^"]+" denied the request: ?', "NKP refuses: ", m)
    if st == 403 and "denied" not in str((d or {}).get("message")):
        return "The account of IT Factory may not do it: apply the file of Administration, Kubernetes again. " + m[:300]
    return (m or f"It answered {st}.")[:600]


def test_writer(api: k8s.Api) -> tuple[list[str], str]:
    """What is wrong with an account that writes: rights it lacks, and rights it must not have. ([problems], its name)."""

    def can(group: str, res: str, verb: str) -> bool:
        st, d = api.call(
            "POST",
            "/apis/authorization.k8s.io/v1/selfsubjectaccessreviews",
            {"apiVersion": "authorization.k8s.io/v1", "kind": "SelfSubjectAccessReview", "spec": {"resourceAttributes": {"group": group, "resource": res, "verb": verb}}},
        )
        return st in (200, 201) and bool((d.get("status") or {}).get("allowed"))

    st, d = api.call("POST", "/apis/authentication.k8s.io/v1/selfsubjectreviews", {"apiVersion": "authentication.k8s.io/v1", "kind": "SelfSubjectReview"})
    who = str(((d.get("status") or {}).get("userInfo") or {}).get("username") or "") if st in (200, 201) else ""
    bad = [
        f"It may not {v} {r}."
        for g, r, v in ((nkp.GROUPS["nkpclusters"], "nkpclusters", "patch"), (nkp.GROUPS["upgradeplans"], "upgradeplans", "create"), ("", "secrets", "create"))
        if not can(g, r, v)
    ]
    bad += [
        f"It may {v} {r}: that is too much." for g, r, v in (("", "secrets", "get"), ("", "secrets", "list"), (nkp.GROUPS["nkpclusters"], "nkpclusters", "delete")) if can(g, r, v)
    ]
    return bad, who


def save_writer(c: Ctx, sid: str, token: str) -> str:
    """Keep the token of the account that writes, in the vault, once it was tried. Empty: take it away."""
    src = _boss(c.s, sid)
    meta = dict(src.meta or {})
    if not token.strip():
        meta.pop("writer", None)
        src.meta = meta
        c.audit("Account that writes in NKP removed", src.name)
        return ""
    try:
        bad, who = test_writer(k8s.Api(meta["url"], k8s.cas_of(c.s, meta), token.strip()))
    except k8s.Refused as e:
        raise Stop(400, str(e)) from None
    if bad:
        raise Stop(409, " ".join(bad))
    a = c.s.get(Account, meta.get("writer") or "")
    if a is None:
        name, i = f"k8s-{src.name}-write", 1
        while c.s.scalar(select(Account.id).where(Account.name == name)):
            i += 1
            name = f"k8s-{src.name}-write-{i}"
        a = Account(id=new_id(), name=name, descr=f"ServiceAccount of {src.name} that changes the clusters of NKP", restricted=True)
        c.s.add(a)
        c.s.flush()
    row = c.s.get(AccountPassword, (a.id, ""))
    sealed = crypto.box().seal(token.strip(), f"account password:{a.id}:")
    if row is None:
        c.s.add(AccountPassword(account_id=a.id, env="", secret=sealed))
    else:
        row.secret = sealed
    src.meta = meta | {"writer": a.id, "writerUser": who, "writerAt": now().isoformat(timespec="minutes")}
    c.audit("Account that writes in NKP kept", src.name, f"{who or 'its ServiceAccount'}, token in the vault as {a.name}")
    return who


def _boss(s, sid: str) -> SecSource:
    src = s.get(SecSource, sid)
    if src is None or src.kind != "k8s":
        raise Stop(404, "This management cluster is not read by IT Factory.")
    return src


# ---------- the calls that write


def patch(api: k8s.Api, path: str, ops: list[dict], dry: bool) -> tuple[int, dict]:
    """A JSON Patch."""
    api.calls += 1
    try:
        return k8s.http("PATCH", f"{api.url}{path}?fieldManager=it-factory{'&dryRun=All' if dry else ''}", api.token, api.cas, ops, ctype="application/json-patch+json")
    except httpx.HTTPError as e:
        raise Refused(web.why(e)) from None


def create(api: k8s.Api, path: str, obj: dict, dry: bool) -> tuple[int, dict]:
    """A new object."""
    return api.call("POST", f"{path}?fieldManager=it-factory{'&dryRun=All' if dry else ''}", obj)


_res: dict[tuple[str, str], dict[str, tuple[str, bool]]] = {}


def place(api: k8s.Api, obj: dict) -> str:
    """The address where an object of this kind is made: asked of the cluster (discovery)."""
    gv = str(obj.get("apiVersion") or "")
    base = f"/api/{gv}" if "/" not in gv else f"/apis/{gv}"
    k = (api.url, gv)
    if k not in _res:
        st, d = api.call("GET", base)
        if st != 200:
            raise Refused(f"The management cluster does not know {gv}.")
        _res[k] = {str(r["kind"]): (str(r["name"]), bool(r.get("namespaced"))) for r in d.get("resources") or [] if "/" not in str(r.get("name"))}
    name, inside = _res[k].get(str(obj.get("kind")), ("", False))
    if not name:
        raise Refused(f"The management cluster does not know a {obj.get('kind')} of {gv}.")
    return f"{base}/namespaces/{(obj.get('metadata') or {}).get('namespace') or 'default'}/{name}" if inside else f"{base}/{name}"


def the(api: k8s.Api, ns: str, name: str) -> tuple[str, dict]:
    """The NKPCluster of a cluster: (its address, itself)."""
    for v in ("v1alpha1", "v1beta1", "v1"):
        path = f"/apis/{nkp.GROUPS['nkpclusters']}/{v}/namespaces/{ns}/nkpclusters/{name}"
        st, d = api.call("GET", path)
        if st == 200:
            return path, d
        if st == 403:
            raise Refused(said(st, d))
    raise Refused(f"The management cluster has no NKPCluster called {name}: it comes with NKP 2.18.")


# ---------- one change, planned


class Plan:
    """What a change would write: its checks, its steps, and the call that writes it."""

    def __init__(self, c: Ctx, kind: str, f: dict):
        self.c, self.s, self.kind, self.f = c, c.s, kind, f
        self.lines: list[dict] = []
        self.steps: list[dict] = []
        self.title, self.cluster, self.env, self.sid, self.ns = "", "", "", "", ""
        self.undo, self.more = "", {}

    def say(self, lv: str, t: str, more: str = "", **x) -> None:
        """One check: ok, look or bad."""
        self.lines.append({"lv": lv, "t": t, "more": more, **x})

    def step(self, t: str, more: str = "") -> None:
        """One step, as the page shows it."""
        self.steps.append({"t": t, "more": more, "st": "", "say": ""})

    def on(self, ref: str) -> "nkp.One":
        """The cluster of the page, and its management cluster."""
        x = next((x for x in nkp.Lab(self.c).seen() if x.ref == ref), None)
        if x is None:
            raise Stop(404, "This cluster is not in your list.")
        if not x.boss or not x.man:
            raise Stop(409, "No management cluster of NKP speaks of this cluster: IT Factory can only read it.")
        self.x, self.sid, self.cluster, self.ns = x, x.boss, x.man["name"], x.man["ns"]
        self.env = (x.e.env or "") if x.e is not None else ""
        self.right()
        self.src = _boss(self.s, x.boss)
        self.ahead()
        return x

    def right(self) -> None:
        """The right of this person on this cluster."""
        if NEEDS[self.kind] not in may(self.c, self.sid, self.cluster):
            raise Stop(403, "Your groups may not do this on this cluster: an admin gives it in Administration, Kubernetes.")

    def ahead(self) -> None:
        """Nothing is written with a management cluster older than 2.19."""
        v = (nkp.Lab(self.c).boss_of(self.x) or self.x).nkp if self.kind != "cluster" else self.bossv
        if not v or not nkpcli.ready(v):
            raise Stop(409, f"The management cluster runs NKP {v or 'of a version that is not known'}. IT Factory writes from 2.19: upgrade it first.")

    @property
    def ok(self) -> bool:
        """Whether nothing stops it."""
        return not any(x["lv"] == "bad" for x in self.lines)

    def try_(self, what: str, fn) -> None:
        """The checks of NKP itself, without writing."""
        try:
            st, d = fn(True)
            self.say(
                "ok" if st in (200, 201) else "bad",
                f"{self.src.name} says {'yes' if st in (200, 201) else 'no'}",
                "The change was tried there without writing it (dry run)" if st in (200, 201) else said(st, d),
            )
        except Refused as e:
            self.say("bad", what, str(e))

    def view(self) -> dict:
        """What the page shows before the last button."""
        gated = gate(self.s, self.env)
        return {
            "kind": self.kind,
            "title": self.title,
            "cluster": self.cluster,
            "env": self.env,
            "lines": self.lines,
            "steps": self.steps,
            "ok": self.ok,
            "gate": gated,
            "undo": self.undo,
        } | self.more


def room(p: Plan, pe: str, n: int, cpu: int, mem: int) -> None:
    """Memory for n more nodes, with one host lost."""
    e = p.s.scalars(select(Element).where(func.lower(Element.name) == pe.lower())).first() if pe else None
    cap = ((e.meta or {}).get("cap") or {}) if e is not None else {}
    if not cap.get("mem") or cap.get("memUsed") is None:
        p.say("look", f"Room on {pe or 'the cluster'}", f"{n} node{'s take' if n > 1 else ' takes'} {n * cpu} vCPU and {n * mem // GIB} GB. The memory of this cluster is not read")
        return
    hosts = max(1, int(cap.get("nodes") or 1))
    left = int(cap["mem"] * (hosts - 1) / hosts - cap["memUsed"] - n * mem)
    whole = int(cap["mem"] - cap["memUsed"] - n * mem)
    p.say(
        "ok" if left >= 0 else "look" if whole >= 0 else "bad",
        f"Room on {pe}",
        f"{n} node{'s take' if n > 1 else ' takes'} {n * cpu} vCPU and {n * mem // GIB} GB; "
        + (
            f"{left // GIB} GB of memory stay free with one host lost"
            if left >= 0
            else f"{whole // GIB} GB stay free, but not with one host lost"
            if whole >= 0
            else f"{-whole // GIB} GB of memory are missing"
        ),
    )


def subnet_named(s, name: str) -> Subnet | None:
    """The subnet of Network that a cluster of Nutanix calls by this name."""
    xs = list(s.scalars(select(Subnet)))
    return next((x for x in xs if name and (x.name == name or any(a.get("name") == name for a in x.aliases or []))), None)


def subnet_with(s, ip: str) -> Subnet | None:
    """The smallest subnet of Network that holds an address."""
    n = net.num(ip)
    xs = [x for x in s.scalars(select(Subnet).where(Subnet.lo <= n, Subnet.hi >= n))]
    return min(xs, key=lambda x: x.hi - x.lo) if xs else None


def taken(s) -> dict[str, str]:
    """The addresses in use, with who: Network and the VMs."""
    out = {x.ip: (x.fqdn or x.host or x.fn or "taken in Network") for x in s.scalars(select(IpAddress))}
    for kept in vmlists.every(s).values():
        for v in kept.vms:
            for a in v.get("ips") or []:
                out.setdefault(str(a), f"the VM {v.get('n', '')}")
    return out


def addresses(p: Plan, name: str, n: int) -> None:
    """Addresses for n more nodes. A range that Prism gives itself (IPAM), or a DHCP, is where the nodes take theirs."""
    x = subnet_named(p.s, name)
    if x is None:
        p.say("look", "Addresses", f"The subnet {name or 'of the nodes'} is not in Network: IT Factory cannot count them")
        return
    used, pools = taken(p.s), [r for r in x.ranges or [] if r.get("type") in ("ipam", "dhcp")]
    if pools:
        free = sum(1 for r in pools for i in range(net.num(r["from"]), net.num(r["to"]) + 1) if str(ipaddress.IPv4Address(i)) not in used)
    else:
        free = sum(1 for i in range(x.lo + 1, x.hi) if str(ipaddress.IPv4Address(i)) not in used and str(ipaddress.IPv4Address(i)) != x.gw)
    p.say("ok" if free > n else "bad", "Addresses", f"{free} free in {x.name}{', VLAN ' + x.vlan if x.vlan else ''}")


def _int(v, lo: int, hi: int, what: str) -> int:
    try:
        n = int(v)
    except (TypeError, ValueError):
        n = lo - 1
    if not lo <= n <= hi:
        raise Stop(400, f"{what}: {lo} to {hi}.")
    return n


def _esc(k: str) -> str:
    """A key in the path of a JSON Patch."""
    return k.replace("~", "~0").replace("/", "~1")


def scaler_ops(at: str, md: dict, lo: int, hi: int) -> list[dict]:
    """The autoscaler of a pool: the two annotations that NKP reads, and no fixed number."""
    out, meta = [], md.get("metadata")
    if meta is None:
        out.append({"op": "add", "path": f"{at}/metadata", "value": {}})
    if (meta or {}).get("annotations") is None:
        out.append({"op": "add", "path": f"{at}/metadata/annotations", "value": {}})
    out += [{"op": "add", "path": f"{at}/metadata/annotations/{_esc(k)}", "value": str(v)} for k, v in ((nkp.MIN, lo), (nkp.MAX, hi))]
    return out + ([{"op": "remove", "path": f"{at}/replicas"}] if md.get("replicas") is not None else [])


def plan_nodes(p: Plan) -> None:
    """Another number of nodes in a pool, or its autoscaler (sample 3)."""
    f, x = p.f, p.on(str(p.f.get("ref") or ""))
    name, auto = str(f.get("pool") or ""), bool(f.get("auto"))
    pool = next((y for y in x.pools() if (y["cp"] and not name) or (not y["cp"] and y["name"] == name)), None)
    if pool is None:
        raise Stop(404, "This pool is not in the cluster any more.")
    api = _api(p)
    path, obj = _the(p, api)
    topo = nkp._in(obj, "spec", "capiCluster", "topology") or {}
    if pool["cp"]:
        if auto:
            raise Stop(400, "The control plane has no autoscaler.")
        n = _int(f.get("n"), 1, 5, "Nodes of the control plane")
        if n % 2 == 0:
            raise Stop(400, "The control plane has 1, 3 or 5 nodes: an even number is no safer.")
        was, at = nkp._num(nkp._in(topo, "controlPlane", "replicas")), f"{TOPO}/controlPlane"
        ops = [{"op": "test", "path": f"{at}/replicas", "value": was}, {"op": "replace", "path": f"{at}/replicas", "value": n}]
        now_n, label = was or pool["n"], "control plane"
        if n < now_n:
            p.say("look", "Fewer nodes for the control plane", "With 1 node, the cluster stops with it")
    else:
        mds = nkp._in(topo, "workers", "machineDeployments") or []
        i = next((i for i, m in enumerate(mds) if m.get("name") == name), None)
        if i is None:
            raise Stop(409, "The pool is not in NKPCluster: somebody changed it. Read the cluster again.")
        md, at = mds[i], f"{TOPO}/workers/machineDeployments/{i}"
        ops = [{"op": "test", "path": f"{at}/name", "value": name}]
        was, now_n, label = nkp._num(md.get("replicas")), pool["n"], f"pool {name}"
        if was is not None:
            ops.append({"op": "test", "path": f"{at}/replicas", "value": was})
        if auto:
            lo, hi = _int(f.get("min"), 1, 200, "The least number of nodes"), _int(f.get("max"), 1, 200, "The largest number of nodes")
            if lo > hi:
                raise Stop(400, "The least number of nodes is above the largest one.")
            n = hi
            ops += scaler_ops(at, md, lo, hi)
        else:
            n = _int(f.get("n"), 0, 200, "Number of nodes")
            ops += [{"op": "remove", "path": f"{at}/metadata/annotations/{_esc(k)}"} for k in (nkp.MIN, nkp.MAX) if k in (nkp._in(md, "metadata", "annotations") or {})]
            ops.append({"op": "replace" if was is not None else "add", "path": f"{at}/replicas", "value": n})
    if not auto and n == was:
        raise Stop(409, f"It has {n} node{'s' if n != 1 else ''} already.")
    p.call = lambda dry: patch(api, path, ops, dry)
    p.try_(f"{p.src.name} answers", p.call)
    more, mem, cpu = max(0, n - now_n), pool.get("mem") or 0, pool.get("cpu") or 0
    if more:
        room(p, pool.get("pe", ""), more, cpu, mem)
        addresses(p, (pool.get("nets") or [""])[0], more)
        if pool.get("project"):
            p.say("ok", "Same project", f"The new nodes go in {pool['project']}, like the others")
    elif not auto:
        held = x.inv.get("held") or []
        p.say(
            "bad" if held else "ok",
            "Pods that cannot stop",
            "; ".join(f"{h['name']} in {h['ns']}" for h in held[:4]) + ": the node under them would wait for ever" if held else "None: the pods of these nodes can move",
        )
    said_ = f"{f.get('min')} to {f.get('max')} nodes, chosen by the autoscaler" if auto else f"{n} node{'s' if n != 1 else ''}"
    p.title = f"{p.cluster}: {label} to {said_}"
    p.step(
        f"{p.src.name}: the {label} of {p.cluster} goes from {f'{was} to {n} nodes' if was is not None and not auto else f'the autoscaler to {said_}' if was is None else f'{was} nodes to {said_}'}",
        f"One object, NKPCluster {p.cluster}. Nothing else changes in it",
    )
    p.step(
        f"NKP makes {more} VM{'s' if more != 1 else ''}"
        if more and not auto
        else f"NKP removes {now_n - n} VM{'s' if now_n - n != 1 else ''}"
        if n < now_n and not auto
        else "NKP follows the load",
        "IT Factory follows them until the nodes are ready"
        if more and not auto
        else "The pods move first"
        if not auto
        else "A node is added when pods wait, and removed when it is nearly empty",
    )
    p.step("Read again", "The nodes, their addresses and their VMs come in by themselves")
    p.undo = "" if was is None or auto else f"To go back: {was} nodes again."
    p.goal = {"pool": name, "cp": pool["cp"], "n": None if auto else n}


def _api(p: Plan) -> k8s.Api:
    try:
        return writer(p.s, p.src)
    except Refused as e:
        raise Stop(409, str(e)) from None


def _the(p: Plan, api: k8s.Api) -> tuple[str, dict]:
    try:
        return the(api, p.ns, p.cluster)
    except Refused as e:
        raise Stop(409, str(e)) from None


def plan_pool(p: Plan) -> None:
    """A new pool, copied from one that works."""
    f = p.f
    p.on(str(f.get("ref") or ""))
    name = str(f.get("name") or "").strip()
    if not NAME.match(name):
        raise Stop(400, "The name of the pool: small letters, digits and dashes, 40 at most.")
    api = _api(p)
    path, obj = _the(p, api)
    topo = nkp._in(obj, "spec", "capiCluster", "topology") or {}
    mds = nkp._in(topo, "workers", "machineDeployments") or []
    if any(m.get("name") == name for m in mds):
        raise Stop(409, f"{p.cluster} has a pool {name} already.")
    like = next((m for m in mds if m.get("name") == f.get("like")), None)
    if like is None:
        raise Stop(400, "Choose the pool to copy.")
    n, cpu = _int(f.get("n"), 1, 200, "Number of nodes"), _int(f.get("cpu"), 2, 128, "vCPU of each node")
    mem, disk = _int(f.get("mem"), 4, 4096, "Memory of each node, in GB"), _int(f.get("disk"), 40, 4096, "Disk of each node, in GB")
    md = copy.deepcopy(like)
    md |= {"name": name, "replicas": n}
    ann = nkp._in(md, "metadata", "annotations")
    if ann:
        md["metadata"]["annotations"] = {k: v for k, v in ann.items() if k not in (nkp.MIN, nkp.MAX)}
    over = md.setdefault("variables", {}).setdefault("overrides", [])
    wc = next((v for v in over if v.get("name") == "workerConfig"), None)
    if wc is None:
        whole = next((v.get("value") for v in topo.get("variables") or [] if v.get("name") == "workerConfig"), None)
        if not whole:
            raise Stop(409, "The size of the nodes is not written where IT Factory knows it: this pool cannot be copied.")
        wc = {"name": "workerConfig", "value": copy.deepcopy(whole)}
        over.append(wc)
    d = wc["value"].setdefault("nutanix", {}).setdefault("machineDetails", {})
    d |= {"vcpuSockets": cpu, "vcpusPerSocket": 1, "memorySize": f"{mem}Gi", "systemDiskSize": f"{disk}Gi"}
    only = str(f.get("only") or "").strip()
    if only and not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9._/-]{0,60}[A-Za-z0-9])?=[A-Za-z0-9]([A-Za-z0-9._-]{0,60}[A-Za-z0-9])?", only):
        raise Stop(400, "Only for some pods: written key=value, such as workload=batch.")
    if only:
        k, _, v = only.partition("=")
        wc["value"]["taints"] = [{"key": k, "value": v, "effect": "NoSchedule"}]
    else:
        wc["value"].pop("taints", None)
    ops = [
        {"op": "test", "path": f"{TOPO}/workers/machineDeployments/0/name", "value": mds[0].get("name")},
        {"op": "add", "path": f"{TOPO}/workers/machineDeployments/-", "value": md},
    ]
    p.call = lambda dry: patch(api, path, ops, dry)
    p.try_(f"{p.src.name} answers", p.call)
    size = nkp._size(d)
    room(p, size.get("pe", ""), n, cpu, mem * GIB)
    addresses(p, (size.get("nets") or [""])[0], n)
    if size.get("project"):
        p.say("ok", "Same project", f"The nodes go in {size['project']}, like the others")
    p.title = f"{p.cluster}: new pool {name}, {n} node{'s' if n > 1 else ''}"
    p.step(f"{p.src.name}: a pool {name} in {p.cluster}", f"In the object NKPCluster {p.cluster}, a copy of {like['name']}: its image, its network, its project")
    p.step(f"NKP makes {n} VM{'s' if n > 1 else ''}", f"{cpu} vCPU, {mem} GB, {disk} GB of disk each. IT Factory follows them until they are ready")
    p.step("Read again", "The nodes, their addresses and their VMs come in by themselves")
    p.goal = {"pool": name, "cp": False, "n": n}


def prism_of(s, host: str) -> Element | None:
    """The Prism Central that NKP calls by this host."""
    for e in s.scalars(select(Element).where(Element.kind == "Prism Central")):
        if host and host.lower() in {str(a).lower() for a in (*(e.ips or []), *(e.fqdns or []), apps.host_of(((e.meta or {}).get("prism") or {}).get("url", "")))}:
            return e
    return None


def images(s, pc: Element | None) -> list[str]:
    """The disk images of a Prism Central, read now."""
    from . import libimages

    if pc is None:
        raise Refused("The Prism Central of this cluster is not in Components.")
    try:
        return [x["name"] for x in libimages.where(s, pc.id)["images"] if not x["iso"]]
    except Stop as e:
        raise Refused(e.message) from None


def pc_check(p: Plan, pc: Element | None) -> None:
    """NKP 2.19 asks for Prism Central 7.5 or 7.6."""
    v = next((str(x.get("version") or "") for x in ((pc.meta or {}).get("vers") or []) if x.get("product") == "Prism Central"), "") if pc is not None else ""
    m = re.search(r"(\d+)\.(\d+)", v)
    good = bool(m) and (int(m[1]), int(m[2])) in ((7, 5), (7, 6))
    p.say("ok" if good else "look", "Prism Central" + (f" {m[0]}" if m else ""), "NKP 2.19 asks for 7.5 or 7.6" if m else "Its version is not read: NKP 2.19 asks for 7.5 or 7.6")


def plan_upgrade(p: Plan) -> None:
    """An upgrade to the version of the management cluster (sample 4)."""
    f, x = p.f, p.on(str(p.f.get("ref") or ""))
    b = nkp.Lab(p.c).boss_of(x)
    if b is None or b.ref == x.ref or x.own:
        raise Stop(409, "The management cluster is not upgraded from here: follow the guide of NKP, with the program nkp, then upgrade the others here.")
    to, k = b.nkp, b.k8s
    if not nkp.older(x.nkp, to):
        raise Stop(409, f"{p.cluster} runs NKP {x.nkp or '?'}, and {b.name} runs {to}: nothing to upgrade to.")
    image = str(f.get("image") or "").strip()
    api = _api(p)
    _path, obj = _the(p, api)
    mds = nkp._in(obj, "spec", "capiCluster", "topology", "workers", "machineDeployments") or []
    held = x.inv.get("held") or []
    for h in held[:10]:
        p.say("bad", f"{h['name']}, in {h['ns']}, cannot stop", "Its rule allows 0 to stop. The node under it would wait for ever, and the upgrade with it")
    if not held:
        p.say("ok" if x.sid else "look", "Pods that cannot stop", "None" if x.sid else f"Not known: {p.cluster} is not read by Security itself")
    p.say("ok", f"{b.name} first", f"It is on {to} already")
    a, z = nkpcli.numbers(x.nkp), nkpcli.numbers(to)
    p.say("ok" if a[0] == z[0] and z[1] - a[1] <= 1 else "bad", "No version skipped", f"{x.nkp} to {to}")
    pc = prism_of(p.s, x.man.get("pc", ""))
    pc_check(p, pc)
    pj = x.facts()["projects"]
    p.say(
        "ok" if len(pj) < 2 else "bad",
        "One project",
        f"The nodes are in {len(pj)} projects of Prism Central: NKP 2.19 wants one"
        if len(pj) > 1
        else f"The {len(x.nodes)} nodes are in {pj[0][0] or 'no project'}"
        if pj
        else "Not known",
    )
    if not image:
        p.say("bad", "Image of the nodes", "Choose it")
    else:
        try:
            there = image in images(p.s, pc)
            p.say("ok" if there else "bad", "Image of the nodes", "In Prism Central already" if there else f"{image} is not in {pc.name if pc else 'Prism Central'}")
        except Refused as e:
            p.say("look", "Image of the nodes", f"Not checked. {e}")
        if k and k not in image:
            p.say("look", "Kubernetes of the image", f"Its name does not say {k}")
    big = max((y for y in x.pools()), key=lambda y: y.get("mem") or 0, default={})
    room(p, big.get("pe", ""), 1, big.get("cpu") or 0, big.get("mem") or 0)
    addresses(p, (big.get("nets") or [""])[0], 1)
    plan = {
        "apiVersion": f"{nkp.GROUPS['upgradeplans']}/v1alpha1",
        "kind": "UpgradePlan",
        "metadata": {
            "name": f"{p.cluster}-v{k}-v{to}",
            "namespace": p.ns,
            "labels": {"upgrade.nkp.nutanix.com/nkpcluster-name": p.cluster, "upgrade.nkp.nutanix.com/target-version": f"v{to}"},
        },
        "spec": {
            "nkpClusterRef": {"name": p.cluster, "namespace": p.ns},
            "version": f"v{to}",
            "kubernetesVersion": f"v{k}",
            "controlPlaneImage": image,
            "workerImages": {m["name"]: image for m in mds},
        },
    }
    p.call = lambda dry: create(api, f"/apis/{nkp.GROUPS['upgradeplans']}/v1alpha1/namespaces/{p.ns}/upgradeplans", plan, dry)
    if image:
        p.try_(f"{p.src.name} answers", p.call)
    p.title = f"{p.cluster}: upgrade to NKP {to}, Kubernetes {k}"
    cp = x.pools()[0]["n"] if x.pools() else 0
    p.step(f"{p.src.name} checks the versions and the images again", "IT Factory writes one object there, UpgradePlan. NKP does the work")
    p.step("The platform applications", "Certificates, monitoring, policies. The pods of your teams are not touched")
    p.step(f"The {cp} node{'s' if cp != 1 else ''} of the control plane, one after the other", "A new one is ready before an old one goes")
    p.step(f"The {len(x.nodes) - cp} workers, one after the other", "The pods move first. An application with 1 copy stops for a moment")
    p.step("Read again", "Versions, nodes and addresses in IT Factory")
    p.undo = f"An upgrade that has started cannot go back to {x.nkp}."
    p.goal = {"plan": plan["metadata"]["name"], "to": to}


# ---------- a new cluster


def text_(f: dict, k: str, what: str, needed: bool = True) -> str:
    """One field of the form: a name of Prism Central, on one line, that cannot be taken for an option."""
    v = " ".join(str(f.get(k) or "").split())
    if not v and not needed:
        return ""
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9 ._()/:+@-]{0,199}", v):
        raise Stop(400, f"{what}: choose it, or correct its name." if v else f"{what}: choose it.")
    return v


def ip_(f: dict, k: str, what: str) -> str:
    """One address of the form."""
    v = str(f.get(k) or "").strip()
    if not net.is_v4(v):
        raise Stop(400, f"{what}: an address, such as 192.0.2.100.")
    return v


def account(c, acc: str) -> tuple[str, str]:
    """The user name and the password of an account of the vault that this person may use."""
    s = c.s
    a = s.get(Account, acc)
    if a is not None and not c.is_admin and (not access.can_see(c, a) or access.must_ask(c, a)):
        a = None
    row = s.get(AccountPassword, (a.id, "")) if a is not None else None
    if row is None:
        raise Stop(400, "Choose the account of Prism Central that NKP keeps: an account of the vault with one password.")
    return a.name, crypto.box().unseal(row.secret, f"account password:{a.id}:")


def cluster_form(p: Plan) -> dict:
    """The fields of a new cluster, each checked: the same for the first one and for the next ones. {"opts", "pc", ...}."""
    f, s = p.f, p.s
    name = str(f.get("name") or "").strip()
    if not NAME.match(name):
        raise Stop(400, "The name of the cluster: small letters, digits and dashes, 40 at most.")
    env = str(f.get("env") or "")
    if env and env not in ENVS:
        raise Stop(400, "This environment does not exist.")
    pc = s.get(Element, str(f.get("pc") or ""))
    url = ((pc.meta or {}).get("prism") or {}).get("url", "") if pc is not None and pc.kind == "Prism Central" else ""
    if not url:
        raise Stop(400, "Choose the Prism Central.")
    api, lo, hi = ip_(f, "api", "Address of the API"), ip_(f, "lbFrom", "Load balancer, first"), ip_(f, "lbTo", "Load balancer, last")
    if net.num(lo) > net.num(hi) or net.num(hi) - net.num(lo) > 255:
        raise Stop(400, "The addresses of the load balancer go from the first to the last, 256 at most.")
    if net.num(lo) <= net.num(api) <= net.num(hi):
        raise Stop(400, "The address of the API cannot be one of the load balancer.")
    pods, svcs = str(f.get("pods") or "192.168.0.0/16").strip(), str(f.get("services") or "10.96.0.0/12").strip()
    try:
        nets = [ipaddress.IPv4Network(pods), ipaddress.IPv4Network(svcs)]
    except ValueError:
        raise Stop(400, "The networks of the pods and of the services are written 192.168.0.0/16.") from None
    pe, sub, image = text_(f, "pe", "Cluster"), text_(f, "subnet", "Subnet of the nodes"), text_(f, "image", "Image of the nodes")
    cp, w = _int(f.get("cp"), 1, 5, "Nodes of the control plane"), _int(f.get("workers"), 1, 200, "Workers")
    if cp % 2 == 0:
        raise Stop(400, "The control plane has 1, 3 or 5 nodes: an even number is no safer.")
    size = {
        k: _int(f.get(k), lo_, hi_, what)
        for k, lo_, hi_, what in (
            ("cpCpu", 2, 64, "vCPU of the control plane"),
            ("cpMem", 8, 1024, "Memory of the control plane, in GB"),
            ("cpDisk", 80, 4096, "Disk of the control plane, in GB"),
            ("wCpu", 2, 128, "vCPU of a worker"),
            ("wMem", 8, 4096, "Memory of a worker, in GB"),
            ("wDisk", 80, 4096, "Disk of a worker, in GB"),
        )
    }
    project, ctr = text_(f, "project", "Project", False), text_(f, "ctr", "Container for the pods")
    u = httpx.URL(url)
    opts = [
        ("cluster-name", name),
        ("endpoint", f"https://{u.host}:{u.port or 9440}"),
        ("control-plane-endpoint-ip", api),
        ("kubernetes-service-load-balancer-ip-range", f"{lo}-{hi}"),
        ("csi-storage-container", ctr),
        ("kubernetes-pod-network-cidr", pods),
        ("kubernetes-service-cidr", svcs),
    ]
    for who, n, c_, m, d in (("control-plane", cp, "cpCpu", "cpMem", "cpDisk"), ("worker", w, "wCpu", "wMem", "wDisk")):
        opts += [
            (f"{who}-prism-element-cluster", pe),
            (f"{who}-subnets", sub),
            (f"{who}-vm-image", image),
            (f"{who}-replicas", n),
            (f"{who}-vcpus", size[c_]),
            (f"{who}-memory", size[m]),
            (f"{who}-disk-size", size[d]),
            (f"{who}-pc-project", project),
        ]
    ssh = str(f.get("ssh") or "").strip()
    if ssh and not re.fullmatch(r"(ssh-(ed25519|rsa)|ecdsa-sha2-nistp\d+) [A-Za-z0-9+/=]+( [^\r\n]{0,100})?", ssh):
        raise Stop(400, "The SSH key is a public one, on one line: ssh-ed25519 …")
    if ssh:
        opts.append(("ssh-username", "nkp"))
    if f.get("insecure"):
        opts.append(("insecure", True))
    # what is there
    used, every = taken(s), [api] + [str(ipaddress.IPv4Address(i)) for i in range(net.num(lo), net.num(hi) + 1)]
    busy = [(a, used[a]) for a in every if a in used]
    p.say("bad" if busy else "ok", "Its addresses", f"{busy[0][0]} is taken: {busy[0][1]}" if busy else f"The API and {len(every) - 1} for the load balancer: free, no name, no VM")
    if not busy:  # 2.7d: free in Network is not enough when a machine that nobody wrote down sits there
        loud = nkpform.quiet(every)
        first_ = next(iter(loud), "")
        none = "No ping and no open port on these addresses"
        p.say("bad" if loud else "ok", "Nothing answers there", f"{first_} answers ({loud[first_]}): something uses it that Network does not know" if loud else none)
    home = subnet_with(s, api)
    if home is not None:
        inside = [a for a in every if net.status(home, a, {}) in ("ipam", "dhcp", "gateway", "system")]
        if inside:
            p.say("bad", "Not given to somebody else", f"{inside[0]} is in a range that Prism Central or a DHCP gives in {home.name}")
    cross = [x.name for x in s.scalars(select(Subnet)) if any(n.overlaps(ipaddress.IPv4Network((x.lo, 32 - (x.hi - x.lo + 1).bit_length() + 1))) for n in nets)]
    p.say("bad" if cross else "ok", "Pod and service networks", f"They cross {', '.join(cross[:4])} of Network: choose others" if cross else "They cross no subnet of Network")
    _room(p, pe, cp, w, size)
    addresses(p, sub, cp + w)
    pc_check(p, pc)
    seen_ = nkpform.found(s, pc, cluster=pe)  # 2.7d: with the account that reads, and what its category says
    row = next((r for r in seen_["rows"] if r["name"] == image), None)
    if row is not None:
        there = f"{image}, in Prism Central" + (f", for NKP {row['nkp']}" if row["nkp"] else "")
        p.say("ok" if row["here"] else "bad", "Image of the nodes", there if row["here"] else f"{image} is in {pc.name}, but not on {pe}")
        p.more["image"] = row
    else:
        try:
            has = image in images(s, pc)
            p.say("ok" if has else "bad", "Image of the nodes", f"{image}, in Prism Central" if has else f"{image} is not in {pc.name}")
        except Refused as e:
            p.say("look", "Image of the nodes", f"Not checked. {e}")
    if s.scalars(select(Element).where(func.lower(Element.name) == name)).first() is not None:
        p.say("bad", "Its name", f"Components has another {name} already")
    p.cluster, p.env = name, env if env != NONE else ""
    return {"opts": opts, "pc": pc, "every": every, "n": cp + w, "cp": cp, "w": w, "ssh": ssh, "home": home, "size": size}


def _room(p: Plan, pe: str, cp: int, w: int, z: dict) -> None:
    """The memory of the whole cluster, as one line."""
    n = cp + w
    room(p, pe, n, round((cp * z["cpCpu"] + w * z["wCpu"]) / n), round((cp * z["cpMem"] + w * z["wMem"]) * GIB / n))


def mirror(p: Plan, version: str) -> dict:
    """Where the nodes take their images (sample 5): {"opts", "password", "ca", "label"}. own, the id of another registry, "hub", or "inside"."""
    f, s = p.f, p.s
    to = str(f.get("from") or "own")
    if to == "inside":
        return {"opts": [("airgapped", True)], "password": "", "ca": "", "label": "The registry inside NKP", "bundle": True}
    try:
        if to == "hub":
            if not registry.setting(s)["hub"]["clusters"]:
                raise Refused("The Docker Hub account is not given to the clusters: Administration, Software library.")
            user, pw = registry.hub_account(s)
            p.say("look", "Images from the internet", "Each node needs a way out to registry-1.docker.io, now and at each upgrade")
            return {
                "opts": [("registry-mirror-url", registry.HUB), ("registry-mirror-username", user)],
                "password": pw,
                "ca": "",
                "label": "The internet, with the Docker Hub account",
            }
        r = registry.of(s, to)
        ca = registry.ca_pem(s) if to == "own" else r.cas
        have = (registry.versions(s).get(to) or {}).get(version)
        if not have:
            p.say("bad", f"Images of NKP {version}", f"They are not in {registry.label(s, to).replace('The ', 'the ')} yet: load them first")
        elif not have["ok"] or not {"platform", "apps"} <= set(have["images"]):
            p.say("bad", f"Images of NKP {version}", "This version is not complete there: load it again, with the platform applications")
        else:
            one = have["images"]["platform"][0].rpartition(":")
            p.say(
                "ok" if r.has(one[0], one[2]) else "bad",
                f"Images of NKP {version}",
                f"{sum(len(i) for i in have['images'].values())} images in {registry.label(s, to).replace('The ', 'the ')}; it answers the account of the nodes",
            )
        return {
            "opts": [("airgapped", True), ("registry-mirror-url", r.url + (f"/{r.base}" if r.base else "")), ("registry-mirror-username", r.auth[0])],
            "password": r.auth[1],
            "ca": ca,
            "label": registry.label(s, to),
        }
    except Refused as e:
        p.say("bad", "Where the images come from", str(e))
        return {"opts": [], "password": "", "ca": "", "label": ""}


def objects(prog, opts: list[tuple], creds: tuple[str, str], m: dict, ca: str, ssh: str, kube: str = "", box=None, version: str = "") -> tuple[list[dict], str]:
    """What nkp would make: its objects, and the command as a page shows it. Nothing is written: --dry-run. box (2.7d): the machine for nkp that tries it."""
    if box is not None:
        files = {n: text for n, text in (("mirror.pem", m["ca"]), ("ssh.pub", ssh), ("ca.pem", ca), ("kube", kube)) if text.strip()}
        more = [
            *opts,
            *m["opts"],
            ("registry-mirror-password", m["password"]),
            ("registry-mirror-cacert", "./mirror.pem" if "mirror.pem" in files else ""),
            ("ssh-public-key-file", "./ssh.pub" if "ssh.pub" in files else ""),
            ("additional-trust-bundle", "./ca.pem" if "ca.pem" in files else "", False),
            ("kubeconfig", "./kube" if "kube" in files else ""),
            ("dry-run", True),
            ("output", "yaml"),
        ]
        hide = tuple(x for x in (creds[1], m["password"]) if x)
        code, out, args = nkpbox.trial(box, version, more, {"NUTANIX_USER": creds[0], "NUTANIX_PASSWORD": creds[1]}, files)
        if code:
            raise Refused("nkp says no: " + nkpcli.clean(next((x for x in reversed(out.splitlines()) if x.strip()), "nothing"), hide)[-500:])
        return _docs(out), nkpcli.shown([a for a in args if not a.startswith(("--dry-run", "--output"))], hide)
    with tempfile.TemporaryDirectory(prefix="nkp-files-") as d:

        def put(n: str, t: str) -> str:
            if not t.strip():
                return ""
            with open(f"{d}/{n}", "w", opener=lambda a, b: os.open(a, b, 0o600)) as f:
                f.write(t)
            return f"{d}/{n}"

        more = [
            *opts,
            *m["opts"],
            ("registry-mirror-password", m["password"]),
            ("registry-mirror-cacert", put("mirror.pem", m["ca"])),
            ("ssh-public-key-file", put("ssh.pub", ssh)),
            ("additional-trust-bundle", put("ca.pem", ca), False),
            ("kubeconfig", put("kube", kube)),
            ("dry-run", True),
            ("output", "yaml"),
        ]
        hide = tuple(x for x in (creds[1], m["password"]) if x)
        args = nkpcli.line(prog, ("create", "cluster", "nutanix"), more)
        code, out = nkpcli.run(args, {"NUTANIX_USER": creds[0], "NUTANIX_PASSWORD": creds[1]}, timeout=180)
        if code:
            raise Refused("nkp says no: " + nkpcli.clean(next((x for x in reversed(out.splitlines()) if x.strip()), "nothing"), hide)[-500:])
        cmd = nkpcli.shown([a for a in args if not a.startswith(("--dry-run", "--output"))], hide).replace(d, ".")
    return _docs(out), cmd


def _docs(out: str) -> list[dict]:
    """The objects that nkp printed."""
    out = out[out.find("apiVersion:") :] if "apiVersion:" in out else ""
    docs: list[dict] = []
    try:
        for x in yaml.safe_load_all(out):
            docs += (x.get("items") or []) if isinstance(x, dict) and str(x.get("kind", "")).endswith("List") else [x] if isinstance(x, dict) and x.get("kind") else []
    except yaml.YAMLError:
        raise Refused("nkp printed something that is not its objects.") from None
    if not docs:
        raise Refused("nkp printed no object.")
    return sorted(docs, key=lambda x: {"Namespace": 0, "Secret": 1, "ConfigMap": 1}.get(x["kind"], 2))


def masked(docs: list[dict]) -> str:
    """The objects as the page shows them: a Secret without what it holds."""
    out = []
    for x in copy.deepcopy(docs):
        if x.get("kind") == "Secret":
            for k in ("data", "stringData"):
                if x.get(k):
                    x[k] = dict.fromkeys(x[k], "(hidden)")
            (x.get("metadata") or {}).pop("annotations", None)
        out.append(yaml.safe_dump(x, sort_keys=False, allow_unicode=True))
    return "---\n".join(out)


def _kube(api: k8s.Api) -> str:
    """A kubeconfig for the program, with the account that writes."""
    return yaml.safe_dump(
        {
            "apiVersion": "v1",
            "kind": "Config",
            "current-context": "boss",
            "contexts": [{"name": "boss", "context": {"cluster": "boss", "user": "it-factory"}}],
            "clusters": [{"name": "boss", "cluster": {"server": api.url, "certificate-authority-data": base64.b64encode(api.cas.encode()).decode()}}],
            "users": [{"name": "it-factory", "user": {"token": api.token}}],
        }
    )


def machine(p: Plan, pc_id: str, version: str):
    """2.7d: the machine for nkp that tries this change, with the version on it; None while no machine is ready for this Prism Central."""
    box = nkpbox.pick(p.s, pc_id, str(p.f.get("box") or ""))
    if box is None:
        if p.f.get("box"):
            raise Stop(400, "This machine for nkp is not ready for this Prism Central.")
        return None
    nkpbox.ensure(p.s, box, version)
    p.s.flush()
    p.s.expunge(box)
    p.say("ok", f"Tried on {box.name}", "A machine for nkp: the program does not run on the server of IT Factory")
    return box


def plan_cluster(p: Plan) -> None:
    """A new cluster, made by a management cluster (sample 6)."""
    f, s = p.f, p.s
    p.sid = str(f.get("boss") or "")
    p.src = _boss(s, p.sid)
    p.cluster = str(f.get("name") or "").strip()
    p.right()
    lab = nkp.Lab(p.c)
    b = next((o for o in lab.every if o.sid == p.sid), None)
    if b is None or not b.own:
        raise Stop(409, f"{p.src.name} manages no cluster.")
    p.x, p.bossv = b, b.nkp
    p.ahead()
    p.ns = str(f.get("ws") or "").strip() or "default"
    if not re.fullmatch(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?", p.ns):
        raise Stop(400, "The workspace is written as its namespace, such as app-owners.")
    api = _api(p)
    creds = account(p.c, str(f.get("acc") or ""))
    form = cluster_form(p)
    if any(x["name"] == p.cluster for x in b.own["clusters"]):
        p.say("bad", "Its name", f"{b.name} has a cluster {p.cluster} already")
    m = mirror(p, b.nkp)
    if m.get("bundle"):
        raise Stop(400, "The registry inside NKP is for the first cluster: choose another place for the images.")
    try:
        box = machine(p, form["pc"].id, b.nkp)
        prog, ca = None if box else nkpcli.program(s, b.nkp), "" if f.get("insecure") else web.published_cas(s)
        docs, cmd = objects(prog, [*form["opts"], ("namespace", p.ns)], creds, m, ca, form["ssh"], _kube(api), box, b.nkp)
        p.say("ok", "nkp says yes", f"{len(docs)} objects, nothing written yet (dry run)")
        p.more |= {"cmd": cmd, "objects": masked(docs)}
        for x in docs:
            where = place(api, x)
            st, d = create(api, where, x, True)
            who = f"{x['kind']} {(x.get('metadata') or {}).get('name', '')}"
            if st in (200, 201):
                continue
            t = said(st, d)
            late = st != 403 and re.search(r"secrets? .*not found|not found.*secret|namespaces? .*not found", t, re.I)  # what it needs is in the same list, not made yet
            p.say("look" if late else "bad", f"{p.src.name}, for {who}", f"Checked only when it is made: {t}" if late else t)
        if p.ok:
            p.say("ok", f"{p.src.name} says yes", "Each object was tried there without writing it")

        def write(dry: bool) -> tuple[int, dict]:
            st, d = 201, {}
            for x in docs:
                st, d = create(api, place(api, x), x, dry)
                if st == 409 and x["kind"] in ("Secret", "ConfigMap", "Namespace"):
                    continue
                if st not in (200, 201):
                    return st, d
            return 201, d

        p.call = write
    except Refused as e:
        p.say("bad", "The program nkp", str(e))
    p.title = f"New cluster {p.cluster}, by {p.src.name}"
    p.step(f"{p.src.name}: the cluster, and its access to Prism Central", f"The account {creds[0]} of the vault, never shown")
    p.step(f"NKP makes {form['n']} VMs on {f.get('pe')}", "Followed until every node is ready")
    p.step("IT Factory", f"The cluster in Components, {len(form['every'])} addresses in Network")
    p.hold = form["every"]
    p.goal = {"new": p.cluster, "n": form["n"], "api": f.get("api")}


PLANS = {"nodes": plan_nodes, "pool": plan_pool, "upgrade": plan_upgrade, "cluster": plan_cluster}


def plan(c: Ctx, kind: str, f: dict) -> Plan:
    """Everything checked now, nothing written."""
    from . import nkpfirst

    fn = PLANS.get(kind) or (nkpfirst.plan_first if kind == "first" else None)
    if fn is None:
        raise Stop(404, "There is no such change.")
    p = Plan(c, kind, f)
    p.hold, p.goal, p.call = [], {}, None
    fn(p)
    return p


# ---------- asked, approved, written, followed


def label(x: KubeChange) -> str:
    """How a change is called: K8S-0012."""
    return f"K8S-{x.num:04d}"


def approvers(s, x_env: str, sid: str, me: str) -> bool:
    """Whether somebody else can approve: another admin who signed in, or a group with the right."""
    if any(p.id != me for p in s.scalars(select(Person).where(Person.role == "Admin"))):
        return True
    return any("approve" in r["may"] for r in rules(s)["rows"].get(sid) or [])


def submit(c: Ctx, kind: str, f: dict, why: str) -> KubeChange:
    """The last button: checked again, then kept, and begun when nobody has to approve it."""
    s = c.s
    s.execute(text("SELECT pg_advisory_xact_lock(7061207)"))
    p = plan(c, kind, f)
    if not p.ok:
        raise Stop(409, "; ".join(f"{x['t']}: {x['more']}" for x in p.lines if x["lv"] == "bad")[:900])
    if s.scalars(select(KubeChange).where(KubeChange.source == p.sid, KubeChange.cluster == p.cluster, KubeChange.st.in_(LIVE))).first() is not None:
        raise Stop(409, f"A change of {p.cluster} runs or waits already.")
    why, g = " ".join(why.split())[:1000], gate(s, p.env)
    if g and len(why) < 5:
        raise Stop(400, "Say why: another person reads it before answering.")
    if g and not approvers(s, p.env, p.sid, c.me):
        raise Stop(409, "Nobody else can approve this change yet: ask another admin to sign in once.")
    start = None
    if f.get("when"):
        try:
            start = dt.datetime.fromisoformat(str(f["when"]))
        except ValueError:
            raise Stop(400, "The time is not right.") from None
        start = start if start.tzinfo else start.replace(tzinfo=dt.UTC)
        if not now() < start < now() + dt.timedelta(days=60):
            raise Stop(400, "Choose a time in the next 60 days.")
    x = KubeChange(
        id=new_id(),
        num=(s.scalar(select(func.max(KubeChange.num))) or 0) + 1,
        kind=kind,
        title=p.title[:300],
        source=p.sid,
        cluster=p.cluster,
        env=p.env,
        who=c.me,
        who_name=c.name,
        why=why,
        st="wait" if g else "planned" if start else "running",
        gate=g,
        form=f,
        steps=p.steps,
        info={"goal": p.goal, "undo": p.undo, "cmd": p.more.get("cmd", "")},
        start=start,
    )
    if x.st == "running":
        tasks.free_to_start(s)
    s.add(x)
    for a in p.hold:
        home = subnet_with(s, a)
        if home is not None:
            s.add(IpAddress(subnet_id=home.id, ip=a, host="", fqdn="", fn=(f"API of {p.cluster}" if a == p.goal.get("api") else f"Load balancer of {p.cluster}")[:60], owner=c.me))
    s.flush()
    c.audit("Kubernetes change asked", f"{label(x)}: {x.title}", "waits for another person" if g else f"at {start:%d %b %H:%M} UTC" if start else "")
    s.commit()
    if x.st == "running":
        go(x.id)
    return x


def free(s, x: KubeChange) -> None:
    """The addresses taken for a cluster that was not made are given back."""
    if x.kind in ("cluster", "first"):
        for a in s.scalars(select(IpAddress).where(IpAddress.fn.in_([f"API of {x.cluster}"[:60], f"Load balancer of {x.cluster}"[:60]]))):
            s.delete(a)


def get(c: Ctx, cid: str, lock: bool = False) -> KubeChange:
    """One change this person may see: theirs, or one of a cluster where they have a right."""
    x = c.s.get(KubeChange, cid, with_for_update=lock)
    if x is None or not (x.who == c.me or may(c, x.source, x.cluster)):
        raise Stop(404, "This change does not exist.")
    return x


def answer(c: Ctx, cid: str, yes: bool, reason: str = "") -> KubeChange:
    """Another person approves, or refuses."""
    from .core import EMERGENCY

    x = get(c, cid, True)
    if x.st != "wait":
        raise Stop(409, "This change does not wait for an answer any more.")
    if x.who == c.me:
        raise Stop(403, "Nobody approves their own change.")
    if c.me == EMERGENCY or "approve" not in may(c, x.source, x.cluster):
        raise Stop(403, "Your groups may not approve this change.")
    if not yes and len(reason.strip()) < 3:
        raise Stop(400, "Say why.")
    x.by, x.by_name, x.by_at, x.reason = c.me, c.name, now(), "" if yes else reason.strip()[:500]
    late = x.start is not None and x.start > now()
    if yes and not late:
        tasks.free_to_start(c.s)  # 2.7b: an update would cut the writing
    x.st = "refused" if not yes else "planned" if late else "running"
    if not yes:
        x.done = now()
        free(c.s, x)
    c.audit("Kubernetes change approved" if yes else "Kubernetes change refused", f"{label(x)}: {x.title}", f"asked by {x.who_name}")
    c.s.commit()
    if x.st == "running":
        go(x.id)
    return x


def cancel(c: Ctx, cid: str) -> KubeChange:
    """Taken back while it waits."""
    x = get(c, cid, True)
    if x.st not in ("wait", "planned") or not (x.who == c.me or c.is_admin):
        raise Stop(409, "This change cannot be taken back any more.")
    x.st, x.done = "cancelled", now()
    free(c.s, x)
    c.audit("Kubernetes change taken back", f"{label(x)}: {x.title}")
    return x


def go(cid: str) -> None:
    """Write it, in a thread."""
    if INLINE:
        _write(cid)
    else:
        threading.Thread(target=_write, args=(cid,), name="kubernetes-change", daemon=True).start()


class _As:
    """The person who asked, for the planner, when the change begins later: with an admin's sight; their right was checked when they asked."""

    def __init__(self, s, x: KubeChange):
        self.s, self.me, self.name, self.groups, self.is_admin, self.is_security, self.role = s, x.who, x.who_name, [], True, True, "Admin"
        self.security_right, self.row = False, None

    def audit(self, *a) -> None:
        pass


def _write(cid: str) -> None:
    """Plan it again, on what is there now, then write."""
    from . import nkpfirst

    with db.session() as s:
        x = s.get(KubeChange, cid, with_for_update=True)
        if x is None or x.st != "running" or (x.info or {}).get("written"):
            return
        x.info = x.info | {"written": now().isoformat(timespec="seconds")}  # claimed: never written twice
        _step(x, 0, "run")
        s.commit()
        try:
            if x.kind in ("cluster", "first"):
                free(s, x)  # its own addresses are no reason to refuse it
                s.flush()
            p = plan(_As(s, x), x.kind, x.form)
            if not p.ok:
                raise Refused("; ".join(f"{y['t']}: {y['more']}" for y in p.lines if y["lv"] == "bad"))
            for a in p.hold:
                home = subnet_with(s, a)
                if home is not None:
                    s.add(
                        IpAddress(
                            subnet_id=home.id, ip=a, host="", fqdn="", fn=(f"API of {x.cluster}" if a == p.goal.get("api") else f"Load balancer of {x.cluster}")[:60], owner=x.who
                        )
                    )
            if x.kind == "first":
                nkpfirst.send(s, x, p)
                s.commit()
                return
            st, d = p.call(False)
            if st not in (200, 201):
                raise Refused(said(st, d))
            _step(x, 0, "ok", "Written")
            _step(x, 1, "run")
            record(s, x.who, "", "Kubernetes change written", f"{label(x)}: {x.title}", f"approved by {x.by_name}" if x.by_name else "")
            s.commit()
        except Exception as e:  # noqa: BLE001  the page always gets an end
            if not isinstance(e, (Refused, Stop)):
                log.exception("A Kubernetes change")
            s.rollback()
            x = s.get(KubeChange, cid)
            fail(s, x, e.message if isinstance(e, Stop) else str(e) if isinstance(e, Refused) else f"It stopped: {type(e).__name__}.")
            s.commit()


def fail(s, x: KubeChange, why: str) -> None:
    """The change stops, with why. Nothing more is written."""
    i = next((i for i, st in enumerate(x.steps) if st["st"] == "run"), 0)
    _step(x, i, "bad", why[:600])
    x.st, x.done = "failed", now()
    if i == 0:
        free(s, x)
    record(s, x.who, "", "Kubernetes change failed", f"{label(x)}: {x.title}", why[:400])


def _step(x: KubeChange, i: int, st: str, say: str = "") -> None:
    steps = [dict(y) for y in x.steps]
    if i < len(steps):
        t = now().isoformat(timespec="seconds")
        steps[i] |= {"st": st} | ({"say": say} if say else {}) | ({"from": t} if st == "run" else {"to": t})
        x.steps = steps
    if x.steps and st == "run":
        x.info = x.info | {"step": i}


def tick(t: dt.datetime | None = None) -> None:
    """Each minute: the changes whose time came, and how far the others are, from the readings of nkp.tick."""
    t = t or now()
    with db.session() as s:
        due = [x.id for x in s.scalars(select(KubeChange).where(KubeChange.st == "planned", KubeChange.start <= t).with_for_update(skip_locked=True))]
        if due and tasks.update_on(s) is not None:
            due = []  # 2.7b: at the first minute after the update
        for i in due:
            s.get(KubeChange, i).st = "running"
        ids = list(s.scalars(select(KubeChange.id).where(KubeChange.st == "running", KubeChange.kind != "first")))
        s.commit()
    for i in due:
        go(i)
    for i in ids:
        with contextlib.suppress(Refused), db.session() as s:
            x = s.get(KubeChange, i, with_for_update={"skip_locked": True})
            if x is not None and x.st == "running":
                follow(s, x, t)
                s.commit()


def follow(s, x: KubeChange, t: dt.datetime) -> None:
    """Where a written change is."""
    if not (x.info or {}).get("written"):
        return
    if x.steps[0]["st"] != "ok":  # the server stopped between the claim and the answer of NKP
        if dt.datetime.fromisoformat(x.info["written"]) < t - dt.timedelta(minutes=15):
            fail(s, x, "IT Factory stopped while it wrote. Look at the cluster, then ask again if nothing changed.")
        return
    live = get_setting(s, nkp.live_key(x.source), {}) or {}
    man = live.get("man") or (get_setting(s, k8sinv.key(x.source), {}) or {}).get("nkp") or {}
    if live.get("err") or (live.get("manAt") or "") < x.info["written"][:19]:
        return  # not read since
    g = x.info.get("goal") or {}
    one = next((y for y in man.get("clusters") or [] if y["name"] == x.cluster), None)
    if x.kind in ("nodes", "pool") and one is not None:
        ms = [m for m in one["machines"] if m["cp"] == g["cp"] and (g["cp"] or m["pool"] == g["pool"])]
        ok = sum(m["ok"] for m in ms)
        _say(x, 1, f"{ok} of {len(ms)} ready")
        if g["n"] is None or (len(ms) == g["n"] and ok == g["n"]):
            end(s, x, [f"{ok} of {len(ms)} ready", "Read"])
    elif x.kind == "upgrade" and one is not None:
        pl = next((y for y in man.get("plans") or [] if y["name"] == g["plan"]), None)
        if pl is None:
            return
        phase, cur = pl["phase"].lower(), next((y for y in reversed(pl["steps"]) if y["name"]), {})
        msg = ": ".join(y for y in (cur.get("name", ""), cur.get("st", ""), cur.get("msg", "")) if y) or pl["phase"]
        new = [m for m in one["machines"] if m["ver"] and m["ver"] == pl["k8s"] and m["ok"]]
        i = 1 if "kubernetes" not in cur.get("name", "") else 2 if sum(m["cp"] for m in new) < sum(m["cp"] for m in one["machines"]) else 3
        if phase in nkp.STOPPED:
            _say(x, i, msg)
            fail(s, x, f"NKP stopped the upgrade. {msg}")
        elif phase in nkp.OVER | {"upgraded"}:
            end(s, x, ["Done", f"{sum(m['cp'] for m in new)} on the new version", f"{len(new) - sum(m['cp'] for m in new)} on the new version", "Read"])
        else:
            for j in range(1, i):
                if x.steps[j]["st"] != "ok":
                    _step(x, j, "ok")
            if x.steps[i]["st"] != "run":
                _step(x, i, "run")
            _say(x, i, msg + (f". {len(new)} of {len(one['machines'])} nodes on the new version" if i > 1 else ""))
    elif x.kind == "cluster":
        ms = (one or {}).get("machines") or []
        ok = sum(m["ok"] for m in ms)
        _say(x, 1, f"{ok} of {g['n']} nodes ready" if one else "Not seen yet")
        if one is not None and ok >= g["n"]:
            component(s, x, one["host"] or g.get("api", ""))
            end(s, x, [f"{ok} nodes ready", "In Components. To read its pods and its disks: Security, Sources, Add a Kubernetes cluster"])
    if x.st == "running" and dt.datetime.fromisoformat(x.info["written"]) < t - dt.timedelta(hours=6):
        fail(s, x, "Not finished after 6 hours. NKP goes on by itself: look at the cluster.")


def _say(x: KubeChange, i: int, say: str) -> None:
    if i < len(x.steps) and x.steps[i].get("say") != say:
        steps = [dict(y) for y in x.steps]
        steps[i]["say"] = say[:400]
        x.steps = steps


def end(s, x: KubeChange, says: list[str]) -> None:
    """Every step after the first is done."""
    for i, t in enumerate(says, 1):
        _step(x, i, "ok", t)
    x.st, x.done = "done", now()
    record(s, x.who, "", "Kubernetes change done", f"{label(x)}: {x.title}", "")


def component(s, x: KubeChange, host: str) -> Element:
    """The new cluster in Components."""
    e = s.scalars(select(Element).where(func.lower(Element.name) == x.cluster)).first()
    if e is None:
        boss = next((e2 for e2 in s.scalars(select(Element).where(Element.kind == "Kubernetes")) if x.source and apps.k8s_source(e2) == x.source), None)
        e = Element(
            name=x.cluster,
            kind="Kubernetes",
            descr="A cluster of NKP",
            env=x.env,
            ips=[host] if host else [],
            fqdns=[],
            meta={"nkp": True} | ({"mgmt": boss.id} if boss is not None else {}),
        )
        s.add(e)
        s.flush()
        record(s, x.who, "", "Component added", f"{x.cluster} Kubernetes", label(x))
    return e


# ---------- the pages


def view(c: Ctx, x: KubeChange, whole: bool = False) -> dict:
    """One change."""
    mine = may(c, x.source, x.cluster)
    out = {
        "id": x.id,
        "num": label(x),
        "kind": x.kind,
        "title": x.title,
        "cluster": x.cluster,
        "env": x.env,
        "st": x.st,
        "who": x.who_name or x.who,
        "at": x.at.isoformat(timespec="seconds"),
        "done": x.done.isoformat(timespec="seconds") if x.done else "",
        "start": x.start.isoformat(timespec="seconds") if x.start else "",
        "by": x.by_name,
        "reason": x.reason,
        "gate": x.gate,
        "answer": x.st == "wait" and x.who != c.me and "approve" in mine,
        "back": x.st in ("wait", "planned") and (x.who == c.me or c.is_admin),
    }
    if whole:
        out |= {
            "why": x.why,
            "steps": x.steps,
            "undo": x.info.get("undo", ""),
            "cmd": x.info.get("cmd", ""),
            "lines": x.info.get("lines") or [],
            "made": x.info.get("made") or {},
            "clean": bool(x.info.get("left")),
        }
    return out


def listed(c: Ctx, cluster: str = "") -> list[dict]:
    """The last changes this person may see."""
    q = select(KubeChange).order_by(KubeChange.num.desc()).limit(200)
    if cluster:
        q = q.where(KubeChange.cluster == cluster)
    return [view(c, x) for x in c.s.scalars(q) if x.who == c.me or may(c, x.source, x.cluster)][:50]


def choices(c: Ctx, kind: str, ref: str = "") -> dict:
    """What the form of a change offers."""
    s = c.s
    if kind == "upgrade":
        x = next((x for x in nkp.Lab(c).seen() if x.ref == ref), None)
        if x is None or "upgrade" not in may(c, x.boss, x.man.get("name", "")):
            raise Stop(404, "This cluster is not in your list.")
        b = nkp.Lab(c).boss_of(x)
        try:
            found, why = images(s, prism_of(s, x.man.get("pc", ""))), ""
        except Refused as e:
            found, why = [], str(e)
        k = b.k8s if b else ""
        return {"to": b.nkp if b else "", "k8s": k, "images": sorted(found, key=lambda n: (k not in n, "nkp" not in n.lower(), n.lower())), "why": why}
    from . import itopsplan

    bosses = []
    for o in nkp.Lab(c).every:
        if o.own and o.sid and "new" in may(c, o.sid):
            src = s.get(SecSource, o.sid)
            bosses.append(
                {
                    "id": o.sid,
                    "name": o.name,
                    "nkp": o.nkp,
                    "ok": nkpcli.ready(o.nkp),
                    "writer": bool((src.meta or {}).get("writer")),
                    "ws": sorted({x["ns"] for x in o.own["clusters"]} | {"default"}),
                    "like": [like(x) for x in o.own["clusters"] if x.get("pools")],
                }
            )
    if not bosses and not c.is_admin:
        raise Stop(403, "Your groups may not make a cluster.")
    got = itopsplan.lists(c if c.is_admin else _As2(c))
    projects: dict[str, set[str]] = {}
    for cid, kept in vmlists.every(s).items():
        for v in kept.vms:
            if v.get("pj"):
                projects.setdefault(cid, set()).add(str(v["pj"]))
    pcs = [
        {
            "id": x["id"],
            "name": x["name"],
            "clusters": [
                {
                    "name": k["name"],
                    "boxes": [b["name"] for b in k["boxes"]],
                    "subnets": sorted({n["name"] for n in got["subnets"] if n["pc"] == x["id"] and n["cl"] in ("", k["name"])}),
                    "projects": sorted(projects.get(k["id"], set())),
                }
                for k in got["clusters"]
                if k["pc"] == x["id"] and k["ahv"]
            ],
        }
        for x in got["pcs"]
    ]
    st = registry.setting(s)
    own = {v: x["ok"] for v, x in (registry.versions(s).get("own") or {}).items()}
    accs = [
        {"id": a.id, "name": a.label}
        for a in s.scalars(select(Account).where(Account.pw_mode == "one").order_by(Account.name))
        if c.is_admin or (access.can_see(c, a) and not access.must_ask(c, a))
    ]
    return {
        "bosses": bosses,
        "pcs": pcs,
        "accounts": accs,
        "envs": [e for e in ENVS if e != NONE],
        "registry": {"on": registry.on(), "address": registry.address(), "versions": own},
        "others": [{"id": x["id"], "name": x["name"], "versions": {v: y["ok"] for v, y in (registry.versions(s).get(x["id"]) or {}).items()}} for x in st["others"]],
        "hub": st["hub"]["clusters"] and bool(st["hub"]["user"]),
        "programs": [v for v in nkpcli.programs(s) if nkpcli.ready(v)],
        "first": c.is_admin,
        "machines": [{"id": m.id, "name": m.name, "pcs": m.pcs, "busy": nkpbox.busy(m), "job": m.job_title if nkpbox.busy(m) and c.is_admin else ""} for m in nkpbox.ready(s)],  # 2.7d
    }


class _As2:
    """The lists of the form for a person whose group may make a cluster: names only."""

    def __init__(self, c: Ctx):
        self.__dict__ |= {"s": c.s, "me": c.me, "name": c.name, "groups": c.groups, "is_admin": True, "is_security": True, "role": "Admin", "row": c.row, "security_right": False}


def found(c: Ctx, q: dict) -> dict:
    """2.7d: what the form of a new cluster finds by itself, for the Prism Central and the cluster chosen: the versions, the node images, a subnet and addresses."""
    s, first = c.s, q.get("kind") == "first"
    got = choices(c, "first" if first else "cluster")  # the same rights as the form
    pc = next((x for x in got["pcs"] if x["id"] == q.get("pc")), None)
    cl = next((k for k in (pc or {}).get("clusters", []) if k["name"] == q.get("pe")), None)
    boss = next((b for b in got.get("bosses", []) if b["id"] == q.get("boss")), None)
    version = str(q.get("version") or (boss or {}).get("nkp") or "")
    out = {"versions": nkpform.versions(s, "" if first else (boss or {}).get("nkp", "")), "images": [], "library": [], "why": "", "pick": "", "to": nkpform.usual(s) | {"clusters": None}}
    if pc is None or cl is None:
        return out
    e = s.get(Element, pc["id"])
    k8s = next((o.k8s for o in nkp.Lab(c).every if boss and o.sid == boss["id"]), "")
    seen_ = nkpform.found(s, e, version, k8s, cl["name"])
    out |= {"images": seen_["rows"], "why": seen_["why"], "pick": seen_["pick"]}
    if not any(r["fits"] for r in seen_["rows"]):
        out["library"] = nkpform.library(s, version)
    try:
        n = int(q.get("n") or 0)
    except ValueError:
        n = 0
    out["net"] = nkpform.proposed(s, taken(s), cl["subnets"], cl["name"], str(q.get("subnet") or ""), min(max(n, 0), 64))
    return out


def like(x: dict) -> dict:
    """A cluster that works, to start from: its sizes, its image and its networks."""
    cp = next((y for y in x["pools"] if y["cp"]), {})
    w = next((y for y in x["pools"] if not y["cp"]), {})
    gb = lambda v: round((v or 0) / GIB)  # noqa: E731
    return {
        "name": x["name"],
        "ws": x["ns"],
        "pcHost": x.get("pc", ""),
        "pe": w.get("pe") or cp.get("pe", ""),
        "subnet": (w.get("nets") or cp.get("nets") or [""])[0],
        "image": w.get("image", ""),
        "project": w.get("project", ""),
        "ctr": (x.get("ctr") or [""])[0],
        "cp": cp.get("want") or 3,
        "cpCpu": cp.get("cpu") or 4,
        "cpMem": gb(cp.get("mem")) or 16,
        "cpDisk": gb(cp.get("disk")) or 80,
        "workers": w.get("want") or 3,
        "wCpu": w.get("cpu") or 8,
        "wMem": gb(w.get("mem")) or 32,
        "wDisk": gb(w.get("disk")) or 80,
    }


def rights(c: Ctx, x: "nkp.One") -> dict:
    """The buttons of the page of a cluster."""
    if not x.boss or not x.man:
        return {"nodes": False, "upgrade": False, "why": ""}
    m, b = may(c, x.boss, x.man.get("name", "")), x.lab.boss_of(x)
    src = x.lab.sources.get(x.boss)
    why = ""
    if m & {"nodes", "upgrade"}:
        if b is None or not nkpcli.ready(b.nkp):
            why = "Reading only: IT Factory writes from NKP 2.19."
        elif not (src.meta or {}).get("writer"):
            why = f"Reading only: IT Factory has no account that writes on {src.name} yet." + (" Administration, Kubernetes gives the file." if c.is_admin else "")
    return {"nodes": "nodes" in m and not why, "upgrade": "upgrade" in m and not why and bool(x.newer()), "why": why}


# ---------- Administration, Kubernetes


def admin_view(s, c: Ctx) -> dict:
    """The rights, the two accounts of each management cluster, the approvals (sample 7)."""
    r, out = rules(s), []
    for o in nkp.Lab(c).every:
        if o.sid and o.own:
            m = s.get(SecSource, o.sid).meta or {}
            out.append(
                {
                    "id": o.sid,
                    "name": o.name,
                    "nkp": o.nkp,
                    "ok": nkpcli.ready(o.nkp),
                    "clusters": sorted(x["name"] for x in o.own["clusters"]),
                    "rows": r["rows"].get(o.sid) or [],
                    "reader": m.get("user", ""),
                    "readAt": o.at,
                    "writer": m.get("writerUser", "") if m.get("writer") else "",
                    "has": bool(m.get("writer")),
                    "writerAt": m.get("writerAt", ""),
                }
            )
    return {"bosses": out, "may": MAY, "approve": {e: bool(r["approve"].get(e)) for e in ENVS}, "yaml": YAML, "cmd": TOKEN_CMD}


def save_rules(c: Ctx, rows: dict, approve: dict) -> None:
    """Keep the rights and the approvals."""
    was, out = rules(c.s), {}
    for sid, xs in rows.items():
        _boss(c.s, sid)
        clean: list[dict] = []
        for r in xs[:200]:
            g, k = str(r.get("group") or "").strip()[:200], str(r.get("cluster") or "")[:80]
            m = [y for y in MAY if y in (r.get("may") or [])]
            if g and m and not any(y["group"].lower() == g.lower() and y["cluster"] == k for y in clean):
                clean.append({"group": g, "cluster": k, "may": list(dict.fromkeys(["sees", *m]))})
        out[sid] = clean
    on = {e: True for e in ENVS if approve.get(e)}
    if (any(was["approve"].get(e) and not on.get(e) for e in ENVS)) and c.s.scalars(select(KubeChange).where(KubeChange.st == "wait")).first() is not None:
        raise Stop(409, "A change waits for its approval: answer it before you turn an approval off.")
    if on and not any(p.id != c.me for p in c.s.scalars(select(Person).where(Person.role == "Admin"))) and not any("approve" in r["may"] for xs in out.values() for r in xs):
        raise Stop(409, "Nobody else could approve: give the right Approves to a group, or have another admin sign in once.")
    put_setting(c.s, KEY, {"rows": was["rows"] | out, "approve": on})
    c.audit("Kubernetes rights changed", "", json.dumps({"groups": sum(len(x) for x in out.values()), "approval": sorted(on)}))
