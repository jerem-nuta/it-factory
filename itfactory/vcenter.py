"""2.4a: reading vCenter, as a Prism Central is read: clusters, hosts, switches, port groups and VLANs, VMs, storage kind.

Jerem, 16 December 15:41: "a scan like prism central for vcenter with an account, to list network, vlan, port groups connectivity";
15:44: "esxi informations, cluster, dvswitch, vswitch, port groups, vms (nutanix/aos based or vsan or legacy (external storage)";
vCenter 8.0; in 2.4a, 17 December 14:00: "gathering information from prism central and vmware".

Like the reading of a Prism Central: a read-only account of the vault (the vCenter role Read-only, given at the top of the inventory
and propagated), HTTPS checked with the published CAs, every reading in Activity. Two APIs, both only read:
    the vSphere Automation REST API (/api/session, /api/vcenter/...): the datacenters, clusters, hosts, networks, VMs, their cards,
        disks and guest addresses;
    the vSphere Web Services API (pyVmomi 8.0.3, the SDK of vSphere 8.0 U3): what REST does not give: the VLANs, the standard and
        distributed switches and their port groups, each host's physical cards and the switch port each one reaches (CDP or LLDP,
        QueryNetworkHint), the VMkernel adapters and what they carry, each host's hardware, the datastores of each cluster and so
        its storage kind: Nutanix (AOS) (NFS from the CVM at 192.168.5.2), vSAN, external (shared VMFS, NFS from a NAS, vVols), local.
Kept on the vCenter component (meta.vc) and in the setting vcinv:<vCenter id>; the VMs of each cluster that is in Components in
vms:<cluster id>, the shape Prism Central's VMs have, so a cluster's page, a VM's page and the maps show them as they show AHV VMs.
Clusters and hosts are looked at, then ticked into Components (clusters.create, platform vmware), or added by the reading itself
(2.5a, adds.py), with the subnets whose range vCenter knows. A reading never writes to vCenter; the port groups of IT operations are written
by itopsvc.py, with an account of their own (2.5d).
"""

import contextlib
import datetime as dt
import ipaddress
import re
import time
from urllib.parse import urlsplit

import httpx
from pydantic import ValidationError
from sqlalchemy import select

from . import crypto, osname, pace, tags, tasks, web
from .core import Stop, get_setting, put_setting, record
from .net import Refused
from .tables import Account, AccountPassword, Element, Subnet, now

SYSTEM = "vCenter reading"
CVM_NET = ("192.168.5.2", "192.168.5.254")  # the NFS server of a Nutanix cluster on ESXi: its CVM, on the internal network
SVC = {"management": "Management", "vmotion": "vMotion", "vsan": "vSAN", "faultToleranceLogging": "Fault tolerance", "vSphereReplication": "Replication",
       "vSphereProvisioning": "Provisioning", "vsanWitness": "vSAN witness"}


def inv_key(e: Element | str) -> str:
    """Where what a vCenter said is kept: its clusters, hosts, switches and port groups."""
    return f"vcinv:{e if isinstance(e, str) else e.id}"


def credentials(s, cfg: dict) -> tuple[str, str]:
    """The user name and password of the vault account chosen to read this vCenter."""
    a = s.get(Account, cfg.get("acc", ""))
    env = "" if a is not None and a.pw_mode == "one" else cfg.get("env", "")  # one password for every environment is kept under no name
    row = s.get(AccountPassword, (a.id, env)) if a else None
    if a is None or row is None:
        raise Refused("The account chosen to read vCenter, or its password for this environment, is not in the vault any more.")
    if a.approval:
        raise Refused(f"{a.label} needs an approval to open: choose a read-only account that does not.")
    return a.name, crypto.box().unseal(row.secret, f"account password:{a.id}:{env}")


# ---------- the REST API

def fetch(c: httpx.Client, base: str, path: str, token: str = "", method: str = "GET", auth=None) -> tuple[int, object]:
    """One call of the REST API. The tests replace this function with a stand-in vCenter."""
    headers = {"Accept": "application/json"}
    if token:
        headers["vmware-api-session-id"] = token
    r = c.request(method, base + path, headers=headers, auth=auth)
    try:
        return r.status_code, r.json() if r.content else {}
    except ValueError:
        return r.status_code, {}


def _list(get, path: str) -> list[dict]:
    st, body = get(path)
    if st != 200:
        raise Refused(f"vCenter answered {st} to {path.split('?')[0]}.")
    return [x for x in body if isinstance(x, dict)] if isinstance(body, list) else []


def _try(f, default=None):
    try:
        return f()
    except Refused:
        return default


def _by(get, what: str, dcs: list[dict]) -> list[dict]:
    """A whole list, of hosts or of networks. 2.5d: a vCenter refuses one that is too long (2,500 hosts, 1,000 networks): then each datacenter is asked."""
    try:
        return _list(get, f"/api/vcenter/{what}")
    except Refused:
        if not dcs:
            raise
        return [x for dc in dcs for x in _list(get, f"/api/vcenter/{what}?datacenters={dc.get('datacenter', '')}")]


def _rest(get) -> dict:
    """The inventory from the REST API: clusters with their hosts, standalone hosts, networks, VMs with where they run."""
    st, ver = get("/api/appliance/system/version")
    version = (ver.get("version", "") if isinstance(ver, dict) else "") if st == 200 else ""
    dcs = _list(get, "/api/vcenter/datacenter")
    clusters, hosts, in_cluster = [], {}, {}
    for dc in dcs:
        for cl in _list(get, f"/api/vcenter/cluster?datacenters={dc.get('datacenter', '')}"):
            cid = str(cl.get("cluster", ""))
            members = _list(get, f"/api/vcenter/host?clusters={cid}")
            clusters.append({"id": cid, "name": str(cl.get("name", ""))[:80], "dc": str(dc.get("name", ""))[:80], "ha": bool(cl.get("ha_enabled")),
                             "drs": bool(cl.get("drs_enabled")), "hosts": [str(h.get("host", "")) for h in members]})
            for h in members:
                in_cluster[str(h.get("host", ""))] = cid
    for h in _by(get, "host", dcs):
        hid = str(h.get("host", ""))
        hosts[hid] = {"id": hid, "name": str(h.get("name", ""))[:120], "cluster": in_cluster.get(hid, ""), "state": str(h.get("connection_state", "")),
                      "power": str(h.get("power_state", ""))}
    nets = {str(n.get("network", "")): {"name": str(n.get("name", ""))[:120], "type": str(n.get("type", ""))} for n in _by(get, "network", dcs)}
    # 2.5d: the VMs of each host, then the whole list: a vCenter gives 4,000 VMs at most in one answer, and refuses the list beyond
    rows, host_of = {}, {}
    for hid, mine in zip(hosts, get.many(lambda i: _try(lambda: _list(get, f"/api/vcenter/vm?hosts={i}")), hosts), strict=True):
        for v in mine or []:
            host_of[str(v.get("vm", ""))] = hid
            rows[str(v.get("vm", ""))] = v
    try:
        rows |= {str(v.get("vm", "")): v for v in _list(get, "/api/vcenter/vm")}
    except Refused:
        if not rows:
            raise
    vms = {}
    for vid, v in rows.items():
        hid = host_of.get(vid, "")
        vms[vid] = {"id": vid, "name": str(v.get("name", ""))[:80], "power": "ON" if v.get("power_state") == "POWERED_ON" else "OFF", "cpu": int(v.get("cpu_count") or 0),
                    "mem": int(v.get("memory_size_MiB") or 0) << 20, "host": hid, "cluster": hosts.get(hid, {}).get("cluster", ""), "nics": [], "disks": [], "os": ""}
    get.many(lambda v: _detail(get, v, nets), sorted(vms.values(), key=lambda v: v["name"].lower()))
    gws: dict[str, str] = {}
    for v in sorted(vms.values(), key=lambda v: v["name"].lower()):
        for name in {r["net"] for r in v["nics"] if r.get("nets") and r["net"] not in gws}:  # 2.5a: one VM of each network says its gateway
            st, routes = get(f"/api/vcenter/vm/{v['id']}/guest/networking/routes")
            default = [x for x in routes if isinstance(x, dict) and not x.get("prefix_length") and _v4(str(x.get("gateway_address")))] if st == 200 and isinstance(routes, list) else []
            gws[name] = str(default[0]["gateway_address"]) if default else ""
    return {"version": version, "clusters": clusters, "hosts": list(hosts.values()), "nets": nets, "vms": list(vms.values()), "gws": gws}


def _detail(get, v: dict, nets: dict) -> None:
    """The cards, the disks, the system and the guest addresses of one VM, put in its row. 2.5d: of every VM (the first 400 before), a few at a time."""
    st, d = get(f"/api/vcenter/vm/{v['id']}")
    if st != 200 or not isinstance(d, dict):
        return
    v["os"] = str(d.get("guest_OS", ""))[:60]
    macs = {}
    for n in (d.get("nics") or {}).values():
        b = n.get("backing") or {}
        row = {"net": nets.get(str(b.get("network", "")), {}).get("name", ""), "mac": str(n.get("mac_address", "")).lower(), "ips": []}
        v["nics"].append(row)
        macs[row["mac"]] = row
    for k in (d.get("disks") or {}).values():
        f = str((k.get("backing") or {}).get("vmdk_file", ""))
        v["disks"].append([str(k.get("label", ""))[:30], int(k.get("capacity") or 0), f[1:f.find("]")] if f.startswith("[") and "]" in f else "", ""])
    if v["power"] != "ON":
        return
    st, ifs = get(f"/api/vcenter/vm/{v['id']}/guest/networking/interfaces")
    for i in ifs if st == 200 and isinstance(ifs, list) else []:
        row = macs.get(str(i.get("mac_address", "")).lower())
        had = [a for a in ((i.get("ip") or {}).get("ip_addresses") or []) if isinstance(a, dict) and _v4(str(a.get("ip_address", "")))]
        if row is not None:
            row["ips"] = [str(a["ip_address"]) for a in had][:32]
            row["nets"] = [n for n in dict.fromkeys(span(str(a["ip_address"]), a.get("prefix_length")) for a in had) if n][:8]  # 2.5a
    st, who = get(f"/api/vcenter/vm/{v['id']}/guest/identity")  # 2.5d: VMware Tools say the system that runs, not the one chosen for the VM
    if st == 200 and isinstance(who, dict):
        said = str((who.get("full_name") or {}).get("default_message") or who.get("name") or "")[:120]
        v |= {"os": said or v["os"], "osby": "VMware Tools", "osfam": str(who.get("family") or "")}


def _v4(a: str) -> bool:
    try:
        return ipaddress.ip_address(a).version == 4 and not ipaddress.ip_address(a).is_link_local
    except ValueError:
        return False


def span(a: str, prefix) -> str:
    """The range an address is in, from its prefix (24) or its mask (255.255.255.0): /8 to /30, else empty (a /32 is an address of its own)."""
    try:
        n = ipaddress.ip_network(f"{a}/{prefix}", strict=False)
    except ValueError:
        return ""
    return str(n) if _v4(a) and 8 <= n.prefixlen <= 30 else ""


# ---------- the Web Services API (pyVmomi)

@contextlib.contextmanager
def connected(url: str, login: str, password: str, cas: str):
    """A session on the Web Services API of a vCenter: (its content, the types of pyVmomi). The tests replace it with tests/fakevc.py."""
    try:
        from pyVim.connect import Disconnect, SmartConnect  # noqa: PLC0415  only where vCenter is read
        from pyVmomi import vim  # noqa: PLC0415
    except ImportError:
        raise Refused("pyVmomi is not installed here: the VLANs, switches and uplinks were not read (pyvmomi 8.0.3 in the PyPI mirror, then update).") from None
    p = urlsplit(url)
    try:
        si = SmartConnect(host=p.hostname, port=p.port or 443, user=login, pwd=password, sslContext=web.tls(cas), connectionPoolTimeout=30)
    except vim.fault.InvalidLogin:
        raise Refused("vCenter refused the user name or the password (Web Services API).") from None
    except Exception as e:  # noqa: BLE001  pyVmomi gives many kinds of errors
        raise Refused(f"The Web Services API of vCenter cannot be reached. {web.why(e)}") from None
    try:
        yield si.RetrieveContent(), vim
    finally:
        Disconnect(si)


def ws_read(url: str, login: str, password: str, cas: str) -> dict:
    """What REST does not give, from the vSphere Web Services API with pyVmomi, read only. The tests replace this function.

    Gives {"hosts": {moid: {...}}, "dvs": [...], "clusters": {moid: {...}}}; a vCenter IT Factory cannot read this way gives
    Refused, and the reading keeps what REST gave.
    """
    with connected(url, login, password, cas) as (content, vim):
        return _walk(content, vim) | {"about": {"version": getattr(content.about, "version", "") or "", "build": getattr(content.about, "build", "") or ""}}


def _view(content, vim, kind) -> list:
    v = content.viewManager.CreateContainerView(content.rootFolder, [kind], True)
    try:
        return list(v.view)
    finally:
        v.Destroy()


def _load(hs) -> dict:
    """What a host can give and what it uses now, as vCenter counts it (2.7c): MHz, and bytes of memory. Empty when it does not say, or is not connected."""
    if hs.runtime is not None and str(hs.runtime.connectionState) != "connected":
        return {}
    sm = hs.summary
    hw, qs = getattr(sm, "hardware", None), getattr(sm, "quickStats", None)
    cpu, mem = getattr(qs, "overallCpuUsage", None), getattr(qs, "overallMemoryUsage", None)
    if hw is None or cpu is None or mem is None:
        return {}
    return {"mhz": int(hw.cpuMhz or 0) * int(hw.numCpuCores or 0), "mhzUsed": int(cpu), "memUsed": int(mem) << 20}


def _stores(rows) -> tuple[list[dict], int]:
    """The datastores of a cluster or of a host, and how many could not be read.

    2.7c (Jerem, 23 December 2026, 22:04): one that vCenter refuses leaves the others; one it cannot reach says so ("ok"): the size it gives then
    is an old one, and its free space may be 0, which looked like a full datastore. "id" says that two clusters share the same one.
    """
    out, lost = [], 0
    for ds in rows or []:
        try:
            sm = ds.summary
            nfs = str(sm.type).upper().startswith("NFS")
            try:
                nas = (getattr(getattr(ds.info, "nas", None), "remoteHost", "") or "") if nfs else ""
            except Exception:  # noqa: BLE001  its server is a detail
                nas = ""
            out.append({"id": ds._moId, "name": sm.name, "type": str(sm.type), "cap": int(sm.capacity or 0), "free": int(sm.freeSpace or 0), "shared": bool(sm.multipleHostAccess), "nas": nas,
                        "ok": sm.accessible is not False})
        except Exception:  # noqa: BLE001  pyVmomi gives many kinds of errors, such as no permission on one datastore
            lost += 1
    return out, lost


def _walk(content, vim) -> dict:
    """What a vCenter has, in the shape that is kept. Run in the tests on a stand-in that answers with the types of pyVmomi (tests/fakevc.py)."""
    out = {"hosts": {}, "dvs": [], "clusters": {}, "alone": {}}
    for cl in _view(content, vim, vim.ClusterComputeResource):
        dss, lost = _stores(cl.datastore)
        ex = cl.configurationEx
        out["clusters"][cl._moId] = {"name": cl.name, "ds": dss, "dsLost": lost, "ha": bool(getattr(ex.dasConfig, "enabled", False)), "drs": bool(getattr(ex.drsConfig, "enabled", False))}
    for cr in _view(content, vim, vim.ComputeResource):  # 2.7c: a host outside every cluster is a ComputeResource of its own
        if not isinstance(cr, vim.ClusterComputeResource):
            dss, lost = _stores(cr.datastore)
            for h in cr.host or []:
                out["alone"][h._moId] = {"ds": dss, "dsLost": lost}
    for hs in _view(content, vim, vim.HostSystem):
        net = hs.config.network if hs.config else None
        pn = {p.key: p for p in (net.pnic if net else [])}
        svc: dict[str, list[str]] = {}
        try:
            for nc in hs.configManager.virtualNicManager.info.netConfig or []:
                for key in nc.selectedVnic or []:
                    svc.setdefault(str(key).rsplit("-", 1)[-1], []).append(SVC.get(nc.nicType, nc.nicType))
        except Exception:  # noqa: BLE001,S110  what a host does not say stays empty
            pass
        peers = {}
        try:
            for x in hs.configManager.networkSystem.QueryNetworkHint(device=[p.device for p in pn.values()]) or []:
                if x.connectedSwitchPort:
                    c = x.connectedSwitchPort
                    peers[x.device] = {"sw": c.devId or "", "port": c.portId or "", "ip": c.address or "", "via": "CDP"}
                elif x.lldpInfo:
                    kv = {p.key: str(p.value) for p in x.lldpInfo.parameter or []}
                    peers[x.device] = {"sw": kv.get("System Name") or x.lldpInfo.chassisId or "", "port": x.lldpInfo.portId or "", "ip": kv.get("Management Address", ""), "via": "LLDP"}
        except Exception:  # noqa: BLE001,S110  CDP and LLDP off on the switch: no peer
            pass
        prod = hs.summary.config.product if hs.summary and hs.summary.config else None
        sysinfo = hs.hardware.systemInfo if hs.hardware else None
        out["hosts"][hs._moId] = {
            "version": getattr(prod, "version", "") or "", "build": getattr(prod, "build", "") or "", "vendor": getattr(sysinfo, "vendor", "") or "",
            "model": getattr(sysinfo, "model", "") or "", "serial": getattr(sysinfo, "serialNumber", "") or "",
            "cores": int(getattr(hs.summary.hardware, "numCpuCores", 0) or 0) if hs.summary else 0, "mem": int(getattr(hs.summary.hardware, "memorySize", 0) or 0) if hs.summary else 0,
            "maint": bool(hs.runtime.inMaintenanceMode) if hs.runtime else False,
            **_load(hs),
            "pnics": [{"dev": p.device, "speed": p.linkSpeed.speedMb if p.linkSpeed else 0, "mac": p.mac, **({"peer": peers[p.device]} if p.device in peers else {})} for p in pn.values()],
            "vss": [{"name": v.name, "mtu": v.mtu, "nics": [pn[k].device for k in v.pnic or [] if k in pn]} for v in (net.vswitch if net else [])],
            "pgs": [{"name": g.spec.name, "vlan": g.spec.vlanId, "sw": g.spec.vswitchName} for g in (net.portgroup if net else [])],
            "vmks": [{"dev": n.device, "ip": n.spec.ip.ipAddress if n.spec and n.spec.ip else "", "pg": n.portgroup or "", "uses": svc.get(n.device, []),
                      # 2.5a: its mask, and its distributed port group
                      "mask": (n.spec.ip.subnetMask or "") if n.spec and n.spec.ip else "",
                      "dvpg": getattr(getattr(n.spec, "distributedVirtualPort", None), "portgroupKey", "") or ""} for n in (net.vnic if net else [])],
            "gw": getattr(getattr(net, "ipRouteConfig", None), "defaultGateway", "") or "",
        }
    for d in _view(content, vim, vim.DistributedVirtualSwitch):
        hosts = {m.config.host._moId: [p.pnicDevice for p in getattr(m.config.backing, "pnicSpec", None) or []] for m in d.config.host or []}
        pgs = []
        for g in d.portgroup or []:
            cfg = g.config
            if getattr(cfg, "uplink", False):
                continue
            vl = cfg.defaultPortConfig.vlan if cfg.defaultPortConfig else None
            row = {"key": g.key, "name": cfg.name, "vlan": None, "trunk": [], "pvlan": None}
            if isinstance(vl, vim.dvs.VmwareDistributedVirtualSwitch.TrunkVlanSpec):
                row["trunk"] = [[r.start, r.end] for r in vl.vlanId]
            elif isinstance(vl, vim.dvs.VmwareDistributedVirtualSwitch.PvlanSpec):
                row["pvlan"] = vl.pvlanId
            elif vl is not None and hasattr(vl, "vlanId"):
                row["vlan"] = vl.vlanId
            pgs.append(row)
        out["dvs"].append({"name": d.name, "mtu": getattr(d.config, "maxMtu", None), "version": getattr(getattr(d.summary, "productInfo", None), "version", "") or "",
                           "uplinks": len(getattr(d.config.uplinkPortPolicy, "uplinkPortName", None) or []), "hosts": hosts, "pgs": pgs})
    return out


# ---------- one reading

def storage_kind(dss: list[dict]) -> str:
    """The storage of a cluster from its datastores: Nutanix (AOS), vSAN, external or local."""
    types = {str(d.get("type", "")).upper() for d in dss}
    if "VSAN" in types:
        return "vSAN"
    if any(str(d.get("type", "")).upper().startswith("NFS") and d.get("nas") in CVM_NET for d in dss):
        return "Nutanix (AOS)"
    if any(d.get("shared") for d in dss):
        return "external"
    return "local" if dss else ""


STEPS = ("Signs in", "Reads clusters, hosts, networks and VMs", "Reads hosts, switches and port groups", "Keeps what it read")


def read(url: str, login: str, password: str, cas: str, step=None) -> dict:
    """Read one vCenter. Gives the inventory in a shape that does not depend on the API, with how long it took and how many calls.

    step: called with the number of each part of STEPS (2.6d), for the panel of running tasks.
    """
    step = step or (lambda i: None)
    web.check_target(url)
    step(1)
    base = url.rstrip("/")
    t0 = time.monotonic()
    try:
        with web.client(cas, timeout=30) as c:
            st, tok = fetch(c, base, "/api/session", method="POST", auth=httpx.BasicAuth(login, password))
            if st == 401:
                raise Refused("vCenter refused the user name or the password.")
            if st not in (200, 201) or not isinstance(tok, str):
                raise Refused(f"This does not answer like vCenter 7 or 8 (/api/session): {st}.")

            get = pace.Calls(lambda path, _body: fetch(c, base, path, tok))
            step(2)
            try:
                got = _rest(get)
            finally:
                fetch(c, base, "/api/session", tok, method="DELETE")
    except httpx.HTTPError as e:
        raise Refused(f"vCenter cannot be reached. {web.why(e)}") from None
    step(3)
    try:
        got["ws"], got["wsErr"] = ws_read(url, login, password, cas), ""
    except Refused as e:
        got["ws"], got["wsErr"] = {"hosts": {}, "dvs": [], "clusters": {}}, str(e)
    got["version"] = built(got["ws"].get("about") or {}) or got.get("version", "")  # the appliance API wants more rights than Read-only
    return got | {"took": round(time.monotonic() - t0, 1), "calls": get.n + 1}


def built(x: dict) -> str:
    """A version of VMware with its build, such as 8.0.3 (24280767): two updates of 8.0.3 differ by the build only."""
    return " ".join(p for p in (x.get("version") or "", f"({x['build']})" if x.get("build") else "") if p) if x.get("version") else ""


def check(url: str, login: str, password: str, cas: str) -> None:
    """2.5a, First start: open a session with this account and close it, so that nothing is written when it does not open."""
    web.check_target(url)
    base = url.rstrip("/")
    try:
        with web.client(cas, timeout=30) as c:
            st, tok = fetch(c, base, "/api/session", method="POST", auth=httpx.BasicAuth(login, password))
            if st == 401:
                raise Refused("vCenter refused the user name or the password.")
            if st not in (200, 201) or not isinstance(tok, str):
                raise Refused(f"This does not answer like vCenter 7 or 8 (/api/session): {st}.")
            fetch(c, base, "/api/session", tok, method="DELETE")
    except httpx.HTTPError as e:
        raise Refused(f"vCenter cannot be reached. {web.why(e)}") from None


def ranges(got: dict) -> dict[str, dict]:
    """2.5a: the range and the gateway of each port group, where vCenter knows them: {"name": {"cidr", "gw"}}.

    The VMkernel adapters of the hosts say it first (address and mask); else the range most of its VMs have, from VMware Tools.
    """
    ws, gws = got["ws"], dict(got.get("gws") or {})
    keys = {g["key"]: g["name"] for d in ws.get("dvs", []) for g in d["pgs"] if g.get("key")}
    count: dict[str, dict[str, int]] = {}
    for h in ws.get("hosts", {}).values():
        for v in h.get("vmks", []):
            pg, n = v.get("pg") or keys.get(v.get("dvpg", ""), ""), span(v.get("ip", ""), v.get("mask") or "none")
            if pg and n:
                count.setdefault(pg, {})[n] = count.get(pg, {}).get(n, 0) + 10000
                if _v4(h.get("gw", "")) and ipaddress.ip_address(h["gw"]) in ipaddress.ip_network(n):
                    gws[pg] = h["gw"]
    for v in got["vms"]:
        for nic in v["nics"]:
            for n in nic.get("nets") or []:
                count.setdefault(nic["net"], {})[n] = count.get(nic["net"], {}).get(n, 0) + 1
    out = {}
    for pg, ns in count.items():
        best, gw = max(sorted(ns), key=ns.get), gws.get(pg, "")
        out[pg] = {"cidr": best, "gw": gw if _v4(gw) and ipaddress.ip_address(gw) in ipaddress.ip_network(best) else ""}
    return out


def portgroups(got: dict) -> list[dict]:
    """Every port group: on a distributed switch once, on standard switches once per name and VLAN, with the hosts that have it."""
    ws, names = got["ws"], {h["id"]: h["name"] for h in got["hosts"]}
    out, known = [], ranges(got)
    for d in ws.get("dvs", []):
        for g in d["pgs"]:
            out.append({"name": g["name"], "kind": "distributed", "sw": d["name"], "vlan": g["vlan"], "trunk": g["trunk"], "pvlan": g["pvlan"],
                        "hosts": sorted(names.get(h, h) for h in d["hosts"])})
    std: dict[tuple, dict] = {}
    for hid, h in ws.get("hosts", {}).items():
        for g in h.get("pgs", []):
            row = std.setdefault((g["name"], g["vlan"]), {"name": g["name"], "kind": "standard", "sw": g["sw"], "vlan": g["vlan"], "trunk": [], "pvlan": None, "hosts": []})
            row["hosts"].append(names.get(hid, hid))
    out += sorted(std.values(), key=lambda x: (x["name"].lower(), x["vlan"] or 0))
    return [x | known.get(x["name"], {"cidr": "", "gw": ""}) for x in out]


def inventory(got: dict) -> dict:
    """What is kept of a reading: the clusters with their storage kind, the hosts with their cards and switch ports, the switches."""
    ws = got["ws"]
    hosts = []
    for h in got["hosts"]:
        x = ws.get("hosts", {}).get(h["id"], {})
        manage = [v for v in x.get("vmks", []) if "Management" in v["uses"]]
        mgmt = next((v["ip"] for v in manage), "") or next((v["ip"] for v in x.get("vmks", []) if v["dev"] == "vmk0"), "")
        hosts.append(h | {k: x.get(k) for k in ("version", "build", "vendor", "model", "serial", "cores", "mem", "maint", "mhz", "mhzUsed", "memUsed")} | {
            "pnics": x.get("pnics", []), "vss": x.get("vss", []), "vmks": x.get("vmks", []), "mgmt": mgmt,
            # 2.5a: its cards on each distributed switch, and the switches its management is on
            "dvsn": [{"name": d["name"], "nics": d["hosts"][h["id"]]} for d in ws.get("dvs", []) if d["hosts"].get(h["id"])],
            "mgsw": sorted({g["sw"] for g in x.get("pgs", []) if g["name"] in {v.get("pg") for v in manage}} |
                           {d["name"] for d in ws.get("dvs", []) if {g.get("key") for g in d["pgs"] if g.get("key")} & {v.get("dvpg") for v in manage}}),
            "cvm": any(v["name"].upper().startswith("NTNX-") and v["name"].upper().endswith("-CVM") for v in got["vms"] if v["host"] == h["id"])})
    clusters = []
    for cl in got["clusters"]:
        x = ws.get("clusters", {}).get(cl["id"], {})
        mine = [h for h in hosts if h["cluster"] == cl["id"]]
        kind = storage_kind(x.get("ds", [])) or ("Nutanix (AOS)" if mine and all(h["cvm"] for h in mine) else "")
        clusters.append(cl | {"storage": kind, "ds": x.get("ds", []), "dsLost": x.get("dsLost", 0), "vms": sum(1 for v in got["vms"] if v["cluster"] == cl["id"]), "hosts": [h["id"] for h in mine]})
    dvs = [{k: d[k] for k in ("name", "mtu", "version", "uplinks")} | {"hosts": len(d["hosts"])} for d in ws.get("dvs", [])]
    names = {h["id"]: h["name"] for h in hosts}
    alone = [{"id": i, "name": names.get(i, i), "vms": sum(1 for v in got["vms"] if v["host"] == i)} | x for i, x in (ws.get("alone") or {}).items()]
    return {"version": got.get("version", ""), "clusters": clusters, "hosts": hosts, "dvs": dvs, "pgs": portgroups(got), "wsErr": got.get("wsErr", ""),
            "alone": sorted(alone, key=lambda x: x["name"].lower())}


def numbers(inv: dict, cl: dict) -> dict:
    """2.7c (Jerem, 23 December 2026, 22:14: "metrics from vcenter should be taken by vcenter"): CPU and memory of a cluster on ESXi, from its hosts.

    A host in maintenance or that says nothing is left out of both sides. Empty when no host said anything.
    """
    hosts = [h for h in inv.get("hosts") or [] if h["cluster"] == cl["id"] and h.get("mhz") and h.get("mhzUsed") is not None and not h.get("maint")]
    if not hosts:
        return {}
    mhz, mem = sum(h["mhz"] for h in hosts), sum(h.get("mem") or 0 for h in hosts)
    return {"hz": mhz * 1_000_000, "cpuPct": round(100 * sum(h["mhzUsed"] for h in hosts) / mhz, 1), "mem": mem, "memUsed": sum(h["memUsed"] for h in hosts)}


def versions(s, vc: Element, when: str) -> list[str]:
    """Write the versions of a vCenter, of its ESXi hosts and of its clusters in their Versions, from the inventory kept. Gives the changes.

    2.5a, Jerem, 18 December 14:55: "the versions of prism central or others components is not added automaticaly when we add it".
    """
    from .prism import _set

    inv = get_setting(s, inv_key(vc), {}) or {}
    out = []

    def put(e: Element, product: str, version: str) -> None:
        w = _set(e, {product: (version, "")}, when, by="vCenter")
        out.extend([f"{e.name}: " + ", ".join(w)] if w else [])
    if inv.get("version"):
        put(vc, "vCenter", inv["version"])
    hosts = list(s.scalars(select(Element).where(Element.kind == "ESXi host")))
    names = {n.lower(): e for e in hosts for n in (e.name, *(e.fqdns or []))}
    ips = {a: e for e in hosts for a in e.ips or []}
    known = {src["id"]: e for e in hosts if (src := (e.meta or {}).get("vcsrc") or {}).get("vc") == vc.id}
    for h in inv.get("hosts") or []:
        e = known.get(h["id"]) or names.get(h["name"].lower()) or names.get(short(h["name"])) or next((ips[k["ip"]] for k in h.get("vmks") or [] if k.get("ip") in ips), None)
        if e is not None and built(h):
            put(e, "ESXi", built(h))
    for cl in inv.get("clusters") or []:
        e = _target(s, vc, cl)
        runs = [built(h) for h in inv.get("hosts") or [] if h["cluster"] == cl["id"] and built(h)]
        if e is not None and runs:  # what most of its hosts run: during an upgrade, they differ for a while
            put(e, "ESXi", max(sorted(set(runs)), key=runs.count))
    return out


def _target(s, vc: Element, cl: dict) -> Element | None:
    """The component of a vCenter cluster: the one added from it, else a VMware cluster of the same name."""
    every = list(s.scalars(select(Element).where(Element.kind == "VMware cluster")))
    return (next((e for e in every if ((e.meta or {}).get("vcsrc") or {}).get("vc") == vc.id and (e.meta or {})["vcsrc"].get("id") == cl["id"]), None)
            or next((e for e in every if e.name.lower() in (cl["name"].lower(), short(cl["name"]))), None))


def keep(s, vc: Element, got: dict, when: str) -> list[str]:
    """Keep a reading: the inventory on the vCenter, the VMs of each cluster that is in Components. Gives words for the reading."""
    inv = inventory(got)
    put_setting(s, inv_key(vc), inv | {"at": when})
    subs = list(s.scalars(select(Subnet)))
    by_vlan: dict[str, Subnet] = {}
    for x in subs:
        if x.vlan:
            by_vlan.setdefault(str(x.vlan), x)
    pgv = {g["name"]: g for g in inv["pgs"]}
    in_comp = 0
    for cl in inv["clusters"]:
        e = _target(s, vc, cl)
        if e is None:
            continue
        in_comp += 1
        rows = []
        for v in sorted((v for v in got["vms"] if v["cluster"] == cl["id"]), key=lambda v: v["name"].lower()):
            nics = []
            for n in v["nics"]:
                g = pgv.get(n["net"], {})
                sub = by_vlan.get(str(g.get("vlan"))) if g.get("vlan") not in (None, 0) else None
                nics.append({"name": n["net"], "vlan": str(g.get("vlan") or ""), "cidr": sub.cidr if sub else "", "type": "Port group", "ips": n["ips"], "sw": g.get("sw", "")})
            host = next((h["name"] for h in inv["hosts"] if h["id"] == v["host"]), "")
            rows.append({"n": v["name"], "p": v["power"], "h": "ESXi", "cpu": v["cpu"], "mem": v["mem"], "ips": [a for n in v["nics"] for a in n["ips"]][:64], "o": "", "pj": "",
                         "subs": [{k: n[k] for k in ("name", "vlan", "cidr", "type")} for n in nics], "id": v["id"], "cats": [], "host": host, "nics": nics,
                         "d": v["disks"], **osname.kept(v["os"], v.get("osby") or "declared", v.get("osfam", ""))})
        put_setting(s, f"vms:{e.id}", {"at": when, "pc": vc.name, "cluster": cl["name"], "vms": rows, "from": "vCenter"})
        tags.systems(s, rows)
        meta = dict(e.meta or {})
        cap = dict(meta.get("cap") or {})
        mine = [h for h in inv["hosts"] if h["cluster"] == cl["id"]]
        cap |= {"nodes": len(mine), "cores": sum(h.get("cores") or 0 for h in mine) or None, "mem": sum(h.get("mem") or 0 for h in mine) or None,
                "vms": len(rows), "vmsOn": sum(1 for r in rows if r["p"] == "ON"), "vcpu": sum(r["cpu"] for r in rows), "vmem": sum(r["mem"] for r in rows), "vmsAt": when}
        cap = theirs(cap, numbers(inv, cl), when)
        meta["cap"], meta["vc"] = {k: v for k, v in cap.items() if v is not None}, vc.id
        meta["vcsrc"] = {"vc": vc.id, "id": cl["id"], "storage": cl["storage"]}
        e.meta = meta
    words = [f"{len(inv['clusters'])} cluster(s)", f"{len(inv['hosts'])} host(s)", f"{len(inv['pgs'])} port group(s)", f"{len(got['vms'])} VM(s)"]
    if in_comp:
        words.append(f"VMs kept for {in_comp} cluster(s) in Components")
    if inv["wsErr"]:
        words.append(inv["wsErr"])
    return words


def theirs(cap: dict, mine: dict, when: str) -> dict:
    """The numbers of a cluster with those of its vCenter in place of the others: "vc" keeps them, so that a reading of Prism does not cover them."""
    return cap | mine | {"vc": mine | {"at": when}} if mine else cap


def kept(cap: dict, when: str) -> dict:
    """What vCenter said of a cluster less than two days ago; empty after that, when nobody reads this vCenter any more: Prism's numbers are better than old ones."""
    x = cap.get("vc") or {}
    try:
        fresh = dt.datetime.fromisoformat(x["at"]) > dt.datetime.fromisoformat(when) - dt.timedelta(days=2)
    except (KeyError, ValueError, TypeError):
        return {}
    return {k: v for k, v in x.items() if k != "at"} if fresh else {}


def on_nutanix(s, vc: Element, inv: dict, when: str) -> None:
    """2.7c: the clusters of Nutanix on ESXi under this vCenter take its CPU and memory; Prism keeps the disks (its copies, its compression)."""
    for e in s.scalars(select(Element).where(Element.kind == "Nutanix ESXi cluster")):
        if (e.meta or {}).get("vc") != vc.id:
            continue
        at = cluster_in(s, e)
        mine = numbers(inv, at[2]) if at else {}
        if mine:
            e.meta = {**e.meta, "cap": theirs(dict(e.meta.get("cap") or {}), mine, when)}


def groups_of(s, e: Element) -> dict[str, dict]:
    """2.5d: the port groups of the vCenter of a cluster, by name: their VLAN and their switch. Empty while it has no vCenter that was read."""
    vc = (e.meta or {}).get("vc")
    return {g["name"]: g for g in (get_setting(s, inv_key(vc), {}) or {}).get("pgs") or []} if isinstance(vc, str) else {}


def tie(s) -> None:
    """2.5d: a Nutanix cluster on ESXi stands under its vCenter by itself, from the last reading of each vCenter.

    Its nodes are the hosts of a cluster of the vCenter: by management address or by name. Else a cluster on AOS there has its name.
    A vCenter chosen by hand stays, while it is in Components.
    """
    vcs = {e.id: e for e in s.scalars(select(Element).where(Element.kind == "vCenter"))}
    todo = [e for e in s.scalars(select(Element).where(Element.kind == "Nutanix ESXi cluster")) if (e.meta or {}).get("vc") not in vcs]
    if not todo or not vcs:
        return
    nodes = {e.id: [] for e in todo}
    for x in s.scalars(select(Element).where(Element.part.in_(nodes))):
        nodes[x.part].append(x)
    for vc in vcs.values():
        inv = get_setting(s, inv_key(vc), {}) or {}
        for cl in inv.get("clusters") or []:
            e = next((e for e in todo if _same_hosts(inv, cl, nodes[e.id])), None) or next((e for e in todo if _same_name(cl, e)), None)
            if e is not None:
                e.meta = {**(e.meta or {}), "vc": vc.id}
                todo.remove(e)


def _same_hosts(inv: dict, cl: dict, nodes: list[Element]) -> bool:
    """One of these nodes is a host of this cluster of the vCenter: by its management address, or by its name."""
    hosts = [h for h in inv.get("hosts") or [] if h["cluster"] == cl["id"]]
    at = {h["mgmt"] for h in hosts if h.get("mgmt")} | {h["name"] for h in hosts if _ipish(h["name"])}
    called = {n for h in hosts if not _ipish(h["name"]) for n in (h["name"].lower(), short(h["name"].split(".")[0]))}
    return any(set(x.ips or []) & at or {x.name.lower(), *(f.lower() for f in x.fqdns or [])} & called for x in nodes)


def _same_name(cl: dict, e: Element) -> bool:
    return cl["storage"] == "Nutanix (AOS)" and e.name.lower() in (cl["name"].lower(), short(cl["name"]))


def cluster_in(s, e: Element) -> tuple[Element, dict, dict] | None:
    """2.5d: where a cluster on ESXi is: (its vCenter, what its last reading gave, this cluster in it)."""
    ref = (e.meta or {}).get("vc")
    vc = s.get(Element, ref) if isinstance(ref, str) and ref else None
    inv = (get_setting(s, inv_key(vc), {}) or {}) if vc is not None else {}
    cls, src = inv.get("clusters") or [], (e.meta or {}).get("vcsrc") or {}
    cl = next((x for x in cls if src.get("vc") == ref and x["id"] == src.get("id")), None)
    if cl is None and cls:
        nodes = list(s.scalars(select(Element).where(Element.part == e.id)))
        cl = next((x for x in cls if _same_hosts(inv, x, nodes)), None) or next((x for x in cls if _same_name(x, e)), None)
    return (vc, inv, cl) if cl is not None else None


def switches(inv: dict, cl: dict) -> list[dict]:
    """2.5d: the switches of a cluster of a vCenter: the standard ones (one on each host) and the distributed ones, with how many of its hosts have each.

    "out": it has a network card of its hosts, so its VLANs leave them. vSwitchNutanix is left out: Nutanix keeps it between a host and its CVM.
    """
    hosts = [h for h in inv.get("hosts") or [] if h["cluster"] == cl["id"]]
    out: dict[str, dict] = {}
    for h in hosts:
        for kind, vs in (("distributed", h.get("dvsn") or []), ("standard", h.get("vss") or [])):
            for v in vs:
                if v["name"] == "vSwitchNutanix":
                    continue
                row = out.setdefault(f"{kind}|{v['name']}", {"id": f"{kind}|{v['name']}", "name": v["name"], "kind": kind, "on": 0, "of": len(hosts), "out": False})
                row["on"] += 1
                row["out"] |= bool(v.get("nics"))
    return sorted(out.values(), key=lambda x: (x["kind"], x["name"].lower()))


def run_one(s, vc: Element, who: str, ip: str = "", auto: bool = False, step=None) -> list[str]:
    """Read one vCenter now and keep what it says. Errors are kept on the component, to be shown on its page. step: as in read()."""
    cfg = (vc.meta or {}).get("vc") or {}
    try:
        login, password = credentials(s, cfg)
        got = read(cfg["url"], login, password, web.published_cas(s), step=step)
    except (Refused, web.Refused) as x:
        vc.meta = {**(vc.meta or {}), "vc": {**cfg, "err": str(x), "tried": now().isoformat(timespec="minutes")}}
        record(s, who, ip, "vCenter not read", vc.name, str(x))
        raise Refused(str(x)) from None
    if step:
        step(4)
    tasks.alone(s)  # 2.6a
    cfg = (vc.meta or {}).get("vc") or cfg
    when = now().isoformat(timespec="minutes")
    words, said = keep(s, vc, got, when), []
    if cfg.get("add"):  # 2.5a: what it found is added, then kept again: the VMs of the new clusters, in the new subnets
        from . import adds
        from .prism import keep_vm_addresses

        new = adds.Adding(s, vc, who, ip)
        new.part("its clusters", new.vcenter_clusters)
        new.part("its port groups", new.vcenter_nets)
        words = keep(s, vc, got, when)
        moved = keep_vm_addresses(s, vc, [{"id": v["id"], "name": v["name"], "ips": [a for n in v["nics"] for a in n["ips"]]} for v in got["vms"]])
        words += [moved] if moved else []
        said = new.end()
    tie(s)
    on_nutanix(s, vc, get_setting(s, inv_key(vc), {}) or {}, when)
    vers = versions(s, vc, when)
    vc.meta = {**(vc.meta or {}), "vc": {**cfg, "err": "", "at": when, "seen": ", ".join(words), "took": got["took"], "calls": got["calls"], "version": got.get("version", "")}}
    record(s, who, ip, "vCenter read", vc.name, "; ".join(words + vers)[:3000])
    return said + words + vers


def reading(s, e: Element, who: str, who_name: str, work: bool = True) -> str:
    """A task for one reading of a vCenter. Gives its id."""
    return tasks.begin(s, "vcenter", e.id, f"Reading of {e.name}", who, who_name, state="queued" if work else "running")


def run_task(task_id: str, element_id: str, who: str, ip: str = "", auto: bool = False) -> bool:
    """One reading, as a task. Gives True when it was read."""
    from . import db
    work = tasks.Work(task_id)
    work.start()
    with db.session() as s:
        e = s.get(Element, element_id)
        if e is None:
            work.end("failed", "This vCenter is not in Components any more.")
            return False
        try:
            lines = run_one(s, e, who, ip, auto=auto, step=lambda i: work.step(STEPS[i - 1], i, len(STEPS)))
        except Refused as x:
            s.commit()
            work.end("failed", str(x))
            return False
        s.commit()
    work.end("done", "; ".join(lines)[:600] or "no change")
    return True


def queue(s) -> list[tuple[str, str]]:
    """At each automatic scan: a task for every vCenter that asks for it: [(task id, element id)]."""
    out = []
    for e in s.scalars(select(Element).where(Element.kind == "vCenter")):
        if ((e.meta or {}).get("vc") or {}).get("on") and not tasks.live(s, "vcenter", e.id):
            out.append((reading(s, e, SYSTEM, SYSTEM), e.id))
    return out


def launch(todo: list[tuple[str, str]]) -> None:
    """Read them at the same time, in threads, so that the scan scheduler is never held up."""
    tasks.side_by_side(todo, lambda t, i: run_task(t, i, SYSTEM, auto=True), "vcenter-reading")


# ---------- clusters into Components

def _host_net(h: dict, sw) -> list[dict]:
    """2.5a: the virtual switches of an ESXi host with the switch port of each card that CDP or LLDP names, as Network of the nodes keeps them."""
    peers = {p["dev"]: p["peer"] for p in h.get("pnics") or [] if p.get("peer") and p["peer"].get("port")}
    out = []
    for v in [*(h.get("vss") or []), *(h.get("dvsn") or [])]:
        nics = []
        for dev in v.get("nics") or []:
            x = peers.get(dev)
            e = sw.find(re.sub(r"\(.*\)$", "", x.get("sw") or ""), x.get("ip", "")) if x else None  # CDP of a Cisco: tor-a(FDO2233445)
            if e is not None:
                nics.append({"nic": dev[:20], "sw": e.id, "port": x["port"][:60]})
        if nics:
            out.append({"name": v["name"][:30], "use": "Management" if v["name"] in (h.get("mgsw") or []) else "Workloads", "bond": "", "mode": "Active-backup", "stop": True, "nics": nics})
    return out[:8]


def short(name: str) -> str:
    """A name Components takes: "Cluster Prod 01" gives cluster-prod-01."""
    return re.sub(r"[^a-z0-9-]+", "-", name.strip().lower()).strip("-")[:63].strip("-")


def _node(h: dict, fallback: str, net: list[dict]) -> dict:
    """An ESXi host as a node of New cluster: its name, its addresses, its Host client, its network."""
    ips = [{"role": "Management", "ip": h["mgmt"]}] if h.get("mgmt") else []
    for v in h.get("vmks") or []:
        for role in ("vMotion", "vSAN"):
            if role in v["uses"] and v["ip"] and all(x["ip"] != v["ip"] for x in ips):
                ips.append({"role": role, "ip": v["ip"]})
    fq = h["name"] if "." in h["name"] and not _ipish(h["name"]) else ""
    return {"name": short(h["name"].split(".")[0]) if not _ipish(h["name"]) else fallback[:63], "kind": "ESXi host", "ips": ips, "net": net,
            "access": [{"kind": "web", "label": "Host client", "host": fq or h.get("mgmt", ""), "port": 443, "extra": "/ui", "url": "", "user": "root"}] if fq or h.get("mgmt") else []}


def _missing(s, vc: Element, e: Element, hosts: list[dict]) -> list[dict]:
    """The hosts of a vCenter cluster that its component does not have: by the id vCenter gives (2.5c), by name or by management address."""
    parts = list(s.scalars(select(Element).where(Element.part == e.id)))
    names, ips = {x.name.lower() for x in parts}, {ip for x in parts for ip in x.ips or []}
    known = {src["id"] for x in parts if (src := (x.meta or {}).get("vcsrc") or {}).get("vc") == vc.id}
    return [h for h in hosts if h["id"] not in known and short(h["name"].split(".")[0]) not in names and not (h.get("mgmt") and h["mgmt"] in ips) and (h.get("mgmt") or not _ipish(h["name"]))]


def _apply(c, vc: Element, cl: dict, e: Element | None, hosts: list[dict], r: dict) -> Element:
    """Add a cluster with its hosts, or the hosts a cluster misses, through the cluster form. Stop: the problem, in words."""
    from .prism_import import Switches, _draft, fit
    from .routes.clusters import ClusterIn, change, create

    sw = Switches(c.s, "Found by CDP or LLDP in vCenter")
    if e is None:
        name = short(cl["name"]) or "vmware-cluster"
        nodes = more = [_node(h, f"{name}-{i + 1}", _host_net(h, sw)) for i, h in enumerate(hosts)]
        # its vCenter is a component already: the cluster depends on it (deps), its address stays on the vCenter
        body = {"platform": "vmware", "name": name, "kind": "VMware cluster", "domain": (vc.fqdns or [""])[0].partition(".")[2], "env": vc.env or "",
                "desc": f"Read from {vc.name}", "ips": [], "nodes": nodes, "ctls": [], "need": max(1, len(nodes) - 1), "deps": [vc.id], "take": True,
                "servers": [name], "meta": {"platform": "vmware"}}
        r["clash"], r["know"] = fit(c, body)
        r["notes"] += r["clash"] + r["know"]
        body["takeover"] = [x["ip"] for n in nodes for x in n["ips"]]
        e, _, _ = create(c, ClusterIn.model_validate(body))
    else:
        d = _draft(c.s, e)
        had, more = len(d["nodes"]), [_node(h, f"{e.name}-{len(d['nodes']) + i + 1}", _host_net(h, sw)) for i, h in enumerate(hosts)]
        d["nodes"] += more
        if d["need"] == max(1, had - 1):  # one host may stop: still true with more hosts
            d["need"] = max(1, len(d["nodes"]) - 1)
        r["clash"], r["know"] = fit(c, d, e)
        r["notes"] += r["clash"] + r["know"]
        d["takeover"] = [x["ip"] for n in d["nodes"] for x in n["ips"]]
        change(c, e.id, ClusterIn.model_validate(d))
        r["changes"] = [f"New host {n['name']}" + (f": {n['ips'][0]['ip']}" if n["ips"] else "") for n in more]
    e.meta = {**(e.meta or {}), "vc": vc.id, "vcsrc": {"vc": vc.id, "id": cl["id"], "storage": cl["storage"]}}
    c.s.flush()
    ids = {n["name"]: h["id"] for n, h in zip(more, hosts, strict=True)}
    for x in c.s.scalars(select(Element).where(Element.part == e.id, Element.name.in_(ids))):  # 2.5c: so that the next reading knows it whatever its name here
        x.meta = {**(x.meta or {}), "vcsrc": {"vc": vc.id, "id": ids[x.name]}}
    if sw.added:
        r["notes"].append("Switches found by CDP or LLDP, added: " + ", ".join(x.name + (f" ({x.ips[0]})" if x.ips else "") for x in sw.added) + ".")
    return e


def look(c, vc: Element, pick: set[str] | None, skip: set[str] | None = None) -> list[dict]:
    """Each cluster of the last reading: new (with what would be added), already in Components, or there with hosts to add.

    With pick, the ones ticked are added, each checked on its own through the cluster form (clusters.create, platform vmware): a problem
    stops that one only. skip (2.5a): the hosts an admin deleted here, which a reading does not add again.
    """
    inv = get_setting(c.s, inv_key(vc), None)
    if not inv:
        raise Stop(400, "Read this vCenter first.")
    out = []
    # 2.5e: the nodes of the Nutanix clusters on ESXi that are in Components: a cluster with these hosts is the same one, whatever was read of its datastores
    nx = list(c.s.scalars(select(Element).where(Element.part.in_(select(Element.id).where(Element.kind == "Nutanix ESXi cluster")))))
    for cl in inv["clusters"]:
        hosts = [h for h in inv["hosts"] if h["cluster"] == cl["id"]]
        r = {"key": cl["id"], "name": cl["name"], "storage": cl["storage"], "ha": cl["ha"], "drs": cl["drs"], "vms": cl["vms"], "hosts": [], "state": "", "as": "", "problem": "",
             "done": False, "notes": [], "clash": [], "know": [], "changes": []}
        out.append(r)
        for h in hosts:
            r["hosts"].append({"name": h["name"], "version": " ".join(x for x in (h.get("version") or "", h.get("build") and f"({h['build']})" or "") if x), "model": h.get("model") or "",
                               "mgmt": h.get("mgmt", ""), "maint": bool(h.get("maint")),
                               "uplinks": [{"dev": p["dev"], "speed": p.get("speed"), **({"sw": p["peer"]["sw"], "port": p["peer"]["port"], "via": p["peer"]["via"]} if p.get("peer") else {})}
                                           for p in h.get("pnics", [])]})
        e = _target(c.s, vc, cl)
        if e is not None:
            r["state"], r["as"] = "there", e.name
            hosts = [h for h in _missing(c.s, vc, e, hosts) if h["id"] not in (skip or ())]
            if not hosts:
                continue
            r["state"] = "changes"
        elif cl["storage"] == "Nutanix (AOS)" or _same_hosts(inv, cl, nx):  # a Nutanix cluster on ESXi: its Prism Central adds it, with its CVMs, and reads its VMs
            r["state"] = "nutanix"
            r["notes"].append("A Nutanix cluster on ESXi: add it from its Prism Central (Look for clusters there), which also reads its CVMs and its VMs.")
            continue
        else:
            r["state"] = "new"
            if not hosts:
                r["problem"] = "No host in this cluster."
                continue
        sp, keep_it = c.s.begin_nested(), False
        try:
            r["as"] = _apply(c, vc, cl, e, hosts, r).name
            keep_it = pick is not None and cl["id"] in pick
        except Stop as x:
            r["problem"] = x.message
        except ValidationError as x:
            err = x.errors()[0]
            r["problem"] = "vCenter gave a value IT Factory cannot keep: " + " ".join(str(p) for p in err["loc"]) + ", " + err["msg"] + "."
        if keep_it:
            sp.commit()
            r["done"] = True
        else:
            sp.rollback()
        if not any(h.get("mgmt") for h in hosts):
            r["notes"].append("No management address read for its hosts: fill them in after adding it.")
    return out


def _ipish(name: str) -> bool:
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return False


def port_groups(s) -> dict:
    """Network, Port groups: every port group of every vCenter read, matched to Network by its VLAN."""
    subs = list(s.scalars(select(Subnet)))
    by_vlan: dict[str, list[Subnet]] = {}
    for x in subs:
        if x.vlan:
            by_vlan.setdefault(str(x.vlan), []).append(x)
    rows, vcs = [], []
    for vc in s.scalars(select(Element).where(Element.kind == "vCenter").order_by(Element.name)):
        inv = get_setting(s, inv_key(vc), None)
        if not inv:
            continue
        vcs.append({"id": vc.id, "name": vc.name, "at": inv.get("at", ""), "wsErr": inv.get("wsErr", "")})
        for g in inv.get("pgs", []):
            vlan = g.get("vlan")
            if g.get("trunk"):
                how, match = "Trunk " + ", ".join(f"{a}-{b}" if a != b else str(a) for a, b in g["trunk"][:6]), []
            elif g.get("pvlan") is not None:
                how, match = f"Private VLAN {g['pvlan']}", by_vlan.get(str(g["pvlan"]), [])
            elif vlan in (None, 0):
                how, match = "No VLAN (untagged)", []
            elif vlan == 4095:
                how, match = "All VLANs (4095)", []
            else:
                how, match = f"VLAN {vlan}", by_vlan.get(str(vlan), [])
            rows.append({"name": g["name"], "kind": g["kind"], "sw": g["sw"], "vc": vc.name, "how": how, "vlan": vlan if isinstance(vlan, int) else None,
                         "hosts": len(g.get("hosts", [])), "subnets": [{"id": x.id, "name": x.name, "cidr": x.cidr} for x in match][:4],
                         "missing": isinstance(vlan, int) and 0 < vlan < 4095 and not match})
    return {"vcenters": vcs, "rows": rows}
