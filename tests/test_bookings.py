"""1.5: cluster booking. Everyone books open AHV clusters; a conflict waits for an admin who did not ask; justifications and names encrypted."""
import datetime as dt
import json

import pytest
from conftest import _as, audit, sql, whole_database
from test_components import add

WHY = "NKP 2.12 workshop for a customer team, rebuilt each day."


def day(n):
    return (dt.date.today() + dt.timedelta(days=n)).isoformat()


@pytest.fixture
def ahv(admin):
    """Three AHV clusters, two open to booking, and one cluster of another kind."""
    ids = {n: add(admin, n, kind="AHV cluster") for n in ("poc1", "poc2", "prod")}
    ids["vs"] = add(admin, "vs", kind="VMware cluster")
    assert opened(admin, ids["poc1"], ids["poc2"]).status_code == 200
    return ids


def opened(b, *ids, max_days=30, opts=None):
    return b.put("/api/booking-settings", json={"clusters": {i: {"on": True, "note": "4 nodes"} for i in ids}, "maxDays": max_days,
                                                "opts": opts or ["NKP (Kubernetes)", "Flow Virtual Networking", "Other"]})


def book(b, cl, start=1, end=5, **more):
    return b.post("/api/bookings", json={"cl": cl, "start": day(start), "end": day(end), "what": "NKP (Kubernetes)", "why": WHY, **more})


def mine(b, i):
    return next(x for x in b.state()["book"]["list"] if x["id"] == i)


def test_open_clusters_and_who_sees_what(admin, user, carol, ahv):
    st = user.state()["book"]
    assert [c["name"] for c in st["clusters"]] == ["poc1", "poc2"] and st["maxDays"] == 30 and st["today"] == day(0)
    assert [c["name"] for c in admin.state()["book"]["clusters"]] == ["poc1", "poc2", "prod"]  # admins also see the closed ones, to open them
    assert opened(user, ahv["prod"]).status_code == 403
    assert book(user, [ahv["prod"]]).status_code == 400
    assert book(user, [ahv["vs"]]).status_code == 400
    r = book(user, [ahv["poc1"]], net="vlan", netText="VLAN 120")
    assert r.status_code == 200, r.text
    assert r.json()["st"] == "booked"
    x = mine(carol, r.json()["id"])  # the calendar is shared
    assert x | {"id": "", "log": []} == {"id": "", "who": "bob@lab.test", "whoName": "Bob User", "cl": [ahv["poc1"]], "start": day(1), "end": day(5),
                                         "what": "NKP (Kubernetes)", "size": "whole", "cpu": "", "mem": "", "disk": "", "net": "vlan", "netText": "VLAN 120",
                                         "rep": False, "after": "clean", "why": WHY, "st": "booked", "reason": "", "log": []}
    assert x["log"][0][1] == "asked by Bob User, booked at once"
    assert any("Cluster booked poc1" in a for a in audit())


def test_what_is_refused(user, ahv):
    p1, p2 = ahv["poc1"], ahv["poc2"]
    for body, words in [(dict(start=-1), "past"), (dict(start=5, end=4), "before the start"), (dict(end=31), "at most 30 days"),
                        (dict(what="Bitcoin mining"), "in the list"), (dict(size="part"), "how much"), (dict(why="short"), "at least 20"),
                        (dict(cl=[p1, p1]), "different")]:
        r = book(user, body.pop("cl", [p1]), **body)
        assert r.status_code == 400 and words in r.json()["error"], (body, r.text)
    assert book(user, [p1, p2, ahv["prod"]]).status_code == 400
    assert book(user, [p1], end=30).status_code == 200  # 30 days, the first one included
    r = book(user, [p2], size="part", cpu="32", disk="2.5", rep=True, net="none", netText="ignored")
    x = mine(user, r.json()["id"])
    assert (x["cpu"], x["mem"], x["disk"], x["rep"], x["netText"]) == ("32", "", "2.5", False, "")  # replication only between two clusters


def test_a_conflict_waits_for_another_admin(admin, user, carol, ahv):
    adam = _as("adam")
    a = book(user, [ahv["poc1"]], 2, 9).json()["id"]
    r = book(admin, [ahv["poc1"], ahv["poc2"]], 6, 12, what="Flow Virtual Networking", rep=True)
    assert r.json()["st"] == "wait"
    w = r.json()["id"]
    assert book(carol, [ahv["poc2"]], 12, 14).json()["st"] == "wait"  # crosses the waiting one too
    assert book(carol, [ahv["poc2"]], 15, 16).json()["st"] == "booked"
    assert mine(user, w)["log"][0][1] == "asked by Alice Admin, waits for an admin (crosses Bob User)"
    assert user.post(f"/api/bookings/{w}/approve").status_code == 403
    assert admin.post(f"/api/bookings/{w}/approve").status_code == 403  # not one's own
    assert adam.post(f"/api/bookings/{a}/approve").status_code == 400  # nothing to answer
    assert adam.post(f"/api/bookings/{w}/refuse", json={"reason": " "}).status_code == 400
    assert adam.post(f"/api/bookings/{w}/approve").status_code == 200
    x = mine(user, w)
    assert x["st"] == "booked" and x["rep"] is True and x["log"][-1][1] == "approved by Adam Admin"
    assert adam.post(f"/api/bookings/{w}/approve").status_code == 400
    v = book(user, [ahv["poc2"]], 7, 8).json()
    assert v["st"] == "wait"
    assert adam.post(f"/api/bookings/{v['id']}/refuse", json={"reason": "Flow tests that week"}).status_code == 200
    x = mine(user, v["id"])
    assert (x["st"], x["reason"]) == ("refused", "Flow tests that week")
    assert book(carol, [ahv["poc2"]], 7, 8).json()["st"] == "wait"  # a refused booking no longer counts, the approved one does
    assert any("Cluster booking refused poc2 Bob User" in a and "Flow tests that week" in a for a in audit())


def test_cancel_and_give_back(admin, user, carol, ahv):
    later = book(user, [ahv["poc1"]], 3, 4).json()["id"]
    assert carol.post(f"/api/bookings/{later}/cancel").status_code == 403
    assert user.post(f"/api/bookings/{later}/end").status_code == 400  # not started
    assert user.post(f"/api/bookings/{later}/cancel").status_code == 200
    assert mine(user, later)["st"] == "cancelled"
    assert user.post(f"/api/bookings/{later}/cancel").status_code == 400
    other = book(user, [ahv["poc1"]], 3, 4).json()["id"]
    assert admin.post(f"/api/bookings/{other}/cancel").status_code == 200  # an admin may cancel
    now = book(user, [ahv["poc2"]], 0, 6).json()["id"]  # starts today: in use
    assert user.post(f"/api/bookings/{now}/cancel").status_code == 400
    assert carol.post(f"/api/bookings/{now}/end").status_code == 403
    assert user.post(f"/api/bookings/{now}/end").status_code == 200
    assert mine(user, now)["end"] == day(0)
    assert book(carol, [ahv["poc2"]], 1, 3).json()["st"] == "booked"  # free again from tomorrow


def test_settings(admin, user, ahv):
    assert admin.put("/api/booking-settings", json={"clusters": {ahv["poc1"]: {"on": True, "note": "n"}, ahv["vs"]: {"on": True}, "nope": {"on": True}},
                                                    "maxDays": 10, "opts": [" NKP  (Kubernetes) ", "nkp (kubernetes)", "Other"]}).status_code == 200
    st = admin.state()["book"]
    assert st["maxDays"] == 10 and st["opts"] == ["NKP (Kubernetes)", "Other"]
    assert [(c["name"], c["on"], c["note"]) for c in st["clusters"]] == [("poc1", True, "n"), ("poc2", False, ""), ("prod", False, "")]
    assert book(user, [ahv["poc2"]]).status_code == 400
    assert book(user, [ahv["poc1"]], 1, 11).status_code == 400
    assert admin.put("/api/booking-settings", json={"clusters": {}, "maxDays": 0, "opts": ["x"]}).status_code == 400
    assert admin.put("/api/booking-settings", json={"clusters": {}, "maxDays": 5, "opts": []}).status_code == 400
    assert any("Cluster booking settings changed" in a for a in audit())


def test_encrypted_in_the_database(user, ahv):
    book(user, [ahv["poc1"]], netText="VLAN-SECRET-120", why="Justification that must stay encrypted, really.")
    everything = whole_database()
    assert "VLAN-SECRET-120" not in everything and "must stay encrypted" not in everything and "Bob User" not in everything
    assert "bob@lab.test" not in json.dumps(sql("SELECT who FROM booking")[0][0])


def test_a_new_master_key_opens_bookings(admin, user, ahv):
    from itfactory import crypto, db, dbmove
    from conftest import Browser
    i = book(user, [ahv["poc1"]], 2, 3).json()["id"]
    j = book(admin, [ahv["poc1"]], 3, 4).json()["id"]
    assert _as("adam").post(f"/api/bookings/{j}/refuse", json={"reason": "No"}).status_code == 200
    before = user.state()["book"]
    good, new = crypto._box, crypto.Box(crypto.parse_key(crypto.new_key()))
    try:
        assert dbmove.change_key(db.db.engine, good, new) > 2
        crypto._box = new
        db.check_key(db.db.engine)
        b = Browser()
        assert b.login("bob").status_code == 200
        assert b.state()["book"] == before and mine(b, i)["why"] == WHY
    finally:
        crypto._box = good


def test_a_1_4_database_is_upgraded_without_losing_anything(admin, user):
    """1.5 only adds the table booking. Taking the database back to 1.4 (revision 0010) and up again changes nothing that 1.4 had."""
    from alembic import command
    from sqlalchemy import inspect
    from test_encryption import content
    from test_licences import lic
    from itfactory import db
    content(admin, user)
    assert lic(admin, {"prod": "w22std", "serial": "AAAAA-BBBBB", "end": "2027-06-30"}).status_code == 200
    keep = lambda st: {k: v for k, v in st.items() if k != "book"}  # noqa: E731
    before, before_user = keep(admin.state()), keep(user.state())
    engine = db.db.engine
    with engine.begin() as c:
        command.downgrade(db._alembic(c), "0010")
    assert db.revision(engine) == "0010" and "booking" not in inspect(engine).get_table_names()
    db.migrate(engine)
    assert db.revision(engine) == db.newest_revision() == "0030"
    assert keep(admin.state()) == before and keep(user.state()) == before_user
    assert user.state()["book"]["list"] == [] and user.state()["book"]["opts"][0] == "NKP (Kubernetes)"
