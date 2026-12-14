"""2.0b: a refused value says where it is, why, and what it was; switch ports up to 60 characters; an empty way-in port."""

from test_clusters import lab, made, nutanix  # noqa: F401  (lab is a fixture)


def test_a_refused_value_names_the_part_and_the_value(admin, lab):
    body = nutanix(lab)
    body["nodes"][1]["access"] = [{"kind": "web", "label": "IPMI", "host": "172.16.10.92", "port": 70000}]
    r = admin.post("/api/clusters", json=body)
    assert r.status_code == 400 and r.json()["error"] == 'This value is not valid: ahv-dr-n2, IPMI, port: it should be less than or equal to 65535 ("70000").'
    body["nodes"][1]["access"] = []
    body["nodes"][2]["net"][0]["nics"][1]["port"] = "E" * 61
    assert r.json()["error"] != (e := admin.post("/api/clusters", json=body).json()["error"])
    assert e.startswith("This value is not valid: ahv-dr-n3, vs0, eth1, port: it should have at most 60 characters")


def test_long_switch_ports_and_an_empty_way_in_port(admin, lab):
    body = nutanix(lab)
    body["nodes"][0]["net"][0]["nics"][0]["port"] = "Ethernet1/49/1 to ahv-dr-n1 eth0"  # 32 characters: refused before 2.0b
    body["nodes"][0]["access"] = [{"kind": "ssh", "label": "", "host": "ahv-dr-n1", "port": "", "extra": "root"}]
    made(admin, body)
    n1 = next(e for e in admin.state()["elements"] if e["name"] == "ahv-dr-n1")
    assert n1["access"][0]["port"] is None and n1["net"][0]["nics"][0]["port"] == "Ethernet1/49/1 to ahv-dr-n1 eth0"


def test_a_password_is_never_repeated(admin):
    r = admin.post("/api/demand-forms/automation/test", json={"fields": [], "auto": {}, "answers": {}, "typed": True, "password": "Secret-" + "x" * 600})
    assert r.status_code == 400 and r.json()["error"].startswith("This value is not valid: password: it should have at most 500 characters") and "Secret" not in r.json()["error"]


def test_a_network_address_needs_no_name(admin, user):
    from test_network import subnet
    i = subnet(admin)
    r = user.put(f"/api/subnets/{i}/ips", json={"ip": "10.1.0.12", "fqdn": "", "host": "", "fn": "Gateway (VRRP, HSRP)"})
    assert r.status_code == 400 and "choose A network address" in r.json()["error"]
    r = user.put(f"/api/subnets/{i}/ips", json={"ip": "10.1.0.12", "fqdn": "", "host": "", "fn": "Gateway (VRRP, HSRP)", "net": True})
    assert r.status_code == 200, r.text
    got = next(x for x in user.state()["subnets"] if x["id"] == i)["ips"]
    assert {"ip": "10.1.0.12", "fqdn": "", "host": "", "fn": "Gateway (VRRP, HSRP)"}.items() <= next(x for x in got if x["ip"] == "10.1.0.12").items()
    assert user.put(f"/api/subnets/{i}/ips", json={"ip": "10.1.0.13", "host": "bad name", "fn": "BGP peering", "net": True}).status_code == 400  # a name given is checked
    assert user.put(f"/api/subnets/{i}/ips", json={"ip": "10.1.0.13", "host": "tor-a-mgmt", "fn": "Switch administration", "net": True}).status_code == 200
