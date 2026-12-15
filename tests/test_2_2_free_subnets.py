"""2.2: Ask for a subnet. Subnets are handed out only from the free ones; a stretched one only for a stretched demand.

People choose a region, then the clusters of that region; the team gets the free subnets that fit, the smallest first."""

import pytest
from conftest import DIR, audit, sql
from itfactory import prismnet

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
    assert bad.status_code == 400 and "a different region for each" in bad.json()["error"]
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
    assert r.status_code == 400 and "two to four sites" in r.json()["error"]
    r = user.post("/api/subnet-requests", json={"env": "Production", "st": False, "ip": "pool", "answers": ANSWERS,
                                                "sites": [{"region": "Paris · DC1", "cls": [ids["vortirgen"]]}]})
    assert r.status_code == 400 and "clusters of Paris · DC1 only" in r.json()["error"]
    r = ask_stretched(user, ids)
    assert r.status_code == 200, r.text
    did, num = r.json()["id"], r.json()["num"]
    assert r.json()["fit"] == 2  # s612 and s620; s613 does not reach anna, s655 is not stretched
    d = next(x for x in user.state()["dem"]["list"] if x["id"] == did)
    shown = {a["label"]: a["show"] for a in d["answers"]}
    assert shown["Site 1"] == "Paris · DC1: anna" and shown["Site 2"] == "Paris · DC2: vortirgen" and shown["Where it must work"] == "Stretched across 2 sites"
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


# ---------- 2.2: stretched across three sites, and Give it and create it in Prism

def test_a_subnet_stretched_across_three_sites(admin, user, carol):
    ids = lab(admin)
    lyon = next(e for e in admin.state()["elements"] if e["name"] == "pc-lyon")
    assert admin.put(f"/api/components/{lyon['id']}", json={"name": "pc-lyon", "kind": "Prism Central", "fqdns": [], "ips": [], "region": "Lyon · witness"}).status_code == 200
    sid = subnet(admin, "s3", "10.68.66.0/26", "612")
    three = [{"region": "Paris · DC1", "cls": [ids["anna"]]}, {"region": "Paris · DC2", "cls": [ids["vortirgen"]]}, {"region": "Lyon · witness", "cls": [ids["morgan"]]}]
    assert admin.put(f"/api/subnets/{sid}/stretch", json={"on": True, "how": "fabric", "sites": three}).status_code == 200
    x = sub(admin, sid)
    assert [t["region"] for t in x["stretch"]["sites"]] == ["Paris · DC1", "Paris · DC2", "Lyon · witness"] and x["checks"][0]["text"] == "Reaches a cluster on each of its 3 sites"
    five = three + [{"region": "Without a region", "cls": []}, {"region": "x", "cls": []}]
    assert admin.put(f"/api/subnets/{sid}/stretch", json={"on": True, "sites": five}).status_code == 400  # four at most
    assert admin.put("/api/rights", json={"map": RIGHTS}).status_code == 200
    assert admin.put("/api/free-subnets", json={"ids": [sid], "free": True}).status_code == 200
    assert admin.put("/api/subnet-ask", json={"on": True, "approve": False, "team": team(admin)}).status_code == 200
    r = user.post("/api/subnet-requests", json={"env": "Production", "st": True, "ip": "pool", "answers": ANSWERS, "sites": three})
    assert r.status_code == 200 and r.json()["fit"] == 1
    d = next(x for x in user.state()["dem"]["list"] if x["id"] == r.json()["id"])
    assert {a["label"]: a["show"] for a in d["answers"]}["Site 3"] == "Lyon · witness: morgan"
    two = user.post("/api/subnet-requests", json={"env": "Production", "st": True, "ip": "pool", "answers": ANSWERS, "sites": three[:2]})
    assert two.json()["fit"] == 1  # the three-site subnet reaches both clusters: it fits a two-site demand too
    same = user.post("/api/subnet-requests", json={"env": "Production", "st": True, "ip": "pool", "answers": ANSWERS, "sites": [three[0], three[0]]})
    assert same.status_code == 400 and "region of its own" in same.json()["error"]


class FakePrism:
    """Prism Central as the v4 networking API answers: clusters by name, subnets by VLAN, a task for each creation."""

    def __init__(self, clusters, existing=(), busy=0, fail=False):
        self.clusters, self.subnets, self.busy, self.fail = clusters, list(existing), busy, fail
        self.posted, self.ids = [], []

    def __call__(self, c, method, url, auth, body=None, headers=None):
        path = url.split(":9440", 1)[1]
        assert auth._auth_header.startswith("Basic ")
        if path.startswith("/api/clustermgmt/v4.0/config/clusters"):
            name = path.split("name eq '")[1].rstrip("'")
            return 200, {"data": [{"name": name, "extId": "ext-" + name}] if name in self.clusters else []}, {}
        if method == "GET" and path.startswith("/api/networking/v4.0/config/subnets"):
            vlan = int(path.split("networkId eq ")[1].split("&")[0])
            return 200, {"data": [x for x in self.subnets if x["networkId"] == vlan]}, {}
        if method == "POST" and path == "/api/networking/v4.0/config/subnets":
            self.ids.append(headers["NTNX-Request-Id"])
            if self.busy:
                self.busy -= 1
                return 429, {}, {"Retry-After": "1"}
            self.posted.append(body)
            self.subnets.append({**body, "extId": "sub-" + body["clusterReference"]})
            return 202, {"data": {"extId": "task-" + body["clusterReference"]}}, {}
        if path.startswith("/api/prism/v4.0/config/tasks/"):
            if self.fail:
                return 200, {"data": {"status": "FAILED", "errorMessages": [{"message": "VLAN 612 is not on the uplinks of vs0"}]}}, {}
            ref = path.rsplit("task-", 1)[1]
            return 200, {"data": {"status": "SUCCEEDED", "entitiesAffected": [{"extId": "sub-" + ref, "rel": "networking:config:subnet"}]}}, {}
        raise AssertionError(path)


@pytest.fixture
def in_prism(admin, monkeypatch):
    monkeypatch.setattr(prismnet, "INLINE", True)
    monkeypatch.setattr(prismnet, "sleep", lambda s: None)
    ids = lab(admin)
    for pc, ip in (("pc-paris-1", "10.68.40.61"), ("pc-paris-2", "10.68.40.62")):
        sql("UPDATE element SET meta = coalesce(meta, '{}'::jsonb) || CAST(:m AS jsonb) WHERE name = :n", m=f'{{"prism": {{"url": "https://{ip}:9440"}}}}', n=pc)
    assert admin.put("/api/rights", json={"map": RIGHTS}).status_code == 200
    tid = team(admin)
    acc = admin.post("/api/accounts", json={"name": "svc-prism-net", "desc": "Creates subnets", "passwords": {"": "Net-Passw0rd-7"}}).json()["id"]
    sid = subnet(admin, "s612", "10.68.66.0/26", "612")
    assert stretch(admin, sid, ids).status_code == 200
    assert admin.put("/api/free-subnets", json={"ids": [sid], "free": True}).status_code == 200
    return {"ids": ids, "team": tid, "acc": acc, "sid": sid}


def asked(user, carol, ids, b=("vortirgen", "angharad")):
    r = ask_stretched(user, ids, b=b)
    assert r.status_code == 200, r.text
    did = r.json()["id"]
    assert carol.post(f"/api/demands/{did}/approve").status_code == 200
    return did


def test_give_it_and_create_it_in_prism_on_every_cluster(admin, user, carol, in_prism, monkeypatch):
    ids = in_prism["ids"]
    fake = FakePrism({"anna", "vortirgen", "angharad"}, existing=[{"name": "old-612", "networkId": 612, "clusterReference": "ext-angharad", "subnetType": "VLAN", "extId": "x"}], busy=1)
    monkeypatch.setattr(prismnet, "_http", fake)
    assert admin.put("/api/subnet-ask", json={"on": True, "approve": True, "team": in_prism["team"]}).status_code == 200
    did = asked(user, carol, ids)
    got = carol.get(f"/api/demands/{did}/subnets").json()
    assert [t["name"] for t in got["prism"]] == ["anna", "vortirgen", "angharad"] and not any(t["ok"] for t in got["prism"]) and "Choose the account" in got["prism"][0]["why"]
    assert got["fits"][0]["pool"] == ["10.68.66.10", "10.68.66.62"] and got["pool"]
    every = [ids["anna"], ids["vortirgen"], ids["angharad"]]
    r = carol.post(f"/api/demands/{did}/subnet", json={"subnet": in_prism["sid"], "name": "billing-front", "prism": every})
    assert r.status_code == 409 and "No account creates subnets" in r.json()["error"]
    assert user.put("/api/subnet-ask", json={"on": True, "team": in_prism["team"], "prismAcc": in_prism["acc"]}).status_code == 403
    bad = admin.put("/api/subnet-ask", json={"on": True, "approve": True, "team": in_prism["team"], "prismAcc": in_prism["acc"], "dns": ["dc01"]})
    assert bad.status_code == 400 and "DNS servers" in bad.json()["error"]
    assert admin.put("/api/subnet-ask", json={"on": True, "approve": True, "team": in_prism["team"], "prismAcc": in_prism["acc"], "dns": ["10.68.40.11", "10.68.40.12"],
                                              "domain": "emeagso2026.local"}).status_code == 200
    assert all(t["ok"] for t in carol.get(f"/api/demands/{did}/subnets").json()["prism"])
    r = carol.post(f"/api/demands/{did}/subnet", json={"subnet": in_prism["sid"], "name": "billing-front", "prism": every, "poolFrom": "10.68.66.1", "poolTo": "10.68.66.20"})
    assert r.status_code == 400 and "must not hold the gateway" in r.json()["error"]
    r = carol.post(f"/api/demands/{did}/subnet", json={"subnet": in_prism["sid"], "name": "billing-front", "prism": every, "poolFrom": "10.68.66.20", "poolTo": "10.68.66.60"})
    assert r.status_code == 200, r.text
    d = next(x for x in carol.state()["dem"]["list"] if x["id"] == did)
    rows = {r["name"]: r for r in d["ask"]["prism"]}
    assert rows["anna"]["state"] == "created" and rows["vortirgen"]["state"] == "created" and rows["angharad"]["state"] == "exists"
    assert "already on angharad, as old-612" in rows["angharad"]["detail"] and rows["anna"]["ext"] == "sub-ext-anna"
    assert len(fake.posted) == 2 and len(fake.ids) == 3 and fake.ids[0] == fake.ids[1]  # the 429 was resent with the same request id
    one = fake.posted[0]
    assert one["subnetType"] == "VLAN" and one["networkId"] == 612 and one["clusterReference"] == "ext-anna" and one["name"] == "billing-front"
    ipv4 = one["ipConfig"][0]["ipv4"]
    assert ipv4["ipSubnet"] == {"ip": {"value": "10.68.66.0"}, "prefixLength": 26} and ipv4["defaultGatewayIp"] == {"value": "10.68.66.1"}
    assert ipv4["poolList"] == [{"startIp": {"value": "10.68.66.20"}, "endIp": {"value": "10.68.66.60"}}]
    assert one["dhcpOptions"]["domainNameServers"] == [{"ipv4": {"value": "10.68.40.11"}}, {"ipv4": {"value": "10.68.40.12"}}] and one["dhcpOptions"]["domainName"] == "emeagso2026.local"
    assert "virtualSwitchReference" not in one
    acts = "\n".join(audit())
    assert "Subnet created in Prism billing-front on anna VLAN 612, 10.68.66.0/26" in acts and "Subnet already in Prism billing-front on angharad" in acts
    assert "Net-Passw0rd-7" not in str(d) and "Net-Passw0rd-7" not in acts
    assert carol.post(f"/api/demands/{did}/subnet/prism", json={"clusters": [ids["anna"]]}).status_code == 409  # nothing failed there


def test_fixed_addresses_make_no_pool_and_a_failed_cluster_is_tried_again(admin, user, carol, in_prism, monkeypatch):
    ids = in_prism["ids"]
    fake = FakePrism({"anna"}, fail=True)  # vortirgen is not on this stand-in: not found
    monkeypatch.setattr(prismnet, "_http", fake)
    assert admin.put("/api/subnet-ask", json={"on": True, "approve": True, "team": in_prism["team"], "prismAcc": in_prism["acc"]}).status_code == 200
    r = user.post("/api/subnet-requests", json={"env": "Production", "st": True, "ip": "fixed", "answers": ANSWERS,
                                                "sites": [{"region": "Paris · DC1", "cls": [ids["anna"]]}, {"region": "Paris · DC2", "cls": [ids["vortirgen"]]}]})
    did = r.json()["id"]
    assert carol.post(f"/api/demands/{did}/approve").status_code == 200
    assert carol.post(f"/api/demands/{did}/subnet", json={"subnet": in_prism["sid"], "name": "fixed-net", "prism": [ids["anna"], ids["vortirgen"]]}).status_code == 200
    rows = {r["name"]: r for r in next(x for x in carol.state()["dem"]["list"] if x["id"] == did)["ask"]["prism"]}
    assert rows["anna"]["state"] == "failed" and "not on the uplinks of vs0" in rows["anna"]["detail"]
    assert rows["vortirgen"]["state"] == "failed" and "not a cluster of this Prism Central" in rows["vortirgen"]["detail"]
    assert "ipConfig" not in fake.posted[0] and "dhcpOptions" not in fake.posted[0]  # fixed addresses: a VLAN network with no IPAM
    assert user.post(f"/api/demands/{did}/subnet/prism", json={"clusters": [ids["anna"]]}).status_code == 403
    fake.fail, fake.clusters = False, {"anna", "vortirgen"}
    fake.subnets = []
    assert carol.post(f"/api/demands/{did}/subnet/prism", json={"clusters": [ids["anna"], ids["vortirgen"]]}).status_code == 200
    rows = {r["name"]: r for r in next(x for x in carol.state()["dem"]["list"] if x["id"] == did)["ask"]["prism"]}
    assert rows["anna"]["state"] == rows["vortirgen"]["state"] == "created"
    log = " ".join(e[2] for e in next(x for x in carol.state()["dem"]["list"] if x["id"] == did)["log"])
    assert "Not created in Prism on anna" in log and "Create in Prism again on anna, vortirgen" in log and "Created in Prism on vortirgen" in log


def test_a_prism_central_name_the_dns_does_not_know_is_said_plainly(admin, user, carol, in_prism, monkeypatch):
    ids = in_prism["ids"]
    monkeypatch.setattr(prismnet, "_http", FakePrism({"anna", "vortirgen"}))
    sql("UPDATE element SET meta = meta || CAST(:m AS jsonb) WHERE name = 'pc-paris-2'", m='{"prism": {"url": "https://pc-nowhere.invalid:9440"}}')
    assert admin.put("/api/subnet-ask", json={"on": True, "approve": True, "team": in_prism["team"], "prismAcc": in_prism["acc"]}).status_code == 200
    did = asked(user, carol, ids)
    assert carol.post(f"/api/demands/{did}/subnet", json={"subnet": in_prism["sid"], "name": "dns-check", "prism": [ids["anna"], ids["vortirgen"]]}).status_code == 200
    rows = {r["name"]: r for r in next(x for x in carol.state()["dem"]["list"] if x["id"] == did)["ask"]["prism"]}
    assert rows["anna"]["state"] == "created"
    assert rows["vortirgen"]["state"] == "failed" and "pc-nowhere.invalid is unknown to the DNS" in rows["vortirgen"]["detail"] and "Stopped" not in rows["vortirgen"]["detail"]
