"""2.2: the demo, opened from the menu in a window of its own. The real interface replays the answers of a sample lab.

An admin may replay both views (admin and user), anyone else the user view only. The recordings hold no secret,
and the demo page sends nothing to the API but its one reading of /api/demo.
"""

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEMO = ROOT / "itfactory" / "demo"


def test_an_admin_gets_both_views_a_user_only_hers(admin, user, anyone):
    a, u = admin.get("/api/demo"), user.get("/api/demo")
    assert a.status_code == 200 and set(a.json()) == {"admin", "user"}
    assert u.status_code == 200 and set(u.json()) == {"user"}
    assert anyone.get("/api/demo").status_code == 401
    assert a.headers["cache-control"] == "no-store"


def test_a_maintenance_admin_also_gets_the_maintenance_view(maint):
    """2.3: the Maintenance view has its own recording, for maintenance admins only."""
    v = maint.get("/api/demo").json()
    assert set(v) == {"admin", "user", "maint"} and v["maint"]["GET /api/state"]["body"]["mv"]["on"] is True
    assert "GET /api/maint-admins" in v["maint"] and "GET /api/maint-admins" not in v["admin"]


def test_the_demo_page_loads_the_demo_code_under_the_usual_rules(anyone):
    r = anyone.get("/demo")
    assert r.status_code == 200 and "/static/demo.js?v=" in r.text and "<script>" not in r.text
    assert "script-src 'self'" in r.headers["content-security-policy"]


def test_the_recordings_are_complete_and_hold_no_secret():
    for role in ("admin", "user", "maint"):
        rec = json.loads((DEMO / f"{role}.json").read_text(encoding="utf-8"))
        answers = {k: v for k, v in rec.items() if not k.startswith("_")}
        assert {"GET /api/public", "GET /api/state"} <= set(answers)
        assert all(v["status"] == 200 for v in answers.values()), role
        text = json.dumps(rec)
        assert not re.search(r"Demo-\w+-Passw0rd-\d", text), f"a sample password is in the {role} recording"
        assert "BEGIN PRIVATE KEY" not in text and "BEGIN OPENSSH PRIVATE KEY" not in text
    admin_state = json.loads((DEMO / "admin.json").read_text())["GET /api/state"]["body"]
    user_state = json.loads((DEMO / "user.json").read_text())["GET /api/state"]["body"]
    assert admin_state["role"] == "Admin" and user_state["role"] == "User"


def test_every_menu_offers_the_demo_except_inside_it():
    pages = [p for p in (ROOT / "frontend" / "pages").glob("*.html") if ">Sign out</a>" in p.read_text()]
    assert len(pages) > 40
    for p in pages:
        assert '<sc-if value="{{ demoMenu }}"><a href="/demo" onClick="{{ openDemo }}"' in p.read_text(), p.name
    app = (ROOT / "frontend" / "src" / "app.js").read_text()
    assert "demoMenu: !DEMO" in app and "window.open('/demo#Main', 'it-factory-demo', 'popup" in app


def test_the_demo_answers_changes_in_the_browser():
    shim = (ROOT / "frontend" / "src" / "demo-shim.js").read_text()
    # the only call that goes to the server is the reading of the recordings
    assert shim.count("real(") == 2 and "real('/api/demo'" in shim and "return real(input, o)" in shim
    assert "(FILE ? url.protocol !== 'file:' : url.origin !== location.origin) || path.startsWith('/static/')" in shim
    # opened from a folder on Windows, /api/state is file:///C:/api/state: the drive is taken off (frontend/test)
    assert "url.pathname.replace(/^\\/[A-Za-z]:(?=\\/)/, '')" in shim
    assert '"test": "node --test test/*.test.mjs"' in (ROOT / "frontend" / "package.json").read_text()
