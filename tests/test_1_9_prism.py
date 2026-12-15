"""1.9: versions read from Prism Central (v4 API) and from a Prism Element alone (v2.0 API), with a read-only account of the vault.

Prism is replaced here by its answers, as the official API describes them."""

import pytest
from conftest import audit
from itfactory import db, prism, web
from itfactory.tables import Element

PW = "Viewer-Passw0rd-123"
PC_ID, ANNA_ID, BOB_ID = "pc-uuid", "anna-uuid", "bob-uuid"


def v4(page_of):
    return {"data": page_of, "metadata": {"totalAvailableResults": len(page_of)}}


PRISM_CENTRAL = {
    "/api/clustermgmt/v4.0/config/clusters": v4([
        {"extId": PC_ID, "name": "pc01", "config": {"clusterFunction": ["PRISM_CENTRAL"], "buildInfo": {"version": "pc.2024.3.1"},
                                                    "clusterSoftwareMap": [{"softwareType": "PRISM_CENTRAL", "version": "pc.2024.3.1"}, {"softwareType": "NCC", "version": "5.1.0"}]}},
        {"extId": ANNA_ID, "name": "anna", "network": {"externalAddress": {"ipv4": {"value": "10.10.10.50"}}},
         "config": {"clusterFunction": ["AOS"], "buildInfo": {"version": "7.0.1"}, "hypervisorTypes": ["AHV"],
                    "clusterSoftwareMap": [{"softwareType": "NOS", "version": "7.0.1"}, {"softwareType": "NCC", "version": "5.1.0"}]}},
        {"extId": BOB_ID, "name": "not-in-itfactory", "config": {"clusterFunction": ["AOS"], "buildInfo": {"version": "6.10"}}},
    ]),
    "/api/clustermgmt/v4.0/config/hosts": v4([
        {"hostName": "anna-1", "cluster": {"uuid": ANNA_ID}, "hypervisor": {"fullName": "AHV 10.0.1", "externalAddress": {"ipv4": {"value": "10.10.10.11"}}}},
        {"hostName": "unknown-host", "cluster": {"uuid": ANNA_ID}, "hypervisor": {"fullName": "AHV 10.0.1", "externalAddress": {"ipv4": {"value": "10.10.10.12"}}}},
    ]),
    "/api/lifecycle/v4.0/resources/entities": v4([
        {"entityModel": "AOS", "entityVersion": "7.0.1", "entityType": "SOFTWARE", "clusterExtId": ANNA_ID, "locationInfo": {"locationType": "CLUSTER"},
         "availableVersions": [{"version": "7.0.1.5"}, {"version": "7.3"}]},
        {"entityModel": "Foundation", "entityVersion": "5.7", "entityType": "SOFTWARE", "clusterExtId": ANNA_ID, "locationInfo": {"locationType": "CLUSTER"}},
        {"entityModel": "BIOS", "entityVersion": "PB60.001", "entityType": "FIRMWARE", "clusterExtId": ANNA_ID, "locationInfo": {"locationType": "NODE", "locationName": "anna-1"},
         "availableVersions": [{"version": "PB60.002"}]},
    ]),
}
PRISM_ELEMENT = {
    "/PrismGateway/services/rest/v2.0/cluster": {"uuid": "pe-uuid", "name": "anna", "version": "6.8.1", "ncc_version": "ncc-5.0.2", "hypervisor_types": ["kKvm"]},
    "/PrismGateway/services/rest/v2.0/hosts": {"entities": [{"name": "anna-1", "hypervisor_address": "10.10.10.11", "hypervisor_full_name": "AHV 20230302.100173"}]},
}


@pytest.fixture
def fake_prism(monkeypatch):
    """Prism answers from one of the dictionaries above; only the right password opens it."""
    answers = {"now": PRISM_CENTRAL}

    def fetch(c, base, path, auth):
        if auth._auth_header != prism.httpx.BasicAuth("svc-prism-ro", PW)._auth_header:
            return 401, {}
        key = path.split("?")[0]
        body = answers["now"].get(key)
        if body is None:
            return 404, {}
        if "$page=" in path and "$page=0" not in path:
            return 200, {"data": []}
        return 200, body
    monkeypatch.setattr(prism, "fetch", fetch)
    monkeypatch.setattr(web, "check_target", lambda url: None)
    return answers


def lab():
    """A Prism Central, the AHV cluster anna with one node and one CVM, in IT Factory."""
    with db.session() as s:
        s.add_all([Element(id="pc", name="pc01", kind="Prism Central", ips=["10.10.10.40"]),
                   Element(id="anna", name="anna", kind="AHV cluster", ips=["10.10.10.50"], meta={"vers": [{"product": "AOS", "version": "6.10"}]}),
                   Element(id="n1", name="anna-1", kind="Node", part="anna", ips=["10.10.10.11"]),
                   Element(id="cvm1", name="anna-1-cvm", kind="CVM", part="anna", ips=["10.10.10.21"])])
        s.commit()


def account(admin, approval=None):
    body = {"name": "svc-prism-ro", "desc": "Viewer in Prism", "passwords": {"": PW}} | ({"approval": approval} if approval else {})
    r = admin.post("/api/accounts", json=body)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def comp(b, i):
    return next(x for x in b.state()["elements"] if x["id"] == i)


def vers(b, i):
    return {v["product"]: v["version"] for v in comp(b, i)["meta"].get("vers", [])}


def test_prism_central_gives_the_versions_of_its_clusters_nodes_and_cvms(admin, user, fake_prism):
    lab()
    acc = account(admin)
    body = {"url": "https://pc01.lab.test:9440", "acc": acc, "env": "", "on": True}
    assert user.put("/api/components/pc/prism", json=body).status_code == 403
    assert admin.put("/api/components/n1/prism", json=body).status_code == 400  # a node is not a Prism
    assert "address of Prism" in admin.put("/api/components/pc/prism", json={**body, "url": "http://pc01:9440"}).json()["error"]
    r = admin.put("/api/components/pc/prism", json=body)
    assert r.status_code == 200 and r.json()["ok"], r.text
    assert vers(admin, "pc") == {"Prism Central": "pc.2024.3.1", "NCC": "5.1.0"}
    assert vers(admin, "anna") == {"AOS": "7.0.1", "NCC": "5.1.0", "AHV": "10.0.1", "Foundation": "5.7"}
    assert vers(admin, "n1") == {"AHV": "10.0.1"} and vers(admin, "cvm1") == {"AOS": "7.0.1"}
    anna = comp(admin, "anna")["meta"]
    assert anna["upd"] == {"AOS": "7.3"} and set(anna["vsrc"]) == {"AOS", "NCC", "AHV", "Foundation"}
    assert comp(admin, "n1")["meta"]["fw"] == [{"model": "BIOS", "version": "PB60.001", "avail": "PB60.002"}]
    p = comp(admin, "pc")["meta"]["prism"]
    assert p["on"] and p["err"] == "" and p["seen"] == "2 cluster(s), 2 node(s), 3 LCM item(s)" and "acc" in p and PW not in str(p)
    log = "\n".join(audit())
    assert "Versions read from Prism pc01" in log and "anna: AOS 6.10 → 7.0.1" in log and PW not in log

    # read again: nothing changed (2.0b: what Prism has that Components has not is said)
    assert admin.post("/api/components/pc/prism/read").json()["lines"] == [
        "Not in Components yet: anna: node unknown-host; cluster not-in-itfactory (0 nodes). Look for clusters, nodes and CVMs to add them."]
    # typed by hand: no longer "from Prism", and the update offered goes too
    r = admin.put("/api/components/anna", json={**{k: comp(admin, "anna")[k] for k in ("name", "kind", "desc", "env", "fqdns", "ips", "restricted", "all", "access")},
                                                 "part": "", "deps": [], "groups": [], "net": [], "vers": [{"product": "AOS", "version": "7.0.2"}, {"product": "NCC", "version": "5.1.0"}]})
    assert r.status_code == 200, r.text
    assert comp(admin, "anna")["meta"]["vsrc"].keys() == {"NCC"} and comp(admin, "anna")["meta"]["upd"] == {}


def test_a_prism_element_alone_and_the_errors(admin, fake_prism, monkeypatch):
    lab()
    acc = account(admin)
    fake_prism["now"] = PRISM_ELEMENT
    r = admin.put("/api/components/anna/prism", json={"url": "https://10.10.10.50:9440", "acc": acc, "env": "", "on": False})
    assert r.json()["ok"], r.text
    assert vers(admin, "anna") == {"AOS": "6.8.1", "NCC": "5.0.2", "AHV": "20230302.100173"} and vers(admin, "n1") == {"AHV": "20230302.100173"}

    # a wrong password: said on the page and kept on the component
    monkeypatch.setattr(prism, "credentials", lambda s, cfg: ("svc-prism-ro", "wrong"))
    r = admin.post("/api/components/anna/prism/read")
    assert not r.json()["ok"] and "refused the user name or the password" in r.json()["error"]
    assert "refused" in comp(admin, "anna")["meta"]["prism"]["err"]
    assert "Versions not read from Prism anna" in "\n".join(audit())


def test_an_account_that_needs_approval_cannot_be_used(admin, fake_prism):
    lab()
    acc = account(admin, approval={"by": "", "max": 4})
    r = admin.put("/api/components/pc/prism", json={"url": "https://pc01.lab.test:9440", "acc": acc, "env": "", "on": True})
    assert r.status_code == 400 and "needs an approval" in r.json()["error"]


def test_automatic_scans_read_the_prisms_that_ask_for_it(admin, fake_prism):
    lab()
    acc = account(admin)
    assert admin.put("/api/components/pc/prism", json={"url": "https://pc01.lab.test:9440", "acc": acc, "env": "", "on": True}).json()["ok"]
    with db.session() as s:
        assert prism.wanted(s) == ["pc"]
    fake_prism["now"] = {**PRISM_CENTRAL, "/api/clustermgmt/v4.0/config/clusters": v4([
        {**PRISM_CENTRAL["/api/clustermgmt/v4.0/config/clusters"]["data"][1], "config": {"clusterFunction": ["AOS"], "buildInfo": {"version": "7.3"}}}])}
    assert prism.run_all() == 1
    assert vers(admin, "anna")["AOS"] == "7.3"
    assert "System" not in "".join(a for a in audit() if "Prism versions" in a)


def test_a_component_can_be_listed_in_environments(admin):
    """1.9: a component made in Components (such as a Prism Central) is listed in Environments when asked, once."""
    base = {"kind": "Prism Central", "desc": "", "env": "Lab", "fqdns": ["pc-anna.lab.test"], "ips": ["10.10.10.40"], "restricted": False, "all": "", "access": [],
            "part": "", "deps": [], "groups": [], "net": []}
    r = admin.post("/api/components", json={**base, "name": "pc-anna", "envRow": True})
    assert r.status_code == 200, r.text
    rows = [x for x in admin.state()["servers"] if x["f"] == "pc-anna.lab.test"]
    assert len(rows) == 1 and rows[0]["ip"] == "10.10.10.40" and rows[0]["env"] == "Lab"
    assert admin.put(f"/api/components/{r.json()['id']}", json={**base, "name": "pc-anna", "envRow": True}).status_code == 200
    assert len([x for x in admin.state()["servers"] if x["f"] == "pc-anna.lab.test"]) == 1
    assert admin.post("/api/components", json={**base, "name": "pc-two", "fqdns": ["pc-two.lab.test"], "ips": ["10.10.10.41"]}).status_code == 200
    assert not [x for x in admin.state()["servers"] if x["f"] == "pc-two.lab.test"]


def test_an_admins_only_component_is_not_in_the_environments_of_users(admin, user):
    """1.9a: a row of Environments that is an Admins-only component is hidden from users, as the component is."""
    base = {"kind": "Prism Central", "desc": "", "env": "Production", "ips": ["10.68.40.53"], "all": "", "access": [], "part": "", "deps": [], "groups": [], "net": []}
    assert admin.post("/api/components", json={**base, "name": "pc-anna", "fqdns": ["pc-anna.lab.test"], "restricted": True, "envRow": True}).status_code == 200
    assert admin.post("/api/components", json={**base, "name": "pc-open", "fqdns": ["pc-open.lab.test"], "ips": ["10.68.40.54"], "restricted": False, "envRow": True}).status_code == 200
    names = lambda b: {x["f"] for x in b.state()["servers"]}  # noqa: E731
    assert {"pc-anna.lab.test", "pc-open.lab.test"} <= names(admin)
    assert "pc-open.lab.test" in names(user) and "pc-anna.lab.test" not in names(user)
