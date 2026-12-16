"""2.3: DNS namespaces. A domain and its DNS servers; the scans of its subnets ask them for reverse names, and
Create in Prism gives them to the AHV IPAM. Only servers of the lab. A small DNS client over UDP, tested against
a stand-in DNS server."""

import asyncio
import socket
import struct
import threading

import pytest
from conftest import audit, sql
from itfactory import db, dnsq, prismnet, scanner, tasks
from test_2_2_free_subnets import FakePrism, asked, in_prism, subnet  # noqa: F401  the lab of the Create in Prism tests

# ---------- a stand-in DNS server


def _encode(name: str) -> bytes:
    return b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\0"


class FakeDns:
    """Answers on 127.0.0.1: PTR from names, SOA for zones, NXDOMAIN otherwise; can stay silent."""

    def __init__(self, ptrs=None, zones=(), silent=False):
        self.ptrs, self.zones, self.silent, self.asked = ptrs or {}, set(zones), silent, []
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while True:
            try:
                data, addr = self.sock.recvfrom(512)
            except OSError:
                return
            qid = struct.unpack(">H", data[:2])[0]
            name, i = dnsq._name(data, 12)
            qtype = struct.unpack(">H", data[i:i + 2])[0]
            self.asked.append((name, qtype))
            if self.silent:
                continue
            q = data[12:i + 4]
            ans, rcode = b"", 3
            if qtype == 12 and name in self.ptrs:
                rd = _encode(self.ptrs[name])
                ans, rcode = b"\xc0\x0c" + struct.pack(">HHIH", 12, 1, 60, len(rd)) + rd, 0
            elif qtype == 6 and name in self.zones:
                rd = _encode("ns1." + name) + b"\xc0\x0c" + struct.pack(">IIIII", 1, 2, 3, 4, 5)
                ans, rcode = b"\xc0\x0c" + struct.pack(">HHIH", 6, 1, 60, len(rd)) + rd, 0
            hdr = struct.pack(">HHHHHH", qid, 0x8180 | rcode, 1, 1 if ans else 0, 0, 0)
            self.sock.sendto(hdr + q + ans, addr)

    def close(self):
        self.sock.close()


@pytest.fixture
def fake_dns():
    made = []

    def make(**kw):
        f = FakeDns(**kw)
        made.append(f)
        return f
    yield make
    for f in made:
        f.close()


def test_reverse_names_and_the_test_from_a_dns_server(fake_dns):
    f = fake_dns(ptrs={"5.10.10.10.in-addr.arpa": "ipa.home.lab"}, zones={"home.lab"})
    assert asyncio.run(dnsq.ptr("10.10.10.5", ["127.0.0.1"], port=f.port)) == "ipa.home.lab"
    assert asyncio.run(dnsq.ptr("10.10.10.6", ["127.0.0.1"], port=f.port)) == ""  # no such name: the next server is not asked
    assert f.asked[-1] == ("6.10.10.10.in-addr.arpa", 12)
    ok = asyncio.run(dnsq.test("home.lab", ["127.0.0.1"], port=f.port))
    assert ok[0]["ok"] and ok[0]["says"].startswith("Answers for home.lab in ")
    bad = asyncio.run(dnsq.test("other.lab", ["127.0.0.1"], port=f.port))
    assert not bad[0]["ok"] and bad[0]["says"] == "It answered: no such name for other.lab."
    quiet = fake_dns(silent=True)
    late = asyncio.run(dnsq.test("home.lab", ["127.0.0.1"], timeout=0.3, port=quiet.port))
    assert late == [{"server": "127.0.0.1", "ok": False, "says": "No answer in 0.3 seconds."}]
    assert asyncio.run(dnsq.ptr("10.10.10.5", ["127.0.0.1"], timeout=0.3, port=quiet.port)) == ""


def test_a_namespace_is_saved_and_checked(admin, user):
    sub, ipa = subnet(admin, "home-lan", "192.168.1.0/24", ""), subnet(admin, "ipa-lab", "10.10.10.0/24", "10")
    assert user.get("/api/dns").status_code == 403 and user.put("/api/dns", json={"namespaces": []}).status_code == 403
    home = {"name": "Home", "domain": "home.lan", "servers": ["192.168.1.254"], "subnets": [sub]}
    for wrong, why in (({"servers": ["8.8.8.8"]}, "outside the lab"), ({"servers": []}, "at least one DNS server"), ({"domain": ""}, "give its domain"),
                       ({"servers": ["127.0.0.1"]}, "cannot be a DNS server"), ({"subnets": ["0" * 16]}, "no longer exists"), ({"name": ""}, "Give each namespace a name")):
        r = admin.put("/api/dns", json={"namespaces": [{**home, **wrong}]})
        assert r.status_code == 400 and why in r.json()["error"], wrong
    r = admin.put("/api/dns", json={"namespaces": [home, {"name": "FreeIPA", "domain": "ipa.lab.", "servers": ["10.10.10.5", "10.10.10.5"], "subnets": [sub, ipa]}]})
    assert r.status_code == 400 and "home-lan is in Home and in FreeIPA" in r.json()["error"]
    v = admin.put("/api/dns", json={"namespaces": [home, {"name": "FreeIPA", "domain": "ipa.lab.", "servers": ["10.10.10.5", "10.10.10.5"], "subnets": [ipa]}]}).json()
    one, two = v["namespaces"]
    assert (two["domain"], two["servers"], two["subnets"]) == ("ipa.lab", ["10.10.10.5"], [ipa]) and len(one["id"]) == 16
    assert any("DNS namespaces changed DNS Home (home.lan: 192.168.1.254; 1 subnets); FreeIPA (ipa.lab: 10.10.10.5; 1 subnets)" in x for x in audit())
    again = admin.put("/api/dns", json={"namespaces": [one]}).json()  # FreeIPA removed; Home keeps its id
    assert again["namespaces"][0]["id"] == one["id"] and any("removed: FreeIPA" in x for x in audit())
    r = admin.post("/api/dns/test", json={"domain": "home.lan", "servers": ["1.1.1.1"]})
    assert r.status_code == 400 and "outside the lab" in r.json()["error"]


def test_the_scan_of_a_subnet_asks_its_namespace(admin, monkeypatch):
    sid = subnet(admin, "ipa-lab", "10.10.10.0/29", "")
    assert admin.put("/api/dns", json={"namespaces": [{"name": "FreeIPA", "domain": "ipa.lab", "servers": ["10.10.10.5"], "subnets": [sid]}]}).status_code == 200
    seen = []

    async def fake_ptr(ip, servers, timeout=2.0, port=53):
        seen.append((ip, servers))
        return "ipa.ipa.lab" if ip == "10.10.10.5" else ""

    async def no_port(ip, port, gate):
        return port == 22
    monkeypatch.setattr(dnsq, "ptr", fake_ptr)
    monkeypatch.setattr(scanner, "_port", no_port)
    monkeypatch.setattr(scanner, "ping", lambda ip, timeout=1.0: False)
    with db.session() as s:
        tid = tasks.begin(s, "scan", sid, "Scan of ipa-lab", "", "", total=6)
        s.commit()
    w = tasks.Work(tid)
    w.start()
    assert scanner._run(sid, scanner.hosts_of("10.10.10.0/29"), False, [22], w, "", "", "") == 6
    assert ("10.10.10.5", ["10.10.10.5"]) in seen and all(s == ["10.10.10.5"] for _, s in seen)
    res = {r["ip"]: r["name"] for r in sql("SELECT scan FROM subnet WHERE id = :i", i=sid)[0][0]["results"]}
    assert res["10.10.10.5"] == "ipa.ipa.lab" and res["10.10.10.1"] == ""


def test_create_in_prism_takes_the_dns_of_the_namespace(admin, user, carol, in_prism, monkeypatch):  # noqa: F811
    ids = in_prism["ids"]
    fake = FakePrism({"anna", "vortirgen", "angharad"})
    monkeypatch.setattr(prismnet, "_http", fake)
    assert admin.put("/api/subnet-ask", json={"on": True, "approve": True, "team": in_prism["team"], "prismAcc": in_prism["acc"], "dns": ["10.68.40.11"],
                                              "domain": "emeagso2026.local"}).status_code == 200
    assert admin.put("/api/dns", json={"namespaces": [{"name": "Billing", "domain": "billing.emeagso2026.local", "servers": ["10.68.40.21", "10.68.40.22"],
                                                       "subnets": [in_prism["sid"]]}]}).status_code == 200
    did = asked(user, carol, ids)
    every = [ids["anna"], ids["vortirgen"], ids["angharad"]]
    r = carol.post(f"/api/demands/{did}/subnet", json={"subnet": in_prism["sid"], "name": "billing-front", "prism": every})
    assert r.status_code == 200, r.text
    one = fake.posted[0]
    assert one["dhcpOptions"]["domainNameServers"] == [{"ipv4": {"value": "10.68.40.21"}}, {"ipv4": {"value": "10.68.40.22"}}]
    assert one["dhcpOptions"]["domainName"] == "billing.emeagso2026.local"
