"""2.7d: what the form of a new NKP cluster finds and proposes by itself (samples 12 and 13 of demo-2.7d).

Jerem, 24 December 2026, 09:04: "Nkp forms, user can pickup the versions available , the target pc, the base vm (qcow) a default subnet propose
with ipam , two adresses for k8s static (to be check) and a range for load bancing solutions"; 09:09: "CAN the nkp images be find automaticaly on pc
?"; 09:22: "Using a tag ? Maybe or catégories".

- found(): the node images of a Prism Central, read with the account that reads. An image is known first by its category NKPImage: <NKP version>,
  which stays when the image is renamed and says the exact version; then by the name Nutanix gives it, which says the Kubernetes only.
- proposed(): a subnet of the cluster where addresses come by themselves (a pool of Prism Central, or a DHCP), then one fixed address for the API
  and a range for the load balancer beside it: in the range the admins kept for NKP, else outside the pools; free in Network and on no VM (a change
  that waits or runs keeps its addresses in Network since 2.7b).
- quiet(): the addresses on which something answers now (a ping where the server may send one, and the ports 22, 443 and 6443).
- usual(): the usual choices an admin sets once for each cluster of Nutanix; the form begins with them.
"""

import contextlib
import ipaddress
import re
import socket
from concurrent.futures import ThreadPoolExecutor

import httpx
from sqlalchemy import select

from . import net, nkpcli, ntnxapi, prismdr, prismwrite, scanner, web
from .automation import _account
from .core import Ctx, Stop
from .net import Refused
from .tables import Element, Setting, Subnet

KEY = "nkpusual"
CATEGORY = "NKPImage"
IMAGE = re.compile(r"^nkp-(?P<os>rocky|ubuntu|rhel|flatcar)-(?P<osv>\d+(?:\.\d+)?)(?:-[a-z0-9]+)*?-(?P<k8s>1\.\d+\.\d+)(?:-(?P<made>\d{8,14}))?(?:\.(?:qcow2|img))?$", re.I)
SYSTEMS = {"rocky": "Rocky Linux", "ubuntu": "Ubuntu", "rhel": "RHEL", "flatcar": "Flatcar"}
IMAGES = "/api/vmm/v4.0/content/images"
PORTS = (22, 443, 6443)
LB = 10


def image_of(name: str) -> dict | None:
    """What the name of a node image says: {"system", "k8s", "made"}; None when it is not a name that Nutanix gives."""
    m = IMAGE.match(name.strip())
    if m is None:
        return None
    return {"system": f"{SYSTEMS[m['os'].lower()]} {m['osv']}", "k8s": m["k8s"], "made": m["made"] or ""}


# ---------- the images of a Prism Central


@contextlib.contextmanager
def reader(s, pc: Element):
    """get(method, address) on a Prism Central with the account of its readings: finding an image needs no account that writes."""
    m = (pc.meta or {}).get("prism") or {}
    if not m.get("url") or not m.get("acc"):
        raise Refused(f"{pc.name} has no account for its readings (Components, Edit, Versions from Prism).")
    login, password = _account(s, {"acc": m["acc"], "env": m.get("env", ""), "name": pc.name})
    with prismdr.session(m["url"], login, password, web.published_cas(s)) as get:
        yield ntnxapi.Versions(get, pc.name)


def _all(get, path: str, what: str) -> list[dict]:
    rows, page = [], 0
    while page < 20:
        st, ans, _ = get("GET", f"{path}{'&' if '?' in path else '?'}$page={page}&$limit=100")
        if st != 200:
            raise Refused(prismwrite.why(st, ans, what))
        got = ans.get("data") or []
        rows += got
        page += 1
        if len(got) < 100:
            break
    return rows


def found(s, pc: Element, version: str = "", k8s: str = "", cluster: str = "") -> dict:
    """The node images of NKP in a Prism Central, the best one first: {"rows": [...], "why": what could not be read, "pick": the one proposed}.

    A row: {"name", "nkp": from its category, "k8s", "system", "made", "by": category, name or "", "here": on the cluster asked, "fits"}.
    """
    try:
        with reader(s, pc) as get:
            cats = {str(x.get("extId")): str(x.get("value") or "") for x in _all(get, f"/api/prism/v4.0/config/categories?$filter=key eq '{CATEGORY}'", "read its categories")}
            ext = ""
            if cluster:
                cl = _all(get, "/api/clustermgmt/v4.0/config/clusters", "read its clusters")
                ext = next((str(x.get("extId")) for x in cl if str(x.get("name")) == cluster), "")
            imgs = _all(get, IMAGES, "read its images")
    except (Refused, httpx.HTTPError) as e:
        return {"rows": [], "why": str(e) if isinstance(e, Refused) else web.why(e), "pick": ""}
    rows = []
    for x in imgs:
        name = str(x.get("name") or "")
        if x.get("type") == "ISO_IMAGE" or not name:
            continue
        said, nkp = image_of(name), next((cats[c] for c in x.get("categoryExtIds") or [] if c in cats), "")
        if not said and not nkp:
            continue
        where = [str(c) for c in x.get("clusterLocationExtIds") or []]
        row = {"name": name, "nkp": nkp, "k8s": (said or {}).get("k8s", ""), "system": (said or {}).get("system", ""), "made": (said or {}).get("made", ""), "by": "category" if nkp else "name",
               "here": not ext or not where or ext in where}
        row["fits"] = (nkp == version) if nkp and version else bool(k8s and row["k8s"] == k8s) if not nkp else False
        rows.append(row)
    rows.sort(key=lambda r: (not (r["fits"] and r["here"] and r["by"] == "category"), not (r["fits"] and r["here"]), not r["fits"], -int(r["made"] or 0), r["name"]))
    pick = next((r["name"] for r in rows if r["fits"] and r["here"]), "")
    return {"rows": rows, "why": "", "pick": pick}


def library(s, version: str) -> list[dict]:
    """The node images of this version that the Software library has, for a Prism Central that has none: they are sent from there first."""
    out = []
    for x in nkpcli._files(s):
        said = image_of(x.name)
        if said and (not version or x.version in ("", version)):
            out.append({"id": x.id, "name": x.name, **said})
    return sorted(out, key=lambda r: r["name"])


# ---------- the usual choices, and what is proposed


def usual(s) -> dict:
    """{"clusters": {cluster name: {"subnet", "from", "to", "ctr", "project"}}, "lb": addresses for the load balancer, "subnet": may change it, "type": may type addresses}."""
    row = s.get(Setting, KEY)
    v = dict(row.value) if row is not None else {}
    return {"clusters": dict(v.get("clusters") or {}), "lb": int(v.get("lb") or LB), "subnet": v.get("subnet", True) is not False, "type": v.get("type", True) is not False}


def save_usual(c: Ctx, f: dict) -> None:
    """Administration, Kubernetes, Usual choices for new clusters."""
    clusters = {}
    for name, x in (f.get("clusters") or {}).items():
        x = {k: str((x or {}).get(k) or "").strip()[:200] for k in ("subnet", "from", "to", "ctr", "project")}
        if not any(x.values()):
            continue
        if x["from"] or x["to"]:
            if not (valid_ip(x["from"]) and valid_ip(x["to"])) or net.num(x["from"]) > net.num(x["to"]) or net.num(x["to"]) - net.num(x["from"]) > 1023:
                raise Stop(400, f"{name}: the fixed addresses kept for NKP go from a first address to a last one, 1024 at most.")
            home = subnet_named(c.s, x["subnet"]) if x["subnet"] else None
            if home is not None:
                if not home.lo < net.num(x["from"]) <= net.num(x["to"]) < home.hi:
                    raise Stop(400, f"{name}: the fixed addresses are not in {home.name}.")
                inside = next((a for a in (x["from"], x["to"]) if net.status(home, a, {}) in ("ipam", "dhcp")), "")
                if inside:
                    raise Stop(400, f"{name}: {inside} is in a range that Prism Central or a DHCP gives. The fixed addresses stay outside the pool.")
        clusters[str(name)[:200]] = x
    try:
        lb = int(LB if f.get("lb") is None else f["lb"])
    except (TypeError, ValueError):
        lb = 0
    if not 1 <= lb <= 64:
        raise Stop(400, "The form proposes 1 to 64 addresses for the load balancer.")
    v = {"clusters": clusters, "lb": lb, "subnet": f.get("subnet") is not False, "type": f.get("type") is not False}
    row = c.s.get(Setting, KEY)
    if row is None:
        c.s.add(Setting(key=KEY, value=v))
    else:
        row.value = v
    c.audit("Usual choices for new clusters changed", "Kubernetes", f"{len(clusters)} cluster{'s' if len(clusters) != 1 else ''} of Nutanix, {lb} addresses for the load balancer")


def subnet_named(s, name: str) -> Subnet | None:
    """The subnet of Network that a cluster of Nutanix calls by this name."""
    return next((x for x in s.scalars(select(Subnet)) if name and (x.name == name or any(a.get("name") == name for a in x.aliases or []))), None)


def pools(x: Subnet) -> list[tuple[int, int]]:
    """The ranges of a subnet where addresses come by themselves."""
    return [(net.num(r["from"]), net.num(r["to"])) for r in x.ranges or [] if r.get("type") in ("ipam", "dhcp")]


def valid_ip(a: str) -> bool:
    """Whether this is an IPv4 address."""
    try:
        ipaddress.IPv4Address(a)
    except ValueError:
        return False
    return True


def proposed(s, taken: dict[str, str], subnets: list[str], cluster: str, wish: str = "", n: int = 0) -> dict:
    """A subnet for the nodes, and the fixed addresses beside its pool.

    {"subnet", "why": why this one, "free": addresses its pool can still give, "of": the size of the pool, "api", "lbFrom", "lbTo", "kept": from the
    range kept for NKP, "none": why nothing is proposed}.
    """
    u = usual(s)
    mine = u["clusters"].get(cluster) or {}
    n = n or u["lb"]
    known = {name: subnet_named(s, name) for name in subnets}
    good = [name for name, x in known.items() if x is not None and pools(x)]
    name, why = "", ""
    if wish:
        name, why = wish, ""
    elif mine.get("subnet") in subnets:
        name, why = mine["subnet"], f"Proposed for {cluster} by your admins"
    elif good:
        name = min(good, key=lambda g: (not re.search(r"k8s|kube|nkp", g, re.I), g))
        why = "It has a pool of addresses"
    out = {"subnet": name, "why": why, "free": 0, "of": 0, "api": "", "lbFrom": "", "lbTo": "", "kept": False, "none": "", "ctr": mine.get("ctr", ""), "project": mine.get("project", "")}
    x = known.get(name) or (subnet_named(s, name) if name else None)
    if x is None:
        nothing = "No subnet of this cluster has a pool of addresses or a DHCP in Network: the nodes could not get theirs."
        out["none"] = nothing if not name else f"{name} is not in Network: IT Factory cannot propose addresses there."
        return out
    ps = pools(x)
    if not ps:
        out["none"] = f"{x.name} has no pool of addresses and no DHCP: the nodes could not get theirs. Create the pool in IT operations, or choose another subnet."
        return out
    busy = set(taken)  # Network and the VMs; a change that waits or runs keeps its addresses in Network
    out["of"] = sum(b - a + 1 for a, b in ps)
    out["free"] = sum(1 for a, b in ps for i in range(a, b + 1) if str(ipaddress.IPv4Address(i)) not in busy)
    kept = bool(mine.get("from") and mine.get("subnet") == name)
    lo, hi = (net.num(mine["from"]), net.num(mine["to"])) if kept else (x.lo + 1, x.hi - 1)
    if not kept and not x.gw:  # Network does not know the gateway: it is most often the first or the last address, never proposed
        lo, hi = lo + 1, hi - 1
    ok = [i for i in range(lo, hi + 1) if (a := str(ipaddress.IPv4Address(i))) not in busy and a != x.gw and not any(p <= i <= q for p, q in ps) and net.status(x, a, {}) not in ("gateway", "system")]
    run = next((ok[i] for i in range(len(ok) - n) if ok[i + n] - ok[i] == n), None)
    if run is None:
        full = f"The addresses kept for NKP in {x.name} have no {n + 1} free in a row any more." if kept else f"{x.name} has no {n + 1} free addresses in a row outside its pool."
        out["none"] = full + " Type them, or ask your admins."
        return out
    out |= {"api": str(ipaddress.IPv4Address(run)), "lbFrom": str(ipaddress.IPv4Address(run + 1)), "lbTo": str(ipaddress.IPv4Address(run + n)), "kept": kept}
    return out


# ---------- does something answer there?


def _answers(ip: str) -> str:
    try:
        if scanner.ping(ip, 0.6):
            return "a ping"
    except scanner.NoPing:
        pass
    for port in PORTS:
        try:
            socket.create_connection((ip, port), timeout=0.5).close()
            return f"the port {port}"
        except OSError:
            continue
    return ""


def quiet(ips: list[str]) -> dict[str, str]:
    """{address: what answers there} for the addresses that are not as free as Network says. An empty dict: nothing answers."""
    with ThreadPoolExecutor(16) as pool:
        return {ip: how for ip, how in zip(ips, pool.map(_answers, ips), strict=True) if how}


def versions(s, boss_nkp: str = "") -> list[dict]:
    """The versions the form shows, the ones that are ready first: [{"v", "ok", "why"}]."""
    out = []
    for v in sorted(set(nkpcli.programs(s)) | ({boss_nkp} if boss_nkp else set()), key=nkpcli.numbers, reverse=True):
        if not nkpcli.ready(v):
            ok, why = False, "IT Factory makes clusters from 2.19"
        elif boss_nkp and v != boss_nkp:
            ok, why = False, f"Its management cluster runs {boss_nkp}: upgrade it first" if nkpcli.numbers(v) > nkpcli.numbers(boss_nkp) else f"Its management cluster runs {boss_nkp}"
        else:
            ok, why = True, "Its program is in the library"
        out.append({"v": v, "ok": ok, "why": why})
    return out
