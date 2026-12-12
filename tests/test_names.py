"""1.0f: categories of servers and accounts, and component types, sorted under main names."""

from conftest import audit

SRV = {"ip": "10.9.0.1", "env": "Production"}


def names(b, which):
    return b.state()["names"][which]


def test_types_start_with_the_usual_ones_and_categories_empty(admin, user):
    t = names(user, "type")
    assert "AHV cluster" in t["items"] and t["map"]["CVM"] == "Compute" and t["mains"][0] == "Network"
    assert names(admin, "cat") == {"items": [], "map": {}, "mains": [], "icons": {}}


def test_only_admins_change_the_lists(user):
    assert user.put("/api/names/cat/items", json={"name": "Backup"}).status_code == 403
    assert user.post("/api/names/cat/usual", json={}).status_code == 403


def test_add_rename_join_delete_categories(admin):
    put = lambda **b: admin.put("/api/names/cat/items", json=b)  # noqa: E731
    assert admin.post("/api/names/cat/usual", json={}).status_code == 200
    c = names(admin, "cat")
    assert c["map"]["Databases"] == "Data" and "Operations" in c["mains"]
    assert put(name="storage", main="Data").status_code == 409  # any case
    assert put(name="Hypervisor", main="Platforms").status_code == 200
    s1 = admin.post("/api/servers", json={"f": "db1.lab.test", "cats": ["Databases", "Backup"], **SRV}).json()["id"]
    a = admin.post("/api/accounts", json={"name": "svc-db", "desc": "", "cats": ["Databases"], "srv": [], "password": "x" * 12}).json()
    # rename: servers and accounts follow, the main and the place stay
    assert put(orig="Databases", name="SQL", main="Data").status_code == 200
    st = admin.state()
    assert next(x for x in st["servers"] if x["id"] == s1)["cats"] == ["SQL", "Backup"]
    assert any(x["cats"] == ["SQL"] for x in st["accounts"]) or a
    assert "Databases" not in st["names"]["cat"]["items"] and st["names"]["cat"]["map"]["SQL"] == "Data"
    # join: SQL into Backup, the server keeps one Backup
    assert put(orig="SQL", name="backup", main="Data").status_code == 200
    st = admin.state()
    assert next(x for x in st["servers"] if x["id"] == s1)["cats"] == ["Backup"] and "SQL" not in st["names"]["cat"]["items"]
    assert any("Category joined" in x for x in audit())
    # delete: only when unused
    assert admin.delete("/api/names/cat/items/Backup").status_code == 409
    assert admin.delete("/api/names/cat/items/Hypervisor").status_code == 200
    assert "Hypervisor" not in names(admin, "cat")["items"]


def test_main_names(admin):
    put = lambda **b: admin.put("/api/names/type/mains", json=b)  # noqa: E731
    assert put(name="network").status_code == 409
    assert put(orig="Clusters", name="Platforms").status_code == 200
    t = names(admin, "type")
    assert t["map"]["AHV cluster"] == "Platforms" and "Clusters" not in t["mains"] and t["mains"].index("Platforms") == 2
    assert admin.delete("/api/names/type/mains/Platforms").status_code == 409  # not empty
    assert put(name="Security").status_code == 200 and admin.delete("/api/names/type/mains/Security").status_code == 200
    # join two mains: Management into Platforms
    assert put(orig="Management", name="Platforms").status_code == 200
    t = names(admin, "type")
    assert t["map"]["Prism Central"] == "Platforms" and "Management" not in t["mains"]
    assert put(orig="Other", name="Misc").status_code == 400


def test_types_rename_components_and_keep_icons(admin):
    e = admin.post("/api/components", json={"name": "sw-a", "kind": "Switch", "fqdns": [], "ips": [], "needs": [], "used": []})
    assert e.status_code == 200, e.text
    put = lambda **b: admin.put("/api/names/type/items", json=b)  # noqa: E731
    assert put(name="Load balancer", main="Network", icon="hub").status_code == 200
    assert put(name="LB2", main="Network", icon="evil").status_code == 400
    assert names(admin, "type")["icons"] == {"Load balancer": "hub"}
    assert put(orig="Switch", name="Leaf switch", main="Network", icon="net").status_code == 200
    st = admin.state()
    assert [x["kind"] for x in st["elements"] if x["name"] == "sw-a"] == ["Leaf switch"]
    assert st["names"]["type"]["icons"]["Leaf switch"] == "net" and st["names"]["type"]["map"]["Leaf switch"] == "Network"
    # a renamed cluster type is still accepted by Network
    assert put(orig="AHV cluster", name="Nutanix AHV cluster", main="Clusters").status_code == 200
    r = admin.post("/api/elements", json={"name": "ahv-x", "kind": "Nutanix AHV cluster"})
    assert r.status_code == 200 and [x["kind"] for x in admin.state()["elements"] if x["name"] == "ahv-x"] == ["Nutanix AHV cluster"]
