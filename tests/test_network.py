import threading

import pytest
from conftest import DIR, audit
from itfactory import net

SUBNET = {"name": "Servers", "cidr": "10.1.0.0/24", "gw": "10.1.0.1", "vlan": "10", "ranges": [
    {"type": "reserved", "from": "10.1.0.2", "to": "10.1.0.9", "note": "Switches"}, {"type": "dhcp", "from": "10.1.0.200", "to": "10.1.0.250"}]}


def subnet(admin, **more):
    r = admin.post("/api/subnets", json={**SUBNET, **more})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def take(who, i, ip, **more):
    return who.put(f"/api/subnets/{i}/ips", json={"ip": ip, "fqdn": f"h{ip.rpartition('.')[2]}.lab.test", "fn": "Test", **more})


def test_taken_addresses_cannot_be_changed_by_others(admin, user, carol):
    i = subnet(admin)
    assert take(user, i, "10.1.0.50").status_code == 200
    for tricks in ({}, {"was": True}, {"was": True, "owner": "carol@lab.test"}):
        assert take(carol, i, "10.1.0.50", **tricks).status_code == 409
    assert carol.delete(f"/api/subnets/{i}/ips/10.1.0.50").status_code == 403
    assert carol.state()["subnets"][0]["ips"] == [{"ip": "10.1.0.50", "host": "h50", "fqdn": "h50.lab.test", "fn": "Test", "owner": "bob@lab.test"}]
    assert take(user, i, "10.1.0.50", was=True, fn="Changed").status_code == 200 and user.delete(f"/api/subnets/{i}/ips/10.1.0.50").status_code == 200


def test_a_user_cannot_take_an_address_for_someone_else(admin, user):
    i = subnet(admin)
    take(user, i, "10.1.0.50", owner="carol@lab.test")
    assert user.state()["subnets"][0]["ips"][0]["owner"] == "bob@lab.test"
    assert take(admin, i, "10.1.0.51", owner="carol@lab.test").status_code == 200
    assert {x["owner"] for x in user.state()["subnets"][0]["ips"]} == {"bob@lab.test", "carol@lab.test"}


@pytest.mark.parametrize("ip,users,admins", [("10.1.0.0", 409, 409), ("10.1.0.255", 409, 409), ("10.1.0.1", 409, 200), ("10.1.0.5", 409, 200), ("10.1.0.210", 409, 409), ("10.1.0.100", 200, 200),
                                             ("10.2.0.1", 400, 400), ("nonsense", 400, 400)])
def test_what_can_be_taken(admin, user, ip, users, admins):
    i = subnet(admin)
    assert take(user, i, ip).status_code == users
    if users != 200:
        assert take(admin, i, ip).status_code == admins


def test_two_people_at_the_same_instant(admin, user, carol):
    i, results, start = subnet(admin), [], threading.Barrier(2)

    def go(who):
        start.wait()
        results.append(take(who, i, "10.1.0.77").status_code)

    for n in range(5):
        threads = [threading.Thread(target=go, args=(w,)) for w in (user, carol)]
        [t.start() for t in threads], [t.join() for t in threads]
        assert sorted(results[-2:]) == [200, 409]
        admin.delete(f"/api/subnets/{i}/ips/10.1.0.77")


def test_who_sees_what(admin, user, carol):
    everyone, group, person = subnet(admin), subnet(admin, name="G", cidr="10.2.0.0/24", gw="", ranges=[], who="group", groups=[f"{DIR}|Network"]), \
        subnet(admin, name="P", cidr="10.3.0.0/24", gw="", ranges=[], who="user", user="bob@lab.test", right="manage")
    rights = lambda who: {x["id"]: x["my"] for x in who.state()["subnets"]}
    assert rights(user) == {everyone: "take", person: "manage"} and rights(carol) == {everyone: "take", group: "take"} and set(rights(admin).values()) == {"manage"}
    assert take(user, group, "10.2.0.50").status_code == 404 and take(carol, person, "10.3.0.50").status_code == 404


def test_the_manager_of_a_subnet_cannot_change_its_size_or_give_it_away(admin, user, carol):
    i = subnet(admin, cidr="10.3.0.0/24", gw="", ranges=[], who="user", user="bob@lab.test", right="manage")
    body = {**SUBNET, "name": "Mine", "cidr": "10.0.0.0/16", "gw": "", "who": "all", "ranges": [{"type": "dhcp", "from": "10.3.0.10", "to": "10.3.0.20"}]}
    assert user.put(f"/api/subnets/{i}", json=body).status_code == 200
    x = admin.state()["subnets"][0]
    assert x["cidr"] == "10.3.0.0/24" and x["who"] == "user" and x["name"] == "Servers" and x["ranges"][0]["from"] == "10.3.0.10"
    everyone = subnet(admin)
    assert user.put(f"/api/subnets/{everyone}", json=SUBNET).status_code == 403 and user.delete(f"/api/subnets/{i}").status_code == 403 and carol.put(f"/api/subnets/{i}", json=body).status_code == 404


@pytest.mark.parametrize("change", [{"cidr": "10.1.0.5/24"}, {"cidr": "10.0.0.0/8"}, {"cidr": "10.1.0.0/31"}, {"cidr": "x"}, {"gw": "10.9.0.1"}, {"gw": "10.1.0.0"}, {"vlan": "4095"}, {"vlan": "abc"},
                                    {"who": "group"}, {"who": "user", "user": "nobody"}, {"ranges": [{"type": "dhcp", "from": "10.1.0.9", "to": "10.1.0.2"}]},
                                    {"ranges": [{"type": "dhcp", "from": "10.9.0.1", "to": "10.9.0.2"}]}, {"ranges": [{"type": "ipam", "from": "10.1.0.50", "to": "10.1.0.60"}]},
                                    {"ranges": [{"type": "dhcp", "from": "10.1.0.50", "to": "10.1.0.60"}, {"type": "reserved", "from": "10.1.0.60", "to": "10.1.0.70"}]}])
def test_wrong_subnets_are_refused(admin, change):
    assert admin.post("/api/subnets", json={**SUBNET, **change}).status_code == 400


def test_a_subnet_cannot_shrink_under_taken_addresses(admin):
    i = subnet(admin)
    take(admin, i, "10.1.0.150")
    assert admin.put(f"/api/subnets/{i}", json={**SUBNET, "cidr": "10.1.0.0/25", "ranges": []}).status_code == 409


def test_everything_is_recorded(admin, user):
    i = subnet(admin)
    take(user, i, "10.1.0.50"), user.delete(f"/api/subnets/{i}/ips/10.1.0.50")
    text = "\n".join(audit())
    assert "bob@lab.test IP address taken 10.1.0.50" in text and "bob@lab.test IP address released 10.1.0.50" in text


def test_names():
    assert net.is_fqdn("web01.lab.test") and not net.is_fqdn("web01") and not net.is_fqdn("1.2.3.4") and not net.is_name("-a") and not net.is_name("a_b") and not net.is_name("a" * 300)


# ---------- scans

def test_a_scan_finds_what_answers_and_never_frees_anything(admin, user, monkeypatch):
    import time as _t
    from itfactory import scanner

    async def fake_port(ip, port, gate):
        return ip.endswith(".5") and port == 5432
    monkeypatch.setattr(scanner, "_port", fake_port)
    monkeypatch.setattr(scanner, "ping", lambda ip, timeout=1.0: ip.endswith(".9"))

    async def fake_name(ip):
        return "pg01.lab.test" if ip.endswith(".5") else ""
    monkeypatch.setattr(scanner, "_name", fake_name)
    sid = admin.post("/api/subnets", json={"name": "Lab", "cidr": "10.9.0.0/28", "gw": "", "vlan": "", "who": "all", "groups": [], "user": "", "right": "take",
                                          "envs": [], "els": [], "ranges": []}).json()["id"]
    assert user.post(f"/api/subnets/{sid}/scan", json={"ping": True, "families": ["Databases"]}).status_code == 403
    assert admin.post(f"/api/subnets/{sid}/scan", json={"ping": False, "families": []}).status_code == 400
    assert admin.post(f"/api/subnets/{sid}/scan", json={"ping": True, "families": ["Databases"]}).status_code == 200
    for _ in range(50):
        if not admin.get(f"/api/subnets/{sid}/scan").json()["running"]:
            break
        _t.sleep(0.1)
    sc = next(x for x in admin.state()["subnets"] if x["id"] == sid)["scan"]
    assert {r["ip"]: (r["ping"], r["ports"], r["name"]) for r in sc["results"]} == {"10.9.0.5": (False, [5432], "pg01.lab.test"), "10.9.0.9": (True, [], "")}
    assert sc["total"] == 14 and next(x for x in admin.state()["subnets"] if x["id"] == sid)["ips"] == []


def test_names_are_found_even_when_many_pings_are_slow(monkeypatch):
    """On a small server, name lookups once waited behind the pings and ran out of time: every address showed "No DNS name"."""
    import asyncio
    import time as _t
    from concurrent.futures import ThreadPoolExecutor
    from itfactory import scanner

    async def no_port(ip, port, gate):
        return False
    monkeypatch.setattr(scanner, "_port", no_port)
    monkeypatch.setattr(scanner, "PINGS", ThreadPoolExecutor(6))  # as few threads as Python gives a 2-CPU server
    monkeypatch.setattr(scanner, "ping", lambda ip, timeout=1.0: _t.sleep(0.2) or True)
    monkeypatch.setattr(scanner, "NAME_TIMEOUT", 0.5)
    slow = "10.9.1.7"

    def lookup(ip):
        _t.sleep(2 if ip == slow else 0.05)  # one name server that hangs on one address
        return (f"h{ip.split('.')[-1]}.lab.test", [], [ip])
    monkeypatch.setattr(scanner.socket, "gethostbyaddr", lookup)
    hosts = [f"10.9.1.{i}" for i in range(1, 61)]
    t0 = _t.monotonic()
    out, _ = asyncio.run(scanner.scan(hosts, True, [], {"done": 0}))
    names = {r["ip"]: r["name"] for r in out}
    assert len(out) == 60 and names[slow] == ""  # only the one that hangs has no name
    assert all(names[h] == f"h{h.split('.')[-1]}.lab.test" for h in hosts if h != slow)
    assert _t.monotonic() - t0 < 6


def test_big_subnets_are_not_scanned_and_ports_are_editable(admin):
    sid = admin.post("/api/subnets", json={"name": "Big", "cidr": "10.8.0.0/20", "gw": "", "vlan": "", "who": "all", "groups": [], "user": "", "right": "take",
                                          "envs": [], "els": [], "ranges": []}).json()["id"]
    assert admin.post(f"/api/subnets/{sid}/scan", json={"ping": True, "families": []}).status_code == 400
    r = admin.put("/api/scan-families", json={"families": [{"name": "Web apps", "ports": [443, 9443, 70000]}]})
    assert r.status_code == 200 and r.json()["state"]["scanFamilies"] == [{"name": "Web apps", "ports": [443, 9443]}]


# ---------- import subnets from a CSV file

def line(n, name, cidr, gw="", vlan="", envs=(), els=()):
    return {"line": n, "name": name, "cidr": cidr, "gw": gw, "vlan": vlan, "envs": list(envs), "els": list(els)}


def bring(who, lines, expect, **more):
    return who.post("/api/subnets/import", json={"lines": lines, "expect": expect, "exist": "skip", "kind": "AHV cluster", "scan": False, **more})


def test_import_adds_good_lines_and_never_bad_ones(admin):
    subnet(admin)  # Servers, 10.1.0.0/24
    lines = [line(2, "Management", "192.168.10.0/24", "192.168.10.1", "10", ["production"], ["ahv-mgmt", "pve-lab"]),
             line(3, "Kubernetes", "10.20.4.0/22", "10.20.4.1", "24", ["Staging", "Lab"], ["k8s-prod", "AHV-MGMT"]),
             line(4, "", "10.30.0.0/24"), line(5, "No cidr", ""), line(6, "Wide", "10.0.0.0/8"), line(7, "Middle", "10.40.0.5/24"),
             line(8, "Gw", "10.41.0.0/24", "10.42.0.1"), line(9, "Gw edge", "10.41.0.0/24", "10.41.0.255"), line(10, "Vlan", "10.43.0.0/24", vlan="5000"),
             line(11, "Env", "10.44.0.0/24", envs=["Prod"]), line(12, "Laps", "10.1.0.128/25"), line(13, "Twice", "10.20.6.0/24"),
             line(14, "Long", "10.45.0.0/24", els=["x" * 81])]
    assert bring(admin, lines, [2, 3, 4]).status_code == 409  # the page and the server must agree on what is imported
    r = bring(admin, lines, [2, 3])
    assert r.status_code == 200, r.text
    assert r.json()["added"] == 2 and r.json()["updated"] == 0
    st = r.json()["state"]
    els = {e["id"]: (e["name"], e["kind"]) for e in st["elements"]}
    got = {x["cidr"]: (x["name"], x["gw"], x["vlan"], x["envs"], sorted(els[e][0] for e in x["els"]), x["who"], x["right"]) for x in st["subnets"]}
    assert got["192.168.10.0/24"] == ("Management", "192.168.10.1", "10", ["Production"], ["ahv-mgmt", "pve-lab"], "all", "take")
    assert got["10.20.4.0/22"] == ("Kubernetes", "10.20.4.1", "24", ["Staging", "Lab"], ["ahv-mgmt", "k8s-prod"], "all", "take")
    assert len(got) == 3 and sorted(els.values()) == [("ahv-mgmt", "AHV cluster"), ("k8s-prod", "AHV cluster"), ("pve-lab", "AHV cluster")]
    log = audit()
    assert sum("Subnet created Management 192.168.10.0/24, from a CSV import, line 2" in a for a in log) == 1
    assert sum("Subnet created" in a for a in log) == 3 and sum("Component added" in a for a in log) == 3


def test_import_reasons_match_the_page():
    from itfactory.routes.network import ImportLine, check_lines
    lines = [line(4, "", "10.30.0.0/24"), line(5, "No cidr", ""), line(6, "Wide", "10.0.0.0/8"), line(7, "Middle", "10.40.0.5/24"),
             line(8, "Gw", "10.41.0.0/24", "10.42.0.1"), line(10, "Vlan", "10.43.0.0/24", vlan="0"), line(11, "Env", "10.44.0.0/24", envs=["Prod"]),
             line(12, "A", "10.46.0.0/23"), line(13, "B", "10.46.1.0/24")]
    assert [r["err"] for r in check_lines([ImportLine(**x) for x in lines], [])] == [
        "The name is empty.", "The cidr is empty.", "Not a CIDR from /16 to /30.", "This subnet starts at 10.40.0.0/24.", "The gateway is not an address inside the subnet.",
        "The VLAN must be from 1 to 4094.", "Unknown environment Prod. Use Production, Staging or Lab.", "", "Overlaps line 12 of the file."]


def test_import_leaves_or_updates_the_same_subnet(admin, user):
    i = subnet(admin)
    assert take(user, i, "10.1.0.50").status_code == 200
    same = [line(2, "Renamed", "10.1.0.0/24", "10.1.0.254", "20", ["Lab"], ["k8s"]), line(3, "New", "10.2.0.0/24")]
    r = bring(admin, same, [3])
    assert r.status_code == 200 and r.json()["added"] == 1 and r.json()["updated"] == 0
    assert next(x for x in r.json()["state"]["subnets"] if x["id"] == i)["name"] == "Servers"
    r = bring(admin, same, [2], exist="upd")  # line 3 now overlaps the subnet it created
    assert r.status_code == 409
    r = bring(admin, same[:1], [2], exist="upd")
    assert r.status_code == 200 and r.json()["updated"] == 1
    x = next(x for x in r.json()["state"]["subnets"] if x["id"] == i)
    assert (x["name"], x["gw"], x["vlan"], x["envs"], len(x["els"])) == ("Renamed", "10.1.0.254", "20", ["Lab"], 1)
    assert len(x["ranges"]) == 2 and [p["ip"] for p in x["ips"]] == ["10.1.0.50"]
    assert any("Subnet changed Renamed 10.1.0.0/24, from a CSV import, line 2" in a for a in audit())


def test_import_keeps_the_cluster_of_an_ipam_range(admin):
    e = admin.post("/api/elements", json={"name": "ahv-prod", "kind": "AHV cluster"}).json()["id"]
    i = subnet(admin, els=[e], ranges=[{"type": "ipam", "from": "10.1.0.100", "to": "10.1.0.120", "el": e}])
    r = bring(admin, [line(2, "Servers", "10.1.0.0/24", els=["k8s"])], [2], exist="upd")
    assert r.status_code == 200
    x = next(x for x in r.json()["state"]["subnets"] if x["id"] == i)
    assert e in x["els"] and len(x["els"]) == 2


def test_only_admins_import_and_lines_are_limited(admin, user):
    assert bring(user, [line(2, "A", "10.3.0.0/24")], [2]).status_code == 403
    assert bring(admin, [line(n, "A", f"10.{n // 256}.{n % 256}.0/24") for n in range(2, 503)], []).status_code == 400  # too many lines
    assert bring(admin, [line(2, "A", "10.3.0.0/24", "", "", [], ["a"] * 51)], [2]).status_code == 400
    assert bring(admin, [line(2, "", "10.3.0.0/24")], []).status_code == 400  # nothing to import
    assert admin.state()["subnets"] == []


def test_import_scans_new_subnets_up_to_a_22_one_after_another(admin, monkeypatch):
    from itfactory import scanner
    queued = []
    monkeypatch.setattr(scanner, "start_many", lambda subnets, *a: queued.extend(c for _, c in subnets) or len(subnets))
    r = bring(admin, [line(2, "Small", "10.5.0.0/24"), line(3, "Edge", "10.6.0.0/22"), line(4, "Big", "10.7.0.0/21")], [2, 3, 4], scan=True)
    assert r.status_code == 200 and r.json()["scans"] == 2 and queued == ["10.5.0.0/24", "10.6.0.0/22"]


def test_import_refuses_a_cidr_held_by_two_subnets(admin):
    subnet(admin)
    subnet(admin, name="Servers bis")  # the form allows it, after a warning
    r = bring(admin, [line(2, "Servers", "10.1.0.0/24", vlan="30")], [], exist="upd")
    assert r.status_code == 400 and {x["vlan"] for x in admin.state()["subnets"]} == {"10"}
    from itfactory.routes.network import ImportLine, check_lines
    from itfactory.tables import Subnet
    two = [Subnet(name=n, cidr="10.1.0.0/24", lo=167837696, hi=167837951) for n in ("A", "B")]
    assert check_lines([ImportLine(**line(2, "X", "10.1.0.0/24"))], two)[0]["err"] == "2 subnets in IT Factory have this CIDR. Change them by hand."


def test_renaming_an_address_renames_its_server_and_back(admin, user):
    """1.0f: a name corrected in Network is also corrected in Environments, and the other way round."""
    i = subnet(admin)
    srv = admin.post("/api/servers", json={"f": "app-5-db.lab.test", "ip": "10.1.0.40", "env": "Production", "cats": ["Databases"]}).json()["id"]
    other = admin.post("/api/servers", json={"f": "app-7-db.lab.test", "ip": "10.1.0.70", "env": "Production", "cats": ["Databases"]}).json()["id"]
    assert take(admin, i, "10.1.0.40", fqdn="app-5-db.lab.test").status_code == 200
    names = lambda: {x["id"]: x["f"] for x in admin.state()["servers"]}
    ips = lambda: {x["ip"]: x["fqdn"] for x in next(s for s in admin.state()["subnets"] if s["id"] == i)["ips"]}
    assert take(admin, i, "10.1.0.40", fqdn="app-4-db.lab.test", was=True).status_code == 200
    assert names()[srv] == "app-4-db.lab.test" and any("Server renamed" in a for a in audit())
    # the other way: renamed in Environments, the address follows
    assert admin.put(f"/api/servers/{srv}", json={"f": "app-3-db.lab.test", "ip": "10.1.0.40", "env": "Production", "cats": ["Databases"]}).status_code == 200
    assert ips()["10.1.0.40"] == "app-3-db.lab.test"
    # never onto a name another server already has
    assert take(admin, i, "10.1.0.40", fqdn="app-7-db.lab.test", was=True).status_code == 200
    assert names()[srv] == "app-3-db.lab.test" and names()[other] == "app-7-db.lab.test"
    # a user renaming their own address does not change servers
    assert take(user, i, "10.1.0.70", fqdn="app-7-db.lab.test").status_code == 200
    assert take(user, i, "10.1.0.70", fqdn="app-8-db.lab.test", was=True).status_code == 200
    assert names()[other] == "app-7-db.lab.test"
