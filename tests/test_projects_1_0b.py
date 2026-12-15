"""Projects in 1.0b: objective, documents and links from the start, dates, the Manager right and critical projects."""

import datetime as dt

from conftest import DIR, audit, whole_database
from test_workflows import dates, project_body

FILE = b"%PDF-1.4 request document"


def managers(admin):
    """The Network group gets the Manager right: Carol is a user and a manager. Alice stays an admin who is not a manager."""
    r = admin.put("/api/rights", json={"map": {f"{DIR}|Admins": "Admin", f"{DIR}|Users": "User", f"{DIR}|Network": "Manager"}})
    assert r.status_code == 200, r.text


def day(n):
    return (dt.date.today() + dt.timedelta(days=n)).isoformat()


def bobs_project(admin, **more):
    pid = admin.post("/api/projects", json={**project_body(), **more}).json()["id"]
    assert admin.post(f"/api/projects/{pid}/give", json={"to": "u|bob@lab.test"}).status_code == 200
    return pid


def project(who, pid):
    return next(p for p in who.state()["projects"] if p["id"] == pid)


def test_why_is_short_and_the_objective_is_needed(admin):
    assert admin.post("/api/projects", json={**project_body(), "why": "x" * 101}).status_code == 400
    assert admin.post("/api/projects", json={**project_body(), "objective": ""}).status_code == 400
    assert admin.post("/api/projects", json={**project_body(), "objective": "x" * 501}).status_code == 400
    r = admin.post("/api/projects", json={**project_body(), "urls": [{"name": "Flows", "url": "https://lucid.app/lucidchart/abc/edit"}]})
    assert r.status_code == 200
    p = project(admin, r.json()["id"])
    assert p["objective"] == "IT Factory and GitLab on pg01.\nDone when both run there." and [u["name"] for u in p["urls"]] == ["Flows"]
    assert admin.post("/api/projects", json={**project_body(), "urls": [{"name": "Bad", "url": "javascript:alert(1)"}]}).status_code == 400


def test_the_objective_can_be_changed_by_the_owner_only(admin, user, carol):
    pid = bobs_project(admin)
    assert carol.put(f"/api/projects/{pid}/objective", json={"objective": "Mine now"}).status_code == 403
    assert user.put(f"/api/projects/{pid}/objective", json={"objective": "Both on pg01 by Friday"}).status_code == 200
    assert project(user, pid)["objective"] == "Both on pg01 by Friday"


def test_a_request_brings_its_links_and_files_to_the_project(admin, user, carol):
    r = user.post("/api/project-requests", json={**project_body("Backups to Objects"), "urls": [{"name": "Plan", "url": "https://lucid.app/x"}]})
    assert r.status_code == 200, r.text
    rid = r.json()["id"]
    assert user.post(f"/api/project-requests/{rid}/files", files={"file": ("plan.pdf", FILE)}).status_code == 200
    assert carol.post(f"/api/project-requests/{rid}/files", files={"file": ("x.pdf", FILE)}).status_code == 403
    q = next(x for x in admin.state()["preqs"] if x["id"] == rid)
    assert q["objective"] and q["urls"] == [{"name": "Plan", "url": "https://lucid.app/x"}] and q["files"][0]["name"] == "plan.pdf"
    assert admin.get(f"/api/project-requests/{rid}/files/{q['files'][0]['id']}").content == FILE  # the admin reads it before answering
    assert carol.get(f"/api/project-requests/{rid}/files/{q['files'][0]['id']}").status_code == 404
    pid = admin.post(f"/api/project-requests/{rid}/approve").json()["id"]
    p = project(user, pid)
    assert p["objective"] == q["objective"] and p["urls"][0]["url"] == "https://lucid.app/x" and p["files"][0]["name"] == "plan.pdf"
    assert user.get(f"/api/projects/{pid}/files/{p['files'][0]['id']}").content == FILE
    assert user.post(f"/api/project-requests/{rid}/files", files={"file": ("late.pdf", FILE)}).status_code == 403  # answered: no more files


def test_owner_changes_dates_at_once(admin, user):
    pid = bobs_project(admin)
    assert user.put(f"/api/projects/{pid}/dates", json={"start": day(2), "due": day(1)}).status_code == 400
    assert user.put(f"/api/projects/{pid}/dates", json={"start": day(1), "due": day(20)}).status_code == 200
    p = project(user, pid)
    assert (p["start"], p["due"]) == (day(1), day(20)) and "Dates changed by Bob User" in p["log"][-1]["text"]


def test_only_managers_mark_projects_critical(admin, user, carol):
    managers(admin)
    pid = bobs_project(admin)
    assert carol.state()["manager"] is True and admin.state()["manager"] is False and user.state()["manager"] is False
    assert admin.put(f"/api/projects/{pid}/critical", json={"critical": True, "firm": day(10)}).status_code == 403  # admins are not managers
    assert user.put(f"/api/projects/{pid}/critical", json={"critical": True, "firm": day(10)}).status_code == 403
    assert carol.put(f"/api/projects/{pid}/critical", json={"critical": True, "firm": day(-30)}).status_code == 400
    assert carol.put(f"/api/projects/{pid}/critical", json={"critical": True, "firm": day(10)}).status_code == 200
    p = project(user, pid)
    assert p["critical"] and p["firm"] == day(10) and p["due"] == day(7)  # the estimated due date stays
    assert user.put(f"/api/projects/{pid}/dates", json={"start": day(11), "due": day(12)}).status_code == 400  # start after the due date
    assert user.put(f"/api/projects/{pid}/firm", json={"firm": day(12)}).status_code == 403
    assert carol.put(f"/api/projects/{pid}/firm", json={"firm": day(12)}).status_code == 200
    assert carol.put(f"/api/projects/{pid}/critical", json={"critical": False}).status_code == 200
    p = project(user, pid)
    assert not p["critical"] and p["firm"] == ""
    assert any("Project marked critical" in a for a in audit())


def test_others_ask_and_another_manager_answers(admin, user, carol):
    managers(admin)
    pid = bobs_project(admin)
    carol.put(f"/api/projects/{pid}/critical", json={"critical": True, "firm": day(10)})
    assert user.post(f"/api/projects/{pid}/due-requests", json={"firm": day(14), "why": ""}).status_code in (400, 422)
    assert user.post(f"/api/projects/{pid}/due-requests", json={"firm": day(14), "why": "The NAS arrives late"}).status_code == 200
    assert user.post(f"/api/projects/{pid}/due-requests", json={"firm": day(15), "why": "Again"}).status_code == 409  # one at a time
    assert carol.post(f"/api/projects/{pid}/due-requests", json={"firm": day(15), "why": "x"}).status_code in (400, 403)
    d = carol.state()["dreqs"][0]
    assert (d["whoName"], d["old"], d["new"], d["why"], d["status"]) == ("Bob User", day(10), day(14), "The NAS arrives late", "wait")
    assert admin.state()["dreqs"] == []  # an admin who is not a manager does not answer these
    assert admin.post(f"/api/due-requests/{d['id']}/approve").status_code == 403
    assert user.post(f"/api/due-requests/{d['id']}/approve").status_code == 403
    assert carol.post(f"/api/due-requests/{d['id']}/approve").status_code == 200
    p = project(user, pid)
    assert p["firm"] == day(14) and "asked by Bob User, approved by Carol User, manager" in p["log"][-1]["text"]
    assert carol.post(f"/api/due-requests/{d['id']}/approve").status_code == 409
    # refused, then cancelled
    user.post(f"/api/projects/{pid}/due-requests", json={"firm": day(20), "why": "More time"})
    d = next(x for x in user.state()["dreqs"] if x["status"] == "wait")
    assert carol.post(f"/api/due-requests/{d['id']}/refuse", json={"note": "Not this time"}).status_code == 200
    assert project(user, pid)["firm"] == day(14)
    user.post(f"/api/projects/{pid}/due-requests", json={"firm": day(21), "why": "Please"})
    d = next(x for x in user.state()["dreqs"] if x["status"] == "wait")
    assert carol.post(f"/api/due-requests/{d['id']}/cancel").status_code == 403
    assert user.post(f"/api/due-requests/{d['id']}/cancel").status_code == 200


def test_a_manager_who_asks_is_answered_by_another(admin, user, carol):
    """A manager never answers their own request: here the asker is not a manager, and the rule is checked on the server."""
    managers(admin)
    pid = bobs_project(admin)
    carol.put(f"/api/projects/{pid}/critical", json={"critical": True, "firm": day(10)})
    user.post(f"/api/projects/{pid}/due-requests", json={"firm": day(12), "why": "x"})
    assert admin.put("/api/rights", json={"map": {f"{DIR}|Admins": "Admin", f"{DIR}|Users": "Manager", f"{DIR}|Network": "Manager"}}).status_code == 200
    d = user.state()["dreqs"][0]
    assert user.post(f"/api/due-requests/{d['id']}/approve").status_code == 403  # Bob is a manager now, but it is his own request


def test_a_group_with_only_the_manager_right_signs_in_as_a_user(admin):
    assert admin.put("/api/rights", json={"map": {f"{DIR}|Admins": "Admin", f"{DIR}|Network": "Manager"}}).status_code == 200
    from conftest import Browser
    b = Browser()
    assert b.login("carol").status_code == 200
    st = b.state()
    assert st["role"] == "User" and st["manager"] is True


def test_requests_and_their_documents_are_encrypted(admin, user, carol):
    managers(admin)
    pid = bobs_project(admin)
    carol.put(f"/api/projects/{pid}/critical", json={"critical": True, "firm": day(10)})
    user.post(f"/api/projects/{pid}/due-requests", json={"firm": day(12), "why": "Waiting-For-The-NAS"})
    rid = user.post("/api/project-requests", json={**project_body("R"), "urls": [{"name": "Secret-Plan", "url": "https://lucid.app/secret-plan"}]}).json()["id"]
    user.post(f"/api/project-requests/{rid}/files", files={"file": ("hidden-name.pdf", b"Request-Document-Body")})
    everything = whole_database()
    for x in ("Waiting-For-The-NAS", "Secret-Plan", "secret-plan", "hidden-name", "Request-Document-Body", b"Request-Document-Body".hex()):
        assert x not in everything, x


def test_dates_are_checked_when_asking(admin, user):
    s, d = dates(5, 1)
    assert user.post("/api/project-requests", json={**project_body(), "start": s, "due": d}).status_code == 400
