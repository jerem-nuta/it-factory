"""2.5c: what has no place is in Alien world on the map (Jerem, 18 December 18:04: "for the world (map) , if not assigned create and add a component
in "alien world" as default"). Nothing is saved: it leaves as soon as it has a place. The lab is the one of 2.3c."""

from conftest import sql
from itfactory import companymap
from test_2_3c_map import lab, place_ids, places_body


def world(b):
    r = b.get("/api/map/world")
    assert r.status_code == 200, r.text
    return {x["name"]: x for x in r.json()["regions"]}


def site(b, sid="alien-site", view="logical"):
    return b.get(f"/api/map/site?id={sid}&view={view}").json()


def test_everything_with_no_place_is_there(admin):
    ids = lab()
    w = world(admin)
    assert list(w) == ["Paris", "Alien world"]  # the last region
    a = w["Alien world"]
    assert (a["alien"], a["clusters"], a["others"], a["id"]) == (True, 1, 6, "alien")
    # the cluster first, then the others by name (2.5d: what manages the clusters before them); a node is in its cluster, whatever place that one has
    assert [x["name"] for x in a["some"]] == ["vort", "core-1", "dns-1", "fw-edge", "secret-db", "shop", "tor-a"]
    s = site(admin)
    assert s["site"]["name"] == "Alien world" and s["site"]["type"] == "No place yet" and [p["name"] for p in s["site"]["path"]] == ["Alien world"]
    assert {b["name"] for t in s["tiers"] for b in t["boxes"]} == {"vort", "core-1", "dns-1", "fw-edge", "secret-db", "shop", "tor-a"}
    assert site(admin, view="physical")["notInRack"] and admin.get("/api/map/region?id=alien").json()["sites"][0]["name"] == "Alien world"
    # Go to and Focus name it
    assert any(h["ref"] == "p:alien-site" for h in admin.get("/api/map/find?q=alien").json()["hits"])
    f = admin.get(f"/api/map/focus?ref=c:{ids['vort']}").json()
    assert [x["name"] for x in f["above"]] == ["Alien world"]


def test_it_leaves_with_a_place_and_the_region_goes_with_the_last_one(admin):
    ids = lab()
    assert admin.put("/api/places", json=places_body(ids)).status_code == 200
    p = place_ids(admin)
    rows = [{"id": ids[n], "place": p["DC1"]} for n in ("pc-1", "anna", "tor-a", "core-1", "fw-edge", "shop", "secret-db", "dns-1")]
    assert admin.put("/api/places/where", json={"rows": rows}).status_code == 200
    w = world(admin)
    assert list(w) == ["EMEA", "Americas", "Alien world"] and [x["name"] for x in w["Alien world"]["some"]] == ["vort"]
    assert admin.put("/api/places/where", json={"rows": [{"id": ids["vort"], "place": p["DC2"]}]}).status_code == 200
    assert list(world(admin)) == ["EMEA", "Americas"] and site(admin).get("missing") is not True
    assert sql("select count(*) from place where name = 'Alien world'") == [(0,)]
    assert admin.post("/api/components", json={"name": "new-box", "kind": "Server"}).status_code == 200  # a new component: there at once
    assert [x["name"] for x in world(admin)["Alien world"]["some"]] == ["new-box"]


def test_a_user_sees_there_only_what_is_theirs(admin, carol, user):
    ids = lab()
    sql("update element set meta = meta - 'pc' where name = 'anna'")  # the cluster of carol's VM has no place any more
    a = world(carol)["Alien world"]
    assert [x["name"] for x in a["some"]] == ["anna", "shop"] and a["sites"][0]["vms"] == 2  # her VM's cluster, her team's application
    names = {b["name"] for t in site(carol)["tiers"] for b in t["boxes"]}
    assert "secret-db" not in names and "core-1" not in names and "shop" in names
    sql("delete from setting where key like 'vms:%'")
    assert world(user) == {} and "not on the map" in site(user)["error"]
    assert ids["anna"]


def test_the_other_pages_still_say_no_site(admin):
    """Storage and Backup group by site: Alien world is a name of the map only."""
    lab()
    for path in ("/api/storage", "/api/backups"):
        r = admin.get(path)
        assert r.status_code == 200, path
        assert "lien world" not in r.text, path
    assert companymap.ALIEN_SITE == "alien-site"
