"""2.7a: the Kubernetes clusters, those of Nutanix Kubernetes Platform (NKP) first (Jerem, 23 December 2026, 07:58; samples 1 and 2 of demo-2.7).

**Reading only**, with the account of Security (k8s.YAML, 2.4c). Two sources for one cluster:

- **the cluster itself**, when Security reads it: its nodes, their use, its pods and its storage (k8sinv);
- **its management cluster**: the pools of nodes it was asked for, its machines and its upgrades. NKP is Cluster API with a topology. Since
  NKP 2.18 the object NKPCluster (clusters.nkp.nutanix.com) is the truth, its topology in spec.capiCluster.topology; before, the Cluster of
  Cluster API itself. The fields of a Nutanix node are those of https://github.com/nutanix-cloud-native/cluster-api-runtime-extensions-nutanix
  (clusterConfig, workerConfig: nutanix.machineDetails), those of a machine are Cluster API's own.

**The state of the nodes, each minute** (tick; told to Jerem at 11:23): the first piece of live monitoring. Two short answers from each cluster
(its nodes as a table, their use), five from a management cluster. Kept as the setting nkp_live:<source id>; nothing is asked when a page opens.
"""

import datetime as dt
import ipaddress
import logging
import re
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select, text

from . import access, apps, db, k8sinv, state, vmlists
from .core import Ctx, Stop, get_setting, put_setting
from .k8sinv import WARN, _meta, bytes_, cores, own
from .tables import Element, IpAddress, SecSource, Team, now

log = logging.getLogger("itfactory")
GROUPS = {"nkpclusters": "clusters.nkp.nutanix.com", "upgradeplans": "upgrade.nkp.nutanix.com"}  # their versions are asked: they change with NKP
CAPI = "cluster.x-k8s.io"
POOL = "topology.cluster.x-k8s.io/deployment-name"
MIN, MAX = "cluster.x-k8s.io/cluster-api-autoscaler-node-group-min-size", "cluster.x-k8s.io/cluster-api-autoscaler-node-group-max-size"
MANY = 300  # machines: above, the management cluster is asked every five minutes
OVER = {"succeeded", "success", "completed", "complete", "done"}
STOPPED = {"failed", "error", "blocked", "stalled"}
VERSION = re.compile(r"v?(\d+\.\d+(?:\.\d+)?)")


# ---------- what a management cluster says

def fetch(items, raw: dict) -> None:
    """What the reading of a cluster adds for these pages; ``items`` gives a list, or None when the cluster has not it or refuses it."""
    raw["pdbs"] = items("/apis/policy/v1/poddisruptionbudgets")
    if raw.get("capi"):
        raw["machines"] = next((x for x in (items(f"/apis/{CAPI}/{v}/machines") for v in ("v1beta1", "v1beta2")) if x is not None), None)
        for kind, group in GROUPS.items():
            raw[kind] = next((x for x in (items(f"/apis/{group}/{v}/{kind}") for v in ("v1alpha1", "v1beta1", "v1")) if x is not None), None)


def _v(xs, name: str) -> dict:
    """The value of a variable of a topology."""
    return next((x.get("value") for x in xs or [] if isinstance(x, dict) and x.get("name") == name and isinstance(x.get("value"), dict)), {}) or {}


def _in(x, *path):
    """A value deep in an object, or None: what a cluster gives has not always the same depth."""
    for p in path:
        x = x.get(p) if isinstance(x, dict) else None
    return x


def _called(x) -> str:
    """A resource of Prism Central as Cluster API names it: {type: name, name: …} or {type: uuid, uuid: …}."""
    return str((x or {}).get("name") or (x or {}).get("uuid") or "")[:120] if isinstance(x, dict) else ""


def _size(details: dict) -> dict:
    """The VM of a node: vCPU, memory, disk, its image, and where it is made."""
    if not isinstance(details, dict) or not details:
        return {}
    look = details.get("imageLookup") or {}
    return {"cpu": int(cores(details.get("vcpuSockets"))) * int(cores(details.get("vcpusPerSocket")) or 1), "mem": bytes_(details.get("memorySize")), "disk": bytes_(details.get("systemDiskSize")),
            "image": _called(details.get("image")) or str(look.get("baseOS") or "")[:120], "pe": _called(details.get("cluster")),
            "nets": [_called(n) for n in details.get("subnets") or []][:16], "project": _called(details.get("project")), "gpus": len(details.get("gpus") or [])}


def _num(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _pools(topo: dict) -> list[dict]:
    """The control plane and the pools of workers of a topology: how many nodes, their size, the autoscaler."""
    variables = topo.get("variables") or []
    cc, wc = _v(variables, "clusterConfig"), _v(variables, "workerConfig")
    cp = topo.get("controlPlane") or {}
    out = [{"name": "", "cp": True, "want": _num(cp.get("replicas")), "min": None, "max": None, "taints": [], "labels": {}, **_size(_in(cc, "controlPlane", "nutanix", "machineDetails"))}]
    for m in _in(topo, "workers", "machineDeployments") or []:
        w = _v(_in(m, "variables", "overrides"), "workerConfig")
        said, meta = _in(w, "nutanix", "machineDetails") or _in(wc, "nutanix", "machineDetails"), m.get("metadata") or {}
        lo, hi = _num((meta.get("annotations") or {}).get(MIN)), _num((meta.get("annotations") or {}).get(MAX))
        taints = [f"{t.get('key')}{'=' + str(t.get('value')) if t.get('value') else ''}" for t in (w.get("taints") or wc.get("taints") or m.get("taints") or []) if isinstance(t, dict)]
        out.append({"name": str(m.get("name") or "")[:80], "cp": False, "want": _num(m.get("replicas")), "min": lo, "max": hi, "taints": taints[:6],
                    "labels": {k: str(v)[:80] for k, v in list((meta.get("labels") or {}).items())[:12]}, **_size(said)})
    return out


def _nkp_of(*said) -> str:
    """The version of NKP: said by the cluster, else in the name of its class (nkp-nutanix-v2.18.0)."""
    for x in said:
        m = VERSION.search(str(x or ""))
        if m:
            return m.group(1)
    return ""


def _machine(x: dict) -> dict:
    """A machine: its node, its pool, its phase, and why it is not well."""
    m, spec, st = _meta(x), x.get("spec") or {}, x.get("status") or {}
    labels = m.get("labels") or {}
    conds = {c.get("type"): c for c in [*(st.get("conditions") or []), *(_in(st, "v1beta2", "conditions") or [])] if isinstance(c, dict)}
    healthy = conds.get("NodeHealthy") or conds.get("NodeReady") or conds.get("Ready") or {}
    phase = str(st.get("phase") or "")[:20]
    bad = phase == "Failed" or (phase == "Running" and healthy.get("status") not in (None, "True"))
    why = str(st.get("failureMessage") or (healthy.get("message") if healthy.get("status") != "True" else "") or "")[:300]
    return {"name": m.get("name", ""), "node": str(_in(st, "nodeRef", "name") or ""), "pool": str(labels.get(POOL) or ""),
            "cp": "cluster.x-k8s.io/control-plane" in labels, "phase": phase, "ver": str(spec.get("version") or "").lstrip("v"),
            "ip": next((str(a.get("address")) for a in st.get("addresses") or [] if a.get("type") == "InternalIP"), ""),
            "ok": phase == "Running" and not bad, "why": why, "since": str(healthy.get("lastTransitionTime") or "") if bad else "",
            "ns": m.get("namespace", ""), "of": str(spec.get("clusterName") or "")}


def _plan(x: dict) -> dict:
    """An upgrade that NKP ran or runs (UpgradePlan, since 2.19): where to, how far."""
    m, spec, st = _meta(x), x.get("spec") or {}, x.get("status") or {}
    steps = []
    for s in st.get("steps") or []:
        if isinstance(s, dict):
            steps.append({"name": str(s.get("name") or s.get("type") or s.get("phase") or "")[:80].replace("-", " "), "st": str(s.get("status") or s.get("state") or s.get("phase") or "")[:30],
                          "msg": str(s.get("message") or s.get("reason") or "")[:400]})
    ref = spec.get("nkpClusterRef")
    return {"name": m.get("name", ""), "ns": m.get("namespace", ""), "of": _called(ref) if isinstance(ref, dict) else str(ref or "")[:80], "to": str(spec.get("version") or "").lstrip("v")[:20],
            "k8s": str(spec.get("kubernetesVersion") or "").lstrip("v")[:20], "phase": str(st.get("phase") or "")[:40], "steps": steps[:20], "at": str(m.get("creationTimestamp") or "")}


def managed(raw: dict) -> dict | None:
    """The clusters of a management cluster, itself among them; None for one that manages nothing."""
    if not raw.get("capi"):
        return None
    truth = {(_meta(x).get("namespace"), _meta(x).get("name")): x for x in raw.get("nkpclusters") or []}
    of: dict[tuple, list[dict]] = {}
    for x in raw.get("machines") or []:
        m = _machine(x)
        of.setdefault((m.pop("ns"), m.pop("of")), []).append(m)
    out = []
    for x in raw["capi"][:500]:
        m, spec = _meta(x), x.get("spec") or {}
        k = (m.get("namespace"), m.get("name"))
        n = truth.get(k) or {}
        topo = _in(n, "spec", "capiCluster", "topology") or spec.get("topology") or {}
        cc = _v(topo.get("variables"), "clusterConfig")
        ranges = _in(cc, "addons", "serviceLoadBalancer", "configuration", "addressRanges") or []
        classes = _in(cc, "addons", "csi", "providers", "nutanix", "storageClassConfigs") or {}
        cls = str(topo.get("class") or _in(topo, "classRef", "name") or "")[:120]
        end = _in(cc, "nutanix", "controlPlaneEndpoint") or {}
        pc = str(_in(cc, "nutanix", "prismCentralEndpoint", "url") or "")
        out.append({"name": str(m.get("name") or "")[:80], "ns": str(m.get("namespace") or "")[:80], "phase": str((x.get("status") or {}).get("phase") or "")[:20],
                    "host": str((spec.get("controlPlaneEndpoint") or {}).get("host") or end.get("host") or "")[:200], "class": cls, "truth": "NKPCluster" if n else "Cluster",
                    "nkp": _nkp_of(*(_in(n, a, b) for a in ("status", "spec") for b in ("nkpVersion", "version")), cls if "nkp" in cls or "dkp" in cls else ""),
                    "k8s": str(topo.get("version") or "").lstrip("v"), "paused": bool(spec.get("paused")), "pools": _pools(topo) if topo else [],
                    "lb": [[str(r.get("start") or ""), str(r.get("end") or "")] for r in ranges if isinstance(r, dict)][:20], "cni": str(_in(cc, "addons", "cni", "provider") or ""),
                    "ctr": sorted({str(_in(v, "parameters", "storageContainer") or "") for v in classes.values() if isinstance(v, dict)} - {""}) if isinstance(classes, dict) else [],
                    "mirror": str(_in(cc, "globalImageRegistryMirror", "url") or "")[:300],  # 2.7b: where its nodes take their images
                    "pc": pc.split("://", 1)[-1].split("/", 1)[0].rsplit(":", 1)[0], "machines": of.get(k, [])})
    return {"clusters": out, "plans": [_plan(x) for x in raw.get("upgradeplans") or []][:200], "may": raw.get("machines") is not None}


def held(raw: dict) -> list[dict]:
    """What would stop a node from being emptied: the pods that may not be stopped (a PodDisruptionBudget with nothing to spare)."""
    out = []
    for x in raw.get("pdbs") or []:
        st = x.get("status") or {}
        if st.get("disruptionsAllowed") == 0 and (st.get("expectedPods") or 0) > 0:
            out.append({"ns": _meta(x).get("namespace", ""), "name": _meta(x).get("name", ""), "pods": st.get("expectedPods")})
    return out[:100]


# ---------- the state of the nodes, each minute

def live_key(sid: str) -> str:
    """The setting that keeps the last minute of a cluster."""
    return f"nkp_live:{sid}"


def _table(data: dict) -> list[dict]:
    """The nodes from the table that ``kubectl get nodes`` shows; or from the plain list, when a server gives that."""
    if data.get("kind") != "Table":
        inv = k8sinv.inventory({"nodes": data.get("items") or []})
        return [{"name": n["name"], "ready": n["ready"], "cordoned": n["cordoned"], "role": n["role"], "ver": n["kubelet"], "ip": n["ip"]} for n in inv["nodes"]]
    cols = {str(c.get("name")): i for i, c in enumerate(data.get("columnDefinitions") or [])}
    out = []
    for r in data.get("rows") or []:
        cells = r.get("cells") or []
        at = lambda name: str(cells[cols[name]]) if name in cols and cols[name] < len(cells) else ""  # noqa: B023, E731
        said, roles = at("Status").split(","), at("Roles")
        out.append({"name": at("Name"), "ready": said[0] == "Ready", "cordoned": "SchedulingDisabled" in said, "role": "control plane" if "control-plane" in roles or "master" in roles else "worker",
                    "ver": at("Version").lstrip("v"), "ip": at("Internal-IP") if at("Internal-IP") != "<none>" else ""})
    return out


def look(api, was: dict, boss: bool, t: dt.datetime) -> dict:
    """One minute of one cluster: its nodes, their use and, from a management cluster, what it manages. ``was``: the minute before."""
    from . import k8s
    got = k8s.table(api, "/api/v1/nodes?includeObject=None&limit=2000")
    if got is None:
        raise k8s.Refused("The account may not list the nodes: apply the YAML of Security again.")
    use = {_meta(x).get("name", ""): [round(cores((x.get("usage") or {}).get("cpu")), 3), bytes_((x.get("usage") or {}).get("memory"))] for x in k8s.optional(api, k8s.INVENTORY["node_metrics"]) or []}
    before = {n["name"]: n for n in was.get("nodes") or []}
    nodes = []
    for n in _table(got):
        n["use"] = use.get(n["name"])
        if not n["ready"]:
            old = before.get(n["name"]) or {}
            if old and not old["ready"] and old.get("why"):
                n |= {"since": old["since"], "why": old["why"]}
            else:  # the first minute: the node says why and since when
                st, one = api.call("GET", f"/api/v1/nodes/{n['name']}")
                c = next((c for c in (one.get("status") or {}).get("conditions") or [] if c.get("type") == "Ready"), {}) if st == 200 else {}
                n |= {"since": str(c.get("lastTransitionTime") or t.isoformat(timespec="seconds")), "why": str(c.get("message") or c.get("reason") or "It does not answer")[:300]}
        nodes.append(n)
    out = {"at": t.isoformat(timespec="seconds"), "nodes": nodes, "err": ""}
    if boss:
        man, late = was.get("man"), was.get("manAt") or ""
        many = sum(len(x["machines"]) for x in (man or {}).get("clusters") or []) > MANY
        if not many or not late or dt.datetime.fromisoformat(late) < t - dt.timedelta(minutes=5):
            raw = {"capi": next((x for x in (k8s.optional(api, p) for p in k8s.CAPI) if x is not None), None)}
            fetch(lambda p: None if "poddisruption" in p else k8s.optional(api, p), raw)
            man, late = managed(raw), out["at"]
        out |= {"man": man, "manAt": late}
    return out


def _one(sid: str, t: dt.datetime, force: bool = False) -> bool:
    """One cluster, now: claimed first, so that a second server of IT Factory does not ask it too."""
    from . import k8s
    with db.session() as s:
        s.execute(text("SELECT pg_advisory_xact_lock(7061206, hashtext(:k))"), {"k": sid})
        src, was = s.get(SecSource, sid), get_setting(s, live_key(sid), {}) or {}
        if src is None or (not force and was.get("claim") and dt.datetime.fromisoformat(was["claim"]) > t - dt.timedelta(seconds=50)):
            return False
        was = {**was, "claim": t.isoformat()}
        put_setting(s, live_key(sid), was)
        meta = dict(src.meta or {})
        boss = bool((get_setting(s, k8sinv.key(sid), {}) or {}).get("nkp"))
        try:
            api, why = k8s.Api(meta["url"], k8s.cas_of(s, meta), k8s.token_of(s, meta)), ""
        except k8s.Refused as e:
            api, why = None, str(e)
        s.commit()
    try:
        got = look(api, was, boss, t) if api is not None else {}
    except k8s.Refused as e:
        why = str(e)
    if why:  # what it said last stays, with when it stopped answering
        got = {k: was[k] for k in ("at", "nodes", "man", "manAt") if k in was} | {"err": why[:300], "errAt": was.get("errAt") if was.get("err") else t.isoformat(timespec="seconds")}
    with db.session() as s:
        if s.get(SecSource, sid) is not None:
            put_setting(s, live_key(sid), {**got, "claim": was["claim"]})
            s.commit()
    return not why


def read_live(t: dt.datetime | None = None) -> int:
    """Each cluster of Security once, side by side."""
    from . import red
    with db.session() as s:
        if red.closed_all(s):
            return 0
        ids = list(s.scalars(select(SecSource.id).where(SecSource.kind == "k8s")))
    if not ids:
        return 0
    t = t or now()
    with ThreadPoolExecutor(max_workers=6) as pool:
        return sum(pool.map(lambda i: _safe(i, t), ids))


def _safe(sid: str, t: dt.datetime) -> bool:
    try:
        return _one(sid, t)
    except Exception:  # noqa: BLE001  one cluster never stops the others; the next minute tries again
        log.exception("The state of a Kubernetes cluster")
        return False


_busy = threading.Lock()


def _quiet() -> None:
    try:
        read_live()
    except Exception:  # noqa: BLE001, S110  a database that is moving, or down: the next minute tries again
        pass
    finally:
        _busy.release()


def tick() -> None:
    """Each minute, in a thread of its own: a cluster that does not answer holds nothing else."""
    if _busy.acquire(blocking=False):
        threading.Thread(target=_quiet, name="kubernetes-state", daemon=True).start()


# ---------- the pages

def _many(n: int, what: str) -> str:
    return f"{n} {what}{'' if n == 1 else 's'}"


def _num_v(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def older(a: str, b: str) -> bool:
    """Version a comes before version b."""
    return bool(a and b) and _num_v(a) < _num_v(b)


def _pct(a, b) -> int | None:
    return round(100 * a / b) if a is not None and b else None


class One:
    """One cluster, as the last readings and the last minute have it."""

    def __init__(self, lab: "Lab", e: Element | None, sid: str, boss: tuple | None):
        self.lab, self.e, self.sid = lab, e, sid
        self.inv, self.live = lab.inv.get(sid, {}), lab.live.get(sid, {})
        self.boss, self.man = boss or ("", {})  # the source of its management cluster, and what that one says of it
        self.name = e.name if e is not None else self.man.get("name", "")
        self.ref = e.id if e is not None else f"m:{self.boss}:{self.man.get('ns', '')}/{self.man.get('name', '')}"
        self.nodes = self._nodes()

    @property
    def own(self) -> dict | None:
        """What it manages, when it is a management cluster."""
        return self.lab.man(self.sid)

    def _nodes(self) -> list[dict]:
        """Its nodes: those it says itself, with the last minute on them; without its own reading, its machines."""
        by = {m["node"]: m for m in self.man.get("machines") or [] if m["node"]}
        last = {n["name"]: n for n in self.live.get("nodes") or []}
        kept = {n["name"]: n for n in self.inv.get("nodes") or []}
        out = []
        for name in (last or kept):
            n, x, m = kept.get(name) or {}, last.get(name) or {}, by.get(name) or {}
            use = x.get("use") if x else [n["cpu"][0], n["mem"][0]] if n else None
            total = [n["cpu"][1], n["mem"][1]] if n else [None, None]
            out.append({"name": name, "ip": x.get("ip") or n.get("ip") or m.get("ip") or "", "cp": (x.get("role") or n.get("role")) == "control plane", "pool": m.get("pool", ""),
                        "ready": x["ready"] if x else bool(n.get("ready")), "cordoned": x["cordoned"] if x else bool(n.get("cordoned")), "pressure": n.get("pressure") or [],
                        "ver": x.get("ver") or n.get("kubelet") or "", "why": x.get("why", ""), "since": x.get("since", ""), "phase": m.get("phase", ""), "os": n.get("os", ""),
                        "cpu": _pct(use[0], total[0]) if use else None, "mem": _pct(use[1], total[1]) if use else None, "size": [total[0], total[1]], "pods": n.get("pods") or None})
        seen = {n["name"] for n in out}
        for m in self.man.get("machines") or []:  # those that did not join yet, and all of them when the cluster itself is not read
            if not m["node"] or m["node"] not in seen:
                if self.sid and m["node"]:
                    continue  # it left: its machine goes too, in a moment
                out.append({"name": m["node"] or m["name"], "ip": m["ip"], "cp": m["cp"], "pool": m["pool"], "ready": m["ok"], "cordoned": False, "pressure": [], "ver": m["ver"], "why": m["why"],
                            "since": m["since"], "phase": m["phase"], "os": "", "cpu": None, "mem": None, "size": [None, None], "pods": None,
                            "joining": m["phase"] in ("Pending", "Provisioning", "Provisioned")})
        return sorted(out, key=lambda n: (not n["cp"], n["pool"], n["name"]))

    @property
    def nkp(self) -> str:
        """Its version of NKP."""
        if self.man.get("nkp"):
            return self.man["nkp"]
        for p in self.inv.get("pods") or []:  # the management cluster runs Kommander, with the version in the name of its image
            m = re.search(r"/kommander2?-[a-z-]+:v(\d+\.\d+\.\d+)", p.get("image", "")) if p.get("ns") == "kommander" else None
            if m:
                return m.group(1)
        return ""

    @property
    def k8s(self) -> str:
        """Its version of Kubernetes: what most of its nodes run."""
        c = Counter(n["ver"] for n in self.nodes if n["ver"])
        return c.most_common(1)[0][0] if c else self.man.get("k8s") or self.inv.get("version", "")

    def plan(self) -> dict | None:
        """Its last upgrade."""
        ps = [p for p in (self.lab.man(self.boss) or {}).get("plans") or [] if p["of"] == self.man.get("name") and p["ns"] in ("", self.man.get("ns"))]
        return max(ps, key=lambda p: p["at"]) if ps else None

    def newer(self) -> str:
        """The version of its management cluster, when it is ahead: NKP upgrades that one first, then the others."""
        b = self.lab.boss_of(self)
        return b.nkp if b is not None and b is not self and older(self.nkp, b.nkp) else ""

    def pools(self) -> list[dict]:
        """Its pools, with what runs now in each."""
        said = [dict(p) for p in self.man.get("pools") or []]
        if not said:  # no topology: the nodes say it
            said = [{"name": "", "cp": True, "want": None, "min": None, "max": None, "taints": [], "labels": {}}] + (
                [{"name": "", "cp": False, "want": None, "min": None, "max": None, "taints": [], "labels": {}}] if any(not n["cp"] for n in self.nodes) else [])
        for p in said:
            ns = [n for n in self.nodes if n["cp"] == p["cp"] and (p["cp"] or n["pool"] == p["name"] or len(said) == 2)]
            up = [n for n in ns if n["cpu"] is not None]
            p |= {"n": len(ns), "ready": sum(n["ready"] for n in ns), "use": [round(sum(n["cpu"] for n in up) / len(up)), round(sum(n["mem"] or 0 for n in up) / len(up))] if up else None}
            if not p.get("cpu") and ns and ns[0]["size"][0]:
                p |= {"cpu": round(ns[0]["size"][0]), "mem": ns[0]["size"][1], "disk": 0}
        return said

    def look_at(self) -> list[dict]:
        """What needs someone, the worst first: [{lv, t, more, since}]."""
        out: list[dict] = []

        def say(lv: str, t: str, more: str = "", since: str = "") -> None:
            out.append({"lv": lv, "t": t, "more": more, "since": since})

        def names(ns: list[dict], why) -> str:
            return "; ".join(f"{n['name']}: {why(n)}" for n in ns[:5]) + (f"; and {len(ns) - 5} more" if len(ns) > 5 else "")

        if self.live.get("err"):
            say("bad", "It does not answer", self.live["err"], self.live.get("errAt", ""))
        dead = [n for n in self.nodes if not n["ready"] and not n.get("joining")]
        if dead:
            say("bad", f"{_many(len(dead), 'node')} not ready", names(dead, lambda n: n["why"] or "no reason given"), min((n["since"] for n in dead if n["since"]), default=""))
        p = self.plan()
        if p and p["phase"].lower() in STOPPED:
            say("bad", f"The upgrade to {p['to'] or p['k8s']} stopped", next((x["msg"] for x in reversed(p["steps"]) if x["msg"]), ""))
        elif p and p["phase"].lower() not in OVER:
            step = next((x for x in reversed(p["steps"]) if x["name"]), {})
            say("info", f"Upgrading to {p['to'] or p['k8s']}", ": ".join(x for x in (step.get("name") or p["phase"], step.get("msg", "")) if x), p["at"])
        new = [n for n in self.nodes if n.get("joining")]
        if new:
            say("info", f"{_many(len(new), 'node')} on the way", names(new, lambda n: n["phase"]))
        full = [n for n in self.nodes if n["ready"] and (n["pressure"] or (n["cpu"] or 0) >= WARN or (n["mem"] or 0) >= WARN)]
        if full:
            say("warn", f"{_many(len(full), 'node')} nearly full", names(full, lambda n: ", ".join(f"{x} pressure" for x in n["pressure"]) or f"CPU {n['cpu']} %, memory {n['mem']} %"))
        off = [n for n in self.nodes if n["cordoned"]]
        if off:
            say("warn", f"{_many(len(off), 'node')} closed to new pods", ", ".join(n["name"] for n in off[:5]) + ". With kubectl cordon, or by an upgrade")
        wait = self.inv.get("pending") or []
        if wait:
            say("warn", f"{_many(len(wait), 'disk')} still waiting", ", ".join(f"{x['name']} of {x['ns']}" for x in wait[:5]) + ": asked for, and not made yet")
        if self.newer():
            say("info", f"{self.newer()} is available", f"{self.lab.boss_of(self).name} runs it already. NKP upgrades one cluster at a time.")
        return out

    def row(self) -> dict:
        """Its line in the list."""
        e, todo, b = self.e, self.look_at(), self.lab.boss_of(self)
        typed = next((str(x.get("version") or "") for x in (e.meta or {}).get("vers") or [] if x.get("product") == "Kubernetes"), "") if e is not None else ""
        said = {"env": e.env or "", "team": self.lab.teams.get(e.team, ""), "desc": e.descr or ""} if e is not None else {"env": "", "team": "", "desc": ""}
        others = [x for x in (self.own or {}).get("clusters") or [] if x["host"] != self.host]
        return said | {
            "id": self.ref, "name": self.name, "comp": e is not None, "nkp": self.nkp, "k8s": self.k8s or typed, "is": "nkp" if self.nkp or (e is not None and (e.meta or {}).get("nkp")) else "",
            "boss": bool(self.own), "manages": len(others), "by": b.name if b is not None and b is not self else "",
            "nodes": [len(self.nodes), sum(n["ready"] for n in self.nodes), sum(n["cp"] for n in self.nodes)], "newer": self.newer(),
            "on": self.lab.on(self.nodes) or sorted({x["pe"] for x in self.man.get("pools") or [] if x.get("pe")}),
            "st": [todo[0]["lv"], todo[0]["t"]] if todo else ["ok", "All good"] if self.inv or self.man else ["off", "Not read"], "since": todo[0]["since"] if todo else "", "n": len(todo),
            "at": self.at, "names": " ".join([*(n["name"] for n in self.nodes), *(n["ip"] for n in self.nodes), self.host]),
        }

    @property
    def at(self) -> str:
        """When its nodes were read last: by itself, else by its management cluster."""
        return self.live.get("at") or self.inv.get("at", "") or (self.lab.live.get(self.boss) or {}).get("manAt", "") or (self.lab.inv.get(self.boss) or {}).get("at", "")

    @property
    def host(self) -> str:
        """The host of its API server."""
        return self.man.get("host") or (apps.host_of((self.lab.sources[self.sid].meta or {}).get("url", "")) if self.sid else "")

    def lb(self) -> dict | None:
        """The addresses it gives to its services, and those taken."""
        ranges = [r for r in self.man.get("lb") or [] if r[0]]
        used = {a for s in self.inv.get("services") or [] for a in s.get("lb") or []}
        if not ranges:
            return {"ranges": [], "used": len(used), "total": 0} if used else None
        total, inside = 0, 0
        for a, b in ranges:
            try:
                lo, hi = int(ipaddress.ip_address(a)), int(ipaddress.ip_address(b or a))
            except ValueError:
                continue
            total += max(0, hi - lo + 1)
            inside += sum(1 for u in used if u.replace(".", "").isdigit() and lo <= int(ipaddress.ip_address(u)) <= hi)
        return {"ranges": ranges, "used": inside if self.inv else None, "total": total}

    def nodes_said(self) -> list[dict]:
        """Its nodes, each with the VM behind it."""
        out = []
        for n in self.nodes:
            e, v = self.lab.vm(n["ip"])
            out.append({k: n[k] for k in ("name", "ip", "cp", "pool", "ready", "cordoned", "pressure", "ver", "why", "since", "phase", "os", "cpu", "mem", "pods")} |
                       {"joining": bool(n.get("joining")), "on": e.name if v else "", "vm": "", "vmRef": ""} |
                       ({"vm": v["n"], "vmRef": f"v:{e.id}:{v.get('id') or v['n']}"} if v and self.lab.full else {}))
        return out

    def facts(self) -> dict:
        """What it is made of: its image, its network, its disks, its project in Prism Central."""
        inv, man = self.inv, self.man
        pools, cni, classes = man.get("pools") or [], inv.get("cni") or {}, inv.get("classes") or []
        projects = Counter(str(v.get("pj") or "") for _e, v in (self.lab.vm(n["ip"]) for n in self.nodes) if v)
        return {
            "host": self.host, "hostIn": self.lab.booked(self.host), "ws": man.get("ns", ""), "pc": man.get("pc", ""), "lb": self.lb(),
            "image": next((x["image"] for x in pools if x.get("image")), "") or next((n["os"] for n in self.nodes if n["os"]), ""),
            "cni": " ".join(x for x in (cni.get("name") or man.get("cni", ""), cni.get("version", "")) if x),
            "projects": [[k, n] for k, n in projects.most_common()], "project": next((x["project"] for x in pools if x.get("project")), ""),
            "ctr": man.get("ctr") or sorted({c["ctr"] for c in classes if c.get("ctr")}), "disks": sum(c.get("bytes") or 0 for c in classes if "nutanix" in c.get("driver", "").lower()),
        }

    def whole(self) -> dict:
        """Its page."""
        from . import nkpmake
        spaces, b = self.lab.spaces(self), self.lab.boss_of(self)
        return self.row() | self.facts() | {
            "todo": self.look_at(), "pools": self.pools(), "list": self.nodes_said(), "spaces": spaces, "plan": self.plan(), "held": self.inv.get("held") or [],
            "read": {"own": bool(self.sid), "man": bool(self.man)}, "source": self.sid if self.lab.full or spaces else "", "err": self.live.get("err", ""),
            "can": nkpmake.rights(self.lab.c, self), "bossName": b.name if b is not None else "", "bossRef": b.ref if b is not None and b is not self and b in self.lab.seen() else "",
        }


class Lab:
    """Every cluster this person may see, for one request."""

    def __init__(self, c: Ctx):
        self.c, s = c, c.s
        self.full = c.is_admin or c.is_security
        self.sources = {x.id: x for x in s.scalars(select(SecSource).where(SecSource.kind == "k8s"))}
        self.inv = {i: get_setting(s, k8sinv.key(i), {}) or {} for i in self.sources}
        self.live = {i: get_setting(s, live_key(i), {}) or {} for i in self.sources}
        self.teams = {t.id: t.name for t in s.scalars(select(Team))}
        self.mine = access.my_team_ids(c)
        self.unseen = state.hidden(c)
        from . import nkpmake
        self.given = nkpmake.seen(c)  # 2.7b, RBAC settings: the clusters a group sees, beside those of its teams
        self.els = {e.id: e for e in s.scalars(select(Element))}
        self._at: dict[str, tuple] | None = None
        k8s = [e for e in self.els.values() if e.kind == "Kubernetes"]
        told = [(i, x) for i in sorted(self.sources) for x in (self.man(i) or {}).get("clusters") or []]
        self.every: list[One] = []
        used: set[int] = set()
        for e in sorted(k8s, key=lambda e: e.name.lower()):
            sid = apps.k8s_source(e)
            sid = sid if sid in self.sources else ""
            names = {str(a).lower() for a in (*(e.ips or []), *(e.fqdns or []))} | ({apps.host_of((self.sources[sid].meta or {}).get("url", ""))} if sid else set()) - {""}
            hit = next((k for k, (_i, x) in enumerate(told) if k not in used and x["host"] and x["host"].lower() in names), None)
            if hit is None:
                hit = next((k for k, (_i, x) in enumerate(told) if k not in used and x["name"].lower() == e.name.lower() and not (x["host"] and names)), None)
            if hit is not None:
                used.add(hit)
            self.every.append(One(self, e, sid, told[hit] if hit is not None else None))
        if self.full or self.given:  # those that a management cluster has and Components has not: for who may add them
            self.every += [x for x in (One(self, None, "", told[k]) for k in range(len(told)) if k not in used) if self.full or self.shown(x)]

    def man(self, sid: str) -> dict | None:
        """What a management cluster says of its clusters: the last minute, else the last reading."""
        return (self.live.get(sid) or {}).get("man") or (self.inv.get(sid) or {}).get("nkp")

    def boss_of(self, x: One) -> One | None:
        """Its management cluster, itself when it manages itself."""
        return next((o for o in self.every if o.sid and o.sid == x.boss), None) if x.boss else None

    def shown(self, x: One) -> bool:
        """Whether RBAC settings show it to a group of this person."""
        names = self.given.get(x.boss) or self.given.get(x.sid) or set()
        return "" in names or x.man.get("name", x.name) in names

    def seen(self) -> list[One]:
        """Those this person may see."""
        return [x for x in self.every if x.e is None or x.e.id not in self.unseen or self.shown(x)]

    def vm(self, ip: str) -> tuple:
        """The VM with this address and the cluster it runs on, when this person sees that cluster: (component, VM), or (None, None)."""
        if self._at is None:
            self._at = {}
            for cid, kept in vmlists.every(self.c.s).items():
                e = self.els.get(cid)
                if e is not None:
                    for v in kept.vms:
                        for a in v.get("ips") or []:
                            self._at.setdefault(str(a), (e, v))
        e, v = self._at.get(ip, (None, None)) if ip else (None, None)
        return (e, v) if e is not None and e.id not in self.unseen else (None, None)

    def on(self, nodes: list[dict]) -> list[str]:
        """The clusters of Nutanix these nodes run on."""
        return sorted({e.name for e, _v in (self.vm(n["ip"]) for n in nodes) if e is not None})

    def booked(self, ip: str) -> str:
        """What Network says of an address."""
        if not ip.replace(".", "").isdigit():
            return ""
        x = self.c.s.scalars(select(IpAddress).where(IpAddress.ip == ip).limit(1)).first()
        return (x.fn or x.fqdn or x.host or "")[:120] if x is not None else ""

    def spaces(self, x: One) -> list[dict]:
        """Its namespaces: all of them for admins and the Security right, those of their teams for the others."""
        if not x.sid:
            return []
        owner = k8sinv.ns_teams(self.c.s, x.sid, x.inv, self.teams)
        pods = Counter(p["ns"] for p in x.inv.get("pods") or [])
        sick = Counter(p["ns"] for p in x.inv.get("pods") or [] if p["phase"] not in ("Running", "Succeeded"))
        return [{"name": n["name"], "team": self.teams.get(owner.get(n["name"], ""), ""), "own": own(n["name"]), "pods": pods[n["name"]], "sick": sick[n["name"]]}
                for n in sorted(x.inv.get("namespaces") or [], key=lambda n: (own(n["name"]), n["name"])) if self.full or owner.get(n["name"], "") in self.mine]


def listed(c: Ctx) -> dict:
    """The list, and what it adds up to."""
    lab = Lab(c)
    rows = [x.row() for x in lab.seen()]
    rows.sort(key=lambda r: (not r["boss"], not r["is"], r["name"].lower()))
    short = [lab.sources[i].name for i in lab.sources if lab.full and (lab.man(i) or {}).get("may") is False]
    from . import k8s, nkpmake
    new = [i for i in lab.sources if (lab.man(i) or {}).get("clusters") and "new" in nkpmake.may(c, i)]
    return {"rows": rows, "new": bool(new) or c.is_admin, "changes": nkpmake.listed(c)[:10],  # 2.7b
            "full": lab.full, "admin": c.is_admin, "again": short, "yaml": k8s.YAML if short else "", "sources": len(lab.sources) if lab.full else 0}


def one(c: Ctx, ref: str) -> dict:
    """One cluster; what the person may not see does not exist."""
    x = next((x for x in Lab(c).seen() if x.ref == ref), None)
    if x is None:
        raise Stop(404, "This cluster is not in your list.")
    return x.whole()


def add(c: Ctx, ref: str) -> str:
    """A cluster that its management cluster has, added to Components: its name, its address, and who manages it."""
    x = next((x for x in Lab(c).every if x.ref == ref and x.e is None), None)
    if x is None:
        raise Stop(404, "This cluster is in Components already, or its management cluster does not have it any more.")
    if c.s.scalars(select(Element).where(Element.name == x.name)).first() is not None:
        raise Stop(409, f"Components has another {x.name} already: give that one the kind Kubernetes, or another name.")
    b = x.lab.boss_of(x)
    numeric = x.host.replace(".", "").isdigit()
    e = Element(name=x.name, kind="Kubernetes", descr="A cluster of NKP", ips=[x.host] if x.host and numeric else [], fqdns=[x.host] if x.host and not numeric else [],
                meta={"nkp": True} | ({"mgmt": b.e.id} if b is not None and b.e is not None else {}))
    c.s.add(e)
    c.s.flush()
    c.audit("Component added", f"{x.name} Kubernetes, managed by {b.name if b is not None else 'NKP'}")
    return e.id


def read_now(c: Ctx, ref: str) -> list[str]:
    """Read now: the whole reading of a cluster and of its management cluster, or of every cluster. Gives what did not answer."""
    from . import k8s
    lab = Lab(c)
    if ref:
        x = next((x for x in lab.seen() if x.ref == ref), None)
        if x is None:
            raise Stop(404, "This cluster is not in your list.")
        ids = [i for i in dict.fromkeys([x.boss, x.sid]) if i]
    else:
        ids = sorted(lab.sources, key=lambda i: lab.sources[i].name.lower())
    if not ids:
        raise Stop(409, "No cluster to read: add one in Security, Sources.")
    bad = []
    c.audit("Kubernetes read now", ", ".join(lab.sources[i].name for i in ids)[:400])
    for i in ids:
        try:
            k8s.read(c.s, lab.sources[i])
        except k8s.Refused as e:
            bad.append(f"{lab.sources[i].name}: {e}")
        c.s.commit()
    for i in ids:
        _one(i, now(), force=True)
    return bad
