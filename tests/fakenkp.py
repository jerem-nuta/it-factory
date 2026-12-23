"""2.7a: a stand-in for the Kubernetes API servers of a small NKP lab: the management cluster nkp-mgmt and the three it manages. Two of them are read by
Security too (nkp-mgmt, nkp-prod); of nkp-edge and nkp-staging only the management cluster speaks.

The topology is the one of the public example of Nutanix (cluster-api-runtime-extensions-nutanix, examples/capi-quick-start), the machines have the fields of
Cluster API v1beta1, the table of the nodes is the one of kubectl. NKPCluster and UpgradePlan: as the public pages on NKP 2.18 and 2.19 show them; nobody has
read a real one yet.
"""

import copy
import re

TOKEN = "eyJhbGciOiJSUzI1NiJ9.stand-in-service-account-token.signature"
SEEN = "2026-12-23T09:00:00Z"
SIZE = {"cp": (4, "16Gi", "80Gi"), "general": (8, "32Gi", "120Gi"), "batch": (16, "64Gi", "200Gi"), "md-0": (4, "16Gi", "80Gi")}
LAB = {  # name: namespace, NKP, Kubernetes, host of its API, its load balancer, project, container, [(pool, wanted, min, max)], the first three numbers of its nodes and their first one
    "nkp-mgmt": ("default", "2.19.0", "1.36.2", "192.0.2.100", ("192.0.2.101", "192.0.2.110"), "k8s-mgmt", "k8s-mgmt", [("md-0", 4, None, None)], 10, "cluster-a"),
    "nkp-prod": ("app-owners", "2.18.0", "1.35.0", "192.0.2.120", ("192.0.2.121", "192.0.2.130"), "k8s-prod", "k8s-prod", [("general", 4, None, None), ("batch", None, 1, 5)], 30, "cluster-a"),
    "nkp-edge": ("platform", "2.18.0", "1.35.0", "192.0.2.140", ("192.0.2.141", "192.0.2.142"), "k8s-edge", "k8s-edge", [("md-0", 3, None, None)], 50, "cluster-b"),
    "nkp-staging": ("app-owners", "2.19.0", "1.36.2", "192.0.2.160", ("192.0.2.161", "192.0.2.165"), "k8s-stg", "k8s-stg", [("md-0", 3, None, None)], 70, "cluster-b"),
}
CONTROL = {"nkp-staging": 1}


def details(name: str, pool: str) -> dict:
    ns, nkp, k8s, *_rest = LAB[name]
    cpu, mem, disk = SIZE[pool]
    return {"bootType": "uefi", "cluster": {"name": LAB[name][9], "type": "name"}, "image": {"name": f"nkp-rocky-9.8-{k8s}", "type": "name"}, "memorySize": mem, "project": {"type": "name", "name": LAB[name][5]},
            "subnets": [{"name": "k8s-nodes", "type": "name"}], "systemDiskSize": disk, "vcpuSockets": cpu, "vcpusPerSocket": 1}


def topology(name: str) -> dict:
    ns, nkp, k8s, host, lb, project, ctr, pools, _n, _pe = LAB[name]
    mds = []
    for pool, want, lo, hi in pools:
        md = {"class": "default-worker", "name": pool, "variables": {"overrides": [{"name": "workerConfig", "value": {"nutanix": {"machineDetails": details(name, pool)}} | (
            {"taints": [{"key": "workload", "value": "batch", "effect": "NoSchedule"}]} if pool == "batch" else {})}]}}
        if want is not None:
            md["replicas"] = want
        if lo is not None:
            md["metadata"] = {"annotations": {"cluster.x-k8s.io/cluster-api-autoscaler-node-group-min-size": str(lo), "cluster.x-k8s.io/cluster-api-autoscaler-node-group-max-size": str(hi)}}
        mds.append(md)
    return {"class": f"nkp-nutanix-v{nkp}", "version": f"v{k8s}", "controlPlane": {"metadata": {}, "replicas": CONTROL.get(name, 3)}, "workers": {"machineDeployments": mds},
            "variables": [{"name": "clusterConfig", "value": {
                "addons": {"cni": {"provider": "Cilium"}, "csi": {"providers": {"nutanix": {"storageClassConfigs": {"volume": {"parameters": {"storageContainer": ctr}}}}}},
                           "serviceLoadBalancer": {"provider": "MetalLB", "configuration": {"addressRanges": [{"start": lb[0], "end": lb[1]}]}}},
                "controlPlane": {"nutanix": {"machineDetails": details(name, "cp")}},
                "nutanix": {"controlPlaneEndpoint": {"host": host, "port": 6443, "virtualIP": {"provider": "KubeVIP"}}, "prismCentralEndpoint": {
                    "credentials": {"secretRef": {"name": f"{name}-pc-credentials"}}, "insecure": False, "url": "https://pc-a.lab.example:9440"}}}}]}


def names(name: str) -> list[tuple[str, str, str]]:
    """Its nodes: (name, pool or 'cp', address)."""
    first, out = LAB[name][8], []
    for i in range(CONTROL.get(name, 3)):
        out.append((f"{name}-cp-{i + 1}", "cp"))
    for pool, want, lo, _hi in LAB[name][7]:
        out += [(f"{name}-{pool}-{i + 1}", pool) for i in range(want or 2)]
    return [(n, p, f"198.51.100.{first + i}") for i, (n, p) in enumerate(out)]


def machine(name: str, node: str, pool: str, ip: str, phase: str = "Running", ready: str = "True", why: str = "") -> dict:
    labels = {"cluster.x-k8s.io/cluster-name": name} | ({"cluster.x-k8s.io/control-plane": ""} if pool == "cp" else {"topology.cluster.x-k8s.io/deployment-name": pool})
    st = {"phase": phase, "addresses": [{"type": "InternalIP", "address": ip}] if ip else [], "conditions": [{"type": "NodeHealthy", "status": ready, "lastTransitionTime": SEEN} | ({"message": why} if why else {})]}
    if phase == "Running":
        st["nodeRef"] = {"apiVersion": "v1", "kind": "Node", "name": node}
    return {"metadata": {"name": f"{node}-m", "namespace": LAB[name][0], "labels": labels}, "spec": {"clusterName": name, "version": f"v{LAB[name][2]}"}, "status": st}


def node(name: str, n: str, pool: str, ip: str, ready: bool = True) -> dict:
    cpu, mem, _d = SIZE[pool]
    return {"metadata": {"name": n, "labels": {"node-role.kubernetes.io/control-plane": ""} if pool == "cp" else {}}, "spec": {},
            "status": {"addresses": [{"type": "InternalIP", "address": ip}], "allocatable": {"cpu": str(cpu), "memory": mem, "pods": "110"},
                       "conditions": [{"type": "Ready", "status": "True" if ready else "Unknown", "lastTransitionTime": SEEN} | ({} if ready else {"message": "Kubelet stopped posting node status."})],
                       "nodeInfo": {"kubeletVersion": f"v{LAB[name][2]}", "osImage": "Rocky Linux 9.8 (Blue Onyx)", "containerRuntimeVersion": "containerd://2.1.4"}}}


def workload(name: str, use=(0.3, 0.45)) -> dict:
    """What the API server of one cluster answers: {path: items}."""
    ns = [{"metadata": {"name": x, "labels": {}}} for x in ("default", "kube-system", "kommander-flux", "shop", "payments")]
    out = {"/api/v1/nodes": [node(name, *x) for x in names(name)], "/api/v1/namespaces": ns, "/api/v1/services": [], "/apis/networking.k8s.io/v1/networkpolicies": [],
           "/api/v1/pods": [{"metadata": {"namespace": "shop", "name": f"api-{i}", "labels": {"app": "api"}}, "spec": {"nodeName": names(name)[-1][0], "containers": [{"image": "registry.lab.example/shop/api:1"}]},
                             "status": {"phase": "Running" if i else "Pending", "podIP": f"10.42.0.{i + 1}"}} for i in range(3)],
           "/apis/metrics.k8s.io/v1beta1/nodes": [{"metadata": {"name": n}, "usage": {"cpu": f"{int(SIZE[p][0] * use[0] * 1000)}m", "memory": f"{int(int(SIZE[p][1][:-2]) * use[1] * 1024)}Mi"}} for n, p, _i in names(name)],
           "/apis/policy/v1/poddisruptionbudgets": []}
    lb = LAB[name][4][0]
    out["/api/v1/services"] = [{"metadata": {"namespace": "shop", "name": "web"}, "spec": {"type": "LoadBalancer", "ports": [{"port": 443}]}, "status": {"loadBalancer": {"ingress": [{"ip": lb}]}}}]
    return out


class Nkp:
    """The API servers of this lab, by the host of the address; every answer is a GET."""

    def __init__(self, old: bool = False):
        self.calls: list[tuple[str, str]] = []
        self.down: set[str] = set()
        self.data = {n: workload(n) for n in LAB}
        m = self.data["nkp-mgmt"]
        m["/apis/cluster.x-k8s.io/v1beta1/clusters"] = [{"metadata": {"name": n, "namespace": v[0]}, "spec": {"controlPlaneEndpoint": {"host": v[3], "port": 6443}, "topology": topology(n)},
                                                         "status": {"phase": "Provisioned"}} for n, v in LAB.items()]
        m["/apis/cluster.x-k8s.io/v1beta1/machines"] = [machine(n, *x) for n in LAB for x in names(n)]
        if not old:  # before NKP 2.18 there is no NKPCluster, before 2.19 no UpgradePlan
            m["/apis/clusters.nkp.nutanix.com/v1alpha1/nkpclusters"] = [{"metadata": {"name": n, "namespace": v[0]}, "spec": {"capiCluster": {"topology": topology(n)}}} for n, v in LAB.items()]
            m["/apis/upgrade.nkp.nutanix.com/v1alpha1/upgradeplans"] = []

    def items(self, name: str, path: str) -> list:
        """The items of a list, to change them in a test."""
        return self.data[name][path]

    def machines(self, name: str) -> list:
        return [x for x in self.items("nkp-mgmt", "/apis/cluster.x-k8s.io/v1beta1/machines") if x["spec"]["clusterName"] == name]

    def __call__(self, method, url, token, cas, body=None, timeout=20, accept="application/json"):
        import httpx
        host, path = re.match(r"https://([^:/]+):6443([^?]*)", url).groups()
        name = next((n for n, v in LAB.items() if host in (v[3], f"{n}-api.lab.example")), "")
        self.calls.append((name, path))
        if name in self.down:
            raise httpx.ConnectTimeout("timed out")
        if token != TOKEN:
            return 401, {}
        if method == "POST" and path.endswith("selfsubjectrulesreviews"):
            return 201, {"status": {"resourceRules": [{"verbs": ["get", "list", "watch"], "apiGroups": [""], "resources": ["namespaces", "pods", "nodes"]}]}}
        if method == "POST" and path.endswith("selfsubjectreviews"):
            return 201, {"status": {"userInfo": {"username": "system:serviceaccount:itfactory-read:itfactory-reader"}}}
        assert method == "GET", f"only GET reads a cluster: {method} {path}"
        have = self.data[name]
        if path.startswith("/api/v1/nodes/"):
            x = next((x for x in have["/api/v1/nodes"] if x["metadata"]["name"] == path.rsplit("/", 1)[1]), None)
            return (200, copy.deepcopy(x)) if x else (404, {})
        if path not in have:
            return 404, {}
        if path == "/api/v1/nodes" and "as=Table" in accept:
            return 200, table(have[path])
        return 200, {"items": copy.deepcopy(have[path]), "metadata": {}}


def table(nodes: list[dict]) -> dict:
    """What ``kubectl get nodes`` asks: a Table (https://kubernetes.io/docs/reference/using-api/api-concepts/#receiving-resources-as-tables)."""
    cols = ("Name", "Status", "Roles", "Age", "Version", "Internal-IP", "External-IP", "OS-Image", "Kernel-Version", "Container-Runtime")
    rows = []
    for x in nodes:
        st, info = x["status"], x["status"]["nodeInfo"]
        ready = "Ready" if any(c["type"] == "Ready" and c["status"] == "True" for c in st["conditions"]) else "NotReady"
        roles = ",".join(k.split("/")[1] for k in x["metadata"].get("labels") or {} if k.startswith("node-role.")) or "<none>"
        rows.append({"cells": [x["metadata"]["name"], ready + (",SchedulingDisabled" if x["spec"].get("unschedulable") else ""), roles, "12d", info["kubeletVersion"], st["addresses"][0]["address"], "<none>",
                               info["osImage"], "5.14.0", info["containerRuntimeVersion"]]})
    return {"kind": "Table", "apiVersion": "meta.k8s.io/v1", "metadata": {}, "columnDefinitions": [{"name": c, "type": "string"} for c in cols], "rows": rows}
