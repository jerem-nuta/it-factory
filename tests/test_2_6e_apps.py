"""2.6e: the menus of Applications (Jerem, 21 December 2026, 18:32: "update the menu with an entry with applications ndb, nkp and others
catégories mask or not based on the profile on customer view"; 19:45: "Yes objects files, any new addons, nai")."""

from conftest import DIR

from itfactory import db
from itfactory.tables import Element


def lines(admin, group, **levels):
    r = admin.put("/api/menus", json={"lines": {f"{DIR}|{group.lower()}": levels}})
    assert r.status_code == 200, r.text


def add(name, kind, part="", **meta):
    with db.session() as s:
        e = Element(name=name, kind=kind, part=part or None, meta=meta, env="Staging")
        s.add(e)
        s.commit()
        return e.id


def test_the_new_menus_start_hidden_and_are_given_by_group(admin, user):
    m = user.state()["menus"]["mine"]
    assert m["databases"] == m["apps"] == "sees" and m["kubernetes"] == m["objects"] == m["files"] == m["ai"] == "hidden"
    assert user.get("/api/apps/kubernetes").status_code == 403 and user.get("/api/apps/databases").status_code == 200
    assert admin.get("/api/apps/ai").status_code == 200  # admins see everything
    lines(admin, "Users", kubernetes="sees", objects="sees")
    m = user.state()["menus"]["mine"]
    assert m["kubernetes"] == m["objects"] == "sees" and m["files"] == "hidden"
    assert user.get("/api/apps/kubernetes").status_code == 200 and user.get("/api/apps/files").status_code == 403
    keys = [x["key"] for x in admin.state()["menus"]["menus"] if x["group"] == "Applications"]
    assert keys == ["databases", "kubernetes", "objects", "files", "ai", "apps", "devops", "library"]
    assert admin.get("/api/apps/nothing").status_code == 404


def test_what_each_list_holds(admin):
    pc = add("pc-b", "Prism Central", vers=[{"product": "Objects", "version": "5.4"}, {"product": "File Server", "version": "5.3.0.2"},
                                             {"product": "Files", "version": "5.4"}, {"product": "Nutanix Enterprise AI", "version": "2.9"}, {"product": "AOS", "version": "7.6"}])
    mgmt = add("nkp-mgmt", "Kubernetes", nkp=True, vers=[{"product": "Kubernetes", "version": "1.33"}])
    add("nkp-prod", "Kubernetes", part=mgmt, nkp=True)
    add("s3-store", "Object store")
    rows = lambda k: admin.get(f"/api/apps/{k}").json()["rows"]  # noqa: E731
    assert [(r["product"], r["version"], r["on"]) for r in rows("objects")] == [("Object store", "", ""), ("Objects", "5.4", "pc-b")]
    assert [(r["product"], r["version"]) for r in rows("files")] == [("File Server", "5.3.0.2"), ("Files", "5.4")]
    assert [(r["product"], r["version"]) for r in rows("ai")] == [("Nutanix Enterprise AI", "2.9")]
    k = {r["name"]: r for r in rows("kubernetes")}
    assert k["nkp-mgmt"]["manages"] == ["nkp-prod"] and k["nkp-mgmt"]["version"] == "1.33" and k["nkp-mgmt"]["nkp"] and k["nkp-prod"]["on"] == "nkp-mgmt"
    assert admin.get("/api/apps/ai").json()["until"] == "a later version" and admin.get("/api/apps/objects").json()["until"] == "" and admin.get("/api/apps/kubernetes").json()["until"] == ""
    assert pc
