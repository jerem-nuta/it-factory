"""2.6k: the journal of a project: who writes, what is refused, a ticket closed, a planned line done."""

import datetime as dt

from conftest import audit, sql, whole_database


def project(admin, owner="bob@lab.test") -> str:
    r = admin.post("/api/projects", json={"title": "Upgrade cluster-a", "why": "AOS 7.5", "objective": "All hosts on 7.5", "start": "2026-12-01", "due": "2027-01-30"})
    assert r.status_code == 200, r.text
    assert admin.post(f"/api/projects/{r.json()['id']}/give", json={"to": f"u|{owner}"}).status_code == 200
    return r.json()["id"]


def notes(who) -> list[dict]:
    return who.state()["projects"][0]["notes"]


def test_the_owner_writes_and_everyone_reads(admin, user, carol):
    p = project(admin)
    tomorrow = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    for body in ({"kind": "done", "text": "Hosts 1 and 2 upgraded"}, {"kind": "ticket", "text": "The firmware of host 3", "party": "Nutanix", "num": "01234567", "url": "https://portal.nutanix.com/case/01234567"},
                 {"kind": "works", "text": "Host 3 is back"}, {"kind": "problem", "text": "Host 4 is slow"}, {"kind": "plan", "text": "Hosts 4 and 5", "day": tomorrow}):
        r = user.post(f"/api/projects/{p}/notes", json=body)
        assert r.status_code == 200, r.text
    assert carol.post(f"/api/projects/{p}/notes", json={"kind": "done", "text": "Not mine"}).status_code == 403
    seen = notes(carol)
    assert [n["kind"] for n in seen] == ["plan", "problem", "works", "ticket", "done"] and seen[0]["day"] == tomorrow and seen[3]["party"] == "Nutanix" and seen[0]["by"] == "Bob User" and not seen[0]["me"]
    assert notes(user)[0]["me"] and carol.get(f"/api/projects/{p}/notes").json()["notes"][4]["text"] == "Hosts 1 and 2 upgraded"
    acts = "\n".join(audit())
    assert "Project journal Upgrade cluster-a Ticket, with Nutanix, 01234567" in acts and "firmware" not in acts  # Activity says what, never the text
    assert "Hosts 1 and 2 upgraded" not in whole_database()


def test_a_ticket_is_closed_and_a_planned_line_is_done(admin, user):
    p = project(admin)
    user.post(f"/api/projects/{p}/notes", json={"kind": "ticket", "text": "Port 12 goes down", "party": "Network team"})
    user.post(f"/api/projects/{p}/notes", json={"kind": "plan", "text": "Move the cable", "day": dt.date.today().isoformat()})
    user.post(f"/api/projects/{p}/notes", json={"kind": "done", "text": "Looked at it"})
    done, plan, ticket = notes(user)
    for x in (plan, ticket):
        assert user.put(f"/api/projects/{p}/notes/{x['id']}", json={"done": True}).status_code == 200
    assert all(n["closed"] and n["closedMe"] for n in notes(user)[1:]) and notes(admin)[1]["closedBy"] == "Bob User"
    user.put(f"/api/projects/{p}/notes/{ticket['id']}", json={"done": False})
    assert notes(user)[2]["closed"] == 0
    assert user.put(f"/api/projects/{p}/notes/{done['id']}", json={"done": True}).status_code == 400
    admin.post(f"/api/projects/{p}/notes", json={"kind": "done", "text": "By Alice"})
    mine = notes(user)[0]
    assert user.delete(f"/api/projects/{p}/notes/{mine['id']}").status_code == 403 and admin.delete(f"/api/projects/{p}/notes/{ticket['id']}").status_code == 200
    assert user.delete(f"/api/projects/{p}/notes/{done['id']}").status_code == 200 and len(notes(user)) == 2


def test_what_is_refused(admin, user):
    p = project(admin)
    for body, why in (
        ({"kind": "done", "text": " "}, "Write what happened"),
        ({"kind": "other", "text": "Something"}, "Choose what kind"),
        ({"kind": "ticket", "text": "No name"}, "with whom"),
        ({"kind": "ticket", "text": "Bad link", "party": "Nutanix", "url": "javascript:alert(1)"}, "https://"),
        ({"kind": "plan", "text": "No day"}, "Choose the day"),
        ({"kind": "plan", "text": "Too old", "day": "2020-01-01"}, "from today on"),
        ({"kind": "done", "text": "New account, password: Summer-2026-Lab!"}, "looks like a password"),
        ({"kind": "done", "text": "curl -u admin:Summer2026 https://host"}, "looks like a password"),
    ):
        r = user.post(f"/api/projects/{p}/notes", json=body)
        assert r.status_code == 400 and why in r.json()["error"], (body, r.text)
    assert user.post(f"/api/projects/{p}/notes", json={"kind": "done", "text": "The password of the switch was changed, it is in the vault"}).status_code == 200
    assert user.post("/api/projects/none/notes", json={"kind": "done", "text": "Nowhere"}).status_code == 404 and user.get("/api/projects/none/notes").status_code == 404


def test_old_lines_come_on_demand_and_go_with_the_project(admin, user):
    p = project(admin)
    user.post(f"/api/projects/{p}/notes", json={"kind": "ticket", "text": "The oldest, still open", "party": "Nutanix"})
    for i in range(45):
        user.post(f"/api/projects/{p}/notes", json={"kind": "done", "text": f"Line {i}"})
    x = user.state()["projects"][0]
    assert len(x["notes"]) == 41 and x["older"] == 5 and x["notes"][-1]["text"] == "The oldest, still open"
    assert len(user.get(f"/api/projects/{p}/notes").json()["notes"]) == 46
    assert admin.delete(f"/api/projects/{p}").status_code == 200 and sql("select count(*) from project_note")[0][0] == 0
