"""2.2: Flow logs. The receiver of the hit logs (itfactory/flows.py): reading lines, the allow-list, syslog framing, the totals."""

import datetime as dt
import json
from collections import Counter

from sqlalchemy import text

from itfactory import db, flows

PC1, PC2 = "10.68.40.61", "10.70.40.61"


def receiver(**cfg):
    r = flows.Receiver()
    r.settings({"allow": [PC1, PC2], **cfg})
    return r


class Transport:
    def __init__(self, peer):
        self.peer, self.closed = peer, False

    def get_extra_info(self, name):
        return (self.peer, 51514) if name == "peername" else None

    def close(self):
        self.closed = True


def test_reading_a_line():
    assert flows.parse('<14>1 2026-12-15T10:41:02Z pc-workload1 flow - - - {"flow": {"srcIp": "10.120.0.101", "dstIp": "10.130.0.21", '
                       '"dstPort": 5432, "protocol": "TCP"}, "action": "ALLOW", "policyName": "app-web"}') == \
        ("10.120.0.101", "10.130.0.21", 5432, "TCP", "ALLOW", "app-web")
    assert flows.parse('Dec 15 10:41:02 pc-workload1 hitlog: src=10.120.0.101 dst=10.130.0.21 dport=5432 proto=6 action=allowed rule="app web"') == \
        ("10.120.0.101", "10.130.0.21", 5432, "TCP", "ALLOWED", "app web")
    assert flows.parse("src_ip=fd00::5 dest_ip=fd00::6 protocol=17 destination_port=53 verdict=drop") == ("fd00::5", "fd00::6", 53, "UDP", "DROP", "")
    assert flows.parse("src=10.0.0.1 dst=10.0.0.2 proto=1 action=ALLOW")[2:4] == (0, "ICMP")  # no port
    assert flows.parse("Flow service restarted") is None
    assert flows.parse("src=10.0.0.1 dst=not-an-address dport=22") is None


def test_only_the_prism_centrals_are_read():
    r = receiver()
    r.line(PC1, b"src=10.0.0.1 dst=10.0.0.2 dport=443 proto=6 action=ALLOW policy=p1", "udp")
    r.line("10.68.40.99", b"src=10.0.0.1 dst=10.0.0.2 dport=443 proto=6 action=ALLOW policy=p1", "udp")
    r.line(PC2, b"Flow service restarted", "udp")
    s = r.status()
    assert (s["lines"], s["bad"], s["others"], s["lastOther"]) == (2, 1, 1, "10.68.40.99")
    assert s["samples"] == ["Flow service restarted"] and s["senders"][PC2]["bad"] == 1
    assert r.take() == Counter({("10.0.0.1", "10.0.0.2", 443, "TCP", "ALLOW", "p1"): 1}) and r.totals == Counter()


def test_off_or_without_a_transport_nothing_is_read():
    r = receiver(udp=False)
    r.line(PC1, b"src=10.0.0.1 dst=10.0.0.2 dport=443", "udp")
    r.line(PC1, b"src=10.0.0.1 dst=10.0.0.2 dport=443", "tcp")
    assert (r.status()["off"], r.status()["lines"]) == (1, 1)
    r.settings({"on": False, "allow": [PC1]})
    r.line(PC1, b"src=10.0.0.1 dst=10.0.0.2 dport=443", "tcp")
    assert r.status()["off"] == 2


def test_syslog_over_tcp_both_framings():
    r = receiver()
    t = flows.Tcp(r)
    t.connection_made(Transport(PC1))
    one = b"<14>1 - pc - - - - src=10.0.0.1 dst=10.0.0.2 dport=22 proto=6 action=ALLOW policy=ssh"
    t.data_received(str(len(one)).encode() + b" " + one[:20])  # a message cut in two
    t.data_received(one[20:] + str(len(one)).encode() + b" " + one)
    t.data_received(b"<14>Dec 15 10:41:02 pc src=10.0.0.3 dst=10.0.0.4 dport=80 proto=6 action=DROP policy=web\n<14>half")
    assert r.status()["lines"] == 3 and sum(r.totals.values()) == 3 and t.buf == b"<14>half"
    stranger = Transport("192.168.1.10")
    flows.Tcp(r).connection_made(stranger)
    assert stranger.closed and r.status()["others"] == 1


def test_the_totals_add_up_by_hour_and_by_day_and_old_ones_go(admin):
    r = receiver()
    for _ in range(3):
        r.line(PC1, b"src=10.0.0.1 dst=10.0.0.2 dport=443 proto=6 action=ALLOW policy=p1", "tcp")
    r.line(PC1, b"garbage", "tcp")
    when = dt.datetime(2026, 12, 15, 10, 41, tzinfo=dt.timezone.utc)
    flows.save(r.take(), r.status(), when)
    r.line(PC1, b"src=10.0.0.1 dst=10.0.0.2 dport=443 proto=6 action=ALLOW policy=p1", "tcp")
    flows.save(r.take(), r.status(), when + dt.timedelta(minutes=1))
    with db.db.engine.connect() as c:
        hour = c.execute(text("SELECT at, src, dst, port, proto, action, policy, n FROM flow_hour")).all()
        day = c.execute(text("SELECT at, n FROM flow_day")).all()
        status = c.execute(text("SELECT value FROM setting WHERE key LIKE 'flows_status:%'")).scalar()
    assert [tuple(x)[1:] for x in hour] == [("10.0.0.1", "10.0.0.2", 443, "TCP", "ALLOW", "p1", 4)] and hour[0][0] == when.replace(minute=0)
    assert [(x[0], x[1]) for x in day] == [(when.replace(hour=0, minute=0), 4)]
    assert status["lines"] == 5 and status["bad"] == 1 and status["samples"] == ["garbage"]
    assert "garbage" not in json.dumps([tuple(map(str, x)) for x in hour])  # lines that cannot be read are never totals
    flows.clean({"vm": 14, "day": 90}, when + dt.timedelta(days=15))
    with db.db.engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM flow_hour")).scalar() == 0 and c.execute(text("SELECT count(*) FROM flow_day")).scalar() == 1
    with db.db.engine.begin() as c:
        c.execute(text("INSERT INTO setting (key, value) VALUES ('flows', :v) ON CONFLICT (key) DO UPDATE SET value = excluded.value"),
                  {"v": json.dumps({"allow": [PC2], "vm": 7})})
    r.settings(flows.read_settings())
    assert r.allow == {PC2} and r.cfg["vm"] == 7 and r.cfg["day"] == 90


def test_too_many_different_totals_are_folded():
    r = receiver()
    flows.MAX_KEYS, keep = 2, flows.MAX_KEYS
    try:
        for i in range(4):
            r.line(PC1, f"src=10.0.0.{i} dst=10.0.1.1 dport=443".encode(), "tcp")
    finally:
        flows.MAX_KEYS = keep
    assert len(r.totals) == 3 and r.status()["folded"] == 2


def test_the_health_check(tmp_path, monkeypatch):
    monkeypatch.setattr(flows, "HEARTBEAT", str(tmp_path / "alive"))
    assert not flows.healthy()
    (tmp_path / "alive").write_text("1")
    assert flows.healthy()


def test_metrics_say_what_the_receiver_saw(admin):
    r = receiver()
    r.line(PC1, b"src=10.0.0.1 dst=10.0.0.2 dport=443", "tcp")
    r.line("10.9.9.9", b"src=10.0.0.1 dst=10.0.0.2 dport=443", "tcp")
    flows.save(r.take(), r.status(), dt.datetime.now(dt.timezone.utc))
    from itfactory.routes import monitor
    monitor._Cache.at = 0.0  # the text is kept 15 seconds
    assert admin.put("/api/monitor", json={"on": True}).status_code == 200
    token = admin.post("/api/monitor/token").json()["token"]
    m = admin.get("/metrics", headers={"Authorization": "Bearer " + token}).text
    assert "itfactory_flows_lines_total 1" in m and 'itfactory_flows_dropped_total{why="other address"} 1' in m
    assert "itfactory_flows_last_report_timestamp_seconds" in m
