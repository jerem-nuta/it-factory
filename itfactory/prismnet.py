"""2.2: create a VLAN subnet on a cluster, through its Prism Central (Give it and create it in Prism, Ask for a subnet).

Prism Central's v4 networking API, with a vault account that opens without approval and may create subnets:

1. find the cluster by its name: GET /api/clustermgmt/v4.0/config/clusters?$filter=name eq '<name>';
2. look first: a subnet with this VLAN on this cluster already (GET /api/networking/v4.0/config/subnets?$filter=networkId eq <vlan>)?
   Then nothing is created, and the result says which subnet is there;
3. POST /api/networking/v4.0/config/subnets with a new NTNX-Request-Id: subnetType VLAN, networkId, clusterReference, and for
   addresses from the cluster pool the IPAM configuration (range, gateway, pool, DNS servers, domain). For fixed addresses,
   no IPAM: a VLAN network the VMs set themselves. virtualSwitchReference is left out: the default virtual switch (vs0);
4. follow the task (GET /api/prism/v4.0/config/tasks/<id>) until it succeeds or fails, two minutes at most.

A 429 or 503 is retried with the same NTNX-Request-Id, waiting Retry-After or 2, 4, 8 seconds. A 401 or 403 is not retried.
The password is never kept nor shown: the results carry the answers of Prism, masked.
"""

import ipaddress
import time
import uuid

import httpx

from . import web
from .net import Refused

INLINE = False  # tests: in the request instead of a thread
TIMEOUT = 30
TASK_WAIT = 120  # seconds to follow a task
RETRIES = (2, 4, 8)
sleep = time.sleep  # tests replace it


def _http(c: httpx.Client, method: str, url: str, auth, body: dict | None = None, headers: dict | None = None) -> tuple[int, dict, dict]:
    """One call: (status, JSON answer, headers). The tests replace this function with a stand-in Prism Central."""
    r = c.request(method, url, auth=auth, json=body, headers={"Accept": "application/json", **(headers or {})})
    try:
        doc = r.json() if r.content else {}
    except ValueError:
        doc = {}
    return r.status_code, doc if isinstance(doc, dict) else {}, dict(r.headers)


def default_pool(cidr: str, gw: str) -> tuple[str, str]:
    """The pool when the team does not change it: from the tenth address (or the first after the gateway) to the last before broadcast."""
    n = ipaddress.ip_network(cidr)
    first, last = int(n.network_address) + 1, int(n.broadcast_address) - 1
    start = int(n.network_address) + 10 if n.num_addresses >= 32 else first + 1
    if gw:
        g = int(ipaddress.ip_address(gw))
        if start <= g <= last:
            start = g + 1 if g < int(n.network_address) + 10 else start
    start = min(max(start, first), last)
    return str(ipaddress.ip_address(start)), str(ipaddress.ip_address(last))


def body(name: str, cluster_ext: str, vlan: int, cidr: str, gw: str, pool: tuple[str, str] | None, dns: list[str], domain: str, descr: str, ipam: bool = False) -> dict:
    """The v4 subnet to create (networking.v4.config.Subnet). With a pool, or ipam (2.5d: a range with no pool), the cluster manages its addresses."""
    out = {"name": name, "description": descr[:1000], "subnetType": "VLAN", "networkId": vlan, "clusterReference": cluster_ext}
    if pool or ipam:
        n = ipaddress.ip_network(cidr)
        ipv4 = {"ipSubnet": {"ip": {"value": str(n.network_address)}, "prefixLength": n.prefixlen}}
        if pool:
            ipv4["poolList"] = [{"startIp": {"value": pool[0]}, "endIp": {"value": pool[1]}}]
        if gw:
            ipv4["defaultGatewayIp"] = {"value": gw}
        out["ipConfig"] = [{"ipv4": ipv4}]
        opts = {}
        if dns:
            opts["domainNameServers"] = [{"ipv4": {"value": d}} for d in dns]
        if domain:
            opts["domainName"] = domain
            opts["searchDomains"] = [domain]
        if opts:
            out["dhcpOptions"] = opts
    return out


def _call(get, method: str, path: str, doc: dict | None = None) -> tuple[int, dict]:
    """With retries on 429 and 503, the same request id each time."""
    rid = str(uuid.uuid4())
    for wait in (*RETRIES, None):
        st, ans, hdrs = get(method, path, doc, {"NTNX-Request-Id": rid, "Content-Type": "application/json"} if doc is not None else None)
        if st not in (429, 503) or wait is None:
            return st, ans
        try:
            ra = min(60, int((hdrs or {}).get("Retry-After") or (hdrs or {}).get("retry-after") or 0))
        except ValueError:
            ra = 0
        sleep(ra or wait)
    return st, ans


def _error(ans: dict) -> str:
    """The first message Prism gives in an error answer, cut short."""
    msgs = (((ans.get("data") or {}).get("error")) or ans.get("error") or [])
    if isinstance(msgs, list) and msgs and isinstance(msgs[0], dict):
        return str(msgs[0].get("message") or "")[:300]
    return str(ans.get("message") or "")[:300]


def create(url: str, login: str, password: str, cas: str, cluster: str, vlan: int, name: str, cidr: str, gw: str,
           pool: tuple[str, str] | None, dns: list[str], domain: str, descr: str) -> dict:
    """Create the subnet on one cluster. Gives {"state": "created" | "exists" | "failed", "detail", "ext"}."""
    base = url.rstrip("/")
    auth = httpx.BasicAuth(login, password)
    try:
        web.check_target(url)  # inside the try: a name the DNS does not know is a failure of this cluster, said plainly
        with web.client(cas, timeout=TIMEOUT) as c:
            get = lambda m, p, d=None, h=None: _http(c, m, base + p, auth, d, h)  # noqa: E731
            st, ans, _ = get("GET", f"/api/clustermgmt/v4.0/config/clusters?$filter=name eq '{cluster}'")
            if st in (401, 403):
                return {"state": "failed", "detail": "Prism Central refused the account: " + ("the user name or the password" if st == 401 else "it may not read the clusters") + "."}
            if st != 200:
                return {"state": "failed", "detail": f"Prism Central answered {st} when asked for the cluster {cluster}. {_error(ans)}".strip()}
            found = [x for x in ans.get("data") or [] if x.get("name") == cluster]
            if not found:
                return {"state": "failed", "detail": f"{cluster} is not a cluster of this Prism Central."}
            ext = found[0].get("extId", "")
            st, ans, _ = get("GET", f"/api/networking/v4.0/config/subnets?$filter=networkId eq {vlan}&$limit=100")
            if st == 200:
                same = [x for x in ans.get("data") or [] if x.get("clusterReference") == ext and str(x.get("subnetType", "VLAN")).upper() == "VLAN"]
                if same:
                    return {"state": "exists", "detail": f"VLAN {vlan} is already on {cluster}, as {same[0].get('name', 'a subnet')}: nothing was created.", "ext": same[0].get("extId", "")}
            st, ans = _call(get, "POST", "/api/networking/v4.0/config/subnets", body(name, ext, vlan, cidr, gw, pool, dns, domain, descr))
            if st in (401, 403):
                return {"state": "failed", "detail": "Prism Central refused to create it: the account may not create subnets (a role such as Network Infra Admin is needed)."}
            if st not in (200, 201, 202):
                return {"state": "failed", "detail": f"Prism Central answered {st}. {_error(ans)}".strip()}
            task = ((ans.get("data") or {}).get("extId")) or ""
            if not task:
                return {"state": "created", "detail": f"Created on {cluster}."}
            waited = 0.0
            while waited <= TASK_WAIT:
                st, ans, _ = get("GET", f"/api/prism/v4.0/config/tasks/{task}")
                data = ans.get("data") or {}
                status = str(data.get("status") or "").upper()
                if st == 200 and status == "SUCCEEDED":
                    made = [x.get("extId", "") for x in data.get("entitiesAffected") or [] if "subnet" in str(x.get("rel", "")).lower()]
                    return {"state": "created", "detail": f"Created on {cluster}.", "ext": made[0] if made else ""}
                if st == 200 and status in ("FAILED", "CANCELED", "CANCELLED"):
                    errs = data.get("errorMessages") or []
                    why = str(errs[0].get("message", "")) if errs and isinstance(errs[0], dict) else ""
                    return {"state": "failed", "detail": f"The task of Prism Central failed. {why}".strip()}
                sleep(2)
                waited += 2
            return {"state": "failed", "detail": "Prism Central did not finish within two minutes: look at its tasks, then Create in Prism again."}
    except httpx.HTTPError as e:
        return {"state": "failed", "detail": f"{url} cannot be reached. {web.why(e)}"}
    except Refused as e:
        return {"state": "failed", "detail": str(e)}
