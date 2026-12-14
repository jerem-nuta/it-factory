"""2.0d: switch fabrics. Two switches or more that work as one (a top-of-rack pair), with the switches as its parts."""

from conftest import audit


def comp(admin, name, kind="Switch", ip=""):
    r = admin.post("/api/components", json={"name": name, "kind": kind, "ips": [ip] if ip else []})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def el(b, name):
    return next((x for x in b.state()["elements"] if x["name"] == name), None)


def test_a_fabric_holds_its_switches(admin, user):
    a, b = comp(admin, "ecx-r1r3-tor-sw1", ip="10.68.0.131"), comp(admin, "ecx-r1r3-tor-sw2", ip="10.68.0.132")
    body = {"name": "ecx-r1r3-tor", "mode": "MLAG", "switches": [a, b], "desc": "Top of rack, rack 3"}
    assert user.post("/api/fabrics", json=body).status_code == 403
    r = admin.post("/api/fabrics", json=body)
    assert r.status_code == 200, r.text
    f = el(user, "ecx-r1r3-tor")
    assert f["kind"] == "Switch fabric" and f["meta"]["fabric"] == {"mode": "MLAG"}
    assert el(user, "ecx-r1r3-tor-sw1")["part"] == f["id"] and el(user, "ecx-r1r3-tor-sw2")["part"] == f["id"]
    g = next(d for d in f["deps"] if d.get("ids"))
    assert sorted(g["ids"]) == sorted([a, b]) and g["need"] == 1
    assert "Switch fabric" in admin.state()["names"]["type"]["items"] and admin.state()["names"]["type"]["map"]["Switch fabric"] == "Network"
    assert any("Switch fabric created ecx-r1r3-tor MLAG: ecx-r1r3-tor-sw1, ecx-r1r3-tor-sw2" in x for x in audit())


def test_what_a_fabric_refuses(admin):
    a, b, c = comp(admin, "sw-a"), comp(admin, "sw-b"), comp(admin, "sw-c")
    fw = comp(admin, "fw-1", kind="Firewall")
    def err(body, code=400):
        r = admin.post("/api/fabrics", json={"mode": "MLAG", "desc": "", **body})
        assert r.status_code == code, r.text
        return r.json()["error"]
    assert err({"name": "pair", "switches": [a]}) == "A fabric has two switches or more."
    assert err({"name": "pair", "switches": [a, fw]}) == "fw-1 is a Firewall, not a switch."
    assert err({"name": "sw-c", "switches": [a, b]}, 409) == "Another component is already called sw-c."
    assert err({"name": "pair", "switches": [a, b], "mode": "LACP"}).startswith("Choose how the switches work together")
    assert admin.post("/api/fabrics", json={"name": "pair", "switches": [a, b]}).status_code == 200
    assert err({"name": "pair2", "switches": [b, c]}, 409) == "sw-b is already part of pair. Take it out there first."


def test_change_and_delete_a_fabric(admin):
    a, b, c = comp(admin, "sw-a"), comp(admin, "sw-b"), comp(admin, "sw-c")
    fid = admin.post("/api/fabrics", json={"name": "pair", "switches": [a, b]}).json()["id"]
    r = admin.put(f"/api/fabrics/{fid}", json={"name": "rack1-tor", "mode": "vPC", "switches": [a, c]})
    assert r.status_code == 200, r.text
    assert not el(admin, "sw-b")["part"] and el(admin, "sw-c")["part"] == fid and el(admin, "rack1-tor")["meta"]["fabric"]["mode"] == "vPC"
    assert any("Switch fabric changed rack1-tor sw-b taken out; sw-c added; renamed from pair; MLAG → vPC" in x for x in audit())
    assert admin.delete(f"/api/components/{fid}").status_code == 200
    assert not el(admin, "sw-a")["part"] and not el(admin, "sw-c")["part"] and el(admin, "rack1-tor") is None


def test_a_saved_tree_gets_the_type(admin):
    assert admin.put("/api/names/tree", json={"folders": [{"id": "net", "name": "Network", "types": ["Switch"]}]}).status_code == 200
    a, b = comp(admin, "sw-a"), comp(admin, "sw-b")
    admin.post("/api/fabrics", json={"name": "pair", "switches": [a, b]})
    assert admin.state()["tree"]["folders"][0]["types"] == ["Switch fabric", "Switch"]
