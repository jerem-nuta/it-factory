"""2.3c: the Business view, for the members of a group with the Business right (nina's "Something else", carol's "Network")."""

import datetime as dt
import json

import pytest
import test_2_3c_map as m
from conftest import DIR, Browser, audit
from itfactory import db
from itfactory.tables import GroupRight


@pytest.fixture
def biz(admin):
    ids = m.lab()
    with db.session() as s:
        s.add_all([GroupRight(dir_id=DIR, name="Something else", right="Business"), GroupRight(dir_id=DIR, name="Network", right="Business")])
        s.commit()
    nina = Browser()
    assert nina.login("nina").status_code == 200
    return ids, nina


def test_someone_with_only_the_business_right_sees_only_the_business_view(biz, admin):
    ids, nina = biz
    st = nina.state()
    assert st["role"] == "Business" and st["biz"] is True and st["accounts"] == [] and st["elements"] == [] and st["subnets"] == []
    for path in ("/api/map/world", "/api/dr", "/api/storage", f"/api/clusters/{ids['anna']}/vms"):
        r = nina.get(path)
        assert r.status_code == 403 and "not part of the Business view" in r.json()["error"], path
    b = nina.get("/api/business").json()
    web = next(a for a in b["apps"] if a["name"] == "Web")
    assert (web["vms"], web["dr"], web["plans"], web["where"]) == (1, "all", ["rp-shop"], ["Paris · DC1 · anna"])  # sites from the Prism Central's region
    text = json.dumps(b)
    assert "10.120.0" not in text and "anna-1" not in text  # no address, no host


def test_a_business_use_case_is_a_project_request_an_admin_approves(biz, admin, user, carol):
    ids, nina = biz
    assert user.get("/api/business").status_code == 403  # bob is not in the business group
    assert carol.get("/api/business").status_code == 200  # carol is, on top of being a user
    body = {"what": "Online returns", "who": "Customer service, 40 people", "rto": "4 hours", "rpo": "1 hour", "envs": ["Production", "Test"],
            "needed": (dt.date.today() + dt.timedelta(days=60)).isoformat(), "why": "Returns by mail cost 12 euros each; online they cost 2."}
    assert "Say why" in nina.post("/api/business/requests", json=body | {"why": "need"}).json()["error"]
    assert "in the past" in nina.post("/api/business/requests", json=body | {"needed": "2020-01-01"}).json()["error"]
    r = nina.post("/api/business/requests", json=body)
    assert r.status_code == 200, r.text
    ask = r.json()["business"]["asks"][0]
    assert (ask["title"], ask["status"], ask["use"]["rto"], ask["use"]["envs"]) == ("Online returns", "wait", "4 hours", ["Production", "Test"])
    preq = next(x for x in admin.state()["preqs"] if x["id"] == r.json()["id"])
    assert preq["title"] == "Online returns" and preq["objective"].startswith("Business use case. Used by Customer service, 40 people. May stop 4 hours at most")
    assert admin.post(f"/api/project-requests/{preq['id']}/approve").status_code == 200
    b = nina.get("/api/business").json()
    assert b["asks"][0]["status"] == "approved" and any(p["title"] == "Online returns" for p in b["projects"])
    assert any(" Business use case asked Online returns" in x for x in audit())
