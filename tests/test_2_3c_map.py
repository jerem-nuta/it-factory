"""2.3c: the map of the whole company, and the cut made by the server for each person (Jerem, 16 December 19:35).

A small lab: a Prism Central in "Paris · DC1", the cluster anna with a node in a rack, two switches, a firewall, a shop
application of the team Network, a restricted component, and four VMs: carol's, the Network team's (by its Prism project),
bob's and dave's. Flow logs totals are written straight into flow_hour, as the receiver writes them.
"""

import datetime as dt
import json

import pytest
from conftest import DIR, audit, sql
from itfactory import db, prism
from itfactory.core import put_setting
from itfactory.tables import Dependency, Element, Team

GB = 1 << 30
SECRET_WORDS = ("db-01", "other-01", "10.120.0.150", "10.120.0.99", "secret-db", "10.9.9.9", "dave", "bob@")


def lab():
    """The components, VMs and flows of the lab; gives their ids."""
    with db.session() as s:
        team = Team(name="Network", groups=[f"{DIR}|Network"])
        s.add(team)
        s.flush()
        pc = Element(name="pc-1", kind="Prism Central", meta={"region": "Paris · DC1"}, ips=["10.0.0.10"])
        s.add(pc)
        s.flush()
        anna = Element(name="anna", kind="AHV cluster", meta={"pc": pc.id, "cap": {"vms": 4, "sto": 100 * GB, "stoUsed": 90 * GB, "nodes": 1},
                                                               "sto": {"containers": [{"name": "ctr-gold", "max": 50 * GB, "used": 40 * GB, "rf": 2},
                                                                                      {"name": "ctr-silver", "max": 50 * GB, "used": 5 * GB, "rf": 2}]},
                                                               "prot": {"ppsAt": "x", "pps": [{"name": "pp-web", "cats": ["AppType: Web"], "rpo": 3600, "to": ["vort"]}]}})
        vort = Element(name="vort", kind="AHV cluster", meta={})
        tor = Element(name="tor-a", kind="Switch", ips=["10.0.0.2"])
        core = Element(name="core-1", kind="Switch")
        fw = Element(name="fw-edge", kind="Firewall", ips=["10.0.0.1"])
        shop = Element(name="shop", kind="Application", team=team.id, ips=["10.120.0.21"])
        secret = Element(name="secret-db", kind="Database service", restricted=True, ips=["10.9.9.9"])
        dns = Element(name="dns-1", kind="DNS service", everything="stop", ips=["10.0.0.53"])
        s.add_all([anna, vort, tor, core, fw, shop, secret, dns])
        s.flush()
        node = Element(name="anna-1", kind="Node", part=anna.id, net=[{"name": "vs0", "mode": "active-backup", "stop": True, "nics": [{"nic": "eth0", "sw": tor.id, "port": "Ethernet1/7"}]}])
        s.add(node)
        s.flush()
        s.add_all([Dependency(element_id=anna.id, needs_id=tor.id, kind="stop"), Dependency(element_id=shop.id, needs_id=dns.id, kind="stop"),
                   Dependency(element_id=shop.id, needs_id=secret.id, kind="stop"), Dependency(element_id=anna.id, needs_id=pc.id, kind="limit")])
        put_setting(s, prism.vms_key(anna), {"at": "x", "vms": [
            {"n": "web-01", "id": "v1", "p": "ON", "cpu": 4, "mem": 8 * GB, "ips": ["10.120.0.11"], "o": "carol", "pj": "", "cats": ["AppType: Web", "Environment: Production"],
             "nics": [{"name": "vm-120", "vlan": "120", "cidr": "10.120.0.0/24", "type": "VLAN", "ips": ["10.120.0.11"]}], "d": [["scsi.0", 40 * GB, "ctr-gold", ""]], "host": "anna-1"},
            {"n": "app-01", "id": "v2", "p": "ON", "cpu": 2, "mem": 4 * GB, "ips": ["10.120.0.12"], "o": "erin", "pj": "Network", "cats": ["AppType: Shop"],
             "nics": [{"name": "vm-120", "vlan": "120", "cidr": "10.120.0.0/24", "type": "VLAN", "ips": ["10.120.0.12"]}], "d": [["scsi.0", 20 * GB, "ctr-silver", ""]]},
            {"n": "db-01", "id": "v3", "p": "ON", "cpu": 8, "mem": 32 * GB, "ips": ["10.120.0.150"], "o": "LAB\\bob", "pj": "Payments", "cats": ["AppType: Database"],
             "nics": [{"name": "vm-130", "vlan": "130", "cidr": "10.130.0.0/24", "type": "VLAN", "ips": ["10.120.0.150"]}], "d": [["scsi.0", 100 * GB, "ctr-gold", ""]]},
            {"n": "other-01", "id": "v4", "p": "OFF", "cpu": 1, "mem": GB, "ips": ["10.120.0.99"], "o": "dave", "pj": "", "cats": [], "d": []}]})
        put_setting(s, prism.pc_key("sec", pc), {"at": "x", "secpols": [{"id": "sp1", "name": "web-app", "type": "APPLICATION", "state": "ENFORCE", "secured": ["AppType: Web"],
                                                                         "rules": [{"t": "APPLICATION", "src": ["AppType: Shop"], "dst": [], "in": True, "ports": ["TCP 443"]},
                                                                                   {"t": "APPLICATION", "src": [], "dst": ["AppType: Database"], "in": False, "ports": ["TCP 5432"]}]}]})
        recent = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=20)).isoformat()
        put_setting(s, prism.pc_key("rp", pc), {"at": dt.datetime.now(dt.timezone.utc).isoformat(), "rps": {"v1": {"at": recent, "kind": "CRASH_CONSISTENT", "where": [], "n": 3}}})
        put_setting(s, prism.pc_key("plans", pc), {"at": "x", "plans": [{"id": "rp-1", "name": "rp-shop", "stages": [{"cats": ["AppType: Web"], "vms": [], "delay": 0}],
                                                                         "zones": [], "maps": [], "primary": 0}]})
        s.commit()
        ids = {x.name: x.id for x in (pc, anna, vort, tor, core, fw, shop, secret, dns, node)} | {"team": team.id}
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    for src, dst, port, action, n in [("10.120.0.12", "10.120.0.11", 443, "ALLOW", 50), ("10.120.0.11", "10.120.0.150", 5432, "ALLOW", 20),
                                      ("10.120.0.99", "10.120.0.11", 22, "DROP", 7), ("10.120.0.11", "10.0.0.53", 53, "ALLOW", 90),
                                      ("10.120.0.150", "10.9.9.9", 1521, "ALLOW", 5), ("192.0.2.4", "10.120.0.11", 443, "ALLOW", 3)]:
        sql("INSERT INTO flow_hour (at, src, dst, port, proto, action, policy, n) VALUES (:at, :src, :dst, :port, 'TCP', :a, 'web-app', :n)",
            at=now, src=src, dst=dst, port=port, a=action, n=n)
    return ids


def places_body(ids, extra_links=()):
    return {"places": [
        {"id": "new:1", "kind": "region", "name": "EMEA", "meta": {"countries": ["France", "Germany"], "owners": "Retail"}},
        {"id": "new:2", "kind": "site", "name": "DC1", "parent": "new:1", "meta": {"type": "dc", "city": "Paris", "metro": "Paris metro"}},
        {"id": "new:3", "kind": "site", "name": "DC2", "parent": "new:1", "meta": {"type": "dc", "city": "Paris", "metro": "Paris metro"}},
        {"id": "new:4", "kind": "room", "name": "Room 1", "parent": "new:2"},
        {"id": "new:5", "kind": "row", "name": "Row B", "parent": "new:4"},
        {"id": "new:6", "kind": "rack", "name": "B12", "parent": "new:5", "meta": {"u": 42}},
        {"id": "new:7", "kind": "region", "name": "Americas"},
        {"id": "new:8", "kind": "site", "name": "NYC", "parent": "new:7", "meta": {"type": "cloud", "provider": "AWS us-east-1"}},
    ], "links": [
        {"a": "new:2", "b": "new:3", "kind": "fiber", "provider": "Metro fiber", "bw": 100000, "lat": 0.4, "pair": "dc1-dc2"},
        {"a": "new:2", "b": "new:3", "kind": "fiber", "provider": "Metro fiber B", "bw": 100000, "lat": 0.5, "pair": "dc1-dc2"},
        {"a": "new:2", "b": "new:8", "kind": "vpn", "provider": "Internet", "bw": 1000, "lat": 80},
        *extra_links,
    ]}


def place_ids(admin):
    st = admin.state()
    return {p["name"]: p["id"] for p in st["places"]["places"]}


@pytest.fixture
def placed(admin):
    ids = lab()
    r = admin.put("/api/places", json=places_body(ids))
    assert r.status_code == 200, r.text
    p = place_ids(admin)
    rows = [{"id": ids["tor-a"], "place": p["B12"], "u": 40, "uh": 1}, {"id": ids["anna-1"], "place": p["B12"], "u": 20, "uh": 2},
            {"id": ids["anna"], "place": p["DC1"]}, {"id": ids["vort"], "place": p["DC2"]}, {"id": ids["fw-edge"], "place": p["DC1"]},
            {"id": ids["core-1"], "place": p["DC1"]}, {"id": ids["shop"], "place": p["DC1"], "team": ids["team"]}, {"id": ids["dns-1"], "place": p["DC1"]},
            {"id": ids["secret-db"], "place": p["DC1"]}]
    r = admin.put("/api/places/where", json={"rows": rows})
    assert r.status_code == 200, r.text
    return ids, p


def test_before_any_place_the_sites_come_from_the_prism_central_regions(admin, carol):
    lab()
    w = admin.get("/api/map/world").json()
    assert w["virtual"] is True
    assert [r["name"] for r in w["regions"]] == ["Paris", "Alien world"]  # 2.5c: what has no place (test_2_5c_alien.py)
    site = w["regions"][0]["sites"][0]
    assert site["name"] == "Paris · DC1" and site["clusters"] == 1 and site["vms"] == 4
    assert w["regions"][1]["some"][0]["name"] == "vort"  # no Prism Central: not placed
    # carol sees her VM's site, and counts only her own VM
    w = carol.get("/api/map/world").json()
    assert [s["vms"] for s in w["regions"][0]["sites"]] == [2]  # web-01 (hers) and app-01 (her team's project)
    r = admin.post("/api/places/from-prism")
    assert r.status_code == 200 and r.json()["made"] == 2
    assert admin.get("/api/map/world").json()["virtual"] is False
    assert any(" Places made from Prism Central regions region Paris, site Paris · DC1 " in a for a in audit())


def test_a_user_with_nothing_sees_an_empty_map(user, admin):
    lab()
    sql("DELETE FROM setting WHERE key LIKE 'vms:%'")  # bob owned db-01 as LAB\\bob: no VM left
    w = user.get("/api/map/world").json()
    assert w["regions"] == [] and "Nothing of yours" in w["empty"]


def test_places_and_lines_are_checked_then_saved(admin, user):
    ids = lab()
    bad = places_body(ids)
    bad["places"][1]["parent"] = ""  # a site at the top
    r = admin.put("/api/places", json=bad)
    assert r.status_code == 400 and "a site goes in a region" in r.json()["error"]
    bad = places_body(ids)
    bad["places"].append({"id": "new:9", "kind": "site", "name": "dc1", "parent": "new:1"})
    assert "Two places named dc1" in admin.put("/api/places", json=bad).json()["error"]
    bad = places_body(ids, [{"a": "new:2", "b": "new:2", "kind": "fiber"}])
    assert "must go to another place" in admin.put("/api/places", json=bad).json()["error"]
    bad = places_body(ids, [{"a": "new:2", "b": "new:6", "kind": "fiber"}])
    assert "between two regions or two sites" in admin.put("/api/places", json=bad).json()["error"]
    bad = places_body(ids, [{"a": "new:2", "b": "new:3", "kind": "pigeon"}])
    assert "A line is one of" in admin.put("/api/places", json=bad).json()["error"]
    assert user.put("/api/places", json=places_body(ids)).status_code == 403
    r = admin.put("/api/places", json=places_body(ids))
    assert r.status_code == 200
    st = r.json()["state"]
    assert len(st["places"]["places"]) == 8 and len(st["places"]["links"]) == 3
    assert "places" not in user.state()
    assert any(" Places changed 8 place(s), 3 line(s) 8 added, 0 changed, 0 removed" in a for a in audit())


def test_units_in_a_rack_never_overlap(placed, admin):
    ids, p = placed
    r = admin.put("/api/places/where", json={"rows": [{"id": ids["fw-edge"], "place": p["B12"], "u": 21, "uh": 1}]})
    assert r.status_code == 400 and "Unit 21 of B12 holds" in r.json()["error"]
    r = admin.put("/api/places/where", json={"rows": [{"id": ids["fw-edge"], "place": p["DC1"], "u": 3}]})
    assert "units are given in a rack only" in r.json()["error"]
    r = admin.put("/api/places/where", json={"rows": [{"id": ids["fw-edge"], "place": p["B12"], "u": 42, "uh": 2}]})
    assert "not inside B12" in r.json()["error"]
    r = admin.put("/api/places/where", json={"rows": [{"id": ids["fw-edge"], "place": p["B12"], "u": 41, "uh": 1}]})
    assert r.status_code == 200 and r.json()["moved"] == 1
    st = admin.state()
    fw = next(e for e in st["elements"] if e["name"] == "fw-edge")
    assert (fw["place"], fw["u"], fw["uh"]) == (p["B12"], 41, 1)


def test_removing_a_place_with_components_needs_a_confirmation(placed, admin):
    ids, p = placed
    st = admin.state()["places"]
    body = {"places": [x for x in st["places"] if x["name"] not in ("Room 1", "Row B", "B12")],
            "links": [{"id": x["id"], "a": x["a"], "b": x["b"], "kind": x["kind"], "provider": x["provider"], "bw": x["bw"], "lat": x["lat"], "pair": x["pair"]} for x in st["links"]]}
    r = admin.put("/api/places", json=body)
    assert r.status_code == 409 and "anna-1" in r.json()["error"] and "tor-a" in r.json()["error"]
    r = admin.put("/api/places", json=body | {"confirm": True})
    assert r.status_code == 200
    tor = next(e for e in r.json()["state"]["elements"] if e["name"] == "tor-a")
    assert tor["place"] == "" and tor["u"] is None
    assert "taken out of their place: " in [x for x in audit() if " Places changed " in x][-1]


def test_the_world_and_a_region_for_an_admin(placed, admin):
    ids, p = placed
    w = admin.get("/api/map/world").json()
    assert [r["name"] for r in w["regions"]] == ["EMEA", "Americas", "Alien world"]  # 2.5c: pc-1, whose region "Paris" is no place here
    emea = w["regions"][0]
    assert emea["countries"] == ["France", "Germany"] and emea["owners"] == "Retail"
    dc1 = next(s for s in emea["sites"] if s["name"] == "DC1")
    assert dc1["racks"] == 1 and dc1["clusters"] == 1 and dc1["stoUsed"] == 90 * GB and dc1["health"] == "warn"  # storage 90% full
    assert len(w["lines"]) == 1 and w["lines"][0]["redundant"] is False and w["lines"][0]["lines"][0]["label"] == "Internet VPN"
    r = admin.get("/api/map/region", params={"id": p["EMEA"]}).json()
    assert [m["name"] for m in r["metros"]] == ["Paris metro"]
    line = r["lines"][0]
    assert line["redundant"] is True and line["bw"] == 200000 and {x["provider"] for x in line["lines"]} == {"Metro fiber", "Metro fiber B"}
    assert r["out"][0]["to"] == "Americas"
    copy = r["copies"][0]
    assert (copy["a"], copy["b"]) == (p["DC1"], p["DC2"]) and copy["policies"][0]["name"] == "pp-web" and copy["met"] == 1 and copy["state"] == "met"
    anna = next(c for c in r["sites"][0]["clusters"] if c["name"] == "anna")
    assert anna["sto"] == 90 and anna["health"] == "warn" and "storage 90% full" in anna["notes"]


def test_a_site_logical_and_physical_and_a_rack(placed, admin, carol):
    ids, p = placed
    s = admin.get("/api/map/site", params={"id": p["DC1"]}).json()
    tiers = {t["id"]: [b["name"] for b in t["boxes"]] for t in s["tiers"]}
    assert tiers["edge"] == ["fw-edge"] and tiers["core"] == ["core-1"] and tiers["leaf"] == ["tor-a"] and "anna" in tiers["compute"]
    assert "anna-1" not in sum(tiers.values(), [])  # a node folds into its cluster
    anna = next(b for t in s["tiers"] for b in t["boxes"] if b["name"] == "anna")
    assert anna["parts"] == 1 and [c["name"] for c in anna["containers"]] == ["ctr-gold", "ctr-silver"] and anna["containers"][0]["pct"] == 80
    assert {"a": f"c:{ids['anna']}", "b": f"c:{ids['tor-a']}", "k": "stop"} in s["links"]
    ph = admin.get("/api/map/site", params={"id": p["DC1"], "view": "physical"}).json()
    rack = ph["rooms"][0]["rows"][0]["racks"][0]
    assert (ph["rooms"][0]["name"], rack["name"], rack["used"], rack["devices"]) == ("Room 1", "B12", 3, 2)
    assert "fw-edge" in ph["notInRack"]
    rk = admin.get("/api/map/rack", params={"id": p["B12"]}).json()
    assert [(u["name"], u["u"], u["h"]) for u in rk["units"]] == [("tor-a", 40, 1), ("anna-1", 20, 2)] and rk["free"] == 39
    # carol: no rack, no physical view
    assert carol.get("/api/map/rack", params={"id": p["B12"]}).status_code == 403
    assert "refused" in carol.get("/api/map/site", params={"id": p["DC1"], "view": "physical"}).json()


def test_focus_on_a_vm_for_its_owner_cuts_the_other_teams(placed, carol, admin):
    ids, p = placed
    f = carol.get("/api/map/focus", params={"ref": f"v:{ids['anna']}:v1"}).json()
    c = f["center"]
    assert c["name"] == "web-01" and c["health"] == "ok"
    d = c["details"]
    assert d["cpu"] == 4 and d["disks"][0]["container"] == "ctr-gold"
    assert d["security"][0]["name"] == "web-app" and {"dir": "in", "other": "AppType: Shop", "ports": "TCP 443"} in d["security"][0]["rules"]
    assert d["protection"][0]["name"] == "pp-web" and d["rpoMet"] is True and d["last"]["n"] == 3
    assert d["dr"] == [{"name": "rp-shop", "stage": 1, "stages": 1, "by": "AppType: Web", "maps": 0}]
    web = next(x for x in d["cats"] if x["cat"] == "AppType: Web")
    assert web["uses"] == ["security policy web-app", "protection policy pp-web", "recovery plan rp-shop"]
    assert "host" not in d
    ins = {(x.get("name"), x["kind"]): x for x in f["in"]}
    assert ins[("app-01", "VM")]["ports"] == ["TCP 443"]  # her team's VM: in full
    lock = next(x for x in f["in"] if x.get("locked") and x["kind"] == "VM")
    assert lock["team"] == "another team" and lock["blocked"] == 7 and "name" not in lock
    out = f["out"]
    db_ = next(x for x in out if x.get("locked") and x["kind"] == "VM")
    assert db_["team"] == "Payments" and db_["ports"] == ["TCP 5432"]
    dns = next(x for x in out if x.get("locked") and x["kind"] == "DNS service")
    assert dns["team"] == "shared service"
    assert any(x.get("name") == "192.0.2.4" for x in f["in"])  # an address IT Factory does not know
    text = json.dumps(f)
    for w in SECRET_WORDS:
        assert w not in text, w
    # the admin sees the same in full, and the host
    f = admin.get("/api/map/focus", params={"ref": f"v:{ids['anna']}:v1"}).json()
    assert f["center"]["details"]["host"] == "anna-1"
    assert any(x.get("name") == "db-01" for x in f["out"]) and any(x.get("name") == "other-01" for x in f["in"])
    # another team's VM cannot be opened by carol
    assert carol.get("/api/map/focus", params={"ref": f"v:{ids['anna']}:v3"}).status_code == 404


def test_focus_on_a_component_and_its_ports(placed, admin, carol):
    ids, p = placed
    f = admin.get("/api/map/focus", params={"ref": f"c:{ids['tor-a']}", "depth": 2}).json()
    assert [x["name"] for x in f["in"] if not x.get("flow")] == ["anna"]
    assert {"nic": "Ethernet1/7", "group": "", "mode": "", "to": "anna-1", "toRef": f"c:{ids['anna-1']}", "port": "eth0"} in f["below"]
    assert [a["name"] for a in f["above"]] == ["EMEA", "DC1", "Room 1", "Row B", "B12", "U40"]
    assert f["in"][0]["more"]  # depth 2: what anna needs too
    # carol's team owns shop: she opens it, sees its needs, the restricted one left out, the shared DNS locked
    f = carol.get("/api/map/focus", params={"ref": f"c:{ids['shop']}"}).json()
    assert f["center"]["name"] == "shop" and f["below"] == []
    assert [x.get("team") for x in f["out"] if not x.get("flow")] == ["shared service"]
    assert "secret-db" not in json.dumps(f)
    assert carol.get("/api/map/focus", params={"ref": f"c:{ids['tor-a']}"}).status_code == 404


def test_what_a_user_receives_never_names_another_team(placed, carol):
    ids, p = placed
    answers = [carol.get("/api/map/world"), carol.get("/api/map/region", params={"id": p["EMEA"]}),
               carol.get("/api/map/site", params={"id": p["DC1"]}), carol.get("/api/map/talk", params={"id": p["EMEA"]}),
               carol.get("/api/map/talk", params={"id": p["EMEA"], "by": "env"}), carol.get("/api/map/find", params={"q": "0"}),
               carol.get("/api/map/find", params={"q": "db"}), carol.get("/api/map/group", params={"key": "AppType", "value": "Database"})]
    for r in answers:
        assert r.status_code == 200, r.text
        text = r.text
        for w in SECRET_WORDS + ("tor-a", "core-1", "fw-edge", "B12", "Metro fiber", "pc-1"):
            assert w not in text, (r.url, w)
    w = answers[0].json()
    assert [r["name"] for r in w["regions"]] == ["EMEA"] and [s["name"] for s in w["regions"][0]["sites"]] == ["DC1"]  # no DC2, no Americas
    s = answers[2].json()
    assert [b["name"] for t in s["tiers"] for b in t["boxes"]] == ["anna", "shop"]
    assert carol.get("/api/map/region", params={"id": p["Americas"]}).status_code == 404


def test_go_to_finds_by_name_address_vlan_and_apptype(placed, admin, carol):
    ids, p = placed
    hit = lambda who, q: [(h["name"], h["kind"]) for h in who.get("/api/map/find", params={"q": q}).json()["hits"]]  # noqa: E731
    assert ("B12", "Rack") in hit(admin, "b12") and ("tor-a", "Switch") in hit(admin, "tor")
    assert hit(admin, "10.120.0.15") == [("db-01", "VM")]
    assert {("web-01", "VM"), ("app-01", "VM")} <= set(hit(carol, "vlan 120")) and ("db-01", "VM") not in hit(admin, "vlan 120")
    assert ("Web", "AppType") in hit(carol, "web") and ("Database", "AppType") not in hit(carol, "data")
    assert hit(carol, "b12") == [] and hit(carol, "tor") == []
    g = carol.get("/api/map/group", params={"key": "AppType", "value": "Web"}).json()
    assert [b["name"] for b in g["boxes"]] == ["web-01"]
    assert carol.get("/api/map/group", params={"key": "Rack", "value": "x"}).status_code == 400


def test_who_can_talk_counts_allowed_and_blocked(placed, admin, carol):
    ids, p = placed
    t = admin.get("/api/map/talk", params={"id": p["EMEA"]}).json()
    cell = next(x for x in t["cells"] if x["a"] == p["DC1"] and x["b"] == p["DC1"])
    assert cell["allowed"] == 50 + 20 + 90 + 5 and cell["blocked"] == 7 and cell["ports"][0] == "TCP 53"
    out = next(x for x in t["cells"] if x["a"] == "out")
    assert out["allowed"] == 3
    assert [z["name"] for z in t["zones"]] == ["DC1", "DC2", "Outside the region"]
    t = carol.get("/api/map/talk", params={"id": p["EMEA"]}).json()
    cell = next(x for x in t["cells"] if x["a"] == p["DC1"] and x["b"] == p["DC1"])
    assert cell["allowed"] == 50 + 20 + 90 and cell["blocked"] == 7  # not the 1521 flow of db-01, not hers
    e = admin.get("/api/map/talk", params={"id": p["EMEA"], "by": "env"}).json()
    assert {"Production", "No environment"} <= {z["name"] for z in e["zones"]}


def test_a_hundred_places_and_lines_stay_fast(admin):
    lab()
    body = {"places": [{"id": "new:r", "kind": "region", "name": "EMEA"}] + [{"id": f"new:{i}", "kind": "site", "name": f"DC{i}", "parent": "new:r"} for i in range(100)],
            "links": [{"a": f"new:{i}", "b": f"new:{i + 1}", "kind": "dedicated", "bw": 1000} for i in range(99)]}
    assert admin.put("/api/places", json=body).status_code == 200
    started = dt.datetime.now()
    assert admin.get("/api/map/world").status_code == 200
    rid = next(x["id"] for x in admin.state()["places"]["places"] if x["kind"] == "region")
    assert len(admin.get("/api/map/region", params={"id": rid}).json()["lines"]) == 99
    assert (dt.datetime.now() - started).total_seconds() < 5
