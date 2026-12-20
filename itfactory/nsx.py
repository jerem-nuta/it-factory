"""2.5e: VMware NSX read into VPCs and overlay, and into Network.

Jerem, 18 December 15:26, on the import of VPCs: "Why not import ? ... or the Tier-1 gateways and segments from NSX (Policy API), Paste their JSON
answers here: IT Factory does not call them itself", and 15:27: "I don't have nsx currently but plan to". So it is written from the published
reference of the Policy API (developer.broadcom.com, NSX 4.2) and tried on a stand-in (tests/fakensx.py), not on a real NSX yet.

An NSX Manager is a component with a read-only vault account (meta.nsx: url, acc, env, on, add), a user with the role Auditor. At each automatic
scan, or Read now, IT Factory asks, GET only:
- /api/v1/node/version: its version;
- /policy/api/v1/infra/tier-1s: the Tier-1 gateways, the Tier-0 each hangs on and what it announces;
- /policy/api/v1/infra/segments, and /infra/tier-1s/{id}/segments, which the first one does not give: each segment, what it hangs on, its range
  and its gateway, or its VLAN;
- /policy/api/v1/infra/tier-0s, with their locale services, the interfaces to the outside, the AS number and the BGP neighbours;
- /api/v1/fabric/compute-managers: the vCenters it works with.

What it has and IT Factory has not is added (adds.py), as for a Prism Central: a Tier-1 gateway with its segments in VPCs and overlay, the network of
a Tier-0 to the outside as an external network, and a segment on a VLAN as a name of that VLAN in Network. Nothing is changed in NSX, nothing is
removed here. What is read is kept in the setting nsx:<component id>; a part NSX does not give keeps what was kept before.
"""

import ipaddress
import re
from urllib.parse import quote

import httpx
from sqlalchemy import select

from . import prism, tasks, web
from .core import get_setting, put_setting, record
from .net import Refused
from .tables import Element, now

KIND = "NSX Manager"
POLICY = "/policy/api/v1"
PAGES, EACH = 100, 1000  # at most 100 pages of 1000 for one list
MOST = 2000  # Tier-1 gateways, and Tier-0 gateways, read one by one


def key(e: Element | str) -> str:
    """Where what was read of an NSX Manager is kept."""
    return f"nsx:{e if isinstance(e, str) else e.id}"


def fetch(c: httpx.Client, base: str, path: str, auth) -> tuple[int, object]:
    """One GET. The tests replace this function with a stand-in NSX."""
    r = c.get(base + path, auth=auth, headers={"Accept": "application/json"})
    try:
        return r.status_code, r.json() if r.content else {}
    except ValueError:
        return r.status_code, {}


def rows(c: httpx.Client, base: str, path: str, auth) -> tuple[int, list[dict] | None]:
    """Every line of a list, page after page: its answer, then the lines, or None when NSX does not give it."""
    out, cursor = [], ""
    for _ in range(PAGES):
        st, body = fetch(c, base, f"{path}?page_size={EACH}" + (f"&cursor={quote(cursor, safe='')}" if cursor else ""), auth)
        if st != 200 or not isinstance(body, dict):
            return st, None
        out += [x for x in body.get("results") or [] if isinstance(x, dict)]
        cursor = str(body.get("cursor") or "")
        if not cursor:
            break
    return 200, out


def read(url: str, login: str, password: str, cas: str) -> dict:
    """Read one NSX Manager, GET only. Gives what parse() gives."""
    web.check_target(url)
    base, auth = url.rstrip("/"), httpx.BasicAuth(login, password)
    raw: dict = {"fixed": [], "up": {}, "bgp": {}, "peers": {}}
    try:
        with web.client(cas, timeout=30) as c:
            ask = lambda path: rows(c, base, path, auth)  # noqa: E731
            st, raw["t1s"] = ask(f"{POLICY}/infra/tier-1s")
            if st in (401, 403):
                raise Refused("NSX refused this account: check its user name, its password, and that it has the role Auditor.")
            if raw["t1s"] is None:
                raise Refused(f"This does not answer like NSX Manager (Policy API): {st}.")
            st, ver = fetch(c, base, "/api/v1/node/version", auth)
            raw["version"] = str((ver.get("product_version") or ver.get("node_version") or "") if st == 200 and isinstance(ver, dict) else "")
            raw["segs"] = ask(f"{POLICY}/infra/segments")[1]
            for t in raw["t1s"][:MOST]:  # a segment made under a Tier-1 gateway is in its own list only
                raw["fixed"] += ask(f"{POLICY}/infra/tier-1s/{quote(str(t.get('id')), safe='')}/segments")[1] or []
            raw["t0s"] = ask(f"{POLICY}/infra/tier-0s")[1]
            for t in (raw["t0s"] or [])[:MOST]:
                at = f"{POLICY}/infra/tier-0s/{quote(str(t.get('id')), safe='')}/locale-services"
                for x in ask(at)[1] or []:
                    here = f"{at}/{quote(str(x.get('id')), safe='')}"
                    raw["up"].setdefault(t.get("id"), []).extend(ask(f"{here}/interfaces")[1] or [])
                    raw["peers"].setdefault(t.get("id"), []).extend(ask(f"{here}/bgp/neighbors")[1] or [])
                    st, bgp = fetch(c, base, f"{here}/bgp", auth)
                    if st == 200 and isinstance(bgp, dict) and bgp.get("local_as_num"):
                        raw["bgp"].setdefault(t.get("id"), bgp)
            raw["vcs"] = ask("/api/v1/fabric/compute-managers")[1]
    except httpx.HTTPError as e:
        raise Refused(f"NSX cannot be reached. {web.why(e)}") from None
    return parse(raw)


# ---------- its answers, in the shape IT Factory keeps

def called(x: dict) -> str:
    """Its name, as a VPC takes it here: no space. Two words or more are joined with a dash."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", str(x.get("display_name") or x.get("id") or "")).strip("-._")[:63]


def short(v: str) -> str:
    """4.2.1.0.0.24304122 as people say it: 4.2.1; a fourth number that says something stays, 4.2.1.3."""
    p = re.findall(r"\d+", v)[:4]
    return ".".join(p[:3] if len(p) == 4 and p[3] == "0" else p)


def as_number(v) -> str:
    """An AS number in figures: 1.10 is 65546 (NSX takes both)."""
    a, _, b = str(v or "").strip().partition(".")
    if not a.isdigit() or (b and not b.isdigit()):
        return ""
    return str(int(a) * 65536 + int(b)) if b else str(int(a))


def _v4(text) -> ipaddress.IPv4Interface | None:
    try:
        return ipaddress.IPv4Interface(str(text))
    except ValueError:
        return None


def _segment(x: dict, under: str = "") -> dict:
    """A segment: what it hangs on, its range and its gateway, or its VLAN."""
    at = next((i for n in x.get("subnets") or [] if isinstance(n, dict) and (i := _v4(n.get("gateway_address"))) is not None and "/" in str(n.get("gateway_address"))), None)
    vlans = [str(v) for v in x.get("vlan_ids") or []]
    return {"id": str(x.get("path") or x.get("id") or ""), "name": str(x.get("display_name") or x.get("id") or "")[:80], "on": str(x.get("connectivity_path") or under),
            "cidr": str(at.network) if at else "", "gw": str(at.ip) if at else "", "vlans": vlans[:40], "down": x.get("admin_state") == "DOWN"}


def _tier0(t: dict, raw: dict) -> dict:
    """A Tier-0 gateway: its AS number, its interfaces to the outside, its BGP neighbours."""
    up = []
    for x in raw["up"].get(t.get("id")) or []:
        if x.get("type", "EXTERNAL") != "EXTERNAL":
            continue
        i = next((i for n in x.get("subnets") or [] if isinstance(n, dict) for a in n.get("ip_addresses") or [] if (i := _v4(f"{a}/{n.get('prefix_len')}")) is not None), None)
        if i is not None:
            up.append({"name": str(x.get("display_name") or x.get("id") or "")[:40], "ip": str(i.ip), "cidr": str(i.network), "seg": str(x.get("segment_path") or "")})
    peers = [{"name": str(p.get("display_name") or p.get("id") or "")[:40], "ip": str(i.ip), "asn": as_number(p.get("remote_as_num"))}
             for p in raw["peers"].get(t.get("id")) or [] if (i := _v4(p.get("neighbor_address"))) is not None]
    bgp = raw["bgp"].get(t.get("id")) or {}
    return {"id": str(t.get("path") or f"/infra/tier-0s/{t.get('id')}"), "name": called(t), "asn": as_number(bgp.get("local_as_num")) if bgp.get("enabled") is not False else "",
            "up": sorted(up, key=lambda x: x["name"].lower())[:32], "peers": sorted(peers, key=lambda x: x["name"].lower())[:32]}


def parse(raw: dict) -> dict:
    """The answers of NSX, in the shape IT Factory keeps. A part not given is None."""
    t0s = None if raw.get("t0s") is None else [_tier0(t, raw) for t in raw["t0s"]]
    t1s = []
    for t in raw["t1s"]:
        path, says = str(t.get("path") or f"/infra/tier-1s/{t.get('id')}"), t.get("route_advertisement_types") or []
        # routed: it announces its segments to its Tier-0. Else its ranges stay inside, behind its NAT or with no way out
        routed = bool(t.get("tier0_path")) and "TIER1_CONNECTED" in says and t.get("type") != "NATTED"
        t1s.append({"id": path, "name": called(t), "said": str(t.get("display_name") or t.get("id") or "")[:80], "t0": str(t.get("tier0_path") or ""), "mode": "nonat" if routed else "nat"})
    segs = None
    if raw.get("segs") is not None:
        segs = {}
        for x in raw["segs"]:
            segs.setdefault(str(x.get("path") or x.get("id")), _segment(x))
        for x in raw.get("fixed") or []:
            segs.setdefault(str(x.get("path") or x.get("id")), _segment(x, str(x.get("parent_path") or "")))
        segs = sorted(segs.values(), key=lambda x: x["name"].lower())[:20000]
    vcs = None if raw.get("vcs") is None else [str(x.get("server") or "")[:200] for x in raw["vcs"] if x.get("server")][:50]
    return {"version": short(raw.get("version") or ""), "t0s": t0s, "t1s": sorted(t1s, key=lambda x: (x["name"].lower(), x["id"]))[:MOST], "segs": segs, "vcs": vcs}


# ---------- what it gives to the pages

def _nets(kept: dict) -> tuple[dict[str, dict], dict[str, list[dict]]]:
    """The Tier-0 gateways by path, and the segments with a range by what they hang on."""
    on: dict[str, list[dict]] = {}
    for x in kept.get("segs") or []:
        if x["cidr"] and not x["vlans"]:
            on.setdefault(x["on"], []).append(x)
    return {t["id"]: t for t in kept.get("t0s") or []}, on


def outside(kept: dict, t0: dict | None) -> list[dict]:
    """The networks of a Tier-0 to the outside, each once: its range, and the name and the VLAN of its segment."""
    segs, out = {x["id"]: x for x in kept.get("segs") or []}, {}
    for u in (t0 or {}).get("up") or []:
        x = segs.get(u["seg"]) or {}
        vlan = x["vlans"][0] if len(x.get("vlans") or []) == 1 and x["vlans"][0].isdigit() and 1 <= int(x["vlans"][0]) <= 4094 else ""
        out.setdefault(u["cidr"], {"name": called({"display_name": x.get("name") or f"{t0['name']}-uplink"}), "cidr": u["cidr"], "vlan": vlan, "ext": True, "nat": False})
    return list(out.values())


def vpcs(kept: dict) -> list[dict]:
    """Its Tier-1 gateways with their segments, as the VPCs of a Prism Central are kept (prism.vpcs_key), for VPCs and overlay."""
    t0s, on = _nets(kept)
    out, names = [], set()
    for t in kept.get("t1s") or []:
        t0 = t0s.get(t["t0"])
        ext = next(iter(outside(kept, t0)), {}) if t["mode"] == "nonat" else {}
        name = next(n for n in (t["name"], *(f"{t['name'][:58]}-{i}" for i in range(2, MOST + 3))) if n.lower() not in names)  # two with the same name: the second is x-2
        names.add(name.lower())
        bgp = {"asn": t0["asn"], "gws": [{"name": u["name"], "ip": u["ip"]} for u in t0["up"] if u["cidr"] == ext.get("cidr")],
               "peers": [p for p in t0["peers"] if ext and ipaddress.IPv4Address(p["ip"]) in ipaddress.IPv4Network(ext["cidr"])]} if t0 and t["mode"] == "nonat" else {}
        out.append({"name": name, "plat": "nsx", "t0": t0["name"] if t0 else called({"display_name": t["t0"].rsplit("/", 1)[-1]}), "mode": t["mode"], "ext": ext.get("name", ""),
                    "extCidr": ext.get("cidr", ""), "bgp": bgp, "subnets": [{"name": x["name"][:40], "cidr": x["cidr"], "gw": x["gw"]} for x in on.get(t["id"], [])], "fips": []})
    return out


def vlans(e: Element, kept: dict) -> list[dict]:
    """Its segments on one VLAN, as lines for Network (routes/inventory.py): NSX gives no range for them, so each is a name of that VLAN."""
    used = {u["seg"] for t in kept.get("t0s") or [] for u in t["up"]}  # the way out of a Tier-0: an external network of VPCs and overlay
    return [{"key": f"{e.id}|{x['id']}", "pc": e.name, "src": "NSX", "name": x["name"], "vlan": x["vlans"][0], "cidr": "", "gw": "", "pool": [], "clname": e.name, "cl": "", "at": kept.get("at", "")}
            for x in kept.get("segs") or [] if len(x["vlans"]) == 1 and x["vlans"][0].isdigit() and 1 <= int(x["vlans"][0]) <= 4094 and x["id"] not in used]


def alone(kept: dict) -> list[dict]:
    """The segments with a range that no Tier-1 gateway routes: on a Tier-0, or on nothing."""
    gates = {t["id"] for t in kept.get("t1s") or []}
    return [x for x in kept.get("segs") or [] if x["cidr"] and not x["vlans"] and x["on"] not in gates]


def keep(s, e: Element, got: dict, when: str) -> list[str]:
    """Keep what was read; a part not given keeps what was kept before. VPCs and overlay compares itself with it."""
    kept = get_setting(s, key(e), {})
    kept |= {k: v for k, v in got.items() if v is not None and (k != "version" or v)}
    kept["at"] = when
    put_setting(s, key(e), kept)
    put_setting(s, prism.vpcs_key(e), {"at": when, "pc": e.name, "src": "nsx", "vpcs": vpcs(kept)})
    nets: dict[str, dict] = {}
    for t in kept.get("t0s") or []:
        for n in outside(kept, t):
            nets.setdefault(n["cidr"], n)
    put_setting(s, prism.nets_key(e), {"at": when, "pc": e.name, "src": "nsx", "nets": list(nets.values())})
    if got["version"]:
        prism._set(e, {"NSX": (got["version"], None)}, when, by="NSX")
    n = lambda k: len(kept.get(k) or [])  # noqa: E731
    words = [f"{n('t1s')} Tier-1 gateway(s)", f"{n('segs')} segment(s)", f"{n('t0s')} Tier-0 gateway(s)"]
    return words + [f"{len(alone(kept))} segment(s) on no Tier-1 gateway"] * bool(alone(kept))


def run_one(s, e: Element, who: str, ip: str = "") -> list[str]:
    """Read one NSX Manager now, keep it, and add what it has and IT Factory has not; Activity says what was read, or why not."""
    from . import adds
    from .automation import _account

    cfg = (e.meta or {}).get("nsx") or {}
    when = now().isoformat(timespec="seconds")
    try:
        login, password = _account(s, {"acc": cfg.get("acc", ""), "env": cfg.get("env", ""), "name": "NSX"})
        got = read(cfg.get("url", ""), login, password, web.published_cas(s))
    except Refused as x:
        e.meta = {**(e.meta or {}), "nsx": {**cfg, "err": str(x)[:300], "at": when}}
        record(s, who, ip, "NSX not read", e.name, str(x)[:300])
        raise
    tasks.alone(s)  # 2.6a
    words = keep(s, e, got, when)
    if cfg.get("add") is not False:
        new = adds.Adding(s, e, who, ip)
        new.part("its networks", new.nsx_nets)
        words += new.end()
    e.meta = {**(e.meta or {}), "nsx": {**cfg, "err": "", "at": when, "seen": ", ".join(words)[:1500]}}
    record(s, who, ip, "NSX read", e.name, ", ".join(words)[:3000])
    return words


def wanted(s) -> list[str]:
    """The NSX Managers read at each automatic scan."""
    return [e.id for e in s.scalars(select(Element).where(Element.kind == KIND)) if ((e.meta or {}).get("nsx") or {}).get("on")]
