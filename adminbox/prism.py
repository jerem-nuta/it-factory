"""Versions read from Nutanix Prism (1.9), with a read-only account of the vault.

Prism Central answers the v4 API:
    GET /api/clustermgmt/v4.0/config/clusters   name, AOS (config.buildInfo.version), NCC (config.clusterSoftwareMap), the PC itself
    GET /api/clustermgmt/v4.0/config/hosts      each node, its AHV (hypervisor.fullName)
    GET /api/lifecycle/v4.0/resources/entities  what LCM found: software and firmware, with the versions it can upgrade to
A Prism Element without a Prism Central answers the older v2.0 API:
    GET /PrismGateway/services/rest/v2.0/cluster   version, ncc_version, hypervisor_types
    GET /PrismGateway/services/rest/v2.0/hosts     name, hypervisor_address, hypervisor_full_name
Only GET: Adminbox never changes anything in Prism, and never starts an LCM inventory. An account with the Viewer role is enough.

To add clusters, nodes and CVMs (2.0b, prism_import.py), the same answers give each cluster's virtual and data services IPs and each
node's AHV, CVM and IPMI addresses. With deep=True, a Prism Central is also asked for the network of the nodes:
    GET /api/clustermgmt/v4.0/config/clusters/{cluster}/hosts/{host}/host-nics   eth0...: its virtual switch, and by LLDP its switch and port
    GET /api/networking/v4.0/config/virtual-switches                             vs0...: bond mode, MTU, the cards of each node

What is read goes into the components of Adminbox, matched by name or address:
the Prism Central, its AHV clusters, their nodes and CVMs. Each version keeps where it came from, and each change goes into Activity.
"""

import re
import threading

import httpx
from sqlalchemy import select

from . import crypto, db, web
from .core import record
from .tables import Account, AccountPassword, Element, now

# 2.0d: a Nutanix cluster runs AHV, ESXi or Hyper-V. Each has its own type, its own role for the hosts' addresses and its own
# platform in New cluster; Prism says which from each host's hypervisor (fullName) or the cluster's hypervisorTypes.
NX = {"AHV": ("AHV cluster", "AHV host", "nutanix"), "ESXi": ("Nutanix ESXi cluster", "ESXi host", "nutanix-esxi"),
      "Hyper-V": ("Nutanix Hyper-V cluster", "Hyper-V host", "nutanix-hyperv")}
NX_KINDS = tuple(v[0] for v in NX.values())
HOST_ROLES = tuple(v[1] for v in NX.values())
KINDS = ("Prism Central", *NX_KINDS)
PAGES, LIMIT = 10, 100  # at most 1,000 LCM entities: a large lab has a few hundred
VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._+()-]{0,39}$")  # as typed versions (routes/components.py)
SYSTEM = "Prism versions"
# LCM names of what Adminbox lists as a product of the Versions column; anything else is kept as firmware or "other software"
PRODUCTS = [("prism central", "Prism Central"), ("pc", "Prism Central"), ("aos", "AOS"), ("ahv hypervisor", "AHV"), ("ahv", "AHV"), ("ncc", "NCC"),
            ("foundation", "Foundation"), ("files", "Files"), ("objects", "Objects"), ("nkp", "NKP"), ("ndb", "NDB")]


class Refused(Exception):
    """Prism could not be read: the message says why, in words for the page."""


def product_of(model: str) -> str:
    """The Adminbox product an LCM entity is, such as AOS or Foundation; empty when it is not one of the Versions column."""
    m = (model or "").strip().lower()
    return next((p for k, p in PRODUCTS if m == k or m.startswith(k + " ")), "")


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
    """A version as Adminbox keeps it: "AHV 10.0.1" becomes "10.0.1", "ncc-5.1.0" becomes "5.1.0"."""
    v = re.sub(r"^(AHV|Nutanix|ncc|el\d+\.nutanix|VMware ESXi|ESXi)[- ]", "", str(v or "").strip(), flags=re.I).strip()
    return v if VERSION.match(v) else ""


def fetch(c: httpx.Client, base: str, path: str, auth) -> tuple[int, dict]:
    """One GET. The tests replace this function with a fake Prism."""
    r = c.get(base + path, auth=auth, headers={"Accept": "application/json"})
    try:
        return r.status_code, r.json() if r.content else {}
    except ValueError:
        return r.status_code, {}


def _pages(get, path: str) -> list[dict]:
    out = []
    for page in range(PAGES):
        st, body = get(f"{path}{'&' if '?' in path else '?'}$page={page}&$limit={LIMIT}")
        if st != 200:
            if page == 0:
                raise Refused(f"Prism answered {st} to {path.split('?')[0]}.")
            break
        data = body.get("data") or []
        out += data
        if len(data) < LIMIT:
            break
    return out


def _ip(x) -> str:
    """The IPv4 address of a v4 IPAddress object ({"ipv4": {"value": ...}}), or an empty text."""
    return str(((x or {}).get("ipv4") or {}).get("value", "")) if isinstance(x, dict) else ""


def read(url: str, login: str, password: str, cas: str, deep: bool = False) -> dict:
    """Read one Prism. Gives {"kind": "pc" | "pe", "clusters", "hosts", "entities"} in a shape that does not depend on the API version.

    deep: also the network cards of each node and the virtual switches ("vswitches"), from a Prism Central.
    """
    web.check_target(url)
    base = url.rstrip("/")
    auth = httpx.BasicAuth(login, password)
    try:
        with web.client(cas, timeout=30) as c:
            get = lambda path: fetch(c, base, path, auth)  # noqa: E731
            st, body = get("/api/clustermgmt/v4.0/config/clusters?$limit=1")
            if st == 401:
                raise Refused("Prism refused the user name or the password.")
            if st == 200:
                return _v4(get, deep)
            st, body = get("/PrismGateway/services/rest/v2.0/cluster")
            if st == 401:
                raise Refused("Prism refused the user name or the password.")
            if st != 200:
                raise Refused(f"This does not answer like Prism Central (v4 API) or Prism Element (v2.0 API): {st}.")
            st2, hosts = get("/PrismGateway/services/rest/v2.0/hosts")
            return _v2(body, hosts.get("entities", []) if st2 == 200 else [])
    except httpx.HTTPError as e:
        raise Refused(f"Prism cannot be reached. {web.why(e)}") from None


def _v4(get, deep: bool = False) -> dict:
    clusters = []
    for x in _pages(get, "/api/clustermgmt/v4.0/config/clusters"):
        cfg, netw = x.get("config") or {}, x.get("network") or {}
        soft = {s.get("softwareType"): s.get("version") for s in cfg.get("clusterSoftwareMap") or []}
        clusters.append({"id": x.get("extId", ""), "name": x.get("name", ""), "ip": _ip(netw.get("externalAddress")), "pc": "PRISM_CENTRAL" in (cfg.get("clusterFunction") or []),
                         "aos": (cfg.get("buildInfo") or {}).get("version", ""), "ncc": soft.get("NCC", ""), "pcv": soft.get("PRISM_CENTRAL", ""),
                         "hyp": cfg.get("hypervisorTypes") or [], "dsip": _ip(netw.get("externalDataServiceIp")), "fqdn": str(netw.get("fqdn") or "")})
    hosts = []
    try:
        for h in _pages(get, "/api/clustermgmt/v4.0/config/hosts"):
            hyp = h.get("hypervisor") or {}
            hosts.append({"id": h.get("extId", ""), "name": h.get("hostName", ""), "ip": _ip(hyp.get("externalAddress")),
                          "cluster": (h.get("cluster") or {}).get("uuid", ""), "hyp": hyp.get("fullName", ""),
                          "cvm": _ip((h.get("controllerVm") or {}).get("externalAddress")), "ipmi": _ip((h.get("ipmi") or {}).get("ip")), "nics": []})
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
    return {"kind": "pc", "clusters": clusters, "hosts": hosts, "entities": entities, "vswitches": vswitches}


def _v2(c: dict, hosts: list) -> dict:
    cl = {"id": c.get("uuid", ""), "name": c.get("name", ""), "ip": c.get("cluster_external_ipaddress") or "", "pc": False,
          "aos": c.get("version", ""), "ncc": c.get("ncc_version", ""), "pcv": "", "hyp": c.get("hypervisor_types") or [],
          "dsip": c.get("cluster_external_data_services_ipaddress") or "", "fqdn": c.get("cluster_fqdn") or ""}
    return {"kind": "pe", "clusters": [cl], "entities": [], "vswitches": None,  # a Prism Element alone: nodes and CVMs, not their network
            "hosts": [{"id": h.get("uuid", ""), "name": h.get("name", ""), "ip": h.get("hypervisor_address", ""), "cluster": cl["id"], "hyp": h.get("hypervisor_full_name", ""),
                       "cvm": h.get("service_vmexternal_ip") or "", "ipmi": h.get("ipmi_address") or "", "nics": []} for h in hosts]}


# ---------- what Adminbox does with it

def _newest(values: list[str]) -> str:
    def key(v: str):
        return [int(p) if p.isdigit() else -1 for p in re.split(r"[.\-]", v)]
    vs = [v for v in values if clean(v)]
    return max(vs, key=key) if vs else ""


def _set(e: Element, found: dict[str, tuple[str, str]], when: str) -> list[str]:
    """Put the versions found in a component. found: product -> (version, newest available). Gives the changes, in words."""
    meta = dict(e.meta or {})
    vers = list(meta.get("vers") or [])
    src, upd = dict(meta.get("vsrc") or {}), dict(meta.get("upd") or {})
    words = []
    for product, (version, avail) in found.items():
        v = clean(version)
        if not v:
            continue
        old = next((x for x in vers if x["product"] == product), None)
        if old is None:
            vers.append({"product": product, "version": v})
            words.append(f"{product} {v}")
        elif old["version"] != v:
            words.append(f"{product} {old['version']} → {v}")
            old["version"] = v
        src[product] = when
        a = clean(avail)
        if a and a != v:
            upd[product] = a
        else:
            upd.pop(product, None)
    meta |= {"vers": vers, "vsrc": src, "upd": upd}
    e.meta = meta
    return words


def apply(s, pc: Element, got: dict) -> list[str]:
    """Put what one Prism answered into the components it matches. Gives the lines for Activity."""
    when = now().isoformat(timespec="minutes")
    every = list(s.scalars(select(Element)))
    low = lambda v: (v or "").strip().lower()  # noqa: E731
    by_name = {low(e.name): e for e in every}

    def match(name: str, ip: str, kinds: tuple[str, ...]) -> Element | None:
        e = by_name.get(low(name)) or by_name.get(low(name).split(".")[0])
        if e is not None and e.kind in kinds:
            return e
        return next((x for x in every if x.kind in kinds and ip and (ip in (x.ips or []) or ip in [v.get("ip") for v in (x.roles or {}).values() if isinstance(v, dict)])), None)

    lines = []
    avail = {(x["cluster"], product_of(x["model"])): _newest(x["avail"]) for x in got["entities"] if x["type"] == "SOFTWARE" and product_of(x["model"])}
    stale = any(x["stale"] for x in got["entities"])
    for cl in got["clusters"]:
        if cl["pc"]:
            target = pc if pc.kind == "Prism Central" else match(cl["name"], cl["ip"], ("Prism Central",))
            if target is not None:
                w = _set(target, {"Prism Central": (cl["pcv"] or cl["aos"], avail.get((cl["id"], "Prism Central"), "")), "NCC": (cl["ncc"], avail.get((cl["id"], "NCC"), ""))}, when)
                lines += [f"{target.name}: " + ", ".join(w)] if w else []
            continue
        target = pc if got["kind"] == "pe" else match(cl["name"], cl["ip"], NX_KINDS)
        if target is None:
            continue
        hyps = [(hypervisor(h["hyp"]), clean(h["hyp"])) for h in got["hosts"] if h["cluster"] == cl["id"] and clean(h["hyp"])]
        found = {"AOS": (cl["aos"], avail.get((cl["id"], "AOS"), "")), "NCC": (cl["ncc"], avail.get((cl["id"], "NCC"), ""))}
        if hyps:  # the hypervisor most nodes run: during an upgrade, nodes differ for a while
            product, version = max(set(hyps), key=hyps.count)
            found[product] = (version, avail.get((cl["id"], product), ""))
        for x in got["entities"]:  # Foundation, Files, Objects, NKP... on this cluster
            p = product_of(x["model"])
            if x["type"] == "SOFTWARE" and x["cluster"] == cl["id"] and p and p not in found and p != "Prism Central":
                found[p] = (x["version"], _newest(x["avail"]))
        w = _set(target, found, when)
        lines += [f"{target.name}: " + ", ".join(w)] if w else []
        parts = [e for e in every if e.part == target.id]
        for h in got["hosts"]:
            if h["cluster"] != cl["id"] or not clean(h["hyp"]):
                continue
            short = low(h["name"]).split(".")[0]
            node = next((e for e in parts if e.kind == "Node" and (low(e.name) in (low(h["name"]), short) or low(e.name).split(".")[0] == short or (h["ip"] and h["ip"] in (e.ips or [])))), None)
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
    meta = dict(pc.meta or {})
    meta["prism"] = {**meta.get("prism", {}), "at": when, "err": "", "stale": stale,
                     "seen": f"{len([c for c in got['clusters'] if not c['pc']])} cluster(s), {len(got['hosts'])} node(s), {len(got['entities'])} LCM item(s)"}
    pc.meta = meta
    return lines


def credentials(s, cfg: dict) -> tuple[str, str]:
    """The user name and password of the vault account chosen for this Prism."""
    a = s.get(Account, cfg.get("acc", ""))
    row = s.get(AccountPassword, (a.id, cfg.get("env", ""))) if a else None
    if a is None or row is None:
        raise Refused("The account chosen to read Prism, or its password for this environment, is not in the vault any more.")
    if a.approval:
        raise Refused(f"{a.name} needs an approval to open: choose a read-only account that does not.")
    return a.name, crypto.box().unseal(row.secret, f"account password:{a.id}:{cfg['env']}")


def run_one(s, e: Element, who: str, ip: str = "", auto: bool = False) -> list[str]:
    """Read one Prism now and keep what it says. Errors are kept on the component, to be shown on its page.

    2.0b: what Prism has that Components has not (clusters, nodes) is said: in the lines of a reading by hand, in Activity once per
    change at the automatic scan. At the automatic scan, a Prism set to "add" adds it (prism_import.py, only what is new).
    """
    from . import prism_import

    cfg = (e.meta or {}).get("prism") or {}
    deep = auto and bool(cfg.get("add"))
    try:
        login, password = credentials(s, cfg)
        got = read(cfg["url"], login, password, web.published_cas(s), deep=deep)
    except (Refused, web.Refused) as x:
        e.meta = {**(e.meta or {}), "prism": {**cfg, "err": str(x), "tried": now().isoformat(timespec="minutes")}}
        record(s, who, ip, "Versions not read from Prism", e.name, str(x))
        raise Refused(str(x)) from None
    lines = apply(s, e, got)
    record(s, who, ip, "Versions read from Prism", e.name, "; ".join(lines) or "no change")
    if deep:
        res = prism_import.run(prism_import.Auto(s, who), e, got, pick={x["id"] or x["name"] for x in got["clusters"]}, only_new=True)
        done = [f"{r['as'] or r['name']}: " + "; ".join(r["changes"]) for r in res if r["done"]]
        bad = [f"{r['name']}: {r['problem']}" for r in res if r["problem"]]
        if done:
            record(s, who, ip, "Clusters added from Prism", e.name, " | ".join(done)[:3000])
        if bad:
            record(s, who, ip, "Clusters not added from Prism", e.name, " | ".join(bad)[:3000])
        return lines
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


def wanted(s) -> list[str]:
    """The Prism components whose versions are read at each automatic scan."""
    return [e.id for e in s.scalars(select(Element).where(Element.kind.in_(KINDS))) if ((e.meta or {}).get("prism") or {}).get("on")]


def run_all() -> int:
    """At each automatic scan: read every Prism that asks for it. Gives how many were read."""
    n = 0
    with db.session() as s:
        ids = wanted(s)
    for i in ids:
        with db.session() as s:
            e = s.get(Element, i)
            try:
                run_one(s, e, SYSTEM, auto=True)
                n += 1
            except Refused:
                pass
            s.commit()
    return n


def in_background() -> None:
    """Read every Prism that asks for it, in a thread, so that the scan scheduler is never held up."""
    threading.Thread(target=lambda: _quiet(run_all), name="prism-versions", daemon=True).start()


def _quiet(f) -> None:
    try:
        f()
    except Exception:  # noqa: BLE001, S110  a database that moves, a Prism that hangs: the next scan tries again
        pass
