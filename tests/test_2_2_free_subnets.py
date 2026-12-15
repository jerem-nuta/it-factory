"""2.2: Ask for a subnet. Subnets are handed out only from the free ones; a stretched one only for a stretched demand.

People choose a region, then the clusters of that region; the team gets the free subnets that fit, the smallest first."""

from conftest import DIR, audit, sql

RIGHTS = {f"{DIR}|Admins": "Admin", f"{DIR}|Users": "User", f"{DIR}|Network": "Manager"}  # Carol: user, manager, Network team


def lab(admin):
    """Two Prism Centrals with a region each, one without, and their clusters."""
    ids = {}
    for pc, region in (("pc-paris-1", "Paris · DC1"), ("pc-paris-2", "Paris · DC2"), ("pc-lyon", "")):
        x = admin.post("/api/components", json={"name": pc, "kind": "Prism Central", "ips": []}).json()["id"]
        if region:
            assert admin.put(f"/api/components/{x}", json={"name": pc, "kind": "Prism Central", "fqdns": [], "ips": [], "region": region}).status_code == 200
        ids[pc] = x
    for cl, pc in (("anna", "pc-paris-1"), ("bran", "pc-paris-1"), ("vortirgen", "pc-paris-2"), ("angharad", "pc-paris-2"), ("morgan", "pc-lyon")):
        x = admin.post("/api/components", json={"name": cl, "kind": "AHV cluster", "ips": []}).json()["id"]
        assert admin.put(f"/api/components/{x}", json={"name": cl, "kind": "AHV cluster", "fqdns": [], "ips": [], "pc": ids[pc]}).status_code == 200
        ids[cl] = x
    return ids


def subnet(admin, name, cidr, vlan, els=(), envs=("Production",)):
    r = admin.post("/api/subnets", json={"name": name, "cidr": cidr, "gw": cidr.rsplit(".", 1)[0] + "." + str(int(cidr.split("/")[0].rsplit(".", 1)[1]) + 1),
                                          "vlan": vlan, "envs": list(envs), "els": list(els)})
    assert r.status_code == 200, r.text
    return next(x["id"] for x in admin.state()["subnets"] if x["name"] == name)


def sub(b, sid):
    return next(x for x in b.state()["subnets"] if x["id"] == sid)


def stretch(admin, sid, ids, a=("anna", "bran"), b=("vortirgen", "angharad"), how="fvn"):
    return admin.put(f"/api/subnets/{sid}/stretch", json={"on": True, "how": how, "sites": [{"region": "Paris · DC1", "cls": [ids[x] for x in a]},
                                                                                                {"region": "Paris · DC2", "cls": [ids[x] for x in b]}]})


def team(admin):
    r = admin.post("/api/teams", json={"name": "Network team", "groups": [f"{DIR}|Network"]})
    assert r.status_code == 200, r.text
    return r.json()["id"]


ANSWERS = {"what": "Billing, front end", "n": 40, "fw": [{"to": "dc01.lab.test", "port": 636, "proto": "TCP"}],
           "why": "The billing front end must keep running if one site stops."}


def ask_stretched(user, ids, a=("anna",), b=("vortirgen",), n=40):
    return user.post("/api/subnet-requests", json={"env": "Production", "st": True, "ip": "pool", "answers": {**ANSWERS, "n": n},
                                                   "sites": [{"region": "Paris · DC1", "cls": [ids[x] for x in a]}, {"region": "Paris · DC2", "cls": [ids[x] for x in b]}]})


def test_regions_come_from_the_prism_centrals(admin, user):
    ids = lab(admin)
    regions = {r["name"]: [c["name"] for c in r["clusters"]] for r in user.state()["dem"]["subnetAsk"]["regions"]}
    assert regions == {"Paris · DC1": ["anna", "bran"], "Paris · DC2": ["angharad", "vortirgen"], "Without a region": ["morgan"]}
    assert list(regions)[-1] == "Without a region"
    assert ids


def test_admins_mark_subnets_free_and_define_stretched_ones(admin, user):
    ids = lab(admin)
    a = subnet(admin, "free-612", "10.68.66.0/26", "612")
    b = subnet(admin, "used-630", "10.68.68.0/24", "630", els=[ids["anna"]])
    assert user.put("/api/free-subnets", json={"ids": [a], "free": True}).status_code == 403
    r = admin.put(f"/api/subnets/{b}/ips", json={"ip": "10.68.68.20", "host": "erp-db", "fqdn": "", "fn": "Database"})
    assert r.status_code == 200, r.text
    r = admin.put("/api/free-subnets", json={"ids": [a, b], "free": True})
    assert r.status_code == 409 and "1 address is taken" in r.json()["error"]
    assert admin.put("/api/free-subnets", json={"ids": [a], "free": True}).status_code == 200
    x = sub(admin, a)
    assert x["free"] and x["freeAt"] and x["room"] == 61 and not x["stretch"]["on"]
    # nobody takes an address in a free subnet: it waits to be given
    r = user.put(f"/api/subnets/{a}/ips", json={"ip": "10.68.66.10", "host": "web01", "fqdn": "", "fn": "Web"})
    assert r.status_code == 409 and "is free" in r.json()["error"]
    # stretched: two regions, clusters of each
    bad = admin.put(f"/api/subnets/{a}/stretch", json={"on": True, "sites": [{"region": "Paris · DC1", "cls": [ids["anna"]]}, {"region": "Paris · DC1", "cls": [ids["bran"]]}]})
    assert bad.status_code == 400 and "two different regions" in bad.json()["error"]
    bad = stretch(admin, a, ids, a=("anna", "vortirgen"))
    assert bad.status_code == 400 and "vortirgen is not in Paris · DC1" in bad.json()["error"]
    assert stretch(admin, a, ids).status_code == 200
    x = sub(admin, a)
    assert x["stretch"]["on"] and x["stretch"]["sites"][1]["names"] == ["vortirgen", "angharad"] and "Flow Virtual" in x["stretch"]["howText"]
    assert [c["ok"] for c in x["checks"]] == [True, True]  # no underlay yet: nothing about BGP
    assert admin.put("/api/underlay", json={"tep": "10.50.0.0/24", "excl": "10.68.66.0/24, 10.100.10.0/24"}).status_code == 200
    assert {c["text"]: c["ok"] for c in sub(admin, a)["checks"]}["Kept out of BGP in the underlay (VPCs and overlay)"]
    assert admin.put(f"/api/subnets/{a}/stretch", json={"on": False}).status_code == 200 and not sub(admin, a)["stretch"]["on"]
    acts = "\n".join(audit())
    assert "Subnets marked free free-612" in acts and "Subnet stretched free-612 Paris · DC1 and Paris · DC2" in acts


def test_a_person_asks_and_the_team_gives_the_smallest_free_subnet_that_fits(admin, user, carol):
    ids = lab(admin)
    assert admin.put("/api/rights", json={"map": RIGHTS}).status_code == 200
    tid = team(admin)
    s612 = subnet(admin, "s612", "10.68.66.0/26", "612")
    s613 = subnet(admin, "s613", "10.68.66.64/26", "613")
    s620 = subnet(admin, "s620", "10.68.67.0/24", "620")
    s640 = subnet(admin, "s640", "10.68.70.0/27", "640", els=[ids["anna"], ids["bran"]])
    s655 = subnet(admin, "s655", "10.68.72.0/23", "655", els=[ids["vortirgen"], ids["anna"]])  # one site, big enough, reaches both: never for a stretched demand
    for x in (s612, s620):
        assert stretch(admin, x, ids).status_code == 200
    assert stretch(admin, s613, ids, a=("bran",), b=("angharad",)).status_code == 200  # does not reach anna
    assert admin.put("/api/free-subnets", json={"ids": [s612, s613, s620, s640, s655], "free": True}).status_code == 200

    assert ask_stretched(user, ids).status_code == 404  # not offered yet
    assert admin.put("/api/subnet-ask", json={"on": True, "approve": True, "team": tid, "time": "2 working days"}).status_code == 200
    view = user.state()["dem"]["subnetAsk"]
    assert view["on"] and view["teamName"] == "Network team" and len(view["free"]) == 5 and "cidr" not in view["free"][0]
    r = user.post("/api/subnet-requests", json={"env": "Production", "st": True, "ip": "pool", "answers": ANSWERS,
                                                "sites": [{"region": "Paris · DC1", "cls": [ids["anna"]]}]})
    assert r.status_code == 400 and "two sites" in r.json()["error"]
    r = user.post("/api/subnet-requests", json={"env": "Production", "st": False, "ip": "pool", "answers": ANSWERS,
                                                "sites": [{"region": "Paris · DC1", "cls": [ids["vortirgen"]]}]})
    assert r.status_code == 400 and "clusters of Paris · DC1 only" in r.json()["error"]
    r = ask_stretched(user, ids)
    assert r.status_code == 200, r.text
    did, num = r.json()["id"], r.json()["num"]
    assert r.json()["fit"] == 2  # s612 and s620; s613 does not reach anna, s655 is not stretched
    d = next(x for x in user.state()["dem"]["list"] if x["id"] == did)
    shown = {a["label"]: a["show"] for a in d["answers"]}
    assert shown["Site 1"] == "Paris · DC1: anna" and shown["Site 2"] == "Paris · DC2: vortirgen" and shown["Where it must work"] == "Stretched across two sites"
    assert d["st"] == "wait" and d["ask"]["n"] == 40 and d["form"] == "Ask for a subnet"
    assert user.get(f"/api/demands/{did}/subnets").status_code == 403  # the person who asked does not choose

    assert carol.post(f"/api/demands/{did}/approve").status_code == 200
    got = carol.get(f"/api/demands/{did}/subnets").json()
    assert [x["name"] for x in got["fits"]] == ["s612", "s620"] and got["fits"][0]["best"] and got["need"] == 48
    assert {x["name"] for x in got["others"]} == {"s613", "s640", "s655"}
    r = carol.post(f"/api/demands/{did}/subnet", json={"subnet": s655, "name": "billing-front"})
    assert r.status_code == 409 and "Choose it by hand" in r.json()["error"]
    r = carol.post(f"/api/demands/{did}/subnet", json={"subnet": s612, "name": "billing-front", "owner": "asker"})
    assert r.status_code == 200, r.text
    x = sub(admin, s612)
    assert not x["free"] and x["name"] == "billing-front" and x["given"]["num"] == num and x["given"]["to"] == "Bob User"
    assert x["who"] == "user" and x["user"] == "bob@lab.test" and x["right"] == "manage" and ids["vortirgen"] in x["els"]
    d = next(x for x in user.state()["dem"]["list"] if x["id"] == did)
    assert d["st"] == "done" and "VLAN 612, 10.68.66.0/26, gateway 10.68.66.1" in d["reason"] and not d["ask"]["given"]["byHand"]
    assert next(x for x in user.state()["subnets"] if x["id"] == s612)["my"] == "manage"  # Bob now manages it
    r = carol.post(f"/api/demands/{did}/subnet", json={"subnet": s620, "name": "again"})
    assert r.status_code == 409  # the demand is done
    acts = "\n".join(audit())
    assert f"Subnet given billing-front 10.68.66.0/26 for {num}" in acts and "IT demand done" in acts


def test_a_one_site_demand_never_gets_a_stretched_subnet_proposed(admin, user, carol):
    ids = lab(admin)
    assert admin.put("/api/rights", json={"map": RIGHTS}).status_code == 200
    tid = team(admin)
    st = subnet(admin, "st", "10.68.66.0/26", "612")
    one = subnet(admin, "one", "10.68.70.0/26", "641", els=[ids["anna"]])
    assert stretch(admin, st, ids).status_code == 200
    assert admin.put("/api/free-subnets", json={"ids": [st, one], "free": True}).status_code == 200
    assert admin.put("/api/subnet-ask", json={"on": True, "approve": False, "team": tid}).status_code == 200
    r = user.post("/api/subnet-requests", json={"env": "Production", "st": False, "ip": "fixed", "answers": {**ANSWERS, "n": 20},
                                                "sites": [{"region": "Paris · DC1", "cls": [ids["anna"]]}]})
    assert r.status_code == 200 and r.json()["fit"] == 1
    did = r.json()["id"]
    got = carol.get(f"/api/demands/{did}/subnets").json()
    assert [x["name"] for x in got["fits"]] == ["one"] and [x["name"] for x in got["others"]] == ["st"]
    r = carol.post(f"/api/demands/{did}/subnet", json={"subnet": st, "name": "by-hand", "owner": "team", "byHand": True})
    assert r.status_code == 200, r.text
    x = sub(admin, st)
    assert x["who"] == "group" and x["groups"] == [f"{DIR}|Network"]
    assert "chosen by hand" in next(d for d in user.state()["dem"]["list"] if d["id"] == did)["reason"]


def test_release_and_what_looks_free(admin, user):
    ids = lab(admin)
    a = subnet(admin, "a", "10.68.71.0/27", "645", els=[ids["anna"]])
    b = subnet(admin, "b", "10.68.71.32/27", "646", els=[ids["anna"]])
    c = subnet(admin, "c", "10.68.71.64/27", "647")
    sql("UPDATE subnet SET scan = CAST(:s AS jsonb) WHERE name IN ('a', 'b')", s='{"at": "2026-12-14T10:00:00", "results": []}')
    sql("INSERT INTO setting (key, value) VALUES ('vms:x', CAST(:v AS jsonb))", v='{"vms": [{"n": "web", "ips": ["10.68.71.40"], "subs": []}]}')
    got = admin.get("/api/free-subnets/suggest").json()
    assert [x["name"] for x in got["list"]] == ["a"] and "nothing answered the scan of 2026-12-14" in got["list"][0]["why"] and got["unscanned"] == 1
    assert user.get("/api/free-subnets/suggest").status_code == 403
    # release: back to free, owner back to everyone; not while an address is taken or a VM uses it
    sql("UPDATE subnet SET given = CAST(:g AS jsonb), who = 'group', groups = CAST(:gr AS jsonb), \"right\" = 'manage' WHERE name = 'a'",
        g='{"num": "DEM-0007", "to": "Bob User"}', gr=f'["{DIR}|Network"]')
    assert admin.put(f"/api/subnets/{a}/ips", json={"ip": "10.68.71.5", "host": "web02", "fqdn": "", "fn": "Web"}).status_code == 200
    r = admin.post(f"/api/subnets/{a}/release")
    assert r.status_code == 409 and "1 address taken" in r.json()["error"]
    assert admin.delete(f"/api/subnets/{a}/ips/10.68.71.5").status_code == 200
    assert user.post(f"/api/subnets/{a}/release").status_code == 403
    assert admin.post(f"/api/subnets/{a}/release").status_code == 200
    x = sub(admin, a)
    assert x["free"] and x["who"] == "all" and not x["given"] and x["name"] == "a"
    r = admin.post(f"/api/subnets/{b}/release")
    assert r.status_code == 409 and "VMs in Prism use it" in r.json()["error"]
    assert c and "Subnet released a given by DEM-0007" in "\n".join(audit())
