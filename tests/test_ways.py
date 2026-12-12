"""1.2: ways into a component (web page, SSH, RDP...), and New cluster from a subnet scan."""
from conftest import sql
from test_clusters import lab, nutanix  # noqa: F401  lab is a fixture
from test_components import add, change
from test_network import take

WAYS = [{"kind": "web", "label": "Prism", "host": "pc.lab.test", "port": 9440, "extra": "/console"},
        {"kind": "ssh", "host": "10.1.0.5", "extra": "nutanix"},
        {"kind": "rdp", "host": "dc01", "port": 3390, "extra": "LAB\\admin"},
        {"kind": "other", "label": "SPICE console", "url": "spice://pve.lab.test:3128"}]


def test_ways_in_are_kept_and_checked(admin, user):
    i = add(admin, "Prism Central", kind="Management", access=WAYS)
    seen = next(x for x in user.state()["elements"] if x["id"] == i)["access"]
    assert seen[0] == {"kind": "web", "label": "Prism", "host": "pc.lab.test", "port": 9440, "extra": "/console"}
    assert seen[3] == {"kind": "other", "label": "SPICE console", "url": "spice://pve.lab.test:3128"} and len(seen) == 4
    for bad, word in (({"kind": "other", "url": "javascript://alert(1)"}, "spice://"), ({"kind": "other", "url": "pve.lab.test"}, "spice://"),
                      ({"kind": "web", "host": "pc lab"}, "not a name"), ({"kind": "ssh", "host": "h1", "extra": 'root" onclick="x'}, "quotes"),
                      ({"kind": "other", "url": "https://x.test/\"><script>"}, "spice://")):
        r = change(admin, i, access=[bad])
        assert r.status_code == 400 and word in r.json()["error"], (bad, r.text)
    assert change(admin, i, access=[{"kind": "web", "host": "pc.lab.test", "port": 70000}]).status_code == 400
    assert change(admin, i, access=[]).status_code == 200
    assert next(x for x in admin.state()["elements"] if x["id"] == i)["access"] == []
    assert user.put(f"/api/components/{i}", json={"name": "x", "access": WAYS}).status_code == 403
    r = admin.put(f"/api/components/{i}/access", json={"access": WAYS[:1]})
    assert r.status_code == 200 and next(x for x in r.json()["state"]["elements"] if x["id"] == i)["access"][0]["label"] == "Prism"
    assert user.put(f"/api/components/{i}/access", json={"access": []}).status_code == 403


def test_cluster_from_a_scan_takes_over_scanned_addresses(admin, lab):  # noqa: F811
    assert take(admin, lab["srv"], "10.1.0.111", fqdn="ahv-dr-n1.lab.test", fn="Found by a scan").status_code == 200
    assert take(admin, lab["srv"], "10.1.0.110", fqdn="ahv-dr.lab.test").status_code == 200
    body = nutanix(lab, access=[{"kind": "web", "label": "Prism Element", "host": "10.1.0.110", "port": 9440}])
    body["ctls"][0]["access"] = [{"kind": "ssh", "host": "10.1.0.114", "extra": "nutanix"}]
    r = admin.post("/api/clusters", json=body)
    assert r.status_code == 200, r.text
    rows = {ip: (host, fn) for ip, host, fn in sql("SELECT ip, host, fn FROM ip_address WHERE ip IN ('10.1.0.110', '10.1.0.111')")}
    assert rows == {"10.1.0.110": ("ahv-dr", "Cluster virtual IP, ahv-dr"), "10.1.0.111": ("ahv-dr-n1", "AHV host, ahv-dr")}
    els = {x["name"]: x for x in admin.state()["elements"]}
    assert els["ahv-dr"]["access"][0]["label"] == "Prism Element" and els["ahv-dr-cvm1"]["access"][0]["extra"] == "nutanix" and els["ahv-dr-n1"]["access"] == []


def test_an_address_taken_by_another_name_still_stops(admin, lab):  # noqa: F811
    assert take(admin, lab["srv"], "10.1.0.112", fqdn="someone-else.lab.test").status_code == 200
    r = admin.post("/api/clusters", json=nutanix(lab))
    assert r.status_code == 409 and "10.1.0.112 is taken in Servers by someone-else" in r.json()["error"]
