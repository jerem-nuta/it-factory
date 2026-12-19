"""2.5g: Clean up by owner (Jerem, 19 December 10:04 and 10:36). Who owns each thing nothing uses, on the stand-in Prism Centrals."""

import copy

from conftest import audit
from test_2_5d_clean import lab, look, reads, unused, w  # noqa: F401  the fixtures of the stand-in lab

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


def test_each_owner_confirms_before_anything_is_deleted(lab, admin, user, w):  # noqa: F811
    from conftest import _as, sql

    v = w.pcs[fakepc.P2]
    v.put("users", {"extId": u("bob"), "username": "bob@lab.test"})
    v.put("ctrs", v.named("ctrs", "old-ctr") | {"ownerExtId": u("bob")})
    reads(admin, lab)
    row = next(r for r in unused(admin)["rows"] if r["name"] == "old-ctr")
    item, key = [{k: row[k] for k in ("what", "pc", "id")}], f"{row['what']}|{row['pc']}|{row['id']}"
    assert row["mayNot"] == "ask its owner first (Bob User)" and row["ask"] is None
    p = look(admin, items=item)
    assert any("ask its owner first" in e for e in p["errors"]) and p["steps"] == [], "not offered to delete before its owner says"
    r = admin.post("/api/itops/unused/ask", json={"keys": [key]})
    assert r.status_code == 200 and r.json() == {"asked": ["CLN-0001"], "items": 1}, r.text
    assert admin.post("/api/itops/unused/ask", json={"keys": [key]}).status_code == 400, "asked once"
    mine = user.get("/api/cleanup/asks").json()["asks"]
    assert [a["num"] for a in mine] == ["CLN-0001"] and mine[0]["items"][0]["name"] == "old-ctr"
    assert _as("carol").get("/api/cleanup/asks").json()["asks"] == [], "only its owner sees it"
    ask_id = mine[0]["id"]
    assert admin.put(f"/api/cleanup/asks/{ask_id}", json={"answers": [{"key": key, "answer": "go"}]}).status_code == 403, "an admin does not answer for the owner"
    assert "waits for the answer of Bob User" in next(r for r in unused(admin)["rows"] if r["name"] == "old-ctr")["mayNot"]
    assert user.put(f"/api/cleanup/asks/{ask_id}", json={"answers": [{"key": key, "answer": "keep"}]}).status_code == 400, "say why"
    assert user.put(f"/api/cleanup/asks/{ask_id}", json={"answers": [{"key": key, "answer": "keep", "note": "Copies arrive next week"}]}).status_code == 200
    row = next(r for r in unused(admin)["rows"] if r["name"] == "old-ctr")
    assert row["ask"]["st"] == "kept" and "Bob User keeps it: Copies arrive next week" in row["mayNot"]
    assert user.put(f"/api/cleanup/asks/{ask_id}", json={"answers": [{"key": key, "answer": "go"}]}).status_code == 200, "an answer can change"
    row = next(r for r in unused(admin)["rows"] if r["name"] == "old-ctr")
    assert row["ask"]["st"] == "go" and row["mayNot"] == ""
    p = look(admin, items=item)
    assert not p["errors"] and p["steps"], p["errors"]
    log = audit()
    assert any("Clean up asked Bob User CLN-0001: 1 item(s)" in x for x in log) and any("Clean up answered CLN-0001 1 can go, 0 kept, 0 not answered" in x for x in log)
    # no answer in 14 days: the admin may delete, and the plan says so
    sql("UPDATE cleanup_ask SET items = jsonb_set(items, '{0,answer}', '\"\"'), due = now() - interval '1 day'")
    row = next(r for r in unused(admin)["rows"] if r["name"] == "old-ctr")
    assert row["ask"]["st"] == "late" and row["mayNot"] == ""
    p = look(admin, items=item)
    assert any("Bob User did not answer CLN-0001" in t for _k, t in p["checks"]), p["checks"]
    assert admin.post(f"/api/itops/unused/asks/{ask_id}/remind").json()["reminded"]
    assert any("Clean up reminded Bob User CLN-0001" in x for x in audit())


def test_a_login_of_the_directory_is_an_owner_before_their_first_sign_in(lab, admin, w):  # noqa: F811
    v = w.pcs[fakepc.P2]
    v.put("users", {"extId": u("zoe"), "username": "zoe@lab.test"})
    v.put("ctrs", v.named("ctrs", "old-ctr") | {"ownerExtId": u("zoe")})
    reads(admin, lab)
    o = owners(admin)[("container", "old-ctr")]
    assert o["key"] == "p:zoe@lab.test" and o["name"] == "zoe@lab.test", o
