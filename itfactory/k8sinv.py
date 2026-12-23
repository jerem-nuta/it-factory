"""2.4d: Kubernetes inside the Dependency map (Jerem, 17 December 19:05 and 19:25; screens 17 to 19 of the 2.4 sample, "perfect" at 19:45).

"As an administrator, I would like to see the cluster, the nodes, where they are plugged and their usage (cpu/memory/csi/cni) but as a
dev I want to see namespaces, communication between them, communications between pods."

- **Nodes** (admins and the Security right): each node, the VM and the AHV host behind it (by its address, from Prism Central), the
  switch ports that host is plugged into, CPU and memory used (metrics-server) and asked for (the pods' requests), storage (CSI drivers,
  storage classes, volumes, claims waiting) and network (the CNI, the pod ranges, the LoadBalancer addresses and their subnets).
- **Namespaces**: the lines their NetworkPolicies allow between them and with the outside; then one namespace with its workloads,
  pods and Services, and the lines between pods.
- **Who sees what** (agreed 19:47): admins and the Security right see every node and namespace; a team sees the namespaces it owns,
  set by an admin (the setting k8s_teams:<source id>) or read from the label team= of the namespace; the namespaces of other teams
  are locked boxes that say only their team; the cluster's own (kube-system and the like) are named for everyone.
- **Read with the reading of 2.4c** (k8s.py), kept as the setting k8s:<source id>: nothing is asked of the cluster when a page opens.
  Seen traffic between pods waits for Hubble.
"""

import ipaddress
import re
from collections import Counter

from sqlalchemy import select

from .core import Ctx, Stop, get_setting, put_setting
from .prism import UUID
from .tables import SecSource, Team, now

SYSTEM = {"kube-system", "kube-public", "kube-node-lease"}
# 2.5e: the namespaces a platform brings with it: they run the cluster, not an application of people. Nutanix Kubernetes Platform has those of
# Kommander, of Cluster API and of its add-ons; Rancher, OpenShift and Calico have theirs
PLATFORM = ("kube-", "kommander", "openshift-", "cattle-", "calico-", "fleet-", "tigera-", "ntnx-", "capi-", "capx-", "caren-")
PLATFORMS = {"cert-manager", "default", "local-path-storage", "metallb", "velero", "gatekeeper", "node-feature-discovery", "git-operator"}
FLEET = "kommander-flux"  # on the management cluster of NKP and on each cluster it manages: https://docs.d2iq.com/dkp/2.8/application-discovery-commands
MOST_PODS = 20000
CNIS = [("cilium", "Cilium"), ("calico-node", "Calico"), ("kube-flannel", "Flannel"), ("antrea-agent", "Antrea"), ("kube-router", "kube-router"),
        ("weave-net", "Weave Net"), ("kube-ovn", "Kube-OVN"), ("ovnkube", "OVN-Kubernetes")]
WARN = 85  # a node at or above 85 % of its CPU or memory needs someone


def own(name: str) -> bool:
    """2.5e: a namespace of the cluster itself, or of its platform."""
    return name in SYSTEM or name in PLATFORMS or name.endswith("-system") or name.startswith(PLATFORM)


def key(sid: str) -> str:
    """The setting that keeps a cluster's inventory."""
    return f"k8s:{sid}"


def teams_key(sid: str) -> str:
    """The setting that keeps the teams an admin gave the namespaces of a cluster."""
    return f"k8s_teams:{sid}"


# ---------- quantities, as Kubernetes writes them

def cores(q) -> float:
    """CPU: 2, 0.5, 250m, 1500u, 152343875n: in cores."""
    t = str(q or "").strip()
    try:
        for suf, f in (("n", 1e-9), ("u", 1e-6), ("m", 1e-3)):
            if t.endswith(suf):
                return float(t[:-1]) * f
        return float(t) if t else 0.0
    except ValueError:
        return 0.0


UNITS = {"Ki": 1024, "Mi": 1024 ** 2, "Gi": 1024 ** 3, "Ti": 1024 ** 4, "Pi": 1024 ** 5, "Ei": 1024 ** 6,
         "k": 1000, "K": 1000, "M": 1000 ** 2, "G": 1000 ** 3, "T": 1000 ** 4, "P": 1000 ** 5, "E": 1000 ** 6, "m": 0.001}


def bytes_(q) -> int:
    """Memory or storage: 16Gi, 2048Ki, 512M, 1e9: in bytes."""
    m = re.fullmatch(r"\s*([0-9.]+(?:e[0-9]+)?)\s*([A-Za-z]{0,2})\s*", str(q or ""))
    if not m:
        return 0
    try:
        return int(float(m.group(1)) * UNITS.get(m.group(2), 1))
    except ValueError:
        return 0


def _meta(x: dict) -> dict:
    return x.get("metadata") or {}


# ---------- what a reading keeps

def _capi(rows) -> list[dict] | None:
    """2.5e: the clusters this one manages (Cluster API), itself among them; None when it is no management cluster, or may not be asked."""
    if rows is None:
        return None
    return [{"name": _meta(x).get("name", "")[:80], "ns": _meta(x).get("namespace", "")[:80], "phase": str((x.get("status") or {}).get("phase") or "")[:20],
             "host": str(((x.get("spec") or {}).get("controlPlaneEndpoint") or {}).get("host") or "")[:200]} for x in rows][:500]


def _workload(p: dict, deploys: set) -> tuple[str, str]:
    """The workload a pod belongs to, as the reading of 2.4c names it: (kind, name)."""
    m = _meta(p)
    ns, name = m.get("namespace", ""), m.get("name", "")
    for o in m.get("ownerReferences") or []:
        k, n = o.get("kind"), o.get("name", "")
        if k == "ReplicaSet":
            cand = [d for (dns, d) in deploys if dns == ns and n.startswith(d + "-")]
            return ("deploy", max(cand, key=len)) if cand else ("pod", n)
        if k in ("StatefulSet", "DaemonSet", "Job"):
            return {"StatefulSet": "sts", "DaemonSet": "ds", "Job": "job"}[k], n
    return "pod", name


def _requests(spec: dict) -> tuple[float, int]:
    cpu, mem = 0.0, 0
    for c in spec.get("containers") or []:
        r = (c.get("resources") or {}).get("requests") or {}
        cpu += cores(r.get("cpu"))
        mem += bytes_(r.get("memory"))
    return cpu, mem


def _cni(raw: dict) -> dict:
    """The CNI, from its DaemonSet and the image it runs."""
    for d in raw.get("daemonsets") or []:
        name = _meta(d).get("name", "")
        for prefix, label in CNIS:
            if name.startswith(prefix):
                tpl = ((d.get("spec") or {}).get("template") or {}).get("spec") or {}
                imgs = [c.get("image", "") for c in tpl.get("containers") or []]
                refs = [i.split("@", 1)[0] for i in imgs]  # without its digest: quay.io/cilium/cilium:v1.16.3@sha256:…
                tag = next((r.rsplit(":", 1)[1].lstrip("v") for r in refs if ":" in r.rsplit("/", 1)[-1]), "")
                return {"name": label, "version": tag[:40], "ds": name}
    return {"name": "", "version": "", "ds": ""}


def inventory(raw: dict) -> dict:
    """The nodes, pods, storage and network of one reading: what the Dependency map shows inside a cluster."""
    from . import nkp  # 2.7a: what a management cluster says of those it manages
    deploys = {(_meta(d).get("namespace"), _meta(d).get("name")) for d in raw.get("deployments") or []}
    pod_use = {}
    for x in raw.get("pod_metrics") or []:
        m = _meta(x)
        cs = x.get("containers") or []
        pod_use[(m.get("namespace", ""), m.get("name", ""))] = (sum(cores((c.get("usage") or {}).get("cpu")) for c in cs),
                                                                 sum(bytes_((c.get("usage") or {}).get("memory")) for c in cs))
    pods, per_node = [], {}
    for p in raw.get("pods") or []:
        m, spec, st = _meta(p), p.get("spec") or {}, p.get("status") or {}
        if st.get("phase") in ("Succeeded", "Failed"):
            continue
        kind, wl = _workload(p, deploys)
        rc, rm = _requests(spec)
        uc, um = pod_use.get((m.get("namespace", ""), m.get("name", "")), (None, None))
        node = spec.get("nodeName", "")
        n = per_node.setdefault(node, {"pods": 0, "cpu": 0.0, "mem": 0})
        n["pods"] += 1
        n["cpu"] += rc
        n["mem"] += rm
        if len(pods) < MOST_PODS:
            pods.append({"ns": m.get("namespace", ""), "name": m.get("name", ""), "kind": kind, "wl": wl, "ip": st.get("podIP") or "", "node": node,
                         "phase": st.get("phase") or "", "restarts": sum(int(c.get("restartCount") or 0) for c in st.get("containerStatuses") or []),
                         "image": ((spec.get("containers") or [{}])[0].get("image") or "")[:200], "labels": m.get("labels") or {},
                         "req": [round(rc, 3), rm], "use": [round(uc, 3), um] if uc is not None else None})
    node_use = {_meta(x).get("name", ""): (cores((x.get("usage") or {}).get("cpu")), bytes_((x.get("usage") or {}).get("memory")))
                for x in raw.get("node_metrics") or []}
    nodes = []
    for x in raw.get("nodes") or []:
        m, spec, st = _meta(x), x.get("spec") or {}, x.get("status") or {}
        labels = m.get("labels") or {}
        roles = sorted(k.split("/", 1)[1] for k in labels if k.startswith("node-role.kubernetes.io/") and k.split("/", 1)[1])
        conds = {c.get("type"): c.get("status") for c in st.get("conditions") or []}
        alloc = st.get("allocatable") or st.get("capacity") or {}
        addr = {a.get("type"): a.get("address") for a in st.get("addresses") or []}
        name = m.get("name", "")
        info = st.get("nodeInfo") or {}
        use = node_use.get(name)
        nodes.append({"name": name, "role": "control plane" if {"control-plane", "master"} & set(roles) else (roles[0] if roles else "worker"),
                      "ip": addr.get("InternalIP") or "", "ready": conds.get("Ready") == "True",
                      "pressure": [k.replace("Pressure", "") for k in ("MemoryPressure", "DiskPressure", "PIDPressure") if conds.get(k) == "True"],
                      "cordoned": bool(spec.get("unschedulable")), "cidrs": spec.get("podCIDRs") or ([spec["podCIDR"]] if spec.get("podCIDR") else []),
                      "kubelet": str(info.get("kubeletVersion") or "").lstrip("v"), "os": str(info.get("osImage") or "")[:80],
                      "runtime": str(info.get("containerRuntimeVersion") or "")[:80],
                      "cpu": [round(use[0], 3) if use else None, round(cores(alloc.get("cpu")), 3), round(per_node.get(name, {}).get("cpu", 0.0), 3)],
                      "mem": [use[1] if use else None, bytes_(alloc.get("memory")), per_node.get(name, {}).get("mem", 0)],
                      "pods": [per_node.get(name, {}).get("pods", 0), int(cores(alloc.get("pods")))]})
    pvs = raw.get("pvs") or []
    by_class = Counter((pv.get("spec") or {}).get("storageClassName", "") for pv in pvs)
    cap_class = Counter()
    for pv in pvs:
        sp = pv.get("spec") or {}
        cap_class[sp.get("storageClassName", "")] += bytes_((sp.get("capacity") or {}).get("storage"))
    pvcs = raw.get("pvcs") or []
    classes = []
    for sc in raw.get("classes") or []:
        m = _meta(sc)
        ann = m.get("annotations") or {}
        name = m.get("name", "")
        classes.append({"name": name, "driver": sc.get("provisioner", ""), "default": ann.get("storageclass.kubernetes.io/is-default-class") == "true",
                        "reclaim": sc.get("reclaimPolicy") or "Delete", "binding": sc.get("volumeBindingMode") or "Immediate", "volumes": by_class.get(name, 0),
                        "bytes": cap_class.get(name, 0), "ctr": str((sc.get("parameters") or {}).get("storageContainer") or "")[:80],  # 2.5d: the Nutanix container it names
                        "pending": sum(1 for c in pvcs if (c.get("spec") or {}).get("storageClassName") == name and (c.get("status") or {}).get("phase") == "Pending")})
    pending = [{"ns": _meta(c).get("namespace", ""), "name": _meta(c).get("name", ""), "class": (c.get("spec") or {}).get("storageClassName") or ""}
               for c in pvcs if (c.get("status") or {}).get("phase") == "Pending"][:50]
    vols = None if raw.get("pvs") is None else []  # 2.5d: the volumes on Nutanix, with their claim: who uses which volume group (volumes.py)
    for pv in pvs:
        sp = pv.get("spec") or {}
        csi, claim = sp.get("csi") or {}, sp.get("claimRef") or {}
        if "nutanix" in str(csi.get("driver") or "").lower():
            at = UUID.findall(str(csi.get("volumeHandle") or "").lower())  # NutanixVolumes-<the uuid of the volume group>
            vols.append({"n": _meta(pv).get("name", ""), "vg": at[-1] if at else "", "ns": claim.get("namespace", ""), "c": claim.get("name", ""), "st": (pv.get("status") or {}).get("phase") or ""})
    services = []
    for sv in raw.get("services") or []:
        m, spec = _meta(sv), sv.get("spec") or {}
        sel = spec.get("selector") or {}
        ns = m.get("namespace", "")
        wls = sorted({p["wl"] for p in pods if p["ns"] == ns and sel and all(p["labels"].get(k) == v for k, v in sel.items())})
        lb = [i.get("ip") or i.get("hostname") or "" for i in ((sv.get("status") or {}).get("loadBalancer") or {}).get("ingress") or []]
        services.append({"ns": ns, "name": m.get("name", ""), "type": spec.get("type") or "ClusterIP", "ip": spec.get("clusterIP") or "",
                         "ports": [f"{p.get('protocol') or 'TCP'} {p.get('port')}" for p in spec.get("ports") or []][:12], "wls": wls[:20], "lb": [x for x in lb if x][:8]})
    namespaces = [{"name": _meta(n).get("name", ""), "labels": _meta(n).get("labels") or {}} for n in raw.get("namespaces") or []]
    kube = next((s for s in services if s["ns"] == "default" and s["name"] == "kubernetes"), None)
    versions = Counter(n["kubelet"] for n in nodes if n["kubelet"])
    for p in pods:
        p.pop("labels", None)
    return {"at": now().isoformat(timespec="minutes"), "version": versions.most_common(1)[0][0] if versions else "",
            "nodes": nodes, "pods": pods, "services": services, "namespaces": namespaces,
            "classes": classes, "pending": pending, "vols": vols, "drivers": sorted(_meta(d).get("name", "") for d in raw.get("csidrivers") or []),
            "cni": _cni(raw), "kube": kube["ip"] if kube else "", "capi": _capi(raw.get("capi")), "nkp": nkp.managed(raw), "held": nkp.held(raw),
            "read": {k: raw.get(k) is not None for k in ("nodes", "node_metrics", "pvs", "pvcs", "classes", "csidrivers")}}


def keep(s, src: SecSource, raw: dict) -> None:
    """Keep the inventory of a reading (called by k8s.keep)."""
    put_setting(s, key(src.id), inventory(raw))


def forget(s, sid: str) -> None:
    """A cluster removed from Security: its inventory and its namespace teams go too."""
    from .tables import Setting
    for k in (key(sid), teams_key(sid), f"nkp_live:{sid}"):
        row = s.get(Setting, k)
        if row is not None:
            s.delete(row)


# ---------- who sees what

def team_word(name: str) -> str:
    """A team's name as a label value may write it: any case, hyphens or underscores for spaces (team=app-developers: App developers)."""
    return re.sub(r"[\s_-]+", " ", str(name or "").lower()).strip()


def ns_teams(s, sid: str, inv: dict, teams: dict[str, str]) -> dict[str, str]:
    """The team that owns each namespace: as an admin set it, else the label team= of the namespace (by the team's name)."""
    by_name = {team_word(n): i for i, n in teams.items()}
    out = {}
    for n in inv.get("namespaces") or []:
        lab = team_word((n.get("labels") or {}).get("team"))
        if lab and lab in by_name:
            out[n["name"]] = by_name[lab]
    set_ = get_setting(s, teams_key(sid), {}) or {}
    for ns, t in set_.items():
        if t in teams:
            out[ns] = t
        elif t == "":
            out.pop(ns, None)
    return out


def place(w, src: SecSource, inv: dict) -> tuple[str, dict]:
    """Where a cluster sits, and the VM behind each node: gives (site, node name: (cluster, VM)).

    The site of the AHV clusters that run its nodes (each node found by its address among the VMs of Prism Central), else the site
    of the component of kind Kubernetes with its API address or its name.
    """
    ips = {}
    for e, v in w.vms.values():
        for a in v.get("ips") or []:
            ips.setdefault(str(a), (e, v))
    vm = {n["name"]: ips.get(n["ip"]) for n in inv.get("nodes") or [] if n.get("ip")}
    sites = Counter(w.site_of(x[0]) for x in vm.values() if x)
    sites.pop("", None)
    if not sites:
        host = str((src.meta or {}).get("url", "")).split("://", 1)[-1].split("/", 1)[0].rsplit(":", 1)[0].strip("[]").lower()
        for e in w.els.values():
            if e.kind == "Kubernetes" and (host in [str(f).lower() for f in e.fqdns or []] or host in [str(i) for i in e.ips or []] or e.name.lower() == src.name.lower()):
                sid = w.site_of(e)
                if sid:
                    sites[sid] += 1
    return (sites.most_common(1)[0][0] if sites else ""), vm


def user_sites(w) -> set[str]:
    """The sites of the clusters where this person's team owns a namespace: they open on the map (companymap.World.mine_sites)."""
    out = set()
    s = w.c.s
    for src in s.scalars(select(SecSource).where(SecSource.kind == "k8s")):
        inv = get_setting(s, key(src.id), {}) or {}
        if any(t in w.my_teams for t in ns_teams(s, src.id, inv, w.teams).values()):
            site, _vm = place(w, src, inv)
            if site:
                out.add(site)
    return out


class Cluster:
    """One cluster read by Security, as one request sees it: its inventory, the teams of its namespaces, where its nodes run."""

    def __init__(self, lab, src: SecSource):
        s = lab.c.s
        self.lab, self.src, self.w = lab, src, lab.w
        self.inv = get_setting(s, key(src.id), {}) or {}
        self.teams = ns_teams(s, src.id, self.inv, self.w.teams)
        self.given = get_setting(s, teams_key(src.id), {}) or {}
        self.full = lab.full
        self.site, self.vm = place(self.w, src, self.inv)

    def ns_mine(self, ns: str) -> bool:
        """A namespace this person sees in full."""
        return self.full or self.teams.get(ns, "") in self.w.my_teams

    def mine(self) -> bool:
        """This person may open this cluster: admins and the Security right; a user who owns one of its namespaces."""
        return self.full or any(t in self.w.my_teams for t in self.teams.values())

    def team_name(self, ns: str) -> str:
        """The name of the team that owns a namespace, or empty."""
        return self.w.teams.get(self.teams.get(ns, ""), "")

    def ns_box(self, ns: str) -> dict:
        """A namespace as a box: in full when this person may see it, named for the cluster's own, else locked with its team."""
        if self.ns_mine(ns) or ns in SYSTEM:
            out = {"key": f"ns:{ns}", "name": ns, "team": "the cluster itself" if ns in SYSTEM else self.team_name(ns), "locked": False}
            if self.lab.c.is_admin and ns not in SYSTEM:  # the admin gives it to a team: by hand, or the label team= decides
                label = next((str((n.get("labels") or {}).get("team") or "") for n in self.inv.get("namespaces") or [] if n["name"] == ns), "")
                out |= {"teamId": self.teams.get(ns, ""), "teamFrom": "admin" if self.given.get(ns) else "label" if self.teams.get(ns) else "", "label": label[:63]}
            return out
        team = self.team_name(ns) or "another team"
        return {"key": f"lock:{team}", "name": "", "team": team, "locked": True}

    def head(self) -> dict:
        """The cluster at the top of each view."""
        return {"id": self.src.id, "name": self.src.name, "url": (self.src.meta or {}).get("url", ""), "at": self.inv.get("at", ""),
                "version": self.inv.get("version", ""), "full": self.full, "admin": self.lab.c.is_admin}


def clusters(lab) -> list[Cluster]:
    """Every cluster Security reads."""
    return [Cluster(lab, x) for x in sorted(lab.sources.values(), key=lambda x: x.name.lower()) if x.kind == "k8s"]


def at_site(lab, sid: str) -> list[dict]:
    """The clusters whose nodes run on this site, for the band Kubernetes clusters of the site's logical view."""
    from .companymap import ALIEN_SITE

    out = []
    for k in clusters(lab):
        if (k.site or ALIEN_SITE) != sid or not k.mine():  # 2.5c: a cluster with no site is in Alien world
            continue
        nodes = k.inv.get("nodes") or []
        on = sorted({x[0].name for x in k.vm.values() if x})
        out.append({"id": k.src.id, "name": k.src.name, "version": k.inv.get("version", ""), "nodes": len(nodes), "pods": len(k.inv.get("pods") or []),
                    "on": on, "refs": sorted({f"c:{x[0].id}" for x in k.vm.values() if x}), "cni": (k.inv.get("cni") or {}).get("name", ""), "full": k.full,
                    "needs": sum(1 for n in nodes if _node_needs(n)) if k.full else 0})
    return out


def sites_of_mine(lab) -> set[str]:
    """The sites of the clusters where this person owns a namespace: they open on the map."""
    return {k.site for k in clusters(lab) if k.site and not k.full and k.mine()}


# ---------- the views

def _pct(a, b):
    return round(100 * a / b) if a is not None and b else None


def _node_needs(n: dict) -> list[str]:
    out = []
    if not n.get("ready"):
        out.append("Not ready")
    out += [f"{p} pressure" for p in n.get("pressure") or []]
    if n.get("cordoned"):
        out.append("Cordoned: no new pod")
    for what, i in (("CPU", "cpu"), ("Memory", "mem")):
        p = _pct(n[i][0], n[i][1])
        if p is not None and p >= WARN:
            out.append(f"{what} at {p} %")
    return out


def nodes_view(k: Cluster) -> dict:
    """The admin view: nodes, where they run and are plugged, usage, storage, network."""
    from .companymap import ports_of, subnet_of
    w, inv, s = k.w, k.inv, k.lab.c.s
    ds = (inv.get("cni") or {}).get("ds", "")
    hosts: dict[str, dict] = {}
    out = []
    for n in inv.get("nodes") or []:
        x = {k_: n[k_] for k_ in ("name", "role", "ip", "ready", "pressure", "cordoned", "cidrs", "kubelet", "os", "runtime", "pods")}
        x["cpu"] = {"used": n["cpu"][0], "total": n["cpu"][1], "req": n["cpu"][2], "pct": _pct(n["cpu"][0], n["cpu"][1])}
        x["mem"] = {"used": n["mem"][0], "total": n["mem"][1], "req": n["mem"][2], "pct": _pct(n["mem"][0], n["mem"][1])}
        x["needs"] = _node_needs(n)
        vm = k.vm.get(n["name"])
        if vm is not None:
            cl, v = vm
            x["vm"] = {"name": v["n"], "ref": f"v:{cl.id}:{v.get('id') or v['n']}", "on": cl.name}
            hname = str(v.get("host") or "")
            hel = next((e for e in w.els.values() if e.part == cl.id and hname and e.name.lower() in (hname.lower(), hname.lower().split(".")[0])), None)
            if hel is not None:
                x["host"] = {"name": hel.name, "ref": f"c:{hel.id}"}
                h = hosts.setdefault(hel.id, {"name": hel.name, "ref": f"c:{hel.id}", "cluster": cl.name, "nodes": [], "ports": ports_of(w, hel)})
                h["nodes"].append(n["name"])
                x["ports"] = h["ports"]
            elif hname:
                x["host"] = {"name": hname, "ref": ""}
        sub = subnet_of(s, n["ip"]) if n.get("ip") else None
        if sub is not None:
            x["subnet"] = {"cidr": sub.cidr, "name": sub.name}
        agent = next((p for p in inv.get("pods") or [] if ds and p["kind"] == "ds" and p["wl"] == ds and p["node"] == n["name"]), None)
        x["agent"] = "" if agent is None else "ready" if agent["phase"] == "Running" else agent["phase"].lower() or "not running"
        out.append(x)
    lbs = []
    for sv in inv.get("services") or []:
        for ip in sv.get("lb") or []:
            sub = subnet_of(s, ip)
            lbs.append({"ns": sv["ns"], "name": sv["name"], "ip": ip, "subnet": {"cidr": sub.cidr, "name": sub.name} if sub else None})
    cidrs = [c for n in out for c in n["cidrs"]]
    needs = sum(1 for n in out if n["needs"]) + len(inv.get("pending") or []) + sum(1 for x in lbs if not x["subnet"])
    return {"view": "nodes", "cluster": k.head(), "site": {"path": w.path(k.site) if k.site else []}, "nodes": out, "hosts": list(hosts.values()),
            "cni": inv.get("cni") or {}, "pods": cidrs, "kube": inv.get("kube", ""), "lb": lbs[:60], "classes": inv.get("classes") or [],
            "pending": inv.get("pending") or [], "drivers": inv.get("drivers") or [], "read": inv.get("read") or {}, "needs": needs, "hubble": False}


def _ns_of(wl) -> str:
    return next((x.partition(": ")[2] for x in wl.labels if x.startswith("namespace: ")), "")


def _policies(k: Cluster) -> list:
    return [p for p in k.lab.pols.values() if p.source == k.src.id and p.mode in ("enforced", "monitor")]


def _far(k: Cluster, e: dict) -> list[tuple[str, dict]]:
    """The far end of a rule: the workloads it names (key, workload) or one end outside the cluster (key, box)."""
    from .security import cat_match
    if e["k"] == "cat":
        return [(f"wl:{w.id}", w) for w in k.lab.by_source.get(k.src.id, []) if cat_match(e.get("cats") or [e["v"]], w.labels)]
    if e["k"] == "allns":
        return [("allns", {"key": "allns", "name": "Every namespace", "kind": "Every namespace", "note": "namespaceSelector: {}"})]
    if e["k"] == "net":
        return [(f"net:{e['v']}", _outside(k, e["v"]))]
    return [("any", {"key": "any", "name": "Any address", "kind": "Anything"})]


def _outside(k: Cluster, cidr: str) -> dict:
    """An address outside the cluster, named when IT Factory knows it: a VM, a component, or a subnet of Network."""
    from .companymap import owners, subnet_of
    box = {"key": f"net:{cidr}", "name": cidr, "kind": "Subnet"}
    try:
        net = ipaddress.ip_network(cidr, strict=False)
    except ValueError:
        return box
    if net.num_addresses == 1:
        who = owners(k.w).get(str(net.network_address))
        if who:
            if who[0] == "v":
                v = who[-1]
                box |= {"name": v.get("n", cidr), "kind": "VM", "addr": cidr} if k.full or k.w.vm_mine(v) else {"kind": "VM", "locked": True, "team": k.w.vm_team(v)}
            else:
                e = who[1]
                box |= {"name": e.name, "kind": e.kind or "Component", "addr": cidr} if k.full or k.w.el_mine(e) else {"kind": e.kind, "locked": True}
    sub = subnet_of(k.lab.c.s, str(net.network_address))
    if sub is not None and box["kind"] == "Subnet":
        box["sub"] = sub.name
    return box


def _edges(k: Cluster) -> list[tuple[str, str, str, list[str], str, str]]:
    """Every allowed line between workloads, or a workload and an end outside: (from key, to key, policy, ports, policy ns, policy id)."""
    out = []
    for p in _policies(k):
        pns = (p.meta or {}).get("ns", "")
        for r in k.lab.by_pol.get(p.id, []):
            if r.dir not in ("in", "out"):
                continue
            near = [w for w in k.lab.by_source.get(k.src.id, []) if k.lab.applies(r, w)]
            for e in (r.src if r.dir == "in" else r.dst):
                for fk, _f in _far(k, e):
                    for w in near:
                        a, b = (fk, f"wl:{w.id}") if r.dir == "in" else (f"wl:{w.id}", fk)
                        out.append((a, b, p.name, list(r.ports or ["any"]), pns, p.id))
    return out


def _closed(k: Cluster) -> dict[str, dict[str, list[str]]]:
    """For each namespace, the policies that close it in each direction (a policy selects its pods); none: open."""
    from .security import cat_match
    wls = k.lab.by_source.get(k.src.id, [])
    out: dict[str, dict[str, list[str]]] = {}
    for p in _policies(k):
        types = (p.meta or {}).get("types") or ["Ingress"]
        for w in wls:
            if cat_match(p.secures, w.labels):
                d = out.setdefault(_ns_of(w), {"in": [], "out": []})
                for t, side in (("Ingress", "in"), ("Egress", "out")):
                    if t in types and p.name not in d[side]:
                        d[side].append(p.name)
    return out


def ns_view(k: Cluster) -> dict:
    """The dev view: the namespaces, the lines between them and with the outside."""
    wls = {f"wl:{w.id}": w for w in k.lab.by_source.get(k.src.id, [])}
    pods = Counter(p["ns"] for p in k.inv.get("pods") or [])
    wl_n = Counter(_ns_of(w) for w in wls.values())
    closed = _closed(k)
    names = sorted({n["name"] for n in k.inv.get("namespaces") or []} | set(wl_n), key=lambda n: (n in SYSTEM, n))
    boxes: dict[str, dict] = {}
    for ns in names:
        b = k.ns_box(ns)
        if b["locked"]:
            x = boxes.setdefault(b["key"], b | {"count": 0})
            x["count"] += 1
            continue
        c = closed.get(ns, {"in": [], "out": []})
        boxes[b["key"]] = b | {"workloads": wl_n.get(ns, 0), "pods": pods.get(ns, 0), "policies": len({*c["in"], *c["out"]}),
                               "openIn": not c["in"], "openOut": not c["out"]}
    lines: dict[tuple[str, str], dict] = {}
    outside: dict[str, dict] = {}

    def end(key_: str, box: dict | None) -> str:
        if key_.startswith("wl:"):
            return k.ns_box(_ns_of(wls[key_]))["key"]
        outside.setdefault(key_, box or {"key": key_, "name": key_})
        return key_
    far_box = {}
    for e in _edges_raw_boxes(k):
        far_box.update(e)
    for a, b, pol, ports, _pns, pid in _edges(k):
        if a not in wls and b not in wls:
            continue
        ka, kb = end(a, far_box.get(a)), end(b, far_box.get(b))
        if ka == kb:
            continue  # inside one namespace: shown when it is opened
        x = lines.setdefault((ka, kb), {"a": ka, "b": kb, "ports": [], "policies": [], "pids": [], "state": "allowed"})
        x["ports"] = sorted(set(x["ports"]) | set(ports))[:8]
        if pol not in x["policies"]:
            x["policies"].append(pol)
            x["pids"].append(pid)
        if ka == "allns":
            x["state"] = "wide"
    for bx in boxes.values():
        if bx["locked"] or bx["key"].removeprefix("ns:") in SYSTEM:
            continue
        if bx.get("openIn"):
            outside.setdefault("any", {"key": "any", "name": "Any address", "kind": "Anything"})
            lines.setdefault(("any", bx["key"]), {"a": "any", "b": bx["key"], "ports": ["any"], "policies": [], "pids": [], "state": "open"})
        if bx.get("openOut"):
            outside.setdefault("any", {"key": "any", "name": "Any address", "kind": "Anything"})
            lines.setdefault((bx["key"], "any"), {"a": bx["key"], "b": "any", "ports": ["any"], "policies": [], "pids": [], "state": "open"})
    if not k.full:  # a user sees the lines that touch one of their namespaces
        keep_ = {x["key"] for x in boxes.values() if not x["locked"] and x["key"].removeprefix("ns:") not in SYSTEM}
        lines = {kk: v for kk, v in lines.items() if kk[0] in keep_ or kk[1] in keep_}
        used = {e for kk in lines for e in kk}
        boxes = {kk: v for kk, v in boxes.items() if kk in used or (not v["locked"] and kk.removeprefix("ns:") not in SYSTEM)}
        outside = {kk: v for kk, v in outside.items() if kk in used}
    needs = sum(1 for b in boxes.values() if not b["locked"] and b["key"].removeprefix("ns:") not in SYSTEM and (b.get("openIn") or b.get("openOut")))
    needs += sum(1 for x in lines.values() if x["state"] == "wide")
    return {"view": "ns", "cluster": k.head(), "site": {"path": k.w.path(k.site) if k.site else []}, "namespaces": list(boxes.values()),
            "outside": list(outside.values()), "lines": list(lines.values()), "needs": needs, "hubble": False,
            "teams": [{"id": i, "name": n} for i, n in sorted(k.w.teams.items(), key=lambda x: x[1].lower())] if k.lab.c.is_admin else []}


def _edges_raw_boxes(k: Cluster) -> list[dict]:
    """The boxes of the far ends outside the cluster, by key."""
    out = []
    for p in _policies(k):
        for r in k.lab.by_pol.get(p.id, []):
            for e in list(r.src) + list(r.dst):
                if e.get("k") != "cat":
                    out.append(dict(_far(k, e)))
    return out


def pods_view(k: Cluster, ns: str) -> dict:
    """One namespace: its workloads with their pods and Services, the lines between pods, in and out."""
    if not k.ns_mine(ns) and ns not in SYSTEM:
        raise Stop(404, "This namespace is not one of your team's.")
    wls = {f"wl:{w.id}": w for w in k.lab.by_source.get(k.src.id, [])}
    here = {kk: w for kk, w in wls.items() if _ns_of(w) == ns}
    pods = [p for p in k.inv.get("pods") or [] if p["ns"] == ns]
    svcs = [s for s in k.inv.get("services") or [] if s["ns"] == ns]
    from .security import cat_match
    kinds = {"deploy": "Deployment", "sts": "StatefulSet", "ds": "DaemonSet", "job": "Job", "pod": "Pod"}
    pols = _policies(k)
    host = {n: str(x[1].get("host") or "").split(".")[0] for n, x in k.vm.items() if x}
    groups = []
    for kk, w in sorted(here.items(), key=lambda x: x[1].name):
        mine = [p for p in pods if p["wl"] == w.name and p["kind"] == w.kind]
        groups.append({"key": kk, "name": w.name, "kind": kinds.get(w.kind, w.kind), "services": [s["name"] + " · " + ", ".join(s["ports"]) for s in svcs if w.name in s["wls"]],
                       "pods": [{"name": p["name"], "ip": p["ip"], "node": p["node"], "host": host.get(p["node"], ""), "phase": p["phase"], "restarts": p["restarts"],
                                 "image": p["image"], "req": p["req"], "use": p["use"]} for p in mine][:50], "count": len(mine),
                       "policies": sum(1 for p in pols if cat_match(p.secures, w.labels))})
    far_box = {}
    for e in _edges_raw_boxes(k):
        far_box.update(e)

    def box(key_: str) -> dict:
        if key_ in here:
            return {"key": key_}
        if key_.startswith("wl:"):
            w = wls[key_]
            wns = _ns_of(w)
            if k.ns_mine(wns) or wns in SYSTEM:
                return {"key": key_, "name": w.name, "kind": kinds.get(w.kind, w.kind), "ns": wns}
            team = k.team_name(wns) or "another team"
            return {"key": f"lock:{team}", "kind": "Pods", "team": team, "locked": True}
        return far_box.get(key_) or {"key": key_, "name": key_}
    lines: dict[tuple[str, str], dict] = {}
    ends: dict[str, dict] = {}
    for a, b, pol, ports, _pns, pid in _edges(k):
        if a not in here and b not in here:
            continue
        ba, bb = box(a), box(b)
        for x in (ba, bb):
            if x["key"] not in here:
                ends.setdefault(x["key"], x)
        kk = (ba["key"], bb["key"])
        x = lines.setdefault(kk, {"a": kk[0], "b": kk[1], "ports": [], "policies": [], "pids": [], "state": "wide" if a == "allns" else "allowed"})
        x["ports"] = sorted(set(x["ports"]) | set(ports))[:8]
        if pol not in x["policies"]:
            x["policies"].append(pol)
            x["pids"].append(pid)
    c = _closed(k).get(ns, {"in": [], "out": []})
    rest = {"in": ("Blocked: " + ", ".join(c["in"][:3]) + f" in {ns}") if c["in"] else f"Open: no NetworkPolicy limits what comes into {ns}",
            "out": ("Blocked: " + ", ".join(c["out"][:3]) + f" in {ns}") if c["out"] else f"Open: no NetworkPolicy limits what goes out of {ns}",
            "openIn": not c["in"], "openOut": not c["out"]}
    return {"view": "pods", "ns": ns, "team": "the cluster itself" if ns in SYSTEM else k.team_name(ns), "cluster": k.head(),
            "site": {"path": k.w.path(k.site) if k.site else []}, "workloads": groups, "ends": list(ends.values()), "lines": list(lines.values()),
            "rest": rest, "services": svcs, "hubble": False}


def view(c: Ctx, sid: str, what: str = "", ns: str = "") -> dict:
    """GET /api/map/k8s: a cluster's nodes (admins and the Security right), its namespaces, or one namespace."""
    from .security import Lab
    lab = Lab(c)
    src = lab.sources.get(sid)
    if src is None or src.kind != "k8s":
        raise Stop(404, "This cluster is not read by Security.")
    k = Cluster(lab, src)
    if not k.mine():
        raise Stop(404, "This cluster is not on the map, or not for you.")
    if ns:
        return pods_view(k, ns)
    if what == "nodes":
        if not k.full:
            raise Stop(403, "The nodes of a cluster are shown to admins and the Security right.")
        return nodes_view(k)
    return ns_view(k)


def set_team(c: Ctx, sid: str, ns: str, team: str) -> dict:
    """An admin gives a namespace to a team, or takes it back (team empty: the label team= decides again)."""
    s = c.s
    src = s.get(SecSource, sid)
    if src is None or src.kind != "k8s":
        raise Stop(404, "This cluster is not read by Security.")
    if team and s.get(Team, team) is None:
        raise Stop(400, "This team does not exist any more.")
    inv = get_setting(s, key(sid), {}) or {}
    if ns not in {n["name"] for n in inv.get("namespaces") or []}:
        raise Stop(404, f"There is no namespace {ns} in {src.name}.")
    cur = dict(get_setting(s, teams_key(sid), {}) or {})
    if team:
        cur[ns] = team
    else:
        cur.pop(ns, None)
    put_setting(s, teams_key(sid), cur)
    t = s.get(Team, team) if team else None
    c.audit("Namespace given to a team" if team else "Namespace team taken back", f"{src.name} / {ns}", t.name if t else "the label team= decides")
    s.commit()
    return {"ok": True}


def find(lab, q: str) -> list[dict]:
    """Go to: the clusters and namespaces this person may open."""
    out = []
    for k in clusters(lab):
        if not k.mine():
            continue
        if q in k.src.name.lower():
            out.append({"ref": f"k:{k.src.id}", "level": "k8s", "id": k.src.id, "view": "nodes" if k.full else "ns", "name": k.src.name,
                        "kind": "Kubernetes cluster", "where": k.w.place(k.site)["name"] if k.site and k.w.place(k.site) else ""})
        for n in k.inv.get("namespaces") or []:
            if q in n["name"].lower() and (k.ns_mine(n["name"]) or (k.full and n["name"] in SYSTEM)):
                out.append({"ref": f"k:{k.src.id}:{n['name']}", "level": "k8s", "id": k.src.id, "ns": n["name"], "name": n["name"], "kind": "Namespace",
                            "where": k.src.name})
    return out
