"""2.0b: dry runs and tests of the automation of IT demands, with the vault accounts or an account typed for one run.

A dry run sends only what reads: a GET is sent, a step that writes is checked with a GET to its address instead, an
AWX template runs in check mode when it asks for the job type at launch. The stand-in API is the one of 1.9b."""

import base64

from conftest import audit, sql
from test_1_9b_automation import FIELDS, PW, api, demand, form, setup, steps  # noqa: F401  (api is a fixture)

ANSWERS = {"env": "Production", "name": "net-a", "vlan": 120}
TYPED = "Typed-Passw0rd-77"


def basic(login, password):
    return "Basic " + base64.b64encode(f"{login}:{password}".encode()).decode()


def try_it(admin, auto, **more):
    r = admin.post("/api/demand-forms/automation/test", json={"fields": FIELDS, "auto": auto, "answers": ANSWERS, "name": "New subnet"} | more)
    if r.status_code != 200:
        return r
    out = admin.get(f"/api/demand-forms/automation/test/{r.json()['id']}")
    assert out.status_code == 200, out.text
    return out.json()


def test_a_dry_run_from_the_designer_with_a_typed_local_account(admin, user, api):
    _, acc, _ = setup(admin, api)
    auto = {"on": True, "steps": steps(api["base"], acc)}
    t = try_it(admin, auto, dry=True, typed=True, kind="local", login="admin", password=TYPED)
    assert t["state"] == "ok" and t["dry"] is True, t
    s1, s2, s3 = t["steps"]
    assert s1["dry"] == "checked" and s1["result"].startswith("Checked with a GET instead of POST: ") and "nothing was changed" in s1["result"]
    assert s2["dry"] == "not sent" and "an earlier step, not sent" in s2["result"]  # it needs the task that step 1 would give
    assert s3["dry"] == "not sent" and "an earlier step, not sent" in s3["result"]  # it needs the entity that step 2 would give
    assert [(x["method"], x["path"]) for x in api["seen"]] == [("GET", "/api/networking/v4.0/config/subnets")]  # nothing that writes
    assert api["seen"][0]["headers"]["Authorization"] == basic("admin", TYPED)
    log = "\n".join(audit())
    assert "IT demand form tested" in log and "dry run" in log and "as admin (typed for this" in log and TYPED not in log
    assert TYPED not in str(sql("SELECT key, value::text, secret FROM setting"))  # never kept, not even encrypted
    # the rules
    assert "Company ID is written with its domain" in try_it(admin, auto, typed=True, kind="directory", login="jerem", password=TYPED).json()["error"]
    assert "Type the password" in try_it(admin, auto, typed=True, kind="local", login="admin", password="").json()["error"]
    assert "confirm it" in try_it(admin, auto, dry=False).json()["error"]
    assert user.post("/api/demand-forms/automation/test", json={"fields": FIELDS, "auto": auto, "answers": ANSWERS}).status_code == 403
    assert admin.get("/api/demand-forms/automation/test/0123456789abcdef").status_code == 404


def test_awx_in_check_mode_then_a_test_for_real(admin, api):
    _, acc, _ = setup(admin, api)
    auto = {"on": True, "steps": [steps(api["base"], acc)[0], {**steps(api["base"], acc)[2], "vars": '{"vlan": {{vlan}}}'}]}
    t = try_it(admin, auto, dry=True, typed=True, kind="local", login="", password=TYPED)  # a token typed for the test
    assert t["state"] == "ok" and t["steps"][1]["dry"] == "not sent" and "Prompt on launch" in t["steps"][1]["result"]  # AWX would run it for real
    assert [x["method"] for x in api["seen"]] == ["GET", "GET"] and api["seen"][1]["headers"]["Authorization"] == f"Bearer {TYPED}"
    assert "as a token typed" in "\n".join(audit())

    api["seen"].clear()
    api["ask"] = True
    t = try_it(admin, auto, dry=True)  # the vault accounts
    assert t["state"] == "ok" and t["steps"][1]["dry"] == "check mode" and "in check mode" in t["steps"][1]["result"] and "successful" in t["steps"][1]["result"]
    launch = [x for x in api["seen"] if x["method"] == "POST"]
    assert len(launch) == 1 and launch[0]["path"] == "/api/v2/job_templates/7/launch/" and launch[0]["body"] == {"extra_vars": {"vlan": 120}, "job_type": "check"}
    assert api["seen"][0]["headers"]["Authorization"] == basic("svc-auto", PW)
    assert "as svc-auto" in "\n".join(audit())

    api["seen"].clear()
    t = try_it(admin, auto, dry=False, sure=True)
    assert t["state"] == "ok" and t["dry"] is False and [x["dry"] for x in t["steps"]] == ["", ""]
    assert [(x["method"], x["path"]) for x in api["seen"]][:3] == [("POST", "/api/networking/v4.0/config/subnets"), ("POST", "/api/v2/job_templates/7/launch/"),
                                                                    ("GET", "/api/v2/jobs/42/")]
    assert api["seen"][1]["body"] == {"extra_vars": {"vlan": 120}}  # for real: no check mode


def test_what_each_step_does_and_its_dry_run_choice(admin, api):
    _, acc, _ = setup(admin, api)
    base = api["base"]
    one = {"how": "http", "base": base, "auth": "basic", "acc": acc, "path": "/api/net/subnets", "body": ""}
    auto = {"on": True, "steps": [
        {**one, "name": "List", "method": "POST", "dry": "send"},  # a POST that only reads, such as a v3 list
        {**one, "name": "Webhook", "method": "POST", "auth": "none"},  # no sign-in: nothing is sent in a dry run, by default
        {**one, "name": "Change", "method": "PUT"},  # 405 to a GET: the address answers
        {**one, "name": "Delete", "method": "DELETE", "path": "/api/net/subnets/gone"},  # 404 to a GET: it does not exist
    ]}
    fid = admin.post("/api/demand-forms", json=form("", auto)).json()["id"]
    saved = next(f for f in admin.state()["dem"]["admin"]["forms"] if f["id"] == fid)["auto"]["steps"]
    assert [x["dry"] for x in saved] == ["send", "skip", "check", "check"]
    t = try_it(admin, auto, dry=True)
    assert t["state"] == "failed"
    r = [x["result"] for x in t["steps"]]
    assert r[0] == "Created (201)" and t["steps"][0]["dry"] == ""  # sent: it only reads
    assert r[1] == "Not sent in this dry run: it sends a message."
    assert r[2].startswith("The address answers (405") and t["steps"][2]["ok"]
    assert r[3].startswith("Checked with a GET: not found (404). What it would change or delete does not exist")
    assert [(x["method"], x["path"]) for x in api["seen"]] == [("POST", "/api/net/subnets"), ("GET", "/api/net/subnets"), ("GET", "/api/net/subnets/gone")]


def test_the_team_dry_runs_a_demand_before_approval_then_runs_it_with_its_own_account(admin, user, carol, api):
    team, acc, _ = setup(admin, api)
    s = steps(api["base"], acc)
    s[0]["login"] = "short"  # the vault account is sent without its domain; a typed Company ID keeps it
    fid = admin.post("/api/demand-forms", json=form(team, {"on": True, "when": "team", "done": True, "steps": s})).json()["id"]
    assert admin.post(f"/api/demand-forms/{fid}/publish").status_code == 200
    did = user.post("/api/demands", json={"form": fid, "answers": ANSWERS}).json()["id"]
    d = demand(carol, did)
    assert d["st"] == "wait" and d["canDry"] and not d["canRun"] and d["signs"]
    assert [p.rsplit(" (", 1)[1] for p in d["plan"]] == ["creates)", "only reads)", "runs a playbook)"]
    assert user.post(f"/api/demands/{did}/run", json={"dry": True}).status_code == 403  # the person who asked
    assert carol.post(f"/api/demands/{did}/run").status_code == 409  # for real only once approved

    assert carol.post(f"/api/demands/{did}/run", json={"dry": True}).status_code == 200
    d = demand(carol, did)
    run = d["runs"][-1]
    assert d["st"] == "wait" and run["dry"] is True and run["state"] == "ok" and [x["dry"] for x in run["steps"]] == ["checked", "not sent", "not sent"]
    assert all(x["method"] == "GET" for x in api["seen"])
    assert any("Dry run succeeded" in e[2] for e in d["log"])
    assert "IT demand automation dry run" in "\n".join(audit())

    carol.post(f"/api/demands/{did}/approve")  # carol is a manager too, but not the one who asked
    api["seen"].clear()
    r = carol.post(f"/api/demands/{did}/run", json={"typed": True, "kind": "directory", "login": "carol@lab.test", "password": TYPED})
    assert r.status_code == 200, r.text
    d = demand(carol, did)
    assert d["st"] == "done" and d["runs"][-1]["dry"] is False and d["runs"][-1]["typed"] == "carol@lab.test"
    assert api["seen"][0]["method"] == "POST" and api["seen"][0]["headers"]["Authorization"] == basic("carol@lab.test", TYPED)
    assert all(TYPED not in (x["req"] + x["answer"]) for x in d["runs"][-1]["steps"])
    log = "\n".join(audit())
    assert "as carol@lab.test (typed for this run)" in log and TYPED not in log
