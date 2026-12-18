"""2.5c: a new IT Factory starts with a welcome text and a notice (Jerem, 18 December 17:06: "write a default notice and welcome text (beta etc ..)")."""

from conftest import sql

from itfactory import db
from itfactory.routes import look


def _empty():
    """As after setup.sh: the tables, and nothing in them but the check of the master key."""
    sql("DELETE FROM audit")
    sql("DELETE FROM session")
    sql("DELETE FROM group_right")
    sql("DELETE FROM directory")
    sql("DELETE FROM setting WHERE key <> 'keycheck'")


def test_a_new_one_says_it_is_a_beta(anyone):
    _empty()
    for first in (True, False):  # once only: a second server that starts with it, or a restart, changes nothing
        with db.session() as s:
            assert look.first_texts(s) is first
            s.commit()
    seen = anyone.get("/api/public").json()["look"]
    assert seen["welcome"].startswith("Beta version.") and seen["notice"].count("\n") == 4 and seen["accept"] is False
    assert "Your actions are recorded with your name and IP address" in seen["notice"]


def test_the_texts_fit_their_boxes():
    assert len(look.FIRST["welcome"]) <= 200 and len(look.FIRST["notice"]) <= 800
    assert len(look.FIRST["notice"].splitlines()) == 5 and all(x.startswith("• ") for x in look.FIRST["notice"].splitlines())


def test_one_that_is_updated_keeps_its_own(admin):
    with db.session() as s:  # it has a directory and Activity, and nobody ever saved a sign-in page
        assert look.first_texts(s) is False
    assert admin.state()["look"]["welcome"] == "" and admin.state()["look"]["notice"] == ""
    # the page offers them all the same: Use the default texts
    assert admin.state()["look"]["first"] == look.FIRST


def test_a_page_emptied_on_purpose_stays_empty(admin):
    assert admin.post("/api/look", data={"side": "chars", "welcome": "", "notice": ""}).status_code == 200
    _empty_but_look()
    with db.session() as s:
        assert look.first_texts(s) is False


def _empty_but_look():
    for t in ("audit", "session", "group_right", "directory"):
        sql(f"DELETE FROM {t}")  # noqa: S608  names written here
