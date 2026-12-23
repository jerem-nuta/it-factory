"""2.7b: the stand-in NKP of 2.7a (fakenkp.py) that also takes writes, from the account that writes only: JSON Patch on NKPCluster, new objects, dry runs."""

import copy
import re

from fakenkp import LAB, TOKEN, Nkp

WRITER = "eyJhbGciOiJSUzI1NiJ9.stand-in-writer-token.signature"
KINDS = {"/api/v1": [("Secret", "secrets", True), ("ConfigMap", "configmaps", True), ("Namespace", "namespaces", False)], "/apis/clusters.nkp.nutanix.com/v1alpha1": [("NKPCluster", "nkpclusters", True)]}


def patched(obj: dict, ops: list[dict]) -> dict | str:
    """A JSON Patch, or why it does not go."""
    obj = copy.deepcopy(obj)
    for o in ops:
        *way, last = [x.replace("~1", "/").replace("~0", "~") for x in o["path"].split("/")[1:]]
        at = obj
        for k in way:
            at = at[int(k)] if isinstance(at, list) else at.get(k)
            if at is None:
                return f"path {o['path']} is not there"
        i = int(last) if isinstance(at, list) and last != "-" else last
        if o["op"] == "test":
            if (at[i] if isinstance(at, list) else at.get(i)) != o["value"]:
                return f"test failed: {o['path']}"
        elif o["op"] == "remove":
            if i not in at:
                return f"path {o['path']} is not there"
            del at[i]
        elif o["op"] == "add" and isinstance(at, list):
            at.append(o["value"]) if i == "-" else at.insert(i, o["value"])
        else:
            if o["op"] == "replace" and i not in at:
                return f"path {o['path']} is not there"
            at[i] = o["value"]
    return obj


class NkpWrites(Nkp):
    """nkp-mgmt takes the writes of the account that writes. says: a refusal of its webhook. rights: what the account may do."""

    def __init__(self):
        super().__init__()
        self.wrote, self.dry, self.says, self.too_much, self.lacks = [], [], "", False, set()

    @property
    def clusters(self) -> list:
        return self.items("nkp-mgmt", "/apis/clusters.nkp.nutanix.com/v1alpha1/nkpclusters")

    def topo(self, name: str) -> dict:
        return next(x for x in self.clusters if x["metadata"]["name"] == name)["spec"]["capiCluster"]["topology"]

    def __call__(self, method, url, token, cas, body=None, timeout=20, accept="application/json", ctype=""):
        host, path, q = re.match(r"https://([^:/]+):6443([^?]*)\??(.*)", url).groups()
        name = next((n for n, v in LAB.items() if host in (v[3], f"{n}-api.lab.example")), "")
        if token != WRITER:
            assert method == "GET" or path.endswith(("rulesreviews", "subjectreviews")), "the account that reads never writes"
            return super().__call__(method, url, TOKEN if token == TOKEN else token, cas, body, timeout, accept)
        assert name == "nkp-mgmt", "only the management cluster is written"
        if path.endswith("selfsubjectreviews"):
            return 201, {"status": {"userInfo": {"username": "system:serviceaccount:itfactory-write:itfactory-writer"}}}
        if path.endswith("selfsubjectaccessreviews"):
            a = body["spec"]["resourceAttributes"]
            ok = a["verb"] in ("patch", "create") and a["resource"] not in self.lacks
            return 201, {"status": {"allowed": ok or (self.too_much and a["resource"] == "secrets")}}
        if method == "GET" and path in KINDS:
            return 200, {"resources": [{"kind": k, "name": n, "namespaced": s} for k, n, s in KINDS[path]] + [{"kind": "NKPCluster", "name": "nkpclusters/status", "namespaced": True}]}
        m = re.fullmatch(r"/apis/clusters.nkp.nutanix.com/v1alpha1/namespaces/([^/]+)/nkpclusters/([^/]+)", path)
        if m:
            x = next((x for x in self.clusters if (x["metadata"]["namespace"], x["metadata"]["name"]) == m.groups()), None)
            if x is None:
                return 404, {"message": "not found"}
            if method == "GET":
                return 200, copy.deepcopy(x)
            assert method == "PATCH" and ctype == "application/json-patch+json"
            new = patched(x, body)
            if isinstance(new, str):
                return 422, {"message": f"the server rejected our request due to an error in our request: {new}"}
            return self._keep(q, ("PATCH", path, body), lambda: x.update(new))
        assert method == "POST", f"{method} {path}"
        if "secrets" in path and self.lacks:
            return 403, {"message": "secrets is forbidden"}

        def add():
            for end, at in (("/upgradeplans", "/apis/upgrade.nkp.nutanix.com/v1alpha1/upgradeplans"), ("/nkpclusters", "/apis/clusters.nkp.nutanix.com/v1alpha1/nkpclusters")):
                if path.endswith(end):
                    self.items("nkp-mgmt", at).append(body)
        return self._keep(q, ("POST", path, body), add)

    def _keep(self, q: str, what: tuple, do) -> tuple[int, dict]:
        assert "fieldManager=it-factory" in q
        if self.says:
            return 403, {"message": f'admission webhook "webhook.nkpcluster.child.kommander.mesosphere.io" denied the request: {self.says}'}
        if "dryRun=All" in q:
            self.dry.append(what)
        else:
            self.wrote.append(what)
            do()
        return 201 if what[0] == "POST" else 200, {}
