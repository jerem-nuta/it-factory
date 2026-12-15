"""1.2: phone codes (TOTP), sign-in rules, Logs and monitoring, syslog and /metrics."""

import itfactory
import socket
import socketserver
import threading
import time

import pytest

from itfactory import syslog, totp
from conftest import Browser, audit, sql


@pytest.fixture(autouse=True)
def quiet_syslog():
    from itfactory.routes import monitor
    monitor._Cache.at = 0  # numbers are kept 15 seconds: not from one test to the next
    syslog.sender.conf = None
    yield
    syslog.sender.conf = {"on": False}
    syslog.sender.waiting.clear()


def rules(b, mfa="no", idle=15, pause=30):
    r = b.put("/api/signin-rules", json={"mfa": mfa, "idle": idle, "pause": pause})
    assert r.status_code == 200, r.text
    return r


def now_code(key, step=0):
    return totp.code_at(key, totp.step_now() + step)


# ---------- TOTP itself

def test_rfc_6238_vector():
    key = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # "12345678901234567890", the secret of RFC 6238
    assert totp.code_at(key, 59 // 30) == "287082"  # the 8 digits 94287082, kept to 6
    assert totp.code_at(key, 1111111109 // 30) == "081804"
    assert totp.check(key, "287 082", 0, at=59) == 1
    assert totp.check(key, "287082", 1, at=59) is None, "a code works once"
    assert totp.check(key, "287082", 0, at=59 + 30) == 1, "one step late is fine"
    assert totp.check(key, "287082", 0, at=59 + 90) is None, "older is refused"
    uri = totp.uri(key, "alice@lab.test", "IT Factory")
    assert uri.startswith("otpauth://totp/IT%20Factory:alice@lab.test?secret=" + key) and "issuer=IT%20Factory" in uri
    codes = totp.recovery_codes()
    assert len(codes) == 10 and len(set(codes)) == 10 and all(len(c) == 9 and c[4] == "-" for c in codes)
    assert totp.clean(" AB2C-dE3f ") == "ab2cde3f"


# ---------- rules and the phone code at sign-in

def test_defaults_and_rules(admin, user):
    st = admin.state()
    assert st["rules"] == {"mfa": "no", "idle": 15, "pause": 30}
    assert st["code"] == {"rule": "no", "on": False, "left": 0, "must": False, "here": True}
    assert user.put("/api/signin-rules", json={"mfa": "all", "idle": 15, "pause": 30}).status_code == 403
    assert admin.put("/api/signin-rules", json={"mfa": "always", "idle": 15, "pause": 30}).status_code == 400
    rules(admin, "choose", 30, 60)
    assert admin.state()["rules"] == {"mfa": "choose", "idle": 30, "pause": 60}
    assert any("Sign-in rules changed" in a and "Each person chooses" in a for a in audit())


def test_required_for_admins_set_up_at_sign_in(admin):
    rules(admin, "admin")
    bob = Browser()
    assert bob.login("bob").json() == {"role": "User"}, "a user is not asked"
    b = Browser()
    r = b.login("alice")
    assert r.status_code == 200 and r.json()["code"] == "setup" and "itfactory_session" not in b.cookies
    key = r.json()["key"]
    assert r.json()["uri"].startswith("otpauth://totp/IT%20Factory:alice@lab.test?secret=" + key)
    assert b.get("/api/state").status_code == 401, "no session before the code"
    assert b.post("/api/login/code", json={"code": "000000" if now_code(key) != "000000" else "111111"}).status_code == 401
    used = now_code(key)
    r = b.post("/api/login/code", json={"code": used})
    assert r.status_code == 200, r.text
    codes = r.json()["codes"]
    assert r.json()["role"] == "Admin" and len(codes) == 10
    st = b.state()
    assert st["code"]["on"] and st["code"]["left"] == 10 and st["code"]["must"]
    a = audit()
    assert any("alice@lab.test Phone code turned on" in x for x in a) and any("Signed in lab.test Admin, phone code" in x for x in a)
    assert any("Wrong phone code" in x for x in a)
    # next time: the code is asked, a used code is refused, a recovery code works once
    c = Browser()
    assert c.login("alice").json() == {"code": "ask"}
    assert c.post("/api/login/code", json={"code": used}).status_code == 401, "a code works only once"
    assert c.post("/api/login/code", json={"code": codes[0].upper(), "recovery": True}).status_code == 200
    assert c.state()["code"]["left"] == 9
    d = Browser()
    d.login("alice")
    assert d.post("/api/login/code", json={"code": codes[0], "recovery": True}).status_code == 401
    assert d.delete("/api/code").status_code == 401
    assert c.delete("/api/code").status_code == 403, "required for admins"
    assert key not in str(sql("SELECT * FROM person_code")), "the secret is encrypted"


def test_wrong_codes_pause_the_name(admin):
    rules(admin, "all")
    b = Browser()
    key = b.login("adam").json()["key"]
    wrong = "000000" if now_code(key) not in ("000000",) and now_code(key, -1) != "000000" and now_code(key, 1) != "000000" else "999999"
    for i in range(4):
        assert b.post("/api/login/code", json={"code": wrong}).status_code == 401
    r = b.post("/api/login/code", json={"code": wrong})
    assert r.status_code == 401 and r.json().get("again")
    r = Browser().login("adam")
    assert r.status_code == 429 and "30 minutes" in r.json()["error"]


def test_each_person_chooses(admin, user):
    rules(admin, "choose")
    assert Browser().login("bob").json() == {"role": "User"}
    r = user.post("/api/code/start")
    key = r.json()["key"]
    assert user.post("/api/code/confirm", json={"code": "12345"}).status_code == 400
    r = user.post("/api/code/confirm", json={"code": now_code(key)})
    assert r.status_code == 200 and len(r.json()["codes"]) == 10 and r.json()["state"]["code"]["on"]
    assert Browser().login("bob").json() == {"code": "ask"}
    # a new phone: the old one works until the new one is confirmed
    key2 = user.post("/api/code/start").json()["key"]
    assert user.state()["code"]["on"]
    assert user.post("/api/code/confirm", json={"code": now_code(key2)}).status_code == 200
    assert user.post("/api/code/recovery").json()["state"]["code"]["left"] == 10
    # rule back to Nobody: not asked, even with a code
    rules(admin, "no")
    assert Browser().login("bob").json() == {"role": "User"}
    rules(admin, "choose")
    assert user.delete("/api/code").status_code == 200
    assert Browser().login("bob").json() == {"role": "User"}
    assert any("bob@lab.test Phone code changed" in x for x in audit()) and any("Phone code turned off" in x for x in audit())


def test_emergency_and_reset(admin):
    rules(admin, "all")
    assert Browser().login("emergency").json() == {"role": "Admin"}, "the emergency account is never asked"
    b = Browser()
    key = b.login("carol").json()["key"]
    b.post("/api/login/code", json={"code": now_code(key)})
    assert admin.post("/api/code/reset", json={"person": "carol@lab.test"}).status_code == 200
    assert Browser().login("carol").json()["code"] == "setup"
    assert b.post("/api/code/reset", json={"person": "carol@lab.test"}).status_code == 403
    assert any("Phone code reset carol@lab.test" in x for x in audit())


def test_pause_lasts_30_minutes(anyone):
    for _ in range(5):
        assert anyone.login("bob", "wrong").status_code == 401
    r = anyone.login("bob")
    assert r.status_code == 429 and "30 minutes" in r.json()["error"]
    sql("UPDATE login_attempt SET at = at - interval '29 minutes'")
    assert "1 minute" in anyone.login("bob").json()["error"]
    sql("UPDATE login_attempt SET at = at - interval '2 minutes'")
    assert anyone.login("bob").status_code == 200


def test_idle_follows_the_rule(admin):
    rules(admin, "no", idle=15)
    sql("UPDATE session SET used = now() - interval '16 minutes'")
    assert admin.get("/api/state").status_code == 401


# ---------- Logs and monitoring

def test_overview_and_metrics(admin, user, anyone):
    anyone.login("bob", "wrong")
    Browser().login("emergency")
    m = admin.get("/api/monitor").json()
    s = m["signins"]
    assert s["ok"] >= 3 and s["refused"] == 1 and s["emergency"] == 1 and len(s["bars"]) == 24
    bob = next(p for p in s["people"] if p["id"] == "bob@lab.test")
    assert bob["refused"] == 1 and bob["sessions"] == 1 and bob["way"] == "Active Directory" and bob["code"] == "off" and bob["ip"]
    assert len(admin.get("/api/monitor?period=week").json()["signins"]["bars"]) == 7
    assert user.get("/api/monitor").status_code == 403
    # /metrics: off, then a token
    assert anyone.get("/metrics").status_code == 404
    assert admin.put("/api/monitor", json={"on": True}).status_code == 200
    assert anyone.get("/metrics").status_code == 401
    token = admin.post("/api/monitor/token").json()["token"]
    assert token.startswith("itf_") and token not in str(sql("SELECT value::text FROM setting"))
    assert anyone.get("/metrics", headers={"Authorization": "Bearer wrong"}).status_code == 401
    r = anyone.get("/metrics", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain; version=0.0.4")
    t = r.text
    for line in (f'itfactory_info{{version="{itfactory.__version__}"}} 1', 'itfactory_signins_total{result="ok",way="ad"}', 'itfactory_signins_total{result="wrong_password",way="ad"} 1',
                 'itfactory_signins_total{result="ok",way="emergency"} 1', 'itfactory_person_signins_total{person="bob@lab.test",result="wrong_password"} 1',
                 'itfactory_person_last_signin_timestamp_seconds{person="bob@lab.test",ip="testclient",way="ad"}', 'itfactory_sessions_active ',
                 'itfactory_mfa_rule_info{rule="Nobody"} 1', 'itfactory_mfa_people{state="off"}', 'itfactory_syslog_enabled 0', 'itfactory_activity_total{action="Signed in"}'):
        assert line in t, line
    new = admin.post("/api/monitor/token").json()["token"]
    assert anyone.get("/metrics", headers={"Authorization": f"Bearer {token}"}).status_code == 401, "the old token stops"
    assert anyone.get("/metrics", headers={"Authorization": f"Bearer {new}"}).status_code == 200
    dash = admin.get("/api/monitor/dashboard.json")
    assert dash.status_code == 200 and dash.json()["uid"] == "itfactory"
    exprs = " ".join(t.get("expr", "") for p in dash.json()["panels"] for t in p.get("targets", []))
    for name in ("itfactory_signins_total", "itfactory_person_last_signin_timestamp_seconds", "itfactory_mfa_people", "itfactory_syslog_up", "itfactory_activity_total"):
        assert name in exprs and name in t.replace("itfactory_syslog_enabled", "") or name == "itfactory_syslog_up"
    y = admin.get("/api/monitor/prometheus.yml").text
    assert "credentials_file: /etc/prometheus/it-factory.token" in y and "targets: ['" in y


def test_names_nobody_uses_are_counted_together(admin, anyone):
    admin.put("/api/monitor", json={"on": True})
    token = admin.post("/api/monitor/token").json()["token"]
    for i in range(3):
        anyone.login(f"random{i}", "x")
    t = anyone.get("/metrics", headers={"Authorization": f"Bearer {token}"}).text
    assert "random0" not in t and 'person="(other names)",result="wrong_password"} 3' in t


# ---------- syslog

class Catch(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        self.got = []

        class One(socketserver.StreamRequestHandler):
            def handle(h):
                while True:
                    size = b""
                    while (ch := h.rfile.read(1)) not in (b" ", b""):
                        size += ch
                    if not size:
                        return
                    self.got.append(h.rfile.read(int(size)).decode())
        super().__init__(("127.0.0.1", 0), One)
        threading.Thread(target=self.serve_forever, daemon=True).start()


def test_syslog_over_tcp(admin, user):
    catch = Catch()
    port = catch.server_address[1]
    body = {"on": True, "host": "127.0.0.1", "port": port, "proto": "tcp", "fac": "local4", "what": "all"}
    assert admin.put("/api/syslog", json={**body, "host": "not a name"}).status_code == 400
    r = admin.post("/api/syslog/test", json=body)
    assert r.json()["ok"] and f"127.0.0.1:{port} over TCP" in r.json()["message"]
    assert admin.put("/api/syslog", json=body).status_code == 200
    Browser().login("bob", "wrong")
    user.post("/api/logout")
    for _ in range(50):
        if any("Sign-in refused" in x for x in catch.got) and any("Signed out" in x for x in catch.got):
            break
        time.sleep(0.1)
    refused = next(x for x in catch.got if "Sign-in refused" in x)
    assert refused.startswith("<164>1 ") and " itfactory - signin [itfactory@32473 " in refused, refused  # local4 (20) * 8 + warning (4)
    assert 'who="bob@lab.test"' in refused and 'detail="Wrong user name or password"' in refused
    assert any(x.startswith("<165>1 ") and "Signed out" in x for x in catch.got)
    assert any("IT Factory test message" in x for x in catch.got)
    st = admin.get("/api/monitor").json()["syslog"]
    assert st["status"]["up"] is True and st["status"]["sent"] >= 2 and st["port"] == port and not st["hasKey"]
    # sign-ins only
    admin.put("/api/syslog", json={**body, "what": "signin"})
    n = len(catch.got)
    admin.put("/api/monitor", json={"on": True})
    Browser().login("carol")
    for _ in range(50):
        if len(catch.got) > n:
            break
        time.sleep(0.1)
    time.sleep(0.3)
    assert not any("Monitoring on" in x for x in catch.got[n:]) and any("Signed in" in x for x in catch.got[n:])
    catch.shutdown()


def test_syslog_problems(admin):
    free = socket.socket()
    free.bind(("127.0.0.1", 0))
    port = free.getsockname()[1]
    free.close()
    r = admin.post("/api/syslog/test", json={"on": True, "host": "127.0.0.1", "port": port, "proto": "tcp"})
    assert not r.json()["ok"] and "connection refused" in r.json()["message"]
    r = admin.post("/api/syslog/test", json={"on": True, "host": "127.0.0.1", "port": port, "proto": "udp"})
    assert r.json()["ok"] and "UDP never answers" in r.json()["message"]
    r = admin.put("/api/syslog", json={"on": True, "host": "siem.example.com", "port": 6514, "proto": "tls", "cc": True, "cert": "nope", "key": "nope"})
    assert r.status_code == 400 and "PEM" in r.json()["error"]
    assert admin.put("/api/syslog", json={"on": False}).status_code == 200
    assert any("Syslog test" in x for x in audit())


def test_line_escapes():
    import datetime as dt
    out = syslog.line({"fac": "local0", "proto": "tcp"}, dt.datetime(2026, 12, 12, 20, 0, tzinfo=dt.timezone.utc), 'a"b', "10.0.0.1", "Signed in", "x]y", "line\none\\")
    assert out.startswith(b"<133>1 2026-12-12T") and b'who="a\\"b"' in out and b'target="x\\]y"' in out and b'detail="line one\\\\"' in out
    assert syslog.check({"on": True, "host": "siem.example.com", "port": 6514, "proto": "tls", "fac": "local0", "what": "all"}) == ""
    assert "port" in syslog.check({"on": True, "host": "siem.example.com", "port": 0, "proto": "tls", "fac": "local0", "what": "all"})


def test_chart_and_dashboard_follow_the_version():
    import pathlib
    import re
    from itfactory import __version__
    root = pathlib.Path(__file__).resolve().parent.parent
    app_version = re.search(r'^appVersion: "([^"]+)"', (root / "helm/it-factory/Chart.yaml").read_text(), re.M).group(1)
    assert app_version == __version__, "the image tag of the chart must be this version"
    assert (root / "helm/it-factory/files/grafana-dashboard.json").read_bytes() == (root / "itfactory/monitoring/grafana-dashboard.json").read_bytes()


def test_metrics_parse_as_prometheus_text(admin, anyone):
    parser = pytest.importorskip("prometheus_client.parser")
    admin.put("/api/monitor", json={"on": True})
    token = admin.post("/api/monitor/token").json()["token"]
    admin.put("/api/syslog", json={"on": True, "host": "127.0.0.1", "port": 9, "proto": "udp"})
    anyone.login("bob", 'wro"ng\\')
    text = anyone.get("/metrics", headers={"Authorization": f"Bearer {token}"}).text
    names = {f.name for f in parser.text_string_to_metric_families(text)}
    assert {"itfactory_signins", "itfactory_person_last_signin_timestamp_seconds", "itfactory_syslog_up", "itfactory_activity"} <= names, names
