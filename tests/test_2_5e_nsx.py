"""2.5e: VMware NSX, read with a read-only account (Jerem, 18 December 15:26: "Why not import ? ... the Tier-1 gateways and segments from NSX (Policy API)"),
on a stand-in (fakensx.py): he has no NSX yet."""

import fakensx
import pytest
from fakensx import seg, t1
from itfactory import db, nsx
from itfactory.core import get_setting
from itfactory.tables import Element, Setting, Subnet
from sqlalchemy import select

from conftest import audit


@pytest.fixture
def fake(monkeypatch):
    return fakensx.Nsx().install(monkeypatch)


def setup(admin, pw=fakensx.PW, **more):
    nid = admin.post("/api/components", json={"name": "nsx-prod", "kind": "NSX Manager", "fqdns": ["nsx-prod.lab.test"]}).json()["id"]
    acc = admin.post("/api/accounts", json={"name": fakensx.LOGIN, "desc": "NSX, Auditor", "passwords": {"": pw}}).json()["id"]
    body = {"url": "https://nsx-prod.lab.test", "acc": acc, "env": "", "on": True, "add": True} | more
    r = admin.put(f"/api/components/{nid}/nsx", json=body)
    assert r.status_code == 200, r.text
    return nid, r.json(), body


def vpcs(b):
    v = b.state()["vpc"]
    ext = {x["id"]: x["name"] for x in v["externals"]}
    return {x["name"]: x | {"ext": ext.get(x["ext"], ""), "nets": [(n["name"], n["cidr"], n["gw"]) for n in x["subnets"]]} for x in v["list"]}


def again(b, nid):
    r = b.post(f"/api/components/{nid}/nsx/read").json()
    assert r["ok"], r
    return r["lines"]


def test_its_gateways_and_its_segments_come_by_themselves(admin, fake):
    nid, r, _ = setup(admin)
    assert r["ok"] and r["lines"][:4] == ["4 Tier-1 gateway(s)", "10 segment(s)", "1 Tier-0 gateway(s)", "1 segment(s) on no Tier-1 gateway"], r
    v = vpcs(admin)
    assert set(v) == {"t1-prod", "T1-Shop", "t1-dev"}  # t1-alone has no segment: nothing to show yet
    p = v["t1-prod"]
    assert (p["plat"], p["mode"], p["t0"], p["ext"]) == ("nsx", "nonat", "t0-edge", "uplink-a")
    assert p["nets"] == [("prod-app", "10.100.51.0/24", "10.100.51.1"), ("prod-db", "10.100.52.0/24", "10.100.52.1"), ("prod-web", "10.100.50.0/24", "10.100.50.1")]  # prod-db is in the list of its gateway only
    assert p["bgp"] == {"asn": "65100", "gws": [{"name": "up-11", "ip": "10.68.250.11"}, {"name": "up-12", "ip": "10.68.250.12"}],
                        "peers": [{"name": "tor-a", "ip": "10.68.250.2", "asn": "65000"}, {"name": "tor-b", "ip": "10.68.250.3", "asn": "65000"}]}
    assert (v["t1-dev"]["mode"], v["t1-dev"]["ext"], v["t1-dev"]["bgp"]["gws"]) == ("nat", "", [])  # it announces its NAT addresses, not its segment
    e = next(x for x in admin.state()["vpc"]["externals"])
    assert (e["name"], e["cidr"], e["vlan"], e["nat"]) == ("uplink-a", "10.68.250.0/24", "250", False)
    with db.session() as s:
        got = get_setting(s, "vlans", {"list": []})["list"]
        assert [(x["vlan"], [(n["name"], n["clname"]) for n in x["names"]]) for x in got] == [("140", [("mgmt-vlan", "nsx-prod")])]  # the trunk and the way out are no VLAN name
        assert s.scalar(select(Subnet)) is None
    m = next(x for x in admin.state()["elements"] if x["id"] == nid)["meta"]
    assert m["vers"] == [{"product": "NSX", "version": "4.2.1"}] and m["nsx"]["err"] == "" and fakensx.PW not in str(m)
    said = audit()
    assert any("NSX read nsx-prod" in x for x in said) and any("Overlay subnets added from NSX nsx-prod" in x for x in said) and any("External network added uplink-a" in x for x in said)
    assert again(admin, nid)[-1] == "1 segment(s) on no Tier-1 gateway"  # nothing new


def test_what_the_pages_say(admin, user, fake):
    nid, _, _ = setup(admin)
    admin.post("/api/components", json={"name": "vcenter01", "kind": "vCenter", "fqdns": ["vcenter01.lab.test"]})
    v = admin.get("/api/components/views").json()["els"][nid]
    assert (v["as"], v["a"], v["b"]) == ("NSX · 4.2.1", "4 Tier-1 gateways, 7 segments", "Works with vcenter01") and v["st"][:2] == ["ok", "Read"]
    d = admin.get(f"/api/components/{nid}/nsx").json()
    assert [(x["name"], x["said"], x["t0"], x["mode"], len(x["subnets"])) for x in d["t1s"]] == [
        ("t1-alone", "t1-alone", "", "nat", 0), ("t1-dev", "t1-dev", "t0-edge", "nat", 1), ("t1-prod", "t1-prod", "t0-edge", "nonat", 3), ("T1-Shop", "T1 Shop", "t0-edge", "nonat", 1)]
    assert d["alone"] == [{"name": "dmz", "cidr": "10.100.70.0/24", "on": "t0-edge"}] and d["t0s"][0]["asn"] == "65100"
    assert [x["name"] for x in d["vlans"]] == ["mgmt-vlan", "trunk", "uplink-a"]
    assert user.get(f"/api/components/{nid}/nsx").status_code == 403
    names = {t["id"]: t for t in admin.state()["tree"]["folders"]}
    assert names["nsx"]["types"] == ["NSX Manager"] and admin.state()["tree"]["views"].get("NSX Manager", "management") == "management"
    assert next(x for x in admin.state()["elements"] if x["id"] == nid)["meta"]["tags"] == ["VMware"]


def test_what_is_new_later_is_added_and_what_an_admin_deletes_stays_deleted(admin, fake):
    nid, _, _ = setup(admin)
    shop = vpcs(admin)["T1-Shop"]["id"]
    assert admin.delete(f"/api/vpcs/{shop}").status_code == 200
    fake.lists["/policy/api/v1/infra/segments"].append(seg("prod-new", "10.100.53.1/24", "/infra/tier-1s/t1-prod"))
    lines = again(admin, nid)
    v = vpcs(admin)
    assert "Added: 1 overlay subnet in VPCs and overlay" in lines and "T1-Shop" not in v and len(v["t1-prod"]["nets"]) == 4
    rows = admin.get("/api/vpcs/prism").json()  # still offered on the page, to tick by hand
    assert [(r["vpc"], r["name"], r["pc"], r["plat"]) for r in rows["rows"]] == [("T1-Shop", "shop-web", "nsx-prod", "nsx")] and rows["rows"][0]["what"].startswith("New Tier-1 gateway T1-Shop, No-NAT, on uplink-a")
    assert admin.post("/api/vpcs/prism/add", json={"keys": [rows["rows"][0]["key"]]}).status_code == 200
    assert vpcs(admin)["T1-Shop"]["plat"] == "nsx" and vpcs(admin)["T1-Shop"]["bgp"]["asn"] == "65100"


def test_without_the_tick_nothing_is_added(admin, fake):
    nid, r, body = setup(admin, add=False)
    assert r["ok"] and vpcs(admin) == {} and len(admin.get("/api/vpcs/prism").json()["rows"]) == 5  # offered, nothing more
    assert admin.delete(f"/api/components/{nid}/nsx").status_code == 200
    assert admin.get("/api/vpcs/prism").json() == {"rows": [], "fips": [], "read": [], "nsx": False}
    assert admin.post(f"/api/components/{nid}/nsx/read").status_code == 400


def test_what_cannot_be_added_is_said(admin, fake):
    with db.session() as s:  # Network has a subnet where a routed segment is
        s.add(Subnet(name="office", cidr="10.100.60.0/24", lo=174341120, hi=174341375))
        s.commit()
    fake.lists["/policy/api/v1/infra/segments"].append(seg("wide", "10.8.0.1/12", "/infra/tier-1s/t1-dev"))
    assert admin.post("/api/vpcs", json={"name": "t1-dev", "plat": "nutanix", "mode": "nat", "subnets": [{"name": "a", "cidr": "10.0.9.0/24"}]}).status_code == 200
    _, r, _ = setup(admin)
    bad = [x for x in r["lines"] if x.startswith("Not added")]
    assert any("shop-web" in x and "Change it in NSX first" in x for x in bad) and any("dev 10.0.2.0/24" in x and "t1-dev is a VPC here" in x for x in bad), bad
    assert any("A range from /16 to /30 only" in x or "t1-dev is a VPC here" in x for x in bad) and set(vpcs(admin)) == {"t1-prod", "t1-dev"}


def test_the_same_external_network_under_another_name(admin, fake):
    assert admin.post("/api/vpc-externals", json={"name": "ext-bgp", "cidr": "10.68.250.0/24", "vlan": "250", "nat": False}).status_code == 200
    _, r, _ = setup(admin)
    assert not any("external network" in x for x in r["lines"]) and vpcs(admin)["t1-prod"]["ext"] == "ext-bgp" and len(vpcs(admin)["t1-prod"]["bgp"]["gws"]) == 2


def test_refusals_and_parts_that_do_not_answer(admin, fake, monkeypatch):
    monkeypatch.setattr(fakensx, "PW", "another one")
    nid, r, body = setup(admin, pw="nsx-read-password")
    assert r["ok"] is False and "has the role Auditor" in r["error"] and any("NSX not read nsx-prod" in x for x in audit())
    v = admin.get("/api/components/views").json()["els"][nid]
    assert v["st"] == ["bad", "Not read"]
    monkeypatch.setattr(fakensx, "PW", "nsx-read-password")
    fake.down = {"/policy/api/v1/infra/tier-1s"}
    assert "does not answer like NSX Manager (Policy API): 500" in admin.put(f"/api/components/{nid}/nsx", json=body).json()["error"]
    fake.down = set()
    assert admin.put(f"/api/components/{nid}/nsx", json=body).json()["ok"]
    fake.down = {"/policy/api/v1/infra/segments", "/policy/api/v1/infra/tier-0s"}
    assert again(admin, nid)[:3] == ["4 Tier-1 gateway(s)", "10 segment(s)", "1 Tier-0 gateway(s)"]  # what was read before stays
    assert admin.put(f"/api/components/{nid}/nsx", json=body | {"url": "http://nsx"}).status_code == 400
    other = admin.post("/api/components", json={"name": "x", "kind": "Server"}).json()["id"]
    assert admin.put(f"/api/components/{other}/nsx", json=body).status_code == 400


def test_a_long_list_comes_page_after_page(admin, fake):
    fake.page = 3
    _, r, _ = setup(admin)
    assert r["lines"][:2] == ["4 Tier-1 gateway(s)", "10 segment(s)"] and any("cursor=3" in x for x in fake.calls)
    assert all("tier-1s?" in x or "/segments?" in x or "tier-0s" in x or x.startswith("/api/v1/") for x in fake.calls)


def test_each_automatic_scan_reads_it(admin, fake):
    nid, _, body = setup(admin)
    with db.session() as s:
        assert nsx.wanted(s) == [nid]
    admin.put(f"/api/components/{nid}/nsx", json=body | {"on": False})
    with db.session() as s:
        assert nsx.wanted(s) == []
        assert s.scalar(select(Element).where(Element.id == nid)).meta["nsx"]["on"] is False


def test_a_component_deleted_takes_its_reading_with_it(admin, fake):
    nid, _, _ = setup(admin)
    assert admin.delete(f"/api/components/{nid}").status_code == 200
    with db.session() as s:
        assert get_setting(s, nsx.key(nid), {}) == {} and s.get(Setting, nsx.key(nid)) is None
    assert len(vpcs(admin)) == 3 and admin.get("/api/vpcs/prism").json()["read"] == []  # what was added stays


@pytest.mark.parametrize(("v", "said"), [("4.2.1.0.0.24304122", "4.2.1"), ("4.1.2.3.0.23382408", "4.1.2.3"), ("9.0.0.0.24733063", "9.0.0"), ("", "")])
def test_a_version_as_people_say_it(v, said):
    assert nsx.short(v) == said


def test_names_and_numbers():
    assert nsx.called({"display_name": "T1 Prod / Paris"}) == "T1-Prod-Paris" and nsx.called({"id": "x_1"}) == "x_1"
    assert [nsx.as_number(x) for x in ("65100", "1.10", "", None, "x")] == ["65100", "65546", "", "", ""]
    got = nsx.parse({"t1s": [t1("a b"), t1("a-b")], "segs": None, "up": {}, "bgp": {}, "peers": {}})
    assert [v["name"] for v in nsx.vpcs(got)] == ["a-b", "a-b-2"]
