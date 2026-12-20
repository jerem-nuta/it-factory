"""2.6b, IT operations: an account that only reads is stopped at the check, and what Clean up could not delete is written again.

Jerem, 20 December 2026, 20:22: "the task failed because wrong account for pc admin account (it used the read only account). Two way : blocked if there
is an issue of the account. And also after the update there are no retry option or I don't know where". His change said Written, and nothing was.
"""

import contextlib
import copy
import datetime as dt

import fakepc
import pytest
from conftest import _as, audit, sql
from fakepc import P1, P2, u

from itfactory import db, directory, itops, maywrite
from itfactory.tables import PrismChange

READ, WRITE = "svc-itf-read", "svc-itf-write"


@pytest.fixture
def w(monkeypatch):
    monkeypatch.setattr(itops, "INLINE", True)
    monkeypatch.setattr(maywrite, "UNSURE", dt.timedelta(0))  # the roles change in the middle of a test
    return fakepc.Prisms().install(monkeypatch)


@pytest.fixture
def lab(w, admin):
    """The account that only reads is the one chosen, as on his server. Its role is not known yet: the fixture gives none."""
    ids = fakepc.lab(admin)
    w.readers = {READ}
    choose(admin, ids["read"])
    w.calls.clear()
    return ids


def choose(b, acc, ok=200, **more):
    r = b.put("/api/itops/settings", json={"acc": acc, "approve": {}, **more})
    assert r.status_code == ok, r.text
    return r.json() if ok == 200 else r.json()["error"]


def picks(b, *names):
    rows = b.get("/api/itops/unused").json()["rows"]
    return [{"what": r["what"], "pc": r["pc"], "id": r["id"]} for n, on in names for r in rows if (r["name"], r["on"]) == (n, on)]


def look(b, items):
    r = b.post("/api/itops/look", json={"op": "clean", "items": items})
    assert r.status_code == 200, r.text
    return r.json()


def go(b, items, typed):
    r = b.post("/api/itops/changes", json={"op": "clean", "why": "Not used any more.", "items": items, "typed": typed})
    assert r.status_code == 200, r.text
    return one(b, r.json()["change"])


def one(b, i):
    return b.get(f"/api/itops/changes/{i}").json()


def there(w, pc, part, name):
    return any(x.get("name") == name for x in w.pcs[pc].db[part].values())


DMZ = (("old-dmz", "anna"), ("old-dmz", "vortirgen"))


# ---------- the retry

def test_what_could_not_be_deleted_says_so_and_is_written_again(admin, lab, w):
    """His change of 20:11, from the first press to the retry with the good account."""
    items = picks(admin, *DMZ)
    assert look(admin, items)["errors"] == []  # nothing is known of this account yet
    x = go(admin, items, "old-dmz")
    assert x["left"] == 2 and x["n"] == 2 and x["canAgain"] and x["refused"] and [s["left"] for s in x["steps"]] == [True, True]
    assert "may not do it. It says: User is not allowed to do this operation" in x["steps"][0]["note"] and x["accNames"] == [READ]
    assert there(w, P1, "subnets", "old-dmz") and there(w, P2, "subnets", "old-dmz")
    assert any("Prism Central change failed" in a for a in audit()) and not any("Prism Central change done" in a for a in audit())
    assert sql("select state from task where kind = 'itops'") == [("failed",)]
    # the same account again: stopped before any step, with the reason
    r = admin.post(f"/api/itops/changes/{x['id']}/again")
    assert r.status_code == 409 and f"pc-anna refused {READ} the last time" in r.json()["error"] and "Prism Admin" in r.json()["error"]
    # the good one: written, and the change says with which account
    choose(admin, lab["write"])
    y = one(admin, x["id"])
    assert y["accNames"] == [READ] and y["accNow"] == [WRITE]
    r = admin.post(f"/api/itops/changes/{x['id']}/again")
    assert r.status_code == 200, r.text
    y = one(admin, x["id"])
    assert y["left"] == 0 and [s["state"] for s in y["steps"]] == ["done", "done"] and not y["canAgain"] and not y["refused"] and y["accNames"] == [WRITE]
    assert not there(w, P1, "subnets", "old-dmz") and not there(w, P2, "subnets", "old-dmz") and y["canCreate"]
    assert admin.post(f"/api/itops/changes/{x['id']}/again").status_code == 409
    assert any("Prism Central change written again" in a and "the 2 steps that failed" in a for a in audit())


def test_a_change_made_before_2_6b_is_written_again_too(admin, lab, w):
    """CHG-0001 of his server: its steps have no mark of 2.6b."""
    x = go(admin, picks(admin, *DMZ), "old-dmz")
    with db.session() as s:
        c = s.get(PrismChange, x["id"])
        c.steps = [{k: v for k, v in o.items() if k not in ("with", "refused")} for o in c.steps]
        s.commit()
    y = one(admin, x["id"])
    assert y["left"] == 2 and y["canAgain"] and y["refused"]
    choose(admin, lab["write"])
    assert admin.post(f"/api/itops/changes/{x['id']}/again").status_code == 200 and one(admin, x["id"])["left"] == 0


def test_what_something_uses_since_stays(admin, lab, w):
    choose(admin, lab["write"])
    items = picks(admin, *DMZ)
    for i in items:
        w.fail["DELETE /networking/config/subnets/" + i["id"]] = "The subnet is being used by a task"
    x = go(admin, items, "old-dmz")
    assert x["left"] == 2 and not x["refused"]
    w.fail.clear()
    a = w.pcs[P1]
    vm = copy.deepcopy(a.named("vms", "web-01"))
    vm["nics"][0]["networkInfo"]["subnet"]["extId"] = items[0]["id"]
    a.put("vms", vm | {"extId": u("vm late"), "name": "late"})
    assert admin.post(f"/api/itops/changes/{x['id']}/again").status_code == 200
    y = one(admin, x["id"])
    assert [s["state"] for s in y["steps"]] == ["later", "done"] and "1 VM card" in y["steps"][0]["note"] and y["left"] == 1
    assert there(w, P1, "subnets", "old-dmz") and not there(w, P2, "subnets", "old-dmz")
    r = admin.post(f"/api/itops/changes/{x['id']}/again")  # alone, it says why
    assert r.status_code == 409 and "1 VM card" in r.json()["error"]


def test_his_protection_policy_on_both_prism_centrals(admin, lab, w):
    """His own case: one policy that both sites have. Deleted on one side, it goes from the other by itself."""
    old = {pc.name: pc.cat("AppType: Old") for pc in w.pcs.values()}
    for pc in w.pcs.values():
        pc.put("pps", copy.deepcopy(w.pcs[P1].named("pps", "pp-web")) | {"extId": u("Protection_Policy"), "name": "Protection_Policy", "categoryIds": [old[pc.name]] if old[pc.name] else []})
    for n in ("pc-anna", "pc-vortirgen"):
        assert admin.post(f"/api/components/{lab[n]}/prism/read").json()["ok"]
    items = [{"what": "protect", "pc": lab[n], "id": u("Protection_Policy")} for n in ("pc-anna", "pc-vortirgen")]
    x = go(admin, items, "Protection_Policy")
    assert x["left"] == 2 and x["title"] == "Delete the protection policy Protection_Policy"
    choose(admin, lab["write"])
    w.pcs[P2].db["pps"].pop(u("Protection_Policy"))
    assert admin.post(f"/api/itops/changes/{x['id']}/again").status_code == 200
    y = one(admin, x["id"])
    assert [s["state"] for s in y["steps"]] == ["done", "exists"] and y["left"] == 0 and not there(w, P1, "pps", "Protection_Policy")


def test_what_was_deleted_by_hand_meanwhile_ends_the_change(admin, lab, w):
    x = go(admin, picks(admin, *DMZ), "old-dmz")
    choose(admin, lab["write"])
    for pc in w.pcs.values():
        for i in [k for k, v in pc.db["subnets"].items() if v["name"] == "old-dmz"]:
            pc.db["subnets"].pop(i)
    assert admin.post(f"/api/itops/changes/{x['id']}/again").status_code == 200
    y = one(admin, x["id"])
    assert y["st"] == "done" and y["left"] == 0 and [s["state"] for s in y["steps"]] == ["exists", "exists"] and not y["canAgain"]


def test_an_approval_turned_on_meanwhile_is_asked(admin, lab, w):
    adam = _as("adam")
    items = picks(admin, ("test-old", "blanchefleur"))
    x = go(admin, items, "test-old")
    assert x["left"] == 1 and not x["gate"]
    assert admin.put("/api/itops/settings", json={"acc": lab["write"], "approve": {"Staging": True}}).status_code == 200
    assert admin.post(f"/api/itops/changes/{x['id']}/again").status_code == 200
    y = one(admin, x["id"])
    assert y["waits"] and y["st"] == "wait" and there(w, P2, "subnets", "test-old")
    assert adam.post(f"/api/itops/changes/{x['id']}/approve", json={"typed": "test-old"}).status_code == 200
    assert not there(w, P2, "subnets", "test-old") and one(admin, x["id"])["left"] == 0


def test_a_change_that_stopped_goes_on_only_with_an_account_that_writes(admin, lab, w):
    """Any other operation stops at the step refused: its button is checked first too."""
    r = admin.post("/api/itops/changes", json={"op": "container", "name": "new-ctr", "clusters": [lab["anna"]], "set": {"rf": 2}})
    assert r.status_code == 200, r.text
    x = one(admin, r.json()["change"])
    assert x["st"] == "stopped" and x["refused"] and x["canAgain"] and x["left"] == 0
    assert admin.post(f"/api/itops/changes/{x['id']}/again").status_code == 409
    choose(admin, lab["write"])
    assert admin.post(f"/api/itops/changes/{x['id']}/again").status_code == 200 and one(admin, x["id"])["st"] == "done"
    assert there(w, P1, "ctrs", "new-ctr")


# ---------- the account, before

def test_an_account_whose_role_only_reads_is_stopped_at_the_check(admin, lab, w):
    fakepc.roles(w, {READ: "Prism Viewer", WRITE: "Prism Admin"})
    p = look(admin, picks(admin, *DMZ))
    assert p["errors"][0] == f"{READ} only reads on pc-anna: its role there is Prism Viewer. Choose another account in IT operations, Settings, or give it Prism Admin in pc-anna."
    assert len(p["errors"]) == 2 and p["accBad"] is True
    r = admin.post("/api/itops/changes", json={"op": "clean", "why": "Not used any more.", "items": picks(admin, *DMZ), "typed": "old-dmz"})
    assert r.status_code == 409 and "only reads" in r.json()["error"] and not w.calls
    d = admin.get("/api/itops").json()
    assert d["accReads"] == [{"pc": "pc-anna", "roles": ["Prism Viewer"]}, {"pc": "pc-vortirgen", "roles": ["Prism Viewer"]}]
    choose(admin, lab["write"])
    d = admin.get("/api/itops").json()
    assert d["accReads"] == [] and look(admin, picks(admin, *DMZ))["errors"] == []


def test_the_role_given_in_prism_central_counts_at_once(admin, lab, w):
    fakepc.roles(w, {READ: "Prism Viewer"})
    assert look(admin, picks(admin, *DMZ))["errors"]
    fakepc.roles(w, {READ: "Prism Admin"})
    assert look(admin, picks(admin, *DMZ))["errors"] == []


def test_settings_do_not_keep_an_account_that_only_reads(admin, lab, w):
    fakepc.roles(w, {READ: "Prism Viewer", WRITE: "Super Admin"})
    choose(admin, lab["write"])
    assert "only reads: its role on pc-anna is Prism Viewer" in choose(admin, lab["read"], ok=409)
    assert admin.get("/api/itops").json()["acc"] == lab["write"]
    # an admin who is sure: his word counts, until another account is chosen
    d = choose(admin, lab["read"], sure=True)["itops"]
    assert d["acc"] == lab["read"] and d["sure"] is True and d["accReads"] == [] and look(admin, picks(admin, *DMZ))["errors"] == []
    assert choose(admin, lab["write"])["itops"]["sure"] is False


def test_test_it_says_if_it_may_write(admin, lab, w):
    said = lambda acc: {r["pc"]: (r["may"], r["said"]) for r in admin.post("/api/itops/settings/test", json={"acc": acc}).json()["rows"]}  # noqa: E731
    assert said(lab["read"])["pc-anna"][0] is None and "The first change will tell" in said(lab["read"])["pc-anna"][1]  # no role can be read
    fakepc.roles(w, {READ: "Prism Viewer", WRITE: "Prism Admin"})
    assert said(lab["read"])["pc-anna"] == (False, "Signs in, but it only reads: its role there is Prism Viewer. Give it Prism Admin there, or choose another account.")
    assert said(lab["write"])["pc-vortirgen"] == (True, "Signs in, every part answers, and it may write: its role there is Prism Admin.")
    fakepc.roles(w, {READ: "Subnet Maker"})  # a role made by hand: not judged by its name
    may, text = said(lab["read"])["pc-anna"]
    assert may is None and "Subnet Maker" in text
    fakepc.roles(w, {READ: "Night Viewer"})
    assert said(lab["read"])["pc-anna"][0] is None
    assert not w.calls  # it writes nothing


def test_test_it_forgets_a_refusal(admin, lab, w):
    """The role is given in a way IT Factory cannot read: Test it lets the next change try."""
    items = picks(admin, *DMZ)
    go(admin, items, "old-dmz")
    assert "refused" in look(admin, items)["errors"][0]
    assert admin.post("/api/itops/look", json={"op": "container", "name": "new-ctr", "clusters": [lab["anna"]], "set": {"rf": 2}}).json()["errors"] == []  # only what it was refused for
    w.readers = set()
    admin.post("/api/itops/settings/test", json={"acc": lab["read"]})
    assert look(admin, items)["errors"] == []


def test_a_refusal_to_an_account_with_the_right_role_is_a_warning(admin, lab, w):
    """An approval policy of Prism Central, for example: another operation may pass."""
    fakepc.roles(w, {READ: "Prism Admin"})
    items = picks(admin, *DMZ)
    go(admin, items, "old-dmz")
    p = look(admin, items)
    assert p["errors"] == [] and any(k == "warn" and "look for an approval policy" in t for k, t in p["checks"])


# ---------- a role that comes from a group of the directory

ADMINS_DN, READERS_DN = "CN=Prism-Admins,OU=Groups,DC=lab,DC=test", "CN=Prism-Readers,OU=Groups,DC=lab,DC=test"


@pytest.mark.parametrize(("groups", "can"), [([ADMINS_DN.lower().replace(",", ", ")], True), ([READERS_DN], False), ([], None), (None, None)])
def test_a_role_given_to_a_group(admin, lab, w, monkeypatch, groups, can):
    """The whole DN is compared; no directory, or a directory that does not answer, is not a no."""
    fakepc.roles(w, {READ: ""}, {ADMINS_DN: "Prism Admin", READERS_DN: "Prism Viewer"})

    @contextlib.contextmanager
    def service(conf, **k):
        if groups is None:
            raise directory.DirectoryProblem("It does not answer.")
        yield None

    monkeypatch.setattr(directory, "service", service)
    monkeypatch.setattr(directory, "find_person", lambda conn, conf, login: {"dn": "CN=svc"})
    monkeypatch.setattr(directory, "group_dns", lambda conn, conf, who: groups)
    rows = {r["pc"]: r["may"] for r in admin.post("/api/itops/settings/test", json={"acc": lab["read"]}).json()["rows"]}
    assert rows == {"pc-anna": can, "pc-vortirgen": can}


def test_a_viewer_who_may_be_in_a_group_of_admins_is_not_refused(admin, lab, w, monkeypatch):
    """Its own role only reads, and the directory does not say its groups: IT Factory does not guess."""
    fakepc.roles(w, {READ: "Prism Viewer"}, {ADMINS_DN: "Prism Admin"})
    monkeypatch.setattr(maywrite, "_groups", lambda s, login: None)
    assert look(admin, picks(admin, *DMZ))["errors"] == []
    monkeypatch.setattr(maywrite, "_groups", lambda s, login: set())
    admin.post("/api/itops/settings/test", json={"acc": lab["read"]})
    assert "only reads" in look(admin, picks(admin, *DMZ))["errors"][0]


def test_a_local_account_of_prism_central_has_no_group(admin, lab, w, monkeypatch):
    fakepc.roles(w, {READ: "Prism Viewer"}, {ADMINS_DN: "Prism Admin"}, kind="LOCAL")
    monkeypatch.setattr(maywrite, "_groups", lambda s, login: pytest.fail("not asked"))
    assert "only reads" in look(admin, picks(admin, *DMZ))["errors"][0]


def test_an_answer_of_another_shape_stops_nothing(admin, lab, w):
    fakepc.roles(w, {READ: "Prism Viewer"})
    for pc in w.pcs.values():
        for x in pc.db["acps"].values():
            x["identities"] = "every one"
    assert look(admin, picks(admin, *DMZ))["errors"] == []
    assert choose(admin, lab["read"])["itops"]["acc"] == lab["read"]


def test_the_login_is_found_with_or_without_its_domain():
    assert maywrite._short("LAB\\svc-x") == maywrite._short("svc-X@lab.test") == "svc-x"
    assert maywrite._dn("CN=A, OU=B ,DC = c") == "cn=a,ou=b,dc=c"
    assert maywrite._who({"identities": [{"user": {"uuid": {"eq": "1"}}}, {"$reserved": {"user": {"group": {"anyof": ["2", "3"]}}}}]}) == ({"1"}, {"2", "3"})


def test_disaster_recovery_keeps_a_refusal_too(admin, lab, w):
    """The steps of Disaster recovery write by their own way: a refusal there stops IT operations as well."""
    get = maywrite.watch(lambda m, p, b=None, h=None: (403, {"message": "No"}, {}), lab["pc-anna"], lab["read"])
    get("POST", "/api/nutanix/v3/recovery_plans/list", {})
    with db.session() as s:
        assert not maywrite.known(s, lab["pc-anna"], lab["read"]).get("no")
    get("PUT", "/api/nutanix/v3/recovery_plans/1", {})
    with db.session() as s:
        assert maywrite.known(s, lab["pc-anna"], lab["read"])["no"]["nutanix"]["said"] == "No"
        assert maywrite.known(s, lab["pc-anna"], lab["write"]) == {}
