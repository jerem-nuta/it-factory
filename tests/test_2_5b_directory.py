"""2.5b: a test of a directory says what is wrong and never ends in a 500, and the group of the maintenance admins is found while it is typed.

Jerem, 18 December, on his new install: "active drirectory test still 500 errors when not save" (17:12; his server ran 2.4e), and "for
maintenance group, the group is not shown when we type it" (17:14). The same on a real Samba AD in test_2_2_ad_samba.py, when one is given.
"""

import contextlib
import json

import pytest
from conftest import DIR, audit, sql
from ldap3.core.exceptions import LDAPNoSuchObjectResult

from itfactory import adpw, directory

NEW = {"id": "aabbccddeeff0011", "is_new": True, "name": "lab.test", "type": "Active Directory", "servers": ["dc1.lab.test", ""], "enc": "LDAPS",
       "user": "svc-it-factory@lab.test", "password": "played", "base": "", "attr": "", "ca": ""}


class _Conn:
    def unbind(self):
        return True


@pytest.fixture
def played(monkeypatch):
    """A domain controller that answers, and signs anyone in."""
    tried = []

    def _open(d, host, port, user, password, write=False):
        tried.append((host, user, password))
        return _Conn()

    @contextlib.contextmanager
    def _service(d, **kw):
        yield _Conn()

    monkeypatch.setattr(directory, "_open", _open)
    monkeypatch.setattr(directory, "service", _service)
    monkeypatch.setattr(directory, "_search", lambda conn, base, query, attributes, **kw: [{"type": "searchResEntry"}] * 3)
    return tried


def _steps(admin, **more):
    r = admin.post("/api/dirs/test", json={**NEW, **more})
    assert r.status_code == 200, r.text
    return [(x["ok"], x["s"]) for x in r.json()["steps"]]


def test_a_new_directory_is_tested_before_it_is_saved(admin, played):
    assert [ok for ok, _ in _steps(admin)] == [True, True, True, True]
    assert sql("SELECT count(*) FROM directory WHERE id = :i", i=NEW["id"]) == [(0,)]  # nothing is saved


def test_without_the_password_the_servers_are_tried_all_the_same(admin, played):
    for more in ({"password": ""}, {"user": ""}, {"user": "", "password": ""}):
        played.clear()
        steps = _steps(admin, **more)
        assert steps == [(True, "Passed"), (True, "Passed"), (False, "Type the service account and its password"), (None, "Not tested")]
        assert played == [("dc1.lab.test", "", "")]  # never half an account
    played.clear()  # an LDAP server may let anyone read
    assert [ok for ok, _ in _steps(admin, type="LDAP", user="", password="", base="dc=lab,dc=test")] == [True, True, True, True]


@pytest.mark.parametrize("where", ["_open", "_search"])
def test_an_error_nobody_foresaw_is_written_in_its_step(admin, played, monkeypatch, where):
    def odd(*a, **kw):
        raise TypeError("a server that answers \ud800 in its own way")
    monkeypatch.setattr(directory, where, odd)
    steps = _steps(admin)
    bad = steps[0 if where == "_open" else 3]
    assert bad[0] is False and "unexpected error, TypeError: a server that answers ? in its own way" in bad[1]
    assert "The log of the server has the details" in bad[1]


def test_check_now_of_the_ad_passwords_says_a_wrong_search_base(admin, played, monkeypatch):
    def policy(conn, conf):
        raise LDAPNoSuchObjectResult(result=32, description="noSuchObject", dn="", message="", response_type="searchResDone", response=None)
    monkeypatch.setattr(adpw, "policy", policy)

    @contextlib.contextmanager
    def service(d, **kw):
        c = _Conn()
        c.itfactory_server = ("dc1.lab.test", 636)
        yield c
    monkeypatch.setattr(directory, "service", service)
    r = admin.post(f"/api/adpw/{DIR}/check")
    assert r.status_code == 200, r.text
    assert r.json()["lines"][1] == {"ok": False, "t": "The directory refused a read (NoSuchObject): check the search base (DC=lab,DC=test) and the service account of lab.test, in Directories"}


# ---------- the group of the maintenance admins

GROUPS = {"IT-Factory-Maintenance": "Groups", "IT-Factory-Admins": "Groups", "Domain Admins": "Users", "VMware-IT": "Groups"}


@pytest.fixture
def groups(monkeypatch):
    """A directory with four groups, found as AD finds them: by a part of their name, whatever the case."""
    asked = []

    @contextlib.contextmanager
    def _service(d, **kw):
        yield _Conn()

    def _search(conn, base, query, attributes, **kw):
        asked.append((query, kw.get("limit"), kw.get("page")))
        text = query.rpartition("=")[2].rstrip(")").lower()
        mid = text.strip("*")
        ok = (lambda n: mid in n) if text.startswith("*") else (lambda n: n.startswith(mid)) if text.endswith("*") else (lambda n: n == text)
        return [{"type": "searchResEntry", "dn": f"CN={n},OU={ou},DC=lab,DC=test", "attributes": {"sAMAccountName": n}} for n, ou in GROUPS.items() if ok(n.lower())]
    monkeypatch.setattr(directory, "service", _service)
    monkeypatch.setattr(directory, "_search", _search)
    return asked


def _find(b, q, dir_id=DIR):
    return b.get("/api/maint-admins/groups", params={"dir": dir_id, "q": q})


def test_the_groups_of_the_directory_show_while_the_name_is_typed(maint, groups):
    r = _find(maint, "it")
    assert r.status_code == 200, r.text
    assert r.json() == {"groups": [{"n": "IT-Factory-Admins", "ou": "Groups"}, {"n": "IT-Factory-Maintenance", "ou": "Groups"}, {"n": "VMware-IT", "ou": "Groups"}]}  # those that start with it come first
    assert [x["n"] for x in _find(maint, "").json()["groups"]] == sorted(GROUPS, key=str.lower)  # before a letter is typed: the first ones
    assert _find(maint, "nobody").json() == {"groups": []}
    assert all(limit == 20 and page == 20 for _, limit, page in groups)  # light: 20 names, never their members
    assert "(sAMAccountName=it*)" in groups[0][0]


def test_what_is_typed_never_changes_the_question_to_the_directory(maint, groups):
    _find(maint, "a)(cn=*")
    assert r"\29\28cn=\2a" in groups[-1][0]


def test_only_maintenance_admins_look_for_a_group(user, admin, maint, groups):
    assert _find(user, "it").status_code == 403 and _find(admin, "it").status_code == 403
    assert _find(maint, "it", "0" * 16).json() == {"error": "Choose a directory."}


def test_a_directory_that_does_not_answer_is_said(maint, monkeypatch):
    def down(*a, **kw):
        raise directory.DirectoryProblem("dc1.lab.test: it does not answer")
    monkeypatch.setattr(directory, "service", down)
    r = _find(maint, "it")
    assert r.status_code == 503 and r.json()["error"] == "lab.test cannot be read. dc1.lab.test: it does not answer"
    # the name can be saved all the same, and it is said: the directory may be down the day it is set up
    r = maint.put("/api/maint-admins", json={"dir": DIR, "name": "IT-Factory-Maintenance"})
    assert r.status_code == 200 and r.json()["unread"] == "lab.test does not answer: the name of the group was not checked."
    assert any("Maintenance group changed" in a and "not checked in the directory" in a for a in audit())


def test_a_name_is_kept_as_the_directory_writes_it_and_a_wrong_one_is_refused(maint, groups):
    r = maint.put("/api/maint-admins", json={"dir": DIR, "name": " it-factory-maintenance "})
    assert r.status_code == 200 and r.json()["group"] == {"dir": DIR, "name": "IT-Factory-Maintenance"} and r.json()["unread"] == ""
    r = maint.put("/api/maint-admins", json={"dir": DIR, "name": "IT-Factory-Maintenence"})
    assert r.status_code == 400 and r.json()["error"] == "There is no group named IT-Factory-Maintenence in lab.test. Choose it in the list."
    assert json.loads(json.dumps(maint.get("/api/maint-admins").json()["group"])) == {"dir": DIR, "name": "IT-Factory-Maintenance"}
    assert maint.get("/api/maint-admins").json()["dirs"] == [{"id": DIR, "name": "lab.test"}]
