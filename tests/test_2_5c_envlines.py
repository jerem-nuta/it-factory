"""2.5c: the DNS servers and the domain controllers come in Environments by themselves (Jerem, 18 December 17:23: "if we add the dns or active
directory, add automaticaly it in environment", "this can be know during a scan"). Each is offered once."""

import pytest
from conftest import DIR, audit, sql
from itfactory import db, envlines, scanner, tasks
from itfactory.core import put_setting
from itfactory.tables import Server


def made(r):
    assert r.status_code == 200, r.text
    return r.json()


def lines(b):
    return {x["f"]: (x["ip"], x["env"], x["cats"]) for x in b.state()["servers"]}


def subnet(admin, name="mgmt", cidr="10.0.0.0/24", envs=("Staging",)):
    return made(admin.post("/api/subnets", json={"name": name, "cidr": cidr, "gw": "", "vlan": "", "envs": list(envs), "ranges": []}))


def dns(admin, *servers, name="Lab", domain="lab.test"):
    return made(admin.put("/api/dns", json={"namespaces": [{"name": name, "domain": domain, "servers": list(servers), "subnets": []}]}))


def ad(admin, *servers, i="", name="corp.test", kind="Active Directory"):
    body = {"id": i, "is_new": not i, "name": name, "type": kind, "servers": list(servers), "enc": "LDAPS", "user": "svc@corp.test", "password": "x"}
    return made(admin.post("/api/dirs", json=body))


@pytest.fixture
def network(monkeypatch):
    """What the resolver and the DNS servers say."""
    said = {"names": {}, "at": {}, "asked": [], "serves": {}}  # 2.6d: serves: an address -> True (with authority), False (without), absent: no answer
    monkeypatch.setattr(envlines, "names", lambda ips, servers: said["asked"].append((tuple(ips), tuple(servers))) or {a: said["names"][a] for a in ips if a in said["names"]})
    monkeypatch.setattr(envlines, "addresses", lambda names: {n: said["at"][n] for n in names if n in said["at"]})
    monkeypatch.setattr(envlines, "serves", lambda ips, domains: {a: said["serves"].get(a) for a in ips})
    return said


def test_the_dns_servers_at_save(admin, network):
    subnet(admin)
    network["names"] = {"10.0.0.53": "ns1.lab.test"}
    r = dns(admin, "10.0.0.53", "10.7.0.53")
    assert r["added"] == ["ns1.lab.test, 10.0.0.53, in Staging", "dns-10-7-0-53, 10.7.0.53, in Production"] and r["namespaces"][0]["name"] == "Lab"
    assert lines(admin) == {"ns1.lab.test": ("10.0.0.53", "Staging", ["DNS"]), "dns-10-7-0-53": ("10.7.0.53", "Production", ["DNS"])}
    assert network["asked"] == [(("10.0.0.53", "10.7.0.53"), ("10.0.0.53", "10.7.0.53"))]
    assert any("alice@lab.test Server added ns1.lab.test 10.0.0.53, Staging, category DNS: the DNS server of lab.test, in Administration, DNS" in x for x in audit())
    cat = admin.state()["names"]["cat"]
    assert "DNS" in cat["items"] and cat["map"]["DNS"] == "Infrastructure" and "Infrastructure" in cat["mains"]
    # offered once: a line deleted does not come back, a new server does
    i = next(x["id"] for x in admin.state()["servers"] if x["f"] == "dns-10-7-0-53")
    made(admin.delete(f"/api/servers/{i}"))
    assert dns(admin, "10.0.0.53", "10.7.0.53", "10.0.0.54")["added"] == ["dns-10-0-0-54, 10.0.0.54, in Staging"]
    assert set(lines(admin)) == {"ns1.lab.test", "dns-10-0-0-54"}


def test_a_domain_controller_is_one_line_with_both(admin, network):
    """Its name in the directory, its address from the resolver; the same machine is the DNS server."""
    subnet(admin)
    network["at"] = {"dc1.corp.test": "10.0.0.10"}
    network["names"] = {"10.0.0.10": "dc1.corp.test"}
    r = ad(admin, "DC1.corp.test", "dc2.corp.test:636")
    assert r["added"] == ["dc1.corp.test, 10.0.0.10, in Staging"]  # dc2 has no address today: it comes at the next Save
    assert dns(admin, "10.0.0.10")["added"] == ["dc1.corp.test: category DNS"]
    assert lines(admin) == {"dc1.corp.test": ("10.0.0.10", "Staging", ["Directory", "DNS"])}
    network["at"]["dc2.corp.test"] = "10.0.0.11"
    assert ad(admin, "dc1.corp.test", "dc2.corp.test:636", i=r["id"])["added"] == ["dc2.corp.test, 10.0.0.11, in Staging"]
    # a category an admin takes off stays off
    x = next(x for x in admin.state()["servers"] if x["f"] == "dc1.corp.test")
    made(admin.put(f"/api/servers/{x['id']}", json={"f": x["f"], "ip": x["ip"], "env": x["env"], "cats": ["DNS"]}))
    assert ad(admin, "dc1.corp.test", i=r["id"])["added"] == [] and lines(admin)["dc1.corp.test"][2] == ["DNS"]


def test_a_line_gets_its_name_when_it_is_known(admin, network):
    """Saved as a DNS server first, with no reverse name; then the directory names it."""
    assert dns(admin, "10.0.0.10")["added"] == ["dns-10-0-0-10, 10.0.0.10, in Production"]
    network["at"] = {"dc1.corp.test": "10.0.0.10"}
    assert ad(admin, "dc1.corp.test")["added"] == ["dc1.corp.test: category Directory"]
    assert lines(admin) == {"dc1.corp.test": ("10.0.0.10", "Production", ["DNS", "Directory"])}
    assert any("Server changed dc1.corp.test 10.0.0.10, Production; it was dns-10-0-0-10, its name is known now" in x for x in audit())


def test_the_name_and_the_environment_components_has(admin, network):
    made(admin.post("/api/components", json={"name": "ipa", "kind": "Server", "fqdns": ["ipa.lab.test"], "ips": ["10.8.0.5"], "env": "Lab"}))
    assert dns(admin, "10.8.0.5")["added"] == ["ipa.lab.test, 10.8.0.5, in Lab"]
    assert ad(admin, "10.8.0.6", kind="LDAP", name="ldap")["added"] == ["dc-10-8-0-6, 10.8.0.6, in Production"]


def scan(i, results, who="alice@lab.test"):
    """A scan of this subnet, with these answers."""
    with db.session() as s:
        tid = tasks.begin(s, "scan", i, "Scan", who, "Alice")
        s.commit()

    async def answers(hosts, do_ping, ports, job):
        return results, False
    before, scanner.scan = scanner.scan, answers
    try:
        return scanner._run(i, ["10.0.0.1"], True, [53, 88, 389, 636], tasks.Work(tid), who, "Alice", "")
    finally:
        scanner.scan = before


def test_what_a_scan_finds(admin, network):
    subnet(admin)
    i = admin.state()["subnets"][0]["id"]
    row = lambda a, *ports, name="": {"ip": a, "ping": True, "ports": list(ports), "name": name}  # noqa: E731
    found = [row("10.0.0.10", 53, 88, 389, 636, name="dc1.corp.test"), row("10.0.0.11", 88, 636), row("10.0.0.12", 389, name="ldap.corp.test"), row("10.0.0.53", 53), row("10.0.0.80", 22, 443)]
    network["serves"] = {"10.0.0.10": True, "10.0.0.53": True}
    assert scan(i, found) == 5
    assert lines(admin) == {"dc1.corp.test": ("10.0.0.10", "Staging", ["DNS", "Directory"]), "dc-10-0-0-11": ("10.0.0.11", "Staging", ["Directory"]),
                            "dns-10-0-0-53": ("10.0.0.53", "Staging", ["DNS"])}  # 389 alone is a printer as often as a directory
    assert any("Server added dns-10-0-0-53 10.0.0.53, Staging, category DNS: it answered the scan of mgmt" in x for x in audit())
    sql("delete from server")
    assert scan(i, found) == 5 and lines(admin) == {}  # offered once


def test_the_scan_is_kept_whatever_happens(admin, network, monkeypatch):
    subnet(admin)
    i = admin.state()["subnets"][0]["id"]

    def odd(*a, **k):
        raise KeyError("odd")
    monkeypatch.setattr(envlines, "from_scan", odd)
    assert scan(i, [{"ip": "10.0.0.53", "ping": True, "ports": [53], "name": ""}]) == 1
    assert admin.state()["subnets"][0]["scan"]["results"][0]["ip"] == "10.0.0.53"


def test_what_was_saved_before_comes_at_the_start(admin, network):
    sql("insert into setting (key, value) values ('dns', '{\"namespaces\": [{\"id\": \"n1\", \"name\": \"Lab\", \"domain\": \"lab.test\", \"servers\": [\"10.0.0.53\"], \"subnets\": []}]}')")
    network["at"] = {"dc.lab.test": "10.0.0.10"}  # the server of the directory of every test
    assert envlines.catch_up() == ["dns-10-0-0-53, 10.0.0.53, in Production", "dc.lab.test, 10.0.0.10, in Production"]
    assert envlines.catch_up() == [] and sql("select id from directory") == [(DIR,)]


def test_a_category_renamed_is_followed(admin, network):
    dns(admin, "10.0.0.53")
    made(admin.put("/api/names/cat/items", json={"orig": "DNS", "name": "Name servers", "main": "Infrastructure"}))
    dns(admin, "10.0.0.53", "10.0.0.54")
    assert [c for _ip, _env, c in lines(admin).values()] == [["Name servers"]] * 2


def test_the_lookups_never_hold_a_save(monkeypatch):
    """The real functions, with a resolver that hangs and one that does not know."""
    import socket
    import time

    def slow(name, *a):
        if name == "slow.lab.test":
            time.sleep(0.6)
        if name == "no.lab.test":
            raise socket.gaierror("no such name")
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.9", 0))]
    import importlib
    real = importlib.reload(envlines)
    monkeypatch.setattr(real, "WAIT", 0.2)
    monkeypatch.setattr(socket, "getaddrinfo", slow)
    t0 = time.monotonic()
    assert real.addresses(["dc1.lab.test", "slow.lab.test", "no.lab.test"]) == {"dc1.lab.test": "10.0.0.9"} and real.addresses([]) == {}
    assert real.names(["192.0.2.1"], ["127.0.0.1"]) == {} and real.names([], ["127.0.0.1"]) == {} and time.monotonic() - t0 < 1.5


def test_an_address_on_53_with_no_authority_is_not_a_dns_server(admin, network):
    """2.6d (Jerem, 21 December 2026, 07:43): "VMs are categories as DNS": the VMs of Kubernetes and of Objects answer on 53 too."""
    subnet(admin)
    i = admin.state()["subnets"][0]["id"]
    row = lambda a, *ports, name="": {"ip": a, "ping": True, "ports": list(ports), "name": name}  # noqa: E731
    network["serves"] = {"10.0.0.53": True, "10.0.0.60": False}  # 10.0.0.61 does not answer at all
    assert scan(i, [row("10.0.0.53", 53), row("10.0.0.60", 53, name="s3-default-0"), row("10.0.0.61", 53, 443)]) == 3
    assert lines(admin) == {"dns-10-0-0-53": ("10.0.0.53", "Staging", ["DNS"])}


def test_what_a_scan_made_dns_wrongly_is_undone_once(admin, network):
    sql("insert into setting (key, value) values ('dns', '{\"namespaces\": [{\"id\": \"n1\", \"name\": \"Lab\", \"domain\": \"lab.test\", \"servers\": [\"10.0.0.53\"], \"subnets\": []}]}')")
    with db.session() as s:
        s.add_all([Server(id="a", f="s3-default-0", ip="10.0.0.60", env="Production", cats=["DNS", "Objects"]),
                   Server(id="b", f="dns-10-0-0-61", ip="10.0.0.61", env="Production", cats=["DNS"]),
                   Server(id="c", f="dns-10-0-0-62", ip="10.0.0.62", env="Production", cats=["DNS"]),
                   Server(id="d", f="ns1.lab.test", ip="10.0.0.53", env="Production", cats=["DNS"])])
        put_setting(s, "envlines", {"seen": {"10.0.0.53": ["DNS"], "10.0.0.60": ["DNS"], "10.0.0.61": ["DNS"], "10.0.0.62": ["DNS"]}})
        s.commit()
        assert envlines.undo_wrong_dns(s) == []  # the network does not answer: the next start tries again
        network["serves"] = {"10.0.0.53": True, "10.0.0.60": False, "10.0.0.61": False, "10.0.0.62": True}
        assert sorted(envlines.undo_wrong_dns(s)) == ["dns-10-0-0-61", "s3-default-0"]
        s.commit()
        assert envlines.undo_wrong_dns(s) == []  # once
    assert lines(admin) == {"s3-default-0": ("10.0.0.60", "Production", ["Objects"]), "dns-10-0-0-62": ("10.0.0.62", "Production", ["DNS"]), "ns1.lab.test": ("10.0.0.53", "Production", ["DNS"])}
    assert any("Server deleted dns-10-0-0-61" in x and "with authority for none of the namespaces" in x for x in audit())
