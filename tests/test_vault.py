import pytest
from conftest import audit, sql, whole_database
from sqlalchemy import text
from itfactory import crypto, db, pki

PW = "Very-Secret-Passw0rd"


def account(admin, **more):
    body = {"name": "svc-app", "desc": "An app", "passwords": {"": PW}, **more}
    r = admin.post("/api/accounts", json=body)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_reveal_is_recorded(admin, user):
    i = account(admin)
    assert user.post(f"/api/accounts/{i}/reveal", json={"how": "show"}).json() == {"value": PW}
    user.post(f"/api/accounts/{i}/reveal", json={"how": "copy"})
    assert [x for x in audit() if "bob@lab.test Password" in x] == ["bob@lab.test Password shown svc-app ", "bob@lab.test Password copied svc-app "]


def test_passwords_are_never_sent_with_the_pages_nor_stored_readable(admin, user):
    account(admin, key={"do": "new"})
    admin.post("/api/secrets", json={"kind": "password", "name": "mine", "value": "Personal-Passw0rd"})
    for b in (admin, user):
        page = b.get("/api/state").text
        assert PW not in page and "Personal-Passw0rd" not in page and "PRIVATE KEY" not in page
    everything = whole_database()
    assert PW not in everything and PW.encode().hex() not in everything and "Personal-Passw0rd" not in everything and "PRIVATE KEY" not in everything


def test_restricted_accounts_do_not_exist_for_users(admin, user):
    i = account(admin, restricted=True, key={"do": "new"})
    assert "svc-app" not in user.get("/api/state").text and "svc-app" in admin.get("/api/state").text
    for path in ("reveal", "key"):
        r = user.post(f"/api/accounts/{i}/{path}", json={})
        assert r.status_code == 404 and r.json()["error"] == user.post(f"/api/accounts/{'0' * 16}/{path}", json={}).json()["error"]


def test_one_password_per_environment(admin):
    i = account(admin, pwMode="env", passwords={"Production": "p1", "Lab": "p2", "Nowhere": "p3"})
    get = lambda env: admin.post(f"/api/accounts/{i}/reveal", json={"env": env})
    assert get("Production").json() == {"value": "p1"} and get("Lab").json() == {"value": "p2"} and get("Nowhere").status_code == 404 and get("").status_code == 404


def test_saving_without_a_password_keeps_it(admin):
    i = account(admin)
    assert admin.put(f"/api/accounts/{i}", json={"name": "svc-app", "desc": "changed", "passwords": {"": ""}}).status_code == 200
    assert admin.post(f"/api/accounts/{i}/reveal", json={}).json() == {"value": PW}


def test_two_accounts_cannot_share_a_name(admin):
    account(admin)
    assert admin.post("/api/accounts", json={"name": "svc-app"}).status_code == 409


def test_a_secret_moved_inside_the_database_cannot_be_read(admin):
    a, b = account(admin), account(admin, name="svc-other", passwords={"": "other"})
    sql("UPDATE account_password SET secret = (SELECT secret FROM account_password WHERE account_id = :a) WHERE account_id = :b", a=a, b=b)
    r = admin.post(f"/api/accounts/{b}/reveal", json={})
    assert r.status_code == 500 and PW not in r.text


def test_the_same_password_is_stored_differently_each_time(admin):
    account(admin), account(admin, name="svc-other")
    a, b = sql("SELECT secret FROM account_password")
    assert bytes(a[0]) != bytes(b[0])


def test_wrong_master_key_is_refused(admin):
    good = crypto._box
    try:
        crypto.use_key(crypto.parse_key(crypto.new_key()))
        with pytest.raises(crypto.KeyProblem, match="does not match"):
            db.check_key(db.db.engine)
    finally:
        crypto._box = good


def test_ssh_keys(admin, user):
    i = account(admin, key={"do": "new"})
    public = next(a for a in user.state()["accounts"] if a["id"] == i)["key"]
    private = user.post(f"/api/accounts/{i}/key").json()["value"]
    assert public.startswith("ssh-ed25519 ") and pki.read_ssh_private(private, "")[1] == " ".join(public.split()[:2])
    other, pub = pki.ssh_key("ed25519", "x")
    assert admin.put(f"/api/accounts/{i}", json={"name": "svc-app", "key": {"do": "import", "text": other}}).status_code == 200
    assert user.post(f"/api/accounts/{i}/key").json()["value"].strip() == other.strip()
    assert admin.put(f"/api/accounts/{i}", json={"name": "svc-app", "key": {"do": "import", "text": pub}}).status_code == 200
    assert user.post(f"/api/accounts/{i}/key").status_code == 404
    assert admin.put(f"/api/accounts/{i}", json={"name": "svc-app", "key": {"do": "import", "text": "not a key"}}).status_code == 400


def test_personal_secrets_are_for_their_owner_only(user, carol, admin):
    user.post("/api/secrets", json={"kind": "password", "name": "mine", "value": "abc"})
    i = user.state()["secrets"][0]["id"]
    assert user.post(f"/api/secrets/{i}/reveal", json={}).json() == {"value": "abc"}
    for other in (carol, admin):
        assert other.state()["secrets"] == []
        assert other.post(f"/api/secrets/{i}/reveal", json={}).status_code == 404 and other.delete(f"/api/secrets/{i}").status_code == 404


def test_admins_do_not_even_see_the_names_of_personal_secrets(user, admin):
    user.post("/api/secrets", json={"kind": "password", "name": "Doctor portal", "value": "abc"})
    i = user.state()["secrets"][0]["id"]
    user.post(f"/api/secrets/{i}/reveal", json={}), user.delete(f"/api/secrets/{i}")
    page = admin.get("/api/audit").text
    assert page.count("Personal secret") == 3 and "Doctor" not in page


def test_servers(admin, user):
    body = {"f": "web01.lab.test", "ip": "10.0.0.1, 10.0.0.2", "env": "Production", "cats": ["Web", "Web"]}
    i = admin.post("/api/servers", json=body).json()["id"]
    assert user.state()["servers"] == [{"id": i, "f": "web01.lab.test", "ip": "10.0.0.1, 10.0.0.2", "env": "Production", "cats": ["Web"]}]
    assert admin.post("/api/servers", json=body).status_code == 409
    for bad in ({"ip": "300.1.1.1"}, {"f": "not a name"}, {"env": "Nowhere"}):
        assert admin.post("/api/servers", json={**body, "f": "x.lab.test", **bad}).status_code == 400
    a = account(admin, srv=[i, "0" * 16])
    assert admin.state()["accounts"][0]["srv"] == [i]
    admin.delete(f"/api/servers/{i}")
    assert admin.state()["accounts"][0]["srv"] == [] and a


def test_tables_match_the_migrations():
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from itfactory.tables import Base
    with db.db.engine.connect() as c:
        assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
        assert c.scalar(text("SELECT version_num FROM alembic_version")) == db.newest_revision()
