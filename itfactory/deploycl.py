"""2.2: Cluster booking with deployment. Deploy a bookable cluster for its booking, then end the booking.

Each bookable cluster (Administration, Cluster deployment) uses one of three methods:

- fnd, a Foundation VM: POST /foundation/image_nodes (the block, its nodes with their IPMI, the cluster), then
  GET /foundation/progress?session_id= every 30 s. Foundation 5.x answers in http on port 8000: the IPMI passwords
  then cross the lab network in clear, and Check before running says so.
- fc, the Foundation Central API of a Prism Central (/api/fc/v1, basic auth): POST imaged_nodes/list for the nodes it
  knows (by block serial and position, available), POST imaged_clusters (image_now on each node, the cluster), then
  GET imaged_clusters/<uuid> every 30 s. Foundation Central images without IPMI: the nodes call home to it.
- ztf, the Zero Touch Framework in the container it-factory-ztf: an input.yml with one fc_v1_imaging resource (image
  the nodes and create the cluster through the same Foundation Central), ztf plan then ztf apply; then, when asked, a
  second job registers the cluster to its Prism Central (the register operation of domain_manager). ZTF 2.1.1 cannot
  destroy a cluster: fc_v1_imaging has no delete. So the end of a booking goes through a CVM for every method.

After the cluster is created, for every method: Prism Element answers on its virtual IP (its self-signed certificate
is kept as first seen, and every later call checks it); the default password of admin is changed
(POST /PrismGateway/services/rest/v1/utils/change_default_system_password); the new password goes into the vault as
admin · Prism Element <cluster> (admins only) and into My secrets of the person who booked; the data services IP is set; optionally a
new IPMI password on each node, through Redfish, kept in the vault for IPMI of <node>; then the cluster is added to
Components and Environments.

End of a booking: keep it (a new admin password, and it is offered no more), destroy the cluster from its first CVM
over SSH (acli vm.off, cluster stop, cluster destroy), or re-image it (Foundation VM: imaging only, which wipes the
nodes through IPMI; Foundation Central and ZTF: destroy first, then imaging only through Foundation Central once the
nodes are back in it).

Passwords are read from the vault when a run starts, kept in memory for that run only, and masked in every result.
"""

import base64
import hashlib
import ipaddress
import json
import re
import secrets
import socket
import ssl
import threading
import time
from urllib.parse import urlsplit

import httpx
from sqlalchemy import select
from sqlalchemy.orm import object_session

from . import accfor, automation, crypto, db, net, tasks, web, ztf
from .core import get_setting, record
from .net import Refused
from .tables import Account, AccountPassword, Booking, ClusterDef, Element, IpAddress, PersonalSecret, Server, Subnet, new_id, now

INLINE = False  # tests: in the request instead of a thread
sleep = time.sleep  # tests replace it
POLL = 30  # seconds between two readings of a progress
SETTING = "deploy"
DEFAULT = {"fvm": "", "fc": "", "fcAcc": "", "img": "", "reg": False}
METHODS = {"fnd": "Foundation VM", "fc": "Foundation Central API", "ztf": "Zero Touch Framework"}
PE_DEFAULT = "Nutanix/4u"  # admin of Prism Element right after the cluster is created
CVM_DEFAULT = "nutanix/4u"  # the user nutanix of a CVM after imaging
IMAGING_MAX = 5 * 3600  # imaging and creating a cluster takes one to two hours
PE_WAIT = 30 * 60  # Prism Element answers on its virtual IP some minutes after the cluster is created
BACK_WAIT = 60 * 60  # after a destroy, the nodes call home to Foundation Central again
STALE = 15 * 60  # a run that wrote nothing for that long was stopped by a restart of IT Factory
NO_CHECK_TIME = 0x200000  # OpenSSL X509_V_FLAG_NO_CHECK_TIME: a pinned certificate may have expired
MASK = "••••••"
TIMEOUT = 30
_lock = threading.Lock()


# ---------- the parts of a bookable cluster

def _ip(n: int) -> str:
    return str(ipaddress.IPv4Address(n))


def nodes(d: ClusterDef) -> list[dict]:
    """Its nodes: place, position in the block, name, and the addresses of IPMI, host and CVM (the next ones for each node)."""
    h, c, i = net.num(d.host0), net.num(d.cvm0), net.num(d.ipmi0)
    return [{"i": k, "pos": "ABCD"[k], "name": f"{d.name}-{k + 1}", "host": _ip(h + k), "cvm": _ip(c + k), "ipmi": _ip(i + k)} for k in range(d.n)]


def addresses(d: ClusterDef) -> list[tuple[str, str, str]]:
    """(address, name of the part, role) of everything it holds in Network."""
    out = [(d.vip, d.name, "Cluster virtual IP"), (d.dsip, d.name, "Data services IP")]
    for x in nodes(d):
        out += [(x["host"], x["name"], "AHV host"), (x["cvm"], x["name"] + "-cvm", "CVM"), (x["ipmi"], x["name"], "IPMI")]
    return out


def subnet_of(subnets: list[Subnet], ip: str) -> Subnet | None:
    """The subnet of Network that holds this address, if any."""
    n = net.num(ip)
    return next((x for x in subnets if x.lo <= n <= x.hi), None)


def mask_of(x: Subnet) -> str:
    """The netmask of a subnet, such as 255.255.255.0."""
    return str(ipaddress.ip_network(x.cidr).netmask)


def hold(s, d: ClusterDef, who: str) -> None:
    """Hold its addresses in Network under the names of its parts, so that nobody takes them while it is not deployed."""
    subs = list(s.scalars(select(Subnet)))
    for ip, host, role in addresses(d):
        x = subnet_of(subs, ip)
        if x:
            s.merge(IpAddress(subnet_id=x.id, ip=ip, host=host[:63], fqdn="", fn=f"{role}, {d.name} (to deploy)"[:60], owner=who))


def release(s, d: ClusterDef) -> None:
    """Free what hold() took. An address someone else wrote under another name stays."""
    names = {h for _, h, _ in addresses(d)}
    for ip, _, _ in addresses(d):
        for row in s.scalars(select(IpAddress).where(IpAddress.ip == ip)):
            if row.host in names:
                s.delete(row)


def settings(s) -> dict:
    """The methods: Foundation VM, Foundation Central and its account, the images, and whether ZTF registers the clusters."""
    return {**DEFAULT, **get_setting(s, SETTING, DEFAULT)}


def secret(s, acc_id: str, what: str) -> tuple[str, str]:
    """(name, password) of a vault account; refused when it is gone or needs an approval to open."""
    return automation._account(s, {"acc": acc_id, "env": "", "name": what})


def ipmi_accounts(d: ClusterDef) -> list[str]:
    """The vault account of each node's IPMI."""
    return [d.ipmi_acc] * d.n if d.ipmi_mode == "same" else [(d.ipmi_per + [""] * d.n)[k] for k in range(d.n)]


def new_password() -> str:
    """24 characters, with each kind Prism Element asks for, and no character a shell or a YAML file could misread."""
    pools = ["ABCDEFGHJKLMNPQRSTUVWXYZ", "abcdefghijkmnopqrstuvwxyz", "23456789", "-_.+"]
    chars = [secrets.choice(p) for p in pools] + [secrets.choice("".join(pools)) for _ in range(20)]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


# ---------- calls (the tests replace _http, peer_pem, probe and ssh with stand-ins)

def _http(c: httpx.Client, method: str, url: str, auth, body: dict | None = None, headers: dict | None = None) -> tuple[int, object, dict]:
    """One call: (status, JSON answer or text, headers)."""
    r = c.request(method, url, auth=auth, json=body, headers={"Accept": "application/json", **(headers or {})})
    try:
        doc = r.json() if r.content else {}
    except ValueError:
        doc = r.text[:2000]
    return r.status_code, doc, dict(r.headers)


def peer_pem(host: str, port: int) -> str:
    """The certificate a server shows, unchecked: it is checked against the one first seen."""
    return ssl.get_server_certificate((host, port), timeout=10)


def probe(ip: str, port: int) -> bool:
    """Does something answer on this address and port (two seconds)?"""
    try:
        with socket.create_connection((ip, port), timeout=2):
            return True
    except OSError:
        return False


def fingerprint(pem: str) -> str:
    """SHA-256 of a certificate, in hex."""
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()


def pinned(pem: str) -> ssl.SSLContext:
    """Trust this one certificate and nothing else: a self-signed one of a BMC or of a new Prism Element, even expired.

    The address is the one IT Factory chose, so the name in the certificate is not checked; the certificate itself is.
    """
    ctx = ssl.create_default_context(cadata=pem)
    ctx.check_hostname = False
    ctx.verify_flags = ssl.VERIFY_X509_PARTIAL_CHAIN | NO_CHECK_TIME
    return ctx


def pinned_client(host: str, port: int, pins: dict, key: str, what: str, timeout: float = TIMEOUT) -> httpx.Client:
    """A client that trusts only the certificate first seen for this key; the first time, it keeps the one shown now."""
    try:
        pem = peer_pem(host, port)
    except (OSError, ssl.SSLError, ValueError):
        raise Refused(f"{what} ({host}) does not answer on port {port}.") from None
    fp = fingerprint(pem)
    if pins.get(key) and pins[key] != fp:
        raise Refused(f"The certificate of {what} ({host}) is not the one first seen (SHA-256 {pins[key][:16]}…, now {fp[:16]}…). "
                      "If it was replaced on purpose, save the cluster again in Cluster deployment: the old certificates are forgotten.")
    pins[key] = fp
    try:
        return httpx.Client(verify=pinned(pem), timeout=timeout, follow_redirects=False, trust_env=False)
    except ssl.SSLError:
        raise Refused(f"The certificate of {what} ({host}) cannot be used: its key or its algorithm is too old.") from None


def _target(url: str, http_ok: bool = False) -> None:
    """Only https, except for the Foundation VM (Foundation 5.x has no https), and never an address of this server itself."""
    parts = urlsplit(url)
    if parts.scheme == "https" or not http_ok:
        web.check_target(url)
        return
    if parts.scheme != "http" or not parts.hostname:
        raise Refused("Give the address of the Foundation VM, such as http://foundation01.emeagso2026.local:8000.")
    try:
        found = {i[4][0] for i in socket.getaddrinfo(parts.hostname, parts.port or 80, proto=socket.IPPROTO_TCP)}
    except (socket.gaierror, UnicodeError):
        raise Refused(f"The name {parts.hostname} is unknown to the DNS.") from None
    for a in found:
        ip = ipaddress.ip_address(a.partition("%")[0])
        if ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast:
            raise Refused(f"{parts.hostname} is not an address that IT Factory may call.")


def _hide(text: str, words: list[str]) -> str:
    for w in sorted({w for w in words if w and len(w) >= 4}, key=len, reverse=True):
        text = text.replace(w, MASK)
    return text


def _msgs(x: dict) -> str:
    """The last message of a node or a cluster in a progress, from Foundation or Foundation Central."""
    for k in ("message_list", "message_lists", "messages"):
        v = x.get(k)
        if isinstance(v, list) and v:
            return str(v[-1])[:200]
    return ""


def _failed(status: str) -> bool:
    return bool(re.search(r"fail|fatal|error|abort", status or "", re.I))


# ---------- SSH, to destroy a cluster from one of its CVMs

class _Pin:
    """paramiko: accept the host key the first time, and only that one later."""

    def __init__(self, pins: dict, key: str):
        self.pins, self.key = pins, key

    def missing_host_key(self, client, hostname, key):
        fp = hashlib.sha256(key.asbytes()).hexdigest()
        if self.pins.get(self.key) and self.pins[self.key] != fp:
            raise Refused(f"The SSH key of {hostname} is not the one first seen.")
        self.pins[self.key] = fp


PROMPTS = [(re.compile(r"I agree", re.I), "I agree"), (re.compile(r"\(\s*y\s*/\s*\[?n\]?\s*\)|\[\s*y\s*/\s*n\s*\]|\(yes/no\)", re.I), "Y")]


def ssh(host: str, user: str, password: str, command: str, pins: dict, key: str, timeout: float) -> tuple[int, str]:
    """Run one command with a terminal, answering its questions (I agree, Y): (exit code, what it printed)."""
    import paramiko

    cl = paramiko.SSHClient()
    cl.set_missing_host_key_policy(_Pin(pins, key))
    try:
        cl.connect(host, username=user, password=password, timeout=15, banner_timeout=15, auth_timeout=15, allow_agent=False, look_for_keys=False)
        chan = cl.get_transport().open_session()
        chan.get_pty(width=200)
        chan.exec_command(command)
        out, seen, start = "", 0, time.time()
        while not chan.exit_status_ready() or chan.recv_ready():
            if chan.recv_ready():
                out += chan.recv(65536).decode(errors="replace")
                tail = out[seen:]
                if tail and not tail.endswith("\n"):  # a question waits on its line
                    for rx, answer in PROMPTS:
                        if rx.search(tail[-300:]):
                            chan.send(answer + "\n")
                            seen = len(out)
                            break
            elif time.time() - start > timeout:
                chan.close()
                return 124, out[-4000:] + f"\nStopped after {int(timeout // 60)} minutes."
            else:
                time.sleep(0.1)
        return chan.recv_exit_status(), out[-4000:]
    except paramiko.AuthenticationException:
        raise Refused(f"{host} refused the user {user} or its password.") from None
    except (paramiko.SSHException, OSError) as e:
        raise Refused(f"{host} cannot be reached over SSH: {type(e).__name__}.") from None
    finally:
        cl.close()


# ---------- what is sent

def foundation_body(d: ClusterDef, sel: list[dict], sub: Subnet, isub: Subnet, ipmi_pw: list[str], cluster: bool = True) -> dict:
    """POST /foundation/image_nodes: one block, its nodes with their own IPMI password, and the cluster unless imaging only."""
    gw, mask = sub.gw, mask_of(sub)
    body = {
        "ipmi_user": d.ipmi_user, "ipmi_netmask": mask_of(isub), "ipmi_gateway": isub.gw,
        "hypervisor_netmask": mask, "hypervisor_gateway": gw, "cvm_netmask": mask, "cvm_gateway": gw,
        "hypervisor_nameserver": (d.dns or [""])[0], "nos_package": d.aos_file, "hypervisor_iso": {"kvm": {"filename": d.ahv_file}},
        "blocks": [{"block_id": d.serial, "nodes": [{"node_position": x["pos"], "ipmi_ip": x["ipmi"], "ipmi_user": d.ipmi_user, "ipmi_password": ipmi_pw[x["i"]],
                                                     "hypervisor_ip": x["host"], "cvm_ip": x["cvm"], "hypervisor_hostname": x["name"], "hypervisor": "kvm",
                                                     "image_now": True} for x in sel]}],
        "clusters": [],
    }
    if cluster:
        body["clusters"] = [{"cluster_name": d.name, "cluster_members": [x["cvm"] for x in sel], "cluster_external_ip": d.vip, "redundancy_factor": d.rf,
                             "cvm_dns_servers": ",".join(d.dns), "cvm_ntp_servers": ",".join(d.ntp), "cluster_init_now": True}]
    return body


def fc_body(d: ClusterDef, sel: list[dict], sub: Subnet, found: dict, img: str, sums: dict, cluster: bool = True) -> dict:
    """POST /api/fc/v1/imaged_clusters: the nodes Foundation Central knows, the images of the lab, and the cluster unless imaging only."""
    gw, mask = sub.gw, mask_of(sub)
    body = {
        "cluster_name": d.name if cluster else f"{d.name}-reimage", "skip_cluster_creation": not cluster, "timezone": "UTC",
        "aos_package_url": img + d.aos_file,
        "hypervisor_isos": [{"hypervisor_type": "kvm", "url": img + d.ahv_file, **({"sha256sum": sums["ahv"]} if sums.get("ahv") else {})}],
        "common_network_settings": {"cvm_dns_servers": list(d.dns), "hypervisor_dns_servers": list(d.dns), "cvm_ntp_servers": list(d.ntp), "hypervisor_ntp_servers": list(d.ntp)},
        "nodes_list": [{"imaged_node_uuid": found[x["pos"]]["imaged_node_uuid"], "image_now": True, "hypervisor_type": "kvm", "hypervisor_hostname": x["name"],
                        "hypervisor_ip": x["host"], "hypervisor_netmask": mask, "hypervisor_gateway": gw, "cvm_ip": x["cvm"], "cvm_netmask": mask, "cvm_gateway": gw,
                        "use_existing_network_settings": False, "node_role": "hyperconverged"} for x in sel],
    }
    if sums.get("aos"):
        body["aos_package_sha256sum"] = sums["aos"]
    if cluster:
        body |= {"cluster_size": len(sel), "cluster_external_ip": d.vip, "redundancy_factor": d.rf}
    return body


def ztf_input(d: ClusterDef, sel: list[dict], sub: Subnet, found: dict, pc_host: str, pc_user: str, img: str, sums: dict) -> str:
    """input.yml for ztf: one domain (the Prism Central of Foundation Central) and one fc_v1_imaging resource.

    Written as JSON, which is valid YAML: no YAML library is needed and nothing can be misread. Passwords are named only.
    """
    gw, mask = sub.gw, mask_of(sub)
    res = {
        "cluster_name": d.name, "skip_cluster_creation": False, "cluster_size": len(sel), "cluster_external_ip": d.vip, "redundancy_factor": d.rf,
        "timezone": "UTC",
        "imaging_parameters": {"aos_package_url": img + d.aos_file, **({"aos_package_sha256sum": sums["aos"]} if sums.get("aos") else {})},
        "hypervisor_isos": [{"hypervisor_type": "kvm", "url": img + d.ahv_file, **({"sha256sum": sums["ahv"]} if sums.get("ahv") else {})}],
        "network_settings": {"cvm_dns_servers": list(d.dns), "hypervisor_dns_servers": list(d.dns), "cvm_ntp_servers": list(d.ntp), "hypervisor_ntp_servers": list(d.ntp)},
        "nodes_list": [{"node_serial": found[x["pos"]].get("node_serial", ""), "hypervisor_hostname": x["name"], "hypervisor_ip": x["host"], "hypervisor_netmask": mask,
                        "hypervisor_gateway": gw, "cvm_ip": x["cvm"], "cvm_netmask": mask, "cvm_gateway": gw} for x in sel],
    }
    doc = {"domains": {"lab": {"host": pc_host, "username": pc_user, "password": "{var.pc_password}",
                               "resources": {"fc_v1_imaging": {d.name.replace("-", "_"): {"body": res}}}}}}
    return f"# input.yml written by IT Factory for {d.name}: ZTF images the nodes and creates the cluster through Foundation Central\n" + json.dumps(doc, indent=2) + "\n"


def ztf_register(d: ClusterDef, pc_host: str, pc_user: str) -> str:
    """input.yml for the second job: register the new cluster to its Prism Central (beta in ZTF 2.1.1: operations)."""
    body = {"remoteCluster": {"$objectType": "prism.v4.management.AOSRemoteClusterSpec",
                              "remoteCluster": {"address": {"ipv4": {"value": d.vip}},
                                                "credentials": {"authentication": {"username": "admin", "password": "{var.pe_password}"}}}}}
    doc = {"domains": {"lab": {"host": pc_host, "username": pc_user, "password": "{var.pc_password}",
                               "data": {"domain_manager": {"this_pc": {}}},
                               "resources": {"domain_manager": {"register_" + d.name.replace("-", "_"): {
                                   "operations": [{"type": "register", "params": {"extId": "{data.domain_manager.this_pc.data.0.extId}"}, "body": body}]}}}}}}
    return f"# input.yml written by IT Factory: register {d.name} to its Prism Central\n" + json.dumps(doc, indent=2) + "\n"


# ---------- the runs, kept with the booking

def dep_of(b: Booking) -> dict:
    """The runs of a booking of a cluster to deploy, and what they made."""
    try:
        return json.loads(b.dep or "{}")
    except ValueError:
        return {}


def last_run(dep: dict) -> dict:
    """The last run, or {}."""
    return (dep.get("runs") or [{}])[-1]


def running(dep: dict) -> bool:
    """A run goes on.

    2.3: a run whose server stopped is marked stopped by tasks.sweep within 3 minutes; a run of 2.2, without its
    task, counts as stopped when it wrote nothing for STALE seconds.
    """
    r = last_run(dep)
    if r.get("state") != "running":
        return False
    return bool(r.get("task")) or time.time() - r.get("beat", 0) < STALE


def deployed(dep: dict) -> bool:
    """A cluster stands on the nodes: deployed (or a deploy that failed after the cluster was created) and not ended."""
    return bool(dep.get("made")) and not dep.get("ended")


WHAT = {"deploy": "deployment", "continue": "deployment, continued", "keep": "end: kept", "destroy": "end: destroyed", "reimage": "end: re-imaged"}


def begin(b: Booking, what: str, by_name: str, name: str = "", by: str = "") -> None:
    """Mark a run as started, in the request that starts it, so two runs never overlap. Its task is saved with it."""
    dep = dep_of(b)
    s = object_session(b)
    tid = tasks.begin(s, "deploy", b.id, f"{name or 'Cluster'}: {WHAT.get(what, what)}", by, by_name) if s is not None else ""
    dep.setdefault("runs", []).append({"what": what, "state": "running", "at": now().isoformat(timespec="seconds"), "t": time.time(), "beat": time.time(),
                                       "by": by_name, "steps": [], "task": tid})
    dep["runs"] = dep["runs"][-12:]
    b.dep = json.dumps(dep)


class Run:
    """The run in progress: each step is saved at once, so the page shows it while it goes on."""

    def __init__(self, booking_id: str, words: list[str]):
        self.id, self.words = booking_id, words
        tid = last_run(dep_of_id(booking_id)).get("task") or ""
        self.work = tasks.Work(tid) if tid else None

    def _change(self, fn) -> dict:
        with _lock, db.session() as s:
            b = s.get(Booking, self.id, with_for_update=True)
            dep = dep_of(b)
            r = last_run(dep)
            fn(dep, r)
            r["beat"] = time.time()
            b.dep = json.dumps(dep)
            s.commit()
            return dep

    def step(self, k: str, t: str, st: str = "run") -> int:
        """Add a step (run, ok, bad or warn); gives its place. 2.3: Stop after this step ends the run here, before the step."""
        if self.work is not None and st == "run":
            with db.session() as s:
                n = len(last_run(dep_of(s.get(Booking, self.id))).get("steps", [])) + 1
            if self.work.step(f"{k}: {_hide(t, self.words)}"[:200], n):
                raise Failed("Stopped after a step, as asked." if self.work.stop else "Another IT Factory server took this run over.")
        out = []
        self._change(lambda dep, r: (r["steps"].append({"k": k, "t": _hide(t, self.words)[:600], "st": st}), out.append(len(r["steps"]) - 1)))
        return out[0]

    def set(self, i: int, t: str, st: str) -> None:
        """Change the text and state of a step."""
        self._change(lambda dep, r: r["steps"][i].update(t=_hide(t, self.words)[:600], st=st))

    def keep(self, **kv) -> None:
        """Remember what the run made (component, vault account, uuid in Foundation Central...), at once. None forgets a key."""
        def change(dep, r):
            dep.update({k: v for k, v in kv.items() if v is not None})
            for k in [k for k, v in kv.items() if v is None]:
                dep.pop(k, None)
        self._change(change)

    def beat(self) -> None:
        """Say the run is alive, while it waits."""
        self._change(lambda dep, r: None)
        if self.work is not None:
            self.work.beat()

    def end(self, ok: bool, text: str) -> None:
        """The run ended: ok or failed, and its last words."""
        self._change(lambda dep, r: r.update(state="ok" if ok else "failed", end=now().isoformat(timespec="seconds"), text=_hide(text, self.words)[:600]))
        if self.work is not None:
            stopped = not ok and text.startswith("Stopped after a step")
            self.work.end("done" if ok else "stopped" if stopped else "failed", _hide(text, self.words)[:600])


class Failed(Exception):
    """A step failed: the run stops, saying why."""


def _wait(run: Run, i: int, what: str, read, most: float) -> dict:
    """Read a progress every POLL seconds until read() gives done or failed, or until most seconds: read() -> (state, text, doc)."""
    waited = 0.0
    while True:
        state, text, doc = read()
        run.set(i, text, "run" if state == "running" else "ok" if state == "done" else "bad")
        if state == "done":
            return doc
        if state == "failed":
            raise Failed(f"{what}: {text}")
        if waited >= most:
            raise Failed(f"{what} did not end within {int(most // 3600)} hours: look at it there before going on.")
        sleep(POLL)
        waited += POLL
        run.beat()


# ---------- Check before running

def _ok(k: str, t: str) -> dict:
    return {"k": k, "ok": True, "t": t}


def _bad(k: str, t: str) -> dict:
    return {"k": k, "ok": False, "t": t}


def _warn(k: str, t: str) -> dict:
    return {"k": k, "ok": True, "warn": True, "t": t}


class Lab:
    """What a check or a run needs, read once from the database: settings, subnets, accounts and their passwords."""

    def __init__(self, s, d: ClusterDef):
        self.cfg = settings(s)
        self.subs = list(s.scalars(select(Subnet)))
        self.sub = s.get(Subnet, d.subnet_id)
        self.isub = subnet_of(self.subs, d.ipmi0) if net.is_v4(d.ipmi0) else None
        self.cas = web.published_cas(s)
        self.pc = s.get(Element, self.cfg["fc"]) if self.cfg["fc"] else None
        self.pc_url = (((self.pc.meta or {}).get("prism") or {}).get("url", "") if self.pc else "").rstrip("/")
        self.reg_pc = s.get(Element, d.pc) if d.pc else None
        self.reg_url = (((self.reg_pc.meta or {}).get("prism") or {}).get("url", "") if self.reg_pc else "").rstrip("/")
        self.errors: dict[str, str] = {}
        self.fc_user = self.fc_pw = ""
        if d.meth in ("fc", "ztf"):
            try:
                self.fc_user, self.fc_pw = secret(s, self.cfg["fcAcc"], "Foundation Central")
            except Refused as e:
                self.errors["fc"] = str(e)
        self.ipmi_pw: list[str] = []
        for k, acc in enumerate(ipmi_accounts(d)):
            try:
                self.ipmi_pw.append(secret(s, acc, f"IPMI of {d.name}-{k + 1}")[1])
            except Refused as e:
                self.ipmi_pw.append("")
                self.errors[f"ipmi{k}"] = str(e)
        self.adm_pw = ""
        if d.adm == "acc":
            try:
                self.adm_pw = secret(s, d.adm_acc, "admin of Prism Element")[1]
            except Refused as e:
                self.errors["adm"] = str(e)

    def words(self) -> list[str]:
        """The passwords read for this run, to mask them."""
        return [self.fc_pw, self.adm_pw, *self.ipmi_pw]


def _fc_nodes(lab: Lab, d: ClusterDef, sel: list[dict], need_free: bool = True) -> tuple[list[dict], dict]:
    """Rows of the check about Foundation Central and the nodes it knows, and those nodes by position."""
    rows, found = [], {}
    if not lab.pc or not lab.pc_url:
        return [_bad("Foundation Central", "Choose the Prism Central of Foundation Central in Methods.")], found
    if "fc" in lab.errors:
        return [_bad("Foundation Central", lab.errors["fc"])], found
    try:
        web.check_target(lab.pc_url)
        with web.client(lab.cas, timeout=TIMEOUT) as c:
            st, doc, _ = _http(c, "POST", lab.pc_url + "/api/fc/v1/imaged_nodes/list", httpx.BasicAuth(lab.fc_user, lab.fc_pw), {})
    except Refused as e:
        return [_bad("Foundation Central", str(e))], found
    except httpx.HTTPError as e:
        return [_bad("Foundation Central", f"{lab.pc.name} cannot be reached. {web.why(e)}")], found
    if st in (401, 403):
        return [_bad("Foundation Central", f"{lab.pc.name} refused {lab.fc_user}: the user name or the password" + ("" if st == 401 else ", or it may not use Foundation Central") + ".")], found
    if st != 200 or not isinstance(doc, dict):
        return [_bad("Foundation Central", f"{lab.pc.name} answered {st} to POST /api/fc/v1/imaged_nodes/list. Is Foundation Central on?")], found
    known = doc.get("imaged_nodes") or doc.get("entities") or []
    rows.append(_ok("Foundation Central", f"{lab.pc.name}: POST /api/fc/v1/imaged_nodes/list answers, {len(known)} node{'s' * (len(known) != 1)} known; {lab.fc_user} accepted"))
    for x in sel:
        n = next((y for y in known if isinstance(y, dict) and str(y.get("block_serial", "")) == d.serial and str(y.get("node_position", "")).upper() == x["pos"]), None)
        if n is None:
            rows.append(_bad(f"Node {x['pos']} in Foundation Central", f"Block {d.serial}, position {x['pos']} is not known to Foundation Central: the node must call home to it first."))
        elif need_free and not n.get("available", True):
            rows.append(_bad(f"Node {x['pos']} in Foundation Central", f"Block {d.serial}, position {x['pos']} is known but not available: it may still be in a cluster."))
        else:
            found[x["pos"]] = n
            rows.append(_ok(f"Node {x['pos']} in Foundation Central", f"Block {d.serial}, position {x['pos']}: serial {n.get('node_serial', '?')}, available"))
    return rows, found


def _images(lab: Lab, d: ClusterDef) -> tuple[list[dict], dict]:
    """The AOS and AHV files on the image server of the lab, and their SHA-256 when a .sha256 file sits next to them."""
    img, sums, rows = lab.cfg["img"], {}, []
    if not img:
        return [_bad("Images", "Give the address of the images in Methods.")], sums
    try:
        web.check_target(img)
        with web.client(lab.cas, timeout=TIMEOUT) as c:
            for k, f in (("aos", d.aos_file), ("ahv", d.ahv_file)):
                st, _, _ = _http(c, "HEAD", img + f, None)
                if st != 200:
                    rows.append(_bad("Images", f"{img}{f} answers {st}: put the file there, or correct its name in the cluster's Edit."))
                    continue
                st, doc, _ = _http(c, "GET", img + f + ".sha256", None)
                m = re.search(r"\b[0-9a-fA-F]{64}\b", doc if isinstance(doc, str) else "") if st == 200 else None
                if m:
                    sums[k] = m.group(0).lower()
    except Refused as e:
        return [_bad("Images", str(e))], sums
    except httpx.HTTPError as e:
        return [_bad("Images", f"{img} cannot be reached. {web.why(e)}")], sums
    if not rows:
        found_sums = "; SHA-256 read from their .sha256 files" if len(sums) == 2 else \
            "; no .sha256 file next to " + ("them" if not sums else "one of them") + ": nothing to compare the download with"
        rows.append(_ok("Images", f"{d.aos_file} and {d.ahv_file} found at {img}{found_sums}"))
    return rows, sums


def _ipmi(lab: Lab, d: ClusterDef, sel: list[dict], needed: bool, pins: dict) -> list[dict]:
    """Each node's IPMI answers to Redfish with its vault account. Not needed by Foundation Central: then only a warning.

    pins: the certificates of the BMCs as first seen; the ones seen for the first time are added to it.
    """
    rows = []
    for x in sel:
        k = f"Node {x['pos']} IPMI"
        why = lab.errors.get(f"ipmi{x['i']}")
        if not why:
            try:
                with pinned_client(x["ipmi"], 443, pins, x["ipmi"], f"the IPMI of {x['name']}", timeout=10) as c:
                    st, _, _ = _http(c, "GET", f"https://{x['ipmi']}/redfish/v1/Systems", httpx.BasicAuth(d.ipmi_user, lab.ipmi_pw[x["i"]]))
                why = "" if st == 200 else f"{x['ipmi']} refused {d.ipmi_user} or its password (Redfish answered {st})."
            except Refused as e:
                why = str(e) + (f" Node {x['pos']} may be off, or its IPMI cable out: untick it to deploy without it." if "does not answer" in str(e) else "")
            except httpx.HTTPError as e:
                why = f"{x['ipmi']}: {web.why(e)} Node {x['pos']} may be off, or its IPMI cable out: untick it to deploy without it."
        if not why:
            rows.append(_ok(k, f"{x['ipmi']} answers; {d.ipmi_user} accepted; block {d.serial}, position {x['pos']}"))
        else:
            rows.append(_bad(k, why) if needed else _warn(k, why + " Foundation Central does not use IPMI."))
    return rows


def check(s, b: Booking, d: ClusterDef, on: list[bool], lab: Lab | None = None) -> tuple[list[dict], dict]:
    """Check before running: (rows, what the run needs: the nodes of Foundation Central and the SHA-256 of the images)."""
    lab = lab or Lab(s, d)
    sel = [x for x in nodes(d) if (on + [True] * d.n)[x["i"]]]
    rows, found, sums = [], {}, {}
    if d.meth == "fnd":
        url = lab.cfg["fvm"].rstrip("/")
        if not url:
            rows.append(_bad("Foundation VM", "Give the address of the Foundation VM in Methods."))
        else:
            try:
                _target(url, http_ok=True)
                with web.client(lab.cas, timeout=TIMEOUT) as c:
                    st, doc, _ = _http(c, "GET", url + "/foundation/version", None)
                    if st != 200:
                        raise Refused(f"{url} answered {st} to GET /foundation/version: is it a Foundation VM?")
                    rows.append(_ok("Foundation VM", f"{urlsplit(url).hostname}: Foundation {str(doc).strip()[:40] if not isinstance(doc, dict) else doc.get('version', '')}"))
                    if url.startswith("http:"):
                        rows.append(_warn("Clear text", "Foundation answers in http: the IPMI passwords of the nodes cross the lab network in clear."))
                    st1, nos, _ = _http(c, "GET", url + "/foundation/enumerate_nos_packages", None)
                    st2, iso, _ = _http(c, "GET", url + "/foundation/enumerate_hypervisor_isos", None)
                    names = lambda v: {(y.get("filename") if isinstance(y, dict) else str(y)).rsplit("/", 1)[-1] for y in (v if isinstance(v, list) else [])}  # noqa: E731
                    if st1 == 200 and st2 == 200 and isinstance(iso, dict):
                        miss = [f for f, have in ((d.aos_file, names(nos)), (d.ahv_file, names(iso.get("kvm")))) if f not in have]
                        rows.append(_bad("Images", "Not on the Foundation VM: " + ", ".join(miss) + ". Upload them to Foundation first.") if miss
                                    else _ok("Images", f"{d.aos_file} and {d.ahv_file} are on the Foundation VM"))
                    else:
                        rows.append(_warn("Images", f"Foundation did not list its files: check that {d.aos_file} and {d.ahv_file} are on it."))
            except Refused as e:
                rows.append(_bad("Foundation VM", str(e)))
            except httpx.HTTPError as e:
                rows.append(_bad("Foundation VM", f"{url} cannot be reached. {web.why(e)}"))
    else:
        if d.meth == "ztf":
            try:
                h = ztf.health()
                rows.append(_ok("ZTF", f"The container it-factory-ztf answers: {h.get('ztf') or 'ZTF'}, {h.get('running', 0)} job(s) running"))
            except ztf.ZtfError as e:
                rows.append(_bad("ZTF", str(e)))
            if lab.cfg["reg"]:
                rows.append(_ok("Registration", f"Then registered to {lab.reg_pc.name}") if lab.reg_url else
                            _warn("Registration", "No Prism Central chosen for this cluster: it will not be registered."))
        r, found = _fc_nodes(lab, d, sel)
        rows += r
        r, sums = _images(lab, d)
        rows += r
    pins = dict(d.pins or {})
    rows += _ipmi(lab, d, sel, d.meth == "fnd" or d.ipmi_rotate, pins)
    if pins != (d.pins or {}):
        d.pins = pins  # a new dict, so that the change is saved
    rows.append(_ok("Nodes", f"{len(sel)} nodes: enough for RF{d.rf}") if len(sel) >= 3 else _bad("Nodes", f"RF{d.rf} needs at least 3 nodes: {len(sel)} ticked."))
    if not lab.sub:
        rows.append(_bad("Network", "Its subnet is no longer in Network: edit the cluster."))
    else:
        held = {(r.ip, r.host) for r in s.scalars(select(IpAddress).where(IpAddress.ip.in_([a for a, _, _ in addresses(d)])))}
        lost = [f"{ip} ({host})" for ip, host, _ in addresses(d) if (ip, host) not in held]
        busy = [f"{ip} answers on port {p}" for ip, p in ((d.vip, 9440), (d.dsip, 3260)) if probe(ip, p)]
        if lost:
            rows.append(_bad("Addresses", "No longer held in Network for this cluster: " + ", ".join(lost[:6]) + ". Edit the cluster and save it again."))
        elif busy:
            rows.append(_bad("Addresses", "; ".join(busy) + ": a cluster is still there. End the booking that made it, or destroy it first."))
        else:
            rows.append(_ok("Addresses", f"Held in Network ({lab.sub.name}, VLAN {lab.sub.vlan or '?'}); the VIP {d.vip} and the DSIP {d.dsip} do not answer"))
    if d.adm == "acc":
        rows.append(_bad("admin", lab.errors["adm"]) if "adm" in lab.errors else _ok("admin", "Its vault account opens without approval"))
    return rows, {"found": found, "sums": sums, "lab": lab, "sel": sel}


# ---------- deploy

def start(fn, *args) -> None:
    """Run fn in a thread, or at once in the tests."""
    if INLINE:
        fn(*args)
        return
    threading.Thread(target=fn, args=args, name="cluster-deploy", daemon=True).start()


def deploy(booking_id: str, on: list[bool], by: str, by_name: str, ip: str) -> None:
    """Deploy the cluster of a booking, once the request has saved begin()."""
    start(_guard, _deploy, booking_id, on, by, by_name, ip)


def finish(booking_id: str, how: str, by: str, by_name: str, ip: str) -> None:
    """End the booking of a deployed cluster: keep, destroy or reimage."""
    start(_guard, _finish, booking_id, how, by, by_name, ip)


def resume(booking_id: str, by: str, by_name: str, ip: str) -> None:
    """Continue a deployment that stopped once the cluster was created: the steps after it, from the first one not done."""
    start(_guard, _continue, booking_id, by, by_name, ip)


def _seal(booking_id: str, pw: str) -> str:
    return base64.b64encode(crypto.box().seal(pw, f"booking pending:{booking_id}")).decode()


def _unseal(booking_id: str, sealed: str) -> str:
    return crypto.box().unseal(base64.b64decode(sealed), f"booking pending:{booking_id}")


def _guard(fn, booking_id: str, *args) -> None:
    run = Run(booking_id, [])
    try:
        fn(run, booking_id, *args)
    except Failed as e:
        run.end(False, str(e))
        _log(booking_id, args[-3], args[-1], False, str(e))
    except Exception as e:  # noqa: BLE001  never leave a run "running": say it stopped, and why
        run.end(False, f"Stopped: {type(e).__name__}.")
        _log(booking_id, args[-3], args[-1], False, f"Stopped: {type(e).__name__}.")


def _log(booking_id: str, by: str, ip: str, ok: bool, text: str) -> None:
    """Activity and the history of the booking, at the end of a run."""
    with db.session() as s:
        b = s.get(Booking, booking_id, with_for_update=True)
        d = s.get(ClusterDef, (b.clusters or [""])[0]) if b else None
        if b is None:
            return
        r = last_run(dep_of(b))
        what = {"deploy": "Cluster deployed", "continue": "Cluster deployed", "keep": "Cluster kept", "destroy": "Cluster destroyed",
                "reimage": "Cluster re-imaged"}.get(r.get("what"), "Cluster run")
        action = what if ok else {"deploy": "Cluster deployment failed", "continue": "Cluster deployment failed"}.get(r.get("what"), what.replace("Cluster", "Cluster end") + " failed")
        name = d.name if d else "?"
        hist = json.loads(b.log or "[]") + [[now().isoformat(timespec="seconds"), (what.lower() if ok else action.lower()) + f" ({r.get('by', '')})"]]
        b.log, b.changed = json.dumps(hist), now()
        record(s, by, ip, action, name, text[:3500])
        s.commit()


def _deploy(run: Run, booking_id: str, on: list[bool], by: str, by_name: str, ip: str) -> None:
    i = run.step("Check", "Checked again just before anything is sent")
    with db.session() as s:  # the session keeps its objects readable once closed (expire_on_commit is off)
        b = s.get(Booking, booking_id)
        d = s.get(ClusterDef, b.clusters[0])
        who, who_name = b.who, b.who_name or b.who
        lab = Lab(s, d)
        run.words = lab.words()
        rows, got = check(s, b, d, on, lab)
        s.commit()  # the certificates of the BMCs seen for the first time
    bad = [r for r in rows if not r["ok"]]
    if bad:
        run.set(i, "; ".join(f"{r['k']}: {r['t']}" for r in bad), "bad")
        raise Failed("A check failed just before sending: nothing was sent.")
    run.set(i, "Everything answers", "ok")
    sel = got["sel"]
    pe_pw = new_password() if d.adm == "gen" else lab.adm_pw
    run.words.append(pe_pw)
    # 2.3: the new password of admin is kept, encrypted, until it is in the vault: Continue uses it if this server stops in between
    run.keep(nodes=[x["pos"] for x in sel], meth=d.meth, pend=_seal(booking_id, pe_pw))
    if d.meth == "fnd":
        _by_foundation(run, d, sel, lab, cluster=True)
    elif d.meth == "fc":
        _by_fc(run, d, sel, lab, got["found"], got["sums"], cluster=True)
    else:
        _by_ztf(run, d, sel, lab, got["found"], got["sums"])
    run.keep(made=True)
    after = _after(run, booking_id, d, sel, lab, pe_pw, who, who_name, by)
    run.end(True, f"{d.name} is ready at https://{d.vip}:9440 for {who_name}" + (f". {after}" if after else ""))
    _log(booking_id, by, ip, True, f"{d.name} at {d.vip}, {len(sel)} nodes, with {METHODS[d.meth]}, for {who_name}" + (f". {after}" if after else ""))


def _continue(run: Run, booking_id: str, by: str, by_name: str, ip: str) -> None:
    """The steps after the cluster was created, again: admin's password, the vault, the data services IP, IPMI, Components."""
    dep = dep_of_id(booking_id)
    with db.session() as s:
        b = s.get(Booking, booking_id)
        d = s.get(ClusterDef, b.clusters[0])
        who, who_name = b.who, b.who_name or b.who
        lab = Lab(s, d)
        run.words = lab.words()
        pe_pw = ""
        if dep.get("pend"):
            pe_pw = _unseal(booking_id, dep["pend"])
        elif dep.get("acc") and (row := s.get(AccountPassword, (dep["acc"], ""))):
            pe_pw = crypto.box().unseal(row.secret, f"account password:{dep['acc']}:")
        s.commit()  # nothing changed; a commit keeps the objects readable (a rollback would expire them)
    if not pe_pw:
        pe_pw = new_password() if d.adm == "gen" else lab.adm_pw
        run.keep(pend=_seal(booking_id, pe_pw))
    run.words.append(pe_pw)
    sel = [x for x in nodes(d) if x["pos"] in (dep.get("nodes") or [])]
    i = run.step("Continue", f"Goes on from where the deployment stopped, on {len(sel)} nodes")
    run.set(i, "The cluster was created: the steps after it run again; each one checks first", "ok")
    after = _after(run, booking_id, d, sel, lab, pe_pw, who, who_name, by)
    run.end(True, f"{d.name} is ready at https://{d.vip}:9440 for {who_name}" + (f". {after}" if after else ""))
    _log(booking_id, by, ip, True, f"{d.name} at {d.vip}, continued by {by_name}, for {who_name}" + (f". {after}" if after else ""))


def _by_foundation(run: Run, d: ClusterDef, sel: list[dict], lab: Lab, cluster: bool) -> None:
    url = lab.cfg["fvm"].rstrip("/")
    i = run.step("Sent", f"POST {url}/foundation/image_nodes")
    body = foundation_body(d, sel, lab.sub, lab.isub or lab.sub, lab.ipmi_pw, cluster=cluster)
    with web.client(lab.cas, timeout=TIMEOUT) as c:
        st, doc, _ = _http(c, "POST", url + "/foundation/image_nodes", None, body)
        sid = str(doc.get("session_id", "")) if isinstance(doc, dict) else ""
        if st != 200 or not sid:
            run.set(i, f"Foundation answered {st}: {_text(doc)}", "bad")
            raise Failed("Foundation refused the imaging: nothing was changed on the nodes.")
        run.set(i, f"POST /foundation/image_nodes answered {st}: session {sid}", "ok")
        run.keep(session=sid)
        j = run.step("Imaging", f"GET /foundation/progress?session_id={sid} every {POLL} s")

        def read():
            st, p, _ = _http(c, "GET", f"{url}/foundation/progress?session_id={sid}", None)
            if st != 200 or not isinstance(p, dict):
                return "running", f"Foundation answered {st}; read again in {POLL} s", {}
            parts = [f"node {n.get('hypervisor_ip', '?')} {n.get('percent_complete', 0)}%" + (f" ({_msgs(n)})" if _failed(str(n.get('status'))) else "") for n in p.get("nodes") or []]
            parts += [f"cluster {x.get('cluster_name', '')} {x.get('percent_complete', 0)}%" for x in p.get("clusters") or []]
            pct = int(p.get("aggregate_percent_complete") or 0)
            text = f"{pct}%: " + ", ".join(parts)
            bad = p.get("abort_session") or any(_failed(str(x.get("status"))) for x in (p.get("nodes") or []) + (p.get("clusters") or []))
            return ("failed" if bad else "done" if pct >= 100 else "running"), text, p
        _wait(run, j, "The imaging", read, IMAGING_MAX)


def _text(doc) -> str:
    if isinstance(doc, dict):
        return str(doc.get("error") or doc.get("message") or doc.get("error_message") or json.dumps(doc)[:300])
    return str(doc)[:300]


def _by_fc(run: Run, d: ClusterDef, sel: list[dict], lab: Lab, found: dict, sums: dict, cluster: bool) -> str:
    auth = httpx.BasicAuth(lab.fc_user, lab.fc_pw)
    i = run.step("Sent", f"POST /api/fc/v1/imaged_clusters on {lab.pc.name}")
    with web.client(lab.cas, timeout=TIMEOUT) as c:
        st, doc, _ = _http(c, "POST", lab.pc_url + "/api/fc/v1/imaged_clusters", auth, fc_body(d, sel, lab.sub, found, lab.cfg["img"], sums, cluster=cluster))
        uid = str(doc.get("imaged_cluster_uuid", "")) if isinstance(doc, dict) else ""
        if st not in (200, 202) or not uid:
            run.set(i, f"Foundation Central answered {st}: {_text(doc)}", "bad")
            raise Failed("Foundation Central refused the imaging: nothing was changed on the nodes.")
        run.set(i, f"POST /api/fc/v1/imaged_clusters answered {st}: imaged cluster {uid}", "ok")
        run.keep(**({"fc": uid} if cluster else {"fcImg": uid}))
        j = run.step("Imaging", f"GET /api/fc/v1/imaged_clusters/{uid[:8]}… every {POLL} s")

        def read():
            st, p, _ = _http(c, "GET", f"{lab.pc_url}/api/fc/v1/imaged_clusters/{uid}", auth)
            if st != 200 or not isinstance(p, dict):
                return "running", f"Foundation Central answered {st}; read again in {POLL} s", {}
            cs = p.get("cluster_status") or {}
            pct = int(cs.get("aggregate_percent_complete") or 0)
            ns = cs.get("node_progress_details") or []
            cps = cs.get("cluster_progress_details") or []
            cps = cps if isinstance(cps, list) else [cps]
            parts = [f"node {n.get('imaged_node_uuid', '')[:8]} {n.get('percent_complete', 0)}%" + (f" ({_msgs(n)})" if _failed(str(n.get('status'))) else "") for n in ns]
            parts += [f"cluster {x.get('cluster_name', '')} {x.get('percent_complete', 0)}%" + (f" ({_msgs(x)})" if _failed(str(x.get('status'))) else "") for x in cps]
            bad = any(_failed(str(x.get("status"))) for x in ns + cps) or (cs.get("imaging_stopped") and pct < 100)
            return ("failed" if bad else "done" if pct >= 100 else "running"), f"{pct}%: " + ", ".join(parts), p
        _wait(run, j, "The imaging", read, IMAGING_MAX)
    return uid


def _ztf_job(run: Run, key: str, action: str, text: str, secrets_: dict, most: float) -> None:
    i = run.step(f"ztf {action}", "Given to the container it-factory-ztf")
    try:
        job = ztf.submit(key, action, text, "", secrets_, ztf.load(key))
    except ztf.ZtfError as e:
        run.set(i, str(e), "bad")
        raise Failed(f"ztf {action} could not start: {e}") from None
    jid = job["id"]

    def read():
        try:
            j = ztf.job(jid)
            lines = ztf.log(jid, max(0, j.get("lines", 0) - 3)).get("lines", [])
        except ztf.ZtfError as e:
            return "running", f"The container does not answer ({e}); read again in {POLL} s", {}
        tail = " · ".join(x.strip() for x in lines if x.strip())[-400:]
        state = {"ok": "done", "failed": "failed", "stopped": "failed"}.get(j.get("state"), "running")
        return state, f"job {jid[:8]}, {j.get('state')}" + (f": {tail}" if tail else ""), j
    try:
        _wait(run, i, f"ztf {action}", read, most)
    finally:
        try:
            ztf.keep(key)  # 2.3: the state in the database, whatever the end: another server goes on from it
        except ztf.ZtfError:
            pass


def _by_ztf(run: Run, d: ClusterDef, sel: list[dict], lab: Lab, found: dict, sums: dict) -> None:
    host = urlsplit(lab.pc_url).hostname or ""
    text = ztf_input(d, sel, lab.sub, found, host, lab.fc_user, lab.cfg["img"], sums)
    run.keep(ztf=[d.name])
    _ztf_job(run, d.name, "plan", text, {"pc_password": lab.fc_pw}, 30 * 60)
    _ztf_job(run, d.name, "apply", text, {"pc_password": lab.fc_pw}, IMAGING_MAX)
    with web.client(lab.cas, timeout=TIMEOUT) as c:  # the entry ZTF made in Foundation Central, to remove it at the end
        st, doc, _ = _http(c, "POST", lab.pc_url + "/api/fc/v1/imaged_clusters/list", httpx.BasicAuth(lab.fc_user, lab.fc_pw), {})
        rows = (doc.get("imaged_clusters") or []) if st == 200 and isinstance(doc, dict) else []
        uid = next((str(x.get("imaged_cluster_uuid", "")) for x in rows if isinstance(x, dict) and x.get("cluster_name") == d.name), "")
    if uid:
        run.keep(fc=uid)


def _pe(run: Run, d: ClusterDef, pins: dict) -> httpx.Client:
    """Prism Element on its virtual IP, once it answers; its certificate is kept as first seen."""
    i = run.step("Prism Element", f"Waits for https://{d.vip}:9440")
    waited = 0.0
    while True:
        try:
            c = pinned_client(d.vip, 9440, pins, "pe", f"Prism Element of {d.name}")
            run.set(i, f"https://{d.vip}:9440 answers; its certificate SHA-256 {pins['pe'][:16]}… is kept", "ok")
            run.keep(pins=pins)
            return c
        except Refused as e:
            if "not the one first seen" in str(e) or waited >= PE_WAIT:
                run.set(i, str(e), "bad")
                raise Failed(f"Prism Element of {d.name} does not answer: the cluster may not have started. Look at it on a CVM (cluster status).") from None
        sleep(POLL)
        waited += POLL
        run.beat()


def _after(run: Run, booking_id: str, d: ClusterDef, sel: list[dict], lab: Lab, pe_pw: str, who: str, who_name: str, by: str) -> str:
    """The steps after the cluster is created. Gives what is left to do by hand, if anything."""
    left = []
    pins = dict(dep_of_id(booking_id).get("pins") or {})
    c = _pe(run, d, pins)
    with c:
        base = f"https://{d.vip}:9440/PrismGateway/services/rest"
        i = run.step("admin", "Changes the default password of admin")
        st, doc, _ = _http(c, "POST", base + "/v1/utils/change_default_system_password", httpx.BasicAuth("admin", PE_DEFAULT), {"oldPassword": PE_DEFAULT, "newPassword": pe_pw})
        if st != 200:
            st2, _, _ = _http(c, "GET", base + "/v1/cluster", httpx.BasicAuth("admin", pe_pw))
            if st2 != 200:
                run.set(i, f"Prism Element answered {st}: {_text(doc)}", "bad")
                raise Failed(f"{d.name} is created, but the password of admin could not be changed: change it in Prism Element, then end the booking or set it in the vault by hand.")
            run.set(i, "The password of admin was already the new one", "ok")
        else:
            run.set(i, "Changed from the default", "ok")
        auth = httpx.BasicAuth("admin", pe_pw)
        i = run.step("Vault", "Keeps the password of admin")
        acc, sec = _keep_admin(booking_id, d, pe_pw, who, by)
        run.keep(acc=acc, secret=sec, pend=None)
        run.set(i, f"In the vault as admin · Prism Element {d.name} (admins only), and in My secrets of {who_name} as {d.name} admin" if d.adm == "gen"
                else f"The vault account of admin is used; also in My secrets of {who_name} as {d.name} admin", "ok")
        i = run.step("DSIP", f"Sets the data services IP {d.dsip}")
        st, doc, _ = _http(c, "PUT", base + "/v2.0/cluster", auth, {"cluster_external_data_services_ipaddress": d.dsip})
        if st not in (200, 201, 202, 204):
            st, doc, _ = _http(c, "PATCH", base + "/v1/cluster", auth, {"clusterExternalDataServicesIPAddress": d.dsip})
        if st in (200, 201, 202, 204):
            run.set(i, f"Data services IP {d.dsip} set", "ok")
        else:
            run.set(i, f"Prism Element answered {st}: set it by hand (Settings, Cluster details).", "warn")
            left.append("Set the data services IP by hand")
    if d.ipmi_rotate:
        left += _rotate_ipmi(run, d, sel, lab)
    if d.meth == "ztf" and lab.cfg["reg"] and lab.reg_url:
        host = urlsplit(lab.reg_url).hostname or ""
        if lab.reg_url.rstrip("/") != lab.pc_url.rstrip("/"):
            run.step("Registered", f"{lab.reg_pc.name} is not the Prism Central of Foundation Central: register {d.name} by hand.", "warn")
            left.append(f"Register it to {lab.reg_pc.name} by hand")
        else:
            key = f"{d.name}-reg"
            run.keep(ztf=[d.name, key])
            try:
                _ztf_job(run, key, "apply", ztf_register(d, host, lab.fc_user), {"pc_password": lab.fc_pw, "pe_password": pe_pw}, 60 * 60)
            except Failed:
                left.append(f"Register it to {lab.reg_pc.name} by hand")
    i = run.step("IT Factory", "Adds it to Components and Environments")
    cid, why = _add_component(d, sel, by, lab)
    if cid:
        run.keep(cluster=cid)
        run.set(i, f"{d.name} added to Components and Environments, with its ways in" + ("" if d.meth == "ztf" and lab.cfg["reg"] else ". Register it to its Prism Central by hand"), "ok")
    else:
        run.set(i, f"Not added to Components: {why}", "warn")
        left.append("Add it to Components by hand")
    return "; ".join(left)


def dep_of_id(booking_id: str) -> dict:
    """dep_of, read again from the database."""
    with db.session() as s:
        b = s.get(Booking, booking_id)
        return dep_of(b) if b else {}


def _keep_admin(booking_id: str, d: ClusterDef, pe_pw: str, who: str, by: str) -> tuple[str, str]:
    """The account admin · Prism Element <cluster> in the vault (admins only; <cluster>-admin until 2.6g), and a personal secret of who booked. Gives their ids."""
    box = crypto.box()
    with db.session() as s:
        acc_id = d.adm_acc if d.adm == "acc" else ""
        if d.adm == "gen":
            a = accfor.kept(s, "admin", f"Prism Element {d.name}", f"{d.name}-admin")
            if a is None:
                a = Account(id=new_id(), name="admin", use=f"Prism Element {d.name}", descr=f"admin of Prism Element {d.name}, deployed by IT Factory for a booking", cats=[],
                            restricted=True, pw_mode="one", teams=[])
                s.add(a)
                s.flush()
            row = s.get(AccountPassword, (a.id, ""))
            sealed = box.seal(pe_pw, f"account password:{a.id}:")
            if row:
                row.secret, row.changed = sealed, now()
            else:
                s.add(AccountPassword(account_id=a.id, env="", secret=sealed))
            a.seen_note = ""
            acc_id = a.id
        old = dep_of(s.get(Booking, booking_id)).get("secret")
        if old and (x := s.get(PersonalSecret, old)):
            s.delete(x)
        x = PersonalSecret(id=new_id(), owner=who, name=f"{d.name} admin (Prism Element https://{d.vip}:9440)"[:120], type="password", public="")
        x.secret = box.seal(pe_pw, f"personal secret:{x.id}")
        s.add(x)
        record(s, by, "", "Cluster password saved", f"admin · Prism Element {d.name}", f"admin of Prism Element; shared with {who}")
        s.commit()
        return acc_id, x.id


def _rotate_ipmi(run: Run, d: ClusterDef, sel: list[dict], lab: Lab) -> list[str]:
    """A new IPMI password on each node through Redfish, kept in the vault for IPMI of <node>; the cluster then uses one account per node."""
    left, per = [], list(ipmi_accounts(d))
    pins = dict(d.pins)
    for x in sel:
        i = run.step(f"IPMI {x['pos']}", f"A new password on {x['ipmi']}, through Redfish")
        pw = new_password()
        run.words.append(pw)
        try:
            with pinned_client(x["ipmi"], 443, pins, x["ipmi"], f"the IPMI of {x['name']}", timeout=20) as c:
                auth = httpx.BasicAuth(d.ipmi_user, lab.ipmi_pw[x["i"]])
                root = f"https://{x['ipmi']}"
                st, doc, _ = _http(c, "GET", root + "/redfish/v1/AccountService/Accounts", auth)
                members = [m.get("@odata.id", "") for m in (doc.get("Members") or [])] if st == 200 and isinstance(doc, dict) else []
                target, etag = "", ""
                for m in members:
                    st, a, h = _http(c, "GET", root + m, auth)
                    if st == 200 and isinstance(a, dict) and a.get("UserName") == d.ipmi_user:
                        target, etag = m, h.get("etag") or h.get("ETag") or ""
                        break
                if not target:
                    raise Refused(f"No Redfish account named {d.ipmi_user} on {x['ipmi']}.")
                st, doc, _ = _http(c, "PATCH", root + target, auth, {"Password": pw}, {"If-Match": etag} if etag else None)
                if st not in (200, 202, 204):
                    raise Refused(f"Redfish answered {st}: {_text(doc)}")
        except (Refused, httpx.HTTPError) as e:
            run.set(i, f"Not changed: {e if isinstance(e, Refused) else web.why(e)} The old password stays.", "warn")
            left.append(f"IPMI of {x['name']} not changed")
            continue
        with db.session() as s:
            a = accfor.kept(s, d.ipmi_user, f"IPMI of {x['name']}", f"ipmi-{x['name']}")
            if a is None:
                a = Account(id=new_id(), name=d.ipmi_user, use=f"IPMI of {x['name']}", descr=f"IPMI of {x['name']}, changed by IT Factory", cats=[],
                            restricted=True, pw_mode="one", teams=[])
                s.add(a)
                s.flush()
            row = s.get(AccountPassword, (a.id, ""))
            sealed = crypto.box().seal(pw, f"account password:{a.id}:")
            if row:
                row.secret, row.changed = sealed, now()
            else:
                s.add(AccountPassword(account_id=a.id, env="", secret=sealed))
            per[x["i"]], said = a.id, a.label
            cd = s.get(ClusterDef, d.id)
            cd.ipmi_mode, cd.ipmi_per, cd.pins = "node", list(per), {**(cd.pins or {}), **pins}
            s.commit()
        lab.ipmi_pw[x["i"]] = pw
        run.set(i, f"Changed; in the vault as {said}", "ok")
    return left


def _add_component(d: ClusterDef, sel: list[dict], by: str, lab: Lab) -> tuple[str, str]:
    """The new cluster in Components (its nodes and CVMs with their addresses and ways in) and in Environments."""
    from pydantic import ValidationError

    from .core import Stop
    from .prism_import import Auto, usual_ways
    from .routes.clusters import ClusterIn, create

    fq = (lambda n: f"{n}.{d.domain}") if d.domain else (lambda n: "")  # noqa: E731
    body = {"platform": "nutanix", "name": d.name, "kind": "AHV cluster", "domain": d.domain, "env": "",
            "desc": f"Deployed by IT Factory with {METHODS[d.meth]}" + (f", {d.where}" if d.where else ""),
            "ips": [{"role": "Cluster virtual IP", "ip": d.vip}, {"role": "Data services IP", "ip": d.dsip}],
            "nodes": [{"name": x["name"], "kind": "Node", "ips": [{"role": "AHV host", "ip": x["host"]}, {"role": "IPMI", "ip": x["ipmi"]}],
                       "access": usual_ways("Node", fq(x["name"]), x["host"], x["ipmi"])} for x in sel],
            "ctls": [{"name": x["name"] + "-cvm", "kind": "CVM", "on": k, "ips": [{"role": "CVM", "ip": x["cvm"]}], "access": usual_ways("CVM", "", x["cvm"])} for k, x in enumerate(sel)],
            "need": max(1, len(sel) - 1), "deps": [lab.reg_pc.id] if d.meth == "ztf" and lab.cfg["reg"] and lab.reg_pc else [],
            "access": usual_ways("AHV cluster", fq(d.name), d.vip), "take": True, "servers": [d.name], "meta": {"platform": "nutanix"}}
    with db.session() as s:
        try:
            cl, _, _ = create(Auto(s, by), ClusterIn.model_validate(body))
        except Stop as e:
            s.rollback()
            return "", e.message
        except ValidationError as e:
            s.rollback()
            return "", str(e.errors()[0].get("msg", "invalid"))
        s.commit()
        return cl.id, ""


# ---------- end of a booking

def _finish(run: Run, booking_id: str, how: str, by: str, by_name: str, ip: str) -> None:
    with db.session() as s:
        b = s.get(Booking, booking_id)
        d = s.get(ClusterDef, b.clusters[0])
        dep = dep_of(b)
        lab = Lab(s, d)
        s.expunge(d)
        cur = ""
        if dep.get("acc"):
            try:
                cur = secret(s, dep["acc"], "admin of Prism Element")[1]
            except Refused:
                cur = ""
        nut = s.scalar(select(Account).where(Account.name == f"{d.name}-nutanix"))
        cvm_pw = secret(s, nut.id, "nutanix of the CVMs")[1] if nut and s.get(AccountPassword, (nut.id, "")) else CVM_DEFAULT
    run.words = lab.words() + [cur, cvm_pw]
    sel = [x for x in nodes(d) if x["pos"] in (dep.get("nodes") or [y["pos"] for y in nodes(d)])]
    pins = dict(dep.get("pins") or {})
    if how == "keep":
        _keep(run, booking_id, d, dep, cur, pins, by)
        run.end(True, f"{d.name} is kept as a cluster of the lab: no longer offered for booking")
        _log(booking_id, by, ip, True, f"{d.name} kept as a cluster of the lab")
        return
    if how == "reimage" and d.meth == "fnd":
        _by_foundation(run, d, sel, lab, cluster=False)
    else:
        _destroy(run, d, sel, cvm_pw, pins)
        if how == "reimage":
            found = _back_in_fc(run, d, sel, lab)
            uid = _by_fc(run, d, sel, lab, found, _images(lab, d)[1], cluster=False)
            _fc_forget(run, lab, uid, "imaging")
    if dep.get("fc"):
        _fc_forget(run, lab, dep["fc"], "cluster")
    for key in dep.get("ztf") or []:
        try:
            ztf.forget(key)
        except ztf.ZtfError:
            pass
    _clean(run, booking_id, d, dep, by, how)
    done = "re-imaged: AOS " + d.aos + " and AHV " + d.ahv + " on its nodes, without a cluster" if how == "reimage" else "destroyed: its nodes keep their images, without a cluster"
    run.end(True, f"{d.name} {done}. It can be booked again.")
    _log(booking_id, by, ip, True, f"{d.name} {done}")


def _keep(run: Run, booking_id: str, d: ClusterDef, dep: dict, cur: str, pins: dict, by: str) -> None:
    if d.adm == "gen" and cur:
        new = new_password()
        run.words.append(new)
        i = run.step("admin", "A new password of admin, so the booking ends for who booked")
        try:
            with pinned_client(d.vip, 9440, pins, "pe", f"Prism Element of {d.name}") as c:
                st, doc, _ = _http(c, "PUT", f"https://{d.vip}:9440/PrismGateway/services/rest/v1/users/change_password", httpx.BasicAuth("admin", cur),
                                   {"oldPassword": cur, "newPassword": new})
            if st not in (200, 204):
                raise Refused(f"Prism Element answered {st}: {_text(doc)}")
            with db.session() as s:
                row = s.get(AccountPassword, (dep["acc"], ""))
                if row:
                    row.secret, row.changed = crypto.box().seal(new, f"account password:{dep['acc']}:"), now()
                s.commit()
            run.set(i, f"Changed; the new one is in the vault as admin · Prism Element {d.name}", "ok")
        except (Refused, httpx.HTTPError) as e:
            run.set(i, f"Not changed: {e if isinstance(e, Refused) else web.why(e)} Change it by hand, then in the vault.", "warn")
    i = run.step("IT Factory", "Ends the booking")
    with db.session() as s:
        if dep.get("secret") and (x := s.get(PersonalSecret, dep["secret"])):
            s.delete(x)
        cd = s.get(ClusterDef, d.id)
        cd.kept, cd.changed = True, now()
        b = s.get(Booking, booking_id, with_for_update=True)
        b.end = min(b.end, now().date())
        s.commit()
    run.keep(ended="keep", secret="")
    run.set(i, f"{d.name} stays in Components; the password in My secrets of who booked is removed", "ok")


def _destroy(run: Run, d: ClusterDef, sel: list[dict], cvm_pw: str, pins: dict) -> None:
    cvm = sel[0]["cvm"]
    for k, (t, cmd, most) in enumerate([
        ("Turns off the VMs", "acli -y vm.off '*'", 15 * 60),
        ("cluster stop", "/usr/local/nutanix/cluster/bin/cluster stop", 30 * 60),
        ("cluster destroy", "/usr/local/nutanix/cluster/bin/cluster destroy", 60 * 60),
    ]):
        i = run.step(t if k else "VMs", f"On {cvm} as nutanix: {cmd}")
        try:
            rc, out = ssh(cvm, "nutanix", cvm_pw, f"bash -lc {json.dumps(cmd)}", pins, "cvm", most)
        except Refused as e:
            run.set(i, str(e), "bad")
            raise Failed(f"{d.name} could not be destroyed: {e}") from None
        last = " · ".join(x.strip() for x in out.strip().splitlines()[-3:] if x.strip())[-400:]
        if rc != 0 and not (k == 0 or (k == 1 and re.search(r"already stopped|not running", out, re.I))):
            run.set(i, f"Ended with {rc}: {last}", "bad")
            raise Failed(f"{t} failed on {cvm}: the cluster may still be there. Look at it on the CVM (cluster status).")
        run.set(i, last or "Done", "ok" if rc == 0 or k else "warn")
        run.beat()


def _back_in_fc(run: Run, d: ClusterDef, sel: list[dict], lab: Lab) -> dict:
    i = run.step("Foundation Central", "Waits for the nodes to call home again")
    waited = 0.0
    while True:
        rows, found = _fc_nodes(lab, d, sel)
        if len(found) == len(sel):
            run.set(i, f"The {len(sel)} nodes are available again in Foundation Central", "ok")
            return found
        if waited >= BACK_WAIT:
            run.set(i, "; ".join(r["t"] for r in rows if not r["ok"]), "bad")
            raise Failed(f"{d.name} is destroyed, but its nodes did not come back to Foundation Central within an hour: re-image them from Foundation Central.")
        sleep(POLL * 2)
        waited += POLL * 2
        run.beat()


def _fc_forget(run: Run, lab: Lab, uid: str, what: str) -> None:
    """Foundation Central's DELETE removes only its own entry, never the cluster."""
    if not lab.pc_url or not uid:
        return
    try:
        with web.client(lab.cas, timeout=TIMEOUT) as c:
            st, _, _ = _http(c, "DELETE", f"{lab.pc_url}/api/fc/v1/imaged_clusters/{uid}", httpx.BasicAuth(lab.fc_user, lab.fc_pw))
    except httpx.HTTPError:
        st = 0
    if st not in (200, 202, 204, 404):
        run.step("Foundation Central", f"Its entry for the {what} ({uid[:8]}…) is still there: delete it in Foundation Central.", "warn")


def forget_components(s, cl: Element) -> int:
    """Remove a cluster and its parts from Components and Environments, as Delete component does for each. Gives how many."""
    parts = list(s.scalars(select(Element).where(Element.part == cl.id)))
    ids = {cl.id} | {x.id for x in parts}
    names = {cl.name} | {x.name for x in parts}
    for n in s.scalars(select(Subnet)):
        if any(e in ids for e in n.els):
            n.els = [e for e in n.els if e not in ids]
        if any(r.get("el") in ids for r in n.ranges):
            n.ranges = [r for r in n.ranges if r.get("el") not in ids]
    for o in s.scalars(select(Element).where(Element.id.not_in(ids))):
        if any(i in ids for g in o.groups for i in g["ids"]):
            o.groups = [{**g, "ids": k, "need": min(g["need"], len(k))} for g in o.groups if (k := [i for i in g["ids"] if i not in ids])]
        if any(nic["sw"] in ids for v in o.net for nic in v["nics"]):
            o.net = [{**v, "nics": [nic for nic in v["nics"] if nic["sw"] not in ids]} for v in o.net]
    for x in s.scalars(select(Server)):
        if x.f.partition(".")[0].lower() in names:
            s.delete(x)
    for x in parts + [cl]:
        s.delete(x)
    return len(parts) + 1


def _clean(run: Run, booking_id: str, d: ClusterDef, dep: dict, by: str, how: str) -> None:
    """Components, Environments, the vault and My secrets forget the cluster; its addresses are held again for the next booking."""
    i = run.step("IT Factory", "Forgets the cluster")
    with db.session() as s:
        gone = []
        cl = s.get(Element, dep.get("cluster", "")) if dep.get("cluster") else None
        if cl is not None:
            n = forget_components(s, cl)
            gone.append(f"{n} components")
            record(s, by, "", "Component deleted", cl.name, f"AHV cluster and its parts, at the end of its booking ({how})")
        if d.adm == "gen" and dep.get("acc") and (a := s.get(Account, dep["acc"])):
            s.delete(a)
            gone.append(a.label)
        if dep.get("secret") and (x := s.get(PersonalSecret, dep["secret"])):
            s.delete(x)
        s.flush()
        hold(s, s.get(ClusterDef, d.id), by)
        b = s.get(Booking, booking_id, with_for_update=True)
        b.end = min(b.end, now().date())
        s.commit()
    run.keep(ended=how, cluster="", acc="", secret="", fc="", made=False)
    run.set(i, (", ".join(gone) + " removed; " if gone else "") + "its addresses are held again in Network for the next booking", "ok")


# ---------- 2.3: a run left by a server that stopped

def _lost(row: dict) -> None:
    """The run of a booking whose server stopped: said stopped at its step, with what to do. Never run again by itself."""
    where = row["step_name"] or "its first step"
    with db.session() as s:
        b = s.get(Booking, row["ref"], with_for_update=True)
        if b is None:
            return
        dep = dep_of(b)
        r = last_run(dep)
        if r.get("task") != row["id"] or r.get("state") != "running":
            return
        then = ("Press Continue: the steps after the creation of the cluster run again, each one checking first." if deployed(dep) and r.get("what") in ("deploy", "continue")
                else "Look at the nodes, then run it again.")
        r.update(state="failed", end=now().isoformat(timespec="seconds"), text=f"IT Factory stopped on {row['server']} during: {where}. {then}"[:600], lost=True)
        b.dep = json.dumps(dep)
        d = s.get(ClusterDef, (b.clusters or [""])[0])
        record(s, row["by"] or "", "", "Cluster run stopped", d.name if d else "?", r["text"])
        s.commit()


tasks.HANDLERS["deploy"] = _lost
