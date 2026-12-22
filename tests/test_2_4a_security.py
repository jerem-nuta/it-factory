"""2.4a: Security for Nutanix Flow (Jerem, 17 December 13:40 and 14:06), read from a stand-in Prism Central.

The stand-in of 2.1 (anna, vortirgen, pc01) also answers the categories, the Flow policies, the address groups and the service
groups, with the v4 microseg shapes. The shop application (AppType: Shop) has three tiers, LB, Web and DB, in the enforced policy
web-app; the CRM application is in Monitor with SSH open to anything; an isolation policy keeps Test from Production; one VM is
in no policy. carol owns web-01 in Prism Central; bob owns db-01. Flow logs totals are written straight into flow_hour.
"""

import datetime as dt

import pytest
import test_2_0b_prism_import as base
import test_2_1_inventory as inv_base
from conftest import DIR, audit, sql
from itfactory import prism, web
from itfactory.tables import SecChange, SecPolicy, SecRule, SecSource, SecWorkload

ANNA = base.ANNA
CATS = {"c-shop": ("AppType", "Shop"), "c-lb": ("AppTier", "LB"), "c-web": ("AppTier", "Web"), "c-db": ("AppTier", "DB"), "c-crm": ("AppType", "CRM"),
        "c-test": ("Environment", "Test"), "c-prod": ("Environment", "Production"), "c-unc": ("AppType", "Unclassified")}


def vm(id_, name, ip, cats, owner=""):
    x = inv_base.vm(id_, name, ANNA, subs=["s1"], ips=[ip], owner=owner)
    return x | {"categories": [{"extId": c} for c in cats]}


def rule(kind, sec=(), **spec):
    keys = {"src": "srcCategoryReferences", "dst": "destCategoryReferences", "sall": "srcAllowSpec", "dall": "destAllowSpec", "sag": "srcAddressGroupReferences",
            "svc": "serviceGroupReferences", "act": "securedGroupAction"}
    body = {"securedGroupCategoryReferences": list(sec)} if sec else {}
    for k, v in spec.items():
        if k == "tcp":
            body["tcpServices"] = [{"startPort": a, "endPort": b} for a, b in v]
        else:
            body[keys[k]] = v
    return {"type": kind, "spec": body}


def policies(web_port=8443, crm="MONITOR"):
    return [
        {"extId": "p-web", "name": "web-app", "type": "APPLICATION", "state": "ENFORCE", "isHitlogEnabled": True, "securedGroups": ["c-shop"], "rules": [
            rule("APPLICATION", ["c-shop", "c-lb"], sag=["ag-office"], tcp=[(443, 443)]),
            rule("APPLICATION", ["c-shop", "c-web"], src=["c-lb"], tcp=[(web_port, web_port)]),
            rule("APPLICATION", ["c-shop", "c-db"], src=["c-web"], tcp=[(5432, 5432)]),
            rule("APPLICATION", ["c-shop", "c-web"], dall="ALL"),  # outbound: Allow all
            rule("INTRA_GROUP", ["c-shop", "c-web"], act="DENY")]},
        {"extId": "p-crm", "name": "app-crm", "type": "APPLICATION", "state": crm, "securedGroups": ["c-crm"], "rules": [
            rule("APPLICATION", ["c-crm"], sall="ALL", tcp=[(22, 22)])]},
        {"extId": "p-iso", "name": "isolate-test-prod", "type": "ISOLATION", "state": "ENFORCE", "rules": [
            {"type": "TWO_ENV_ISOLATION", "spec": {"firstIsolationGroup": ["c-test"], "secondIsolationGroup": ["c-prod"]}}]},
        {"extId": "p-unc", "name": "unclassified-monitor", "type": "APPLICATION", "state": "MONITOR", "securedGroups": ["c-unc"], "rules": [
            rule("APPLICATION", ["c-unc"], sall="ALL"), rule("APPLICATION", ["c-unc"], dall="ALL")]},
    ]


SEC = {
    "/api/prism/v4.0/config/categories": base.page([{"extId": k, "key": a, "value": b} for k, (a, b) in CATS.items()]),
    "/api/microseg/v4.0/config/policies": base.page(policies()),
    "/api/microseg/v4.0/config/address-groups": base.page([{"extId": "ag-office", "name": "Office users", "ipv4Addresses": [{"value": "10.68.0.0", "prefixLength": 16}]}]),
    "/api/microseg/v4.0/config/service-groups": base.page([{"extId": "sg-web", "name": "web", "tcpServices": [{"startPort": 80, "endPort": 80}]}]),
    "/api/vmm/v4.0/ahv/config/vms": base.page([
        vm("v-lb", "lb-01", "10.120.0.10", ["c-shop", "c-lb", "c-prod"]),
        vm("v-web", "web-01", "10.120.0.11", ["c-shop", "c-web", "c-prod"], owner="u-carol"),
        vm("v-db", "db-01", "10.120.0.12", ["c-shop", "c-db", "c-prod"], owner="u-bob"),
        vm("v-crm", "crm-01", "10.120.0.20", ["c-crm", "c-test"]),
        vm("v-lone", "lonely-01", "10.120.0.30", ["c-unc"]),
    ]),
    "/api/iam/v4.0/authn/users": base.page([{"extId": "u-carol", "username": "carol@lab.test"}, {"extId": "u-bob", "username": "bob@lab.test"}]),
}


@pytest.fixture
def lab(monkeypatch):
    answers = base.ANSWERS | inv_base.MORE | SEC

    def fetch(c, base_, path, auth, body=None):
        p = path.split("?")[0]
        if body is not None:
            return 404, {}
        if "/stats/" in p:
            return 400, {}
        out = answers.get(p)
        if out is None:
            return 404, {}
        return (200, {"data": []}) if "$page=" in path and "$page=0" not in path else (200, out)
    monkeypatch.setattr(prism, "fetch", fetch)
    monkeypatch.setattr(web, "check_target", lambda url: None)
    return answers


def read(admin, answers):
    pc = inv_base.ready(admin)
    r = admin.post(f"/api/components/{pc}/prism/read")
    assert r.status_code == 200 and r.json()["ok"], r.text
    return pc


def flows(*rows):
    at = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    for src, dst, port, action, n in rows:
        sql("INSERT INTO flow_hour (at, src, dst, port, proto, action, policy, n) VALUES (:at, :src, :dst, :port, 'TCP', :a, 'web-app', :n)",
            at=at, src=src, dst=dst, port=port, a=action, n=n)


def ref_of(b, name):
    items = b.get("/api/security/find", params={"q": name}).json()["items"]
    return next(x["ref"] for x in items if x["name"] == name)


def test_every_flow_rule_is_kept_in_the_security_model(admin, lab):
    read(admin, lab)
    with __import__("itfactory").db.session() as s:
        src = s.query(SecSource).one()
        assert (src.kind, src.name, src.found["policies"], src.found["rules"], src.found["workloads"]) == ("flow", "pc01", 4, 9, 5)
        assert src.calls and src.calls > 5 and src.took is not None
        pols = {p.name: p for p in s.query(SecPolicy)}
        assert (pols["web-app"].mode, pols["web-app"].kind, pols["web-app"].secures) == ("enforced", "application", ["AppType: Shop"])
        assert (pols["app-crm"].mode, pols["isolate-test-prod"].kind) == ("monitor", "isolation")
        rules = {(r.dir, tuple(r.tier), r.ports[0]): r for r in s.query(SecRule).filter(SecRule.policy == pols["web-app"].id)}
        shop = "AppType: Shop"
        assert rules[("in", (shop, "AppTier: LB"), "TCP 443")].src == [{"k": "addr", "v": "Office users"}]
        assert rules[("in", (shop, "AppTier: Web"), "TCP 8443")].src == [{"k": "cat", "v": "AppTier: LB", "cats": ["AppTier: LB"]}]
        assert rules[("out", (shop, "AppTier: Web"), "any")].dst == [{"k": "any", "v": "Anything"}]
        assert rules[("within", (shop, "AppTier: Web"), "any")].action == "deny"
        assert pols["web-app"].meta["all"] == [shop, "AppTier: LB", "AppTier: Web", "AppTier: DB"] or set(pols["web-app"].meta["all"]) == {shop, "AppTier: LB", "AppTier: Web", "AppTier: DB"}
        iso = s.query(SecRule).filter(SecRule.policy == pols["isolate-test-prod"].id).one()
        test, prod = ({"k": "cat", "v": f"Environment: {x}", "cats": [f"Environment: {x}"]} for x in ("Test", "Production"))
        assert (iso.dir, iso.src, iso.dst) == ("isolation", [test], [prod])
        assert {w.name: w.labels for w in s.query(SecWorkload)}["web-01"] == ["AppType: Shop", "AppTier: Web", "Environment: Production"]
        assert s.query(SecChange).count() == 0  # the first reading changes nothing: it is the start
    pc = base.el(admin, "pc01")
    assert "4 security policies" in pc["meta"]["prism"]["seen"]


def test_protections_say_only_what_needs_me(admin, lab):
    read(admin, lab)
    p = admin.get("/api/security/protections").json()
    assert {x["name"]: (x["mode"], x["rules"], x["vms"]) for x in p["policies"]} == {
        "web-app": ("enforced", 5, 3), "app-crm": ("monitor", 1, 1), "isolate-test-prod": ("enforced", 1, 4), "unclassified-monitor": ("monitor", 2, 1)}
    needs = {x["key"].split(":")[0]: x for x in p["needs"]}
    assert needs["nopolicy"]["title"] == "1 VM in no policy" and [x["name"] for x in needs["nopolicy"]["refs"]] == ["lonely-01"]
    assert "unclassified-monitor" in needs["nopolicy"]["text"]  # covered only by the Monitor policy on AppType: Unclassified
    assert needs["monitor"]["title"] == "app-crm in Monitor"  # unclassified-monitor is not counted: it is meant to stay in Monitor
    assert needs["any"]["level"] == "bad" and needs["any"]["title"] == "1 rule open to any address" and "app-crm: TCP 22 from Any" in needs["any"]["text"]
    assert needs["allowall"]["text"].startswith("web-app lets its VMs reach anything outside")
    one = admin.get(f"/api/security/policies/{next(x['id'] for x in p['policies'] if x['name'] == 'web-app')}").json()
    office = next(r for r in one["rules"] if r["from"][0]["text"] == "Office users")
    assert office["from"][0]["items"] == ["10.68.0.0/16"] and office["to"][0]["text"] == "AppTier: LB" and office["ports"] == ["TCP 443"]
    assert [r["kind"] for r in one["rules"]] == ["Inbound", "Within", "Within", "Outbound", "Same tier"]
    assert [r["seen"] for r in one["rules"]][:3] == [0, 0, 0]  # read, no traffic yet


def test_the_map_draws_the_rules_of_a_vm_and_the_traffic_flow_logs_saw(admin, lab):
    read(admin, lab)
    flows(("10.120.0.10", "10.120.0.11", 8443, "ALLOW", 50), ("10.9.9.9", "10.120.0.11", 22, "DROP", 7), ("10.120.0.11", "10.120.0.12", 5432, "ALLOW", 20))
    m = admin.get("/api/security/map", params={"ref": ref_of(admin, "web-01")}).json()
    c = m["center"]
    assert (c["name"], c["labels"], c["noPolicy"], c["outAll"]) == ("web-01", ["AppType: Shop", "AppTier: Web", "Environment: Production"], False, True)
    assert [p["name"] for p in c["policies"]] == ["web-app"] and c["policies"][0]["touch"] == 4  # LB to Web, Web to DB, Allow all, within Web
    ins = {(x["box"].get("name"), x["state"]): x for x in m["in"]}
    lb = ins[("lb-01", "allowed")]  # one VM in AppTier: LB: drawn as that VM
    assert (lb["ports"], lb["policy"], lb["rule"], lb["seen"]) == (["TCP 8443"], "web-app", "2 of 5", 50)
    assert ins[("10.9.9.9", "seen-blocked")]["blocked"] == 7 and ins[("10.9.9.9", "seen-blocked")]["box"]["note"] == "Not in IT Factory"
    assert ins[("AppTier: Web", "blocked")]["within"] is True  # VMs of the web tier may not talk to each other
    assert ins[("Anything else", "blocked-default")]["note"] == "Blocked: web-app is enforced"
    outs = {(x["box"].get("name"), x["state"]): x for x in m["out"]}
    assert outs[("db-01", "allowed")]["ports"] == ["TCP 5432"] and outs[("db-01", "allowed")]["seen"] == 20  # web-app's rule into the DB tier, from web-01's side
    assert outs[("Anything else", "open")]["note"] == "Allowed: outbound is Allow all" and ("Anything", "open") not in outs
    assert outs[("crm-01", "blocked")]["policy"] == "isolate-test-prod"  # Production and Test are kept apart
    db = admin.get("/api/security/map", params={"ref": ref_of(admin, "db-01")}).json()
    assert {(x["box"].get("name"), x["seen"]) for x in db["in"] if x["state"] == "allowed"} == {("web-01", 20)}
    lone = admin.get("/api/security/map", params={"ref": ref_of(admin, "lonely-01")}).json()
    assert lone["center"]["noPolicy"] is True  # only unclassified-monitor: in no policy
    app = admin.get("/api/security/map", params={"ref": ref_of(admin, "AppType: Shop")}).json()
    assert app["center"]["kind"] == "Application" and app["center"]["count"] == 3 and len([x for x in app["in"] if x["state"] == "allowed"]) == 3
    net = admin.get("/api/security/map", params={"ref": "net:10.68.0.0/16"}).json()
    assert [(x["box"]["name"], x["ports"]) for x in net["out"]] == [("lb-01", ["TCP 443"])]  # from the office into the load balancers


def test_a_user_sees_the_rules_of_their_own_vms_and_locked_boxes(admin, carol, user, lab):
    read(admin, lab)
    assert carol.get("/api/security/sources").status_code == 403
    found = carol.get("/api/security/find", params={"q": "-01"}).json()["items"]
    assert [x["name"] for x in found if x["kind"] == "VM"] == ["web-01"]
    m = carol.get("/api/security/map", params={"ref": found[0]["ref"]}).json()
    assert m["full"] is False
    outs = [x for x in m["out"] if x["state"] == "allowed"]
    assert [(x["box"]["locked"], x["box"]["kind"], x["ports"]) for x in outs] == [(True, "VM", ["TCP 5432"])]  # db-01 is bob's
    assert all("10.120.0.12" not in str(x) and "db-01" not in str(x) for x in m["out"] + m["in"])
    app = carol.get("/api/security/map", params={"ref": ref_of(admin, "AppType: Shop")}).json()
    assert {x["to"] for x in app["in"] if x["state"] == "allowed"} == {"AppTier: Web", "AppTier: DB"}  # Office users to LB touches none of hers
    db_line = next(x for x in app["in"] if x["to"] == "AppTier: DB")
    assert db_line["box"]["kind"] == "VM" and db_line["box"].get("name") == "web-01"  # her own VM, in full
    lb_line = next(x for x in carol.get("/api/security/map", params={"ref": found[0]["ref"]}).json()["in"] if x["state"] == "allowed")
    assert lb_line["box"]["locked"] is True and "name" not in lb_line["box"]  # lb-01 is nobody's she knows: locked
    other = ref_of(admin, "db-01")
    assert carol.get("/api/security/map", params={"ref": other}).json() == {"missing": True}
    p = carol.get("/api/security/protections").json()
    assert [x["name"] for x in p["policies"]] == ["isolate-test-prod", "web-app"]  # what touches web-01 only
    assert user.get("/api/security/map", params={"ref": other}).json()["center"]["name"] == "db-01"  # bob owns db-01


def test_the_security_right_sees_everything_without_being_admin(admin, carol, lab):
    read(admin, lab)
    st = admin.state()
    rights = {f"{DIR}|Admins": "Admin", f"{DIR}|Users": "User", f"{DIR}|Network": "Security"}
    assert admin.put("/api/rights", json={"map": rights}).status_code == 200, st.get("error")
    src = carol.get("/api/security/sources").json()
    assert [x["name"] for x in src["sources"]] == ["pc01"] and src["sources"][0]["account"] == "svc-prism-ro"
    assert len(carol.get("/api/security/protections").json()["policies"]) == 4
    assert carol.get("/api/security/map", params={"ref": ref_of(admin, "db-01")}).json()["center"]["name"] == "db-01"
    assert carol.post(f"/api/components/{base.el(admin, 'pc01')['id']}/prism/read").status_code == 403  # still not an admin
    r = carol.post(f"/api/security/sources/{src['sources'][0]['id']}/read")
    assert r.status_code == 200 and r.json()["ok"], r.text
    assert any("carol" in x and "Security read now pc01" in x for x in audit())


def test_each_reading_says_what_changed(admin, lab):
    pc = read(admin, lab)
    lab["/api/microseg/v4.0/config/policies"] = base.page([p for p in policies(web_port=8080, crm="ENFORCE") if p["name"] != "isolate-test-prod"])
    assert admin.post(f"/api/components/{pc}/prism/read").json()["ok"]
    ch = admin.get("/api/security/sources").json()["changes"]
    words = {(x["policy"], x["what"], x["level"]) for x in ch}
    assert ("web-app", "rule from AppTier: LB to AppTier: Web: TCP 8443 became TCP 8080", "info") in words
    assert ("app-crm", "Monitor became Enforced", "info") in words
    assert ("isolate-test-prod", "removed", "warn") in words
    act = [x for x in audit() if "Security rules changed" in x]
    assert len(act) == 1 and "web-app: rule from AppTier: LB" in act[0]
    lab["/api/microseg/v4.0/config/policies"] = base.page(policies(web_port=8080, crm="ENFORCE") + [
        {"extId": "p-new", "name": "open-mgmt", "type": "APPLICATION", "state": "ENFORCE", "securedGroups": ["c-prod"], "rules": [rule("APPLICATION", [], sall="ALL", tcp=[(3389, 3389)])]}])
    admin.post(f"/api/components/{pc}/prism/read")
    ch = admin.get("/api/security/sources").json()["changes"]
    assert ("open-mgmt", "created: Enforced, 1 rule", "bad") in {(x["policy"], x["what"], x["level"]) for x in ch}


def test_removing_the_prism_central_takes_its_rules_with_it(admin, lab):
    pc = read(admin, lab)
    assert admin.delete(f"/api/components/{pc}").status_code == 200
    with __import__("itfactory").db.session() as s:
        assert s.query(SecSource).count() == 0 and s.query(SecRule).count() == 0 and s.query(SecWorkload).count() == 0


def test_users_reach_sources_only_with_the_security_right(admin, user, lab):
    read(admin, lab)
    sid = admin.get("/api/security/sources").json()["sources"][0]["id"]
    assert user.get("/api/security/sources").status_code == 403 and user.post(f"/api/security/sources/{sid}/read").status_code == 403
    assert user.get("/api/security/policies/" + "0" * 16).status_code == 404
    st = user.get("/api/security/map").json()
    assert st["start"] is True and st["full"] is False and [x["name"] for x in st["vms"]] == ["db-01"]  # bob's own VM, nothing else


def test_a_2_3c_database_opens_with_its_data_and_security_fills_at_the_next_reading(admin, user, lab):
    from alembic import command
    from sqlalchemy import inspect
    from itfactory import db
    pc = read(admin, lab)
    before, before_user = admin.state(), user.state()
    engine = db.db.engine
    with engine.begin() as c:
        command.downgrade(db._alembic(c), "0023")
    assert db.revision(engine) == "0023" and "sec_policy" not in inspect(engine).get_table_names()
    db.migrate(engine)
    assert db.revision(engine) == db.newest_revision() == "0031"
    assert admin.state()["elements"] == before["elements"] and user.state()["elements"] == before_user["elements"]
    assert admin.get("/api/security/map").json()["read"] is False  # empty until the next reading
    assert admin.post(f"/api/components/{pc}/prism/read").json()["ok"]
    assert len(admin.get("/api/security/protections").json()["policies"]) == 4
    assert not [x for x in admin.get("/api/security/sources").json()["changes"]]  # a first reading again: no change to say
