"""2.2: Cluster booking with deployment, against stand-ins of the lab.

A Foundation VM, Foundation Central on a Prism Central, the image server, the new Prism Element, the BMCs (Redfish) and
the CVM (SSH) answer here as their APIs do; ZTF is the real job server of the container with a stand-in ztf command.
"""

import base64
import datetime as dt
import json
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest
from conftest import audit, sql, whole_database
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from test_2_2_free_subnets import subnet
from test_2_2_ztf import server  # noqa: F401  the job server of it-factory-ztf, with a stand-in ztf

from itfactory import deploycl, web
from itfactory.net import Refused

AOS, AHV = "nutanix_installer_package-release-7.3-x86_64.tar.gz", "AHV-DVD-x86_64-10.3.iso"
SERIAL, PC_URL = "23SM6C150087", "https://10.68.40.61:9440"
IPMI_PW, FC_PW, TYPED = "Ipmi-Lab-Passw0rd-1", "Fc-Lab-Passw0rd-2", "Typed-Ipmi-Pw-3"
WHY = "Kafka on NKP, three brokers, for the data team's tests."
SUM = "9f" * 32


def cert(cn: str) -> str:
    """A self-signed certificate, as a BMC or a new Prism Element has, expired."""
    k = ec.generate_private_key(ec.SECP256R1())
    n = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])
    c = (x509.CertificateBuilder().subject_name(n).issuer_name(n).public_key(k.public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(dt.datetime(2020, 1, 1)).not_valid_after(dt.datetime(2020, 1, 2)).sign(k, hashes.SHA256()))
    return c.public_bytes(serialization.Encoding.PEM).decode()


PEM, OTHER = cert("lab"), cert("someone-else")


def creds(auth) -> tuple[str, str]:
    if auth is None:
        return "", ""
    u, _, p = base64.b64decode(auth._auth_header.split()[1]).decode().partition(":")
    return u, p


class FakeLab:
    """Every server of the lab the deployment talks to, by host name or address."""

    def __init__(self):
        self.calls = []
        self.fc_nodes = [{"imaged_node_uuid": f"node-{p}", "node_serial": f"NS-{p}", "block_serial": SERIAL, "node_position": p, "available": True} for p in "ABCD"]
        self.fc_list = []
        self.reads = 0
        self.fail_imaging = False
        self.pe_pw = deploycl.PE_DEFAULT
        self.refuse_ipmi: set[str] = set()
        self.ipmi_pw = {}
        self.down: set[str] = set()
        self.answering: set[tuple[str, int]] = set()
        self.pems: dict[str, str] = {}
        self.ssh_calls = []
        self.ssh_fail = ""
        self.sent = {}

    def pem(self, host, port):
        if host in self.down:
            raise OSError("no route")
        return self.pems.get(host, PEM)

    def probe(self, ip, port):
        return (ip, port) in self.answering

    def ssh(self, host, user, password, command, pins, key, timeout):
        self.ssh_calls.append((host, user, password, command))
        pins.setdefault(key, "cvm-key")
        if self.ssh_fail and self.ssh_fail in command:
            return 1, "Error: something is wrong"
        if "destroy" in command:  # the nodes call home again to Foundation Central
            for n in self.fc_nodes:
                n["available"] = True
        return 0, "Success"

    def __call__(self, c, method, url, auth, body=None, headers=None):
        u = urlsplit(url)
        host, path = u.hostname, u.path + (f"?{u.query}" if u.query else "")
        self.calls.append((method, host, path, body, creds(auth)))
        user, pw = creds(auth)
        if host == "foundation01.lab.test":
            if path == "/foundation/version":
                return 200, "5.10", {}
            if path == "/foundation/enumerate_nos_packages":
                return 200, [AOS], {}
            if path == "/foundation/enumerate_hypervisor_isos":
                return 200, {"kvm": [{"filename": AHV, "supported": True}]}, {}
            if path == "/foundation/image_nodes":
                self.sent["fnd"] = body
                self.reads = 0
                if body["clusters"]:  # a new cluster: admin has its default password again
                    self.pe_pw = deploycl.PE_DEFAULT
                return 200, {"session_id": "20261216-1"}, {}
            if path.startswith("/foundation/progress"):
                self.reads += 1
                if self.fail_imaging and self.reads > 1:
                    return 200, {"aggregate_percent_complete": 40, "abort_session": False, "nodes": [{"hypervisor_ip": "10.210.0.42", "percent_complete": 40, "status": "Imaging failed",
                                                                                                    "messages": ["fatal: could not mount the ISO"]}], "clusters": []}, {}
                pct = 100 if self.reads > 1 else 45
                return 200, {"aggregate_percent_complete": pct, "abort_session": False,
                             "nodes": [{"hypervisor_ip": n["hypervisor_ip"], "percent_complete": pct, "status": "Installing"} for n in body_nodes(self.sent["fnd"])],
                             "clusters": [{"cluster_name": x["cluster_name"], "percent_complete": pct, "status": "Creating"} for x in self.sent["fnd"]["clusters"]]}, {}
        if url.startswith(PC_URL):
            if (user, pw) != ("svc-prism-rw", FC_PW):
                return 401, {}, {}
            if path == "/api/fc/v1/imaged_nodes/list":
                return 200, {"imaged_nodes": self.fc_nodes}, {}
            if path == "/api/fc/v1/imaged_clusters" and method == "POST":
                uid = f"fc-{len(self.fc_list) + 1}"
                self.fc_list.append({"imaged_cluster_uuid": uid, "cluster_name": body["cluster_name"], "body": body})
                if not body["skip_cluster_creation"]:
                    self.pe_pw = deploycl.PE_DEFAULT
                for n in self.fc_nodes:
                    if any(x["imaged_node_uuid"] == n["imaged_node_uuid"] for x in body["nodes_list"]):
                        n["available"] = False
                self.reads = 0
                return 202, {"imaged_cluster_uuid": uid}, {}
            if path == "/api/fc/v1/imaged_clusters/list":
                return 200, {"imaged_clusters": [{k: v for k, v in x.items() if k != "body"} for x in self.fc_list]}, {}
            if path.startswith("/api/fc/v1/imaged_clusters/") and method == "GET":
                self.reads += 1
                pct = 100 if self.reads > 1 else 30
                return 200, {"cluster_status": {"aggregate_percent_complete": pct, "intent_picked_up": True,
                                                "node_progress_details": [{"imaged_node_uuid": "node-A", "status": "Imaging", "percent_complete": pct}],
                                                "cluster_progress_details": [{"cluster_name": "x", "status": "Creating", "percent_complete": pct}]}}, {}
            if path.startswith("/api/fc/v1/imaged_clusters/") and method == "DELETE":
                uid = path.rsplit("/", 1)[1]
                self.fc_list = [x for x in self.fc_list if x["imaged_cluster_uuid"] != uid]
                return 200, {}, {}
        if host == "naboo.lab.test":
            if method == "HEAD":
                return (200 if path.endswith((AOS, AHV)) else 404), {}, {}
            if path.endswith(".sha256"):
                return 200, f"{SUM}  {path.rsplit('/', 1)[1][:-7]}\n", {}
            return 200, "index", {}
        if host == "10.210.0.52":  # the new Prism Element, on its VIP
            base = "/PrismGateway/services/rest"
            if path == base + "/v1/utils/change_default_system_password":
                if pw != deploycl.PE_DEFAULT or self.pe_pw != deploycl.PE_DEFAULT or body["oldPassword"] != deploycl.PE_DEFAULT:
                    return 401, {"message": "Authentication failed"}, {}
                self.pe_pw = body["newPassword"]
                return 200, {"value": True}, {}
            if pw != self.pe_pw:
                return 401, {}, {}
            if path == base + "/v1/cluster" and method == "GET":
                return 200, {"name": "bk-paris-01"}, {}
            if path == base + "/v2.0/cluster" and method == "PUT":
                self.sent["dsip"] = body
                return 200, {}, {}
            if path == base + "/v1/users/change_password":
                self.pe_pw = body["newPassword"]
                return 200, {}, {}
        if host.startswith("10.68.61."):  # the BMCs, through Redfish
            if host in self.refuse_ipmi or pw != self.ipmi_pw.get(host, IPMI_PW) or user != "ADMIN":
                return 401, {}, {}
            if path == "/redfish/v1/Systems":
                return 200, {"Members": [{"@odata.id": "/redfish/v1/Systems/1"}]}, {}
            if path == "/redfish/v1/AccountService/Accounts":
                return 200, {"Members": [{"@odata.id": "/redfish/v1/AccountService/Accounts/1"}, {"@odata.id": "/redfish/v1/AccountService/Accounts/2"}]}, {}
            if path.endswith("/Accounts/1") and method == "GET":
                return 200, {"UserName": "operator"}, {"ETag": "W/\"1\""}
            if path.endswith("/Accounts/2") and method == "GET":
                return 200, {"UserName": "ADMIN"}, {"ETag": "W/\"7\""}
            if path.endswith("/Accounts/2") and method == "PATCH":
                assert headers == {"If-Match": "W/\"7\""}
                self.ipmi_pw[host] = body["Password"]
                return 200, {}, {}
        raise AssertionError(f"{method} {url}")


def body_nodes(b):
    return b["blocks"][0]["nodes"]


def acc(admin, name, pw):
    r = admin.post("/api/accounts", json={"name": name, "desc": "lab", "passwords": {"": pw}})
    assert r.status_code == 200, r.text
    return r.json()["id"]


@pytest.fixture
def dl(admin, monkeypatch):
    fake = FakeLab()
    monkeypatch.setattr(deploycl, "INLINE", True)
    monkeypatch.setattr(deploycl, "sleep", lambda s: time.sleep(0.02))
    monkeypatch.setattr(deploycl, "_http", fake)
    monkeypatch.setattr(deploycl, "peer_pem", fake.pem)
    monkeypatch.setattr(deploycl, "probe", fake.probe)
    monkeypatch.setattr(deploycl, "ssh", fake.ssh)
    monkeypatch.setattr(deploycl, "_target", lambda url, http_ok=False: None)
    monkeypatch.setattr(web, "check_target", lambda url: None)  # the sample names are not in any DNS
    pc = admin.post("/api/components", json={"name": "pc-paris-1", "kind": "Prism Central", "ips": ["10.68.40.61"]}).json()["id"]
    sql("UPDATE element SET meta = coalesce(meta, '{}'::jsonb) || CAST(:m AS jsonb) WHERE id = :i", m=json.dumps({"prism": {"url": PC_URL}}), i=pc)
    build = subnet(admin, "build-210", "10.210.0.0/24", "210")
    ipmi = subnet(admin, "ipmi-61", "10.68.61.0/24", "61")
    ns = SimpleNamespace(fake=fake, pc=pc, build=build, ipmi=ipmi, ipmi_acc=acc(admin, "ipmi-bk-paris", IPMI_PW), fc_acc=acc(admin, "svc-prism-rw", FC_PW))
    r = admin.put("/api/deploy-settings", json={"fvm": "http://foundation01.lab.test:8000", "fc": pc, "fcAcc": ns.fc_acc, "img": "https://naboo.lab.test/nutanix/", "reg": True})
    assert r.status_code == 200, r.text
    return ns


def body(dl, **more):
    return {"name": "bk-paris-01", "where": "Paris · DC1", "model": "NX-3060-G8", "n": 3, "aos": "7.3", "ahv": "10.3", "aosFile": AOS, "ahvFile": AHV, "meth": "fnd",
            "serial": SERIAL, "subnet": dl.build, "host0": "10.210.0.41", "cvm0": "10.210.0.45", "ipmi0": "10.68.61.61", "vip": "10.210.0.52", "dsip": "10.210.0.53",
            "ipmiUser": "ADMIN", "ipmiMode": "same", "ipmiAcc": dl.ipmi_acc, "adm": "gen", "pc": dl.pc, "dns": ["10.68.40.50", "10.68.40.51"], "ntp": ["10.68.40.50"],
            "domain": "emeagso2026.local", **more}


def new_def(admin, dl, **more):
    r = admin.post("/api/cluster-defs", json=body(dl, **more))
    assert r.status_code == 200, r.text
    return r.json()["id"]


def day(n):
    return (dt.date.today() + dt.timedelta(days=n)).isoformat()


def book(b, did, start=0, end=6):
    return b.post("/api/bookings", json={"cl": [did], "start": day(start), "end": day(end), "what": "NKP (Kubernetes)", "why": WHY})


def the_def(b, did):
    return next(d for d in b.state()["book"]["deploy"]["defs"] if d["id"] == did)


def taken(admin, sid):
    return {x["ip"]: x for x in next(s for s in admin.state()["subnets"] if s["id"] == sid)["ips"]}


def run(b, bid):
    r = b.get(f"/api/bookings/{bid}/run")
    assert r.status_code == 200, r.text
    return r.json()


def steps(b, bid):
    return {s["k"]: (s["st"], s["t"]) for s in run(b, bid)["run"]["steps"]}


# ---------- the clusters that can be booked

def test_a_cluster_to_deploy_holds_its_addresses_and_who_sees_what(admin, user, dl):
    did = new_def(admin, dl)
    d = the_def(admin, did)
    assert d["st"] == "free" and d["vlan"] == "210" and [n["host"] for n in d["nodes"]] == ["10.210.0.41", "10.210.0.42", "10.210.0.43"]
    assert [n["ipmi"] for n in d["nodes"]] == ["10.68.61.61", "10.68.61.62", "10.68.61.63"] and d["meth"] == "fnd" and d["ipmiAcc"] == dl.ipmi_acc
    t = taken(admin, dl.build)
    assert t["10.210.0.52"]["host"] == "bk-paris-01" and t["10.210.0.46"]["host"] == "bk-paris-01-2-cvm" and "to deploy" in t["10.210.0.41"]["fn"]
    assert taken(admin, dl.ipmi)["10.68.61.63"]["host"] == "bk-paris-01-3"
    u = the_def(user, did)
    assert "meth" not in u and "ipmiAcc" not in u and "serial" not in u and u["vip"] == "10.210.0.52"  # users see the addresses, not the accounts
    cal = next(c for c in user.state()["book"]["clusters"] if c["id"] == did)
    assert cal["def"] and cal["on"] and "To deploy: 3 nodes NX-3060-G8" in cal["note"]
    assert user.post("/api/cluster-defs", json=body(dl, name="bk-2")).status_code == 403
    assert any(a.startswith("alice@lab.test Bookable cluster added bk-paris-01 3 nodes NX-3060-G8 (block 23SM6C150087)") for a in audit())


@pytest.mark.parametrize("more, words", [
    ({"name": "BK 01"}, "small letters"),
    ({"host0": "10.210.1.41"}, "outside build-210"),
    ({"vip": "10.210.0.42"}, "would be both"),
    ({"dsip": "10.210.0.1"}, "the gateway of build-210"),
    ({"ipmi0": "10.99.0.5"}, "in no subnet of Network"),
    ({"aosFile": "../etc/passwd"}, "file name"),
    ({"serial": "23 SM"}, "Block serial"),
    ({"ipmiMode": "node", "ipmiPer": [], "ipmiNew": ["short"]}, "8 characters"),
    ({"dns": []}, "DNS servers"),
    ({"ntp": ["not a name!"]}, "NTP servers"),
    ({"adm": "acc", "admAcc": ""}, "Password of admin"),
    ({"n": 5}, ""),
])
def test_what_is_refused_for_a_cluster_to_deploy(admin, dl, more, words):
    r = admin.post("/api/cluster-defs", json=body(dl, **more))
    assert r.status_code in (400, 409, 422) and words in r.text, r.text


def test_addresses_already_taken_and_names_already_used(admin, dl):
    assert admin.put(f"/api/subnets/{dl.build}/ips", json={"ip": "10.210.0.44", "host": "printer", "fqdn": "", "fn": "Printer", "owner": "alice@lab.test"}).status_code == 200
    r = admin.post("/api/cluster-defs", json=body(dl, n=4))
    assert r.status_code == 409 and "10.210.0.44 (AHV host of bk-paris-01-4) is taken in build-210 by printer" in r.json()["error"]
    new_def(admin, dl)
    r = admin.post("/api/cluster-defs", json=body(dl, name="bk-paris-02"))
    assert r.status_code == 409 and "taken in build-210 by bk-paris-01" in r.json()["error"]  # held by the first one
    assert admin.post("/api/cluster-defs", json=body(dl, host0="10.210.0.141", cvm0="10.210.0.145", ipmi0="10.68.61.161", vip="10.210.0.152", dsip="10.210.0.153")).status_code == 409
    admin.post("/api/components", json={"name": "bk-paris-03-2", "kind": "Node"})
    r = admin.post("/api/cluster-defs", json=body(dl, name="bk-paris-03", host0="10.210.0.141", cvm0="10.210.0.145", ipmi0="10.68.61.161", vip="10.210.0.152", dsip="10.210.0.153"))
    assert r.status_code == 409 and "already has the name" in r.json()["error"]


def test_edit_moves_the_addresses_and_typed_ipmi_passwords_become_vault_accounts(admin, dl):
    did = new_def(admin, dl)
    r = admin.put(f"/api/cluster-defs/{did}", json=body(dl, host0="10.210.0.141", cvm0="10.210.0.145", ipmiMode="node", ipmiPer=[dl.ipmi_acc, "new", "new"],
                                                        ipmiNew=["", TYPED, TYPED + "x"]))
    assert r.status_code == 200, r.text
    t = taken(admin, dl.build)
    assert "10.210.0.41" not in t and t["10.210.0.141"]["host"] == "bk-paris-01-1" and t["10.210.0.52"]["host"] == "bk-paris-01"
    accs = {a["use"]: a for a in admin.state()["accounts"]}  # 2.6h: the IPMI user, for this node
    two, three = accs["IPMI of bk-paris-01-2"], accs["IPMI of bk-paris-01-3"]
    assert two["restricted"] and two["name"] == three["name"] == the_def(admin, did)["ipmiUser"]
    assert the_def(admin, did)["ipmiPer"] == [dl.ipmi_acc, two["id"], three["id"]]
    assert TYPED not in whole_database() and TYPED not in json.dumps(admin.state())
    assert admin.delete(f"/api/cluster-defs/{did}").status_code == 200
    assert "10.210.0.141" not in taken(admin, dl.build)


# ---------- booking one

def test_booking_one_is_never_shared(admin, user, carol, dl):
    did = new_def(admin, dl)
    r = book(user, did, 2, 6)
    assert r.status_code == 200 and r.json()["st"] == "booked", r.text
    r = book(carol, did, 5, 9)
    assert r.status_code == 409 and "booked by Bob User" in r.json()["error"]
    assert book(carol, did, 7, 9).status_code == 200
    assert user.post("/api/bookings", json={"cl": [did, dl.pc], "start": day(1), "end": day(2), "what": "Other", "why": WHY}).status_code == 400
    assert the_def(user, did)["st"] == "booked"
    x = next(b for b in user.state()["book"]["list"] if b["cl"] == [did])
    assert x["dep"] == {"made": False, "ended": "", "run": {}, "running": False, "nodes": []} and x["net"] == "none"
    assert any("Cluster booked bk-paris-01" in a and "to deploy" in a for a in audit())


# ---------- deploy and end, with a Foundation VM

def test_deploy_with_a_foundation_vm_then_destroy(admin, user, carol, dl):
    did = new_def(admin, dl, ipmiRotate=True)
    bid = book(user, did, 0, 6).json()["id"]
    assert user.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 403
    dl.fake.answering.add(("10.210.0.52", 9440))
    lines = admin.post(f"/api/bookings/{bid}/deploy/check", json={"on": [True, True, True]}).json()["lines"]
    rows = {x["k"]: x for x in lines}
    assert not rows["Addresses"]["ok"] and "10.210.0.52 answers on port 9440" in rows["Addresses"]["t"]
    assert rows["Clear text"]["warn"] and rows["Foundation VM"]["t"] == "foundation01.lab.test: Foundation 5.10" and rows["Images"]["ok"]
    assert rows["Node A IPMI"]["ok"] and "ADMIN accepted" in rows["Node A IPMI"]["t"]
    dl.fake.answering.clear()
    dl.fake.refuse_ipmi.add("10.68.61.62")
    rows = {x["k"]: x for x in admin.post(f"/api/bookings/{bid}/deploy/check", json={"on": [True, True, True]}).json()["lines"]}
    assert not rows["Node B IPMI"]["ok"] and "refused ADMIN" in rows["Node B IPMI"]["t"]
    rows = {x["k"]: x for x in admin.post(f"/api/bookings/{bid}/deploy/check", json={"on": [True, False, True]}).json()["lines"]}
    assert not rows["Nodes"]["ok"] and "RF2 needs at least 3 nodes: 2 ticked" in rows["Nodes"]["t"] and "Node B IPMI" not in rows
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True, False, True]}).status_code == 400
    r = admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True, True, True]})  # B refuses: checked again, nothing sent
    assert r.status_code == 200, r.text
    x = run(admin, bid)
    assert x["run"]["state"] == "failed" and "nothing was sent" in x["run"]["text"] and "fnd" not in dl.fake.sent
    dl.fake.refuse_ipmi.clear()
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True, True, True]}).status_code == 200
    x = run(user, bid)
    assert x["run"]["state"] == "ok" and x["made"], x
    st = steps(user, bid)
    assert st["Sent"] == ("ok", "POST /foundation/image_nodes answered 200: session 20261216-1") and st["Imaging"][0] == "ok"
    assert st["admin"][0] == "ok" and st["DSIP"] == ("ok", "Data services IP 10.210.0.53 set") and st["IPMI A"][0] == "ok"
    assert st["IT Factory"][0] == "ok" and "Register it to its Prism Central by hand" in st["IT Factory"][1]
    sent = dl.fake.sent["fnd"]
    assert sent["blocks"][0]["block_id"] == SERIAL and [n["node_position"] for n in body_nodes(sent)] == ["A", "B", "C"]
    assert body_nodes(sent)[0] == {"node_position": "A", "ipmi_ip": "10.68.61.61", "ipmi_user": "ADMIN", "ipmi_password": IPMI_PW, "hypervisor_ip": "10.210.0.41",
                                   "cvm_ip": "10.210.0.45", "hypervisor_hostname": "bk-paris-01-1", "hypervisor": "kvm", "image_now": True}
    assert sent["clusters"][0] | {} == {"cluster_name": "bk-paris-01", "cluster_members": ["10.210.0.45", "10.210.0.46", "10.210.0.47"], "cluster_external_ip": "10.210.0.52",
                                        "redundancy_factor": 2, "cvm_dns_servers": "10.68.40.50,10.68.40.51", "cvm_ntp_servers": "10.68.40.50", "cluster_init_now": True}
    assert sent["nos_package"] == AOS and sent["hypervisor_iso"] == {"kvm": {"filename": AHV}} and sent["ipmi_gateway"] == "10.68.61.1" and sent["cvm_gateway"] == "10.210.0.1"
    pe_pw = dl.fake.pe_pw
    assert pe_pw != deploycl.PE_DEFAULT and len(pe_pw) == 24
    # the password: in the vault for admins, in My secrets of who booked; never in a run, Activity or the database in clear
    acc_ = next(a for a in admin.state()["accounts"] if a["use"] == "Prism Element bk-paris-01")
    assert acc_["restricted"] and acc_["name"] == "admin" and admin.post(f"/api/accounts/{acc_['id']}/reveal", json={"env": "", "how": "show"}).json()["value"] == pe_pw
    sec = next(s for s in user.state()["secrets"] if s["name"].startswith("bk-paris-01 admin"))
    assert user.post(f"/api/secrets/{sec['id']}/reveal", json={"how": "show"}).json()["value"] == pe_pw
    assert not any(s["name"].startswith("bk-paris-01 admin") for s in carol.state()["secrets"])
    everything = json.dumps(run(admin, bid)) + json.dumps(audit()) + whole_database()
    for pw in (pe_pw, IPMI_PW, *dl.fake.ipmi_pw.values()):
        assert pw not in everything
    # the IPMI passwords changed through Redfish, each in its vault account; the cluster now uses one account per node
    accs = {a["use"]: a["id"] for a in admin.state()["accounts"]}
    assert set(dl.fake.ipmi_pw) == {"10.68.61.61", "10.68.61.62", "10.68.61.63"}
    assert the_def(admin, did)["ipmiMode"] == "node" and the_def(admin, did)["ipmiPer"] == [accs[f"IPMI of bk-paris-01-{k}"] for k in (1, 2, 3)]
    # in Components and Environments, with its addresses
    els = {e["name"]: e for e in admin.state()["elements"]}
    assert els["bk-paris-01"]["kind"] == "AHV cluster" and els["bk-paris-01-2"]["kind"] == "Node" and els["bk-paris-01-3-cvm"]["kind"] == "CVM"
    assert {"10.210.0.52", "10.210.0.53"} <= set(els["bk-paris-01"]["ips"])
    assert any(s["f"].startswith("bk-paris-01") for s in admin.state()["servers"])
    assert the_def(user, did)["st"] == "ready"
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 409  # deployed: end it first
    assert user.post(f"/api/bookings/{bid}/cancel").status_code in (400, 409)
    assert carol.get(f"/api/bookings/{bid}/run").status_code == 404
    # the end: destroy, from the first CVM
    r = admin.post(f"/api/bookings/{bid}/finish", json={"how": "destroy", "typed": "bk-paris"})
    assert r.status_code == 400 and "Type bk-paris-01" in r.json()["error"]
    assert admin.post(f"/api/bookings/{bid}/finish", json={"how": "destroy", "typed": "bk-paris-01"}).status_code == 200
    x = run(admin, bid)
    assert x["run"]["state"] == "ok" and x["ended"] == "destroy" and not x["made"], x
    assert [c[3] for c in dl.fake.ssh_calls] == ['bash -lc "acli -y vm.off \'*\'"', 'bash -lc "/usr/local/nutanix/cluster/bin/cluster stop"',
                                                 'bash -lc "/usr/local/nutanix/cluster/bin/cluster destroy"']
    assert {c[:3] for c in dl.fake.ssh_calls} == {("10.210.0.45", "nutanix", deploycl.CVM_DEFAULT)}
    names = {e["name"] for e in admin.state()["elements"]}
    assert not any(n.startswith("bk-paris-01") for n in names) and "Prism Element bk-paris-01" not in {a["use"] for a in admin.state()["accounts"]}
    assert not any(s["name"].startswith("bk-paris-01 admin") for s in user.state()["secrets"])
    t = taken(admin, dl.build)
    assert t["10.210.0.52"]["host"] == "bk-paris-01" and "to deploy" in t["10.210.0.52"]["fn"]
    assert the_def(admin, did)["st"] == "free"
    assert book(user, did, 1, 3).status_code == 200  # free again from tomorrow: the destroyed booking ended today
    acts = audit()
    for words in ("Cluster deployment started bk-paris-01 for Bob User, nodes A, B, C, with Foundation VM", "Cluster deployment failed bk-paris-01",
                  "Cluster deployed bk-paris-01 bk-paris-01 at 10.210.0.52, 3 nodes", "Cluster created bk-paris-01", "Cluster destroyed bk-paris-01",
                  "Cluster booking end started bk-paris-01 Bob User: the cluster destroyed", "Component deleted bk-paris-01"):
        assert any(words in a for a in acts), words


def test_reimage_with_a_foundation_vm_and_keep(admin, user, dl):
    did = new_def(admin, dl)
    bid = book(user, did).json()["id"]
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 200
    assert run(admin, bid)["run"]["state"] == "ok"
    assert admin.post(f"/api/bookings/{bid}/finish", json={"how": "reimage", "typed": "bk-paris-01"}).status_code == 200
    x = run(admin, bid)
    assert x["run"]["state"] == "ok" and x["ended"] == "reimage" and "re-imaged" in x["run"]["text"]
    assert dl.fake.sent["fnd"]["clusters"] == [] and not dl.fake.ssh_calls  # imaging only, through IPMI: no destroy needed
    # keep: a new admin password, the booking over, offered no more
    bid = book(user, did, 1, 4).json()["id"]
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 200
    assert run(admin, bid)["run"]["state"] == "ok"
    first = dl.fake.pe_pw
    assert admin.post(f"/api/bookings/{bid}/finish", json={"how": "keep"}).status_code == 200
    x = run(admin, bid)
    assert x["run"]["state"] == "ok" and x["ended"] == "keep" and dl.fake.pe_pw not in (first, deploycl.PE_DEFAULT)
    acc_ = next(a for a in admin.state()["accounts"] if a["use"] == "Prism Element bk-paris-01")
    assert admin.post(f"/api/accounts/{acc_['id']}/reveal", json={"env": "", "how": "show"}).json()["value"] == dl.fake.pe_pw
    assert not any(s["name"].startswith("bk-paris-01 admin") for s in user.state()["secrets"])
    d = the_def(user, did)
    assert d["st"] == "kept" and any(e["name"] == "bk-paris-01" for e in admin.state()["elements"])
    assert book(user, did, 8, 9).status_code == 400
    assert admin.put(f"/api/cluster-defs/{did}", json=body(dl)).status_code == 409
    assert admin.delete(f"/api/cluster-defs/{did}").status_code == 200
    assert taken(admin, dl.build)["10.210.0.52"]["host"] == "bk-paris-01"  # the addresses are the kept cluster's now


def test_a_failed_imaging_and_a_changed_certificate(admin, user, dl):
    did = new_def(admin, dl)
    bid = book(user, did).json()["id"]
    dl.fake.fail_imaging = True
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 200
    x = run(admin, bid)
    assert x["run"]["state"] == "failed" and "The imaging: 40%" in x["run"]["text"] and "could not mount the ISO" in x["run"]["text"] and not x["made"]
    assert the_def(admin, did)["st"] == "failed"
    dl.fake.fail_imaging = False
    dl.fake.pems["10.68.61.61"] = OTHER  # the BMC of node A shows another certificate than the one first seen
    rows = {x["k"]: x for x in admin.post(f"/api/bookings/{bid}/deploy/check", json={"on": [True] * 3}).json()["lines"]}
    assert not rows["Node A IPMI"]["ok"] and "not the one first seen" in rows["Node A IPMI"]["t"]
    dl.fake.pems.clear()
    dl.fake.down.add("10.68.61.62")
    rows = {x["k"]: x for x in admin.post(f"/api/bookings/{bid}/deploy/check", json={"on": [True] * 3}).json()["lines"]}
    assert "does not answer" in rows["Node B IPMI"]["t"] and "untick it" in rows["Node B IPMI"]["t"]


# ---------- Foundation Central

def test_foundation_central_then_reimage(admin, user, dl):
    did = new_def(admin, dl, meth="fc")
    bid = book(user, did).json()["id"]
    dl.fake.fc_nodes[1]["available"] = False
    rows = {x["k"]: x for x in admin.post(f"/api/bookings/{bid}/deploy/check", json={"on": [True] * 3}).json()["lines"]}
    assert not rows["Node B in Foundation Central"]["ok"] and "not available" in rows["Node B in Foundation Central"]["t"]
    assert rows["Foundation Central"]["t"].startswith("pc-paris-1: POST /api/fc/v1/imaged_nodes/list answers, 4 nodes known; svc-prism-rw accepted")
    assert rows["Images"]["ok"] and "SHA-256 read" in rows["Images"]["t"]
    dl.fake.fc_nodes[1]["available"] = True
    dl.fake.refuse_ipmi.add("10.68.61.62")  # Foundation Central images without IPMI: only a warning
    rows = {x["k"]: x for x in admin.post(f"/api/bookings/{bid}/deploy/check", json={"on": [True] * 3}).json()["lines"]}
    assert rows["Node B IPMI"]["ok"] and rows["Node B IPMI"]["warn"] and "does not use IPMI" in rows["Node B IPMI"]["t"]
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 200
    x = run(admin, bid)
    assert x["run"]["state"] == "ok", x
    sent = dl.fake.fc_list[0]["body"]
    assert sent["cluster_name"] == "bk-paris-01" and not sent["skip_cluster_creation"] and sent["cluster_size"] == 3 and sent["cluster_external_ip"] == "10.210.0.52"
    assert sent["aos_package_url"] == "https://naboo.lab.test/nutanix/" + AOS and sent["aos_package_sha256sum"] == SUM
    assert sent["hypervisor_isos"] == [{"hypervisor_type": "kvm", "url": "https://naboo.lab.test/nutanix/" + AHV, "sha256sum": SUM}]
    assert [n["imaged_node_uuid"] for n in sent["nodes_list"]] == ["node-A", "node-B", "node-C"] and "ipmi_ip" not in sent["nodes_list"][0]
    assert sent["common_network_settings"]["cvm_dns_servers"] == ["10.68.40.50", "10.68.40.51"]
    assert admin.post(f"/api/bookings/{bid}/finish", json={"how": "reimage", "typed": "bk-paris-01"}).status_code == 200
    x = run(admin, bid)
    assert x["run"]["state"] == "ok" and x["ended"] == "reimage", x
    assert any("cluster destroy" in c[3] for c in dl.fake.ssh_calls)
    again = [x for x in dl.fake.calls if x[0] == "POST" and x[2] == "/api/fc/v1/imaged_clusters"]
    assert len(again) == 2 and again[1][3]["skip_cluster_creation"] and "cluster_external_ip" not in again[1][3]
    assert dl.fake.fc_list == []  # both entries of Foundation Central removed; never the cluster through it
    assert the_def(admin, did)["st"] == "free"


def test_a_destroy_that_fails_keeps_everything(admin, user, dl):
    did = new_def(admin, dl, meth="fc")
    bid = book(user, did).json()["id"]
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 200
    dl.fake.ssh_fail = "cluster stop"
    assert admin.post(f"/api/bookings/{bid}/finish", json={"how": "destroy", "typed": "bk-paris-01"}).status_code == 200
    x = run(admin, bid)
    assert x["run"]["state"] == "failed" and "cluster stop failed on 10.210.0.45" in x["run"]["text"] and x["made"]
    assert any(e["name"] == "bk-paris-01" for e in admin.state()["elements"]) and the_def(admin, did)["st"] == "ready"


# ---------- ZTF

def test_zero_touch_framework_with_registration(admin, user, dl, server):  # noqa: F811
    did = new_def(admin, dl, meth="ztf")
    bid = book(user, did).json()["id"]
    rows = {x["k"]: x for x in admin.post(f"/api/bookings/{bid}/deploy/check", json={"on": [True] * 3}).json()["lines"]}
    assert rows["ZTF"]["ok"] and "ztf, version 2.1.1" in rows["ZTF"]["t"] and rows["Registration"]["t"] == "Then registered to pc-paris-1"
    dl.fake.fc_list.append({"imaged_cluster_uuid": "ztf-made", "cluster_name": "bk-paris-01"})  # what ZTF makes in Foundation Central
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 200
    x = run(admin, bid)
    assert x["run"]["state"] == "ok", x
    st = steps(admin, bid)
    assert st["ztf plan"][0] == "ok" and st["ztf apply"][0] == "ok" and "job " in st["ztf apply"][1]
    assert FC_PW not in json.dumps(x)
    assert any(e["name"] == "bk-paris-01" for e in admin.state()["elements"])
    assert (server / "state" / "bk-paris-01" / "state.yml").exists() and (server / "state" / "bk-paris-01-reg").exists()
    assert admin.post(f"/api/bookings/{bid}/finish", json={"how": "destroy", "typed": "bk-paris-01"}).status_code == 200
    assert run(admin, bid)["run"]["state"] == "ok"
    assert not (server / "state" / "bk-paris-01").exists() and not (server / "state" / "bk-paris-01-reg").exists()  # the next deployment starts from nothing
    assert not any(x["imaged_cluster_uuid"] == "ztf-made" for x in dl.fake.fc_list)


def test_the_input_files_of_ztf(admin, dl):
    did = new_def(admin, dl, meth="ztf")
    from itfactory import db
    from itfactory.tables import ClusterDef, Subnet
    with db.session() as s:
        d = s.get(ClusterDef, did)
        sel = deploycl.nodes(d)
        found = {n["node_position"]: n for n in dl.fake.fc_nodes}
        text = deploycl.ztf_input(d, sel, s.get(Subnet, dl.build), found, "10.68.40.61", "svc-prism-rw", "https://naboo.lab.test/nutanix/", {"aos": SUM})
        reg = deploycl.ztf_register(d, "10.68.40.61", "svc-prism-rw")
    doc = json.loads(text.split("\n", 1)[1])
    lab = doc["domains"]["lab"]
    assert lab["password"] == "{var.pc_password}" and lab["host"] == "10.68.40.61"
    res = lab["resources"]["fc_v1_imaging"]["bk_paris_01"]["body"]
    assert res["cluster_name"] == "bk-paris-01" and not res["skip_cluster_creation"] and [n["node_serial"] for n in res["nodes_list"]] == ["NS-A", "NS-B", "NS-C"]
    assert res["imaging_parameters"] == {"aos_package_url": "https://naboo.lab.test/nutanix/" + AOS, "aos_package_sha256sum": SUM}
    op = json.loads(reg.split("\n", 1)[1])["domains"]["lab"]["resources"]["domain_manager"]["register_bk_paris_01"]["operations"][0]
    assert op["type"] == "register" and op["body"]["remoteCluster"]["remoteCluster"]["credentials"]["authentication"]["password"] == "{var.pe_password}"


# ---------- pieces

def test_pinned_certificates_and_the_foundation_address():
    pins = {}
    import itfactory.deploycl as m
    old = m.peer_pem
    try:
        m.peer_pem = lambda h, p: PEM
        with m.pinned_client("10.0.0.9", 443, pins, "k", "a BMC"):
            pass
        assert pins["k"] == m.fingerprint(PEM)
        m.peer_pem = lambda h, p: OTHER
        with pytest.raises(Refused, match="not the one first seen"):
            m.pinned_client("10.0.0.9", 443, pins, "k", "a BMC")
    finally:
        m.peer_pem = old
    with pytest.raises(Refused, match="may call"):
        deploycl._target("http://127.0.0.1:8000", http_ok=True)
    with pytest.raises(Refused, match="https"):
        deploycl._target("http://naboo.lab.test/nutanix/")
    pw = deploycl.new_password()
    assert len(pw) == 24 and any(c.isupper() for c in pw) and any(c.islower() for c in pw) and any(c.isdigit() for c in pw) and not set(pw) & set("'\"$`\\ #:{}")


def test_settings_are_checked(admin, dl):
    for body_, words in [({"fvm": "foundation01"}, "Foundation VM"), ({"img": "http://naboo.lab.test/nutanix/"}, "Images"), ({"img": "https://naboo.lab.test/x"}, "ends with /"),
                         ({"fc": dl.build}, "Prism Central")]:
        r = admin.put("/api/deploy-settings", json=body_)
        assert r.status_code == 400 and words in r.json()["error"], (body_, r.text)
    lines = {x["k"]: x for x in admin.post("/api/deploy-settings/check").json()["lines"]}
    assert lines["Foundation VM"]["ok"] and lines["Foundation Central"]["ok"] and lines["Images"]["ok"] and lines["ZTF"]["warn"]
    assert admin.state()["book"]["deploy"]["cfg"]["fvm"] == "http://foundation01.lab.test:8000"
    assert any("Cluster deployment settings changed" in a for a in audit())


def test_a_run_stopped_by_a_restart_says_so(admin, user, dl, monkeypatch):
    did = new_def(admin, dl)
    bid = book(user, did).json()["id"]
    monkeypatch.setattr(deploycl, "deploy", lambda *a: None)  # started, then IT Factory stops before the thread runs
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 200
    assert run(admin, bid)["running"]
    assert admin.post(f"/api/bookings/{bid}/deploy", json={"on": [True] * 3}).status_code == 409
    from itfactory import db
    from itfactory.tables import Booking
    with db.session() as s:  # 2.3: a run of 2.2 has no task; it still counts as stopped after STALE (test_2_3_tasks has the 2.3 case)
        b = s.get(Booking, bid)
        dep = deploycl.dep_of(b)
        dep["runs"][-1].pop("task")
        b.dep = json.dumps(dep)
        s.commit()
    monkeypatch.setattr(deploycl, "STALE", 0)
    x = run(admin, bid)
    assert not x["running"] and x["run"]["state"] == "stopped" and "restarted" in x["run"]["text"]
