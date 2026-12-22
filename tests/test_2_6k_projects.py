"""2.6k: the projects of Prism Central 7.6: the categories and the policy of an application are made in the project of its VMs; copies and plans refuse them.

Jerem's lab, 22 December 2026, 22:29: "project association check failed. The VM cannot be associated with entity 'Category'"."""

import pytest
from fakepc import P1, P2, u
from test_2_5a_itops import RULES, go, look, ops, pay, ref, states  # noqa: F401
from conftest import sql

from itfactory import db, ntnxapi, prismprojects, prismwrite
from itfactory.tables import Element


@pytest.fixture
def seven(admin, ops):  # noqa: F811
    """pc-anna is a Prism Central 7.6; the VMs pay-* are in its project Payroll."""
    ops.seven_six(P1)
    with db.session() as s:
        e = s.get(Element, ops.ids["pc-anna"])
        e.meta = e.meta | {"vers": [{"product": "Prism Central", "version": "pc.7.6.0.10"}]}
        s.commit()
    ops.home = u("project pc-anna Payroll")
    ops.calls.clear()
    return ops


def body(w, **more):
    return {"name": "app-payroll", "value": "Payroll", "pc": w.ids["pc-anna"], "also": [], "vms": pay(w), "rules": RULES, "within": "ALLOW", "out": "ticked"} | more


def test_the_policy_and_its_categories_are_made_in_the_project_of_the_vms(admin, seven):
    # the same value was made outside projects by the change that failed that evening: it stays, and is not used
    seven.a.put("cats", {"extId": u("old payroll"), "key": "AppType", "value": "Payroll"})
    p = look(admin, "policy", **body(seven))
    assert p["errors"] == [], p["errors"]
    assert [s["title"] for s in p["steps"]][:4] == ["Create the category AppType: Payroll", "Create the category AppTier: App", "Create the category AppTier: DB", "Create the category AppTier: Web"]
    assert all("in the project Payroll" in s["detail"] for s in p["steps"] if s["title"].startswith("Create")), p["steps"]
    assert any("in the project Payroll of pc-anna" in c[1] and "hit logs outside projects only" in c[1] for c in p["checks"])
    assert not seven.calls, "looking writes nothing"
    x = go(admin, "policy", **body(seven))
    assert set(states(x)) == {"done"}, x["steps"]
    made = [c for c in seven.a.db["cats"].values() if c.get("projectExtId")]
    assert {f"{c['key']}: {c['value']}" for c in made} == {"AppType: Payroll", "AppTier: Web", "AppTier: App", "AppTier: DB"} and {c["projectExtId"] for c in made} == {seven.home}
    pol = seven.a.named("pols", "app-payroll")
    assert pol["projectExtId"] == seven.home and pol["isHitlogEnabled"] is False and pol["state"] == "MONITOR"
    assert {c["extId"] for v in seven.a.db["vms"].values() if v["name"].startswith("pay-") for c in v["categories"]} & {u("old payroll")} == set()


def test_what_happened_that_evening(admin, seven):
    """The words of the refusal, had the categories been made outside projects: the stand-in answers as his Prism Central."""
    old = seven.a.put("cats", {"extId": u("old x"), "key": "AppType", "value": "Old"})
    vm = seven.a.named("vms", "pay-web-01")
    assert "project association check failed" in seven.act(seven.a, vm, "associate-categories", {"categories": [{"extId": old["extId"]}]})


def test_vms_of_two_projects_need_two_policies(admin, seven):
    seven.a.named("vms", "pay-db-01")["projectExtId"] = "00000000-0000-0000-0000-000000000000"
    p = look(admin, "policy", **body(seven))
    assert any("not in the same project of pc-anna" in e and "make one policy for each project" in e for e in p["errors"]), p["errors"]


def test_vms_of_no_project_are_as_before(admin, seven):
    for v in seven.a.db["vms"].values():
        v["projectExtId"] = "00000000-0000-0000-0000-000000000000"
    x = go(admin, "policy", **body(seven))
    assert set(states(x)) == {"done"}, x["steps"]
    pol = seven.a.named("pols", "app-payroll")
    assert "projectExtId" not in pol and pol["isHitlogEnabled"] is True and not any(c.get("projectExtId") for c in seven.a.db["cats"].values())


def test_on_the_other_prism_central(admin, seven):
    p = look(admin, "policy", **body(seven, also=[seven.ids["pc-vortirgen"]]))
    assert p["errors"] == [] and not any("cannot tell this project" in c[1] for c in p["checks"]), "pc-vortirgen is older: no project there, nothing to say"
    seven.seven_six(P2)
    p = look(admin, "policy", **body(seven, also=[seven.ids["pc-vortirgen"]]))
    assert any("No VM of the project Payroll runs on pc-vortirgen" in c[1] for c in p["checks"])


def test_enforce_says_that_there_are_no_hit_logs(admin, seven):
    go(admin, "policy", **body(seven))
    i = next(q["id"] for q in admin.get("/api/itops/lists").json()["policies"] if q["name"] == "app-payroll")
    p = look(admin, "enforce", policy=[i], answers=[])
    assert any("no hit logs" in c[1] for c in p["checks"]) and not any("every connection seen matched" in c[1] for c in p["checks"]), p["checks"]
    x = go(admin, "enforce", policy=[i], answers=[])
    pol = seven.a.named("pols", "app-payroll")
    assert set(states(x)) == {"done"} and pol["state"] == "ENFORCE" and pol["projectExtId"] == seven.home, "written back with its project"


def test_a_rule_added_later_uses_the_categories_of_the_project(admin, seven):
    go(admin, "policy", **body(seven))
    pol = seven.a.named("pols", "app-payroll")
    get = lambda m, p, b=None, h=None: seven(None, m, P1 + p, None, b, h)  # noqa: E731
    r = prismwrite.policy_rules(ntnxapi.Versions(get, "pc-anna"), pol["extId"], "AppType: Payroll", [{"dir": "in", "tier": "", "net": "10.68.99.1/32", "ports": [["TCP", 22, 22]]}])
    assert r["state"] == "done", r
    sec = seven.a.named("pols", "app-payroll")["rules"][-1]["spec"]["securedGroupCategoryReferences"]
    assert [seven.a.db["cats"][c]["projectExtId"] for c in sec] == [seven.home]


def test_copies_and_plans_refuse_the_vms_of_a_project(admin, seven):
    b = {"name": "pp-payroll", "vms": [ref(seven, "pay-db-01")], "to": seven.ids["vortirgen"], "own": True, "rpo": 3600, "keep": 24, "toKeep": 24}
    p = look(admin, "protect", **b)
    assert any("pay-db-01 is in the project Payroll" in e and "Prism Central 7.6 or later" in e for e in p["errors"]), p["errors"]
    assert not any("project" in e for e in look(admin, "protect", **(b | {"vms": [ref(seven, "crm-db-01")]}))["errors"]), "in no project"
    ask = {"kind": "new", "dry": True, "pc": seven.ids["pc-anna"], "toPc": seven.ids["pc-vortirgen"], "toCls": [seven.ids["vortirgen"]], "plan": "rp-payroll", "cat": {"key": "RecoveryPlan", "value": "rp-payroll", "new": True}}
    r = admin.post("/api/dr/requests", json=ask | {"vms": [{"cl": seven.ids["anna"], "id": u("vm pay-db-01")}]})
    assert r.status_code == 400 and "in the project Payroll" in r.json()["error"], r.text
    r = admin.post("/api/dr/requests", json=ask | {"vms": [{"cl": seven.ids["anna"], "id": u("vm crm-db-01")}]})
    assert r.status_code == 200 and r.json()["steps"], r.text


def test_the_versions_with_projects():
    assert ntnxapi.newer("v4.4", "v4.3") == "v4.3" and ntnxapi.newer("v4.2", "v4.3") == "" and ntnxapi.newer("", "v4.3") == "" and ntnxapi.newer("v4.3.b1", "v4.3") == "v4.3.b1"
    pc = lambda v: Element(meta={"vers": [{"product": "Prism Central", "version": v}]})  # noqa: E731
    assert [prismprojects.since_76(pc(v)) for v in ("pc.7.6.0.10", "7.6", "7.5.1", "pc.2024.3", "pc.2022.6", "")] == [True, True, False, False, False, False]
    assert prismprojects.usable({"projectExtId": "0000-00"}, "") and not prismprojects.usable({"projectExtId": "a"}, "") and prismprojects.usable({"sharedWithProjects": ["b"]}, "b")
    assert prismprojects.usable({"isSharedWithAllProjects": True, "projectExtId": "a"}, "b") and sql("select 1")[0][0] == 1
