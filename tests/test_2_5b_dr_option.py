"""2.5b: Disaster recovery follows the option of IT operations (Jerem, 18 December 16:28: "Same option as it operations true").

What an admin asks is written at once, unless one of its VMs is in an environment where another admin approves. What a user asks always
waits for an admin. The owner of a VM still takes it out of its plan by themselves. The laboratory is the one of 2.3c.
"""

import pytest
from conftest import Browser, audit
from test_2_3c_dr import approval, prisms  # noqa: F401  the stand-ins, by name

from itfactory import db, prism
from itfactory.core import get_setting, put_setting
from itfactory.tables import Element

WHY = "Payroll must run on the 25th, whatever happens."


def body(ids, vm="v-pay", plan="rp-pay", **more):
    return {"kind": "new", "plan": plan, "pc": ids["pc-north"], "toPc": ids["pc-south"], "toCls": [ids["bertha"]], "cat": {"key": "AppType", "value": "Payroll", "new": True},
            "vms": [{"cl": ids["anna"], "id": vm}], "order": "all", "tests": False, "policy": "", "why": WHY} | more


def req(r, rid=None):
    """A request in an answer of /api/dr."""
    d = r.json()
    rows = (d.get("dr") or d)["mine"]["requests"]
    return next(x for x in rows if x["id"] == (rid or d["request"]))


def env(ids, cluster="", **vms):
    """The environment of anna, and the category Environment of some VMs."""
    with db.session() as s:
        anna = s.get(Element, ids["anna"])
        anna.env = cluster
        kept = get_setting(s, prism.vms_key(anna))
        for v in kept["vms"]:
            if v["id"].replace("-", "_") in vms:
                v["cats"] = [*v["cats"], f"Environment: {vms[v['id'].replace('-', '_')]}"]
        put_setting(s, prism.vms_key(anna), kept)
        s.commit()


def test_off_at_first_an_admin_writes_at_once(admin, prisms):  # noqa: F811
    fake, ids = prisms
    env(ids, "Lab")
    look = admin.post("/api/dr/requests", json=body(ids) | {"dry": True}).json()
    assert (look["now"], look["envs"], look["on"], look["others"]) == (True, ["Lab"], [], []) and look["steps"][-1]["what"] == "Create the recovery plan"
    assert not fake.calls and not admin.get("/api/dr").json()["mine"]["requests"]  # looking keeps nothing
    r = admin.post("/api/dr/requests", json=body(ids))
    assert r.status_code == 200 and r.json()["st"] == "written", r.text
    x = req(r)
    assert x["st"] == "written" and x["by"] == "" and all(s["state"] == "done" for s in x["steps"])
    assert any(p["spec"]["name"] == "rp-pay" for p in fake.plans.values())
    log = audit()
    assert any(" Recovery plan asked " in a and a.rstrip().endswith("no approval needed") for a in log)
    assert any(" Recovery plan written " in a for a in log) and not any(" Recovery plan approved " in a for a in log)
    assert admin.get("/api/dr").json()["settings"]["on"] == []


def test_what_a_user_asks_always_waits_for_an_admin(admin, carol, prisms):  # noqa: F811
    fake, ids = prisms
    look = carol.post("/api/dr/requests", json=body(ids) | {"dry": True}).json()
    assert look["now"] is False and look["on"] == [] and look["others"] == []  # the page of a user names no admin
    r = carol.post("/api/dr/requests", json=body(ids))
    assert r.json()["st"] == "wait" and req(r)["canWrite"] is False and not fake.calls
    rid = r.json()["request"]
    assert carol.post(f"/api/dr/requests/{rid}/approve").status_code == 403
    assert admin.state()["drN"] == 1 and carol.state()["drN"] == 0  # the number in the menu
    x = req(admin.get("/api/dr"), rid)
    assert x["canWrite"] is True and x["mine"] is False
    assert req(admin.post(f"/api/dr/requests/{rid}/approve"), rid)["st"] == "written" and admin.state()["drN"] == 0


def test_where_it_is_on_another_admin_approves(admin, prisms):  # noqa: F811
    fake, ids = prisms
    env(ids, "Lab", v_pay="Production")  # the category Environment of the VM comes before the environment of its cluster
    adam = approval("Production")
    look = admin.post("/api/dr/requests", json=body(ids) | {"dry": True}).json()
    assert (look["now"], look["envs"], look["on"], look["others"]) == (False, ["Production"], ["Production"], ["Adam Admin"])
    r = admin.post("/api/dr/requests", json=body(ids))
    rid = r.json()["request"]
    assert r.json()["st"] == "wait" and not fake.calls
    x = req(r)
    assert (x["mine"], x["on"], x["canWrite"]) == (True, ["Production"], False)
    no = admin.post(f"/api/dr/requests/{rid}/approve")
    assert no.status_code == 403 and no.json()["error"] == "Another admin approves your own request in Production."
    assert admin.state()["drN"] == 0 and adam.state()["drN"] == 1  # the number is for the one who can answer
    assert any(" Recovery plan asked " in a and "another admin approves in Production" in a for a in audit())
    assert req(adam.post(f"/api/dr/requests/{rid}/approve"), rid)["st"] == "written"
    assert any(" Recovery plan approved " in a and "asked by Alice Admin" in a for a in audit())
    assert admin.get("/api/dr").json()["settings"]["on"] == ["Production"]


def test_the_emergency_account_cannot_approve_there(admin, carol, maint, prisms):  # noqa: F811
    fake, ids = prisms
    env(ids, "Production")
    approval("Production")
    rid = admin.post("/api/dr/requests", json=body(ids)).json()["request"]
    x = req(maint.get("/api/dr"), rid)
    assert x["canWrite"] is False and maint.state()["drN"] == 0 and maint.get("/api/dr").json()["settings"]["emergency"] is True
    no = maint.post(f"/api/dr/requests/{rid}/approve")
    assert no.status_code == 403 and no.json()["error"] == "The emergency account cannot approve in Production: sign in with your own account."
    admin.post(f"/api/dr/requests/{rid}/cancel")
    env(ids, "Lab")  # elsewhere it answers what a user asks, as before
    rid = carol.post("/api/dr/requests", json=body(ids)).json()["request"]
    assert maint.post(f"/api/dr/requests/{rid}/approve").status_code == 200 and any(m == "POST" for _b, m, _p, _x in fake.calls)


def test_one_environment_that_needs_it_is_enough(admin, prisms):  # noqa: F811
    fake, ids = prisms
    env(ids, "Lab", v_web="Staging")
    approval("Staging")
    both = body(ids, plan="rp-shop", cat={"key": "AppType", "value": "WebShop"}, vms=[{"cl": ids["anna"], "id": "v-web"}, {"cl": ids["anna"], "id": "v-db"}])
    look = admin.post("/api/dr/requests", json=both | {"dry": True}).json()
    assert look["envs"] == ["Staging", "Lab"] and look["on"] == ["Staging"] and look["now"] is False
    alone = admin.post("/api/dr/requests", json=body(ids, plan="rp-db", vm="v-db", cat={"key": "RecoveryPlan", "value": "rp-db", "new": True}))
    assert alone.json()["st"] == "written"  # db-01 alone is in Lab


def test_a_request_that_waited_is_written_by_its_admin_once_the_option_is_off(admin, prisms):  # noqa: F811
    """As the requests that 2.5a left waiting."""
    fake, ids = prisms
    env(ids, "Lab")
    adam = approval("Lab")
    rid = admin.post("/api/dr/requests", json=body(ids)).json()["request"]
    assert admin.post(f"/api/dr/requests/{rid}/approve").status_code == 403
    with db.session() as s:
        put_setting(s, "itops", {"acc": "", "approve": {}})
        s.commit()
    assert req(admin.get("/api/dr"), rid)["canWrite"] is True and adam.state()["drN"] == 1
    x = req(admin.post(f"/api/dr/requests/{rid}/approve"), rid)
    assert x["st"] == "written" and x["by"] == x["who"]
    assert any(" Recovery plan approved " in a and "by the admin who asked: no approval needed" in a for a in audit())
    assert admin.post(f"/api/dr/requests/{rid}/approve").status_code == 409  # once


def test_the_vm_of_someone_else_is_taken_out_by_the_same_rule(admin, user, prisms):  # noqa: F811
    fake, ids = prisms
    env(ids, "Production")
    out = {"ref": f"v:{ids['anna']}:v-crm", "reason": "Not needed after the move to SaaS"}
    adam = approval("Production")
    r = admin.post("/api/dr/out", json=out)  # bob's VM, in rp-crm: IT operations asks for another admin too
    rid = r.json()["request"]
    assert r.json()["st"] == "wait" and not fake.calls and req(r)["canWrite"] is False
    assert admin.post(f"/api/dr/requests/{rid}/approve").status_code == 403
    assert not any(" VM taken out of its recovery plan " in a for a in audit())
    assert req(adam.post(f"/api/dr/requests/{rid}/approve"), rid)["st"] == "written"
    stages = fake.plans["rp-crm-uuid"]["spec"]["resources"]["stage_list"]
    assert stages[0]["stage_work"]["recover_entities"]["entity_info_list"] == [{"categories": {"RecoveryPlan": "rp-crm"}}]


@pytest.mark.parametrize("who", ["owner", "admin, nothing on"])
def test_taken_out_at_once(admin, user, prisms, who):  # noqa: F811
    fake, ids = prisms
    env(ids, "Production")
    if who == "owner":
        approval("Production")  # the owner never waits (16 December 13:44)
    r = (user if who == "owner" else admin).post("/api/dr/out", json={"ref": f"v:{ids['anna']}:v-crm", "reason": "Not needed after the move to SaaS"})
    assert r.status_code == 200 and r.json()["st"] == "written", r.text
    assert any(" VM taken out of its recovery plan " in a for a in audit())


def test_nobody_else_to_approve(admin, prisms):  # noqa: F811
    """The option cannot be turned on with one admin only; the other one can lose the right later."""
    fake, ids = prisms
    env(ids, "Production")
    approval("Production")
    with db.session() as s:
        from itfactory.tables import Person
        for p in s.query(Person).all():
            if p.name == "Adam Admin":
                p.role = "User"
        s.commit()
    r = admin.post("/api/dr/requests", json=body(ids))
    assert r.status_code == 409 and r.json()["error"].startswith("No other admin has signed in yet: nobody can approve this request.")
    assert not admin.get("/api/dr").json()["mine"]["requests"] and not fake.calls


def test_no_account_that_writes_keeps_nothing(admin, prisms):  # noqa: F811
    fake, ids = prisms
    admin.put("/api/dr/settings", json={"acc": "", "testBase": 3000})
    r = admin.post("/api/dr/requests", json=body(ids))
    assert r.status_code == 409 and r.json()["error"].startswith("Choose the account that writes first")
    assert not admin.get("/api/dr").json()["mine"]["requests"]


def test_a_vm_that_is_gone_counts_for_its_cluster(admin, prisms):  # noqa: F811
    fake, ids = prisms
    env(ids, "Production")
    adam = approval("Production")
    rid = admin.post("/api/dr/requests", json=body(ids)).json()["request"]
    with db.session() as s:
        anna = s.get(Element, ids["anna"])
        kept = get_setting(s, prism.vms_key(anna))
        put_setting(s, prism.vms_key(anna), kept | {"vms": [v for v in kept["vms"] if v["id"] != "v-pay"]})
        s.commit()
    assert req(admin.get("/api/dr"), rid)["on"] == ["Production"] and admin.post(f"/api/dr/requests/{rid}/approve").status_code == 403
    assert adam.post(f"/api/dr/requests/{rid}/refuse", json={"reason": "This VM is gone."}).status_code == 200


def test_an_environment_without_a_name_reads_well(admin, prisms):  # noqa: F811
    fake, ids = prisms
    approval("Production", "No environment")
    rid = admin.post("/api/dr/requests", json=body(ids)).json()["request"]
    assert admin.post(f"/api/dr/requests/{rid}/approve").json()["error"] == "Another admin approves your own request for VMs with no environment."
    assert Browser().get("/api/dr").status_code == 401
