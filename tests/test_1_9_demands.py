"""1.9: IT demands. Admins design and publish forms; people send demands; a manager approves; a team answers."""

from conftest import DIR, audit, sql, whole_database

RIGHTS = {f"{DIR}|Admins": "Admin", f"{DIR}|Users": "User", f"{DIR}|Network": "Manager"}  # Carol is a user and a manager


def network_team(admin):
    r = admin.post("/api/teams", json={"name": "Network team", "groups": [f"{DIR}|Network"]})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def subnet_form(team="", approve=True, who=None):
    return {"name": "New subnet", "cat": "Network", "descr": "A subnet and its VLAN.", "icon": "net", "approve": approve, "team": team, "time": "2 working days",
            "who": who or {"mode": "all", "teams": []},
            "fields": [
                {"id": "env", "kind": "list", "label": "Environment", "src": "ado", "data": "envs", "req": True},
                {"id": "size", "kind": "list", "label": "How many addresses", "src": "own", "opts": ["/26 · 62", "/24 · 254"], "req": True},
                {"id": "vlan", "kind": "yesno", "label": "I know the VLAN"},
                {"id": "vlanid", "kind": "number", "label": "VLAN", "min": 1, "max": 4094, "req": True, "when": {"f": "vlan", "op": "is", "v": "yes"}},
                {"id": "sol", "kind": "list", "label": "Solution", "src": "own", "opts": ["NKP", "NDB"], "new": True},
                {"id": "fw", "kind": "table", "label": "Firewall openings", "rows": 5,
                 "cols": [{"id": "to", "label": "To", "kind": "text"}, {"id": "port", "label": "Port", "kind": "number", "min": 1, "max": 65535},
                          {"id": "proto", "label": "Protocol", "kind": "list", "opts": ["TCP", "UDP"]}]},
                {"id": "h", "kind": "heading", "label": "Why"},
                {"id": "why", "kind": "long", "label": "Why", "req": True, "min": 10},
            ]}


def form_of(b, form_id):
    return next(f for f in b.state()["dem"]["admin"]["forms"] if f["id"] == form_id)


def demand(b, demand_id):
    return next(d for d in b.state()["dem"]["list"] if d["id"] == demand_id)


GOOD = {"env": "Production", "size": "/24 · 254", "vlan": False, "sol": "NDB", "why": "Three PostgreSQL clusters for the NDB tests.",
        "fw": [{"to": "AD", "port": "636", "proto": "TCP"}, {"to": "", "port": "", "proto": ""}]}


def test_admins_design_forms_and_publish_them(admin, user):
    assert user.post("/api/demand-forms", json=subnet_form()).status_code == 403
    bad = subnet_form()
    bad["fields"][3]["when"] = {"f": "why", "op": "is", "v": "x"}  # a field below
    assert "field above" in admin.post("/api/demand-forms", json=bad).json()["error"]
    bad = subnet_form()
    bad["fields"][1]["opts"] = ["A", "a"]
    assert "twice" in admin.post("/api/demand-forms", json=bad).json()["error"]
    bad = subnet_form()
    bad["fields"].append({"id": "p", "kind": "text", "label": "Name", "pattern": "("})
    assert "regular expression" in admin.post("/api/demand-forms", json=bad).json()["error"]

    r = admin.post("/api/demand-forms", json=subnet_form())
    assert r.status_code == 200, r.text
    fid = r.json()["id"]
    assert admin.post("/api/demand-forms", json=subnet_form()).status_code == 409  # same name
    assert user.state()["dem"]["forms"] == [] and "admin" not in user.state()["dem"]

    # a manager approves first, and nobody has the Manager right yet: refused, so that no demand waits forever
    assert "Manager right" in admin.post(f"/api/demand-forms/{fid}/publish").json()["error"]
    assert admin.put("/api/rights", json={"map": RIGHTS}).status_code == 200
    assert admin.post(f"/api/demand-forms/{fid}/publish").status_code == 200
    seen = user.state()["dem"]["forms"]
    assert [f["name"] for f in seen] == ["New subnet"] and seen[0]["cat"] == "Network" and seen[0]["approve"] and seen[0]["team"] == ""

    # the draft changes, people still see the published copy
    changed = subnet_form()
    changed["name"], changed["descr"] = "New subnet (lab)", "Changed"
    assert admin.put(f"/api/demand-forms/{fid}", json=changed).status_code == 200
    assert form_of(admin, fid)["changedSince"] and user.state()["dem"]["forms"][0]["name"] == "New subnet"
    assert admin.post(f"/api/demand-forms/{fid}/publish").status_code == 200
    assert user.state()["dem"]["forms"][0]["name"] == "New subnet (lab)" and not form_of(admin, fid)["changedSince"]
    assert admin.post(f"/api/demand-forms/{fid}/unpublish").status_code == 200
    assert user.state()["dem"]["forms"] == []
    log = "\n".join(audit())
    assert "IT demand form created New subnet" in log and "IT demand form published" in log and "IT demand form hidden" in log


def test_a_demand_from_sending_to_done(admin, user, carol):
    assert admin.put("/api/rights", json={"map": RIGHTS}).status_code == 200
    team = network_team(admin)
    fid = admin.post("/api/demand-forms", json=subnet_form(team=team)).json()["id"]
    assert admin.post(f"/api/demand-forms/{fid}/publish").status_code == 200

    send = lambda b, answers, **more: b.post("/api/demands", json={"form": fid, "answers": answers, **more})  # noqa: E731
    assert "needed" in send(user, {**GOOD, "why": ""}).json()["error"]
    assert "at least 10" in send(user, {**GOOD, "why": "short"}).json()["error"]
    assert "not in the list" in send(user, {**GOOD, "env": "Mars"}).json()["error"]
    assert "VLAN: this answer is needed" in send(user, {**GOOD, "vlan": True}).json()["error"]  # shown when "I know the VLAN" is yes
    assert "between 1 and 4094" in send(user, {**GOOD, "vlan": True, "vlanid": 5000}).json()["error"]
    assert "Protocol: choose one" in send(user, {**GOOD, "fw": [{"to": "AD", "port": 636, "proto": "ICMP"}]}).json()["error"]
    assert "in the past" in send(user, GOOD, needed="2020-01-01").json()["error"]

    r = send(user, {**GOOD, "vlanid": 115, "sol": "Objects"}, needed="2099-12-19")  # VLAN hidden: not kept; Objects is a new choice
    assert r.status_code == 200, r.text
    did, num = r.json()["id"], r.json()["num"]
    assert num == "DEM-0001"
    d = demand(user, did)
    assert d["st"] == "wait" and d["mine"] and not d["canApprove"] and d["team"] == "Network team" and d["needed"] == "2099-12-19"
    answers = {a["f"]: a for a in d["answers"]}
    assert "vlanid" not in answers and answers["env"]["show"] == "Production" and answers["sol"]["show"] == "Objects (new)"
    assert answers["fw"]["v"] == [{"to": "AD", "port": 636, "proto": "TCP"}] and answers["fw"]["show"] == "To AD, Port 636, Protocol TCP"
    assert form_of(admin, fid)["offers"][0]["v"] == "Objects"

    # Alice is an admin but not a manager; Bob asked; Carol is a manager
    assert admin.post(f"/api/demands/{did}/approve").status_code == 403
    assert user.post(f"/api/demands/{did}/approve").status_code == 403
    assert user.post(f"/api/demands/{did}/take").status_code == 403
    assert demand(carol, did)["canApprove"]
    assert carol.post(f"/api/demands/{did}/approve").status_code == 200
    assert carol.post(f"/api/demands/{did}/approve").status_code == 409  # already answered
    d = demand(user, did)
    assert d["st"] == "todo" and d["mgrName"] == "Carol User"

    # the team (Carol is in the Network group) takes it, writes, and marks it done
    assert demand(carol, did)["canWork"] and demand(carol, did)["myTeam"]
    assert carol.post(f"/api/demands/{did}/take").status_code == 200
    assert carol.post(f"/api/demands/{did}/take").status_code == 409
    assert user.post(f"/api/demands/{did}/messages", json={"text": "VLAN 115 would be ideal if free."}).status_code == 200
    assert carol.post(f"/api/demands/{did}/done", json={"text": "10.20.115.0/24 on VLAN 115"}).status_code == 200
    d = demand(user, did)
    assert d["st"] == "done" and d["takerName"] == "Carol User" and d["reason"] == "10.20.115.0/24 on VLAN 115"
    assert [x[2] for x in d["log"]] == ["Sent; a manager approves first", "Approved; to the Network team", "Taken by Carol User", "VLAN 115 would be ideal if free.",
                                        "Done: 10.20.115.0/24 on VLAN 115"]
    assert user.post(f"/api/demands/{did}/cancel").status_code == 409  # done: too late

    # a second demand: Carol asks, so she cannot approve her own; the team refuses another with a reason
    r2 = send(carol, GOOD)
    assert r2.json()["num"] == "DEM-0002"
    assert carol.post(f"/api/demands/{r2.json()['id']}/approve").status_code == 403
    assert carol.post(f"/api/demands/{r2.json()['id']}/cancel").status_code == 200
    r3 = send(user, GOOD).json()["id"]
    assert carol.post(f"/api/demands/{r3}/refuse", json={"text": ""}).status_code == 400
    assert carol.post(f"/api/demands/{r3}/refuse", json={"text": "No free VLAN this month"}).status_code == 200
    d = demand(user, r3)
    assert d["st"] == "refused" and d["reason"] == "No free VLAN this month"

    # Bob is in no team and not a manager: he sees only his own demands
    assert {x["num"] for x in user.state()["dem"]["list"]} == {"DEM-0001", "DEM-0003"}

    # the answers are encrypted in the database
    everything = whole_database()
    assert "Three PostgreSQL clusters" not in everything and "ideal if free" not in everything and "No free VLAN" not in everything
    log = "\n".join(audit())
    assert "IT demand sent DEM-0001 New subnet" in log and "IT demand approved" in log and "IT demand done" in log and "IT demand refused" in log


def test_new_choices_are_offered_to_the_admins(admin, user):
    fid = admin.post("/api/demand-forms", json=subnet_form(approve=False)).json()["id"]
    assert admin.post(f"/api/demand-forms/{fid}/publish").status_code == 200
    d = user.post("/api/demands", json={"form": fid, "answers": {**GOOD, "sol": "objects"}}).json()
    assert demand(user, d["id"])["st"] == "todo"  # no approval: straight to the team (here the admins)
    assert user.post("/api/demands", json={"form": fid, "answers": {**GOOD, "sol": "ndb"}}).status_code == 200  # same as NDB: not new
    offers = form_of(admin, fid)["offers"]
    assert [o["v"] for o in offers] == ["objects"]
    assert user.post(f"/api/demand-forms/{fid}/offers", json={"id": offers[0]["id"], "keep": True}).status_code == 403
    assert admin.post(f"/api/demand-forms/{fid}/offers", json={"id": offers[0]["id"], "keep": True}).status_code == 200
    f = form_of(admin, fid)
    assert f["offers"] == [] and next(x for x in f["fields"] if x["id"] == "sol")["opts"] == ["NKP", "NDB", "objects"]
    assert next(x for x in user.state()["dem"]["forms"][0]["fields"] if x["id"] == "sol")["opts"][-1] == "objects"
    # the admins answer when no team does
    assert demand(admin, d["id"])["canWork"]
    assert admin.post(f"/api/demands/{d['id']}/done", json={"text": ""}).status_code == 200


def test_who_can_ask_and_lists_from_itfactory(admin, user, carol):
    team = network_team(admin)
    form = subnet_form(approve=False, who={"mode": "teams", "teams": [team]})
    form["fields"] = [{"id": "t", "kind": "list", "label": "Team", "src": "ado", "data": "teams", "req": True},
                      {"id": "c", "kind": "multi", "label": "Clusters", "src": "ado", "data": "kind", "of": "AHV cluster"}]
    fid = admin.post("/api/demand-forms", json=form).json()["id"]
    assert admin.post(f"/api/demand-forms/{fid}/publish").status_code == 200
    assert user.state()["dem"]["forms"] == [] and len(carol.state()["dem"]["forms"]) == 1
    assert user.post("/api/demands", json={"form": fid, "answers": {"t": team}}).status_code == 404
    assert "not in the list" in carol.post("/api/demands", json={"form": fid, "answers": {"t": "nope"}}).json()["error"]
    r = carol.post("/api/demands", json={"form": fid, "answers": {"t": team}})
    assert r.status_code == 200, r.text
    assert demand(carol, r.json()["id"])["answers"][0]["show"] == "Network team"
    bad = dict(form, name="Other")
    bad["fields"] = [{"id": "c", "kind": "list", "label": "Clusters", "src": "ado", "data": "kind", "of": "No such type"}]
    assert "component type" in admin.post("/api/demand-forms", json=bad).json()["error"]


def test_a_1_8_database_is_upgraded_without_losing_anything(admin, user):
    """1.9 only adds the tables demand_form and demand. Back to 1.8 (revision 0011) and up again: nothing of 1.8 changes."""
    from alembic import command
    from sqlalchemy import inspect
    from test_encryption import content
    from itfactory import db
    content(admin, user)
    keep = lambda st: {k: v for k, v in st.items() if k != "dem"}  # noqa: E731
    before, before_user = keep(admin.state()), keep(user.state())
    engine = db.db.engine
    with engine.begin() as c:
        command.downgrade(db._alembic(c), "0011")
    assert db.revision(engine) == "0011" and "demand" not in inspect(engine).get_table_names()
    db.migrate(engine)
    assert db.revision(engine) == db.newest_revision() == "0028"
    assert keep(admin.state()) == before and keep(user.state()) == before_user
    assert {k: v for k, v in user.state()["dem"].items() if k != "subnetAsk"} == {"forms": [], "list": [], "opsAsk": []} and not user.state()["dem"]["subnetAsk"]["on"]
    assert sql("SELECT count(*) FROM demand_form")[0][0] == 0
