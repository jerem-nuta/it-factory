"""A stand-in NSX Manager for the tests and the check servers (2.5e).

Its answers have the shape of the examples of the NSX REST API reference (developer.broadcom.com, NSX 4.2): lists of {"results", "result_count",
"cursor"}, policy paths such as /infra/tier-1s/t1-prod, VLANs as text. It takes GET only, and counts what it is asked. Jerem has no NSX yet (18 December
15:27: "I don't have nsx currently but plan to").
"""

from urllib.parse import parse_qs, unquote, urlsplit

import httpx

LOGIN, PW = "svc-nsx-read", "nsx-read-password"


def seg(name, at="", on="", vlans=None, **more):
    """A segment: at "10.100.50.1/24" on a gateway, or on VLANs."""
    x = {"resource_type": "Segment", "id": name, "display_name": name, "path": f"/infra/segments/{name}", "parent_path": "/infra", "admin_state": "UP"}
    if at:
        x["subnets"] = [{"gateway_address": at}]
    if on:
        x["connectivity_path"] = on
    if vlans:
        x["vlan_ids"] = vlans
    return x | more


def t1(name, t0="t0-edge", says=("TIER1_CONNECTED", "TIER1_IPSEC_LOCAL_ENDPOINT"), **more):
    """A Tier-1 gateway, on a Tier-0 or on none."""
    x = {"resource_type": "Tier1", "id": name.lower().replace(" ", "-"), "display_name": name, "path": f"/infra/tier-1s/{name.lower().replace(' ', '-')}", "route_advertisement_types": list(says)}
    return x | ({"tier0_path": f"/infra/tier-0s/{t0}", "type": "ROUTED"} if t0 else {"type": "ISOLATED"}) | more


class Nsx:
    """One NSX Manager: two Tier-1 gateways routed by a Tier-0, one behind NAT, one alone, and segments on VLANs."""

    def __init__(self, page=1000):
        self.calls, self.page, self.down = [], page, set()
        self.lists = {
            "/policy/api/v1/infra/tier-1s": [t1("t1-prod"), t1("T1 Shop"), t1("t1-dev", says=("TIER1_NAT",)), t1("t1-alone", t0="")],
            "/policy/api/v1/infra/segments": [
                seg("prod-web", "10.100.50.1/24", "/infra/tier-1s/t1-prod"), seg("prod-app", "10.100.51.1/24", "/infra/tier-1s/t1-prod"),
                seg("shop-web", "10.100.60.1/24", "/infra/tier-1s/t1-shop"), seg("dev", "10.0.2.1/24", "/infra/tier-1s/t1-dev"),
                seg("dmz", "10.100.70.1/24", "/infra/tier-0s/t0-edge"), seg("empty"),
                seg("uplink-a", vlans=["250"]), seg("mgmt-vlan", vlans=["140"]), seg("trunk", vlans=["0-4094"])],
            "/policy/api/v1/infra/tier-1s/t1-prod/segments": [
                seg("prod-db", "10.100.52.1/24", path="/infra/tier-1s/t1-prod/segments/prod-db", parent_path="/infra/tier-1s/t1-prod")],  # made under its gateway: in this list only
            "/policy/api/v1/infra/tier-0s": [{"resource_type": "Tier0", "id": "t0-edge", "display_name": "t0-edge", "path": "/infra/tier-0s/t0-edge", "ha_mode": "ACTIVE_STANDBY"}],
            "/policy/api/v1/infra/tier-0s/t0-edge/locale-services": [{"resource_type": "LocaleServices", "id": "default", "display_name": "default"}],
            "/policy/api/v1/infra/tier-0s/t0-edge/locale-services/default/interfaces": [
                {"resource_type": "Tier0Interface", "id": f"up-{i}", "display_name": f"up-{i}", "type": "EXTERNAL", "segment_path": "/infra/segments/uplink-a",
                 "subnets": [{"ip_addresses": [f"10.68.250.{i}"], "prefix_len": 24}]} for i in (11, 12)]
            + [{"resource_type": "Tier0Interface", "id": "svc", "display_name": "svc", "type": "SERVICE", "subnets": [{"ip_addresses": ["10.68.251.1"], "prefix_len": 24}]}],
            "/policy/api/v1/infra/tier-0s/t0-edge/locale-services/default/bgp/neighbors": [
                {"resource_type": "BgpNeighborConfig", "id": f"tor-{x}", "display_name": f"tor-{x}", "neighbor_address": f"10.68.250.{n}", "remote_as_num": "65000"} for x, n in (("a", 2), ("b", 3))],
            "/api/v1/fabric/compute-managers": [{"id": "cm-1", "server": "vcenter01.lab.test", "origin_type": "vCenter"}]}
        self.one = {"/api/v1/node/version": {"node_version": "4.2.1.0.0.24304122", "product_version": "4.2.1.0.0.24304122"},
                    "/policy/api/v1/infra/tier-0s/t0-edge/locale-services/default/bgp": {"resource_type": "BgpRoutingConfig", "enabled": True, "local_as_num": "65100", "ecmp": True}}

    def fetch(self, c, base, path, auth):
        """What itfactory.nsx.fetch does, without a network."""
        at = urlsplit(path)
        where, q = unquote(at.path), parse_qs(at.query)
        self.calls.append(path)
        if auth is None or auth._auth_header != httpx.BasicAuth(LOGIN, PW)._auth_header:
            return 403, {"module_name": "common-services", "error_message": "The credentials were incorrect or the account specified has been locked.", "error_code": 403}
        if where in self.down:
            return 500, {}
        if where in self.one:
            return 200, self.one[where]
        if where not in self.lists:
            return (200, {"results": [], "result_count": 0}) if where.endswith("/segments") else (404, {"httpStatus": "NOT_FOUND", "error_code": 600})
        rows, start, n = self.lists[where], int((q.get("cursor") or ["0"])[0]), min(self.page, int((q.get("page_size") or ["1000"])[0]))
        more = {"cursor": str(start + n)} if start + n < len(rows) else {}
        return 200, {"results": rows[start:start + n], "result_count": len(rows), "sort_by": "display_name", "sort_ascending": True} | more

    def install(self, monkeypatch):
        """Put it in place of the calls of IT Factory."""
        from itfactory import nsx, web
        monkeypatch.setattr(nsx, "fetch", self.fetch)
        monkeypatch.setattr(web, "check_target", lambda url: None)
        return self
