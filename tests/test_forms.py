import httpx
import pytest
from conftest import audit, whole_database
from strongbox import apiforms, web
from strongbox.net import Refused

OP = {"id": "createSubnet", "title": "Create a subnet", "path": "/api/v1/{zone}/subnets", "auto": "X-Request-Id", "roles": [], "area": "", "words": "", "fields": [
    {"id": "path:zone", "key": "zone", "in": "path", "type": "text", "required": True, "nf": "", "label": "Zone"},
    {"id": "body:name", "key": "name", "in": "body", "type": "text", "required": True, "nf": "", "maxLength": 10, "label": "Name"},
    {"id": "body:vlan", "key": "net.vlan", "in": "body", "type": "number", "int": True, "min": 1, "max": 4094, "nf": "", "label": "VLAN"},
    {"id": "body:list", "key": "tags[0].list", "in": "body", "type": "list", "nf": "", "label": "List"},
    {"id": "body:on", "key": "on", "in": "body", "type": "bool", "nf": "", "label": "On"},
    {"id": "body:key", "key": "key", "in": "body", "type": "text", "secret": True, "nf": "", "label": "Key"},
    {"id": "query:dry", "key": "dry", "in": "query", "type": "bool", "nf": "", "label": "Dry"},
    {"id": "header:Host", "key": "Host", "in": "header", "type": "text", "nf": "", "label": "Host"},
    {"id": "body:kind", "key": "kind", "in": "body", "type": "enum", "enum": ["A", "B"], "nf": "", "label": "Kind"},
    {"id": "body:only", "key": "only", "in": "body", "type": "text", "nf": "", "when": {"id": "body:kind", "is": "B"}, "label": "Only"}]}
ask = lambda *ids: [{"id": i, "label": i, "mode": "ask", "value": ""} for i in ids]  # noqa: E731
BASE = "https://api.lab.test:9440"


def test_the_request():
    r = apiforms.build(ask("path:zone", "body:name", "body:vlan", "body:list", "body:on", "query:dry") + [{"id": "body:kind", "label": "", "mode": "fixed", "value": "A"}], OP,
                       {"path:zone": "a/b", "body:name": "x", "body:vlan": "42", "body:list": "1, 2", "body:on": True, "query:dry": True, "body:only": "no"}, BASE)
    assert r["url"] == BASE + "/api/v1/a%2Fb/subnets?dry=true" and len(r["headers"]["X-Request-Id"]) == 36
    assert r["body"] == {"name": "x", "net": {"vlan": 42}, "tags": [{"list": ["1", "2"]}], "on": True, "kind": "A"}


def test_passwords_in_the_request_are_masked():
    r = apiforms.build(ask("path:zone", "body:name", "body:key"), OP, {"path:zone": "z", "body:name": "x", "body:key": "hunter2"}, BASE)
    assert r["body"]["key"] == "hunter2" and "hunter2" not in r["text"] and apiforms.MASK in r["text"]


@pytest.mark.parametrize("values", [{}, {"body:name": "x" * 11}, {"body:name": "x", "body:vlan": "5000"}, {"body:name": "x", "body:vlan": "abc"}, {"body:name": "x", "body:kind": "C"}, {"body:name": "x", "header:Host": "evil"}])
def test_wrong_values_are_refused(values):
    with pytest.raises(Refused):
        apiforms.build(ask(*[f["id"] for f in OP["fields"]]), OP, {"path:zone": "z", **values}, BASE)


@pytest.mark.parametrize("url", ["http://a.test", "https://a.test/path", "https://user:pw@a.test", "https://a.test?x=1", "ftp://a.test", "https://", "a.test", "https://a.test:99999"])
def test_only_the_start_of_an_https_address(url):
    with pytest.raises(Refused):
        apiforms.check_url(url)


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "169.254.169.254", "[::1]", "0.0.0.0"])
def test_strongbox_never_calls_itself(host):
    with pytest.raises(Refused):
        web.check_target(f"https://{host}/")


@pytest.fixture
def form(admin):
    m = admin.post("/api/models", json={"name": "Test", "ops": [OP]}).json()["id"]
    e = admin.post("/api/envs", json={"model": m, "name": "Lab", "url": BASE, "shared": True}).json()["id"]
    f = admin.post("/api/forms", json={"name": "New subnet", "model": m, "op": "createSubnet", "shared": True, "fields": ask("path:zone", "body:name")}).json()["id"]
    return {"model": m, "env": e, "form": f}


@pytest.fixture
def system(monkeypatch):
    calls = []

    def answer(request):
        calls.append(request)
        return httpx.Response(201, json={"made": True, "echo": request.headers.get("authorization", "")})

    monkeypatch.setattr(web, "check_target", lambda url: None)
    monkeypatch.setattr(web, "client", lambda cas, timeout=20, proxies=False: httpx.Client(transport=httpx.MockTransport(answer)))
    return calls


def send(who, form, account="bob@lab.test", password="pw-bob", **more):
    return who.post("/api/calls", json={"form": form["form"], "env": form["env"], "values": {"path:zone": "z", "body:name": "x"}, "account": account, "password": password, **more})


def test_a_call_is_made_with_the_persons_own_account(user, form, system):
    r = send(user, form)
    assert r.status_code == 200 and r.json()["ok"] and r.json()["result"] == "Created (201)"
    assert httpx.BasicAuth("bob@lab.test", "pw-bob")._auth_header == system[0].headers["authorization"]
    assert any("bob@lab.test API call sent New subnet" in x for x in audit())


def test_the_password_is_never_kept(user, form, system):
    send(user, form)
    assert "pw-bob" not in whole_database() and "pw-bob" not in user.get("/api/state").text


@pytest.mark.parametrize("account", ["root", "root@localhost", "root@pam", "admin@other.test", "emergency@local", "@lab.test"])
def test_local_accounts_are_refused(user, form, system, account):
    r = send(user, form, account=account)
    assert r.status_code == 400 and system == []


def test_nothing_is_sent_when_the_directory_refuses(user, form, system):
    for _ in range(5):
        assert send(user, form, password="nope").status_code == 400
    assert send(user, form).status_code == 429 and system == []  # cannot be used to guess passwords


def test_private_forms_and_environments(admin, user, carol, form, system):
    mine = user.post("/api/envs", json={"model": form["model"], "name": "Mine", "url": "https://mine.test", "shared": True}).json()["id"]
    assert "mine.test" not in carol.get("/api/state").text  # only admins can share
    assert send(carol, {**form, "env": mine}, account="carol@lab.test", password="pw-carol").status_code == 404
    assert carol.delete(f"/api/envs/{mine}").status_code == 404 and user.delete(f"/api/envs/{form['env']}").status_code == 403
    assert user.put(f"/api/forms/{form['form']}", json={"name": "x", "model": form["model"], "op": "createSubnet", "fields": []}).status_code == 403


def test_history_is_private(user, carol, admin, form, system):
    send(user, form)
    assert len(user.state()["calls"]) == 1 and carol.state()["calls"] == [] and len(admin.state()["calls"]) == 1


def test_a_password_cannot_be_saved_in_a_form(admin, form):
    r = admin.post("/api/forms", json={"name": "x", "model": form["model"], "op": "createSubnet", "fields": [{"id": "body:key", "label": "Key", "mode": "fixed", "value": "hunter2"}]})
    assert r.status_code == 400


def test_strange_models_are_refused(admin):
    for path in ("//evil.test/x", "https://evil.test", "/../x"):
        assert admin.post("/api/models", json={"name": "x", "ops": [{**OP, "path": path}]}).status_code == 400
