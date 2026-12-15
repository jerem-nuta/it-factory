"""Teams, approvals before a password opens, and projects with their requests."""

import datetime as dt

from conftest import DIR, Browser, audit, sql


def team(admin, name="Network", groups=(f"{DIR}|Network",)):
    r = admin.post("/api/teams", json={"name": name, "groups": list(groups)})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def account(admin, **more):
    body = {"name": "svc-harbor", "desc": "", "cats": [], "restricted": False, "pwMode": "one", "passwords": {"": "Secret-123"}, "srv": [], **more}
    r = admin.post("/api/accounts", json=body)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def ask_id(b, acc):
    return next(x["id"] for x in b.state()["asks"] if x["account"] == acc and x["status"] == "wait")


# ---------- teams

def test_a_team_member_without_group_right_gets_the_user_right(admin):
    nina = Browser()
    assert nina.login("nina").status_code == 403
    team(admin, "Others", [f"{DIR}|Something else"])
    assert nina.login("nina").status_code == 200 and nina.state()["role"] == "User"


def test_an_account_for_some_teams_is_hidden_from_the_others(admin, user, carol):
    t = team(admin)
    acc = account(admin, teams=[t])
    assert acc in [a["id"] for a in carol.state()["accounts"]]
    assert acc not in [a["id"] for a in user.state()["accounts"]]
    assert user.post(f"/api/accounts/{acc}/reveal", json={"env": "", "how": "show"}).status_code == 404


def test_a_team_in_use_cannot_be_deleted(admin):
    t = team(admin)
    account(admin, teams=[t])
    r = admin.delete(f"/api/teams/{t}")
    assert r.status_code == 409 and "svc-harbor" in r.json()["error"]


def test_team_names_are_unique(admin):
    team(admin)
    assert admin.post("/api/teams", json={"name": "Network", "groups": [f"{DIR}|Users"]}).status_code == 409


# ---------- approvals

def test_the_password_opens_only_after_someone_agrees(admin, user, carol):
    t = team(admin)
    acc = account(admin, approval={"by": t, "max": 8})
    assert user.post(f"/api/accounts/{acc}/reveal", json={"env": "", "how": "show"}).status_code == 403
    assert user.post("/api/asks", json={"account": acc, "why": "Push images", "hours": 24}).status_code == 400  # longer than allowed
    assert user.post("/api/asks", json={"account": acc, "why": "Push images", "hours": 4}).status_code == 200
    assert user.post("/api/asks", json={"account": acc, "why": "Again", "hours": 4}).status_code == 409
    x = ask_id(user, acc)
    assert user.post(f"/api/asks/{x}/approve").status_code == 403  # not their own
    assert carol.state()["asks"][0]["canAnswer"] is True  # the team named in the account answers
    assert carol.post(f"/api/asks/{x}/approve").status_code == 200
    assert admin.post(f"/api/asks/{x}/approve").status_code == 409  # answered once
    r = user.post(f"/api/accounts/{acc}/reveal", json={"env": "", "how": "show"})
    assert r.status_code == 200 and r.json()["value"] == "Secret-123"
    note = next(a for a in admin.state()["accounts"] if a["id"] == acc)["seenNote"]
    assert note.startswith("Bob User saw this password on") and note.endswith("Change it.")
    assert user.post(f"/api/asks/{x}/close").status_code == 200
    assert user.post(f"/api/accounts/{acc}/reveal", json={"env": "", "how": "show"}).status_code == 403
    assert admin.put(f"/api/accounts/{acc}", json={"name": "svc-harbor", "desc": "", "cats": [], "restricted": False, "pwMode": "one",
                                                   "passwords": {"": "New-456"}, "srv": [], "approval": {"by": t, "max": 8}}).status_code == 200
    assert next(a for a in admin.state()["accounts"] if a["id"] == acc)["seenNote"] == ""
    lines = " | ".join(audit())
    assert "bob@lab.test Access asked" in lines and "carol@lab.test Access approved" in lines and "bob@lab.test Access closed" in lines


def test_an_access_closes_by_itself(admin, user):
    acc = account(admin, approval={"by": "", "max": 1})
    user.post("/api/asks", json={"account": acc, "why": "Quick fix", "hours": 1})
    admin.post(f"/api/asks/{ask_id(user, acc)}/approve")
    sql("UPDATE access_request SET until = now() - interval '1 minute'")
    assert user.post(f"/api/accounts/{acc}/reveal", json={"env": "", "how": "show"}).status_code == 403
    assert user.state()["asks"][0]["how"] == "it closed by itself"


def test_admins_never_ask_and_refusals_carry_a_reason(admin, user):
    acc = account(admin, approval={"by": "", "max": 4})
    assert admin.post(f"/api/accounts/{acc}/reveal", json={"env": "", "how": "show"}).status_code == 200
    user.post("/api/asks", json={"account": acc, "why": "Look", "hours": 1})
    x = ask_id(user, acc)
    assert admin.post(f"/api/asks/{x}/refuse", json={"note": "Not today"}).status_code == 200
    a = user.state()["asks"][0]
    assert a["status"] == "refused" and a["note"] == "Not today" and a["byName"] == "Alice Admin"


def test_others_do_not_see_requests_they_cannot_answer(admin, user, carol):
    acc = account(admin, approval={"by": "", "max": 4})
    user.post("/api/asks", json={"account": acc, "why": "Look", "hours": 1})
    assert carol.state()["asks"] == []


# ---------- projects

def dates(a=0, b=7):
    d = dt.date.today()
    return (d + dt.timedelta(days=a)).isoformat(), (d + dt.timedelta(days=b)).isoformat()


def project_body(title="Move PostgreSQL", links=()):
    s, d = dates()
    return {"title": title, "why": "One database server", "objective": "IT Factory and GitLab on pg01.\nDone when both run there.", "start": s, "due": d, "links": list(links)}


def test_users_ask_and_admins_answer(admin, user):
    assert user.post("/api/projects", json=project_body()).status_code == 403
    assert user.post("/api/project-requests", json=project_body()).status_code == 200
    r = admin.state()["preqs"][0]
    assert r["status"] == "wait" and r["whoName"] == "Bob User"
    assert admin.post(f"/api/project-requests/{r['id']}/approve").status_code == 200
    assert admin.post(f"/api/project-requests/{r['id']}/approve").status_code == 409
    p = user.state()["projects"][0]
    assert p["owner"] == {"u": "bob@lab.test"} and p["adminName"] == "Alice Admin" and p["canChange"] is True
    assert [x["text"] for x in p["log"]] == ["Asked for by Bob User", "Approved by Alice Admin"]


def test_giving_a_project_away_keeps_it_visible_but_locked(admin, user, carol):
    carol.state()  # carol signed in once, so she can receive it
    user.post("/api/project-requests", json=project_body())
    admin.post(f"/api/project-requests/{admin.state()['preqs'][0]['id']}/approve")
    pid = user.state()["projects"][0]["id"]
    assert carol.put(f"/api/projects/{pid}/status", json={"status": "doing"}).status_code == 403
    assert user.put(f"/api/projects/{pid}/status", json={"status": "doing"}).status_code == 200
    assert user.post(f"/api/projects/{pid}/give", json={"to": "u|carol@lab.test"}).status_code == 200
    p = user.state()["projects"][0]
    assert p["canChange"] is False and "bob@lab.test" in p["past"] and p["log"][-1]["text"] == "Given to Carol User by Bob User"
    assert carol.put(f"/api/projects/{pid}/status", json={"status": "done"}).status_code == 200


def test_a_project_given_to_a_team(admin, carol, user):
    t = team(admin)
    pid = admin.post("/api/projects", json=project_body()).json()["id"]
    assert admin.post(f"/api/projects/{pid}/give", json={"to": f"t|{t}"}).status_code == 200
    assert carol.put(f"/api/projects/{pid}/status", json={"status": "wait"}).status_code == 200
    assert user.put(f"/api/projects/{pid}/status", json={"status": "done"}).status_code == 403


def test_hidden_accounts_stay_out_of_project_links(admin, user):
    acc = account(admin, restricted=True)
    pid = admin.post("/api/projects", json=project_body(links=[f"a|{acc}"])).json()["id"]
    assert next(p for p in admin.state()["projects"] if p["id"] == pid)["links"] == [f"a|{acc}"]
    assert user.state()["projects"][0]["links"] == []


def test_dates_must_be_in_order_and_view_is_remembered(admin, user):
    s, d = dates(5, 1)
    assert admin.post("/api/projects", json={**project_body(), "start": s, "due": d}).status_code == 400
    assert user.put("/api/me/prefs", json={"projects": "h"}).status_code == 200
    assert user.state()["prefs"] == {"projects": "h"}


def test_links_and_files_of_a_project(admin, user):
    pid = admin.post("/api/projects", json=project_body()).json()["id"]
    assert admin.post(f"/api/projects/{pid}/links", json={"name": "Issue", "url": "javascript:alert(1)"}).status_code == 400
    assert user.post(f"/api/projects/{pid}/links", json={"name": "Issue", "url": "https://gitlab.lab.test/x"}).status_code == 403
    assert admin.post(f"/api/projects/{pid}/links", json={"name": "Issue", "url": "https://gitlab.lab.test/x"}).status_code == 200
    assert admin.post(f"/api/projects/{pid}/files", files={"file": ("run.exe", b"MZ")}).status_code == 400
    assert admin.post(f"/api/projects/{pid}/files", files={"file": ("schema.svg", b"<svg onload=alert(1)/>")}).status_code == 200
    p = user.state()["projects"][0]
    assert p["urls"][0]["url"] == "https://gitlab.lab.test/x" and p["files"][0]["name"] == "schema.svg" and "data" not in p["files"][0]
    r = user.get(f"/api/projects/{pid}/files/{p['files'][0]['id']}")
    assert r.status_code == 200 and r.headers["content-type"] == "application/octet-stream" and r.headers["content-disposition"].startswith("attachment")
    assert admin.delete(f"/api/projects/{pid}/files/{p['files'][0]['id']}").status_code == 200
    assert [x["text"].split(":")[0] for x in admin.state()["projects"][0]["log"]][-3:] == ["Link added by Alice Admin", "File added by Alice Admin", "File removed by Alice Admin"]
