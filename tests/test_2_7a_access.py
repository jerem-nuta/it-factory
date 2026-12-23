"""2.7a: the card Access: the accounts a person may use, on a server, an application, a VM and an environment (Jerem, 23 December 2026, 08:13).

It gives no right: what it lists is what the vault would show this person, and the password is asked as in the vault."""

from conftest import DIR, Browser, audit, sql
from test_2_5e_apps import again, made, pcs  # noqa: F401  the fixture is used by name

from itfactory import db, vmlists
from itfactory.core import put_setting
from itfactory.tables import Dependency, Element

PW = "Sup3r-Passw0rd"


def acc(admin, name, **more):
    r = admin.post("/api/accounts", json={"name": name, "passwords": {"": PW}, **more})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def server(admin, f, ip, env="Production"):
    r = admin.post("/api/servers", json={"f": f, "ip": ip, "env": env})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def team(admin, name, *groups):
    r = admin.post("/api/teams", json={"name": name, "groups": [f"{DIR}|{g}" for g in groups]})
    assert r.status_code == 200, r.text
    return r.json()["id"]



def card(b, ref):
    """{title: [(name, where, state)]} of one thing."""
    r = b.get("/api/access", params={"of": ref})
    assert r.status_code == 200, r.text
    return {g["title"]: [(x["name"], x["where"], x["st"]) for x in g["rows"]] for g in r.json()["groups"]}


def element(**kw) -> str:
    with db.session() as s:
        e = Element(**({"kind": "Application", "fqdns": [], "ips": []} | kw))
        s.add(e)
        s.commit()
        return e.id


def needs(a, b):
    with db.session() as s:
        s.add(Dependency(element_id=a, needs_id=b, kind="stop"))
        s.commit()


# ---------- a row of Environments, and an environment

def test_a_server_shows_its_accounts_those_of_its_application_and_of_its_environment(admin, user):
    web, other = server(admin, "web02.lab.example", "192.0.2.62"), server(admin, "dev01.lab.example", "192.0.2.70", "Lab")
    app = element(name="Online shop", env="Production")
    host = element(name="web02", kind="Linux server", fqdns=["web02.lab.example"])
    needs(app, host)
    acc(admin, "deploy", srv=[web])
    acc(admin, "svc-shop", els=[app])
    acc(admin, "svc-backup", envs=["Production"])
    acc(admin, "somewhere", srv=[other])
    want = [("deploy", "For this server", "ok"), ("svc-shop", "Comes from Online shop", "ok"), ("svc-backup", "Every server of Production", "ok")]
    for b in (admin, user):
        assert card(b, f"s:{web}") == {"": want}
    assert card(user, f"c:{host}") == {"": want}  # the page of the component is the same server
    assert card(user, f"s:{other}") == {"": [("somewhere", "For this server", "ok")]}
    assert card(user, "e:Production") == {"": [("svc-backup", "On its server", "ok")]}
    assert card(user, "e:Lab") == {}
    # a server that joins the environment later has it too
    late = server(admin, "web03.lab.example", "192.0.2.63")
    assert card(user, f"s:{late}") == {"": [("svc-backup", "Every server of Production", "ok")]}


def test_nobody_sees_more_than_in_the_vault(admin, user, carol):
    x = server(admin, "web02.lab.example", "192.0.2.62")
    t = team(admin, "Payroll", "Nobody-Here")
    acc(admin, "for-admins", srv=[x], restricted=True)
    acc(admin, "for-payroll", srv=[x], teams=[t])
    acc(admin, "for-all", envs=["Production"])
    for b in (user, carol):
        vault = {a["name"] for a in b.state()["accounts"]}
        assert {n for n, *_ in card(b, f"s:{x}")[""]} == vault == {"for-all"}
    assert [n for n, *_ in card(admin, f"s:{x}")[""]] == ["for-admins", "for-payroll", "for-all"]
    r = user.get("/api/access", params={"of": f"s:{x}"}).text
    assert PW not in r and "for-admins" not in r and "for-payroll" not in r


def test_what_a_person_may_not_see_does_not_exist(admin, user):
    hid = element(name="secret-app", restricted=True)
    row = server(admin, "secret-app", "192.0.2.9")
    for ref in (f"c:{hid}", f"s:{row}", "c:nothing", "s:nothing", "v:a:b", "e:Moon", "e:", "x:1", ""):
        assert user.get("/api/access", params={"of": ref}).status_code == 404, ref
    assert admin.get("/api/access", params={"of": f"c:{hid}"}).status_code == 200
    assert Browser().get("/api/access", params={"of": "e:Production"}).status_code == 401


def test_an_application_a_person_may_not_see_is_not_named(admin, user):
    x = server(admin, "web02.lab.example", "192.0.2.62")
    app, host = element(name="Project Falcon", restricted=True), element(name="web02", kind="Linux server", fqdns=["web02.lab.example"])
    needs(app, host)
    acc(admin, "svc-f", els=[app])
    assert card(user, f"s:{x}") == {"": [("svc-f", "Comes from an application", "ok")]}
    assert card(admin, f"s:{x}") == {"": [("svc-f", "Comes from Project Falcon", "ok")]}
    assert user.state()["accounts"][0]["els"] == [] and admin.state()["accounts"][0]["els"] == [app]


def test_the_menu_environments_hidden_hides_its_cards(admin, user):
    x, host = server(admin, "web02.lab.example", "192.0.2.62"), element(name="web02", kind="Linux server", fqdns=["web02.lab.example"])
    acc(admin, "deploy", srv=[x])
    with db.session() as s:
        put_setting(s, "menus", {"groups": {f"{DIR}|users": {"environments": "hidden"}}, "asks": False})
        s.commit()
    assert [user.get("/api/access", params={"of": r}).status_code for r in (f"s:{x}", "e:Production", f"c:{host}")] == [404, 404, 200]
    assert admin.get("/api/access", params={"of": f"s:{x}"}).status_code == 200


# ---------- an application

def test_an_application_its_database_and_its_servers(admin, user, pcs):  # noqa: F811
    _w, ids = pcs
    again(ids, "pc-anna")
    app = made("app")["Web"]["id"]
    assert user.get("/api/access", params={"of": f"c:{app}"}).status_code == 404  # of no team yet: its page is for admins
    sql("UPDATE element SET team = :t WHERE id = :i", t=team(admin, "Shop", "Users"), i=app)
    with db.session() as s:
        ips = {v["n"]: v["ips"][0] for kept in vmlists.every(s).values() for v in kept.vms if v.get("ips") and v["n"].startswith("web-0")}
    a, b = server(admin, "web-01.lab.test", ips["web-01"]), server(admin, "web-02.lab.test", ips["web-02"])
    dbs = element(name="orders", kind="PostgreSQL", env="Production")
    needs(app, dbs)
    dns = element(name="DNS", kind="DNS service", fqdns=["dc01.lab.test"])  # it uses it: the accounts of the DNS are not those of the application
    needs(app, dns)
    acc(admin, "svc-dc", srv=[server(admin, "dc01.lab.test", "192.0.2.99")])
    acc(admin, "svc-web", els=[app])
    acc(admin, "shop_app", els=[dbs])
    acc(admin, "postgres", use="PostgreSQL orders")  # its For is this database: nothing to link
    acc(admin, "deploy", srv=[a, b])
    assert card(user, f"c:{app}") == {"The application": [("svc-web", "", "ok")], "Its database, orders": [("postgres", "", "ok"), ("shop_app", "", "ok")],
                                      "Its servers": [("deploy", "web-01, web-02", "ok")]}
    # each of its servers has the account of the application, by its VM; the VM too
    assert card(user, f"s:{b}") == {"": [("deploy", "For this server", "ok"), ("svc-web", "Comes from Web", "ok")]}
    with db.session() as s:
        ref = next(r for kept in vmlists.every(s).values() for r, v in kept.rows if v["n"] == "web-02")
    assert card(user, ref) == {"": [("deploy", "For this server", "ok"), ("svc-web", "Comes from Web", "ok")]}


def test_an_account_whose_for_is_this_component(admin, user):
    pc = element(name="pc-1", kind="Prism Central")
    element(name="pc-10", kind="Prism Central")
    acc(admin, "admin", use="Prism Central pc-1")
    acc(admin, "admin", use="Prism Central pc-10")
    acc(admin, "admin", use="Prism Central pc-1, second")
    got = user.get("/api/access", params={"of": f"c:{pc}"}).json()
    assert [x["use"] for x in got["groups"][0]["rows"]] == ["Prism Central pc-1", "Prism Central pc-1, second"] and got["n"] == 2


# ---------- the password, and the approval

def test_the_password_comes_from_the_vault_with_its_approval(admin, user):
    x = server(admin, "web02.lab.example", "192.0.2.62")
    i = acc(admin, "root", srv=[x], approval={"by": "", "max": 4})
    row = lambda b: b.get("/api/access", params={"of": f"s:{x}"}).json()["groups"][0]["rows"][0]  # noqa: E731
    assert (row(user)["st"], row(user)["max"], row(user)["by"]) == ("ask", 4, "Admins") and row(admin)["st"] == "ok"
    assert user.post(f"/api/accounts/{i}/reveal", json={"how": "copy"}).status_code == 403
    assert user.post("/api/asks", json={"account": i, "why": "An update", "hours": 1}).status_code == 200
    assert row(user)["st"] == "wait"
    ask = admin.state()["asks"][0]["id"]
    admin.post(f"/api/asks/{ask}/approve")
    assert row(user)["st"] == "open" and row(user)["until"] > 0
    assert user.post(f"/api/accounts/{i}/reveal", json={"how": "copy", "env": row(user)["env"]}).json() == {"value": PW}
    sql("UPDATE access_request SET until = now() - interval '1 minute'")
    assert row(user)["st"] == "ask" and user.post(f"/api/accounts/{i}/reveal", json={"how": "copy"}).status_code == 403


def test_a_password_for_each_environment(admin, user):
    p, d = server(admin, "web02.lab.example", "192.0.2.62"), server(admin, "dev01.lab.example", "192.0.2.70", "Lab")
    r = admin.post("/api/accounts", json={"name": "deploy", "pwMode": "env", "passwords": {"Production": "Prod-Passw0rd", "Lab": "Dev-Passw0rd"}, "srv": [p, d]})
    i = r.json()["id"]
    for x, env, pw in ((p, "Production", "Prod-Passw0rd"), (d, "Lab", "Dev-Passw0rd")):
        got = user.get("/api/access", params={"of": f"s:{x}"}).json()["groups"][0]["rows"][0]
        assert (got["env"], got["has"]) == (env, True) and user.post(f"/api/accounts/{i}/reveal", json={"env": got["env"]}).json() == {"value": pw}


def test_one_team_copies_it_and_another_asks(admin, user, carol):
    """RBAC settings of an account: the team Network copies it (Carol), the others after an approval (Bob)."""
    a, every = team(admin, "Network", "Network"), team(admin, "All", "Users")
    i = acc(admin, "svc-pay", teams=[a, every], approval={"by": "", "max": 4, "free": [a]})
    assert admin.state()["accounts"][0]["approval"] == {"by": "", "max": 4, "free": [a]}
    assert carol.state()["accounts"][0]["ask"] is False and user.state()["accounts"][0]["ask"] is True
    assert carol.post(f"/api/accounts/{i}/reveal", json={}).json() == {"value": PW}
    assert user.post(f"/api/accounts/{i}/reveal", json={}).status_code == 403
    assert carol.post("/api/asks", json={"account": i, "why": "x", "hours": 1}).json()["error"] == "This account opens without asking."
    # everyone sees it, one team copies it at once
    admin.put(f"/api/accounts/{i}", json={"name": "svc-pay", "teams": [], "approval": {"by": "", "max": 4, "free": [a]}})
    assert carol.state()["accounts"][0]["ask"] is False and user.state()["accounts"][0]["ask"] is True
    assert admin.delete(f"/api/teams/{a}").status_code == 409  # it is used, even so
    # a team that does not see the account is never one that copies it at once
    admin.put(f"/api/accounts/{i}", json={"name": "svc-pay", "teams": [every], "approval": {"by": "", "max": 4, "free": [a, "gone"]}})
    assert admin.state()["accounts"][0]["approval"] == {"by": "", "max": 4}


# ---------- linking

def test_link_and_take_off(admin, user):
    app = element(name="Online shop")
    i = acc(admin, "svc-shop")
    assert admin.post(f"/api/accounts/{i}/add", json={"element": app}).status_code == 200
    assert admin.post(f"/api/accounts/{i}/add", json={"env": "Staging"}).status_code == 200
    assert admin.post(f"/api/accounts/{i}/add", json={"env": "Staging"}).status_code == 200  # twice is once
    one = admin.state()["accounts"][0]
    assert (one["els"], one["envs"]) == ([app], ["Staging"]) and sql("SELECT count(*) FROM account_place")[0][0] == 2
    assert admin.put(f"/api/accounts/{i}", json={"name": "svc-shop", "desc": "changed"}).status_code == 200  # a script that does not know the fields: they stay
    assert (admin.state()["accounts"][0]["els"], admin.state()["accounts"][0]["envs"]) == ([app], ["Staging"])
    assert admin.post(f"/api/accounts/{i}/remove", json={"element": app}).status_code == 200
    assert admin.put(f"/api/accounts/{i}", json={"name": "svc-shop", "els": [], "envs": ["Production", "Moon"]}).status_code == 200
    assert (admin.state()["accounts"][0]["els"], admin.state()["accounts"][0]["envs"]) == ([], ["Production"])
    said = [x.split(" Account changed ", 1)[1] for x in audit() if " Account changed " in x]
    assert said == ["svc-shop shows on Online shop", "svc-shop shows on Staging", "svc-shop ", "svc-shop no longer shows on Online shop", "svc-shop shows on Production"]
    for body in ({"element": "nothing"}, {"env": "Moon"}):
        assert admin.post(f"/api/accounts/{i}/add", json=body).status_code == 404
    assert user.post(f"/api/accounts/{i}/add", json={"env": "Production"}).status_code == 403


def test_a_component_deleted_takes_its_links_and_the_account_stays(admin):
    app = element(name="Online shop")
    acc(admin, "svc-shop", els=[app])
    assert admin.delete(f"/api/components/{app}").status_code == 200
    assert admin.state()["accounts"][0]["els"] == [] and sql("SELECT count(*) FROM account_place")[0][0] == 0

