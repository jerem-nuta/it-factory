"""2.7c: the pages of live monitoring, cut for each person, and its part of Administration."""

import datetime as dt

import fakehycu
import fakepc
import pytest
from conftest import audit
from itfactory import db, live, livepages
from itfactory.core import put_setting
from itfactory.tables import LiveSeries, now
from pyVmomi import vim
from sqlalchemy import delete, select
from test_2_7c_live import MIN, hy, lab, pcs, said, vc  # noqa: F401  the fixtures

u = fakepc.u


def give(admin, level, group="Users"):
    """The level of the menu for a group."""
    key = next(g["key"] for g in admin.state()["menus"]["groups"] if g["name"] == group)
    r = admin.put("/api/menus", json={"lines": {key: {"live": level}}})
    assert r.status_code == 200, r.text


@pytest.fixture
def live_lab(lab, pcs, vc, hy):  # noqa: F811
    """Half an hour of looks: a slow database, a host with no memory left, a disk that went out, a backup that failed."""
    t = now().replace(second=5, microsecond=0) - 21 * MIN
    vc.use(vc.vms[0][0])
    pcs.load["pay-db-01"] = {"controllerAvgIoLatencyMicros": 14000, "controllerNumIops": 3900}
    pcs.said["pc-anna alerts"] = [said(1, t - 2 * MIN, "A disk is not used any more", originatingClusterUUID=u("anna"), clusterName="anna"),
                                  said(2, t - dt.timedelta(days=20), "An old one", "WARNING", originatingClusterUUID=u("anna"), clusterName="anna")]
    pcs.said["pc-anna audits"] = [{"extId": u("a1"), "creationTime": (t - 3 * MIN).isoformat(), "message": "carol updated the VM pay-db-01", "userReference": {"name": "carol"},
                                   "sourceEntity": {"type": "vm", "extId": u("vm pay-db-01")}},
                                  {"extId": u("a2"), "creationTime": (t - 2 * MIN).isoformat(), "message": "alice deleted the VM secret-vm", "userReference": {"name": "alice"}}]
    vc.load(vc.hosts[0], 32, 2600, 512, 21000, 500)
    vc.event(vim.event.HostConnectionLostEvent, "Lost connection to esx-dmz-2", t - MIN, host=vc.hosts[1])
    hy.vm("pay-db-01", u("vm pay-db-01"), "Gold", "RED")
    hy.vm("web-01", u("vm web-01"))
    hy.job("Virtual machine backup: pay-db-01", t - 50 * MIN, "ERROR", errorMessage="Not enough space on the target nas-02")
    hy.job("Virtual machine backup: pay-app-01", t - 5 * MIN, "EXECUTING", progress=40)
    hy.target("nas-02", 100, 0)
    for k in range(5):
        live.read_all(t + 5 * k * MIN)
    return lab


def test_the_menu_is_hidden_until_it_is_given(live_lab, admin, carol):
    r = carol.get("/api/live")
    assert r.status_code == 403 and r.json()["menu"] == "live" and admin.get("/api/live").status_code == 200
    give(admin, "sees")
    assert carol.get("/api/live").status_code == 200 and carol.get("/api/admin/live").status_code == 403
    give(admin, "manages")
    assert carol.get("/api/admin/live").status_code == 200 and carol.get("/api/live/clusters").status_code == 200


def test_what_to_look_at_now(live_lab, admin):
    r = admin.get("/api/live").json()
    got = {x["title"]: (x["sev"], x["cluster"], x["env"], x["by"], x["kind"]) for x in r["alerts"]}
    assert got["A disk is not used any more"] == ("crit", "anna", "Production", "Prism", "said") and got["esx-dmz-1.lab.test uses 98% of its memory"][:2] == ("crit", "vsphere-dmz")
    assert got["pay-db-01: slow disks"][4] == "vm" and got["The backup of pay-db-01 failed"][3] == "HYCU" and got["The target nas-02 is 100% full"][0] == "crit"
    assert [x["title"] for x in r["old"]] == ["An old one"] and r["alerts"][0]["sev"] == "crit"
    assert r["clusters"] == {"n": 5, "bad": ["anna", "vsphere-dmz"]} and r["backups"] == {"failed": 1, "n": 1, "runs": 1, "waits": 0}
    assert [(x["name"], x["by"], x["err"]) for x in r["sources"]] == [("pc-anna", "Prism", ""), ("pc-vortirgen", "Prism", ""), ("vcenter", "vCenter", ""), ("hycu-01", "HYCU", "")]
    assert {x["what"] for x in r["events"]} == {"carol updated the VM pay-db-01", "alice deleted the VM secret-vm", "Lost connection to esx-dmz-2"}


def test_a_person_sees_what_is_on_their_own_vms(live_lab, admin, carol, user):
    give(admin, "sees")
    r = carol.get("/api/live").json()
    assert {x["title"] for x in r["alerts"]} == {"pay-db-01: slow disks", "The backup of pay-db-01 failed"} and r["old"] == [] and r["sources"] == [] and "clusters" not in r
    assert [x["what"] for x in r["events"]] == ["carol updated the VM pay-db-01"] and r["backups"]["failed"] == 1
    assert user.get("/api/live").json()["alerts"] == [] and user.get("/api/live").json()["events"] == []  # bob
    assert carol.get("/api/live/clusters").status_code == 403 and carol.get("/api/live/cluster", params={"id": live_lab["anna"]}).status_code == 403
    v = carol.get("/api/live/vms", params={"view": "all"}).json()
    assert {x["n"] for x in v["rows"]} == {"pay-web-01", "pay-web-02", "pay-app-01", "pay-db-01"} and v["n"]["all"] == 4 and v["rows"][0]["n"] == "pay-db-01" and v["n"]["changed"] == 1
    ref = v["rows"][0]["ref"]
    one = carol.get("/api/live/vm", params={"ref": ref}).json()
    assert one["around"][0]["title"] == "A disk is not used any more" and one["cl"] == ""  # what happened on its cluster explains it
    assert user.get("/api/live/vm", params={"ref": ref}).status_code == 404 and user.post("/api/live/vm/now", json={"ref": ref}).status_code == 404
    b = carol.get("/api/live/backups").json()
    assert [x["n"] for x in b["vms"]] == ["pay-db-01"] and b["targets"] == [] and [x["n"] for x in b["failed"]] == ["pay-db-01"] and [x["vm"] for x in b["runs"]] == ["pay-app-01"]
    h = carol.get("/api/live/history").json()
    assert {x["what"] for x in h["rows"]} == {"pay-db-01: slow disks", "The backup of pay-db-01 failed", "carol updated the VM pay-db-01"}


def test_the_clusters_and_one_of_them(live_lab, admin):
    rows = {x["name"]: x for x in admin.get("/api/live/clusters").json()["rows"]}
    assert (rows["anna"]["level"], rows["anna"]["cpu"], rows["anna"]["by"]) == ("bad", 390, ["Prism"]) and (rows["vortirgen"]["level"], rows["vortirgen"]["n"]) == ("ok", 0)
    assert rows["angharad"]["by"] == ["vCenter", "Prism"] and rows["angharad"]["lat"] == 900 and rows["vsphere-dmz"]["by"] == ["vCenter"]
    x = admin.get("/api/live/cluster", params={"id": live_lab["vsphere-dmz"], "hours": 1}).json()
    assert [h["n"] for h in x["hosts"]][:2] == ["esx-dmz-1.lab.test", "esx-dmz-2.lab.test"] and x["hosts"][0]["mem"] == 977 and x["series"]["f"][0] == "cpu" and len(x["series"]["p"]) == 5
    assert {s["name"] for s in x["stores"]} == {"san-prod-01", "esx-dmz-1-local", "esx-dmz-2-local", "esx-dmz-3-local"} and any("98%" in a["title"] for a in x["alerts"])
    y = admin.get("/api/live/cluster", params={"id": live_lab["angharad"]}).json()
    assert y["beside"]["p"][-1][3] == 900 and y["side"]["lat"] == 900 and [r["by"] for r in y["reads"]] == ["vCenter", "Prism"]


def test_the_vms_by_what_they_use(live_lab, admin):
    get = lambda **q: admin.get("/api/live/vms", params=q).json()  # noqa: E731
    r = get()
    assert [x["n"] for x in r["rows"]] == ["pay-db-01"] and r["rows"][0]["alert"]["what"] == "Slow disks" and r["rows"][0]["v"][2] == 14000 and r["rows"][0]["last"]["who"] == "carol"
    assert r["n"]["look"] == 1 and r["n"]["all"] == 19 and r["n"]["prod"] == 18
    assert get(view="all", sort="lat")["rows"][0]["n"] == "pay-db-01" and get(view="all", sort="name", up=True)["rows"][0]["n"] == "crm-app-01"
    assert [x["n"] for x in get(view="all", q="10.68.41.81")["rows"]] == ["stage-01"] and {x["cluster"] for x in get(view="all", q="blanchefleur")["rows"]} == {"blanchefleur"}


def test_one_vm_and_why_it_is_slow(live_lab, admin, pcs):  # noqa: F811
    ref = f"v:{live_lab['anna']}:{u('vm pay-db-01')}"
    x = admin.get("/api/live/vm", params={"ref": ref}).json()
    assert (x["slow"], x["by"], x["cpus"], x["backup"]["policy"]) == ("Slow disks", "Prism", 2, "Gold")
    why = {r["k"]: (r["now"], r["limit"], r["yes"]) for r in x["reasons"]}
    assert why["lat"] == ("14 ms", "10 ms for 5 minutes", True) and why["ready"] == ("0.6%", "5%", False) and why["back"][0] == "0 GB"
    assert len(x["series"]["p"]) == 5 and x["events"][0]["what"] == "carol updated the VM pay-db-01"
    livepages._asked.clear()
    pcs.load[f"pay-db-01 {u('disk pay-db-01')[:4]}"] = {"controllerAvgIoLatencyMicros": 15000, "controllerNumIops": 1840}
    n = admin.post("/api/live/vm/now", json={"ref": ref}).json()
    assert n["v"][2] == 14000 and n["disks"] == [{"n": "scsi.0", "size": 155 << 30, "lat": 15000, "iops": 1840}] and n["err"] == ""
    pcs.down.add(fakepc.P1)
    assert admin.post("/api/live/vm/now", json={"ref": ref}).json() == n  # asked once in 15 seconds, however many look
    livepages._asked.clear()
    assert "cannot be reached" in admin.post("/api/live/vm/now", json={"ref": ref}).json()["err"]


def test_one_vm_of_vcenter_now(live_lab, admin, vc):  # noqa: F811
    livepages._asked.clear()
    ref = f"v:{live_lab['vsphere-dmz']}:vm-31"
    vc.perf["dmz-proxy-01"] = {"datastore.maxTotalLatency.latest": [6], "virtualDisk.totalReadLatency.average": {"scsi0:0": [2], "scsi0:1": [20]}, "virtualDisk.totalWriteLatency.average": {"scsi0:0": [4], "scsi0:1": [10]},
                               "virtualDisk.numberReadAveraged.average": {"scsi0:0": [10], "scsi0:1": [30]}, "virtualDisk.numberWriteAveraged.average": {"scsi0:0": [10], "scsi0:1": [10]}}
    n = admin.post("/api/live/vm/now", json={"ref": ref}).json()
    assert n["v"][2] == 6000 and [(d["n"], d["lat"], d["iops"]) for d in n["disks"]] == [("scsi0:0", 3000, 20), ("scsi0:1", 17500, 40)]


def test_somebody_is_on_it(live_lab, admin, carol, user):
    give(admin, "sees")
    a = next(x for x in carol.get("/api/live").json()["alerts"] if x["kind"] == "vm")
    assert carol.post(f"/api/live/alerts/{a['id']}/seen", json={}).json()["seen"]["by"]
    assert user.post(f"/api/live/alerts/{a['id']}/seen", json={}).status_code == 404
    assert next(x for x in admin.get("/api/live").json()["alerts"] if x["id"] == a["id"])["seen"]["by"] and any("Alert taken" in x for x in map(str, audit()))
    assert admin.post(f"/api/live/alerts/{a['id']}/seen", json={"on": False}).json()["seen"] is None


def test_several_slow_vms_are_one_line(live_lab, admin, pcs):  # noqa: F811
    for n in ("crm-db-01", "web-01"):
        pcs.load[n] = {"controllerAvgIoLatencyMicros": 14000, "controllerNumIops": 3900}
    for k in range(1, 4):
        live.read_all(now() + 5 * k * MIN)
    x = next(x for x in admin.get("/api/live").json()["alerts"] if x["id"] == "vms")
    assert (x["title"], x["env"], x["many"]) == ("3 VMs are slow or short of something", "3 in Production", 3) and "crm-db-01 (slow disks)" in x["more"]
    ref = f"v:{live_lab['anna']}:{u('vm web-01')}"
    assert admin.get("/api/live/vm", params={"ref": ref}).json()["same"] == 2


def test_the_past_and_its_words(live_lab, admin):
    h = admin.get("/api/live/history", params={"days": 90}).json()
    assert h["total"] == len(h["rows"]) and any(x["what"] == "An old one" for x in h["rows"])
    assert {x["what"] for x in admin.get("/api/live/history", params={"what": "events", "q": "carol"}).json()["rows"]} == {"carol updated the VM pay-db-01"}


def test_when_a_datastore_is_full(live_lab, admin, vc):  # noqa: F811
    t = now().replace(minute=0, second=0, microsecond=0)
    with db.session() as s:
        obj = f"s:{live_lab['vcenter']}:datastore-1"
        days = {}
        for h in range(24 * 6):
            at = t - dt.timedelta(hours=24 * 6 - h)
            days.setdefault(at.replace(hour=0), []).extend([at.hour, round(810 + h / 4), 1, round(810 + h / 4), 1])
        s.execute(delete(LiveSeries).where(LiveSeries.obj == obj, LiveSeries.res == "h"))  # those of the lab, when its looks went past an hour
        s.add_all(LiveSeries(obj=obj, res="h", start=d, v=v) for d, v in days.items())
        s.commit()
    x = admin.get("/api/live/cluster", params={"id": live_lab["vsphere-dmz"]}).json()
    assert next(r for r in x["stores"] if r["name"] == "san-prod-01")["full"] == 26  # 6 thousandths a day, 154 left
    assert next(r for r in x["stores"] if r["name"] == "esx-dmz-1-local")["full"] is None


def test_administration_sets_what_is_worth_an_alert(live_lab, admin):
    x = admin.get("/api/admin/live").json()
    assert x["on"] and x["room"] > 0 and [r["by"] for r in x["rows"]] == ["Prism", "Prism", "vCenter", "HYCU"] and x["rows"][0]["calls"] > 5 and x["rows"][3]["hycu"]["url"] == fakehycu.URL
    r = admin.put("/api/admin/live", json={"rules": {"hostCpu": [70, 90, 5]}, "off": [live_lab["pc-vortirgen"], "nothing"], "days": {"m": 3, "h": 30}, "backup": {"Lab": 100, "Staging": 0}}).json()
    assert r["rules"]["hostCpu"] == [70, 90, 5] and r["rules"]["hostMem"] == [80, 95, 10] and r["days"] == {"m": 3, "h": 30} and r["backup"] == {"Lab": 100} and [e["on"] for e in r["rows"]] == [True, False, True, True]
    for bad in ({"rules": {"hostCpu": [90, 80, 5]}}, {"rules": {"hostCpu": [90, 180, 5]}}, {"rules": {"no": [1, 2, 3]}}, {"rules": {"hostCpu": [90]}}, {"rules": {"end": [7, 30, 0]}}, {"days": {"m": 90, "h": 90}}, {"backup": {"Lab": -1}}):
        assert admin.put("/api/admin/live", json=bad).status_code == 400, bad
    assert admin.put(f"/api/admin/live/own/{live_lab['anna']}", json={"rules": {"store": [50, 60, 0]}}).status_code == 200
    x = admin.get("/api/live/cluster", params={"id": live_lab["anna"]}).json()
    assert x["rules"]["store"] == [50, 60, 0] and x["own"] == {"store": [50, 60, 0]} and admin.get("/api/admin/live").json()["own"] == ["anna"]
    admin.post("/api/admin/live/read")
    assert any(a["title"] == "The disks of anna are 51% full" for a in admin.get("/api/live").json()["alerts"])
    admin.put("/api/admin/live", json={"on": False})
    assert admin.post("/api/admin/live/read").status_code == 400 and not admin.get("/api/live").json()["on"]


def test_hycu_is_asked_before_it_is_kept(live_lab, admin, hy):  # noqa: F811
    key = admin.post("/api/accounts", json={"name": "itf-hycu-2", "desc": "Another", "passwords": {"": "wrong-key"}}).json()["id"]
    good = next(r for r in admin.get("/api/admin/live").json()["rows"] if r["by"] == "HYCU")["hycu"]
    body = {"name": "hycu-02", "url": fakehycu.URL + "/", "acc": key, "way": "key", "ends": "2099-01-31"}
    r = admin.post("/api/admin/live/hycu", json=body)
    assert r.status_code == 400 and "refused the API key" in r.text and "hycu-02" not in str(admin.get("/api/admin/live").json())
    assert admin.post("/api/admin/live/hycu", json=body | {"url": "http://x"}).status_code == 400 and admin.post("/api/admin/live/hycu", json=body | {"ends": "soon"}).status_code == 400
    r = admin.post("/api/admin/live/hycu", json=body | {"acc": good["acc"]}).json()
    assert r["lines"][0] == "HYCU 5.1.1" and "2 VMs" in r["lines"] and [x["name"] for x in r["rows"] if x["by"] == "HYCU"] == ["hycu-01", "hycu-02"]
    i = next(x["id"] for x in r["rows"] if x["name"] == "hycu-02")
    assert [x["name"] for x in admin.delete(f"/api/admin/live/hycu/{i}").json()["rows"] if x["by"] == "HYCU"] == ["hycu-01"]


def test_nothing_is_there_before_it_starts(lab, admin):  # noqa: F811
    with db.session() as s:
        put_setting(s, live.KEY, {})
        s.commit()
    r = admin.get("/api/live").json()
    assert (r["on"], r["started"], r["alerts"]) == (False, False, [])
    for p in ("clusters", "vms", "backups", "history"):
        assert admin.get(f"/api/live/{p}").status_code == 200, p
    assert admin.get("/api/live/cluster", params={"id": lab["anna"]}).status_code == 200
    with db.session() as s:
        assert s.scalar(select(LiveSeries).limit(1)) is None
