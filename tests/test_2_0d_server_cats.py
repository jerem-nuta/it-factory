"""2.0d: a category taken off a server in Environments, and the activity says which."""

from conftest import audit


def test_a_category_comes_off_a_server(admin, user):
    r = admin.post("/api/servers", json={"f": "web01.myhomelab.local", "ip": "10.68.40.71", "env": admin.state()["envNames"][0], "cats": ["Web", "Linux"]})
    assert r.status_code == 200, r.text
    sid = r.json()["id"]
    srv = next(x for x in admin.state()["servers"] if x["id"] == sid)
    body = {"f": srv["f"], "ip": srv["ip"], "env": srv["env"], "cats": ["Linux"]}
    assert user.put(f"/api/servers/{sid}", json=body).status_code == 403
    r = admin.put(f"/api/servers/{sid}", json=body)
    assert r.status_code == 200, r.text
    assert next(x for x in admin.state()["servers"] if x["id"] == sid)["cats"] == ["Linux"]
    assert any(x.endswith("categories removed: Web") and "web01.myhomelab.local" in x for x in audit())
    r = admin.put(f"/api/servers/{sid}", json={**body, "cats": ["Linux", "Prod"]})
    assert any(x.endswith("categories added: Prod") for x in audit())


def test_a_category_in_use_is_deleted_everywhere(admin, user):
    env = admin.state()["envNames"][0]
    sid = admin.post("/api/servers", json={"f": "db01.myhomelab.local", "ip": "10.68.40.72", "env": env, "cats": ["Old", "Linux"]}).json()["id"]
    assert admin.delete("/api/names/cat/items/Old").status_code == 409
    assert user.delete("/api/names/cat/items/Old?everywhere=true").status_code == 403
    r = admin.delete("/api/names/cat/items/Old?everywhere=true")
    assert r.status_code == 200, r.text
    assert next(x for x in admin.state()["servers"] if x["id"] == sid)["cats"] == ["Linux"]
    assert any("Category deleted Old taken off 1 server" in x for x in audit())
    assert admin.delete("/api/names/cat/items/Old?everywhere=true").status_code == 404
    # a component type in use stays: each component needs one
    admin.post("/api/components", json={"name": "fw-a", "kind": "Firewall"})
    assert admin.delete("/api/names/type/items/Firewall?everywhere=true").status_code == 409
