"""2.5d: every object of every list of Prism Central (Jerem, 18 December 21:34: "I think the api doens't return all the objects (vm filter , subnets , storage ..)").

The stand-in Prism Centrals of fakepc.py, with hundreds of objects, pages that are refused and objects that move from a page to the next.
A list is read to the number Prism Central gives; half a list never takes the place of the whole one, and the page of the Prism says it."""

import fakepc
import httpx
import pytest
from fakepc import GIB, P1, TIB, Prisms, u
from itfactory import db, pace, prism, vcenter
from itfactory.core import get_setting
from itfactory.tables import Element, IpAddress, Subnet

VMS, NETS = "vmm/v4.0/ahv/config/vms", "networking/v4.0/config/subnets"


@pytest.fixture
def w(monkeypatch):
    return Prisms().install(monkeypatch)


def more_vms(w, n):
    """n more VMs on anna, each with an address in crm."""
    for i in range(n):
        w.pcs[P1].put("vms", {"extId": u(f"vm many {i}"), "name": f"many-{i:04}", "cluster": {"extId": u("anna")}, "powerState": "ON", "numSockets": 1, "memorySizeBytes": GIB, "categories": [], "_o": "", "_p": "",
                              "nics": [{"networkInfo": {"subnet": {"extId": u("net anna 143")}, "ipv4Config": {"ipAddress": {"value": f"10.68.43.{100 + i % 150}"}}}}],
                              "disks": [{"diskAddress": {"busType": "SCSI", "index": 0}, "backingInfo": {"diskSizeBytes": GIB, "storageContainer": {"extId": u("ctr anna prod-ctr")}}}]})


def more_boxes(w, n):
    """n more storage containers on anna, each with one VM disk less than nothing: empty."""
    for i in range(n):
        ext = u(f"ctr many {i}")
        w.pcs[P1].put("ctrs", {"extId": ext, "containerExtId": ext, "name": f"box-{i:03}", "clusterExtId": u("anna"), "replicationFactor": 2, "isInternal": False, "maxCapacityBytes": TIB})


def again(admin, ids, pc="pc-anna"):
    """Read now. Gives the component of the Prism Central."""
    r = admin.post(f"/api/components/{ids[pc]}/prism/read")
    assert r.status_code == 200, r.text
    return next(x for x in admin.state()["elements"] if x["id"] == ids[pc])


def lists(pc):
    """What each list gave, by its key."""
    return {x["k"]: x for x in pc["meta"]["prism"]["lists"]}


def vms(ids, cl="anna"):
    with db.session() as s:
        return get_setting(s, prism.vms_key(ids[cl]), {})


def test_every_list_is_read_to_the_number_prism_central_gives(admin, w):
    more_vms(w, 5300)  # 5,000 was the most of 2.5c
    more_boxes(w, 120)  # 40 had their size, 60 were kept
    for i in range(1150):  # 1,000 was the most
        w.pcs[P1].put("subnets", {"extId": u(f"net many {i}"), "name": f"net-{i:04}", "subnetType": "VLAN", "networkId": i % 4000 + 1, "clusterReference": u("anna")})
    for i in range(330):  # 100 had their size, 300 were kept
        w.pcs[P1].put("vgs", {"extId": u(f"vg many {i}"), "name": f"pvc-{i:04}", "clusterReference": u("anna"), "targetName": f"t{i}", "_disks": [1 + i % 3, 2]})
    ids = fakepc.lab(admin)
    pc = next(x for x in admin.state()["elements"] if x["id"] == ids["pc-anna"])
    got = lists(pc)
    assert [(got[k]["n"], got[k]["of"]) for k in ("vms", "subnets", "containers", "vgs")] == [(5311, 5311), (1156, 1156), (123, 123), (330, 330)]
    assert len(vms(ids)["vms"]) == 5311 and "part" not in vms(ids)
    anna = next(x for x in admin.state()["elements"] if x["id"] == ids["anna"])
    boxes = anna["meta"]["sto"]["containers"]
    assert len(boxes) == 122 and all(x["used"] is not None for x in boxes if not x["internal"])
    rows = admin.get(f"/api/clusters/{ids['anna']}/vgs").json()["rows"]
    assert len(rows) == 330 and all(x["size"] >= 3 * GIB and x["disks"] == 2 for x in rows)
    with db.session() as s:
        assert len(get_setting(s, prism.nets_key(ids["pc-anna"]), {})["nets"]) == 1156


def test_a_page_refused_because_prism_is_busy_is_asked_again(admin, w):
    more_vms(w, 250)
    ids = fakepc.lab(admin)
    w.pauses.clear()
    w.busy = {f"{VMS}?$page=1": 2, f"{NETS}?": 1}  # 429, with Retry-After: 1
    pc = again(admin, ids)
    assert lists(pc)["vms"]["n"] == lists(pc)["vms"]["of"] == 261 and not lists(pc)["vms"].get("cut")
    assert len(w.pauses) >= 3 and max(w.pauses) <= 1  # the Retry-After is followed, and nothing more


def test_a_list_cut_before_its_end_leaves_the_one_of_the_reading_before(admin, w):
    more_vms(w, 250)
    ids = fakepc.lab(admin)
    with db.session() as s:
        s.add(Subnet(id="f" * 16, name="crm", cidr="10.68.43.0/24", lo=0x0A442B00, hi=0x0A442BFF, vlan="143"))
        s.commit()
    again(admin, ids)
    with db.session() as s:
        had = s.query(IpAddress).filter(IpAddress.fn == "VM, from pc-anna").count()
    assert had > 100
    w.refuse = [f"{VMS}?$page=2", "config/storage-containers?$page=0"]
    more_vms(w, 280)  # 30 new ones, that this reading does not see whole
    pc = again(admin, ids)
    x = lists(pc)["vms"]
    assert (x["n"], x["of"], x["cut"], x["old"]) == (200, 291, "Prism Central answered 403", True) and x["at"] < pc["meta"]["prism"]["at"] + "z"
    assert lists(pc)["containers"]["no"] == "Prism Central answered 403" and lists(pc)["containers"]["n"] == 0
    kept = vms(ids)["vms"]
    assert len(kept) == 261  # those of the reading before, whole
    assert all(v["d"][0][2] == "prod-ctr" for v in kept)  # and the container of each disk has its name
    with db.session() as s:
        assert s.query(IpAddress).filter(IpAddress.fn == "VM, from pc-anna").count() == had  # no address is given back
    w.refuse = []
    pc = again(admin, ids)
    assert lists(pc)["vms"]["n"] == 291 and "old" not in lists(pc)["vms"] and len(vms(ids)["vms"]) == 291


def test_the_first_time_what_was_read_is_kept_and_said_to_be_a_part(admin, w):
    more_vms(w, 250)
    w.refuse = [f"{VMS}?$page=1"]
    ids = fakepc.lab(admin)
    pc = next(x for x in admin.state()["elements"] if x["id"] == ids["pc-anna"])
    x = lists(pc)["vms"]
    assert (x["n"], x["of"], x["at"]) == (100, 261, "") and "old" not in x
    assert len(vms(ids)["vms"]) == 100 and vms(ids)["part"] is True
    got = admin.get("/api/itops/unused").json()  # "No VM has a card on it" means nothing there
    assert not [r for r in got["rows"] if r["cl"] == ids["anna"]] and [r for r in got["rows"] if r["cl"] == ids["blanchefleur"]]


def test_objects_that_move_from_a_page_to_the_next_are_found(admin, w, monkeypatch):
    more_vms(w, 250)
    real, turns = w.fetch, []

    def fetch(c, base, path, auth, body=None):
        st, ans = real(c, base, path, auth, body)
        if base == P1 and f"{VMS}?$page=1" in path:
            turns.append(1)
            if len(turns) == 1:  # the first time, the page begins with two VMs of the page before: two others are not seen
                first = real(c, base, path.replace("$page=1", "$page=0"), auth)[1]["data"][-2:]
                ans["data"] = first + ans["data"][2:]
        return st, ans
    monkeypatch.setattr(prism, "fetch", fetch)
    ids = fakepc.lab(admin)
    assert len(turns) == 2 and len({v["id"] for v in vms(ids)["vms"]}) == 261


def test_the_vms_on_ahv_refused_do_not_empty_the_clusters(admin, w):
    ids = fakepc.lab(admin)
    n = len(vms(ids)["vms"])
    w.refuse = [VMS]  # those on ESXi are still given: none
    pc = again(admin, ids)
    assert n == 11 and len(vms(ids)["vms"]) == 11 and lists(pc)["vms"]["no"] == "Prism Central answered 403" and lists(pc)["vmsx"]["of"] == 0
    anna = next(x for x in admin.state()["elements"] if x["id"] == ids["anna"])
    assert anna["meta"]["cap"]["vms"] == 11


def test_the_names_stay_when_a_list_is_refused(admin, w):
    ids = fakepc.lab(admin)
    before = {v["n"]: (v["cats"], v["nics"][0]["name"], v["d"][0][2]) for v in vms(ids)["vms"]}
    w.refuse = ["config/categories", "config/subnets", "config/storage-containers"]
    again(admin, ids)
    assert {v["n"]: (v["cats"], v["nics"][0]["name"], v["d"][0][2]) for v in vms(ids)["vms"]} == before and before["web-01"][1:] == ("prod-web", "prod-ctr")


def test_the_newer_versions_found_by_lcm_stay_when_lcm_is_refused(admin, w):
    w.pcs[P1].put("lcm", {"extId": u("lcm aos"), "entityModel": "AOS", "entityVersion": "7.3", "entityType": "SOFTWARE", "clusterExtId": u("anna"), "availableVersions": [{"version": "7.5"}]})
    ids = fakepc.lab(admin)
    el = lambda: next(x for x in admin.state()["elements"] if x["id"] == ids["anna"])["meta"]["upd"]  # noqa: E731
    assert el() == {"AOS": "7.5"}
    w.refuse = ["lifecycle/"]
    again(admin, ids)
    assert el() == {"AOS": "7.5"}
    w.refuse = []
    w.pcs[P1].db["lcm"].clear()
    again(admin, ids)
    assert el() == {}


def test_the_last_copy_of_each_protected_vm_is_looked_for_past_the_newest(admin, w):
    a = w.pcs[P1]
    for i in range(1500):  # jenkins is copied every hour; web-01 once, before
        a.put("rps", {"extId": u(f"rp {i}"), "creationTime": f"2026-12-17T{i % 24:02}:{i % 60:02}:00Z", "recoveryPointType": "CRASH_CONSISTENT", "locationReferences": [], "vmRecoveryPoints": [{"vmExtId": u("vm many 1")}]})
    old = a.db["rps"].pop(u("recovery point"))
    a.put("rps", old)  # at the end of the list
    ids = fakepc.lab(admin)
    with db.session() as s:
        rps = get_setting(s, prism.pc_key("rp", ids["pc-anna"]), {})["rps"]
    assert rps[u("vm web-01")]["at"] == "2026-12-18T09:00:00Z"
    pc = next(x for x in admin.state()["elements"] if x["id"] == ids["pc-anna"])
    assert lists(pc)["rps"]["n"] == 1501


# ---------- the calls

def test_calls_wait_then_go_on_and_a_source_that_never_answers_is_said_at_once(monkeypatch):
    waits = []
    monkeypatch.setattr(pace, "sleep", waits.append)
    said = [(503, {"_after": 7}), (429, {}), (200, {"x": 1})]
    get = pace.Calls(lambda path, body: said.pop(0))
    assert get("/a") == (200, {"x": 1}) and get.n == 3 and get.again == 2 and 6 < waits[0] <= 7

    def gone(path, body):
        raise httpx.ReadTimeout("nothing")
    get = pace.Calls(gone)
    with pytest.raises(httpx.ReadTimeout):
        get("/a")
    assert get.n == 1  # never answered: not asked again for a minute


def test_a_call_that_never_answers_is_left_out_when_the_others_do(monkeypatch):
    monkeypatch.setattr(pace, "sleep", lambda s: None)

    def ask(path, body):
        if path == "/slow":
            raise httpx.ReadTimeout("nothing")
        return 500 if path == "/broken" else 200, {}
    get = pace.Calls(ask)
    assert get("/a") == (200, {}) and get("/slow") == (0, {}) and get.n == 4
    assert get("/broken")[0] == 500 and get.n == 7  # three times
    assert get.many(lambda i: get(f"/{i}")[0], range(9)) == [200] * 9


def test_a_stop_asked_stops_the_calls_made_together():
    def hook(path):
        if path.endswith("5"):
            raise prism.Refused("Stopped after this step, as asked.")
    get = pace.Calls(lambda path, body: (200, {}), hook)
    with pytest.raises(prism.Refused):
        get.many(lambda i: get(f"/{i}"), range(40))


def test_the_retry_after_of_prism_central_is_read(monkeypatch):
    sent = [httpx.Response(429, headers={"Retry-After": "3"}, json={"data": {}}), httpx.Response(200, json={"data": []}), httpx.Response(503, text="busy")]
    with httpx.Client(transport=httpx.MockTransport(lambda r: sent.pop(0))) as c:
        assert prism.fetch(c, "https://pc", "/a", None) == (429, {"data": {}, "_after": 3})
        assert prism.fetch(c, "https://pc", "/a", None) == (200, {"data": []}) and prism.fetch(c, "https://pc", "/a", None) == (503, {"_after": 0})


def test_clusters_that_are_not_in_components_are_said(admin, w):
    ids = fakepc.lab(admin)
    with db.session() as s:
        s.delete(s.get(Element, ids["anna"]))
        s.commit()
    pc = again(admin, ids)
    assert lists(pc)["vms"]["away"] == 11


# ---------- a vCenter

class Vc:
    """The REST API of a vCenter with many VMs: it refuses a list that is too long, as the real one does (4,000 VMs, 2,500 hosts, 1,000 networks)."""

    def __init__(self, n, most=4000):
        self.n, self.most, self.asked = n, most, []

    def __call__(self, path, body=None):
        self.asked.append(path)
        p, _, q = path.partition("?")
        if p == "/api/vcenter/datacenter":
            return 200, [{"datacenter": "dc-1", "name": "Paris"}, {"datacenter": "dc-2", "name": "Lyon"}]
        if p == "/api/vcenter/cluster":
            return 200, [{"cluster": "c-1", "name": "vs"}] if q.endswith("dc-1") else []
        if p == "/api/vcenter/host":
            rows = [{"host": f"h-{i}", "name": f"esx-{i}", "connection_state": "CONNECTED", "power_state": "POWERED_ON"} for i in range(4)]
            return (400, {}) if not q and self.most < 10 else (200, rows if q != "datacenters=dc-2" else [])
        if p == "/api/vcenter/network":
            return (400, {}) if not q and self.most < 10 else (200, [{"network": "n-1", "name": "pg", "type": "STANDARD_PORTGROUP"}] if q != "datacenters=dc-2" else [])
        if p == "/api/vcenter/vm":
            rows = [{"vm": f"vm-{i}", "name": f"v{i:05}", "power_state": "POWERED_OFF", "cpu_count": 1, "memory_size_MiB": 1024} for i in range(self.n) if not q or f"hosts=h-{i % 4}" == q]
            return (400, {"error_type": "UNABLE_TO_ALLOCATE_RESOURCE"}) if len(rows) > self.most else (200, rows)
        if p.startswith("/api/vcenter/vm/"):
            return 200, {"guest_OS": "RHEL_9_64", "nics": {"1": {"mac_address": "00:50", "backing": {"network": "n-1"}}}, "disks": {"1": {"label": "Hard disk 1", "capacity": 5, "backing": {"vmdk_file": "[ds1] a.vmdk"}}}}
        return 404, {}


def test_every_vm_of_a_vcenter_has_its_cards_and_its_disks():
    got = vcenter._rest(pace.Calls(Vc(900)))  # 400 was the most that had them
    assert len(got["vms"]) == 900 and all(v["disks"] and v["nics"][0]["net"] == "pg" and v["host"] and v["cluster"] == "c-1" for v in got["vms"])


def test_a_vcenter_that_refuses_a_list_too_long_is_read_host_by_host():
    vc = Vc(30, most=9)
    got = vcenter._rest(pace.Calls(vc))
    assert len(got["vms"]) == 30 and len(got["hosts"]) == 4 and list(got["nets"]) == ["n-1"] and "/api/vcenter/network?datacenters=dc-2" in vc.asked
    with pytest.raises(vcenter.Refused):
        vcenter._rest(pace.Calls(Vc(60, most=9)))  # not even host by host
