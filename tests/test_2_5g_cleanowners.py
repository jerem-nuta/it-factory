"""2.5g: Clean up by owner (Jerem, 19 December 10:04 and 10:36). Who owns each thing nothing uses, on the stand-in Prism Centrals."""

import copy

from test_2_5d_clean import lab, reads, unused, w  # noqa: F401  the fixtures of the stand-in lab

import fakepc
from conftest import DIR

u = fakepc.u
PC = {"pc-anna": fakepc.P1, "pc-vortirgen": fakepc.P2}


def owners(b):
    return {(r["what"], r["name"]): r["owner"] for r in unused(b)["rows"]}


def test_the_owner_prism_names_when_it_is_a_person_here(lab, admin, user, w):  # noqa: F811
    v = w.pcs[fakepc.P2]
    v.put("users", {"extId": u("bob"), "username": "bob@lab.test"})
    ctr = v.named("ctrs", "old-ctr")
    v.put("ctrs", ctr | {"ownerExtId": u("bob")})
    a = w.pcs[fakepc.P1]
    a.put("users", {"extId": u("admin-a"), "username": "admin"})
    a.put("users", {"extId": u("bob-a"), "username": "bob"})
    old = a.cat("AppType: Old")
    pol = copy.deepcopy(a.named("pols", "app-crm"))
    pol["rules"] = [copy.deepcopy(pol["rules"][0])]
    pol["rules"][0]["spec"]["securedGroupCategoryReferences"] = [old]
    a.put("pols", pol | {"extId": u("app-old"), "name": "app-old", "state": "ENFORCE", "createdBy": "bob"})
    pp = copy.deepcopy(a.named("pps", "pp-web"))
    a.put("pps", pp | {"extId": u("pp-old"), "name": "pp-old", "categoryIds": [old], "ownerExtId": u("admin-a")})
    plan = copy.deepcopy(a.plans[u("rp-web")])
    plan["spec"]["name"], plan["metadata"]["uuid"] = "rp-old", u("rp-old")
    plan["metadata"]["owner_reference"] = {"kind": "user", "name": "bob@lab.test", "uuid": u("bob-a")}
    plan["spec"]["resources"]["stage_list"] = [{"stage_work": {"recover_entities": {"entity_info_list": [{"categories": {"AppType": "Old"}}]}}, "delay_time_secs": 0}]
    a.plans[u("rp-old")] = plan
    reads(admin, lab)
    got = owners(admin)
    for k in (("container", "old-ctr"), ("policy", "app-old"), ("plan", "rp-old")):
        o = got[k]
        assert o["key"].startswith("p:bob@") and o["name"] == "Bob User" and "in Prism Central (" in o["src"], (k, o)
    pp = got[("protect", "pp-old")]
    assert pp["key"] == "" and pp["name"] == "No owner known" and "made by admin in Prism" in pp["said"], pp


def test_the_team_of_the_cluster_when_prism_names_nobody(lab, admin, w):  # noqa: F811
    t = admin.post("/api/teams", json={"name": "Network", "groups": [f"{DIR}|Network"]})
    assert t.status_code == 200, t.text
    team = t.json().get("id") or next(x["id"] for x in admin.get("/api/state").json()["teams"] if x["name"] == "Network")
    cl = next(c for c in admin.get("/api/state").json()["elements"] if c["name"] == "anna")
    r = admin.put(f"/api/components/{cl['id']}", json={**{k: cl[k] for k in ("name", "kind", "desc", "env", "ips", "fqdns", "deps", "part") if k in cl}, "team": team})
    assert r.status_code == 200, r.text
    got = owners(admin)
    on_anna = [o for (what, _n), o in got.items() if what in ("subnet", "container", "vg") and o["key"]]
    assert on_anna and all(o["key"] == "t:" + team and o["name"] == "Team Network" and "the cluster anna" in o["src"] for o in on_anna), got
