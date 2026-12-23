"""2.4c: Kubernetes in Security (a stand-in API server with answers shaped as the Kubernetes API reference gives them), kubeconfigs in
My secrets, and Clouds (typed and kept: no cloud API is called)."""

import base64
import datetime as dt
import json

import httpx
import pytest
import yaml
from conftest import audit, sql
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from itfactory import k8s

TOKEN = "eyJhbGciOiJSUzI1NiJ9.stand-in-service-account-token.signature"
GOOD_RULES = [{"verbs": ["get", "list", "watch"], "apiGroups": [""], "resources": ["namespaces", "pods", "services"]},
              {"verbs": ["get", "list", "watch"], "apiGroups": ["networking.k8s.io"], "resources": ["networkpolicies"]},
              {"verbs": ["create"], "apiGroups": ["authorization.k8s.io"], "resources": ["selfsubjectrulesreviews"]}]


def ns(name, **labels):
    return {"metadata": {"name": name, "labels": {"kubernetes.io/metadata.name": name, **labels}}}


def pod(namespace, name, ip, labels, owner=None):
    m = {"name": name, "namespace": namespace, "labels": labels}
    if owner:
        m["ownerReferences"] = [{"kind": owner[0], "name": owner[1]}]
    return {"metadata": m, "status": {"phase": "Running", "podIP": ip, "podIPs": [{"ip": ip}]}}


def netpol(namespace, name, spec):
    return {"metadata": {"namespace": namespace, "name": name}, "spec": spec}


def cluster():
    return {
        "/api/v1/namespaces": [ns("shop"), ns("monitoring"), ns("payments"), ns("kube-system")],
        "/api/v1/pods": [pod("shop", f"api-5d8f9c7b4-{i}", f"10.42.0.{10 + i}", {"app": "api", "pod-template-hash": "5d8f9c7b4"}, ("ReplicaSet", "api-5d8f9c7b4"))
                         for i in range(3)]
        + [pod("shop", "web-7c9b6d5f8-a", "10.42.0.20", {"app": "web"}, ("ReplicaSet", "web-7c9b6d5f8")),
           pod("monitoring", "prometheus-0", "10.42.1.5", {"app": "prometheus"}, ("StatefulSet", "prometheus")),
           pod("kube-system", "coredns-6f6b679f8f-x", "10.42.2.2", {"k8s-app": "kube-dns"}, ("ReplicaSet", "coredns-6f6b679f8f")),
           pod("payments", "pay-58d7c9f6b-q", "10.42.3.7", {"app": "pay"}, ("ReplicaSet", "pay-58d7c9f6b"))],
        "/api/v1/services": [{"metadata": {"namespace": "shop", "name": "api"}, "spec": {"ports": [{"port": 8080}]}}],
        "/apis/apps/v1/deployments": [{"metadata": {"namespace": n, "name": d}} for n, d in (("shop", "api"), ("shop", "web"), ("kube-system", "coredns"), ("payments", "pay"))],
        "/apis/apps/v1/statefulsets": [{"metadata": {"namespace": "monitoring", "name": "prometheus"}}],
        "/apis/apps/v1/daemonsets": [],
        "/apis/networking.k8s.io/v1/networkpolicies": [
            netpol("shop", "default-deny", {"podSelector": {}, "policyTypes": ["Ingress"]}),
            netpol("shop", "allow-from-ingress", {"podSelector": {"matchLabels": {"app": "api"}}, "ingress": [{"from": [{"namespaceSelector": {}}],
                                                                                                                  "ports": [{"protocol": "TCP", "port": 8080}]}]}),
            netpol("shop", "web-to-api", {"podSelector": {"matchLabels": {"app": "api"}}, "ingress": [{"from": [{"podSelector": {"matchLabels": {"app": "web"}}}],
                                                                                                          "ports": [{"port": 8080}]}]}),
            netpol("shop", "allow-prometheus", {"podSelector": {"matchLabels": {"app": "api"}}, "ingress": [{"from": [{
                "namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "monitoring"}}, "podSelector": {"matchLabels": {"app": "prometheus"}}}],
                "ports": [{"protocol": "TCP", "port": 9090}]}]}),
            netpol("shop", "api-egress", {"podSelector": {"matchLabels": {"app": "api"}}, "policyTypes": ["Egress"], "egress": [
                {"to": [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "kube-system"}}, "podSelector": {"matchLabels": {"k8s-app": "kube-dns"}}}],
                 "ports": [{"protocol": "UDP", "port": 53}]},
                {"to": [{"ipBlock": {"cidr": "10.68.40.0/24"}}], "ports": [{"protocol": "TCP", "port": 5432}]}]}),
        ],
    }


class Stand:
    """A stand-in API server: answers by path, checks the token, says 404 for what the cluster does not have."""

    def __init__(self, rules=None, data=None):
        self.rules = GOOD_RULES if rules is None else rules
        self.data = data or cluster()
        self.calls = []

    def __call__(self, method, url, token, cas, body=None, timeout=20, accept=""):
        path = url.split("6443", 1)[1].split("?", 1)[0]
        self.calls.append((method, path))
        if token != TOKEN:
            return 401, {}
        if method == "POST" and path.endswith("selfsubjectrulesreviews"):
            return 201, {"status": {"resourceRules": self.rules, "incomplete": False}}
        if method == "POST" and path.endswith("selfsubjectreviews"):
            return 201, {"status": {"userInfo": {"username": "system:serviceaccount:itfactory-read:itfactory-reader"}}}
        if method != "GET":
            raise AssertionError(f"only GET reads a cluster: {method} {path}")
        if path not in self.data:
            return 404, {}
        return 200, {"items": self.data[path], "metadata": {}}


@pytest.fixture
def stand(monkeypatch):
    s = Stand()
    monkeypatch.setattr(k8s, "http", s)
    return s


def add(b, name="nkp-prod", token=TOKEN):
    return b.post("/api/security/k8s", json={"name": name, "url": "https://nkp-prod-api.lab.test:6443", "ca": "", "token": token})


def test_test_it_refuses_an_account_that_does_more_than_read(admin, user, stand):
    r = admin.post("/api/security/k8s/test", json={"url": "https://nkp-prod-api.lab.test:6443", "token": TOKEN})
    t = r.json()
    assert r.status_code == 200 and t["ok"] and t["user"].endswith("itfactory-reader") and t["found"] == {"calico": False, "cilium": False, "anp": False}
    stand.rules = GOOD_RULES + [{"verbs": ["get", "list"], "apiGroups": [""], "resources": ["secrets"]}, {"verbs": ["*"], "apiGroups": ["apps"], "resources": ["*"]}]
    t = admin.post("/api/security/k8s/test", json={"url": "https://nkp-prod-api.lab.test:6443", "token": TOKEN}).json()
    assert not t["ok"] and any("read secrets" in p for p in t["problems"]) and any("may *" in p for p in t["problems"])
    r = add(admin)
    assert r.status_code == 409 and "more than read" in r.json()["error"] and not sql("SELECT count(*) FROM sec_source")[0][0]
    assert admin.post("/api/security/k8s/test", json={"url": "https://nkp-prod-api.lab.test:6443", "token": "x" * 30}).json()["error"].startswith("The cluster refused the token")
    assert admin.post("/api/security/k8s/test", json={"url": "http://nkp:6443", "token": TOKEN}).status_code == 400
    assert user.post("/api/security/k8s/test", json={"url": "https://nkp-prod-api.lab.test:6443", "token": TOKEN}).status_code == 403


def test_a_cluster_is_read_into_the_security_model(admin, user, stand):
    r = add(admin)
    assert r.status_code == 200, r.text
    src = next(x for x in r.json()["sources"] if x["kind"] == "k8s")
    assert src["account"] == "k8s-nkp-prod-read" and src["found"]["namespaces"] == 4 and src["found"]["pods"] == 7 and src["found"]["policies"] == 5
    assert src["found"]["bare"] == ["monitoring", "payments"] and r.json()["k8s"]["yaml"].startswith("apiVersion: rbac")
    assert {m for m, _p in stand.calls} == {"GET", "POST"} and all(m == "GET" for m, p in stand.calls if "review" not in p)
    acc = [a for a in admin.state()["accounts"] if a["name"] == "k8s-nkp-prod-read"]
    assert acc and acc[0].get("restricted") is not False
    assert TOKEN not in str(sql("SELECT secret FROM account_password"))  # sealed
    assert any("Kubernetes cluster added nkp-prod" in x for x in audit())
    # the map, around api
    found = admin.get("/api/security/find?q=api").json()["items"]
    api = next(x for x in found if x["kind"] == "Deployment" and x["name"] == "api")
    m = admin.get("/api/security/map", params={"ref": api["ref"]}).json()
    assert m["center"]["kind"] == "Deployment" and m["center"]["ns"] == "shop" and m["center"]["pods"] == 3
    ins = {(x["box"]["name"], tuple(x["ports"]), x["policy"]) for x in m["in"] if not x.get("else")}
    assert ("Every namespace", ("TCP 8080",), "allow-from-ingress") in ins
    assert ("web", ("TCP 8080",), "web-to-api") in ins
    assert any(x[2] == "allow-prometheus" and x[1] == ("TCP 9090",) for x in ins)
    outs = {(x["box"]["name"], tuple(x["ports"]), x["policy"]) for x in m["out"] if not x.get("else")}
    assert ("coredns", ("UDP 53",), "api-egress") in outs and ("10.68.40.0/24", ("TCP 5432",), "api-egress") in outs
    assert not any(x.get("unused") for x in m["in"] + m["out"])  # Flow logs never see pods
    e_in = next(x for x in m["in"] if x.get("else"))
    e_out = next(x for x in m["out"] if x.get("else"))
    assert e_in["state"] == "blocked-default" and "default-deny" in e_in["note"] and e_out["state"] == "blocked-default" and "api-egress" in e_out["note"]
    # web: shop's default deny for what comes in; nothing limits what goes out
    web = next(x for x in admin.get("/api/security/find?q=web").json()["items"] if x["kind"] == "Deployment")
    m = admin.get("/api/security/map", params={"ref": web["ref"]}).json()
    assert next(x for x in m["out"] if x.get("else"))["state"] == "open"
    # Only what needs me
    needs = {x["key"]: x for x in admin.get("/api/security/protections").json()["needs"]}
    assert needs["k8s-bare"]["title"] == "2 namespaces with no policy" and needs["k8s-allns"]["title"] == "1 rule open to every namespace"
    assert "pay" in [x["name"] for x in needs["k8s-nopolicy"]["refs"]]
    # Go to a namespace that no policy names: the map says nothing limits it
    pay = next(x for x in admin.get("/api/security/find?q=payments").json()["items"] if x["kind"] == "Namespace")
    m = admin.get("/api/security/map", params={"ref": pay["ref"]}).json()
    assert m["center"]["kind"] == "Namespace" and m["center"]["count"] == 1 and next(x for x in m["in"] if x.get("else"))["state"] == "open"
    # the first list: pods apart from the VMs
    m = admin.get("/api/security/map").json()
    assert not m["vms"] and m["noPolicy"] == 0 and m["k8sNoPolicy"] == 3 and m["k8s"][0]["noPolicy"] and {x["kind"] for x in m["k8s"]} >= {"Deployment", "StatefulSet"}
    # a user sees no pod: they have no owner in IT Factory
    assert not user.get("/api/security/find?q=api").json()["items"]


def test_what_changed_between_two_readings(admin, stand):
    add(admin)
    sid = next(x["id"] for x in admin.get("/api/security/sources").json()["sources"] if x["kind"] == "k8s")
    pols = stand.data["/apis/networking.k8s.io/v1/networkpolicies"]
    pols[1]["spec"]["ingress"][0]["ports"] = [{"protocol": "TCP", "port": 8443}]
    pols.append(netpol("payments", "allow-all", {"podSelector": {}, "ingress": [{}]}))
    r = admin.post(f"/api/security/sources/{sid}/read").json()
    assert r["ok"] and any("security change" in x for x in r["lines"])
    what = [(x["policy"], x["what"]) for x in r["changes"]]
    assert ("allow-from-ingress", "rule from Every namespace to app: api: TCP 8080 became TCP 8443") in what or any(p == "allow-from-ingress" and "8443" in w for p, w in what)
    assert any(p == "allow-all" and w.startswith("created") for p, w in what)
    assert any("Security rules changed" in x or "Security read now nkp-prod" in x for x in audit())
    assert admin.delete(f"/api/security/k8s/{sid}").status_code == 200 and not sql("SELECT count(*) FROM sec_workload")[0][0]


# ---------- kubeconfigs in My secrets

def cert(cn, org, issuer_key=None, days=365, ca=False):
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)] + ([x509.NameAttribute(NameOID.ORGANIZATION_NAME, org)] if org else []))
    t = dt.datetime.now(dt.timezone.utc)
    c = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(t).not_valid_after(t + dt.timedelta(days=days)).add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
         .sign(issuer_key or key, hashes.SHA256()))
    pem = c.public_bytes(serialization.Encoding.PEM)
    kp = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    return base64.b64encode(pem).decode(), base64.b64encode(kp).decode()


def kubeconfig(days=400):
    ca, _ = cert("kubernetes", "", days=3650, ca=True)
    crt, key = cert("kubernetes-admin", "system:masters", days=days)
    return {"apiVersion": "v1", "kind": "Config", "current-context": "kubernetes-admin@cka-lab",
            "clusters": [{"name": "cka-lab", "cluster": {"server": "https://cka-lab-api.lab.test:6443", "certificate-authority-data": ca}},
                         {"name": "nkp-dev", "cluster": {"server": "https://nkp-dev-api.lab.test:6443"}}],
            "users": [{"name": "kubernetes-admin", "user": {"client-certificate-data": crt, "client-key-data": key}},
                      {"name": "carol-oidc", "user": {"exec": {"apiVersion": "client.authentication.k8s.io/v1", "command": "kubectl",
                                                               "args": ["oidc-login", "get-token", "--oidc-issuer-url=https://idp.lab.test"]}}}],
            "contexts": [{"name": "kubernetes-admin@cka-lab", "context": {"cluster": "cka-lab", "user": "kubernetes-admin"}},
                         {"name": "carol@nkp-dev", "context": {"cluster": "nkp-dev", "user": "carol-oidc", "namespace": "shop"}}]}


def test_a_kubeconfig_is_kept_for_its_owner_only(user, carol, admin, monkeypatch):
    import subprocess
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("a kubeconfig's command is never run"))
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("a kubeconfig's command is never run"))
    cfg = kubeconfig(days=20)
    text = yaml.safe_dump(cfg)
    r = carol.post("/api/secrets/kubeconfig", json={"name": "cka-lab-admin", "purpose": "the day nothing else works", "text": text})
    assert r.status_code == 200, r.text
    sec = next(x for x in carol.state()["secrets"] if x["type"] == "kubeconfig")
    pub = json.loads(sec["pub"])
    assert [c["server"] for c in pub["clusters"]] == ["https://cka-lab-api.lab.test:6443", "https://nkp-dev-api.lab.test:6443"]
    assert pub["masters"] and pub["current"] == "kubernetes-admin@cka-lab" and pub["purpose"] == "the day nothing else works"
    how = {u["name"]: u for u in pub["users"]}
    assert how["kubernetes-admin"]["how"] == "certificate" and how["kubernetes-admin"]["masters"] and how["carol-oidc"]["how"] == "command"
    assert "oidc-login get-token" in how["carol-oidc"]["cmd"] and "kubelogin" in how["carol-oidc"]["words"]
    assert dt.timedelta(days=19) < dt.datetime.fromisoformat(sec["expires"]) - dt.datetime.now(dt.timezone.utc) <= dt.timedelta(days=20)
    key = cfg["users"][0]["user"]["client-key-data"]
    assert key not in sql("SELECT public FROM personal_secret")[0][0] and key not in str(sql("SELECT secret FROM personal_secret"))
    sid = sec["id"]
    hidden = carol.post(f"/api/secrets/{sid}/kubeconfig/get", json={"how": "hidden"}).json()["text"]
    assert key not in hidden and "hidden until Show the key" in hidden and "cka-lab-api.lab.test" in hidden
    full = carol.post(f"/api/secrets/{sid}/kubeconfig/get", json={"how": "download"}).json()
    assert full["text"] == text and full["name"] == "cka-lab-admin.yaml"
    one = carol.post(f"/api/secrets/{sid}/kubeconfig/get", json={"how": "context", "context": "carol@nkp-dev"}).json()
    cut = yaml.safe_load(one["text"])
    assert [x["name"] for x in cut["clusters"]] == ["nkp-dev"] and [x["name"] for x in cut["users"]] == ["carol-oidc"] and cut["current-context"] == "carol@nkp-dev"
    assert one["name"] == "cka-lab-admin-carol-nkp-dev.yaml"
    for b in (user, admin):  # seen by its owner only, admins included
        assert b.post(f"/api/secrets/{sid}/kubeconfig/get", json={"how": "hidden"}).status_code == 404
        assert not [x for x in b.state()["secrets"] if x["type"] == "kubeconfig"]
    lines = [x for x in audit() if "Kubeconfig" in x or "kubeconfig" in x]
    assert any("Kubeconfig downloaded, one context" in x for x in lines) and not any("cka-lab" in x for x in lines)
    cfg2 = kubeconfig()
    del cfg2["contexts"][1], cfg2["clusters"][1], cfg2["users"][1]
    assert carol.put(f"/api/secrets/{sid}/kubeconfig", json={"text": yaml.safe_dump(cfg2)}).status_code == 200
    assert len(json.loads(next(x for x in carol.state()["secrets"] if x["id"] == sid)["pub"])["contexts"]) == 1


def test_a_kubeconfig_is_checked_first(carol):
    for text, why in (("kind: Pod\napiVersion: v1\n", "no kind: Config"), ("{not: [yaml", "not YAML or JSON"),
                      (yaml.safe_dump({"kind": "Config", "clusters": [], "users": [], "contexts": [{"name": "x", "context": {"cluster": "gone", "user": "u"}}]}),
                       "its cluster gone is not in the file"),
                      ("kind: Config\n" + "x: " + "y" * 270_000 + "\n", "256 KB")):
        r = carol.post("/api/secrets/kubeconfig", json={"name": "x", "text": text})
        assert r.status_code == 400 and why in r.json()["error"], (why, r.text)
    j = json.dumps(kubeconfig())
    assert carol.post("/api/secrets/kubeconfig", json={"name": "as json", "text": j}).status_code == 200


# ---------- Clouds

@pytest.fixture
def no_cloud_api(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("Clouds calls no cloud API in 2.4c")
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)  # the network; the test client has a transport of its own
    import socket
    monkeypatch.setattr(socket, "create_connection", refuse)


def company(admin, **more):
    body = {"provider": "aws", "name": "aws-prod", "ids": {"account": "123456789012"}, "regions": ["eu-west-3"], "envs": ["Production"], "seen": "all",
            "console": "https://123456789012.signin.aws.amazon.com/console", **more}
    r = admin.post("/api/clouds/accounts", json=body)
    assert r.status_code == 200, r.text
    return next(x for x in r.json()["accounts"] if x["name"] == body["name"])


def test_the_companys_clouds(admin, user, no_cloud_api):
    v = admin.get("/api/clouds").json()
    assert [p["id"] for p in v["providers"]] == ["aws", "azure", "gcp", "ovh", "scaleway", "nc2"] and all(p["on"] for p in v["providers"])
    v = admin.put("/api/clouds/providers", json={"on": {"gcp": False}, "add": "Hetzner"}).json()
    assert next(p for p in v["providers"] if p["id"] == "gcp")["on"] is False and v["providers"][-1] == {"id": "hetzner", "name": "Hetzner", "how": "Typed", "on": True}
    a = company(admin)
    assert a["console"].startswith("https://") and a["state"] == "company"
    assert admin.post("/api/clouds/accounts", json={"provider": "aws", "name": "x", "ids": {}}).status_code == 400
    assert admin.post("/api/clouds/accounts", json={"provider": "aws", "name": "x", "ids": {"account": "1"}, "console": "http://x"}).status_code == 400
    company(admin, name="azure-shared", provider="azure", ids={"tenant": "4f1c", "subscription": "9b7d"}, seen="admins")
    seen = [x["name"] for x in user.get("/api/my-clouds").json()["company"]]
    assert seen == ["aws-prod"]  # admins only: not for users
    assert user.get("/api/clouds").status_code == 403
    sid = admin.post("/api/subnets", json={"name": "app-a", "cidr": "10.80.1.0/24", "envs": [], "who": "all"}).json()
    sid = next(x["id"] for x in admin.state()["subnets"] if x["cidr"] == "10.80.1.0/24")
    body = {k: v for k, v in next(x for x in admin.state()["subnets"] if x["id"] == sid).items() if k in ("name", "cidr", "gw", "vlan", "who", "envs")}
    assert admin.put(f"/api/subnets/{sid}", json={**body, "cloud": a["id"]}).status_code == 200
    assert [x["cidr"] for x in next(x for x in admin.get("/api/clouds").json()["accounts"] if x["id"] == a["id"])["subnets"]] == ["10.80.1.0/24"]
    v = admin.put(f"/api/clouds/accounts/{a['id']}/subnets", json={"subnet": sid, "on": False}).json()  # from Administration, Clouds
    assert not next(x for x in v["accounts"] if x["id"] == a["id"])["subnets"] and any(n["id"] == sid for n in v["free"])
    v = admin.put(f"/api/clouds/accounts/{a['id']}/subnets", json={"subnet": sid}).json()
    assert [n["cidr"] for n in next(x for x in v["accounts"] if x["id"] == a["id"])["subnets"]] == ["10.80.1.0/24"] and all(n["id"] != sid for n in v["free"])
    assert user.put(f"/api/clouds/accounts/{a['id']}/subnets", json={"subnet": sid, "on": False}).status_code == 403
    assert any("Cloud account added aws-prod" in x for x in audit()) and any("Cloud providers changed" in x for x in audit())


def test_my_clouds_are_mine(admin, user, carol, no_cloud_api):
    carol.post("/api/secrets", json={"kind": "password", "name": "carol-aws-ro", "value": "AKIA-and-its-secret"})
    key = next(x["id"] for x in carol.state()["secrets"] if x["name"] == "carol-aws-ro")
    r = carol.post("/api/my-clouds", json={"provider": "aws", "name": "carol-sandbox", "ids": {"account": "345678901234"}, "regions": ["eu-west-3"],
                                           "purpose": "tests of the shop app", "secrets": [key]})
    assert r.status_code == 200, r.text
    mine = r.json()["mine"][0]
    assert mine["secrets"] == [key] and mine["state"] == "personal" and mine["seen"] == "me"
    other = user.post("/api/secrets", json={"kind": "password", "name": "bob-key", "value": "x"})
    assert other.status_code == 200
    bob_key = next(x["id"] for x in user.state()["secrets"])
    assert carol.post("/api/my-clouds", json={"provider": "aws", "name": "x", "ids": {"account": "1"}, "secrets": [bob_key]}).status_code == 400
    assert carol.post("/api/my-clouds", json={"provider": "nope", "name": "x", "ids": {"account": "1"}}).status_code == 400
    v = admin.get("/api/clouds").json()
    assert v["personal"] == [{"id": mine["id"], "provider": "aws", "account": "345678901234", "owner": "carol@lab.test", "changed": v["personal"][0]["changed"],
                              "state": "personal"}]  # only that it exists (decision 9)
    assert not user.get("/api/my-clouds").json()["shared"] and not user.get("/api/my-clouds").json()["mine"]
    assert user.put(f"/api/my-clouds/{mine['id']}", json={"provider": "aws", "name": "mine now", "ids": {"account": "1"}}).status_code == 404
    assert carol.post(f"/api/my-clouds/{mine['id']}/ask").status_code == 200
    assert admin.get("/api/clouds").json()["personal"][0]["state"] == "asked"
    v = admin.post(f"/api/clouds/accounts/{mine['id']}/approve").json()
    made = next(x for x in v["accounts"] if x["id"] == mine["id"])
    assert made["state"] == "company" and made["seen"] == "admins" and made["secrets"] == [] and not carol.get("/api/my-clouds").json()["mine"]
    assert any("Cloud account made a company cloud carol-sandbox" in x for x in audit())


def test_the_map_shows_a_cloud_account_on_its_site(admin, no_cloud_api):
    from test_2_3c_map import places_body
    assert admin.put("/api/places", json=places_body({})).status_code == 200
    site = next(p for p in admin.state()["places"]["places"] if p["kind"] == "site")
    region = next(p for p in admin.state()["places"]["places"] if p["kind"] == "region")
    assert admin.post("/api/clouds/accounts", json={"provider": "aws", "name": "x", "ids": {"account": "1"}, "place": region["id"]}).status_code == 400  # a site
    company(admin, place=site["id"])
    m = admin.get(f"/api/map/site?id={site['id']}&view=logical").json()
    assert [(x["name"], x["providerName"]) for x in m["clouds"]] == [("aws-prod", "AWS")]
