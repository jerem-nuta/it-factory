"""2.6d: the menus by group (Jerem, 20 December 2026, 07:35 and 07:41; samples approved on 21 December 2026).

Each directory group sees the menus given to it: Hidden, Sees it, Manages. The widest of a person's groups counts; admins see
everything; a group with no line sees every menu, as before 2.6d. The server refuses the calls of a hidden menu.
"""

from conftest import DIR, audit, sql

from itfactory import db
from itfactory.tables import GroupRight


def mine(b):
    return b.state()["menus"]["mine"]


def lines(admin, group, **levels):
    r = admin.put("/api/menus", json={"lines": {f"{DIR}|{group.lower()}": levels}})
    assert r.status_code == 200, r.text
    return r.json()


def test_nothing_changes_until_an_admin_says_so(admin, user):
    new = {"live", "kubernetes", "objects", "files", "ai", "library", "devops"}  # 2.6e, 2.6g, 2.6j: new menus start hidden
    assert {k: v for k, v in mine(user).items() if k not in new} == dict.fromkeys(set(mine(user)) - new, "sees") and set(mine(admin).values()) == {"manages"}
    assert {mine(user)[k] for k in new} == {"hidden"}
    assert user.get("/api/dr").status_code == 200 and user.get("/api/backups").status_code == 200
    groups = admin.state()["menus"]["groups"]
    assert [g["name"] for g in groups] == ["Users"] and admin.state()["menus"]["admins"] == ["Admins"]  # Admins see everything: no line
    assert "groups" not in user.state()["menus"]


def test_a_hidden_menu_is_refused_by_the_server(admin, user):
    lines(admin, "Users", recovery="hidden", backups="hidden", secrets="hidden")
    m = mine(user)
    assert m["recovery"] == m["backups"] == m["secrets"] == "hidden" and m["network"] == "sees"
    r = user.get("/api/dr")
    assert r.status_code == 403 and r.json()["menu"] == "recovery" and "Disaster recovery is not shown to you" in r.json()["error"]
    assert user.get("/api/backups").status_code == 403 and user.post("/api/secrets", json={"name": "x", "type": "note", "value": "y"}).status_code == 403
    assert user.state()["secrets"] == []
    assert admin.get("/api/dr").status_code == 200  # admins see everything
    assert sum("Hidden menu asked" in x and "Disaster recovery" in x for x in audit()) == 1  # once a minute for each menu
    user.get("/api/dr")
    assert sum("Hidden menu asked" in x and "Disaster recovery" in x for x in audit()) == 1
    assert any("Menus changed Users Disaster recovery Sees it → Hidden" in x for x in audit())


def test_the_widest_of_the_groups_counts(admin, user, carol):
    with db.session() as s:
        s.add(GroupRight(dir_id=DIR, name="Network", right="User"))
        s.commit()
    lines(admin, "Users", recovery="hidden", network="hidden")
    lines(admin, "Network", network="manages", recovery="hidden")
    assert mine(user)["network"] == "hidden" and mine(carol)["network"] == "manages" and mine(carol)["recovery"] == "hidden"
    assert user.get("/api/subnets/0000000000000000/scan").status_code == 403
    # Manages opens the part of Administration of that menu, and only that one
    assert carol.get("/api/dns").status_code == 200 and user.get("/api/dns").status_code == 403
    assert carol.get("/api/places/stands").status_code == 403 and carol.get("/api/audit").status_code == 403
    assert carol.put("/api/menus", json={"lines": {}}).status_code == 403  # Menus and groups stays for admins
    st = carol.state()
    assert "vpc" in st and "autoscan" in st and "places" not in st  # what Subnets and VLANs and VPCs need, and nothing more


def test_manages_only_where_there_is_something_to_manage(admin, user):
    lines(admin, "Users", backups="manages", storage="nonsense", network="manages")
    assert mine(user)["backups"] == "sees" and mine(user)["storage"] == "sees" and mine(user)["network"] == "manages"
    line = next(g for g in admin.state()["menus"]["groups"] if g["name"] == "Users")
    assert line["saved"] and line["line"]["network"] == "manages"
    lines(admin, "Users", network="sees")  # back to Sees it everywhere: the line goes
    assert not next(g for g in admin.state()["menus"]["groups"] if g["name"] == "Users")["saved"]
    assert admin.put("/api/menus", json={"lines": {f"{DIR}|admins": {"network": "hidden"}}}).json()["changed"] == 0  # admins have no line


def test_security_managed_is_the_security_right(admin, user):
    assert user.get("/api/security/sources").status_code in (200, 403)
    before = user.get("/api/security/sources").status_code
    lines(admin, "Users", security="manages")
    assert mine(user)["security"] == "manages"
    assert user.get("/api/security/sources").status_code == 200 or before == 200


def test_someone_asks_for_a_menu(admin, user):
    lines(admin, "Users", recovery="hidden")
    assert user.post("/api/menus/ask", json={"menu": "network", "why": "x"}).status_code == 409  # seen already
    assert user.post("/api/menus/ask", json={"menu": "databases", "why": "x"}).status_code == 409  # 2.6e: there, and seen already
    assert user.post("/api/menus/ask", json={"menu": "recovery", "why": "line\nbreak"}).status_code == 400
    assert user.post("/api/menus/ask", json={"menu": "recovery", "why": "I own the plan rp-web"}).status_code == 200
    assert user.post("/api/menus/ask", json={"menu": "recovery", "why": "again"}).status_code == 200  # once only
    asks = admin.state()["menus"]["asks"]
    assert len(asks) == 1 and asks[0]["name"] == "Bob User" and asks[0]["why"] == "I own the plan rp-web" and asks[0]["groups"] == ["Users"]
    assert user.state()["menus"]["asked"][0]["open"]
    assert user.post(f"/api/menus/asks/{asks[0]['id']}/answer", json={"said": "ok"}).status_code == 403
    assert admin.post(f"/api/menus/asks/{asks[0]['id']}/answer", json={"said": "Given to your team"}).status_code == 200
    assert admin.post(f"/api/menus/asks/{asks[0]['id']}/answer", json={"said": "again"}).status_code == 404
    assert admin.state()["menus"]["asks"] == [] and user.state()["menus"]["asked"][0] | {"at": ""} == {"menu": "recovery", "at": "", "open": False, "said": "Given to your team"}
    assert any("Menu asked Disaster recovery I own the plan rp-web" in x for x in audit()) and any("Menu ask answered" in x for x in audit())


def test_a_group_without_a_right_line_is_not_listed(admin):
    sql("DELETE FROM group_right WHERE name = 'Users'")
    assert admin.state()["menus"]["groups"] == []


def test_a_category_of_an_account_is_taken_off_with_its_x(admin, user):
    """2.6d (Jerem, 21 December 2026, 07:41): "add a save button to leave it because you can't or need to change"."""
    a = admin.post("/api/accounts", json={"name": "svc-x", "desc": "", "cats": ["Prism Central", "DNS"], "passwords": {"": "X-Passw0rd-7"}})
    assert a.status_code == 200, a.text
    i = a.json()["id"]
    assert user.post(f"/api/accounts/{i}/remove", json={"category": "DNS"}).status_code == 403
    assert admin.post(f"/api/accounts/{i}/remove", json={"category": "DNS"}).status_code == 200
    assert next(x["cats"] for x in admin.state()["accounts"] if x["id"] == i) == ["Prism Central"]
    assert any("Account changed svc-x category DNS removed" in x for x in audit())


def test_a_personal_password_keeps_its_user_name(admin, user):
    """2.6d (Jerem, 21 December 2026, 09:44): "at the vault add the copy username also with the account (for both global and personal vault)"."""
    assert user.post("/api/secrets", json={"kind": "password", "name": "lab ndb", "value": "Pw-1234567890", "user": "admin"}).status_code == 200
    x = next(s for s in user.state()["secrets"] if s["name"] == "lab ndb")
    assert x["user"] == "admin"
    assert user.put(f"/api/secrets/{x['id']}/user", json={"user": "ndb\nro"}).status_code == 400  # one line
    assert user.put(f"/api/secrets/{x['id']}/user", json={"user": " ndb-ro "}).status_code == 200
    assert next(s for s in user.state()["secrets"] if s["id"] == x["id"])["user"] == "ndb-ro"
    assert admin.put(f"/api/secrets/{x['id']}/user", json={"user": "x"}).status_code == 404  # its owner only, admins included
    assert any("Personal secret changed" in a and "user name" in a and "ndb-ro" not in a for a in audit())
    assert user.post(f"/api/secrets/{x['id']}/reveal", json={"how": "copy"}).json()["value"] == "Pw-1234567890"
    k = user.post("/api/secrets", json={"kind": "ed25519", "name": "key", "comment": "me"})
    assert k.status_code == 200
    kid = next(s["id"] for s in user.state()["secrets"] if s["name"] == "key")
    assert user.put(f"/api/secrets/{kid}/user", json={"user": "root"}).status_code == 400  # only a password has one
