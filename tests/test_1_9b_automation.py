"""1.9b: automation of IT demands. After approval, IT Factory calls other systems with the answers, as the form says.

A small HTTPS server stands for Prism Central and AWX: it keeps what it receives and answers as they do."""

import base64
import datetime as dt
import ipaddress
import json
import ssl
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from conftest import DIR, audit
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from itfactory import automation, web

RIGHTS = {f"{DIR}|Admins": "Admin", f"{DIR}|Users": "User", f"{DIR}|Network": "Manager"}  # Carol: user, manager, in the Network team
PW = "Svc-Auto-Passw0rd-42"


def _cert(name, key, issuer, ikey, ca):
    now = dt.datetime.now(dt.timezone.utc)
    b = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])).issuer_name(issuer)
         .public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(days=1))
         .not_valid_after(now + dt.timedelta(days=30)).add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True))
    if not ca:
        b = b.add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), critical=False)
    return b.sign(ikey, hashes.SHA256())


@pytest.fixture
def api(tmp_path, monkeypatch):
    """The stand-in API. seen: every request; fail: paths that answer 500."""
    rk, lk = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())
    root = _cert("LAB-ROOT", rk, x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "LAB-ROOT")]), rk, True)
    leaf = _cert("api", lk, root.subject, rk, False)
    (tmp_path / "c.pem").write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
    (tmp_path / "k.pem").write_bytes(lk.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    box = {"seen": [], "fail": set(), "job": "successful", "ask": False}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _answer(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n).decode() if n else ""
            box["seen"].append({"method": self.command, "path": self.path, "headers": dict(self.headers), "body": json.loads(body) if body else None})
            if self.path in box["fail"]:
                code, out = 500, {"message": "internal error"}
            elif self.command == "POST" and self.path == "/api/networking/v4.0/config/subnets":
                code, out = 202, {"data": {"extId": "task-123"}}
            elif self.command == "GET" and self.path == "/api/networking/v4.0/config/subnets":  # 2.0b: what a dry run sends instead
                code, out = 200, {"data": [{"name": "net-old"}]}
            elif self.command == "GET" and self.path == "/api/v2/job_templates/7/launch/":  # 2.0b: may it run in check mode?
                code, out = 200, {"ask_job_type_on_launch": box["ask"], "can_start_without_user_input": True}
            elif self.command == "GET" and self.path == "/api/net/subnets":
                code, out = 405, {"detail": "Method not allowed"}
            elif self.command == "GET" and self.path == "/api/net/subnets/gone":
                code, out = 404, {"detail": "no"}
            elif self.path.startswith("/api/prism/v4.0/config/tasks/"):
                code, out = 200, {"data": {"status": "SUCCEEDED", "entity": "subnet-9"}}
            elif self.path == "/api/v2/job_templates/7/launch/":
                code, out = 201, {"job": 42, "status": "pending"}
            elif self.path == "/api/v2/jobs/42/":
                code, out = 200, {"id": 42, "status": box["job"]}
            elif self.path == "/api/net/subnets":
                code, out = 201, {"id": "m-1"}
            else:
                code, out = 404, {"message": "no"}
            data = json.dumps(out).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = _answer

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(tmp_path / "c.pem", tmp_path / "k.pem")
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(web, "check_target", lambda url: None)  # 127.0.0.1 is refused by default
    monkeypatch.setattr(automation, "INLINE", True)
    monkeypatch.setattr(automation, "AWX_EVERY", 0)
    box["base"] = f"https://127.0.0.1:{srv.server_address[1]}"
    box["root"] = root.public_bytes(serialization.Encoding.PEM).decode()
    yield box
    srv.shutdown()


def setup(admin, api):
    assert admin.put("/api/rights", json={"map": RIGHTS}).status_code == 200
    team = admin.post("/api/teams", json={"name": "Network team", "groups": [f"{DIR}|Network"]}).json()["id"]
    assert admin.post("/api/certificates/trust", json={"pem": api["root"]}).status_code == 200
    acc = admin.post("/api/accounts", json={"name": "svc-auto", "desc": "Automation", "passwords": {"": PW}})
    assert acc.status_code == 200, acc.text
    held = admin.post("/api/accounts", json={"name": "admin-held", "desc": "Needs approval", "passwords": {"": "Other-Passw0rd-1"}, "approval": {"by": "", "max": 4}})
    return team, acc.json()["id"], held.json()["id"]


FIELDS = [
    {"id": "env", "kind": "list", "label": "Environment", "src": "ado", "data": "envs", "req": True},
    {"id": "name", "kind": "text", "label": "Name", "req": True},
    {"id": "vlan", "kind": "number", "label": "VLAN", "min": 1, "max": 4094, "req": True},
]


def steps(base, acc):
    return [
        {"name": "Create the subnet", "how": "http", "base": base, "auth": "basic", "acc": acc, "env": "", "method": "POST", "path": "/api/networking/v4.0/config/subnets",
         "headers": [{"k": "X-Demand", "v": "{{demand.num}}"}], "body": '{"name": "{{name}}", "vlanId": {{vlan}}, "env": "{{env}}", "who": "{{demand.whoName}}"}',
         "ok": "200-299", "keep": [{"name": "task", "path": "$.data.extId"}]},
        {"name": "Wait for the task", "how": "http", "base": base, "auth": "basic", "acc": acc, "method": "GET", "path": "/api/prism/v4.0/config/tasks/{{s1.task}}",
         "keep": [{"name": "entity", "path": "$.data.entity"}]},
        {"name": "Run the playbook", "how": "awx", "base": base, "auth": "bearer", "acc": acc, "tpl": 7, "vars": '{"vlan": {{vlan}}, "subnet": "{{s2.entity}}"}', "wait": True},
    ]


def form(team, auto):
    return {"name": "New subnet", "cat": "Network", "icon": "net", "approve": True, "team": team, "who": {"mode": "all", "teams": []}, "fields": FIELDS, "auto": auto}


def demand(b, did):
    return next(d for d in b.state()["dem"]["list"] if d["id"] == did)


def test_checks_when_designing(admin, api):
    team, acc, held = setup(admin, api)
    base = api["base"]

    def err(auto):
        r = admin.post("/api/demand-forms", json=form(team, auto))
        assert r.status_code == 400, r.text
        return r.json()["error"]
    s = steps(base, acc)
    assert "not a field of this form" in err({"on": True, "steps": [{**s[0], "body": '{"x": "{{nope}}"}'}]})
    assert "earlier step" in err({"on": True, "steps": [{**s[0], "path": "/x/{{s2.task}}"}]})
    assert "vault account" in err({"on": True, "steps": [{**s[0], "headers": [{"k": "Authorization", "v": "Basic abc"}]}]})
    assert "https" in err({"on": True, "steps": [{**s[0], "base": "http://127.0.0.1"}]})
    assert "stays on" in err({"on": True, "steps": [{**s[0], "path": "//evil.example/x"}]})
    assert "not valid JSON" in err({"on": True, "steps": [{**s[0], "body": '{"name": "{{name}}",}'}]})
    assert "keeps no value" in err({"on": True, "steps": [s[0], {**s[1], "path": "/t/{{s1.nothing}}"}]})
    assert "Add a step" in err({"on": True, "steps": []})

    # a draft may be unfinished; publishing checks the accounts
    fid = admin.post("/api/demand-forms", json=form(team, {"on": True, "when": "approved", "steps": [{**s[0], "acc": held}]})).json()["id"]
    assert "approval" in admin.post(f"/api/demand-forms/{fid}/publish").json()["error"]

    # what a demand would send, without sending it
    r = admin.post("/api/demand-forms/automation/preview", json={"fields": FIELDS, "auto": {"on": True, "steps": s}, "answers": {"env": "Production", "name": "net-a", "vlan": 120}})
    calls = r.json()["calls"]
    assert calls[0]["text"].startswith(f"POST {base}/api/networking/v4.0/config/subnets\nX-Demand: DEM-0000") and '"vlanId": 120' in calls[0]["text"]
    assert calls[1]["text"] == f"GET {base}/api/prism/v4.0/config/tasks/%E2%80%B9s1.task%E2%80%BA"
    assert '"subnet": "‹s2.entity›"' in calls[2]["text"] and "/api/v2/job_templates/7/launch/" in calls[2]["text"]
    assert api["seen"] == []  # nothing was sent


def test_it_runs_by_itself_after_approval_and_marks_the_demand_done(admin, user, carol, api):
    team, acc, _ = setup(admin, api)
    fid = admin.post("/api/demand-forms", json=form(team, {"on": True, "when": "approved", "done": True, "steps": steps(api["base"], acc)})).json()["id"]
    assert admin.post(f"/api/demand-forms/{fid}/publish").status_code == 200
    r = user.post("/api/demands", json={"form": fid, "answers": {"env": "Production", "name": 'net "a" / b', "vlan": 120}})
    did = r.json()["id"]
    d = demand(carol, did)
    assert d["auto"] and d["plan"][0].endswith("POST " + api["base"] + "/api/networking/v4.0/config/subnets (creates)") and d["runs"] == []  # the manager sees what will run
    assert user.post(f"/api/demands/{did}/run").status_code == 403
    assert api["seen"] == []

    assert carol.post(f"/api/demands/{did}/approve").status_code == 200
    seen = api["seen"]
    assert [(x["method"], x["path"]) for x in seen] == [("POST", "/api/networking/v4.0/config/subnets"), ("GET", "/api/prism/v4.0/config/tasks/task-123"),
                                                          ("POST", "/api/v2/job_templates/7/launch/"), ("GET", "/api/v2/jobs/42/")]
    assert seen[0]["body"] == {"name": 'net "a" / b', "vlanId": 120, "env": "Production", "who": "Bob"} or seen[0]["body"]["name"] == 'net "a" / b'
    assert seen[0]["headers"]["X-Demand"].startswith("DEM-")
    assert seen[0]["headers"]["Authorization"] == "Basic " + base64.b64encode(f"svc-auto:{PW}".encode()).decode()
    assert seen[2]["headers"]["Authorization"] == f"Bearer {PW}" and seen[2]["body"] == {"extra_vars": {"vlan": 120, "subnet": "subnet-9"}}

    d = demand(carol, did)
    run = d["runs"][-1]
    assert d["st"] == "done" and run["state"] == "ok" and [x["ok"] for x in run["steps"]] == [True, True, True]
    assert run["steps"][0]["kept"] == {"task": "task-123"} and "successful" in run["steps"][2]["result"]
    assert all(PW not in (x["req"] + x["answer"]) for x in run["steps"])
    mine = demand(user, did)["runs"][-1]
    assert mine["state"] == "ok" and "req" not in mine["steps"][0] and "answer" not in mine["steps"][0]  # the person who asked sees results, not the calls
    log = "\n".join(audit())
    assert "IT demand automation ran" in log and "as svc-auto" in log and PW not in log


def test_the_team_runs_it_and_a_failure_stops_the_next_steps(admin, user, carol, api):
    team, acc, _ = setup(admin, api)
    fid = admin.post("/api/demand-forms", json=form(team, {"on": True, "when": "team", "steps": steps(api["base"], acc)})).json()["id"]
    admin.post(f"/api/demand-forms/{fid}/publish")
    did = user.post("/api/demands", json={"form": fid, "answers": {"env": "Production", "name": "n1", "vlan": 7}}).json()["id"]
    carol.post(f"/api/demands/{did}/approve")
    assert api["seen"] == [] and demand(carol, did)["canRun"]  # nothing runs by itself

    api["fail"].add("/api/networking/v4.0/config/subnets")
    assert carol.post(f"/api/demands/{did}/run").status_code == 200
    d = demand(carol, did)
    run = d["runs"][-1]
    assert d["st"] == "doing" and run["state"] == "failed" and len(api["seen"]) == 1
    assert run["steps"][0]["result"] == "The system reported a failure (500)" and "internal error" in run["steps"][0]["answer"]
    assert [x["result"] for x in run["steps"][1:]] == ["Not run: an earlier step failed."] * 2
    assert "IT demand automation failed" in "\n".join(audit())

    api["fail"].clear()
    api["job"] = "failed"
    assert carol.post(f"/api/demands/{did}/run").status_code == 200
    run = demand(carol, did)["runs"][-1]
    assert run["state"] == "failed" and "AWX job 42 failed" in run["steps"][2]["result"] and demand(carol, did)["st"] == "doing"  # not marked done


def test_a_step_from_a_swagger_model(admin, user, carol, api):
    team, acc, _ = setup(admin, api)
    op = {"id": "createSubnet", "title": "Create a subnet", "path": "/api/net/subnets", "fields": [
        {"id": "body:name", "key": "name", "in": "body", "type": "string", "required": True, "label": "Name"},
        {"id": "body:vlanId", "key": "vlanId", "in": "body", "type": "number", "int": True, "label": "VLAN"},
        {"id": "body:spec.cidr", "key": "spec.cidr", "in": "body", "type": "string", "label": "CIDR"},
        {"id": "body:secret", "key": "secret", "in": "body", "type": "string", "secret": True, "label": "Secret"}]}
    mid = admin.post("/api/models", json={"name": "Lab net", "ops": [op]}).json()["id"]
    step = {"name": "Create", "how": "model", "base": api["base"], "auth": "basic", "acc": acc, "model": mid, "op": "createSubnet",
            "map": {"body:vlanId": {"m": "field", "v": "vlan"}}}
    fid = admin.post("/api/demand-forms", json=form(team, {"on": True, "when": "approved", "steps": [step]})).json()["id"]
    assert "Name is required" in admin.post(f"/api/demand-forms/{fid}/publish").json()["error"]
    step["map"] |= {"body:name": {"m": "text", "v": "{{name}}-{{env}}"}, "body:secret": {"m": "fixed", "v": "typed"}}
    admin.put(f"/api/demand-forms/{fid}", json=form(team, {"on": True, "when": "approved", "steps": [step]}))
    assert "from the vault" in admin.post(f"/api/demand-forms/{fid}/publish").json()["error"]
    step["map"] |= {"body:secret": {"m": "vault"}, "body:spec.cidr": {"m": "fixed", "v": "10.1.2.0/24"}}
    admin.put(f"/api/demand-forms/{fid}", json=form(team, {"on": True, "when": "approved", "steps": [step]}))
    assert admin.post(f"/api/demand-forms/{fid}/publish").status_code == 200
    did = user.post("/api/demands", json={"form": fid, "answers": {"env": "Production", "name": "n2", "vlan": 30}}).json()["id"]
    carol.post(f"/api/demands/{did}/approve")
    assert api["seen"][-1]["body"] == {"name": "n2-Production", "vlanId": 30, "spec": {"cidr": "10.1.2.0/24"}, "secret": PW}
    run = demand(carol, did)["runs"][-1]
    assert run["state"] == "ok" and PW not in run["steps"][0]["req"] and '"secret": "••••••"' in run["steps"][0]["req"]


def test_forms_without_automation_are_unchanged(admin, user, carol, api):
    team, _, _ = setup(admin, api)
    fid = admin.post("/api/demand-forms", json=form(team, {})).json()["id"]
    admin.post(f"/api/demand-forms/{fid}/publish")
    did = user.post("/api/demands", json={"form": fid, "answers": {"env": "Production", "name": "n3", "vlan": 3}}).json()["id"]
    carol.post(f"/api/demands/{did}/approve")
    d = demand(carol, did)
    assert d["auto"] is False and api["seen"] == []
    assert carol.post(f"/api/demands/{did}/run").json()["error"] == "This form has no automation."
    assert not next(f for f in admin.state()["dem"]["admin"]["forms"] if f["id"] == fid)["changedSince"]


def test_a_1_9a_database_is_upgraded_without_losing_anything(admin, user, carol, api):
    """1.9b only adds columns. Forms and demands of 1.9a, back to revision 0012 and up again: the same, without automation."""
    from alembic import command
    from sqlalchemy import inspect

    from itfactory import db
    team, _, _ = setup(admin, api)
    fid = admin.post("/api/demand-forms", json=form(team, {})).json()["id"]
    admin.post(f"/api/demand-forms/{fid}/publish")
    did = user.post("/api/demands", json={"form": fid, "answers": {"env": "Lab", "name": "n4", "vlan": 4}}).json()["id"]
    carol.post(f"/api/demands/{did}/approve")
    before, before_user = admin.state(), user.state()
    engine = db.db.engine
    with engine.begin() as c:
        command.downgrade(db._alembic(c), "0012")
    assert db.revision(engine) == "0012" and "runs" not in {x["name"] for x in inspect(engine).get_columns("demand")}
    db.migrate(engine)
    assert db.revision(engine) == db.newest_revision() == "0016"
    assert admin.state() == before and user.state() == before_user
    assert demand(carol, did)["auto"] is False
