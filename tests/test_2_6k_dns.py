"""2.6k: the DNS records of Active Directory: the list, a change with its steps, Undo, the approval, and what fills Network. The directory is played here."""

import datetime as dt

import pytest
from conftest import DIR, Browser, _as, audit, sql
from fakedns import ZONES, play

from itfactory import addns, adrecords, db, dnsq
from itfactory.core import put_setting
from itfactory.tables import AdDns, Directory, DnsChange, Element, IpAddress, Server, Subnet, now


def acts() -> str:
    return "\n".join(audit())


@pytest.fixture
def ad(monkeypatch, admin):
    x = play(monkeypatch, adrecords)
    monkeypatch.setattr(adrecords, "_alive", lambda ips: {i: i in x.up for i in ips})
    monkeypatch.setattr(adrecords, "servers", lambda s, d, n: [("dc1", "192.0.2.10"), ("dc2", "192.0.2.11")])
    x.up = set()
    with db.session() as s:
        s.get(Directory, DIR).config = {"servers": ["dc1.lab.test"], "enc": "LDAPS"}
        s.add(Subnet(id="lab", name="Lab servers", cidr="192.0.2.0/24", lo=3221225984, hi=3221226239, gw="192.0.2.1", vlan="", who="all", groups=[], person="", right="take", envs=["Lab"], els=[],
                     ranges=[{"id": "r1", "type": "dhcp", "from": "192.0.2.200", "to": "192.0.2.220", "note": "", "el": ""}], aliases=[]))
        s.commit()
    return x


def _acc(admin, name="svc-dns", **more) -> str:
    r = admin.post("/api/accounts", json={"name": name, "passwords": {"": "Dns-Passw0rd-1"}, **more}).json()
    return next(a["id"] for a in r["state"]["accounts"] if a["name"] == name)


def ready(admin, ad) -> None:
    """Read once, with an account that writes."""
    assert admin.post(f"/api/addns/{DIR}/read").status_code == 200
    assert admin.put(f"/api/addns/{DIR}", json={"form": {"acc": _acc(admin), "auto": False}}).status_code == 200


def form(**f) -> dict:
    return {"form": {"dir": DIR, "why": "Moved to the new range"} | f}


def row(admin, name: str) -> dict:
    return next(r for r in admin.get(f"/api/addns?q={name}").json()["rows"] if r["n"] == name)


# ---------- the records themselves


def test_a_record_is_written_as_microsoft_says():
    b = addns.a_record("192.0.2.21", 9, 1200)
    assert b[:4] == b"\x04\x00\x01\x00" and b[4:6] == b"\x05\xf0" and b[24:] == bytes([192, 0, 2, 21])
    assert addns.read(b) == {"k": 1, "v": "192.0.2.21", "ttl": 1200, "serial": 9, "at": ""}
    p = addns.read(addns.ptr_record("Web01.lab.test.", 9))
    assert p["k"] == addns.PTR and p["v"] == "web01.lab.test"
    assert addns.read(addns.tombstone(3))["k"] == addns.TOMB
    assert addns.read(b"short")["k"] == -1
    assert addns.ip_of("2.0.192.in-addr.arpa", "21") == "192.0.2.21" and addns.ip_of("0.192.in-addr.arpa", "21.2") == "192.0.2.21" and addns.ip_of("2.0.192.in-addr.arpa", "@") == ""


def test_the_smallest_zone_is_taken():
    zs = [{"n": "lab.test", "rev": False}, {"n": "dev.lab.test", "rev": False}, {"n": "192.in-addr.arpa", "rev": True}, {"n": "2.0.192.in-addr.arpa", "rev": True}]
    assert addns.forward(zs, "a.dev.lab.test") == (zs[1], "a") and addns.forward(zs, "a.b.lab.test") == (zs[0], "a.b")
    assert addns.backward(zs, "192.0.2.21") == (zs[3], "21") and addns.backward(zs, "192.9.8.7") == (zs[2], "7.8.9") and addns.backward(zs, "10.0.0.1") == (None, "")


# ---------- the list


def test_only_admins(user, admin, ad):
    for how, path in (("get", ""), ("post", "/look"), ("post", f"/{DIR}/read"), ("get", f"/{DIR}/network"), ("post", "/changes")):
        r = getattr(user, how)("/api/addns" + path, **({"json": {}} if how == "post" else {}))
        assert r.status_code == 403, path
    out = admin.get("/api/addns").json()
    assert out["dirs"][0]["name"] == "lab.test" and out["dirs"][0]["at"] == "" and out["rows"] == []


def test_the_list_says_what_is_wrong(admin, ad):
    ad.host("web01", "192.0.2.21")
    ad.host("web02", "192.0.2.22", back=None)
    ad.host("db01", "192.0.2.31", back="db-old.lab.test")
    ad.host("app07", "198.51.100.7")
    ad.host("old-print", "192.0.2.50", hours=3_700_000)
    ad.host("_gc", "192.0.2.10")
    with db.session() as s:
        s.add(IpAddress(subnet_id="lab", ip="192.0.2.21", host="web01", fqdn="", fn="Web", owner="alice@lab.test"))
        s.add(IpAddress(subnet_id="lab", ip="192.0.2.31", host="db-01", fqdn="", fn="Database", owner="alice@lab.test"))
        s.get(Subnet, "lab").scan = {"at": (now() - dt.timedelta(days=41)).isoformat(), "results": [{"ip": "192.0.2.50"}]}
        s.commit()
    assert admin.post(f"/api/addns/{DIR}/read").status_code == 200
    with db.session() as s:
        s.get(Subnet, "lab").scan = {"at": now().isoformat(), "results": [{"ip": "192.0.2.21"}, {"ip": "192.0.2.31"}, {"ip": "192.0.2.22"}]}
        s.commit()
    out = admin.get("/api/addns").json()
    by = {r["n"]: r for r in out["rows"]}
    assert set(by) == {"web01", "web02", "db01", "app07", "old-print", "dc1"} and out["n"] == {"all": 6, "look": 3, "net": 5}
    assert by["web01"]["back"]["st"] == "good" and by["web01"]["net"] == {"st": "same", "say": "Lab servers"} and by["web01"]["ans"]["say"] == "Yes" and not by["web01"]["look"]
    assert by["web02"]["back"]["say"] == "Missing" and not by["web02"]["look"]
    assert by["db01"]["back"]["say"] == "Says db-old" and by["db01"]["net"]["say"] == "Lab servers, as db-01" and by["db01"]["look"]
    assert by["app07"]["back"]["say"] == "No reverse zone" and by["app07"]["net"]["say"] == "In no subnet" and by["app07"]["ans"]["say"] == "Not scanned"
    assert by["old-print"]["ans"]["say"] == "Not for 41 days" and by["old-print"]["date"].startswith("2023") and by["old-print"]["look"]
    assert by["dc1"]["dc"] and [z["n"] for z in out["dirs"][0]["zones"]] == ["lab.test", "2.0.192.in-addr.arpa"]
    assert {r["n"] for r in admin.get("/api/addns?show=look").json()["rows"]} == {"db01", "app07", "old-print"}
    assert [r["n"] for r in admin.get("/api/addns?q=192.0.2.5").json()["rows"]] == ["old-print"]
    assert "DNS records read lab.test 6 addresses in 2 zones" in acts()
    assert ad.signed == [("svc-read", False)]  # the reading never opens the directory for a change


# ---------- a change


def test_a_change_shows_its_steps_then_writes(admin, ad):
    ad.host("web02", "192.0.2.22", back=None)
    ready(admin, ad)
    with db.session() as s:
        s.add(IpAddress(subnet_id="lab", ip="192.0.2.22", host="web02", fqdn="web02.lab.test", fn="Web", owner="bob@lab.test"))
        s.commit()
    body = form(kind="change", rows=["web02.lab.test|192.0.2.22"], fqdn="web02.lab.test", ip="192.0.2.40")
    p = admin.post("/api/addns/look", json=body).json()
    assert [(x["what"], x["detail"]) for x in p["steps"]] == [
        ("web02.lab.test", "192.0.2.22 becomes 192.0.2.40"), ("Reverse record of 192.0.2.40", "web02.lab.test, new"), ("Network", "192.0.2.22 is free again, 192.0.2.40 is taken by web02")]
    assert p["warn"] == ["Nothing answers at 192.0.2.40, and no other name has it."] and not p["bad"] and p["acc"] and p["servers"] == 2 and not p["on"]
    assert ad.says("web02") == ["192.0.2.22"] and not any(w for _, w in ad.signed)  # nothing written yet
    r = admin.post("/api/addns/changes", json=body)
    assert r.status_code == 200, r.text
    x = r.json()
    assert x["num"] == "DNS-0001" and x["state"] == "written" and x["canUndo"] and x["title"] == "web02.lab.test moves from 192.0.2.22 to 192.0.2.40"
    assert ad.says("web02") == ["192.0.2.40"] and ad.says("40", "2.0.192.in-addr.arpa") == ["web02.lab.test"] and ad.signed[-1] == ("svc-dns@lab.test", True)
    with db.session() as s:
        a = s.get(IpAddress, ("lab", "192.0.2.40"))
        assert s.get(IpAddress, ("lab", "192.0.2.22")) is None and (a.host, a.fn, a.owner) == ("web02", "Web", "bob@lab.test")
    assert row(admin, "web02")["ip"] == "192.0.2.40"  # the list follows at once
    assert "DNS record changed web02.lab.test DNS-0001, 192.0.2.22 becomes 192.0.2.40: Moved to the new range" in acts()


def test_undo_puts_everything_back(admin, ad):
    ad.host("web02", "192.0.2.22")
    ready(admin, ad)
    before = {k: v for k, v in ad.d[f"DC=web02,DC=lab.test,{ZONES}"].items()}
    x = admin.post("/api/addns/changes", json=form(kind="change", rows=["web02.lab.test|192.0.2.22"], fqdn="www.lab.test", ip="192.0.2.41")).json()
    assert ad.says("web02") == [] and ad.says("www") == ["192.0.2.41"] and ad.says("22", "2.0.192.in-addr.arpa") == []
    r = admin.post(f"/api/addns/changes/{x['id']}/undo", json={})
    assert r.status_code == 200 and r.json()["num"] == "DNS-0002" and r.json()["title"].startswith("DNS-0001 undone")
    assert ad.says("web02") == ["192.0.2.22"] and ad.says("www") == [] and ad.says("22", "2.0.192.in-addr.arpa") == ["web02.lab.test"] and ad.says("41", "2.0.192.in-addr.arpa") == []
    assert ad.d[f"DC=web02,DC=lab.test,{ZONES}"]["dnsRecord"] == before["dnsRecord"]
    assert row(admin, "web02")["ip"] == "192.0.2.22" and sql("select count(*) from ip_address")[0][0] == 0
    assert admin.post(f"/api/addns/changes/{x['id']}/undo", json={}).status_code == 409


def test_undo_never_covers_a_later_change(admin, ad):
    ad.host("web02", "192.0.2.22")
    ready(admin, ad)
    x = admin.post("/api/addns/changes", json=form(kind="change", rows=["web02.lab.test|192.0.2.22"], fqdn="web02.lab.test", ip="192.0.2.41")).json()
    ad.d[f"DC=web02,DC=lab.test,{ZONES}"]["dnsRecord"] = [addns.a_record("192.0.2.60", 9)]  # somebody, in the DNS console
    r = admin.post(f"/api/addns/changes/{x['id']}/undo", json={})
    assert r.status_code == 409 and "changed meanwhile" in r.json()["error"]
    assert ad.says("web02") == ["192.0.2.60"] and ad.says("41", "2.0.192.in-addr.arpa") == ["web02.lab.test"]


def test_remove_shows_what_is_known_first(admin, ad):
    ad.host("old-print", "192.0.2.50")
    ad.host("wiki", "192.0.2.63")
    ad.computer("old-print", last=134_000_000_000_000_000, off=False)
    ready(admin, ad)
    with db.session() as s:
        s.add(Element(id="c1", name="cluster-a", kind="AHV cluster", env="Lab"))
        put_setting(s, "prism:vms:c1", {"vms": [{"id": "1", "n": "wiki", "ips": ["192.0.2.63"]}]})
        s.add(Server(id="s1", f="wiki.lab.test", ip="192.0.2.63", env="Lab", cats=[]))
        s.commit()
    ad.up = {"192.0.2.63"}
    p = admin.post("/api/addns/look", json=form(kind="remove", rows=["old-print.lab.test|192.0.2.50", "wiki.lab.test|192.0.2.63"])).json()
    a, b = p["proof"]
    assert a["computer"].startswith("Last sign-in 2025") and not a["up"] and a["vm"] == "" and b["up"] and b["last"] == "Now"
    assert "wiki.lab.test is in Environments too: change it there." in p["warn"]
    r = admin.post("/api/addns/changes", json=form(kind="remove", rows=["old-print.lab.test|192.0.2.50"]))
    assert r.status_code == 200 and ad.says("old-print") == [] and ad.says("wiki") == ["192.0.2.63"]
    n = ad.d[f"DC=old-print,DC=lab.test,{ZONES}"]
    assert n["dNSTombstoned"] == [b"TRUE"] and [addns.read(x)["k"] for x in n["dnsRecord"]] == [addns.TOMB]  # as the DNS console of Windows leaves it
    r = admin.post("/api/addns/changes", json=form(kind="add", fqdn="old-print.lab.test", ip="192.0.2.51"))  # the same name again, over what was left
    assert r.status_code == 200 and ad.says("old-print") == ["192.0.2.51"] and ad.d[f"DC=old-print,DC=lab.test,{ZONES}"]["dNSTombstoned"] == [b"FALSE"]


def test_other_records_of_the_name_stay(admin, ad):
    ad.host("web01", "192.0.2.21")
    ad.host("web01", "192.0.2.23", back=None)
    six = addns.record(addns.AAAA, bytes(15) + b"\x01", 3)
    ad.d[f"DC=web01,DC=lab.test,{ZONES}"]["dnsRecord"].append(six)
    ready(admin, ad)
    assert row(admin, "web01")["more"] == ["IPv6 ::1"]
    assert admin.post("/api/addns/changes", json=form(kind="remove", rows=["web01.lab.test|192.0.2.21"])).status_code == 200
    assert ad.says("web01") == ["192.0.2.23"] and six in ad.d[f"DC=web01,DC=lab.test,{ZONES}"]["dnsRecord"]


def test_what_is_never_touched(admin, ad):
    ad.host("web01", "192.0.2.21")
    ready(admin, ad)
    for f, why in (
        (form(kind="remove", rows=["dc1.lab.test|192.0.2.10"]), "domain controller"),
        (form(kind="add", fqdn="dc1.lab.test", ip="192.0.2.77"), "domain controller"),
        (form(kind="add", fqdn="new.lab.test", ip="192.0.2.10"), "domain controller"),
        (form(kind="add", fqdn="new.other.test", ip="192.0.2.77"), "No zone"),
        (form(kind="remove", rows=["web01.lab.test|192.0.2.99"]), "read the records again"),
    ):
        for path in ("look", "changes"):
            r = admin.post(f"/api/addns/{path}", json=f)
            assert r.status_code == 409 and why in r.json()["error"], (path, why, r.text)
    for f, why in ((form(kind="add", fqdn="x", ip="192.0.2.77"), "full name"), (form(kind="add", fqdn="x.lab.test", ip="1.2.3"), "address"), (form(kind="drop"), "Choose"), (form(kind="remove"), "Tick")):
        r = admin.post("/api/addns/look", json=f)
        assert r.status_code == 400 and why in r.json()["error"], r.text
    r = admin.post("/api/addns/changes", json=form(kind="add", fqdn="x.lab.test", ip="192.0.2.77", why=""))
    assert r.status_code == 400 and "why" in r.json()["error"]
    p = admin.post("/api/addns/look", json=form(kind="add", fqdn="x.lab.test", ip="192.0.2.255")).json()
    assert p["bad"] and admin.post("/api/addns/changes", json=form(kind="add", fqdn="x.lab.test", ip="192.0.2.255")).status_code == 409


def test_an_address_taken_by_another_is_said(admin, ad):
    ad.host("db01", "192.0.2.31")
    ready(admin, ad)
    with db.session() as s:
        s.add(IpAddress(subnet_id="lab", ip="192.0.2.31", host="db-01", fqdn="", fn="Database", owner="bob@lab.test"))
        s.commit()
    ad.up = {"192.0.2.31"}
    p = admin.post("/api/addns/look", json=form(kind="add", fqdn="x.lab.test", ip="192.0.2.31")).json()
    assert "192.0.2.31 is taken in Network by db-01" in p["bad"][0] and any("answers now" in w for w in p["warn"]) and any("db01.lab.test too" in w for w in p["warn"])
    assert "The reverse record of 192.0.2.31 said db01.lab.test: it says x.lab.test from now on." in p["warn"]
    p = admin.post("/api/addns/look", json=form(kind="add", fqdn="x.lab.test", ip="192.0.2.31", net=False)).json()
    assert not p["bad"]


def test_the_account_that_writes(admin, ad):
    ad.host("web01", "192.0.2.21")
    assert admin.post(f"/api/addns/{DIR}/read").status_code == 200
    r = admin.post("/api/addns/changes", json=form(kind="remove", rows=["web01.lab.test|192.0.2.21"]))
    assert r.status_code == 409 and "No account that writes" in r.json()["error"]
    gated = _acc(admin, "svc-gated", approval={"by": "", "max": 4})
    assert "needs an approval" in admin.put(f"/api/addns/{DIR}", json={"form": {"acc": gated}}).json()["error"]
    admin.put(f"/api/addns/{DIR}", json={"form": {"acc": _acc(admin)}})
    out = admin.post(f"/api/addns/{DIR}/check").json()
    assert out["ok"] and [z["say"] for z in out["zones"]] == ["Right given", "Right given"]
    ad.rights["svc-dns@lab.test"] = {"make"}
    out = admin.post(f"/api/addns/{DIR}/check").json()
    assert not out["ok"] and "not change or remove" in out["zones"][0]["say"] and len(out["zones"][0]["cmd"]) == 2
    assert out["zones"][0]["cmd"][0] == f'dsacls "DC=lab.test,{ZONES}" /G "svc-dns@lab.test:CC;dnsNode"'
    r = admin.post("/api/addns/changes", json=form(kind="remove", rows=["web01.lab.test|192.0.2.21"]))
    assert r.status_code == 409 and "has no right on web01.lab.test" in r.json()["error"] and "Nothing was written" in r.json()["error"]
    r = admin.post("/api/addns/changes", json=form(kind="add", fqdn="new.lab.test", ip="192.0.2.21"))  # the name can be made, its reverse record cannot be changed
    assert r.status_code == 409 and ad.says("21", "2.0.192.in-addr.arpa") == ["web01.lab.test"]
    assert sql("select count(*) from dns_change")[0][0] == 0


def test_another_admin_approves_where_the_environment_asks(admin, ad):
    ad.host("web01", "192.0.2.21")
    ready(admin, ad)
    with db.session() as s:
        put_setting(s, "itops", {"approve": {"Lab": True}})
        s.commit()
    body = form(kind="remove", rows=["web01.lab.test|192.0.2.21"])
    assert "no other admin" in admin.post("/api/addns/changes", json=body).json()["error"]
    dave = _as("adam")
    p = admin.post("/api/addns/look", json=body).json()
    assert p["on"] == ["Lab"] and p["others"]
    x = admin.post("/api/addns/changes", json=body).json()
    assert x["state"] == "wait" and ad.says("web01") == ["192.0.2.21"] and x["steps"]
    assert "Another admin approves" in admin.post(f"/api/addns/changes/{x['id']}/approve", json={}).json()["error"]
    e = Browser()
    e.login("emergency")
    assert "emergency account" in e.post(f"/api/addns/changes/{x['id']}/approve", json={}).json()["error"]
    assert dave.get("/api/addns").json()["changes"][0]["canAnswer"]
    y = dave.post(f"/api/addns/changes/{x['id']}/approve", json={}).json()
    assert y["state"] == "written" and ad.says("web01") == [] and "DNS change approved" in acts()
    ad.host("web03", "192.0.2.24")
    admin.post(f"/api/addns/{DIR}/read")
    x = admin.post("/api/addns/changes", json=form(kind="remove", rows=["web03.lab.test|192.0.2.24"])).json()
    assert dave.post(f"/api/addns/changes/{x['id']}/refuse", json={"reason": ""}).status_code == 400
    assert dave.post(f"/api/addns/changes/{x['id']}/refuse", json={"reason": "Still used by the shop"}).json()["state"] == "refused"
    assert ad.says("web03") == ["192.0.2.24"] and dave.post(f"/api/addns/changes/{x['id']}/approve", json={}).status_code == 409


def test_each_dns_server_is_asked(admin, ad, monkeypatch):
    ad.host("web01", "192.0.2.21")
    ready(admin, ad)
    x = admin.post("/api/addns/changes", json=form(kind="change", rows=["web01.lab.test|192.0.2.21"], fqdn="web01.lab.test", ip="192.0.2.45")).json()
    late = {"192.0.2.11": "192.0.2.21"}

    async def ask(server, name, qtype="A", timeout=2.0, port=53):
        return dnsq.Answer(0, [late.get(server, "192.0.2.45")], 1)

    monkeypatch.setattr(dnsq, "ask", ask)
    a = admin.get(f"/api/addns/changes/{x['id']}").json()["ask"]
    assert a == [{"n": "dc1", "ok": True, "say": "up to date"}, {"n": "dc2", "ok": False, "say": "still gives 192.0.2.21"}]
    late.clear()
    assert all(i["ok"] for i in admin.get(f"/api/addns/changes/{x['id']}").json()["ask"])
    assert admin.get("/api/addns/changes/none").status_code == 404


# ---------- Network, From Active Directory


def test_network_is_filled_from_active_directory(admin, ad):
    for n, ip in (("app11", "192.0.2.90"), ("app12", "192.0.2.91"), ("mon01", "192.0.2.35"), ("db01", "192.0.2.31"), ("pc-7", "192.0.2.205"), ("gw", "192.0.2.1"), ("alias11", "192.0.2.90"), ("far", "198.51.100.7")):
        ad.host(n, ip)
    ad.put("CN=198.51.100.0/24,CN=Subnets,CN=Sites,CN=Configuration,DC=lab,DC=test", objectClass="subnet", name="198.51.100.0/24", siteObject="CN=Lyon,CN=Sites", description="")
    ad.put("CN=192.0.2.128/25,CN=Subnets,CN=Sites,CN=Configuration,DC=lab,DC=test", objectClass="subnet", name="192.0.2.128/25", siteObject="CN=Lyon,CN=Sites", description="")
    with db.session() as s:
        s.add(IpAddress(subnet_id="lab", ip="192.0.2.35", host="", fqdn="", fn="Monitoring", owner="bob@lab.test"))
        s.add(IpAddress(subnet_id="lab", ip="192.0.2.31", host="db-01", fqdn="", fn="Database", owner="bob@lab.test"))
        s.commit()
    admin.post(f"/api/addns/{DIR}/read")
    out = admin.get(f"/api/addns/{DIR}/network").json()
    st = {r["n"]: (r["st"], r["can"]) for r in out["ips"]}
    assert st == {"alias11": ("new", True), "app11": ("second", False), "app12": ("new", True), "mon01": ("name", True), "db01": ("other", False), "pc-7": ("pool", False), "gw": ("gateway", False),
                  "far": ("nosub", False), "dc1": ("new", True)}
    assert next(r["say"] for r in out["ips"] if r["n"] == "db01") == "Network says db-01: yours stays"
    assert {n["cidr"]: (n["can"], n["name"]) for n in out["nets"]} == {"198.51.100.0/24": (True, "Lyon 198.51.100.0"), "192.0.2.128/25": (False, "Lyon 192.0.2.128")}
    r = admin.post(f"/api/addns/{DIR}/network", json={"keys": [r["key"] for r in out["ips"]], "cidrs": ["198.51.100.0/24", "192.0.2.128/25"]})
    assert r.json() == {"nets": 1, "ips": 5}
    with db.session() as s:
        got = {(i.ip, i.host, i.fn, i.owner) for i in s.query(IpAddress)}
        assert ("192.0.2.91", "app12", "From Active Directory", "alice@lab.test") in got and ("192.0.2.35", "mon01", "Monitoring", "bob@lab.test") in got
        assert ("192.0.2.31", "db-01", "Database", "bob@lab.test") in got and any(i[0] == "198.51.100.7" for i in got) and not any(i[0] in ("192.0.2.205", "192.0.2.1") for i in got)
    assert "Subnets added from Active Directory lab.test Lyon 198.51.100.0 (198.51.100.0/24)" in acts() and "Addresses added from Active Directory lab.test 5: " in acts()
    assert admin.get(f"/api/addns/{DIR}/network").json()["same"] == 5


def test_every_night_and_an_address_released_does_not_come_back(admin, ad):
    ad.host("app11", "192.0.2.90")
    assert adrecords.tick() == 0  # never read by hand: nothing by itself
    ready(admin, ad)
    with db.session() as s:
        put_setting(s, "addns", {"dirs": {DIR: {"acc": "", "auto": True}}})
        s.get(AdDns, DIR).at = now() - dt.timedelta(days=2)
        s.commit()
    assert adrecords.tick() == 1 and adrecords.tick() == 0
    with db.session() as s:
        assert {i.ip for i in s.query(IpAddress)} == {"192.0.2.90", "192.0.2.10"}
        s.delete(s.get(IpAddress, ("lab", "192.0.2.90")))
        s.get(AdDns, DIR).at = now() - dt.timedelta(days=2)
        s.commit()
    ad.host("app12", "192.0.2.91")
    assert adrecords.tick() == 1
    with db.session() as s:
        assert {i.ip for i in s.query(IpAddress)} == {"192.0.2.91", "192.0.2.10"}
    ad.d.clear()  # the directory does not answer as before: the old list stays, and the page says why
    with db.session() as s:
        s.get(AdDns, DIR).at = now() - dt.timedelta(days=2)
        s.commit()
    adrecords.tick()
    out = admin.get("/api/addns").json()
    assert "shows no DNS zone" in out["dirs"][0]["err"] and out["n"]["all"] == 3


def test_a_password_that_cannot_open_is_said(admin, monkeypatch):
    """2.6k: AD passwords asked for a name that does not exist when the account was not in the vault any more: an error 500."""
    from itfactory.core import Stop
    from itfactory.routes import adpasswords
    from itfactory import directory

    with db.session() as s, pytest.raises(Stop) as e:
        adpasswords.reset_login(s, directory.Directory(DIR, "lab.test", directory.AD, {}, ""), {DIR: {"acc": "gone"}})
    assert e.value.status == 409 and "not in the vault any more" in e.value.message
    assert DnsChange.__tablename__ == "dns_change"
