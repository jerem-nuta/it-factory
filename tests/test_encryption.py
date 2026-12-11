"""User names, the text that mentions people, and documents are encrypted in the database (1.3.0)."""

from conftest import DIR, Browser, sql, whole_database
from sqlalchemy import text
from strongbox import crypto, db, dbmove
from strongbox.tables import Directory, GroupRight
from test_vault import PW, account
from test_workflows import project_body

FILE = b"DIAGRAM-CONTENT-" * 64
READABLE = ["alice", "bob", "Alice Admin", "Bob User", "svc-app", "lucid.app", "Network diagram", "harbor-flows.drawio",
            "DIAGRAM-CONTENT", FILE.hex()[:64]]  # host names such as web77.lab.test are network data, not people: they stay readable


def content(admin, user):
    """A little of everything that names a person or holds a document."""
    i = account(admin)
    admin.post(f"/api/accounts/{i}/reveal", json={})
    sid = admin.post("/api/subnets", json={"name": "N", "cidr": "10.1.0.0/24"}).json()["id"]
    assert user.put(f"/api/subnets/{sid}/ips", json={"ip": "10.1.0.77", "fqdn": "web77.lab.test", "fn": "Web"}).status_code == 200
    pid = admin.post("/api/projects", json=project_body()).json()["id"]
    assert admin.post(f"/api/projects/{pid}/links", json={"name": "Network diagram", "url": "https://lucid.app/lucidchart/abc/edit"}).status_code == 200
    assert admin.post(f"/api/projects/{pid}/files", files={"file": ("harbor-flows.drawio", FILE)}).status_code == 200
    r = admin.post(f"/api/projects/{pid}/give", json={"to": "u|bob@lab.test"})
    assert r.status_code == 200, r.text
    return i, pid


def test_nothing_readable_is_left_in_the_database(admin, user):
    content(admin, user)
    everything = whole_database()
    for x in READABLE:
        assert x not in everything, x
    assert "n1." in everything  # the names are there, encrypted


def test_the_pages_still_show_everything(admin, user):
    i, pid = content(admin, user)
    st = admin.state()
    assert [a["name"] for a in st["accounts"]] == ["svc-app"]
    assert {p["id"] for p in st["persons"]} >= {"alice@lab.test", "bob@lab.test"}
    assert st["subnets"][0]["ips"][0]["owner"] == "bob@lab.test"
    p = next(x for x in st["projects"] if x["id"] == pid)
    assert p["urls"][0]["url"] == "https://lucid.app/lucidchart/abc/edit"
    assert admin.get(f"/api/projects/{pid}/files/{p['files'][0]['id']}").content == FILE
    assert admin.post(f"/api/accounts/{i}/reveal", json={}).json() == {"value": PW}


def test_activity_is_searched_by_whole_words_and_by_part_of_a_word(admin, user):
    content(admin, user)

    def find(q):
        r = admin.get("/api/audit", params={"q": q})
        assert r.status_code == 200, r.text
        return [x["action"] for x in r.json()["rows"]]

    assert "IP address taken" in find("web77.lab.test")  # whole word, through the index
    assert "IP address taken" in find("bob")  # part of bob@lab.test, also a word
    assert "IP address taken" in find("web7")  # part of a word: read and decrypted
    assert find("bob web77") == ["IP address taken"]
    assert find("nobody-has-this-word") == []


def test_a_new_master_key_encrypts_names_text_and_files_again(admin, user):
    i, pid = content(admin, user)
    good, new = crypto._box, crypto.Box(crypto.parse_key(crypto.new_key()))
    before = whole_database()
    try:
        assert dbmove.change_key(db.db.engine, good, new) > 10
        crypto._box = new
        db.check_key(db.db.engine)
        after = whole_database()
        assert good.name("bob@lab.test") in before and good.name("bob@lab.test") not in after and new.name("bob@lab.test") in after
        b = Browser()
        assert b.login("alice").status_code == 200
        st = b.state()
        p = next(x for x in st["projects"] if x["id"] == pid)
        assert st["subnets"][0]["ips"][0]["owner"] == "bob@lab.test" and p["urls"][0]["name"] == "Network diagram"
        assert b.get(f"/api/projects/{pid}/files/{p['files'][0]['id']}").content == FILE
        assert "IP address taken" in [x["action"] for x in b.get("/api/audit", params={"q": "bob"}).json()["rows"]]
    finally:
        crypto._box = good


def test_copies_and_backups_keep_the_values_encrypted(admin, user):
    content(admin, user)
    with db.db.engine.connect() as c:
        rows = c.execute(dbmove.select(dbmove.TABLES[[t.name for t in dbmove.TABLES].index("ip_address")])).mappings().all()
    assert rows[0]["owner"].startswith("n1.")
    names = [t.name for t in dbmove.TABLES]
    assert {"project", "project_file", "project_link", "team", "access_request"} <= set(names)  # missing from 1.2.0 backups


def test_the_upgrade_encrypts_what_1_2_0_stored(admin):
    """Go back to the 1.2.0 tables, put plain values in, then upgrade."""
    from alembic import command
    erase_all = "DROP SCHEMA public CASCADE; CREATE SCHEMA public"
    with db.db.engine.begin() as c:
        c.execute(text(erase_all))
        command.upgrade(db._alembic(c), "0003")
        c.execute(text("INSERT INTO person (id, name, dir_id, last_seen, prefs) VALUES ('carol@lab.test', 'Carol User', 'd', now(), '{}')"))
        c.execute(text("INSERT INTO audit (id, at, who, ip, action, target, detail) VALUES ('a1', now(), 'carol@lab.test', '10.0.0.9', 'IP address taken', '10.1.0.5', 'srv05.lab.test, for carol@lab.test')"))
        c.execute(text("INSERT INTO account (id, name, descr, cats, restricted, pw_mode, public_key, teams, seen_note) VALUES ('acc1', 'svc-old', '', '[]', false, 'one', '', '[]', 'Carol User saw this password')"))
        c.execute(text("INSERT INTO project (id, title, why, owner_user, owner_team, admin, start, due, status, links, past, created) VALUES ('p1', 'T', 'W', 'carol@lab.test', '', 'alice@lab.test', current_date, current_date, 'todo', '[]', '[\"bob@lab.test\"]', now())"))
        c.execute(text("INSERT INTO project_file (id, project_id, name, size, data, by, at) VALUES ('f1', 'p1', 'plan.pdf', 4, '\\x50444631', 'carol@lab.test', now())"))
    db.migrate(db.db.engine)
    db.check_key(db.db.engine)
    with db.session() as s:
        s.add(Directory(id=DIR, name="lab.test", type="Active Directory", config={"servers": ["dc.lab.test"], "enc": "LDAPS"}))
        s.flush()
        s.add_all([GroupRight(dir_id=DIR, name="Admins", right="Admin"), GroupRight(dir_id=DIR, name="Users", right="User")])
        s.commit()
    everything = whole_database()
    for x in ("carol", "Carol User", "svc-old", "srv05", "plan.pdf", "bob@lab.test"):
        assert x not in everything, x
    b = Browser()
    assert b.login("alice").status_code == 200
    st = b.state()
    assert any(p["id"] == "carol@lab.test" and p["name"] == "Carol User" for p in st["persons"])
    assert [a["name"] for a in st["accounts"]] == ["svc-old"]
    p = st["projects"][0]
    assert p["past"] == ["bob@lab.test"] and b.get(f"/api/projects/p1/files/{p['files'][0]['id']}").content == b"PDF1"
    assert [x["detail"] for x in b.get("/api/audit", params={"q": "srv05.lab.test"}).json()["rows"]] == ["srv05.lab.test, for carol@lab.test"]
    assert sql("SELECT count(*) FROM audit WHERE words <> '{}'")[0][0] >= 1
