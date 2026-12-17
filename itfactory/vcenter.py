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
Clusters and hosts are looked at, then ticked into Components (clusters.create, platform vmware). Nothing is ever written to vCenter.
"""

import ipaddress
import threading
import time
from urllib.parse import urlsplit

import httpx
from pydantic import ValidationError
from sqlalchemy import select

from . import crypto, tasks, web
from .core import Stop, get_setting, put_setting, record
from .net import Refused
from .tables import Account, AccountPassword, Element, Subnet, now

SYSTEM = "vCenter reading"
VM_DETAIL = 400  # VMs whose cards, disks and guest addresses are read one by one; the others keep their list row
CVM_NET = ("192.168.5.2", "192.168.5.254")  # the NFS server of a Nutanix cluster on ESXi: its CVM, on the internal network
SVC = {"management": "Management", "vmotion": "vMotion", "vsan": "vSAN", "faultToleranceLogging": "Fault tolerance", "vSphereReplication": "Replication",
       "vSphereProvisioning": "Provisioning", "vsanWitness": "vSAN witness"}


def inv_key(e: Element | str) -> str:
    """Where what a vCenter said is kept: its clusters, hosts, switches and port groups."""
    return f"vcinv:{e if isinstance(e, str) else e.id}"


def credentials(s, cfg: dict) -> tuple[str, str]:
    """The user name and password of the vault account chosen to read this vCenter."""
    a = s.get(Account, cfg.get("acc", ""))
    row = s.get(AccountPassword, (a.id, cfg.get("env", ""))) if a else None
    if a is None or row is None:
        raise Refused("The account chosen to read vCenter, or its password for this environment, is not in the vault any more.")
    if a.approval:
        raise Refused(f"{a.name} needs an approval to open: choose a read-only account that does not.")
    return a.name, crypto.box().unseal(row.secret, f"account password:{a.id}:{cfg['env']}")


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
    for h in _list(get, "/api/vcenter/host"):
        hid = str(h.get("host", ""))
        hosts[hid] = {"id": hid, "name": str(h.get("name", ""))[:120], "cluster": in_cluster.get(hid, ""), "state": str(h.get("connection_state", "")),
                      "power": str(h.get("power_state", ""))}
    nets = {str(n.get("network", "")): {"name": str(n.get("name", ""))[:120], "type": str(n.get("type", ""))} for n in _list(get, "/api/vcenter/network")}
    vms, host_of = {}, {}
    for hid in hosts:
        for v in _try(lambda hid=hid: _list(get, f"/api/vcenter/vm?hosts={hid}"), []) or []:
            host_of[str(v.get("vm", ""))] = hid
    for v in _list(get, "/api/vcenter/vm"):
        vid = str(v.get("vm", ""))
        hid = host_of.get(vid, "")
        vms[vid] = {"id": vid, "name": str(v.get("name", ""))[:80], "power": "ON" if v.get("power_state") == "POWERED_ON" else "OFF", "cpu": int(v.get("cpu_count") or 0),
                    "mem": int(v.get("memory_size_MiB") or 0) << 20, "host": hid, "cluster": hosts.get(hid, {}).get("cluster", ""), "nics": [], "disks": [], "os": ""}
    for vid in sorted(vms, key=lambda i: vms[i]["name"].lower())[:VM_DETAIL]:
        st, d = get(f"/api/vcenter/vm/{vid}")
        if st != 200 or not isinstance(d, dict):
            continue
        v = vms[vid]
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
        if v["power"] == "ON":
            st, ifs = get(f"/api/vcenter/vm/{vid}/guest/networking/interfaces")
            for i in ifs if st == 200 and isinstance(ifs, list) else []:
                row = macs.get(str(i.get("mac_address", "")).lower())
                ips = [str(a.get("ip_address", "")) for a in ((i.get("ip") or {}).get("ip_addresses") or []) if _v4(str(a.get("ip_address", "")))]
                if row is not None:
                    row["ips"] = ips[:4]
    return {"version": version, "clusters": clusters, "hosts": list(hosts.values()), "nets": nets, "vms": list(vms.values())}


def _v4(a: str) -> bool:
    try:
        return ipaddress.ip_address(a).version == 4 and not ipaddress.ip_address(a).is_link_local
    except ValueError:
        return False


# ---------- the Web Services API (pyVmomi)

def ws_read(url: str, login: str, password: str, cas: str) -> dict:
    """What REST does not give, from the vSphere Web Services API with pyVmomi, read only. The tests replace this function.

    Gives {"hosts": {moid: {...}}, "dvs": [...], "clusters": {moid: {...}}}; a vCenter IT Factory cannot read this way gives
    Refused, and the reading keeps what REST gave.
    """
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
        return _walk(si.RetrieveContent(), vim)
    finally:
        Disconnect(si)


def _view(content, vim, kind) -> list:
    v = content.viewManager.CreateContainerView(content.rootFolder, [kind], True)
    try:
        return list(v.view)
    finally:
        v.Destroy()


def _walk(content, vim) -> dict:  # pragma: no cover  run against a real vCenter only; its answer is what the tests' stand-in gives
    out = {"hosts": {}, "dvs": [], "clusters": {}}
    for cl in _view(content, vim, vim.ClusterComputeResource):
        dss = []
        for ds in cl.datastore or []:
            sm = ds.summary
            nas = getattr(getattr(ds.info, "nas", None), "remoteHost", "") or "" if str(sm.type).upper().startswith("NFS") else ""
            dss.append({"name": sm.name, "type": str(sm.type), "cap": int(sm.capacity or 0), "free": int(sm.freeSpace or 0), "shared": bool(sm.multipleHostAccess), "nas": nas})
        ex = cl.configurationEx
        out["clusters"][cl._moId] = {"name": cl.name, "ds": dss, "ha": bool(getattr(ex.dasConfig, "enabled", False)), "drs": bool(getattr(ex.drsConfig, "enabled", False))}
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
            "pnics": [{"dev": p.device, "speed": p.linkSpeed.speedMb if p.linkSpeed else 0, "mac": p.mac, **({"peer": peers[p.device]} if p.device in peers else {})} for p in pn.values()],
            "vss": [{"name": v.name, "mtu": v.mtu, "nics": [pn[k].device for k in v.pnic or [] if k in pn]} for v in (net.vswitch if net else [])],
            "pgs": [{"name": g.spec.name, "vlan": g.spec.vlanId, "sw": g.spec.vswitchName} for g in (net.portgroup if net else [])],
            "vmks": [{"dev": n.device, "ip": n.spec.ip.ipAddress if n.spec and n.spec.ip else "", "pg": n.portgroup or "", "uses": svc.get(n.device, [])} for n in (net.vnic if net else [])],
        }
    for d in _view(content, vim, vim.DistributedVirtualSwitch):
        hosts = {m.config.host._moId: [p.pnicDevice for p in getattr(m.config.backing, "pnicSpec", None) or []] for m in d.config.host or []}
        pgs = []
        for g in d.portgroup or []:
            cfg = g.config
            if getattr(cfg, "uplink", False):
                continue
            vl = cfg.defaultPortConfig.vlan if cfg.defaultPortConfig else None
            row = {"name": cfg.name, "vlan": None, "trunk": [], "pvlan": None}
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


def read(url: str, login: str, password: str, cas: str) -> dict:
    """Read one vCenter. Gives the inventory in a shape that does not depend on the API, with how long it took and how many calls."""
    web.check_target(url)
    base = url.rstrip("/")
    t0, calls = time.monotonic(), [0]
    try:
        with web.client(cas, timeout=30) as c:
            st, tok = fetch(c, base, "/api/session", method="POST", auth=httpx.BasicAuth(login, password))
            calls[0] += 1
            if st == 401:
                raise Refused("vCenter refused the user name or the password.")
            if st not in (200, 201) or not isinstance(tok, str):
                raise Refused(f"This does not answer like vCenter 7 or 8 (/api/session): {st}.")

            def get(path: str):
                calls[0] += 1
                return fetch(c, base, path, tok)
            try:
                got = _rest(get)
            finally:
                fetch(c, base, "/api/session", tok, method="DELETE")
    except httpx.HTTPError as e:
        raise Refused(f"vCenter cannot be reached. {web.why(e)}") from None
    try:
        got["ws"], got["wsErr"] = ws_read(url, login, password, cas), ""
    except Refused as e:
        got["ws"], got["wsErr"] = {"hosts": {}, "dvs": [], "clusters": {}}, str(e)
    return got | {"took": round(time.monotonic() - t0, 1), "calls": calls[0]}


def portgroups(got: dict) -> list[dict]:
    """Every port group: on a distributed switch once, on standard switches once per name and VLAN, with the hosts that have it."""
    ws, names = got["ws"], {h["id"]: h["name"] for h in got["hosts"]}
    out = []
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
    return out


def inventory(got: dict) -> dict:
    """What is kept of a reading: the clusters with their storage kind, the hosts with their cards and switch ports, the switches."""
    ws = got["ws"]
    hosts = []
    for h in got["hosts"]:
        x = ws.get("hosts", {}).get(h["id"], {})
        mgmt = next((v["ip"] for v in x.get("vmks", []) if "Management" in v["uses"]), "") or next((v["ip"] for v in x.get("vmks", []) if v["dev"] == "vmk0"), "")
        hosts.append(h | {k: x.get(k) for k in ("version", "build", "vendor", "model", "serial", "cores", "mem", "maint")} | {
            "pnics": x.get("pnics", []), "vss": x.get("vss", []), "vmks": x.get("vmks", []), "mgmt": mgmt,
            "cvm": any(v["name"].upper().startswith("NTNX-") and v["name"].upper().endswith("-CVM") for v in got["vms"] if v["host"] == h["id"])})
    clusters = []
    for cl in got["clusters"]:
        x = ws.get("clusters", {}).get(cl["id"], {})
        mine = [h for h in hosts if h["cluster"] == cl["id"]]
        kind = storage_kind(x.get("ds", [])) or ("Nutanix (AOS)" if mine and all(h["cvm"] for h in mine) else "")
        clusters.append(cl | {"storage": kind, "ds": x.get("ds", [])[:40], "vms": sum(1 for v in got["vms"] if v["cluster"] == cl["id"]), "hosts": [h["id"] for h in mine]})
    dvs = [{k: d[k] for k in ("name", "mtu", "version", "uplinks")} | {"hosts": len(d["hosts"])} for d in ws.get("dvs", [])]
    return {"version": got.get("version", ""), "clusters": clusters, "hosts": hosts, "dvs": dvs, "pgs": portgroups(got), "wsErr": got.get("wsErr", "")}


def _target(s, vc: Element, cl: dict) -> Element | None:
    """The component of a vCenter cluster: the one added from it, else a VMware cluster of the same name."""
    every = list(s.scalars(select(Element).where(Element.kind == "VMware cluster")))
    return (next((e for e in every if ((e.meta or {}).get("vcsrc") or {}).get("vc") == vc.id and (e.meta or {})["vcsrc"].get("id") == cl["id"]), None)
            or next((e for e in every if e.name.lower() == cl["name"].lower()), None))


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
                nics.append({"name": n["net"], "vlan": str(g.get("vlan") or ""), "cidr": sub.cidr if sub else "", "type": "Port group", "ips": n["ips"]})
            host = next((h["name"] for h in inv["hosts"] if h["id"] == v["host"]), "")
            rows.append({"n": v["name"], "p": v["power"], "h": "ESXi", "cpu": v["cpu"], "mem": v["mem"], "ips": [a for n in v["nics"] for a in n["ips"]][:8], "o": "", "pj": "",
                         "subs": [{k: n[k] for k in ("name", "vlan", "cidr", "type")} for n in nics], "id": v["id"], "cats": [], "host": host, "nics": nics,
                         "d": v["disks"], "os": v["os"]})
        put_setting(s, f"vms:{e.id}", {"at": when, "pc": vc.name, "cluster": cl["name"], "vms": rows, "from": "vCenter"})
        meta = dict(e.meta or {})
        cap = dict(meta.get("cap") or {})
        mine = [h for h in inv["hosts"] if h["cluster"] == cl["id"]]
        cap |= {"nodes": len(mine), "cores": sum(h.get("cores") or 0 for h in mine) or None, "mem": sum(h.get("mem") or 0 for h in mine) or None,
                "vms": len(rows), "vmsOn": sum(1 for r in rows if r["p"] == "ON"), "vcpu": sum(r["cpu"] for r in rows), "vmem": sum(r["mem"] for r in rows), "vmsAt": when}
        meta["cap"], meta["vc"] = {k: v for k, v in cap.items() if v is not None}, vc.id
        meta["vcsrc"] = {"vc": vc.id, "id": cl["id"], "storage": cl["storage"]}
        e.meta = meta
    words = [f"{len(inv['clusters'])} cluster(s)", f"{len(inv['hosts'])} host(s)", f"{len(inv['pgs'])} port group(s)", f"{len(got['vms'])} VM(s)"]
    if in_comp:
        words.append(f"VMs kept for {in_comp} cluster(s) in Components")
    if inv["wsErr"]:
        words.append(inv["wsErr"])
    return words


def run_one(s, vc: Element, who: str, ip: str = "", auto: bool = False) -> list[str]:
    """Read one vCenter now and keep what it says. Errors are kept on the component, to be shown on its page."""
    cfg = (vc.meta or {}).get("vc") or {}
    try:
        login, password = credentials(s, cfg)
        got = read(cfg["url"], login, password, web.published_cas(s))
    except (Refused, web.Refused) as x:
        vc.meta = {**(vc.meta or {}), "vc": {**cfg, "err": str(x), "tried": now().isoformat(timespec="minutes")}}
        record(s, who, ip, "vCenter not read", vc.name, str(x))
        raise Refused(str(x)) from None
    when = now().isoformat(timespec="minutes")
    words = keep(s, vc, got, when)
    vc.meta = {**(vc.meta or {}), "vc": {**cfg, "err": "", "at": when, "seen": ", ".join(words), "took": got["took"], "calls": got["calls"], "version": got.get("version", "")}}
    record(s, who, ip, "vCenter read", vc.name, "; ".join(words))
    return words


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
            lines = run_one(s, e, who, ip, auto=auto)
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
    """Read them one after another, in a thread, so that the scan scheduler is never held up."""
    if todo:
        threading.Thread(target=lambda: [run_task(t, i, SYSTEM, auto=True) for t, i in todo], name="vcenter-reading", daemon=True).start()


# ---------- clusters into Components

def look(c, vc: Element, pick: set[str] | None) -> list[dict]:
    """Each cluster of the last reading: new (with what would be added) or already in Components.

    With pick, the new ones ticked are added, each checked on its own through the cluster form (clusters.create, platform vmware):
    a problem stops that one only.
    """
    from .routes.clusters import ClusterIn, create
    inv = get_setting(c.s, inv_key(vc), None)
    if not inv:
        raise Stop(400, "Read this vCenter first.")
    out = []
    dom = (vc.fqdns or [""])[0].partition(".")[2]
    for cl in inv["clusters"]:
        hosts = [h for h in inv["hosts"] if h["cluster"] == cl["id"]]
        r = {"key": cl["id"], "name": cl["name"], "storage": cl["storage"], "ha": cl["ha"], "drs": cl["drs"], "vms": cl["vms"], "hosts": [], "state": "", "as": "", "problem": "",
             "done": False, "notes": []}
        for h in hosts:
            r["hosts"].append({"name": h["name"], "version": " ".join(x for x in (h.get("version") or "", h.get("build") and f"({h['build']})" or "") if x), "model": h.get("model") or "",
                               "mgmt": h.get("mgmt", ""), "maint": bool(h.get("maint")),
                               "uplinks": [{"dev": p["dev"], "speed": p.get("speed"), **({"sw": p["peer"]["sw"], "port": p["peer"]["port"], "via": p["peer"]["via"]} if p.get("peer") else {})}
                                           for p in h.get("pnics", [])]})
        e = _target(c.s, vc, cl)
        if e is not None:
            r["state"], r["as"] = "there", e.name
            out.append(r)
            continue
        if cl["storage"] == "Nutanix (AOS)":  # a Nutanix cluster on ESXi: its Prism Central adds it, with its CVMs, and reads its VMs
            r["state"] = "nutanix"
            r["notes"].append("A Nutanix cluster on ESXi: add it from its Prism Central (Look for clusters there), which also reads its CVMs and its VMs.")
            out.append(r)
            continue
        r["state"] = "new"
        nodes = []
        for i, h in enumerate(hosts):
            name = h["name"].split(".")[0][:63] if not _ipish(h["name"]) else f"{cl['name']}-{i + 1}"[:63]
            ips = [{"role": "Management", "ip": h["mgmt"]}] if h.get("mgmt") else []
            for v in h.get("vmks", []):
                for role in ("vMotion", "vSAN"):
                    if role in v["uses"] and v["ip"] and all(x["ip"] != v["ip"] for x in ips):
                        ips.append({"role": role, "ip": v["ip"]})
            fq = h["name"] if "." in h["name"] and not _ipish(h["name"]) else ""
            nodes.append({"name": name, "kind": "ESXi host", "ips": ips, "access": [{"kind": "web", "label": "Host client", "host": fq or h.get("mgmt", ""), "port": 443, "extra": "/ui",
                                                                                       "url": "", "user": "root"}] if fq or h.get("mgmt") else []})
        if not nodes:
            r["problem"] = "No host in this cluster."
            out.append(r)
            continue
        # its vCenter is a component already: the cluster depends on it (deps), its address stays on the vCenter
        body = {"platform": "vmware", "name": cl["name"][:63], "kind": "VMware cluster", "domain": dom, "env": vc.env or "", "desc": f"Read from {vc.name}",
                "ips": [], "nodes": nodes, "ctls": [], "need": max(1, len(nodes) - 1), "deps": [vc.id], "take": True,
                "servers": [cl["name"]], "meta": {"platform": "vmware"}, "takeover": [x["ip"] for n in nodes for x in n["ips"]]}
        sp = c.s.begin_nested()
        keep_it = False
        try:
            made, _, _ = create(c, ClusterIn.model_validate(body))
            made.meta = {**(made.meta or {}), "vc": vc.id, "vcsrc": {"vc": vc.id, "id": cl["id"], "storage": cl["storage"]}}
            r["as"] = made.name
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
        out.append(r)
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
