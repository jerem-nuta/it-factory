"""2.0b: the folders of the Components tree. Admins arrange them; everyone reads them; types follow a rename."""

from conftest import audit


def folders(state):
    return state["tree"]["folders"]


def test_the_usual_folders_until_an_admin_saves(admin, user):
    t = user.state()["tree"]
    assert not t["saved"] and t["folders"] == t["usual"]
    names = {f["id"]: f for f in t["folders"]}
    # 2.5e: the clusters are in the folder of their Prism Central, and sit under it
    assert names["pc"]["parent"] == "" and names["pc"]["types"] == ["Prism Central", "Nutanix Central", "AHV cluster", "Nutanix ESXi cluster", "Nutanix Hyper-V cluster"]
    assert t["views"]["PostgreSQL"] == t["views"]["Application"] == "application" and "Prism Central" not in t["views"]
    assert names["db-pg"]["parent"] == "db" and names["db-pg"]["types"] == ["PostgreSQL"]
    ids = [f["id"] for f in t["folders"]]
    assert all(ids.index(f["parent"]) < ids.index(f["id"]) for f in t["folders"] if f["parent"])  # a parent comes first


def test_an_admin_saves_folders_and_new_types_join(admin, user):
    body = {"folders": [
        {"id": "nx", "name": " Nutanix ", "types": []},
        {"id": "nx-pe", "name": "Prism Element", "parent": "nx", "types": ["ahv cluster"]},  # the case of the known type wins
        {"id": "db", "name": "Database", "types": []},
        {"id": "db-pg", "name": "PostgreSQL", "parent": "db", "types": ["PostgreSQL", "Patroni cluster"]},
    ]}
    assert user.put("/api/names/tree", json=body).status_code == 403
    r = admin.put("/api/names/tree", json=body)
    assert r.status_code == 200, r.text
    t = user.state()["tree"]
    assert t["saved"] and [f["name"] for f in t["folders"]] == ["Nutanix", "Prism Element", "Database", "PostgreSQL"]
    assert folders(user.state())[1]["types"] == ["AHV cluster"]
    items = admin.state()["names"]["type"]["items"]
    assert "PostgreSQL" in items and "Patroni cluster" in items
    assert any("Components tree changed 4 folders New types: Patroni cluster" in x for x in audit())


def test_folders_are_checked(admin):
    def err(fs):
        r = admin.put("/api/names/tree", json={"folders": fs})
        assert r.status_code in (400, 409), r.text
        return r.json()["error"]
    assert err([{"id": "a", "name": "  "}]) == "Give every folder a name."
    assert "is missing" in err([{"id": "b", "name": "Child", "parent": "a"}])
    assert err([{"id": "a", "name": "A", "types": ["Node"]}, {"id": "b", "name": "B", "types": ["node"]}]) == \
        "Node is in two folders, A and B. A type sits in one folder: remove it from one of them."
    assert "in the same place" in err([{"id": "a", "name": "Same"}, {"id": "b", "name": "same"}])
    deep = [{"id": f"l{i}", "name": f"L{i}", "parent": f"l{i - 1}" if i else ""} for i in range(5)]
    assert err(deep) == "L4 is 5 folders deep. Keep at most 4 levels."
    assert err([{"id": "Bad id", "name": "X"}]).startswith("This value is not valid")
    assert admin.put("/api/names/tree", json={"folders": [{"id": "a", "name": "Same"}, {"id": "b", "name": "Same", "parent": "a"}]}).status_code == 200  # same name, other place


def test_a_renamed_or_deleted_type_follows_in_the_folders(admin):
    assert admin.put("/api/names/tree", json={"folders": [{"id": "pe", "name": "Prism Element", "types": ["AHV cluster", "Lab type"]}]}).status_code == 200
    assert admin.put("/api/names/type/items", json={"orig": "AHV cluster", "name": "Nutanix AHV cluster", "main": "Clusters"}).status_code == 200
    assert folders(admin.state())[0]["types"] == ["Nutanix AHV cluster", "Lab type"]
    assert admin.delete("/api/names/type/items/Lab type").status_code == 200
    assert folders(admin.state())[0]["types"] == ["Nutanix AHV cluster"]


def test_a_rename_in_the_usual_folders_saves_them(admin):
    assert admin.put("/api/names/type/items", json={"orig": "vCenter", "name": "VMware vCenter", "main": "Management"}).status_code == 200
    t = admin.state()["tree"]
    assert t["saved"] and next(f for f in t["folders"] if f["id"] == "vc")["types"] == ["VMware vCenter", "VMware cluster"]
