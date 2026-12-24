"""Tests run on a real PostgreSQL, in a database whose content they erase: set TEST_DATABASE_URL.

Active Directory is replaced here by a small list of people.
"""

import json
import os
import pathlib
import sys
import tempfile

URL = os.environ.get("TEST_DATABASE_URL", "postgresql://itfactory:itfactory@localhost:5432/itfactory_test")
if "test" not in URL.rpartition("/")[2]:
    sys.exit("The name of the test database must contain the word test: everything in it is erased.")
FOLDER = pathlib.Path(tempfile.mkdtemp(prefix="it-factory-test-"))
os.environ.update(ITFACTORY_DATABASE_URL=URL, ITFACTORY_DATA=str(FOLDER), ITFACTORY_KEY_FILE=str(FOLDER / "master.key"), ITFACTORY_HOST="it-factory.test", ITFACTORY_LIBRARY=str(FOLDER / "library"), TZ="UTC")

import pytest  # noqa: E402
from sqlalchemy import select, text  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

from itfactory import app as web_app, crypto, db, directory, envlines, memo, vmlists  # noqa: E402
from itfactory.routes.sign_in import set_emergency  # noqa: E402
from itfactory.tables import Directory, GroupRight  # noqa: E402

(FOLDER / "master.key").write_text(crypto.new_key())
DIR, DOMAIN, EMERGENCY = "d" * 16, "lab.test", "emergency-password-for-tests"
PEOPLE = {  # login: password, name, groups
    "alice": ("pw-alice", "Alice Admin", ["Admins"]),
    "adam": ("pw-adam", "Adam Admin", ["Admins", "Users"]),
    "bob": ("pw-bob", "Bob User", ["Users"]),
    "carol": ("pw-carol", "Carol User", ["Users", "Network"]),
    "nina": ("pw-nina", "Nina Nogroup", ["Something else"]),
}


def fake_sign_in(d, login, password):
    login = login.lower().removesuffix("@" + DOMAIN)
    person = PEOPLE.get(login)
    if not person or person[0] != password:
        return None
    return {"login": login, "id": f"{login}@{DOMAIN}", "upn": f"{login}@{DOMAIN}", "name": person[1], "groups": person[2]}


def erase(url=URL):
    engine = db.make_engine(url)
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE"))
        c.execute(text("CREATE SCHEMA public"))
    engine.dispose()


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    """An empty IT Factory with one directory, for each test."""
    from itfactory import nkpform

    monkeypatch.setattr(nkpform, "_answers", lambda ip: "")  # 2.7d: no test waits for sample addresses that never answer
    (FOLDER / "database.json").unlink(missing_ok=True)
    if db.db.engine is not None:
        db.db.engine.dispose()
    erase()
    engine = db.connect()
    db.migrate(engine)
    db.check_key(engine)
    with db.session() as s:
        s.add(Directory(id=DIR, name=DOMAIN, type="Active Directory", config={"servers": ["dc.lab.test"], "enc": "LDAPS"}))
        s.flush()
        s.add_all([GroupRight(dir_id=DIR, name="Admins", right="Admin"), GroupRight(dir_id=DIR, name="Users", right="User")])
        set_emergency(s, EMERGENCY)
        s.commit()
    monkeypatch.setattr(directory, "sign_in", fake_sign_in)
    monkeypatch.setattr(envlines, "addresses", lambda names: {})  # 2.5c: no test asks a resolver; test_2_5c_envlines.py gives its own answers
    monkeypatch.setattr(envlines, "names", lambda ips, servers: {})
    monkeypatch.setattr(envlines, "serves", lambda ips, domains: dict.fromkeys(ips))  # 2.6d: no DNS server answers in the tests
    web_app.redirect_to["https"] = None
    read, said = vmlists._read, {}

    def seen(s, ids):  # 2.6a: the VM lists are shared by every request: no page may change what it was given
        out = read(s, ids)
        said.update({id(x): (x, json.dumps(x.value, sort_keys=True)) for x in out.values()})
        return out
    monkeypatch.setattr(vmlists, "_read", seen)
    once, given = memo.once, {}

    def kept(s, what, key, tables, make, settings=()):  # and what memo.py gives, the same
        out = once(s, what, key, tables, make, settings)
        given.setdefault(id(out), (out, repr(out)))
        return out
    monkeypatch.setattr(memo, "once", kept)
    yield
    for out, was in given.values():
        assert repr(out) == was, "A page changed an answer that every request shares (itfactory/memo.py): copy it first."
    for x, was in said.values():
        assert json.dumps(x.value, sort_keys=True) == was, "A page changed a VM list that every request shares (itfactory/vmlists.py): copy the VM first."


APP = web_app.create()


class Browser(TestClient):
    def __init__(self):
        super().__init__(APP, base_url="https://it-factory.test", headers={"X-It-Factory": "1"}, raise_server_exceptions=False)

    def login(self, user, password=None):
        local = user == "emergency"
        return self.post("/api/login", json={"dir": "local" if local else DIR, "user": user, "password": password or (EMERGENCY if local else PEOPLE[user][0])})

    def state(self):
        return self.get("/api/state").json()


@pytest.fixture
def anyone():
    return Browser()


def _as(user):
    b = Browser()
    assert b.login(user).status_code == 200
    return b


@pytest.fixture
def admin():
    return _as("alice")


@pytest.fixture
def user():
    return _as("bob")


@pytest.fixture
def maint():
    """2.3: a maintenance admin: the emergency account (a local account, no phone code)."""
    return _as("emergency")


@pytest.fixture
def carol():
    return _as("carol")


def sql(query, **args):
    with db.session() as s:
        out = s.execute(text(query), args)
        rows = out.all() if out.returns_rows else []
        s.commit()
        return rows


def audit():
    """Activity as the application reads it: who, target and detail are encrypted in the database."""
    from itfactory.tables import Audit
    with db.session() as s:
        return [f"{x.who} {x.action} {x.target} {x.detail}" for x in s.scalars(select(Audit).order_by(Audit.at))]


def whole_database() -> str:
    """Everything in every table, as text, to look for leaks."""
    tables = [r[0] for r in sql("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")]
    return "\n".join(str(r) for t in tables for r in sql(f"SELECT t::text FROM {t} t"))
