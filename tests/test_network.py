import threading

import pytest
from conftest import DIR, audit
from strongbox import net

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
    from strongbox import scanner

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


def test_big_subnets_are_not_scanned_and_ports_are_editable(admin):
    sid = admin.post("/api/subnets", json={"name": "Big", "cidr": "10.8.0.0/20", "gw": "", "vlan": "", "who": "all", "groups": [], "user": "", "right": "take",
                                          "envs": [], "els": [], "ranges": []}).json()["id"]
    assert admin.post(f"/api/subnets/{sid}/scan", json={"ping": True, "families": []}).status_code == 400
    r = admin.put("/api/scan-families", json={"families": [{"name": "Web apps", "ports": [443, 9443, 70000]}]})
    assert r.status_code == 200 and r.json()["state"]["scanFamilies"] == [{"name": "Web apps", "ports": [443, 9443]}]
