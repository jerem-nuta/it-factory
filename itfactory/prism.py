"""Versions read from Nutanix Prism (1.9), with a read-only account of the vault.

Prism Central answers the v4 API:
    GET /api/clustermgmt/v4.0/config/clusters   name, AOS (config.buildInfo.version), NCC (config.clusterSoftwareMap), the PC itself
    GET /api/clustermgmt/v4.0/config/hosts      each node, its AHV (hypervisor.fullName)
    GET /api/lifecycle/v4.0/resources/entities  what LCM found: software and firmware, with the versions it can upgrade to
A Prism Element without a Prism Central answers the older v2.0 API:
    GET /PrismGateway/services/rest/v2.0/cluster   version, ncc_version, hypervisor_types
    GET /PrismGateway/services/rest/v2.0/hosts     name, hypervisor_address, hypervisor_full_name
Only GET: IT Factory never changes anything in Prism, and never starts an LCM inventory. An account with the Viewer role is enough.

To add clusters, nodes and CVMs (2.0b, prism_import.py), the same answers give each cluster's virtual and data services IPs and each
node's AHV, CVM and IPMI addresses. With deep=True, a Prism Central is also asked for the network of the nodes:
    GET /api/clustermgmt/v4.0/config/clusters/{cluster}/hosts/{host}/host-nics   eth0...: its virtual switch, and by LLDP its switch and port
    GET /api/networking/v4.0/config/virtual-switches                             vs0...: bond mode, MTU, the cards of each node

What is read goes into the components of IT Factory, matched by name or address:
the Prism Central, its AHV clusters, their nodes and CVMs. Each version keeps where it came from, and each change goes into Activity.

2.1: at each reading, a Prism Central is also asked what runs on its clusters, still with the Viewer role (inventory below):
    GET /api/networking/v4.0/config/subnets                  the subnets: VLAN, network, gateway, pool, cluster (VPC subnets too)
    GET /api/vmm/v4.0/ahv/config/vms (and esxi/config/vms)   the VMs: cluster, power, vCPU, memory, subnets and addresses, owner
    GET /api/iam/v4.0/authn/users                            the user name of each VM owner
    POST /api/nutanix/v3/vms/list                            the project of each VM (a list: v3 asks for it by POST; nothing changes)
    GET /api/clustermgmt/v4.0/config/storage-containers      the containers: size, replication factor, compression, deduplication
    GET /api/volumes/v4.0/config/volume-groups (and disks)   the volume groups and their size
    GET /api/volumes/v4.0/config/iscsi-clients               who is connected to each of them, over iSCSI (2.5d)
    GET /api/clustermgmt/v4.0/stats/clusters/{cluster}       CPU, memory and storage: capacity and usage, the last hour
2.2, for the pages of a cluster and of a VM on the Dependency map:
    GET /api/prism/v4.0/config/categories                    the name of each category (AppType: Web), on the VMs and the policies
    GET /api/datapolicies/v4.0/config/protection-policies    the protection policies: their categories, RPO, where they replicate
    GET /api/networking/v4.0/config/floating-ips             the floating IPs of the VPCs behind NAT (2.5a)
    GET /api/networking/v4.0/config/vpcs                     the VPCs: their external subnet and routable prefixes, for the
                                                             overlay subnets offered in VPCs and overlay
    GET /PrismGateway/services/rest/v2.0/protection_domains?proxyClusterUuid={cluster}   the protection domains of each Prism
                                                             Element, passed on by Prism Central: their VMs, schedule, remote sites
    and, in the answer of the VMs already read: each VM's categories, disks, host and the subnet of each of its cards.
2.4a, for Security (security.py), still GET only:
    GET /api/microseg/v4.0/config/policies                   the Flow security policies, every rule in full (2.3c kept a short form)
    GET /api/microseg/v4.0/config/address-groups             the address groups rules point at: their subnets and ranges
    GET /api/microseg/v4.0/config/service-groups             the service groups rules point at: their ports
Each part is tolerant: a Prism that refuses one keeps the others. A part not answered leaves what was kept before as it is.
2.5d: every list is read to its end, to the number Prism Central gives (metadata.totalAvailableResults); a call refused because Prism is
busy is made again (pace.py); a list that stops before its end is said on the page of the Prism, and what was read before stays.
"""

import contextvars
import datetime as dt
import ipaddress
import re
import time

import httpx
from sqlalchemy import select, update

from . import crypto, db, osname, pace, tags, tasks, web
from .core import get_setting, put_setting, record
from .tables import Account, AccountPassword, Element, IpAddress, Subnet, Task, now

# 2.0d: a Nutanix cluster runs AHV, ESXi or Hyper-V. Each has its own type, its own role for the hosts' addresses and its own
# platform in New cluster; Prism says which from each host's hypervisor (fullName) or the cluster's hypervisorTypes.
NX = {"AHV": ("AHV cluster", "AHV host", "nutanix"), "ESXi": ("Nutanix ESXi cluster", "ESXi host", "nutanix-esxi"),
      "Hyper-V": ("Nutanix Hyper-V cluster", "Hyper-V host", "nutanix-hyperv")}
NX_KINDS = tuple(v[0] for v in NX.values())
HOST_ROLES = tuple(v[1] for v in NX.values())
KINDS = ("Prism Central", *NX_KINDS)
LIMIT, V3_LIMIT = 100, 500  # the most one answer of v4, and of v3, gives
MOST = 20000  # 2.5d: objects read of one list. Beyond it the list is said to be cut, never shown as the whole one
RP_LEAST, RP_MOST = 1000, 10000  # 2.3c: the newest recovery points, for the last copy of each VM; 2.5d: until each protected VM has one
CARDS = 32  # network cards kept of a VM
UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,39}$")  # as typed versions (routes/components.py)
SYSTEM = "Prism versions"
# LCM names of what IT Factory lists as a product of the Versions column; anything else is kept as firmware or "other software"
PRODUCTS = [("prism central", "Prism Central"), ("pc", "Prism Central"), ("aos", "AOS"), ("ahv hypervisor", "AHV"), ("ahv", "AHV"), ("ncc", "NCC"),
            ("foundation", "Foundation"), ("files", "Files"), ("objects", "Objects"), ("nkp", "NKP"), ("ndb", "NDB")]


class Refused(Exception):
    """Prism could not be read: the message says why, in words for the page."""


def product_of(model: str) -> str:
    """The IT Factory product an LCM entity is, such as AOS or Foundation; empty when it is not one of the Versions column."""
    m = (model or "").strip().lower()
    return next((p for k, p in PRODUCTS if m == k or m.startswith(k + " ")), "")


def lcm_name(model: str) -> str:
    """The product an LCM entity is: the name IT Factory knows (AOS, NCC...), else its name in LCM, with the letters a version list takes.

    2.6c, Jerem, 20 December 2026, 21:55: "add all the versions listed automticaly like msp, fsm, flow, contrôler and what existe in lcm".
    """
    known = product_of(model)
    if known:
        return known
    name = " ".join(re.sub(r"[^A-Za-z0-9 ._+()-]", " ", model or "").split())[:40].strip(" .-")
    return name if name[:1].isalnum() else ""


def _lcm(entities: list[dict], cluster: str, found: dict) -> set[str]:
    """Every software LCM lists for this cluster (or this Prism Central), added to found when it is not there. Gives the products from LCM."""
    out = set()
    for x in entities:
        p = lcm_name(x["model"])
        if x["type"] == "SOFTWARE" and x["cluster"] == cluster and p and clean(x["version"]):
            out.add(p)
            if p not in found:
                found[p] = (x["version"], _newest(x["avail"]))
    return out


def hypervisor(full_name: str) -> str:
    """Which product a host's hypervisor is, from its full name: AHV (also "Nutanix 2023..."), ESXi or Hyper-V."""
    n = (full_name or "").lower()
    return "ESXi" if "esx" in n else "Hyper-V" if "hyper-v" in n or "windows" in n else "AHV" if n else ""


def hyp_of(cl: dict, hosts: list[dict]) -> str:
    """AHV, ESXi or Hyper-V for a cluster: what most of its hosts run, else what Prism says of the cluster, else AHV."""
    seen = [x for x in (hypervisor(h.get("hyp", "")) for h in hosts) if x]
    if seen:
        return max(sorted(set(seen)), key=seen.count)
    t = " ".join(str(x) for x in cl.get("hyp") or []).upper()
    return "ESXi" if "ESX" in t or "VMWARE" in t else "Hyper-V" if "HYPER" in t else "AHV"


def clean(v) -> str:
    """A version as IT Factory keeps it: "AHV 10.0.1" becomes "10.0.1", "ncc-5.1.0" becomes "5.1.0"."""
    v = re.sub(r"^(AHV|Nutanix|ncc|el\d+\.nutanix|VMware ESXi|ESXi)[- ]", "", str(v or "").strip(), flags=re.I).strip()
    return v if VERSION.match(v) else ""


def fetch(c: httpx.Client, base: str, path: str, auth, body: dict | None = None) -> tuple[int, dict]:
    """One GET, or a POST with a body for a v3 list. The tests replace this function with a fake Prism."""
    if body is None:
        r = c.get(base + path, auth=auth, headers={"Accept": "application/json"})
    else:
        r = c.post(base + path, auth=auth, json=body, headers={"Accept": "application/json"})
    try:
        ans = r.json() if r.content else {}
    except ValueError:
        ans = {}
    return r.status_code, {**(ans if isinstance(ans, dict) else {}), "_after": pace.after(r.headers)} if r.status_code in pace.BUSY else ans


def _answered(st: int) -> str:
    return f"Prism Central answered {st}" if st else "Prism Central did not answer"


def _pages(get, path: str, enough=None) -> list[dict]:
    """A whole list of the v4 API, 100 objects at a time, to the number Prism Central gives.

    2.5d: what the list gave is kept in get.lists. Prism gives no order by itself, so an object can move from a page to another while
    the list is read: when some are missing, the pages are read again, and only the missing ones are added.
    enough(the objects of a page): true to stop there, for a list of which the newest are asked.
    """
    key, sep = path.split("?")[0], "&" if "?" in path else "?"
    out, seen, total, cut = [], set(), None, ""
    ask = lambda n: get(f"{path}{sep}$page={n}&$limit={LIMIT}")  # noqa: E731
    for turn in range(3):
        had, page, done, ahead = len(out), 0, False, {}
        while True:
            if page and page not in ahead and not enough and total:  # 2.6a: the pages it still has, several at the same time
                more = range(page, min(-(-min(total, MOST) // LIMIT), page + 4 * get.at))
                ahead = dict(zip(more, get.many(ask, more), strict=True))
            st, body = ahead.pop(page) if page in ahead else ask(page)
            if st != 200:
                if not out and not page:
                    get.lists[key] = {"n": 0, "of": None, "cut": "", "no": _answered(st)}
                    raise Refused(f"Prism answered {st} to {key}." if st else f"Prism did not answer to {key}.")
                cut = _answered(st)
                break
            rows = [x for x in body.get("data") or [] if isinstance(x, dict)]
            n = (body.get("metadata") or {}).get("totalAvailableResults")
            total = n if isinstance(n, int) and not isinstance(n, bool) else total
            for x in rows:
                i = x.get("extId") or x.get("containerExtId")
                if not i or i not in seen:
                    out.append(x)
                    seen |= {i} if i else set()
            page += 1
            done = bool(enough and enough(rows))
            if not done and page * LIMIT >= MOST and (total is None or total > page * LIMIT):
                cut = f"IT Factory reads {MOST:,} at most"
                break
            if done or not rows or (len(rows) < LIMIT and (total is None or page * LIMIT >= total)) or (turn and len(out) >= (total or 0)):
                break
        if cut or done or total is None or len(out) >= total or len(seen) < len(out) or (turn and len(out) == had):
            break
    get.lists[key] = {"n": len(out), "of": len(out) if done or total is None else max(total, len(out)), "cut": cut} | ({"newest": True} if done and (total or 0) > len(out) else {})
    return out


def _v3(get, path: str, kind: str, length: int = V3_LIMIT) -> list[dict]:
    """A whole list of the v3 API, which asks for it by POST: nothing changes."""
    out, total, cut = [], None, ""
    while True:
        st, body = get(path, {"kind": kind, "length": length, "offset": len(out)})
        if st != 200 or not isinstance(body, dict):
            if not out:
                get.lists[path] = {"n": 0, "of": None, "cut": "", "no": _answered(st)}
                raise Refused(f"Prism answered {st} to the v3 list {path}.")
            cut = _answered(st)
            break
        rows = [x for x in body.get("entities") or [] if isinstance(x, dict)]
        n = (body.get("metadata") or {}).get("total_matches")
        total = n if isinstance(n, int) and not isinstance(n, bool) else total
        out += rows
        if not rows or (len(rows) < length if total is None else len(out) >= total):
            break
        if len(out) >= MOST:
            cut = f"IT Factory reads {MOST:,} at most"
            break
    get.lists[path] = {"n": len(out), "of": len(out) if total is None else max(total, len(out)), "cut": cut}
    return out


def _ip(x) -> str:
    """The IPv4 address of a v4 IPAddress object ({"ipv4": {"value": ...}}), or an empty text."""
    return str(((x or {}).get("ipv4") or {}).get("value", "")) if isinstance(x, dict) else ""


def read(url: str, login: str, password: str, cas: str, deep: bool = False, at: int = pace.AT_ONCE, central: bool = False) -> dict:
    """Read one Prism. Gives {"kind": "pc" | "pe", "clusters", "hosts", "entities"} in a shape that does not depend on the API version.

    deep: also the network cards of each node and the virtual switches ("vswitches"), from a Prism Central.
    at: the most calls made at the same time (2.6a: Calls at a time, on the page of the Prism).
    central: it is a Prism Central (2.6b). One that does not answer its own API now, busy or starting, is never read as a Prism Element: it gives that
    older API too, with the nodes of its clusters, and they were added once more, under the Prism Central (Jerem, 20 December 2026, 20:43).
    """
    web.check_target(url)
    base = url.rstrip("/")
    auth = httpx.BasicAuth(login, password)
    t0 = time.monotonic()  # 2.4a: how long a reading took and how many calls it made, for Security, Sources
    try:
        with web.client(cas, timeout=30) as c:
            get = pace.Calls(lambda path, body: fetch(c, base, path, auth, body) if body is not None else fetch(c, base, path, auth), _ON_CALL.get(), at)
            st, body = get("/api/clustermgmt/v4.0/config/clusters?$limit=1")
            if st == 401:
                raise Refused("Prism refused the user name or the password.")
            if st == 200:
                return _v4(get, deep) | {"took": round(time.monotonic() - t0, 1), "calls": get.n, "again": get.again, "at": get.at, "low": get.low, "lists": _lists(get)}
            if central:
                raise Refused(f"Prism Central answered {st} to its first call: nothing was read, and nothing changed. " + (
                    "It is busy: the next reading asks again." if st in (429, 503) else "Is it starting, or being updated? The next reading asks again."))
            st, body = get("/PrismGateway/services/rest/v2.0/cluster")
            if st == 401:
                raise Refused("Prism refused the user name or the password.")
            if st != 200:
                raise Refused(f"This does not answer like Prism Central (v4 API) or Prism Element (v2.0 API): {st}.")
            st2, hosts = get("/PrismGateway/services/rest/v2.0/hosts")
            return _v2(body, hosts.get("entities", []) if st2 == 200 else [])
    except httpx.HTTPError as e:
        raise Refused(f"Prism cannot be reached. {web.why(e)}") from None


# 2.5d: the lists a reading says to its page: the part of the reading, its name there, its address
LISTS = (("clusters", "Clusters", "/api/clustermgmt/v4.0/config/clusters"), ("hosts", "Nodes", "/api/clustermgmt/v4.0/config/hosts"),
         ("vms", "VMs on AHV", "/api/vmm/v4.0/ahv/config/vms"), ("vmsx", "VMs on ESXi", "/api/vmm/v4.0/esxi/config/vms"),
         ("subnets", "Subnets", "/api/networking/v4.0/config/subnets"), ("vpcs", "VPCs", "/api/networking/v4.0/config/vpcs"),
         ("fips", "Floating IPs", "/api/networking/v4.0/config/floating-ips"), ("containers", "Storage containers", "/api/clustermgmt/v4.0/config/storage-containers"),
         ("vgs", "Volume groups", "/api/volumes/v4.0/config/volume-groups"), ("iscsi", "iSCSI clients", "/api/volumes/v4.0/config/iscsi-clients"),
         ("cats", "Categories", "/api/prism/v4.0/config/categories"), ("secpols", "Security policies", "/api/microseg/v4.0/config/policies"),
         ("agroups", "Address groups", "/api/microseg/v4.0/config/address-groups"), ("sgroups", "Service groups", "/api/microseg/v4.0/config/service-groups"),
         ("pps", "Protection policies", "/api/datapolicies/v4.0/config/protection-policies"), ("plans", "Recovery plans", "/api/nutanix/v3/recovery_plans/list"),
         ("rps", "Recovery points", "/api/dataprotection/v4.0/config/recovery-points"), ("entities", "Versions (LCM)", "/api/lifecycle/v4.0/resources/entities"))


def _lists(get) -> dict[str, dict]:
    """What each list of the reading gave: {"n": read, "of": how many Prism Central has, "cut": why it stopped, "no": the refusal}."""
    return {part: get.lists[path] for part, _word, path in LISTS if path in get.lists}


def _itself(get, clusters: list[dict]) -> dict:
    """2.5a: this Prism Central, as it describes itself: its version, and the cluster it runs on. {} when it does not say.

    Its version comes with the clusters too, when it lists itself there; an account with few rights does not always see it.
    """
    try:
        rows = [x for x in _pages(get, "/api/prism/v4.0/config/domain-managers") if isinstance(x, dict)]
    except Refused:
        return {}
    ids = {c["id"] for c in clusters if c["pc"]}
    x = next((r for r in rows if r.get("extId") in ids), rows[0] if len(rows) == 1 else None)
    if x is None:
        return {}
    cfg = x.get("config") or {}
    return {"id": str(x.get("extId") or ""), "ver": str((cfg.get("buildInfo") or {}).get("version") or ""), "on": str(x.get("hostingClusterExtId") or "")}


def cluster_state(cfg: dict) -> list[str]:
    """2.5e: what Prism Central says of a cluster: [how it looks, the words]; nothing when it does not say."""
    if cfg.get("isAvailable") is False:
        return ["bad", "Not reachable"]
    mode = str(cfg.get("operationMode") or "")
    if mode == "READ_ONLY":
        return ["bad", "Read only"]
    return ["ok", "Running"] if cfg.get("isAvailable") else []


def host_state(h: dict) -> list[str]:
    """2.5e: what Prism Central says of a node.

    A wrong "Running" is worse than none: nodeStatus NORMAL only says that nobody removes the node, and the connection to the hypervisor is
    given for AHV. An ESXi host has its state from its vCenter.
    """
    hyp, node = h.get("hypervisor") or {}, str(h.get("nodeStatus") or "")
    if "REMOVED" in node:
        return ["warn", "Being removed"]
    if "MAINTENANCE" in str(hyp.get("state") or "") or "MAINTENANCE" in str(h.get("maintenanceState") or "").upper():
        return ["warn", "In maintenance"]
    if hyp.get("acropolisConnectionState") == "DISCONNECTED":
        return ["bad", "Disconnected"]
    if h.get("isDegraded"):
        return ["warn", "Degraded"]
    return ["ok", "Running"] if hyp.get("acropolisConnectionState") == "CONNECTED" else []


def cvm_state(h: dict) -> list[str]:
    """2.5e: what Prism Central says of the CVM of a node: in maintenance or in service; a node that is not well says it for its CVM too."""
    cvm, node = h.get("controllerVm") or {}, host_state(h)
    if cvm.get("isInMaintenanceMode"):
        return ["warn", "In maintenance"]
    return node if node and node[0] != "ok" else ["ok", "In service"] if cvm.get("isInMaintenanceMode") is False else []


def _v4(get, deep: bool = False) -> dict:
    clusters = []
    for x in _pages(get, "/api/clustermgmt/v4.0/config/clusters"):
        cfg, netw = x.get("config") or {}, x.get("network") or {}
        soft = {s.get("softwareType"): s.get("version") for s in cfg.get("clusterSoftwareMap") or []}
        clusters.append({"id": x.get("extId", ""), "name": x.get("name", ""), "ip": _ip(netw.get("externalAddress")), "pc": "PRISM_CENTRAL" in (cfg.get("clusterFunction") or []),
                         "aos": (cfg.get("buildInfo") or {}).get("version", ""), "ncc": soft.get("NCC", ""), "pcv": soft.get("PRISM_CENTRAL", ""),
                         "hyp": cfg.get("hypervisorTypes") or [], "dsip": _ip(netw.get("externalDataServiceIp")), "fqdn": str(netw.get("fqdn") or ""), "run": cluster_state(cfg)})
    own = _itself(get, clusters)
    hosts = []
    try:
        for h in _pages(get, "/api/clustermgmt/v4.0/config/hosts"):
            hyp = h.get("hypervisor") or {}
            hosts.append({"id": h.get("extId", ""), "name": h.get("hostName", ""), "ip": _ip(hyp.get("externalAddress")),
                          "cluster": (h.get("cluster") or {}).get("uuid", ""), "hyp": hyp.get("fullName", ""),
                          "cvm": _ip((h.get("controllerVm") or {}).get("externalAddress")), "ipmi": _ip((h.get("ipmi") or {}).get("ip")), "nics": [],
                          # 2.1: what each node has, added up for its cluster when Prism gives no statistics
                          "cores": _num(h.get("numberOfCpuCores")), "threads": _num(h.get("numberOfCpuThreads")), "hz": _num(h.get("cpuCapacityHz")),
                          "mem": _num(h.get("memorySizeBytes")), "cpu": str(h.get("cpuModel") or "")[:80], "run": host_state(h), "cvmrun": cvm_state(h)})
    except Refused:
        pass  # older Prism Central: the clusters are enough
    vswitches: list[dict] | None = None
    if deep:
        pcs = {c["id"] for c in clusters if c["pc"]}
        for h in hosts:
            if h["cluster"] in pcs or not h["id"]:
                continue
            try:
                for n in _pages(get, f"/api/clustermgmt/v4.0/config/clusters/{h['cluster']}/hosts/{h['id']}/host-nics"):
                    sw = (n.get("attachedSwitchInterfaceList") or [{}])[0] or {}
                    h["nics"].append({"id": n.get("extId", ""), "name": str(n.get("name") or ""), "mac": str(n.get("macAddress") or ""),
                                      "vs": str(n.get("virtualSwitchExtId") or ""), "sw": str(n.get("switchDeviceId") or ""),
                                      "swip": _ip(n.get("switchManagementIp")) or _ip(sw.get("switchManagementAddress")),
                                      "port": str(sw.get("switchInterfaceName") or n.get("switchPortId") or "")})
            except Refused:
                pass  # this node's cards: not this time
        try:
            vswitches = []
            for v in _pages(get, "/api/networking/v4.0/config/virtual-switches"):
                cards: dict[str, list[str]] = {}
                for cl in v.get("clusters") or []:
                    for h in cl.get("hosts") or []:
                        cards[h.get("extId", "")] = [x if isinstance(x, str) else x.get("hostNicExtId", "") for x in h.get("hostNics") or []]
                vswitches.append({"id": v.get("extId", ""), "name": str(v.get("name") or ""), "mode": str(v.get("bondMode") or ""), "mtu": v.get("mtu"),
                                  "default": bool(v.get("isDefault")), "cards": cards})
        except Refused:
            vswitches = None  # no answer from the networking API: the network of the nodes stays as it is
    entities = []
    try:
        for e in _pages(get, "/api/lifecycle/v4.0/resources/entities"):
            loc = e.get("locationInfo") or {}
            avail = [a.get("version", "") for a in e.get("availableVersions") or [] if a.get("version")]
            entities.append({"model": e.get("entityModel", ""), "version": e.get("entityVersion", ""), "type": e.get("entityType", ""), "cluster": e.get("clusterExtId", ""),
                             "where": loc.get("locationType", ""), "place": loc.get("locationName", ""), "avail": avail, "stale": bool(e.get("hasPreviousInventoryFailed"))})
    except Refused:
        pass  # no LCM answer: the versions of the clusters and nodes still come
    return {"kind": "pc", "clusters": clusters, "hosts": hosts, "entities": entities, "vswitches": vswitches, "own": own,
            **inventory(get, [c["id"] for c in clusters if not c["pc"] and c["id"]])}


# ---------- 2.1: what runs on the clusters of a Prism Central

def _num(v) -> float | int | None:
    """A number from Prism: a number, or a v4 statistic, a list of {"value", "timestamp"} whose newest value is taken."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, list):
        pts = sorted((str(x.get("timestamp") or ""), x["value"]) for x in v if isinstance(x, dict) and isinstance(x.get("value"), (int, float)) and not isinstance(x.get("value"), bool))
        return pts[-1][1] if pts else None
    return None


def _try(f, *a):
    """One part of the inventory, or None when Prism does not give it (refused, older Prism, not licensed)."""
    try:
        return f(*a)
    except (Refused, KeyError, TypeError, ValueError, AttributeError):
        return None


def _cidr(ip: str, prefix) -> str:
    try:
        return str(ipaddress.ip_network(f"{ip}/{int(prefix)}", strict=False)) if ip and prefix is not None else ""
    except ValueError:
        return ""


def _subnets(get) -> list[dict]:
    out = []
    for x in _pages(get, "/api/networking/v4.0/config/subnets"):
        v4 = (((x.get("ipConfig") or [{}])[0] or {}).get("ipv4")) or {}
        sn = v4.get("ipSubnet") or {}
        ip = str((sn.get("ip") or {}).get("value") or "")
        pool = [[_ip({"ipv4": p.get("startIp")}), _ip({"ipv4": p.get("endIp")})] for p in v4.get("poolList") or [] if isinstance(p, dict)]
        vlan = x.get("networkId")
        out.append({"id": str(x.get("extId") or ""), "name": str(x.get("name") or "")[:80], "type": str(x.get("subnetType") or "VLAN").upper(),
                    "vlan": str(vlan) if isinstance(vlan, int) and not isinstance(vlan, bool) and 0 <= vlan <= 4094 else "",
                    "cluster": str(x.get("clusterReference") or ""), "cidr": _cidr(ip, sn.get("prefixLength", (sn.get("ip") or {}).get("prefixLength"))),
                    "gw": str((v4.get("defaultGatewayIp") or {}).get("value") or ""), "pool": [p for p in pool if p[0] and p[1]][:64],
                    "vpc": str(x.get("vpcReference") or ""), "ext": bool(x.get("isExternal")), "nat": x.get("isNatEnabled"), "vs": str(x.get("virtualSwitchReference") or "")})
    return out


def _vm_ips(nic: dict) -> list[str]:
    ni = nic.get("networkInfo") or {}
    found = [((ni.get("ipv4Config") or {}).get("ipAddress") or {}).get("value")]
    found += [(a or {}).get("value") for a in (ni.get("ipv4Info") or {}).get("learnedIpAddresses") or []]
    found += [(a or {}).get("value") for a in (ni.get("ipAddressInfo") or {}).get("ipv4Addresses") or []]  # 2.5d: a VM on ESXi (vmm.v4.esxi.config.Nic)
    found += [(a or {}).get("value") if isinstance(a, dict) else a for a in nic.get("ipAddresses") or []]
    return [str(a) for a in dict.fromkeys(found) if a]


def _disks(x: dict) -> list[list]:
    """2.2: each disk of a VM: [bus.index, bytes, container extId, volume group extId]. CD-ROMs are not disks."""
    out = []
    for d in x.get("disks") or []:
        if not isinstance(d, dict):
            continue
        a, b = d.get("diskAddress") or {}, d.get("backingInfo") or {}
        out.append([f"{str(a.get('busType') or 'disk').lower()}.{a.get('index', len(out))}", _num(b.get("diskSizeBytes")) or 0,
                    str((b.get("storageContainer") or {}).get("extId") or ""), str(b.get("volumeGroupExtId") or "")])
    return out[:256]


def _system(x: dict) -> list[str]:
    """2.5d: the system of a VM and who says it: its guest tools, else, on ESXi, its vCenter."""
    tools = x.get("guestTools") or x.get("nutanixGuestTools") or {}
    if isinstance(tools, dict) and tools.get("guestOsVersion"):
        return [str(tools["guestOsVersion"])[:120], "Nutanix Guest Tools"]
    return [str(x["guestOsName"])[:120], "vCenter"] if x.get("guestOsName") else ["", ""]


def _vms(get, path: str, hyp: str) -> list[dict]:
    out = []
    for x in _pages(get, path):
        cpu = _num(x.get("numCpus")) or (_num(x.get("numSockets")) or 1) * (_num(x.get("numCoresPerSocket")) or 1) * (_num(x.get("numThreadsPerCore")) or 1)
        nics = [n for n in x.get("nics") or [] if isinstance(n, dict)]
        subs = [str((((n.get("networkInfo") or {}).get("subnet") or {}).get("extId")) or "") for n in nics]
        out.append({"id": str(x.get("extId") or ""), "name": str(x.get("name") or "")[:80], "hyp": hyp, "cluster": str((x.get("cluster") or {}).get("extId") or ""),
                    "power": str(x.get("powerState") or ""), "cpu": int(cpu), "mem": _num(x.get("memorySizeBytes")) or 0, "os": _system(x),
                    "subs": [s for s in subs if s], "ips": [a for n in nics for a in _vm_ips(n)][:64],
                    "owner": str((((x.get("ownershipInfo") or {}).get("owner")) or {}).get("extId") or ""), "project": "",
                    # 2.2: for the page of the VM
                    "nids": [str(n.get("extId") or "") for n in nics][:CARDS],  # 2.5a: the card a floating IP names; not kept
                    "pgs": [str(((n.get("networkInfo") or {}).get("portGroupInfo") or {}).get("name") or "")[:80] for n in nics][:CARDS],  # 2.5d: on ESXi, a port group in place of a subnet
                    "nics": [[s, _vm_ips(n)[:32]] for s, n in zip(subs, nics, strict=True)][:CARDS], "host": str((x.get("host") or {}).get("extId") or ""),
                    "cats": [str(c.get("extId")) for c in x.get("categories") or [] if isinstance(c, dict) and c.get("extId")][:200], "disks": _disks(x)})
    return out


def _vpcs(get) -> list[dict]:
    """2.2: the VPCs of Flow Virtual Networking: their external subnets, and whether they announce routable prefixes (No-NAT)."""
    out = []
    for x in _pages(get, "/api/networking/v4.0/config/vpcs"):
        exts = [str(e.get("subnetReference") or "") for e in x.get("externalSubnets") or [] if isinstance(e, dict)]
        out.append({"id": str(x.get("extId") or ""), "name": str(x.get("name") or "")[:63], "exts": [e for e in exts if e], "routed": bool(x.get("externallyRoutablePrefixes"))})
    return out


def _fips(get) -> list[dict]:
    """2.5a: the floating IPs of the VPCs: the address outside, then the private address or the card of the VM it goes to."""
    out = []
    for x in _pages(get, "/api/networking/v4.0/config/floating-ips"):
        a = x["association"] if isinstance(x.get("association"), dict) else {}
        out.append({"ext": str(x.get("floatingIpValue") or "") or _ip(x.get("floatingIp")), "int": str(x.get("privateIp") or "") or _ip(a.get("privateIp")),
                    "vpc": str(x.get("vpcReference") or a.get("vpcReference") or ""), "nic": str(x.get("vmNicReference") or a.get("vmNicReference") or "")})
    return [f for f in out if f["ext"]]


def _fips_of(vpc: str, fips: list[dict], vms: list[dict], subs: set[str]) -> list[dict]:
    """The floating IPs of one VPC as VPCs and overlay keeps them: {"ext", "int", "vm"}. One that goes nowhere is left out."""
    cards = {i: (v["name"], ips) for v in vms for i, (_, ips) in zip(v.get("nids") or [], v["nics"], strict=False) if i}
    out = []
    for f in fips:
        name, ips = cards.get(f["nic"], ("", []))
        ip = f["int"] or (ips[0] if ips else "")
        if f["vpc"] == vpc and ip:
            name = name or next((v["name"] for v in vms for sub, a in v["nics"] if sub in subs and ip in a), "")
            out.append({"ext": f["ext"], "int": ip, "vm": name[:60]})
    return sorted(out, key=lambda f: [int(n) if n.isdigit() else 0 for n in f["ext"].split(".")])[:2000]


def _categories(get) -> tuple[dict[str, str], list[str], dict[str, str]]:
    """2.2: category extId -> "Key: Value", such as AppType: Web. 2.5d: and the ids of those someone made (USER), not those Prism comes with.

    2.5g: and the user who owns each one (`ownerUuid`), for Clean up by owner.
    """
    rows = [x for x in _pages(get, "/api/prism/v4.0/config/categories") if x.get("extId")]
    return ({str(x["extId"]): f"{x.get('key', '')}: {x.get('value', '')}"[:120] for x in rows}, [str(x["extId"]) for x in rows if str(x.get("type") or "").upper() == "USER"],
            {str(x["extId"]): str(x["ownerUuid"]) for x in rows if x.get("ownerUuid")})


def _policies(get) -> list[dict]:
    """2.2: the protection policies of a Prism Central: the categories they protect, the shortest RPO, the clusters they replicate to."""
    out = []
    for x in _pages(get, "/api/datapolicies/v4.0/config/protection-policies"):
        where = {}
        for loc in x.get("replicationLocations") or []:
            if isinstance(loc, dict):
                cls = ((loc.get("replicationSubLocation") or {}).get("clusterExtIds") or {})
                cls = cls.get("clusterExtIds") if isinstance(cls, dict) else cls
                where[str(loc.get("label") or "")] = [str(c) for c in cls or []] if isinstance(cls, list) else []
        rpo, to, frm = None, [], []
        for r in x.get("replicationConfigurations") or []:
            if not isinstance(r, dict):
                continue
            v = _num((r.get("schedule") or {}).get("recoveryPointObjectiveTimeSeconds"))
            rpo = v if v is not None and (rpo is None or v < rpo) else rpo
            frm += where.get(str(r.get("sourceLocationLabel") or ""), [])
            if r.get("remoteLocationLabel"):
                to += where.get(str(r["remoteLocationLabel"]), []) or [str(r["remoteLocationLabel"])]
        out.append({"id": str(x.get("extId") or ""), "name": str(x.get("name") or "")[:80], "cats": [str(c) for c in x.get("categoryIds") or []][:200], "rpo": rpo,
                    "owner": str(x.get("ownerExtId") or ""),  # 2.5g: Clean up by owner
                    "from": sorted(set(frm))[:64], "to": sorted(set(to))[:64]})
    return out


EVERY = {"MINUTELY": "minute", "HOURLY": "hour", "DAILY": "day", "WEEKLY": "week", "MONTHLY": "month"}


def _pds(get, cluster: str) -> list[dict]:
    """2.2: the protection domains of one Prism Element, through its Prism Central (proxyClusterUuid)."""
    st, body = get(f"/PrismGateway/services/rest/v2.0/protection_domains?proxyClusterUuid={cluster}")
    if st != 200 or not isinstance(body, dict):
        raise Refused(f"Prism answered {st} to the protection domains.")
    out = []
    for x in body.get("entities") or []:
        if not isinstance(x, dict) or x.get("metro_avail"):
            continue
        sch = []
        for c in x.get("cron_schedules") or []:
            if isinstance(c, dict) and EVERY.get(str(c.get("type"))):
                n = int(_num(c.get("every_nth")) or 1)
                sch.append(f"every {n} {EVERY[str(c['type'])]}{'s' if n > 1 else ''}")
        vgs = [str(g.get("uuid") or g.get("name") or "")[:80] for g in x.get("volume_groups") or [] if isinstance(g, dict)]  # 2.5d: a volume group it protects is not deleted here
        out.append({"name": str(x.get("name") or "")[:80], "on": bool(x.get("active")), "vms": [str(v.get("vm_name") or "")[:80] for v in x.get("vms") or [] if isinstance(v, dict)][:5000],
                    "every": ", ".join(sch[:3]), "to": [str(r)[:80] for r in x.get("remote_site_names") or []][:6]} | ({"vgs": vgs} if vgs else {}))
    return out


def _each(get, f, ids: list) -> dict:
    """f(get, id) for each id, a few at a time: {id: what it gave}. One that is refused is left out.

    The first ones are asked alone: when three are refused, the account may not read them, and the others are not asked.
    """
    out, n = {}, 0
    while n < len(ids) and not out and n < 3:
        x = _try(f, get, ids[n])
        out |= {ids[n]: x} if x is not None else {}
        n += 1
    if not out:
        return {}
    more = ids[n:]
    return out | {i: x for i, x in zip(more, get.many(lambda i: _try(f, get, i), more), strict=True) if x is not None}


def _all_pds(get, ids: list[str]) -> dict[str, list[dict]] | None:
    return _each(get, _pds, ids) or (None if ids else {})


def _users(get) -> dict[str, str]:
    return {str(u.get("extId")): str(u.get("username") or u.get("displayName") or "")[:80] for u in _pages(get, "/api/iam/v4.0/authn/users") if u.get("extId")}


def _v3_owners(get) -> dict[str, tuple[str, str]]:
    """VM uuid -> (project, owner), from the v3 list: the v4 API of most Prism Centrals does not give the project of a VM."""
    out: dict[str, tuple[str, str]] = {}
    for e in _v3(get, "/api/nutanix/v3/vms/list", "vm"):
        m = e.get("metadata") or {}
        if m.get("uuid"):
            out[m["uuid"]] = (str((m.get("project_reference") or {}).get("name") or "")[:80], str((m.get("owner_reference") or {}).get("name") or "")[:80])
    return out


def _containers(get) -> list[dict]:
    out = []
    for x in _pages(get, "/api/clustermgmt/v4.0/config/storage-containers"):
        out.append({"id": str(x.get("containerExtId") or x.get("extId") or ""), "name": str(x.get("name") or "")[:80], "cluster": str(x.get("clusterExtId") or ""),
                    "pool": str(x.get("storagePoolExtId") or ""), "max": _num(x.get("maxCapacityBytes")), "rf": _num(x.get("replicationFactor")),
                    "comp": bool(x.get("isCompressionEnabled")), "dedup": str(x.get("onDiskDedup") or ""), "ec": str(x.get("erasureCode") or ""),
                    "internal": bool(x.get("isInternal")), "used": None, "owner": str(x.get("ownerExtId") or ""),  # 2.5g: its owner, for Clean up
                    # 2.5a: to make the same container elsewhere (Same name on every cluster, New storage container)
                    "adv": _num(x.get("logicalAdvertisedCapacityBytes")), "res": _num(x.get("logicalExplicitReservedCapacityBytes")), "delay": _num(x.get("compressionDelaySecs"))})
    return out


def _since() -> str:
    end = dt.datetime.now(dt.UTC).replace(microsecond=0, second=0)
    t = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    return f"$startTime={t(end - dt.timedelta(hours=1))}&$endTime={t(end)}&$samplingInterval=3600&$statType=LAST"


def _stat(get, path: str) -> dict:
    st, body = get(f"{path}?{_since()}")
    if st != 200:
        raise Refused(f"Prism answered {st} to {path}.")
    data = body.get("data")
    data = (data[0] if data else {}) if isinstance(data, list) else data or {}
    return {k: n for k, v in data.items() if (n := _num(v)) is not None}


def _stats(get, ids: list[str]) -> dict[str, dict]:
    out = {}
    for i, x in _each(get, lambda g, i: _stat(g, f"/api/clustermgmt/v4.0/stats/clusters/{i}"), ids).items():
        out[i] = {"hz": x.get("cpuCapacityHz"), "hzUsed": x.get("cpuUsageHz"), "cpuPpm": x.get("hypervisorCpuUsagePpm"),
                  "mem": x.get("memoryCapacityBytes"), "memUsed": x.get("overallMemoryUsageBytes"), "memPpm": x.get("aggregateHypervisorMemoryUsagePpm"),
                  "sto": x.get("storageCapacityBytes"), "stoUsed": x.get("storageUsageBytes"), "stoFree": x.get("freePhysicalStorageBytes"),
                  "logical": x.get("logicalStorageUsageBytes")}
    if ids and not out:
        raise Refused("no statistics")
    return out


def _vgs(get) -> list[dict]:
    """The volume groups, with their disks and their size. 2.5d: each one's (Kubernetes makes one for each volume), and the iSCSI clients connected to it."""
    out = [{"id": str(x.get("extId") or ""), "name": str(x.get("name") or "")[:80], "cluster": str(x.get("clusterReference") or ""),
            "share": str(x.get("sharingStatus") or ""), "size": None, "disks": None, "tn": str(x.get("targetName") or "").lower(),
            "descr": " ".join(str(x.get("description") or "").split())[:200], "use": str(x.get("usageType") or ""), "hid": bool(x.get("isHidden")), "cl": None,
            "at": "" if str(x.get("attachmentType") or "NONE").upper() in ("NONE", "$UNKNOWN", "$REDACTED") else str(x["attachmentType"])}
           for x in _pages(get, "/api/volumes/v4.0/config/volume-groups")]
    had = _each(get, lambda g, i: _pages(g, f"/api/volumes/v4.0/config/volume-groups/{i}/disks"), [v["id"] for v in out if v["id"]])
    for v in out:
        if v["id"] in had:
            v["disks"] = len(had[v["id"]])
            v["size"] = sum(_num(d.get("diskSizeBytes")) or 0 for d in had[v["id"]])
            v["ctrs"] = sorted({str(d.get("storageContainerId") or "") for d in had[v["id"]]} - {""})  # 2.6d: the containers its disks are in
    clients = _try(_iscsi, get)
    if clients is not None and not get.lists["/api/volumes/v4.0/config/iscsi-clients"]["cut"]:  # half of them would make a volume group look not used
        _connect(out, clients)
    return out


def _iscsi(get) -> list[dict]:
    """2.5d: the iSCSI clients of a Prism Central: their name (IQN), their address when it has one, the targets they are connected to."""
    out = []
    for x in _pages(get, "/api/volumes/v4.0/config/iscsi-clients"):
        at = x["iscsiInitiatorNetworkId"] if isinstance(x.get("iscsiInitiatorNetworkId"), dict) else {}
        to = [str(t.get("iscsiTargetName") or "").lower() for k in ("attachedTargets", "targetParams") for t in x.get(k) or [] if isinstance(t, dict)]
        out.append({"n": str(x.get("iscsiInitiatorName") or "")[:200], "ip": _ip(at) or str((at.get("fqdn") or {}).get("value") or "")[:120], "to": [t for t in dict.fromkeys(to) if t]})
    return out


def _connect(vgs: list[dict], clients: list[dict]) -> None:
    """Put each client on its volume groups: the target of one holds its uuid, else it ends with its target name or its name ("iqn...:vg1-tgt0")."""
    by_id, by_name = {v["id"].lower(): v for v in vgs if v["id"]}, {}
    for v in vgs:
        v["cl"] = []
        for n in (v["tn"], v["name"].lower()):
            if n:
                by_name.setdefault(n, v)
    for c in clients:
        for t in c["to"]:
            last = re.sub(r"-tgt\d+$", "", t.rsplit(":", 1)[-1])
            v = next((by_id[u] for u in UUID.findall(t) if u in by_id), None) or by_name.get(t) or by_name.get(last)
            if v is not None and not any((x["n"], x["ip"]) == (c["n"], c["ip"]) for x in v["cl"]):
                v["cl"].append({"n": c["n"], "ip": c["ip"]})


def _ports(sp: dict) -> list[str]:
    """2.3c: the ports of a rule of a security policy, as "TCP 443" or "UDP 5000-5010"; "any" when every protocol is allowed."""
    if sp.get("isAllProtocolAllowed"):
        return ["any"]
    out = []
    for proto, key in (("TCP", "tcpServices"), ("UDP", "udpServices")):
        for r in sp.get(key) or []:
            if isinstance(r, dict):
                a, b = r.get("startPort"), r.get("endPort")
                out.append(f"{proto} {a}" if a == b or b is None else f"{proto} {a}-{b}")
    if sp.get("icmpServices"):
        out.append("ICMP")
    return out[:128]


def _subnet(x) -> str:
    x = x if isinstance(x, dict) else {}
    return f"{x.get('value')}/{x.get('prefixLength')}" if x.get("value") else ""


def _secpols(get) -> list[dict]:
    """2.3c: the Flow security policies of a Prism Central: their type and state, the categories they secure, and each rule in short.

    The microseg v4 API; a rule is kept as {"t": its type, "src" and "dst": category extIds, "net": subnets, "all": from or to anything,
    "ports"}. Isolation rules keep their two groups in src and dst.
    """
    out = []
    for x in _pages(get, "/api/microseg/v4.0/config/policies"):
        secured, rules = {str(g) for g in x.get("securedGroups") or [] if g}, []
        for r in x.get("rules") or []:
            if not isinstance(r, dict):
                continue
            sp, kind = r.get("spec") or {}, str(r.get("type") or "")
            secured |= {str(g) for g in sp.get("securedGroupCategoryReferences") or [] if g}
            if kind == "TWO_ENV_ISOLATION":
                rules.append({"t": kind, "src": [str(g) for g in sp.get("firstIsolationGroup") or []], "dst": [str(g) for g in sp.get("secondIsolationGroup") or []]})
                continue
            rules.append({"t": kind, "src": [str(g) for g in sp.get("srcCategoryReferences") or []], "dst": [str(g) for g in sp.get("destCategoryReferences") or []],
                          "net": [n for n in (_subnet(sp.get("srcSubnet")), _subnet(sp.get("destSubnet"))) if n],
                          "all": "ALL" in (sp.get("srcAllowSpec"), sp.get("destAllowSpec")), "in": _inbound(sp),
                          "act": str(sp.get("securedGroupAction") or ""), "ports": _ports(sp),
                          # 2.4a, for Security: the part of the secured group the rule is for, each end apart, and the groups it names
                          "sec": [str(g) for g in sp.get("securedGroupCategoryReferences") or [] if g],
                          "snet": _subnet(sp.get("srcSubnet")), "dnet": _subnet(sp.get("destSubnet")),
                          "sall": sp.get("srcAllowSpec") == "ALL", "dall": sp.get("destAllowSpec") == "ALL",
                          "sag": [str(g) for g in sp.get("srcAddressGroupReferences") or [] if g], "dag": [str(g) for g in sp.get("destAddressGroupReferences") or [] if g],
                          "svc": [str(g) for g in sp.get("serviceGroupReferences") or [] if g]})
        out.append({"id": str(x.get("extId") or ""), "name": str(x.get("name") or "")[:80], "type": str(x.get("type") or ""), "state": str(x.get("state") or ""),
                    "by": str(x.get("createdBy") or "")[:80],  # 2.5g: who made it, for Clean up by owner
                    "secured": sorted(secured)[:200], "rules": rules[:1000], "hits": bool(x.get("isHitlogEnabled"))})
    return out


def _inbound(sp: dict) -> bool:
    """An application rule that names where traffic comes from is inbound; one that names where it goes is outbound."""
    return bool(sp.get("srcCategoryReferences") or sp.get("srcSubnet") or sp.get("srcAllowSpec") == "ALL" or sp.get("srcAddressGroupReferences"))


def _nets(x: dict) -> list[str]:
    """2.4a: the subnets and ranges of an address group: "10.68.0.0/16", "10.0.0.1-10.0.0.9"."""
    out = [n for n in (_subnet(a) for a in x.get("ipv4Addresses") or []) if n]
    for r in x.get("ipRanges") or []:
        a, b = (_ip(r.get("startIp")), _ip(r.get("endIp"))) if isinstance(r, dict) else ("", "")
        if a and b:
            out.append(f"{a}-{b}")
    return out[:2000]


def _addrgroups(get) -> list[dict]:
    """2.4a: the address groups of Flow: name and the addresses they hold."""
    return [{"id": str(x.get("extId") or ""), "name": str(x.get("name") or "")[:120], "nets": _nets(x)} for x in _pages(get, "/api/microseg/v4.0/config/address-groups")]


def _svcgroups(get) -> list[dict]:
    """2.4a: the service groups of Flow: name and ports, as "TCP 443"."""
    return [{"id": str(x.get("extId") or ""), "name": str(x.get("name") or "")[:120], "ports": _ports(x)} for x in _pages(get, "/api/microseg/v4.0/config/service-groups")]


def _rps(get, want: set[str] | None = None) -> dict[str, dict]:
    """2.3c: the newest recovery point of each VM (dataprotection v4): when it was taken, its kind, and the clusters that keep it.

    2.5d: the newest 1,000, then more of them until each VM of want (those a policy protects) has its last copy, 10,000 at most: where a
    VM is copied every hour, the last copy of one copied once a day is far in the list.
    """
    out: dict[str, dict] = {}
    n, left = [0], set(want or ())

    def enough(rows: list[dict]) -> bool:
        n[0] += len(rows)
        for x in rows:
            left.difference_update(str(v.get("vmExtId") or "") for v in x.get("vmRecoveryPoints") or [] if isinstance(v, dict))
        return n[0] >= RP_MOST or (n[0] >= RP_LEAST and not left)
    for x in _pages(get, "/api/dataprotection/v4.0/config/recovery-points?$orderby=creationTime desc", enough):
        at = str(x.get("creationTime") or "")
        where = [str(r.get("locationExtId") or "") for r in x.get("locationReferences") or [] if isinstance(r, dict) and r.get("locationExtId")]
        for v in x.get("vmRecoveryPoints") or []:
            vid = str((v or {}).get("vmExtId") or "") if isinstance(v, dict) else ""
            if vid and at and (vid not in out or at > out[vid]["at"]):
                out[vid] = {"at": at, "kind": str(x.get("recoveryPointType") or ""), "where": where[:4], "n": out.get(vid, {}).get("n", 0) + 1}
            elif vid in out:
                out[vid]["n"] += 1
    return out


def _plans(get) -> list[dict]:
    """2.3c: the recovery plans of a Prism Central, from the v3 API (v4 has none yet).

    Each: its uuid, name and state, its stages (the categories and VMs each one starts, and the wait after it), its availability
    zones with their clusters, and its network mappings (for each zone, the recovery and the test network).
    """
    out = []
    for e in _v3(get, "/api/nutanix/v3/recovery_plans/list", "recovery_plan", 250):
        spec = e.get("spec") or {}
        res = spec.get("resources") or {}
        par = res.get("parameters") or {}
        stages = []
        for s in res.get("stage_list") or []:
            ents = (((s or {}).get("stage_work") or {}).get("recover_entities") or {}).get("entity_info_list") or []
            cats = [f"{ck}: {v}" for x in ents if isinstance(x, dict) for ck, vs in (x.get("categories") or {}).items() for v in ([vs] if isinstance(vs, str) else vs or [])]
            both = [[f"{ck}: {v}" for ck, v in x["categories"].items()] for x in ents
                    if isinstance(x, dict) and len(x.get("categories") or {}) > 1 and all(isinstance(v, str) for v in x["categories"].values())]
            vms = [str(r.get("name") or r.get("uuid") or "") for x in ents if isinstance(x, dict) and isinstance(r := x.get("any_entity_reference"), dict)]
            stages.append({"cats": cats[:200], "vms": vms[:2000], "delay": int(_num((s or {}).get("delay_time_secs")) or 0)} | ({"all": both[:200]} if both else {}))
        zones = [{"az": str(z.get("availability_zone_url") or ""), "cls": [str(c.get("uuid") or "") for c in z.get("cluster_reference_list") or [] if isinstance(c, dict)]}
                 for z in par.get("availability_zone_list") or [] if isinstance(z, dict)]
        maps = []
        for m in par.get("network_mapping_list") or []:
            maps.append([{"az": str(z.get("availability_zone_url") or ""), "net": str((z.get("recovery_network") or {}).get("name") or ""),
                          "test": str((z.get("test_network") or {}).get("name") or ""),
                          "cls": [str(c.get("uuid") or "") for c in z.get("cluster_reference_list") or [] if isinstance(c, dict)]}
                         for z in (m or {}).get("availability_zone_network_mapping_list") or [] if isinstance(z, dict)])
        out.append({"id": str((e.get("metadata") or {}).get("uuid") or ""), "name": str(spec.get("name") or "")[:80], "state": str((e.get("status") or {}).get("state") or ""),
                    "owner": str(((e.get("metadata") or {}).get("owner_reference") or {}).get("name") or "")[:80],  # 2.5g: Clean up by owner
                    "stages": stages[:100], "zones": zones[:8], "maps": maps[:1000], "primary": int(_num(par.get("primary_location_index")) or 0),
                    "ver": int(_num((e.get("metadata") or {}).get("spec_version")) or 0)})
    return out


def inventory(get, cluster_ids: list[str]) -> dict:
    """2.1: subnets, VMs, containers, volume groups and statistics of a Prism Central. A part it does not give is None.

    2.5d: novms: the hypervisors whose VMs it did not give. Their clusters keep the VMs of the reading before.
    """
    from . import nas, prismpw

    # 2.6a: the lists are asked at the same time, within the calls this reading may make (Calls at a time); they are put together after
    one = {"ahv": lambda: _vms(get, "/api/vmm/v4.0/ahv/config/vms", "AHV"), "esx": lambda: _vms(get, "/api/vmm/v4.0/esxi/config/vms", "ESXi"),
           "users": lambda: _users(get), "v3": lambda: _v3_owners(get), "containers": lambda: _containers(get), "cats": lambda: _categories(get), "pps": lambda: _policies(get),
           "subnets": lambda: _subnets(get), "vgs": lambda: _vgs(get), "stats": lambda: _stats(get, cluster_ids), "pds": lambda: _all_pds(get, cluster_ids),
           "vpcs": lambda: _vpcs(get), "fips": lambda: _fips(get), "secpols": lambda: _secpols(get), "plans": lambda: _plans(get),  # 2.3c: for the map of the whole company
           "agroups": lambda: _addrgroups(get), "sgroups": lambda: _svcgroups(get),  # 2.4a: for Security
           "files": lambda: nas.read_files(get), "objstores": lambda: nas.read_objects(get),  # 2.7e: Nutanix Files and Objects, reading only
           "sysusers": lambda: prismpw.read(get)}  # 2.7e: the system users and the age of their passwords, reading only
    got = dict(zip(one, get.many(lambda k: _try(one[k]), list(one)), strict=True))
    ahv, esx, users, containers, pps = got["ahv"], got["esx"], got["users"], got["containers"], got["pps"]
    vms, novms = None, [h for h, x in (("AHV", ahv), ("ESXi", esx)) if x is None]
    if ahv is not None or esx is not None:
        vms, users, v3 = (ahv or []) + (esx or []), users or {}, got["v3"] or {}  # 2.5g: the users always: the owners of containers, policies and categories too
        for v in vms:
            project, owner = v3.get(v["id"], ("", ""))
            v["owner"], v["project"] = users.get(v["owner"]) or owner, project
    if containers is not None:
        sizes = _each(get, lambda g, i: _stat(g, f"/api/clustermgmt/v4.0/stats/storage-containers/{i}"), [x["id"] for x in containers if not x["internal"] and x["id"]])
        for x in containers:  # the size used of each container: one request each
            if x["id"] in sizes:
                x["used"] = sizes[x["id"]].get("storageUsageBytes", sizes[x["id"]].get("controllerUserBytes"))
    cats, own, cowners = got["cats"] or (None, [], {})
    kept = {c for p in pps or [] for c in p["cats"]}
    return {k: got[k] for k in ("subnets", "vgs", "stats", "pds", "vpcs", "fips", "secpols", "plans", "agroups", "sgroups", "files", "objstores", "sysusers")} | {
        "vms": vms, "novms": novms, "containers": containers, "cats": cats, "catown": own, "catowners": cowners, "pps": pps,
        "users": users,  # 2.5g: the people Prism names, for Clean up by owner
        "rps": _try(_rps, get, {v["id"] for v in vms or [] if kept & set(v["cats"])})}  # 2.3c: the last copy of each protected VM


def _v2(c: dict, hosts: list) -> dict:
    cl = {"id": c.get("uuid", ""), "name": c.get("name", ""), "ip": c.get("cluster_external_ipaddress") or "", "pc": False,
          "aos": c.get("version", ""), "ncc": c.get("ncc_version", ""), "pcv": "", "hyp": c.get("hypervisor_types") or [],
          "dsip": c.get("cluster_external_data_services_ipaddress") or "", "fqdn": c.get("cluster_fqdn") or ""}
    return {"kind": "pe", "clusters": [cl], "entities": [], "vswitches": None,  # a Prism Element alone: nodes and CVMs, not their network
            "hosts": [{"id": h.get("uuid", ""), "name": h.get("name", ""), "ip": h.get("hypervisor_address", ""), "cluster": cl["id"], "hyp": h.get("hypervisor_full_name", ""),
                       "cvm": h.get("service_vmexternal_ip") or "", "ipmi": h.get("ipmi_address") or "", "nics": []} for h in hosts]}


# ---------- what IT Factory does with it

def _newest(values: list[str]) -> str:
    def key(v: str):
        return [int(p) if p.isdigit() else -1 for p in re.split(r"[.\-]", v)]
    vs = [v for v in values if clean(v)]
    return max(vs, key=key) if vs else ""


def _set(e: Element, found: dict[str, tuple[str, str]], when: str, by: str = "", lcm: set[str] | None = None) -> list[str]:
    """Put the versions found in a component. found: product -> (version, newest available, None when LCM was not read). by: who said it, when not Prism.

    lcm: the products of found that LCM gave (2.6c), when LCM was read whole: one LCM gave before and gives no more goes.
    Gives the changes, in words.
    """
    meta = dict(e.meta or {})
    vers = [dict(x) for x in meta.get("vers") or []]
    src, upd, who = dict(meta.get("vsrc") or {}), dict(meta.get("upd") or {}), dict(meta.get("vby") or {})
    words = []
    for product, (version, avail) in found.items():
        v = clean(version)
        if not v:
            continue
        old = next((x for x in vers if x["product"] == product), None)
        moved = old is not None and old["version"] != v
        if old is None:
            vers.append({"product": product, "version": v})
            words.append(f"{product} {v}")
        elif moved:
            words.append(f"{product} {old['version']} → {v}")
            old["version"] = v
        src[product] = when
        if by:
            who[product] = by
        else:
            who.pop(product, None)
        a = clean(avail)
        if a and a != v:
            upd[product] = a
        elif avail is not None or moved:  # None: LCM was not read, what it had found stays
            upd.pop(product, None)
    if lcm is not None:
        for product in sorted(set(meta.get("vlcm") or []) - lcm):
            if product not in found and product in src and not who.get(product):  # one typed by an admin is no longer from Prism: it stays
                vers = [x for x in vers if x["product"] != product]
                src.pop(product, None)
                upd.pop(product, None)
                words.append(f"{product} gone from LCM")
        meta["vlcm"] = sorted(lcm)
    meta |= {"vers": vers, "vsrc": src, "upd": upd, "vby": who}
    e.meta = {k: v for k, v in meta.items() if k != "vby" or v}
    return words


def _tell(pc: Element, got: dict, when: str) -> list[dict]:
    """2.5d: what each list of this reading gave, for the page of the Prism: {"k", "w": its name, "n", "of", "at": when it was read to its end}.

    A list cut before its end does not take the place of the whole one read before: it is put aside (None), and said. The first time,
    what was read is kept and said to be a part of it.
    """
    before = {x["k"]: x for x in ((pc.meta or {}).get("prism") or {}).get("lists") or []}
    out = []
    for part, word, _paths in LISTS:
        x = (got.get("lists") or {}).get(part)
        if x is None:
            continue
        whole = (before.get(part) or {}).get("at", "")
        row = {"k": part, "w": word, "n": x["n"], "of": x["of"], "at": when if not x["cut"] and not x.get("no") else whole}
        row |= {k: x[k] for k in ("cut", "no", "newest") if x.get(k)}
        if x["cut"] and whole and part != "clusters":  # a cluster that is not in the list is not touched
            row["old"] = True
            hyp = {"vms": "AHV", "vmsx": "ESXi"}.get(part)
            if hyp:
                got["novms"], got["vms"] = [*got.get("novms", []), hyp], [v for v in got.get("vms") or [] if v["hyp"] != hyp]
            elif part in got:
                got[part] = [] if part in ("hosts", "entities") else None
        out.append(row)
    return out


def states(target: Element, parts: list[Element], cl: dict, hosts: list[dict]) -> None:
    """2.5e: what Prism says of the cluster, of its nodes and of its CVMs, for the Management view: meta run, [how it looks, the words]."""
    def put(e: Element, run: list[str]) -> None:
        if run != ((e.meta or {}).get("run") or []):
            e.meta = {k: v for k, v in (e.meta or {}).items() if k != "run"} | ({"run": run} if run else {})
    bad, nodes = 0, [e for e in parts if e.kind in ("Node", "ESXi host", "Hyper-V host")]
    for h in hosts:
        short = (h["name"] or "").lower().split(".")[0]
        node = next((e for e in nodes if h["id"] and (e.meta or {}).get("ext") == h["id"]), None)
        node = node or next((e for e in nodes if e.name.lower().split(".")[0] == short or (h["ip"] and h["ip"] in (e.ips or []))), None)
        if node is not None:
            put(node, h.get("run") or [])
            bad += bool(h.get("run")) and h["run"][0] != "ok"
        cvm = next((e for e in parts if e.kind == "CVM" and h["cvm"] and h["cvm"] in (e.ips or [])), None)
        if cvm is not None:
            put(cvm, h.get("cvmrun") or [])
    run = cl.get("run") or []
    put(target, ["warn", f"{bad} node{'s' if bad > 1 else ''} to look at"] if bad and (not run or run[0] == "ok") else run)


def apply(s, pc: Element, got: dict) -> list[str]:
    """Put what one Prism answered into the components it matches. Gives the lines for Activity."""
    from .prism_import import _match

    when = now().isoformat(timespec="minutes")
    told = got["told"] = _tell(pc, got, when)
    every = list(s.scalars(select(Element)))
    low = lambda v: (v or "").strip().lower()  # noqa: E731
    by_name = {low(e.name): e for e in every}

    def match(name: str, ip: str, kinds: tuple[str, ...]) -> Element | None:
        e = by_name.get(low(name)) or by_name.get(low(name).split(".")[0])
        if e is not None and e.kind in kinds:
            return e
        return next((x for x in every if x.kind in kinds and ip and (ip in (x.ips or []) or ip in [v.get("ip") for v in (x.roles or {}).values() if isinstance(v, dict)])), None)

    lines = []
    if pc.kind in NX_KINDS and got["kind"] == "pc" and (got.get("own") or {}).get("id"):
        # 2.6d: a component typed as a cluster that answers as a Prism Central is one (Jerem, 21 December 2026, 07:11: "pc-blanchefleur seen as a
        # nutanix ahv cluster"). Only a Prism Central lists itself as a domain manager; its categories follow its type (tags.py).
        lines.append(f"{pc.name}: {pc.kind} → Prism Central (it answers as a Prism Central)")
        pc.kind = "Prism Central"
    targets: dict[str, Element] = {}  # 2.1: the cluster of Prism -> its component, for the inventory
    avail = {(x["cluster"], product_of(x["model"])): _newest(x["avail"]) for x in got["entities"] if x["type"] == "SOFTWARE" and product_of(x["model"])}
    lcm = None if any(x["k"] == "entities" and (x.get("no") or x.get("old")) for x in told) else ""  # 2.5d: LCM not read: the newer versions it had found stay
    stale = any(x["stale"] for x in got["entities"])
    for cl in got["clusters"]:
        if cl["pc"]:
            target = pc if pc.kind == "Prism Central" else match(cl["name"], cl["ip"], ("Prism Central",))
            if target is not None:
                found = {"Prism Central": (cl["pcv"] or cl["aos"], avail.get((cl["id"], "Prism Central"), lcm)), "NCC": (cl["ncc"], avail.get((cl["id"], "NCC"), lcm))}
                w = _set(target, found, when, lcm=_lcm(got["entities"], cl["id"], found) if lcm is not None else None)  # 2.6c: MSP, FSM, Flow...
                lines += [f"{target.name}: " + ", ".join(w)] if w else []
            continue
        target = pc if got["kind"] == "pe" else _match(every, cl["name"], cl["ip"], cl["id"])  # 2.5c: as the clusters are added
        if target is None:
            continue
        targets[cl["id"]] = target
        hyps = [(hypervisor(h["hyp"]), clean(h["hyp"])) for h in got["hosts"] if h["cluster"] == cl["id"] and clean(h["hyp"])]
        found = {"AOS": (cl["aos"], avail.get((cl["id"], "AOS"), lcm)), "NCC": (cl["ncc"], avail.get((cl["id"], "NCC"), lcm))}
        if hyps:  # the hypervisor most nodes run: during an upgrade, nodes differ for a while
            product, version = max(set(hyps), key=hyps.count)
            found[product] = (version, avail.get((cl["id"], product), lcm))
        # Foundation, Files, Objects, NKP... on this cluster; 2.6c: everything LCM lists for it, by its name there
        from_lcm = _lcm([x for x in got["entities"] if lcm_name(x["model"]) != "Prism Central"], cl["id"], found)
        w = _set(target, found, when, lcm=from_lcm if lcm is not None else None)
        lines += [f"{target.name}: " + ", ".join(w)] if w else []
        parts = [e for e in every if e.part == target.id]
        states(target, parts, cl, [h for h in got["hosts"] if h["cluster"] == cl["id"]])
        for h in got["hosts"]:
            if h["cluster"] != cl["id"] or not clean(h["hyp"]):
                continue
            short = low(h["name"]).split(".")[0]
            node = next((e for e in parts if e.kind == "Node" and h["id"] and (e.meta or {}).get("ext") == h["id"]), None)  # 2.5c: whatever its name here
            called = lambda e: low(e.name) in (low(h["name"]), short) or low(e.name).split(".")[0] == short or (h["ip"] and h["ip"] in (e.ips or []))  # noqa: E731, B023
            node = node or next((e for e in parts if e.kind == "Node" and called(e)), None)
            if node is not None:
                fw = [{"model": x["model"], "version": x["version"], "avail": _newest(x["avail"])} for x in got["entities"]
                      if x["type"] == "FIRMWARE" and x["cluster"] == cl["id"] and x["where"] == "NODE" and low(x["place"]).split(".")[0] == low(h["name"]).split(".")[0]]
                w = _set(node, {hypervisor(h["hyp"]): (h["hyp"], "")}, when)
                if fw:
                    node.meta = {**(node.meta or {}), "fw": fw[:40]}
                lines += [f"{node.name}: " + ", ".join(w)] if w else []
        for cvm in (e for e in parts if e.kind == "CVM"):
            w = _set(cvm, {"AOS": (cl["aos"], "")}, when)
            lines += [f"{cvm.name}: " + ", ".join(w)] if w else []
    own = got.get("own") or {}
    if pc.kind == "Prism Central" and own.get("ver") and not any(c["pc"] and clean(c["pcv"] or c["aos"]) for c in got["clusters"]):
        w = _set(pc, {"Prism Central": (own["ver"], "")}, when)
        lines += [f"{pc.name}: " + ", ".join(w)] if w else []
    more = keep_inventory(s, pc, got, targets, when) if got["kind"] == "pc" else []
    meta = dict(pc.meta or {})
    if got.get("took") is not None:  # 2.6a: the time, the calls, and whether it was busy, for its page
        meta["prism"] = {**meta.get("prism", {}), "did": {k: got.get(k) for k in ("took", "calls", "again", "at", "low")}}
    meta["prism"] = {**meta.get("prism", {}), "at": when, "err": "", "stale": stale, "lists": told, "host": own.get("on") or meta.get("prism", {}).get("host", ""),
                     "seen": ", ".join([f"{len([c for c in got['clusters'] if not c['pc']])} cluster(s)", f"{len(got['hosts'])} node(s)",
                                        f"{len(got['entities'])} LCM item(s)", *more])}
    pc.meta = meta
    return lines


def vms_key(e: Element | str) -> str:
    """Where the VMs of a cluster are kept: a setting, so that the page of every component does not carry them."""
    return f"vms:{e if isinstance(e, str) else e.id}"


def vgs_key(e: Element | str) -> str:
    """2.5d: where the volume groups of a cluster are kept, with the iSCSI clients connected to each."""
    return f"vgs:{e if isinstance(e, str) else e.id}"


def nets_key(pc: Element | str) -> str:
    """Where the subnets one Prism Central has are kept, to be offered in Network (From Prism)."""
    return f"pcnets:{pc if isinstance(pc, str) else pc.id}"


def vpcs_key(pc: Element | str) -> str:
    """2.2: where the VPCs and overlay subnets one Prism Central has are kept, to be offered in VPCs and overlay (From Prism)."""
    return f"pcvpcs:{pc if isinstance(pc, str) else pc.id}"


def pc_key(part: str, pc: Element | str) -> str:
    """2.3c: where a part of a Prism Central's reading is kept: pcsec (security policies), pcrp (last recovery points), pcplans (recovery plans)."""
    return f"pc{part}:{pc if isinstance(pc, str) else pc.id}"


PC_PARTS = {"sec": "secpols", "rp": "rps", "plans": "plans", "pps": "pps", "cats": "cats", "users": "users"}  # 2.5a: every protection policy and category, with their ids


def vm_mark(pc: Element) -> str:
    """2.2: how an address recorded from a reading is marked in Network, in its Function."""
    return f"VM, from {pc.name}"[:60]


def keep_vm_addresses(s, pc: Element, vms: list[dict], whole: bool = True) -> str:
    """2.2: each VM's address goes in its subnet of Network under the VM's name, marked from this Prism Central.

    An address someone took by hand stays theirs; a marked one whose VM is gone or moved is released. The components made
    from VMs follow their VM's addresses. whole: every VM of this source is there (2.5d); else nothing is released.
    """
    nets = []
    for x in s.scalars(select(Subnet)):
        try:
            nets.append((x.id, ipaddress.ip_network(x.cidr, strict=False)))
        except ValueError:
            continue
    want: dict[tuple[str, str], str] = {}
    for v in vms:
        for a in v.get("ips") or []:
            try:
                ip = ipaddress.ip_address(a)
            except ValueError:
                continue
            sid = next((i for i, n in nets if ip.version == n.version == 4 and ip in n), None)
            if sid:
                want[(sid, str(ip))] = v["name"][:63]
    mark = vm_mark(pc)
    rows = {(r.subnet_id, r.ip): r for r in s.scalars(select(IpAddress).where(IpAddress.subnet_id.in_({k[0] for k in want}) | (IpAddress.fn == mark)))}
    added = changed = gone = 0
    for k, host in want.items():
        r = rows.get(k)
        if r is None:
            s.add(IpAddress(subnet_id=k[0], ip=k[1], host=host, fqdn="", fn=mark, owner=""))
            added += 1
        elif r.fn == mark and r.host != host:
            r.host = host
            changed += 1
    for k, r in rows.items() if whole else ():
        if r.fn == mark and k not in want:
            s.delete(r)
            gone += 1
    by_id = {v["id"]: v for v in vms if v.get("id")}
    for e in s.scalars(select(Element).where(Element.kind == "VM")):
        v = by_id.get(((e.meta or {}).get("vm") or {}).get("id", ""))
        if v is not None and list(e.ips or []) != v["ips"][:8]:
            e.ips = v["ips"][:8]
    return f"VM addresses in Network: {added} added, {changed} renamed, {gone} released" if added or changed or gone else ""


def _sum(rows: list[dict], k: str):
    return sum(r.get(k) or 0 for r in rows) or None


def _kept_vgs(mine: list[dict], was: dict) -> dict:
    """2.5d: the volume groups of a cluster as they are kept. "iscsi": their iSCSI clients are known, from this reading or, when it did not give them, from the one before."""
    known = all(x["cl"] is not None for x in mine)
    had = {} if known else {r["id"]: r.get("cl") for r in was.get("rows") or []}
    rows = []
    for x in mine:
        r = {k: x[k] for k in ("id", "name", "size", "disks", "share")} | ({"ctrs": x["ctrs"]} if x.get("ctrs") else {})
        r |= {k: x[k] for k in ("descr", "hid", "at") if x[k]} | ({"use": x["use"]} if x["use"] not in ("", "USER") else {})
        cl = x["cl"] if known else had.get(x["id"])
        rows.append(r | ({"cl": cl} if cl else {}))
    return {"rows": rows, "iscsi": known or bool(was.get("iscsi"))}


def keep_inventory(s, pc: Element, got: dict, targets: dict[str, Element], when: str) -> list[str]:
    """2.1: keep what a Prism Central said runs on its clusters. A part Prism did not give keeps what was kept before.

    On each cluster component: meta "cap" (CPU, memory, storage: capacity and usage; VMs and what they were given) and meta "sto"
    (containers and volume groups). The VMs go to a setting of their own (vms_key), the subnets of the Prism Central to another (nets_key).
    Gives the words for the Prism component's last reading.
    """
    from . import vcenter

    words = []
    names = {c["id"]: c["name"] for c in got["clusters"]}
    subs = got.get("subnets")
    kept_nets = get_setting(s, nets_key(pc), {}) or {}
    by_sub = {x["id"]: x for x in (subs if subs is not None else kept_nets.get("nets") or [])}  # 2.5d: not given this time: the names of the reading before
    # 2.5d: the names of the virtual switches, to say by which one a VM goes out; a reading that does not ask for them keeps those of the last one
    vss = kept_nets.get("vss") or {}
    if got.get("vswitches") is not None:
        vss = {v["id"]: v["name"] for v in got["vswitches"] if v["id"]}
    if subs is not None:
        put_setting(s, nets_key(pc), {"at": when, "pc": pc.name, "vss": vss, "nets": [x | {"clname": names.get(x["cluster"], "")} for x in subs]})
        words.append(f"{len(subs)} subnet(s)")
    if subs is not None and got.get("vpcs") is not None:  # 2.2: each VPC with its overlay subnets, routed (No-NAT) or behind NAT
        rows = []
        before = {v["name"]: v.get("fips") or [] for v in get_setting(s, vpcs_key(pc), {}).get("vpcs") or []}
        for v in got["vpcs"]:
            ext = next((by_sub[e] for e in v["exts"] if e in by_sub), None)
            nat = not v["routed"] and (ext is None or ext.get("nat") is not False)
            rows.append({"name": v["name"], "mode": "nat" if nat else "nonat", "ext": ext["name"] if ext else "",
                         "subnets": [{"name": x["name"], "cidr": x["cidr"], "gw": x["gw"]} for x in subs if x["type"] == "OVERLAY" and x["vpc"] == v["id"] and x["cidr"]],
                         "fips": before.get(v["name"], []) if got.get("fips") is None else
                         _fips_of(v["id"], got["fips"], got.get("vms") or [], {x["id"] for x in subs if x["vpc"] == v["id"]})})
        put_setting(s, vpcs_key(pc), {"at": when, "pc": pc.name, "vpcs": rows})
        words.append(f"{len(rows)} VPC(s)")
    for v in got.get("vms") or []:
        v.pop("nids", None)
    vms, conts, vgs, stats = got.get("vms"), got.get("containers"), got.get("vgs"), got.get("stats") or {}
    # 2.5d: the clusters whose VMs were read: a Prism Central may give those on AHV and refuse those on ESXi. A list that is only a part of what it has is marked
    novms, half = set(got.get("novms") or []), {x["k"] for x in got.get("told") or [] if x.get("cut") and not x.get("old")}
    of_hyp = {kind: hyp for hyp, (kind, *_more) in NX.items()}
    missed = {cid for cid, e in targets.items() if of_hyp.get(e.kind) in novms}
    for x in got.get("told") or []:  # VMs read, and shown nowhere: their cluster is not in Components
        away = [v["cluster"] for v in vms or [] if v["hyp"] == {"vms": "AHV", "vmsx": "ESXi"}.get(x["k"]) and v["cluster"] not in targets]
        if away:
            x |= {"away": len(away), "awayOn": sorted({names.get(i) or "a cluster with no name" for i in away})[:10]}
    if vms is not None:
        words.append(f"{len(vms)} VM(s)")
        moved = keep_vm_addresses(s, pc, vms, whole=not missed)
        words += [moved] if moved else []
    # 2.2: names for the pages of a cluster and a VM. 2.5d: a list not given this time leaves the names of the reading before
    cats, pps, pds = got.get("cats"), got.get("pps"), got.get("pds")
    if cats is None:
        cats = (get_setting(s, pc_key("cats", pc), {}) or {}).get("cats") or {}
    host_names = {h["id"]: h["name"] for h in got["hosts"] if h.get("id")}
    ctr_names = {x["id"]: x["name"] for x in (conts if conts is not None else [x for e in targets.values() for x in ((e.meta or {}).get("sto") or {}).get("containers") or []]) if x.get("id")}
    vg_names = {x["id"]: x["name"] for x in (vgs if vgs is not None else [x for e in targets.values() for x in (get_setting(s, vgs_key(e), {}) or {}).get("rows") or []])}

    by_vlan = {x.vlan: x.cidr for x in s.scalars(select(Subnet)) if x.vlan}

    def nic(sub: str, ips: list[str], pg: str, groups: dict) -> dict:
        x = by_sub.get(sub)
        if x is None and pg:  # 2.5d: a VM on ESXi. Its vCenter knows the VLAN of the port group, and Network the range of the VLAN
            g = groups.get(pg) or {}
            vlan = str(g.get("vlan") or "")
            return {"name": pg, "vlan": vlan, "cidr": by_vlan.get(vlan, ""), "type": "Port group", "ips": ips, "sw": g.get("sw", "")}
        if x is None:
            return {"name": sub[:8], "vlan": "", "cidr": "", "type": "", "ips": ips}
        return {"name": x["name"], "vlan": x["vlan"], "cidr": x["cidr"], "type": x["type"], "ips": ips} | ({"sw": vss[x["vs"]]} if x.get("vs") in vss else {})
    for cid, e in targets.items():
        meta = dict(e.meta or {})
        meta["ext"] = cid  # 2.3c: its uuid in Prism, to find it in recovery plans and protection policies
        if pc.kind == "Prism Central":
            meta["pc"] = pc.id  # the dependency map by levels puts the cluster under the Prism Central that manages it
        cap, sto = dict(meta.get("cap") or {}), dict(meta.get("sto") or {})
        hosts = [h for h in got["hosts"] if h["cluster"] == cid]
        st = stats.get(cid) or {}
        models = [h["cpu"] for h in hosts if h.get("cpu")]
        found = {"nodes": len(hosts) or None, "cores": _sum(hosts, "cores"), "threads": _sum(hosts, "threads"),
                 "model": max(set(models), key=models.count) if models else None,
                 "hz": st.get("hz") or _sum(hosts, "hz"), "mem": st.get("mem") or _sum(hosts, "mem"), "sto": st.get("sto"),
                 "cpuPct": round(st["cpuPpm"] / 10000, 1) if st.get("cpuPpm") is not None else (round(100 * st["hzUsed"] / st["hz"], 1) if st.get("hzUsed") and st.get("hz") else None),
                 "memUsed": st.get("memUsed") if st.get("memUsed") is not None else (int(st["mem"] * st["memPpm"] / 1e6) if st.get("memPpm") is not None and st.get("mem") else None),
                 "stoUsed": st.get("stoUsed"), "stoFree": st.get("stoFree"), "logical": st.get("logical")}
        cap |= {k: v for k, v in found.items() if v is not None}
        if fresh := vcenter.kept(cap, when):  # 2.7c: on ESXi, CPU and memory stay those of vCenter
            cap |= fresh
        if st:
            cap["statsAt"] = when
        if vms is not None and cid not in missed:
            mine, groups = [v for v in vms if v["cluster"] == cid], vcenter.groups_of(s, e)
            rows = [{"n": v["name"], "p": v["power"], "h": v["hyp"], "cpu": v["cpu"], "mem": v["mem"], "ips": v["ips"], "o": v["owner"], "pj": v["project"],
                     "subs": [{"name": x["name"], "vlan": x["vlan"], "cidr": x["cidr"], "type": x["type"]} if (x := by_sub.get(i)) else {"name": i[:8], "vlan": "", "cidr": "", "type": ""}
                              for i in v["subs"]] or [{k: n[k] for k in ("name", "vlan", "cidr", "type")} for n in (nic("", [], pg, groups) for pg in v.get("pgs", []) if pg)],
                     # 2.2: the VM's own page
                     "id": v["id"], "cats": [cats[c] for c in v.get("cats", []) if c in cats], "host": host_names.get(v.get("host", ""), ""),
                     "nics": [nic(sub, ips, pg, groups) for (sub, ips), pg in zip(v.get("nics", []), [*v.get("pgs", []), *[""] * CARDS], strict=False)],
                     "d": [[w, b, ctr_names.get(c, ""), vg_names.get(g, "") or (f"volume group {g[:8]}" if g else ""), *([g] if g else [])] for w, b, c, g in v.get("disks", [])],
                     **osname.kept(*(v.get("os") or ("", "")))}
                    for v in sorted(mine, key=lambda v: v["name"].lower())]
            put_setting(s, vms_key(e), {"at": when, "pc": pc.name, "cluster": names.get(cid, ""), "vms": rows} | ({"part": True} if half & {"vms", "vmsx"} else {}))
            tags.systems(s, rows)
            cap |= {"vms": len(mine), "vmsOn": len([v for v in mine if v["power"] == "ON"]), "vcpu": sum(v["cpu"] for v in mine), "vmem": sum(v["mem"] for v in mine),
                    "vmsAt": when}
        if conts is not None:
            sto["containers"] = [{k: x.get(k) for k in ("id", "name", "max", "used", "rf", "comp", "dedup", "ec", "internal", "adv", "res", "delay", "owner")} for x in conts if x["cluster"] == cid]
            sto["at"] = when
        if vgs is not None:  # 2.5d: in a setting of their own, as the VMs: Kubernetes and NDB make hundreds of them
            mine = sorted((x for x in vgs if x["cluster"] == cid), key=lambda x: x["name"].lower())
            put_setting(s, vgs_key(e), _kept_vgs(mine, get_setting(s, vgs_key(e), {}) or {}) | {"at": when, "pc": pc.name} | ({"part": True} if "vgs" in half else {}))
            sto.pop("vgs", None)
            sto["vgn"] = len(mine)
            sto["at"] = when
        # 2.2: what protects it: the protection domains of its Prism Element, the protection policies of its Prism Central
        prot = dict(meta.get("prot") or {})
        if pds is not None and cid in pds:
            prot["pds"], prot["pdsAt"] = pds[cid], when
        if pps is not None:
            vm_cats = [set(v.get("cats", [])) for v in (vms or []) if v["cluster"] == cid]
            prot["pps"] = [{"name": x["name"], "cats": [cats.get(c, c) for c in x["cats"]], "rpo": x["rpo"], "vms": sum(1 for vc in vm_cats if vc & set(x["cats"])),
                            "to": [targets[c].name if c in targets else names.get(c, "another cluster") for c in x["to"]], "ids": x["to"]}
                           for x in pps if cid in x["from"] or cid in x["to"] or any(vc & set(x["cats"]) for vc in vm_cats)]
            prot["ppsAt"] = when
        if prot:
            meta["prot"] = prot
        if cap:
            cap["at"] = when
            meta["cap"] = cap
        if sto:
            meta["sto"] = sto
        e.meta = meta
    own = next((x["id"] for x in got["clusters"] if x.get("pc") and x.get("id")), "") or (got.get("own") or {}).get("id", "")
    if own and pc.kind == "Prism Central" and (pc.meta or {}).get("ext") != own:  # 2.3c: its own uuid, which recovery plans use for its availability zone
        pc.meta = {**(pc.meta or {}), "ext": own}
    for part, k in PC_PARTS.items():  # 2.3c: security policies, last recovery points, recovery plans
        if got.get(k) is not None:
            kept = got[k]
            if k == "secpols":  # the categories by name ("AppType: Web"), as the VMs keep theirs
                nm = lambda ids: [cats.get(i, i) for i in ids]  # noqa: E731
                kept = [x | {"secured": nm(x["secured"]), "rules": [r | {"src": nm(r.get("src") or []), "dst": nm(r.get("dst") or [])} for r in x["rules"]]} for x in kept]
            if k == "pps":
                kept = [x | {"cats": [cats.get(i, i) for i in x["cats"]]} for x in kept]
            put_setting(s, pc_key(part, pc), {"at": when, "pc": pc.name, k: kept} | ({"own": got.get("catown") or [], "owners": got.get("catowners") or {}} if k == "cats" else {}))
    if got.get("secpols") is not None:
        words.append(f"{len(got['secpols'])} security polic{'y' if len(got['secpols']) == 1 else 'ies'}")
        from . import security  # 2.4a: every rule in full, in the security model, and what changed since the last reading
        security.keep_flow(s, pc, got, targets, when)
    if got.get("plans") is not None:
        words.append(f"{len(got['plans'])} recovery plan(s)")
    if conts is not None:
        words.append(f"{len([x for x in conts if not x['internal']])} container(s)")
    if vgs is not None:
        words.append(f"{len(vgs)} volume group(s)")
    if stats:
        words.append(f"usage of {len(stats)} cluster(s)")
    if pps is not None:
        words.append(f"{len(pps)} protection polic{'y' if len(pps) == 1 else 'ies'}")
    if pds is not None:
        words.append(f"{sum(len(x) for x in pds.values())} protection domain(s)")
    if pc.kind == "Prism Central":  # 2.7e: its file servers with their shares, its object stores with their buckets
        from . import nas

        words += nas.keep(s, pc, got, names, when)
        from . import prismpw

        words += prismpw.keep(s, pc, got.get("sysusers"), names, when)
    return words


def credentials(s, cfg: dict) -> tuple[str, str]:
    """The user name and password of the vault account chosen for this Prism."""
    a = s.get(Account, cfg.get("acc", ""))
    env = "" if a is not None and a.pw_mode == "one" else cfg.get("env", "")  # one password for every environment is kept under no name
    row = s.get(AccountPassword, (a.id, env)) if a else None
    if a is None or row is None:
        raise Refused("The account chosen to read Prism, or its password for this environment, is not in the vault any more.")
    if a.approval:
        raise Refused(f"{a.label} needs an approval to open: choose a read-only account that does not.")
    return a.name, crypto.box().unseal(row.secret, f"account password:{a.id}:{env}")


def run_one(s, e: Element, who: str, ip: str = "", auto: bool = False) -> list[str]:
    """Read one Prism now and keep what it says. Errors are kept on the component, to be shown on its page.

    2.0b: what Prism has that Components has not (clusters, nodes) is said: in the lines of a reading by hand, in Activity once per
    change at the automatic scan. A Prism set to "Add what the readings find" adds it, only what is new (adds.py, 2.5a: at each reading,
    and its subnets and VPCs too; the clusters first, so that this same reading keeps their versions and their VMs).
    """
    from . import adds, apps, prism_import, vcenter

    cfg = (e.meta or {}).get("prism") or {}
    deep = bool(cfg.get("add"))
    try:
        login, password = credentials(s, cfg)
        got = read(cfg["url"], login, password, web.published_cas(s), deep=deep, at=at_a_time(cfg), central=e.kind == "Prism Central")
    except (Refused, web.Refused) as x:
        e.meta = {**(e.meta or {}), "prism": {**cfg, "err": str(x), "tried": now().isoformat(timespec="minutes")}}
        record(s, who, ip, "Versions not read from Prism", e.name, str(x))
        raise Refused(str(x)) from None
    tasks.alone(s)  # 2.6a: several are read at the same time, and write one after the other
    cfg = (e.meta or {}).get("prism") or cfg
    new = adds.Adding(s, e, who, ip) if deep else None
    if new:
        new.part("its clusters", new.prism_clusters, got)
    vcenter.tie(s)  # 2.5d: a new cluster on ESXi, under the vCenter that has its hosts, which knows the VLANs of its port groups
    lines = apply(s, e, got)
    from . import bypc

    if env := bypc.give_env(s, e):  # 2.6c: the environment of the Prism Central on its clusters
        lines.append(f"Environment {e.env} given to {', '.join(env)}")
    record(s, who, ip, "Versions read from Prism", e.name, "; ".join(lines) or "no change")
    for name, detail in s.info.pop("security", []):  # 2.4a: what the Flow rules changed since the last reading
        record(s, who, ip, "Security rules changed", name, detail)
    if got["kind"] == "pc" and got.get("vms") is not None:  # 2.5e: the applications by AppType, and the databases that run on these VMs
        lines = apps.apart(s, "Its applications", apps.from_vms, e, deep and bool(cfg.get("nets")), who, ip) + lines
    if new:
        if cfg.get("nets") and e.kind == "Prism Central":  # a Prism set before 2.5a adds its clusters only, until its form is saved again
            new.part("its subnets and VPCs", new.prism_nets)
            if got.get("vms") is not None:  # their addresses, in the subnets just added
                keep_vm_addresses(s, e, got["vms"])
        return new.end() + lines
    found = prism_import.news(s, e, got)
    meta = dict(e.meta or {})
    sig = " | ".join(found)
    if auto and found and sig != meta.get("prism", {}).get("news", ""):
        record(s, who, ip, "Prism has what Components has not", e.name, "; ".join(found) + ". Open it in Components, Edit, Look for clusters, to add them.")
    if auto:  # said once in Activity, until it changes
        meta["prism"] = {**meta.get("prism", {}), "news": sig}
        e.meta = meta
    if found and not auto:
        lines.append("Not in Components yet: " + "; ".join(found) + ". Look for clusters, nodes and CVMs to add them.")
    return lines


def at_a_time(cfg: dict) -> int:
    """2.6a: how many calls IT Factory makes at the same time on this Prism: what an admin chose, else the usual number."""
    n = cfg.get("atOnce")
    return n if n in pace.CHOICES else pace.AT_ONCE


def wanted(s) -> list[str]:
    """The Prism components whose versions are read at each automatic scan."""
    return [e.id for e in s.scalars(select(Element).where(Element.kind.in_(KINDS))) if ((e.meta or {}).get("prism") or {}).get("on")]


PARTS = [("/config/clusters", "the clusters"), ("/config/hosts", "the nodes"), ("host-nics", "the cards of the nodes"), ("virtual-switches", "the virtual switches"),
         ("/lifecycle/", "the versions (LCM)"), ("/vmm/", "the VMs"), ("/iam/", "the owners"), ("/nutanix/v3/vms", "the projects"),
         ("storage-containers", "the storage containers"), ("volume-groups", "the volume groups"), ("iscsi-clients", "the iSCSI clients"), ("/stats/clusters", "the usage of the clusters"),
         ("/categories", "the categories"), ("protection-policies", "the protection policies"), ("protection_domains", "the protection domains"),
         ("/subnets", "the subnets"), ("/vpcs", "the VPCs"), ("floating-ips", "the floating IPs"), ("PrismGateway", "the cluster (Prism Element)"),
         ("/microseg/", "the security policies"), ("recovery-points", "the recovery points"), ("recovery_plans", "the recovery plans")]
_ON_CALL: contextvars.ContextVar = contextvars.ContextVar("prism call", default=None)


def _part(path: str) -> str:
    return next((w for k, w in PARTS if k in path), "")


def reading(s, e: Element, who: str, who_name: str, work: bool = True) -> str:
    """A task for one reading of a Prism, in the session of the caller. Gives its id."""
    return tasks.begin(s, "prism", e.id, f"Reading of {e.name}", who, who_name, state="queued" if work else "running")


def follow(work: tasks.Work):
    """Name each part of the reading as the task's step, and count the calls: Prism's own pace, seen on the panel."""
    n = [0]

    def on(path: str) -> None:
        n[0] += 1
        word = _part(path)
        if work.stop or work.lost:
            raise Refused("Stopped after this step, as asked.")
        work.step(f"Reads {word}" if word else "Reads", n[0])
    return on


def read_with(work: tasks.Work, fn, *a, **kw):
    """Run fn with each call of Prism reported to the task."""
    token = _ON_CALL.set(follow(work))
    try:
        return fn(*a, **kw)
    finally:
        _ON_CALL.reset(token)


def run_task(task_id: str, element_id: str, who: str, ip: str = "", auto: bool = False) -> bool:
    """One reading, as a task. Gives True when it was read."""
    work = tasks.Work(task_id)
    work.start()
    with db.session() as s:
        e = s.get(Element, element_id)
        if e is None:
            work.end("failed", "This Prism is not in Components any more.")
            return False
        try:
            lines = read_with(work, run_one, s, e, who, ip, auto=auto)
        except Refused as x:
            s.commit()
            work.end("stopped" if work.stop else "failed", str(x))
            return False
        s.commit()
    work.end("done", "; ".join(lines)[:600] or "no change")
    return True


def queue(s) -> list[tuple[str, str]]:
    """At each automatic scan: a task for every Prism that asks for it, in the session of the caller: [(task id, element id)]."""
    out = []
    for i in wanted(s):
        if tasks.live(s, "prism", i):
            continue
        out.append((reading(s, s.get(Element, i), SYSTEM, SYSTEM), i))
    return out


def launch(todo: list[tuple[str, str]]) -> None:
    """Read them at the same time (2.6a: 5 Prism Centrals take the time of the slowest), in threads, so that the scan scheduler is never held up."""
    tasks.side_by_side(todo, lambda t, i: run_task(t, i, SYSTEM, auto=True), "prism-versions")


def run_all() -> int:
    """Read every Prism that asks for it, now, one after another. Gives how many were read."""
    with db.session() as s:
        todo = queue(s)
        s.commit()
    return sum(run_task(t, i, SYSTEM, auto=True) for t, i in todo)


def in_background() -> None:
    """Read every Prism that asks for it, in a thread."""
    with db.session() as s:
        todo = queue(s)
        s.commit()
    launch(todo)


def _taken_over(row: dict) -> None:
    """A reading left by a server that stopped: read it again here. A reading only reads."""
    with db.session() as s:
        e = s.get(Element, row["ref"])
        if e is None:
            return
        tid = reading(s, e, row["by"] or SYSTEM, row["by_name"] or SYSTEM)
        s.execute(update(Task).where(Task.id == tid).values(title=f"Reading of {e.name} (taken over from {row['server']})"[:200]))
        s.commit()
    launch([(tid, row["ref"])])


tasks.HANDLERS["prism"] = _taken_over
