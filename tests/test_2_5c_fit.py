"""2.5c: a cluster that a reading found comes in, even when one of its details clashes with what Components or Network has.

Jerem, 18 December 17:39: angharad and vortirgen "Cannot be added", because 10.68.230.70 and 10.68.253.48 "are in the ipam pool of prism on
blanchefleur"; 17:57: "it should be added directly as there are no overlapping addresses". An address inside a pool is kept; a real clash is left
out or renamed, and said: "To check". The stand-ins are those of 2.0b and 2.4a."""

import copy

import pytest
import test_2_0b_prism_import as base
import test_2_4a_vcenter as vsphere
from conftest import audit, sql
from itfactory import prism, vcenter, web

ANNA, VORT, PW = base.ANNA, base.VORT, base.PW
POOL = " is inside the IPAM pool of Prism on blanchefleur (mgmt-230). Nothing else has it here, but a new VM could get it: best to take it out of that pool."


@pytest.fixture
def pc(monkeypatch):
    """The Prism Central of 2.0b. Its answers can be changed by the test."""
    answers = copy.deepcopy(base.ANSWERS)

    def fetch(c, base_, path, auth, body=None):
        out = answers.get(path.split("?")[0])
        if body is not None or out is None:
            return 404, {}
        return (200, {"data": []}) if "$page=" in path and "$page=0" not in path else (200, out)
    monkeypatch.setattr(prism, "fetch", fetch)
    monkeypatch.setattr(web, "check_target", lambda url: None)
    return answers


def el(b, name):
    return next((x for x in b.state()["elements"] if x["name"] == name), None)


def made(r):
    assert r.status_code == 200, r.text
    return r.json()


def add(admin, **body):
    """Add the Prism Central in First start, with "Add what the readings find". Gives its id and the lines that say what came."""
    r = made(admin.post("/api/first-start/prism", json={"fqdn": "pc01.lab.test", "ip": "10.10.10.40", "env": "Lab", "login": "svc-prism-ro", "password": PW, "add": True} | body))
    assert r["ok"], r
    return r["id"], said(r["lines"])


def again(admin, i, kind="prism"):
    r = made(admin.post(f"/api/components/{i}/{kind}/read"))
    assert r["ok"], r
    return said(r["lines"])


def said(lines):
    return [x for x in lines if x.startswith(("Added", "To check", "Good to know", "Not added"))]


def look(admin, i):
    return {x["key"]: x for x in made(admin.post(f"/api/components/{i}/prism/clusters"))["clusters"]}


def pool(admin, name, cidr, a, b):
    """A subnet of Network whose addresses a-b are given by Prism, on the cluster blanchefleur."""
    cl = el(admin, "blanchefleur") or made(admin.post("/api/components", json={"name": "blanchefleur", "kind": "AHV cluster", "ips": ["10.99.0.50"]}))
    made(admin.post("/api/subnets", json={"name": name, "cidr": cidr, "vlan": "", "envs": [], "els": [cl["id"]], "ranges": [
        {"type": "ipam", "from": a, "to": b, "note": "IPAM pool of Prism on blanchefleur", "el": cl["id"]}]}))


def test_a_cluster_inside_the_pool_of_another_one_comes_in(admin, pc):
    pool(admin, "mgmt-230", "10.20.0.0/24", "10.20.0.40", "10.20.0.60")  # its virtual IP is there
    pool(admin, "ipmi-253", "10.20.9.0/24", "10.20.9.10", "10.20.9.99")  # the IPMI of vortirgen-1 is there
    i, lines = add(admin, add=False)
    assert lines == []
    v = look(admin, i)[VORT]  # looked at first: it can be added, and what to check is said
    assert (v["state"], v["problem"]) == ("new", ""), v
    assert "10.20.0.50" + POOL in v["notes"] and not v["clash"] and any(x.startswith("10.20.9.11 is inside the IPAM pool of Prism on blanchefleur (ipmi-253)") for x in v["notes"])
    r = made(admin.post(f"/api/components/{i}/prism/clusters/add", json={"keys": [VORT]}))
    assert next(x for x in r["clusters"] if x["key"] == VORT)["done"]
    assert el(admin, "vortirgen")["ips"] == ["10.20.0.50"] and el(admin, "vortirgen-1")["ips"] == ["10.20.0.11", "10.20.9.11"]
    assert sql("select host from ip_address where ip = '10.20.0.50'") == [("vortirgen",)]  # and Network says who has it
    assert look(admin, i)[VORT]["state"] == "same"
    # it can be changed afterwards too: by the next reading, and on its page
    pc["/api/clustermgmt/v4.0/config/hosts"]["data"].append(base.host("h-v3", "vortirgen-3", VORT, "10.20.0.13", "10.20.0.23", "10.20.9.13"))
    r = made(admin.post(f"/api/components/{i}/prism/clusters/add", json={"keys": [VORT]}))
    assert next(x for x in r["clusters"] if x["key"] == VORT)["done"], r
    assert el(admin, "vortirgen-3")["ips"] == ["10.20.0.13", "10.20.9.13"]


def test_the_reading_adds_it_and_says_it_once(admin, pc):
    pool(admin, "mgmt-230", "10.20.0.0/24", "10.20.0.40", "10.20.0.60")
    i, lines = add(admin)
    assert "Added: vortirgen, AHV cluster with 2 nodes and 2 CVMs" in lines and not any(x.startswith("Not added") for x in lines)
    assert not any(x.startswith("To check") for x in lines) and "Good to know: 10.20.0.50" + POOL in lines  # no overlap: nothing to check
    assert len([x for x in audit() if "Added by the reading, good to know pc01" in x]) == 1
    assert again(admin, i) == [] and len([x for x in audit() if "Added by the reading, good to know pc01" in x]) == 1
    net = next(x for x in admin.state()["subnets"] if x["name"] == "mgmt-230")  # the pool stays as it was
    assert [(r["from"], r["to"], r["note"]) for r in net["ranges"]] == [("10.20.0.40", "10.20.0.60", "IPAM pool of Prism on blanchefleur")]


def test_a_name_another_component_has(admin, pc):
    """vortirgen-2 is a server here: the node gets another name, and the next readings know it by its uuid."""
    made(admin.post("/api/components", json={"name": "vortirgen-2", "kind": "Server", "ips": ["10.20.0.12"]}))  # its address too: the same machine, or a mistake
    i, lines = add(admin)
    n = el(admin, "vortirgen-2-vortirgen")
    assert n and n["kind"] == "Node" and n["ips"] == [] and n["part"] == el(admin, "vortirgen")["id"]
    assert "To check: vortirgen-2 is the name of another component (Server): it is vortirgen-2-vortirgen here. If it is the same machine, keep only one of the two." in lines
    assert "To check: vortirgen-2-vortirgen: its AHV host 10.20.0.12 is on vortirgen-2 already: left out." in lines
    assert el(admin, "vortirgen-2-cvm")["ips"] == ["10.20.0.22"]  # its CVM had no such problem
    assert {v["product"] for v in n["meta"]["vers"]} == {"AHV"}  # the same reading gave it its version
    assert again(admin, i) == [] and look(admin, i)[VORT]["state"] != "new"
    assert not [x for x in look(admin, i)[VORT]["changes"] if x.startswith("New node")]
    prism.run_all()
    assert len([x for x in admin.state()["elements"] if x["part"] == n["part"]]) == 4
    # the server was the same machine: it is deleted, then Look for clusters gives the node its address
    assert admin.delete(f"/api/components/{el(admin, 'vortirgen-2')['id']}").status_code == 200
    made(admin.post(f"/api/components/{i}/prism/clusters/add", json={"keys": [VORT]}))
    assert el(admin, "vortirgen-2-vortirgen")["ips"] == ["10.20.0.12"] and el(admin, "vortirgen-2") is None


def test_a_cluster_is_known_by_its_uuid(admin, pc):
    """Renamed here, it stays the same cluster. Another cluster of the same name, from another Prism, stays another cluster."""
    i, _ = add(admin)
    sql("update element set name = 'prod-a' where name = 'anna'")
    assert again(admin, i) == [] and el(admin, "anna") is None and look(admin, i)[ANNA]["as"] == "prod-a"
    pc["/api/clustermgmt/v4.0/config/clusters"]["data"][1]["config"]["buildInfo"]["version"] = "7.1"
    assert again(admin, i) == [] and "7.1" in str(el(admin, "prod-a")["meta"]["vers"])
    # a cluster of another Prism has the name and not the address
    sql("update element set name = 'anna', ips = '[\"10.77.0.50\"]', meta = jsonb_set(meta, '{ext}', '\"another-uuid\"') where name = 'prod-a'")
    a = look(admin, i)[ANNA]
    assert (a["state"], a["as"], a["problem"]) == ("new", "anna-cluster", ""), a
    assert any(x.startswith("anna is the name of another component (AHV cluster): it is anna-cluster here.") for x in a["notes"])


def test_an_address_on_something_else_and_the_gateway_are_left_out(admin, pc):
    made(admin.post("/api/components", json={"name": "printer", "kind": "Server", "ips": ["10.20.0.22"]}))  # the CVM of vortirgen-2
    made(admin.post("/api/subnets", json={"name": "mgmt", "cidr": "10.20.0.0/24", "gw": "10.20.0.50", "vlan": "", "envs": [], "ranges": []}))  # a wrong gateway: its virtual IP
    _, lines = add(admin)
    assert "To check: vortirgen: its Cluster virtual IP 10.20.0.50 is the gateway of mgmt: left out." in lines
    assert "To check: vortirgen-2-cvm: its CVM 10.20.0.22 is on printer already: left out." in lines
    assert el(admin, "vortirgen")["ips"] == [] and el(admin, "vortirgen-2-cvm")["ips"] == [] and el(admin, "vortirgen-1-cvm")["ips"] == ["10.20.0.21"]


def test_one_switch_port_for_two_cards(admin, pc):
    """LLDP gives Ethernet1 of tor-b to two nodes: the second card keeps its switch, without its port."""
    h = "/api/clustermgmt/v4.0/config/clusters/{}/hosts/{}/host-nics"
    for c, n in ((ANNA, "h-a2"), (VORT, "h-v1")):
        next(x for x in pc[h.format(c, n)]["data"] if x["name"] == "eth1")["switchPortId"] = "Ethernet1"
    _, lines = add(admin)
    torb = el(admin, "tor-b")["id"]
    nics = {n: {k["nic"]: (k["sw"], k["port"]) for v in el(admin, n)["net"] for k in v["nics"]} for n in ("anna-1", "anna-2", "vortirgen-1")}
    assert nics["anna-1"]["eth1"] == (torb, "Ethernet1") and nics["anna-2"]["eth1"] == nics["vortirgen-1"]["eth1"] == (torb, "")
    assert "To check: anna-2 eth1: Ethernet1 on tor-b is already used by anna-1 (eth1): its port is left out." in lines
    assert "To check: vortirgen-1 eth1: Ethernet1 on tor-b is already used by anna-1 (eth1): its port is left out." in lines


def test_an_address_recorded_under_another_name_is_taken_over(admin, pc):
    """His 10.68.230.78, recorded as wamBootstrap: for a new node, and for one that is there already."""
    i, _ = add(admin)
    made(admin.post("/api/subnets", json={"name": "mgmt", "cidr": "10.20.0.0/24", "gw": "10.20.0.1", "vlan": "", "envs": [], "ranges": []}))
    sid = admin.state()["subnets"][0]["id"]
    for a in ("10.20.0.11", "10.20.0.13"):  # vortirgen-1, here since the first reading, and vortirgen-3, still to come
        sql("delete from ip_address where ip = :a", a=a)
        sql("insert into ip_address (subnet_id, ip, host, fqdn, fn, owner) values (:s, :a, 'wamBootstrap', '', '', '')", s=sid, a=a)
    pc["/api/clustermgmt/v4.0/config/hosts"]["data"].append(base.host("h-v3", "vortirgen-3", VORT, "10.20.0.13", "10.20.0.23", ""))
    v = look(admin, i)[VORT]
    assert not v["problem"] and {"10.20.0.11 is recorded in mgmt as wamBootstrap: vortirgen-1 takes it over.",
                                 "10.20.0.13 is recorded in mgmt as wamBootstrap: vortirgen-3 takes it over."} <= set(v["notes"]), v
    assert "Added: vortirgen-3, vortirgen-3-cvm in vortirgen" in again(admin, i)
    assert dict(sql("select ip, host from ip_address where ip in ('10.20.0.11', '10.20.0.13')")) == {"10.20.0.11": "vortirgen-1", "10.20.0.13": "vortirgen-3"}


def test_the_form_still_refuses_what_a_person_types(admin, pc):
    """Only a reading may bring an address that is inside a pool: New cluster still says it."""
    pool(admin, "mgmt-230", "10.20.0.0/24", "10.20.0.40", "10.20.0.60")
    body = {"platform": "nutanix", "name": "new", "kind": "AHV cluster", "ips": [{"role": "Cluster virtual IP", "ip": "10.20.0.50"}], "nodes": [{"name": "new-1", "kind": "Node", "ips": []}]}
    r = admin.post("/api/clusters", json=body)
    assert r.status_code == 409 and r.json()["error"] == "new, Cluster virtual IP: 10.20.0.50 is in the IPAM pool of Prism on blanchefleur."


# ---------- vCenter

@pytest.fixture
def vc(monkeypatch):
    seen = {"ws": copy.deepcopy(vsphere.WS), "rest": copy.deepcopy(vsphere.REST)}

    def fetch(c, base_, path, token="", method="GET", auth=None):
        if path == "/api/session":
            return (200, "tok") if method == "POST" else (204, None)
        return (200, seen["rest"][path]) if path in seen["rest"] else (404, {})
    monkeypatch.setattr(vcenter, "fetch", fetch)
    monkeypatch.setattr(vcenter, "ws_read", lambda url, login, password, cas: copy.deepcopy(seen["ws"]))
    monkeypatch.setattr(web, "check_target", lambda url: None)
    return seen


def test_the_clusters_of_a_vcenter_too(admin, vc):
    """esx01 is a server here, and its address is inside a pool: the host comes with another name, known by its id at the next reading."""
    made(admin.post("/api/components", json={"name": "esx01", "kind": "Server", "ips": ["10.99.0.1"]}))
    pool(admin, "esx-mgmt", "10.10.20.0/24", "10.10.20.2", "10.10.20.200")
    r = made(admin.post("/api/first-start/vcenter", json={"fqdn": "vcenter.lab.test", "ip": "10.10.20.5", "env": "Lab", "login": "svc-itf-ro@vsphere.local", "password": vsphere.PW, "add": True}))
    assert r["ok"], r
    lines = said(r["lines"])
    assert "Added: vsphere-prod, VMware cluster with 2 ESXi hosts" in lines and not any(x.startswith("Not added: vsphere-prod") for x in lines), lines
    n = el(admin, "esx01-vsphere-prod")
    assert n and n["ips"][0] == "10.10.20.11" and any(x.startswith("To check: esx01 is the name of another component (Server): it is esx01-vsphere-prod here.") for x in lines)
    assert any(x.startswith("Good to know: 10.10.20.11, 10.10.20.12 are inside the IPAM pool of Prism on blanchefleur (esx-mgmt). Nothing else has them here") for x in lines), lines
    assert [v["product"] for v in n["meta"]["vers"]] == ["ESXi"]
    sql("update element set ips = '[]' where name = 'esx01-vsphere-prod'")  # neither its name nor its address: its id is enough
    assert not [x for x in again(admin, r["id"], "vcenter") if "esx01" in x]
    row = next(x for x in made(admin.post(f"/api/components/{r['id']}/vcenter/clusters"))["clusters"] if x["name"] == "vsphere-prod")
    assert row["state"] == "there", row


# ---------- the sources set before 2.5a, all at once (Jerem, 18 December 17:24: "prism central didn't bring all by default")

@pytest.fixture
def inline(monkeypatch):
    """The readings run at once, not in a thread."""
    from itfactory.routes import readings

    monkeypatch.setattr(readings, "launch", lambda todo, who, ip: [m.run_task(t, i, who, ip) for m, t, i in todo])


def old_form(i, part, *keys):
    """The form as a version before 2.5a kept it: without these keys."""
    for k in keys:
        sql(f"update element set meta = meta #- '{{{part},{k}}}' where id = :i", i=i)


def test_turn_it_on_for_all_that_were_set_before(admin, user, pc, inline):
    i, _ = add(admin, add=False)
    assert admin.post("/api/readings/add-all", json={"on": True}).status_code == 409  # its form was saved with 2.5a: nothing to ask
    old_form(i, "prism", "nets", "add")
    assert again(admin, i) == [] and el(admin, "anna") is None
    assert user.post("/api/readings/add-all", json={"on": True}).status_code == 403
    r = made(admin.post("/api/readings/add-all", json={"on": True}))
    assert (r["reading"], r["busy"]) == (1, [])
    assert el(admin, "anna") and el(admin, "vortirgen-2-cvm")
    cfg = el(admin, "pc01")["meta"]["prism"]
    assert cfg["add"] is True and cfg["nets"] is True and cfg["on"] is True
    log = audit()
    assert any("Prism reading set pc01 adds what the readings find" in x for x in log) and any("Clusters added from Prism pc01" in x for x in log)
    assert admin.post("/api/readings/add-all", json={"on": True}).status_code == 409  # asked once


def test_leave_them_as_they_are(admin, pc, inline):
    i, _ = add(admin, add=False)
    old_form(i, "prism", "nets")
    sql("update element set meta = jsonb_set(meta, '{prism,add}', 'true') where id = :i", i=i)  # set in 2.0b to add its clusters only
    r = made(admin.post("/api/readings/add-all", json={"on": False}))
    cfg = el(admin, "pc01")["meta"]["prism"]
    assert r["reading"] == 0 and (cfg["add"], cfg["nets"]) == (True, False) and el(admin, "anna") is None
    assert admin.post("/api/readings/add-all", json={"on": False}).status_code == 409


def test_a_prism_first_then_the_vcenters(admin, monkeypatch):
    from itfactory.routes import readings

    asked = []
    monkeypatch.setattr(readings, "launch", lambda todo, who, ip: asked.extend((m.__name__.split(".")[-1], i) for m, t, i in todo))
    ids = {}
    for name, kind in (("a-vcenter", "vCenter"), ("b-cluster", "AHV cluster"), ("c-prism", "Prism Central"), ("d-prism", "Prism Central")):
        ids[name] = made(admin.post("/api/components", json={"name": name, "kind": kind}))["id"]
    for name, part in (("a-vcenter", "vc"), ("b-cluster", "prism"), ("c-prism", "prism")):  # d-prism is not read
        sql("update element set meta = jsonb_set(coalesce(meta, '{}'), cast(:p as text[]), '{\"url\": \"https://x\", \"acc\": \"a\", \"env\": \"\", \"on\": false}') where id = :i", p="{" + part + "}", i=ids[name])
    r = made(admin.post("/api/readings/add-all", json={"on": True}))
    assert r["reading"] == 3 and asked == [("prism", ids["c-prism"]), ("prism", ids["b-cluster"]), ("vcenter", ids["a-vcenter"])]
