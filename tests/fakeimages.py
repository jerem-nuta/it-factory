"""2.7b: a stand-in for a container registry, in memory, and for the program nkp: a small script that knows the options of the public pages, prints the
objects of a new cluster, and "sends" the images of a bundle by writing their names in a file that the registry reads.
"""

import hashlib
import io
import json
import pathlib
import re
import tarfile

import httpx

PROGRAM = r'''#!/usr/bin/env python3
import json, os, re, sys, tarfile
a = sys.argv[1:]
FLAGS = {"push bundle": "bundle to-registry to-registry-username to-registry-password to-registry-ca-cert-file on-existing-tag image-push-concurrency",
  "create cluster nutanix": "cluster-name endpoint control-plane-endpoint-ip kubernetes-service-load-balancer-ip-range csi-storage-container kubernetes-pod-network-cidr kubernetes-service-cidr "
  "ssh-username ssh-public-key-file insecure airgapped self-managed dry-run output kubeconfig namespace registry-mirror-url registry-mirror-username registry-mirror-password registry-mirror-cacert additional-trust-bundle timeout cluster-hostname "
  + " ".join(w + "-" + k for w in ("control-plane", "worker") for k in ("prism-element-cluster", "subnets", "vm-image", "replicas", "vcpus", "memory", "disk-size", "pc-project"))}
words = " ".join(x for x in a if not x.startswith("-"))
if words == "get dashboard":
    print("Username: boss_name\nPassword: dash-pw\nURL: https://192.0.2.101/dkp/kommander/dashboard")
    sys.exit(0)
have = FLAGS.get(words, "").split()
if "--help" in a:
    if not have:
        sys.exit("unknown command")
    print("Usage:\n  nkp " + words + " [flags]\n\nFlags:\n" + "\n".join("      --" + f + " string   about it" for f in have))
    sys.exit(0)
o = dict((x[2:].split("=", 1) + ["true"])[:2] for x in a if x.startswith("--"))
bad = [k for k in o if k not in have]
if bad:
    sys.exit("Error: unknown flag: --" + bad[0])
if words == "push bundle":
    here = os.path.dirname(os.path.realpath(__file__))
    with tarfile.open(o["bundle"]) as t:
        text = t.extractfile("images.yaml").read().decode()
    names = json.loads(text)["docker.io"]["images"]
    xs = [n + ":" + g for n, gs in names.items() for g in gs]
    for i, x in enumerate(xs, 1):
        if "stops-here" in x:
            sys.exit("Error: the registry refused " + x + " with " + o["to-registry-password"])
        with open(os.path.join(here, "sent"), "a") as f:
            f.write(json.dumps([o["to-registry"], o["to-registry-username"], x]) + "\n")
        print("2026-12-23 19:14:12 INF  \x1b[32m✓\x1b[0m [%d/%d] Pushing docker.io/%s" % (i, len(xs), x), flush=True)
    sys.exit(0)
if not os.environ.get("NUTANIX_USER") or not os.environ.get("NUTANIX_PASSWORD"):
    sys.exit("Error: NUTANIX_USER is not set")
if os.environ["NUTANIX_PASSWORD"] == "wrong":
    sys.exit("Error: Prism Central refused the password wrong")
n, ns = o["cluster-name"], o.get("namespace", "default")
if "self-managed" in o:
    for x in (" ✓ Creating a bootstrap cluster", " ✓ Initializing new CAPI components", "Generating cluster resources", " ✓ Waiting for cluster infrastructure to be ready", " ✓ Waiting for machines to be ready",
              "Signed in with " + os.environ["NUTANIX_PASSWORD"], " ✓ Moving cluster resources", " ✓ Installing kommander", " ✓ Deleting bootstrap cluster"):
        print(x, flush=True)
    if n == "nkp-broken":
        sys.exit("Error: machines did not become ready")
    if n == "nkp-hangs":  # 2.7d: a job that never ends, until it is stopped
        import time
        time.sleep(300)
    open(n + ".conf", "w").write("apiVersion: v1\nclusters: [{name: x, cluster: {server: 'https://" + o["control-plane-endpoint-ip"] + ":6443'}}]\nusers: [{name: a, user: {token: admin-token}}]\n")
    open("ran.json", "w").write(json.dumps(a))
    sys.exit(0)
print(" ✓ Preflight checks")
print("""apiVersion: v1
kind: Secret
metadata: {name: %s-pc-credentials, namespace: %s}
stringData: {credentials: "%s"}
---
apiVersion: clusters.nkp.nutanix.com/v1alpha1
kind: NKPCluster
metadata: {name: %s, namespace: %s}
spec: {capiCluster: {topology: {class: nkp-nutanix-v2.19.0, version: v1.36.2, controlPlane: {replicas: %s}, workers: {machineDeployments: [{name: md-0, replicas: %s}]}}}}
""" % (n, ns, os.environ["NUTANIX_PASSWORD"], n, ns, o["control-plane-replicas"], o["worker-replicas"]))
'''


def tar(files: dict[str, bytes], gz: bool = False) -> bytes:
    """A tar with these files."""
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz" if gz else "w") as t:
        for n, d in files.items():
            i = tarfile.TarInfo(n)
            i.size = len(d)
            t.addfile(i, io.BytesIO(d))
    return b.getvalue()


def part(*images: str) -> bytes:
    """One part of a bundle: as mindthegap writes it, its list is in images.yaml (JSON is YAML too)."""
    names: dict[str, list[str]] = {}
    for x in images:
        names.setdefault(x.rpartition(":")[0], []).append(x.rpartition(":")[2])
    return tar({"docker/registry/v2/blobs/x": b"x" * 100, "images.yaml": json.dumps({"docker.io": {"images": names}}).encode()})


def bundle(v: str = "2.19.0", platform=("mesosphere/konvoy:v1", "library/pause:3.10"), apps=("mesosphere/kommander:v2.19.0",), **more) -> bytes:
    """The bundle without internet of a version."""
    at = f"nkp-v{v}/"
    files = {at + "nkp": PROGRAM.encode(), at + "kubectl": b"#!/bin/sh\necho kubectl\n", at + f"konvoy-bootstrap-image-v{v}.tar": b"bootstrap",
             at + f"container-images/konvoy-image-bundle-v{v}.tar": part(*platform), at + f"container-images/kommander-image-bundle-v{v}.tar": part(*apps),
             at + "kib/nkp": b"not this one", "../../etc/nkp": b"nor this one: deeper than two folders"}
    return tar(files | more, gz=True)


class Images:
    """The API of a registry: the images sent, their users, and what it must refuse."""

    def __init__(self, sent: pathlib.Path):
        self.sent, self.have, self.blobs, self.calls, self.gone = sent, {}, set(), [], set()
        self.hub = {"library/nginx:1.29"}
        self.lose: set[str] = set()
        self.read_only = False

    def all(self) -> set[str]:
        out = set(self.have)
        if self.sent.exists():
            for x in self.sent.read_text().splitlines():
                to, _user, image = json.loads(x)
                base = to.removeprefix("https://").partition("/")[2]
                out.add(f"{base}/{image}" if base else image)
        return out - self.gone - self.lose

    def __call__(self, r, method, url, headers, auth, **kw):
        u = httpx.URL(url)
        self.calls.append((method, u.path, auth and auth[0]))
        say = lambda st, d=None, **h: httpx.Response(st, json=d if d is not None else {}, headers=h, request=httpx.Request(method, url))  # noqa: E731
        if not auth or not auth[1]:
            return say(401)
        writes = auth[0].startswith(("registry-push", "load-", "nkp-push"))
        if method in ("POST", "PUT", "DELETE") and (not writes or self.read_only):
            return say(403)
        if u.path == "/v2/":
            return say(200)
        if u.path == "/v2/_catalog":
            return say(200, {"repositories": sorted({x.rpartition(":")[0] for x in self.all()})})
        if m := re.fullmatch(r"/v2/(.+)/tags/list", u.path):
            return say(200, {"tags": sorted(x.rpartition(":")[2] for x in self.all() if x.rpartition(":")[0] == m[1])})
        if re.fullmatch(r"/v2/(.+)/blobs/uploads/", u.path):
            return say(202, location=u.path + "abc?x=1") if method == "POST" else say(405)
        if "/blobs/uploads/abc" in u.path:
            assert u.params["digest"] == "sha256:" + hashlib.sha256(kw["content"]).hexdigest()
            return say(201)
        m = re.fullmatch(r"/v2/(.+)/manifests/(.+)", u.path)
        x = f"{m[1]}:{m[2]}"
        if method == "PUT":
            self.have[x] = 1
            self.gone.discard(x)
            return say(201)
        if method == "DELETE":
            self.gone.add(x)
            return say(202)
        if x not in self.all() and x in self.hub and method == "GET":
            self.have[x] = 1
        return say(200, {"config": {"size": 1000}, "layers": [{"size": 5_000_000}]}) if x in self.all() else say(404)
