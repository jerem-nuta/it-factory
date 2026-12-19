"""2.5f: with two servers, the one whose work the other took over steps aside (itfactory/aside.py)."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest
from conftest import audit
from starlette.testclient import TestClient

from itfactory import aside, config, db, tasks
from itfactory.core import get_setting, put_setting

ME, OTHER = "10.0.0.11", "127.0.0.1"  # the other server is played on this machine


@pytest.fixture
def two(tmp_path, monkeypatch):
    """This server, itf-1, with a second one, itf-2, that answers what box says."""
    box = {"turn": 1, "status": "ok", "up": True, "proof": None}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            n = parse_qs(urlsplit(self.path).query).get("n", [""])[0]
            body = json.dumps({"status": box["status"], "version": "2.5f", "server": "itf-2", "turn": box["turn"], "proof": box["proof"] or aside._proof("itf-2", box["turn"], n)}).encode()
            if not box["up"]:
                body = b"<html>another web server</html>"
            self.send_response(200 if box["status"] == "ok" else 503)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    srv = ThreadingHTTPServer((OTHER, 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    updates, data = tmp_path / "updates", tmp_path / "data"
    updates.mkdir()
    data.mkdir()
    monkeypatch.setattr(config, "UPDATES_DIR", str(updates))
    monkeypatch.setattr(config, "DATA_DIR", str(data))
    monkeypatch.setattr(config, "HTTP_PORT", str(srv.server_address[1]))
    monkeypatch.setattr(tasks, "me", lambda: "itf-1")

    def said(servers=None, ips=(ME, "172.17.0.1"), **more):
        servers = [{"name": "itf-1", "ip": ME, "role": "primary"}, {"name": "itf-2", "ip": OTHER, "role": "replica"}] if servers is None else servers
        (updates / "updater.json").write_text(json.dumps({"ips": list(ips), "ha": {"servers": servers, **more}}))
    said()
    box["said"], box["srv"] = said, srv
    yield box
    srv.shutdown()


def started(timeline="00000001"):
    """What each start of IT Factory does, on a database at this timeline."""
    with db.session() as s:
        aside.start(s)
        if timeline != "00000001":
            put_setting(s, aside.KEY, {**get_setting(s, aside.KEY), "timeline": "00000000"})  # as if it was promoted since
            s.commit()
            aside.start(s)
        s.commit()
        return aside.turn(s)


def test_the_turn_goes_up_when_the_database_was_promoted(two):
    assert started() == 0 and started() == 0  # a restart changes nothing
    with db.session() as s:
        assert get_setting(s, aside.KEY) == {"n": 0, "timeline": get_setting(s, aside.KEY)["timeline"]}
    assert started("promoted") == 1 and started() == 1
    with db.session() as s:  # an older backup is restored: the turn of this server does not go back
        put_setting(s, aside.KEY, {"n": 0, "timeline": get_setting(s, aside.KEY)["timeline"]})
        s.commit()
        assert aside.turn(s) == 1
    assert started() == 1


def test_only_two_servers_ask_each_other(two):
    sv = [{"name": "itf-1", "ip": ME, "role": "primary"}, {"name": "itf-2", "ip": OTHER, "role": "replica"}]
    assert [x["name"] for x in aside.others()] == ["itf-2"]
    two["said"](sv, mode="patroni")  # three servers: one database for all
    assert aside.others() == []
    two["said"](sv[:1])  # one server
    assert aside.others() == []
    two["said"]([sv[0], {**sv[1], "role": "joining"}])
    assert aside.others() == []
    two["said"](sv, ips=["10.0.0.99"])  # this server does not find itself in the list: it does nothing
    assert aside.others() == []
    two["said"](sv, ips=[])  # an updater from before 2.5f
    assert aside.others() == []


def test_the_answer_is_signed_and_fresh(two, anyone):
    started()
    r = anyone.get("/health").json()
    assert "turn" not in r and "proof" not in r
    assert "turn" not in anyone.get("/health?n=short").json()
    r = anyone.get("/health?n=" + "a" * 32).json()
    assert r["status"] == "ok" and r["turn"] == 0 and len(r["proof"]) == 64
    assert r["proof"] != anyone.get("/health?n=" + "b" * 32).json()["proof"]
    got = aside.ask(OTHER)
    assert (got["status"], got["server"], got["turn"]) == ("ok", "itf-2", 1)
    two["proof"] = "0" * 64  # someone who does not have the master key
    assert aside.ask(OTHER) == {"status": "ok", "server": "itf-2", "version": "2.5f"} and aside.behind() == {}
    two["up"] = False  # another web server
    assert aside.ask(OTHER) == {}


def test_the_older_one_steps_aside_and_stays_so(two):
    started()
    two["turn"] = 0
    assert aside.behind() == {}  # the same turn: nobody took anything
    two["turn"] = 1
    got = aside.behind()
    assert (got["name"], got["ip"], got["turn"]) == ("itf-2", OTHER, 1) and got["since"]
    assert "Stepped aside" in "\n".join(audit()) and "itf-2 has the work" in "\n".join(audit())
    assert aside.behind() == got and "\n".join(audit()).count("Stepped aside") == 1  # said once
    two["up"] = False  # it does not answer any more: this database is the older one all the same
    assert aside.behind() == got
    two["said"]([])  # nor is it in the list
    assert aside.behind() == got and started() == 0


def test_a_server_that_is_aside_itself_takes_nothing(two):
    started()
    two.update(turn=5, status="stepped aside")
    assert aside.behind() == {}


def test_the_work_comes_back_when_the_other_is_lost_for_good(two):
    started()
    with db.session() as s:
        assert aside.take(s) == {}  # it did not step aside: nothing to take
    got = aside.behind()
    two["up"] = False
    with db.session() as s:
        assert aside.take(s) == got
        s.commit()
        assert aside.turn(s) == 2
    assert aside.behind() == {}
    two["up"] = True  # the other one comes back: it has the lower turn now
    assert aside.behind() == {}
    assert "Took the work back" in "\n".join(audit())


def test_a_backup_of_that_time_restored_later_does_not_count(two):
    started()
    then = aside.behind()
    two["up"] = False
    started("promoted")  # this server followed the other one, then was made the primary again
    started("promoted")
    with db.session() as s:
        put_setting(s, aside.ASIDE, then)
        s.commit()
    assert aside.behind() == {}


def test_the_machine_answers_without_it_factory_or_not_at_all(two, monkeypatch):
    two["srv"].shutdown()
    two["srv"].server_close()
    assert aside.ask(OTHER) == {}  # refused: the machine is there, so no second try

    def silent(self, *a, **k):
        raise TimeoutError
    with monkeypatch.context() as m:
        m.setattr(aside.http.client.HTTPConnection, "request", silent)
        assert aside.ask(OTHER) is None
    asked = []
    monkeypatch.setattr(aside, "ask", lambda ip: asked.append(ip))
    monkeypatch.setattr(aside.time, "sleep", lambda n: None)
    assert aside.behind(tries=3) == {} and len(asked) == 3


def test_what_a_server_that_stepped_aside_shows(two):
    started()
    b = TestClient(aside.create(aside.behind()), base_url="https://it-factory.test")
    for path in ("/", "/api/state", "/static/app.js"):
        r = b.get(path)
        assert r.status_code == 503 and "IT Factory is on itf-2 now" in r.text and "Bring itf-1 back" in r.text
        assert r.headers["cache-control"] == "no-store" and "default-src 'none'" in r.headers["content-security-policy"]
    assert b.post("/api/login", json={}).status_code == 503
    r = b.get("/health")
    assert r.status_code == 503 and r.json() == {"status": "stepped aside", "version": r.json()["version"], "server": "itf-1", "work": "itf-2"}
    r = b.get("/health?n=" + "c" * 32).json()
    assert r["turn"] == 0 and r["proof"] == aside._proof("itf-1", 0, "c" * 32)


def test_names_are_written_as_text(two):
    page = TestClient(aside.create({"name": "<b>x</b>", "ip": OTHER, "turn": 3, "since": "2026-12-19T04:00:00+00:00"}), base_url="https://it-factory.test").get("/").text
    assert "<b>x</b>" not in page and "&lt;b&gt;x&lt;/b&gt;" in page and "2026-12-19 at 04:00" in page
