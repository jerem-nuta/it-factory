"""2.2: the AWX step is gone. AWX has had no release since July 2024.

A form cannot save or publish an AWX step any more. A demand sent with one before 2.2 keeps it, shows it to the
manager and the team as removed, and never sends it: its run fails at that step, with the reason."""

import json

from conftest import sql
from test_1_9b_automation import FIELDS, demand, form, setup, steps  # noqa: F401
from test_1_9b_automation import api  # noqa: F401  (a fixture)

from itfactory import automation

OLD = {"name": "Run the playbook", "how": "awx", "auth": "bearer", "tpl": 7, "vars": '{"vlan": {{vlan}}}', "wait": True}


def test_a_form_cannot_hold_an_awx_step(admin, api):
    team, acc, _ = setup(admin, api)
    r = admin.post("/api/demand-forms", json=form(team, {"on": True, "steps": [{**OLD, "base": api["base"], "acc": acc}]}))
    assert r.status_code == 400 and "AWX steps were removed in 2.2" in r.json()["error"] and "Change this step" in r.json()["error"]
    assert "will not run" in automation.plan({"steps": [{**OLD, "base": api["base"]}]})[0]


def test_a_demand_sent_with_an_awx_step_before_2_2_never_sends_it(admin, user, carol, api):
    team, acc, _ = setup(admin, api)
    fid = admin.post("/api/demand-forms", json=form(team, {"on": True, "when": "team", "steps": steps(api["base"], acc)[:1]})).json()["id"]
    assert admin.post(f"/api/demand-forms/{fid}/publish").status_code == 200
    did = user.post("/api/demands", json={"form": fid, "answers": {"env": "Production", "name": "n1", "vlan": 7}}).json()["id"]
    auto = sql("SELECT auto FROM demand WHERE id = :id", id=did)[0][0]
    auto["steps"].append({**OLD, "id": "s2", "base": api["base"], "acc": acc, "env": "", "login": "full", "dry": "check", "ok": "200-299", "keep": []})
    sql("UPDATE demand SET auto = CAST(:a AS jsonb) WHERE id = :id", a=json.dumps(auto), id=did)  # as 2.1 copied it

    d = demand(carol, did)
    assert d["plan"][1].startswith("Run the playbook: AWX job template 7") and "will not run (removed (AWX))" in d["plan"][1]
    carol.post(f"/api/demands/{did}/approve")
    assert carol.post(f"/api/demands/{did}/run").status_code == 200
    run = demand(carol, did)["runs"][-1]
    assert run["state"] == "failed" and run["steps"][0]["ok"] and not run["steps"][1]["ok"]
    assert run["steps"][1]["result"].startswith("AWX steps were removed in 2.2") and "Do it by hand" in run["steps"][1]["result"]
    assert [x["path"] for x in api["seen"]] == ["/api/networking/v4.0/config/subnets"]  # the first step only: nothing went to AWX
    assert demand(carol, did)["st"] == "doing"
