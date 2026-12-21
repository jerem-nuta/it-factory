"""2.5c: the categories IT Factory gives by itself (Jerem, 18 December 17:22: "tag automaticaly as nutanix, ahv cluster tag as ahv and vmware on
nutanix as nutanix and esxi"), on the components and on their lines in Environments. One taken off does not come back."""

import pytest
from conftest import audit, sql
from itfactory import db, tags
from itfactory.tables import Element


def made(r):
    assert r.status_code == 200, r.text
    return r.json()


def comp(admin, name, kind, **more):
    return made(admin.post("/api/components", json={"name": name, "kind": kind} | more))["id"]


def tags_of(b, *names):
    els = {x["name"]: (x["meta"] or {}).get("tags", []) for x in b.state()["elements"]}
    return els if not names else els[names[0]] if len(names) == 1 else [els[n] for n in names]


def line(b, f):
    return next((x for x in b.state()["servers"] if x["f"] == f), None)


def cluster(admin, name, kind, platform, node="Node", cvm=True, env="", servers=()):
    ips = lambda n: [{"role": "Management", "ip": n}]  # noqa: E731
    third = {"nx": 10, "esx-nx": 11, "vmw": 12}.get(name, 13)
    body = {"platform": platform, "name": name, "kind": kind, "domain": "lab.test", "need": 1, "ips": ips(f"10.{third}.0.50"), "env": env, "take": True,
            "nodes": [{"name": f"{name}-1", "kind": node, "ips": ips(f"10.{third}.0.11")}, {"name": f"{name}-2", "kind": node, "ips": ips(f"10.{third}.0.12")}],
            "ctls": [{"name": f"{name}-{i + 1}-cvm", "kind": "CVM", "on": i, "ips": ips(f"10.{third}.0.2{i + 1}")} for i in (0, 1)] if cvm else [], "servers": list(servers)}
    return made(admin.post("/api/clusters", json=body))["id"]


def test_each_type_gets_its_categories(admin, user):
    comp(admin, "pc01", "Prism Central")
    comp(admin, "vcenter", "vCenter")
    comp(admin, "esx-alone", "ESXi host")
    comp(admin, "web01", "Server")
    comp(admin, "ndb01", "Database service")  # 2.5e: NDB is a product of Nutanix
    cluster(admin, "nx", "AHV cluster", "nutanix")
    cluster(admin, "esx-nx", "Nutanix ESXi cluster", "nutanix-esxi")
    cluster(admin, "vmw", "VMware cluster", "vmware", node="ESXi host", cvm=False)
    assert tags_of(admin, "pc01", "vcenter", "esx-alone", "web01", "ndb01") == [["Nutanix", "Prism Central"], ["VMware"], ["ESXi"], [], ["Nutanix"]]
    assert tags_of(admin, "nx", "nx-1", "nx-2-cvm") == [["Nutanix", "AOS", "AHV"], ["Nutanix", "AHV"], ["Nutanix", "AOS", "AHV"]]  # 2.6c: AOS on the cluster and its CVMs
    assert tags_of(admin, "esx-nx", "esx-nx-2", "esx-nx-1-cvm") == [["Nutanix", "AOS", "ESXi"], ["Nutanix", "ESXi"], ["Nutanix", "AOS", "ESXi"]]
    assert tags_of(admin, "vmw", "vmw-1") == [["ESXi"]] * 2
    assert tags_of(user, "nx-1") == ["Nutanix", "AHV"]  # everyone sees them
    cat = admin.state()["names"]["cat"]
    assert {k: cat["map"].get(k) for k in ("Nutanix", "Prism Central", "AOS", "AHV", "ESXi", "VMware")} == dict.fromkeys(("Nutanix", "Prism Central", "AOS", "AHV", "ESXi", "VMware"), "Platforms") and "Platforms" in cat["mains"]


def test_its_line_in_environments_has_them(admin):
    cluster(admin, "nx", "AHV cluster", "nutanix", servers=["nx", "nx-1", "nx-1-cvm"])  # lines made with the cluster
    assert [line(admin, f"{n}.lab.test")["cats"] for n in ("nx", "nx-1", "nx-1-cvm")] == [["Nutanix", "AOS", "AHV"], ["Nutanix", "AHV"], ["Nutanix", "AOS", "AHV"]]
    # a line that was there first, with a category of its own
    made(admin.post("/api/servers", json={"f": "pc01.lab.test", "ip": "10.1.0.40", "env": "Lab", "cats": ["Operations"]}))
    made(admin.post("/api/servers", json={"f": "web01.lab.test", "ip": "10.1.0.80", "env": "Lab", "cats": []}))
    comp(admin, "pc01", "Prism Central", fqdns=["pc01.lab.test"], ips=["10.1.0.40"])
    assert line(admin, "pc01.lab.test")["cats"] == ["Operations", "Nutanix", "Prism Central"] and line(admin, "web01.lab.test")["cats"] == []
    # a component known by its short name: the same address is needed
    comp(admin, "vc", "vCenter", ips=["10.1.0.41"])
    made(admin.post("/api/servers", json={"f": "vc.lab.test", "ip": "10.1.0.41", "env": "Lab", "cats": []}))
    made(admin.post("/api/servers", json={"f": "vc.other.test", "ip": "10.9.0.41", "env": "Lab", "cats": []}))
    assert line(admin, "vc.lab.test")["cats"] == ["VMware"] and line(admin, "vc.other.test")["cats"] == []


def test_one_taken_off_does_not_come_back(admin, user):
    i = comp(admin, "pc01", "Prism Central", fqdns=["pc01.lab.test"], ips=["10.1.0.40"], envRow=True)
    assert line(admin, "pc01.lab.test")["cats"] == ["Nutanix", "Prism Central"]
    assert user.put(f"/api/components/{i}/tags", json={"tags": []}).status_code == 403
    made(admin.put(f"/api/components/{i}/tags", json={"tags": ["Core"]}))
    assert tags_of(admin, "pc01") == ["Core"] and line(admin, "pc01.lab.test")["cats"] == ["Core"]
    assert "Categories changed pc01 added: Core; removed: Nutanix, Prism Central" in "\n".join(audit())
    made(admin.put(f"/api/components/{i}", json={"name": "pc01", "kind": "Prism Central", "fqdns": ["pc01.lab.test"], "ips": ["10.1.0.40"], "desc": "changed"}))
    with db.session() as s:
        assert not tags.at_start(s)  # nor at the next start
    assert tags_of(admin, "pc01") == ["Core"] and line(admin, "pc01.lab.test")["cats"] == ["Core"]


def test_an_esxi_cluster_once_read_as_ahv(admin):
    i = cluster(admin, "nx", "AHV cluster", "nutanix", servers=["nx"])
    made(admin.put(f"/api/components/{i}/tags", json={"tags": ["Nutanix", "AHV", "Gold"]}))
    with db.session() as s:
        s.get(Element, i).kind = "Nutanix ESXi cluster"  # what a reading does: only the cluster is touched
        s.commit()
    # AOS was taken off the cluster by the admin: it stays off; its CVM keeps it (2.6c)
    assert tags_of(admin, "nx", "nx-1", "nx-1-cvm") == [["Nutanix", "Gold", "ESXi"], ["Nutanix", "ESXi"], ["Nutanix", "AOS", "ESXi"]]
    assert line(admin, "nx.lab.test")["cats"] == ["Nutanix", "Gold", "ESXi"]


def test_what_was_there_before_gets_them_at_the_start(admin):
    cluster(admin, "nx", "AHV cluster", "nutanix", servers=["nx-1"])
    sql("update element set meta = meta - 'tags' - 'tagged'")
    sql("update server set cats = '[]'")
    sql("delete from setting where key in ('names.cat', 'tags')")
    with db.session() as s:
        assert tags.at_start(s)
        s.commit()
    want = [["Nutanix", "AOS", "AHV"], ["Nutanix", "AHV"], ["Nutanix", "AOS", "AHV"]]  # 2.6c: AOS on the cluster and its CVMs, not on nodes
    assert tags_of(admin, "nx", "nx-2", "nx-2-cvm") == want and line(admin, "nx-1.lab.test")["cats"] == ["Nutanix", "AHV"]
    assert any("IT Factory Categories given Components Nutanix on 5, AHV on 5, AOS on 3" in x for x in audit())
    with db.session() as s:
        assert not tags.at_start(s)


def test_a_category_renamed_joined_or_deleted(admin):
    comp(admin, "pc01", "Prism Central", fqdns=["pc01.lab.test"], envRow=True, ips=["10.1.0.40"])
    made(admin.put("/api/names/cat/items", json={"orig": "Nutanix", "name": "NTNX", "main": "Platforms"}))
    assert tags_of(admin, "pc01") == ["NTNX", "Prism Central"] and line(admin, "pc01.lab.test")["cats"] == ["NTNX", "Prism Central"]
    comp(admin, "pc02", "Prism Central")
    assert tags_of(admin, "pc02") == ["NTNX", "Prism Central"]  # given under its new name
    assert admin.delete("/api/names/cat/items/NTNX").status_code == 409  # in use, on components too
    made(admin.delete("/api/names/cat/items/NTNX?everywhere=true"))
    comp(admin, "pc03", "Prism Central")
    assert tags_of(admin, "pc01", "pc02", "pc03") == [["Prism Central"]] * 3 and "NTNX" not in admin.state()["names"]["cat"]["items"]
    assert any("Category deleted NTNX taken off 1 server, 2 components" in x for x in audit())
    made(admin.put("/api/names/cat/items", json={"name": "Nutanix", "main": "Platforms"}))  # made again by hand: given again to what comes
    comp(admin, "pc04", "Prism Central")
    assert tags_of(admin, "pc04") == ["Nutanix", "Prism Central"] and tags_of(admin, "pc03") == ["Prism Central"]


@pytest.mark.parametrize("kind,storage,want", [("VMware cluster", "Nutanix (AOS)", ["Nutanix", "ESXi"]), ("VMware cluster", "vSAN", ["ESXi"]), ("Kubernetes", "", []), ("Node", "", [])])
def test_a_vmware_cluster_on_aos(kind, storage, want):
    cl = Element(id="x", name="x", kind=kind, meta={"vcsrc": {"storage": storage}})
    assert tags.wanted(cl, None) == want
    assert tags.wanted(Element(id="y", name="y", kind="ESXi host", meta={}), cl) == (want or ["ESXi"])
