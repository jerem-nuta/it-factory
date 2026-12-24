"""2.7c: live monitoring (Jerem, 23 December 2026, 22:15 and 22:46), on the stand-ins of Prism Central, vCenter and HYCU."""

import datetime as dt

import fakehycu
import fakepc
import fakevc
import pytest
from itfactory import db, live, livevc
from itfactory.core import get_setting, put_setting
from itfactory.tables import Element, LiveAlert, LiveEvent, LiveSeries
from pyVmomi import vim
from sqlalchemy import select

T = dt.datetime.now(dt.UTC).replace(minute=20, second=5, microsecond=0)
MIN = dt.timedelta(minutes=1)
u = fakepc.u


@pytest.fixture
def pcs(monkeypatch):
    return fakepc.Prisms().install(monkeypatch)


@pytest.fixture
def vc(monkeypatch):
    livevc._open.clear()
    return fakevc.lab_vcenter().install(monkeypatch)


@pytest.fixture
def hy(monkeypatch):
    return fakehycu.Hycu().install(monkeypatch)


@pytest.fixture
def lab(pcs, vc, hy, admin):
    """Two Prism Centrals, a vCenter and a HYCU in Components; live monitoring is on."""
    ids = fakepc.lab(admin)
    ids |= fakevc.components(admin, ids["read"])
    key = admin.post("/api/accounts", json={"name": "itf-hycu", "desc": "Key of HYCU", "passwords": {"": fakehycu.API_KEY}}).json()["id"]
    with db.session() as s:
        h = Element(name="hycu-01", kind="Backup server", meta={"hycu": {"url": fakehycu.URL, "acc": key, "env": "", "way": "key", "ends": "2099-06-30"}})
        s.add(h)
        put_setting(s, live.KEY, {"on": True})
        s.commit()
        ids["hycu-01"] = h.id
    return ids


def look(t=T, n=1):
    """n looks, a minute apart."""
    for i in range(n):
        live.read_all(t + i * MIN)


def alerts(**where) -> dict[str, tuple]:
    """The open alerts: {title: (severity, environment, name)}."""
    with db.session() as s:
        return {a.title: (a.sev, a.env, a.name) for a in s.scalars(select(LiveAlert).where(LiveAlert.ended.is_(None))) if all(getattr(a, k) == v for k, v in where.items())}


def state(ids, name) -> dict:
    with db.session() as s:
        return get_setting(s, live.state_key(ids[name]))


def said(i, at, title, sev="CRITICAL", **more):
    return {"extId": u(f"alert {i}"), "title": title, "message": more.pop("message", title), "severity": sev, "creationTime": at.isoformat(), "lastUpdatedTime": at.isoformat(), "isResolved": False,
            "isAcknowledged": False, **more}


def test_it_is_off_until_an_admin_starts_it(lab, pcs):
    with db.session() as s:
        put_setting(s, live.KEY, {"on": False})
        s.commit()
    pcs.reads.clear()
    assert live.read_all(T) == 0
    with db.session() as s:
        assert s.scalar(select(LiveSeries).limit(1)) is None and [live.way_of(e) for e in live.sources(s)] == ["prism", "prism", "vc", "hycu"]


def test_each_source_is_read_and_its_numbers_are_kept(lab, pcs):
    look()
    for n in ("pc-anna", "pc-vortirgen", "vcenter", "hycu-01"):
        assert state(lab, n)["at"] and not state(lab, n).get("err") and state(lab, n)["no"] == {}, (n, state(lab, n))
    with db.session() as s:
        pts = live.points(s, f"c:{lab['anna']}", T - 15 * MIN)
        assert len(pts) >= 9 and pts[-1][1] == [390, 580, 900, 5200, 88000, 512]  # a point each minute since the first look, from one call
        web = live.points(s, f"v:{lab['anna']}:{u('vm pay-web-01')}", T - 15 * MIN)
        assert [v for _t, v in web] == [[220, 610, 1800, 140, 3100, 200, 6, 0, 0]]  # 6,144,000 bytes in 30 seconds are 200 KB a second
        host = live.points(s, f"h:{lab['anna']}:{u('anna-1')}", T - 15 * MIN)
        assert host[-1][1] == [390, 580, 900, 5200, 88000]


def test_on_esxi_the_cpu_the_memory_and_the_vms_come_from_vcenter(lab, vc):
    look()
    now = state(lab, "vcenter")["cl"]
    assert now[lab["angharad"]]["now"]["cpu"] == round(1000 * (41000 + 47000) / (2 * 48 * 2900)) and [h["n"] for h in now[lab["vsphere-dmz"]]["hosts"]][0] == "esx-dmz-1.lab.test"
    pc = state(lab, "pc-anna")
    assert lab["angharad"] not in pc["cl"] and pc["side"][lab["angharad"]]["lat"] == 900  # Prism says how its disks answer, beside
    with db.session() as s:
        assert live.points(s, f"p:{lab['angharad']}", T - 15 * MIN) and len(live.points(s, f"c:{lab['angharad']}", T - 15 * MIN)) == 1


def test_an_alert_of_prism_begins_and_ends_by_itself(lab, pcs):
    lines = pcs.said.setdefault("pc-anna alerts", [])
    lines += [said(1, T - 23 * MIN, "Disk {disk} is not used any more", message="Disk {disk} of {node} is marked offline", originatingClusterUUID=u("anna"), clusterName="anna",
                   parameters=[{"paramName": "disk", "paramValue": {"stringValue": "S123"}}, {"paramName": "node", "paramValue": {"stringValue": "anna-3"}}]),
              said(2, T - 5 * MIN, "VM is short of memory", "WARNING", sourceEntity={"type": "vm", "extId": u("vm stage-01"), "name": "stage-01"}),
              said(3, T, "Something to know", "INFO")]
    pcs.said["pc-vortirgen alerts"] = [said(4, T, "On stage", "WARNING", sourceEntity={"type": "vm", "extId": u("vm stage-01"), "name": "stage-01"})]
    look()
    got = alerts(kind="said")
    assert got["Disk S123 is not used any more"] == ("crit", "Production", "anna") and "Something to know" not in got
    with db.session() as s:
        a = s.scalars(select(LiveAlert).where(LiveAlert.title == "Disk S123 is not used any more")).one()
        assert (a.more, a.first, a.cl) == ("Disk S123 of anna-3 is marked offline", T - 23 * MIN, lab["anna"])
        b = s.scalars(select(LiveAlert).where(LiveAlert.title == "On stage")).one()
        assert (b.env, b.obj) == ("Staging", f"v:{lab['blanchefleur']}:{u('vm stage-01')}")
    lines[0]["isResolved"] = True
    look(T + MIN)
    assert "Disk S123 is not used any more" not in alerts()
    with db.session() as s:
        assert s.scalars(select(LiveAlert).where(LiveAlert.title == "Disk S123 is not used any more")).one().ended == T + MIN


def test_a_prism_central_that_refuses_a_way_to_ask_is_asked_another_one(lab, pcs):
    pcs.picky = {"lastUpdatedTime", "creationTime gt"}
    pcs.said["pc-anna alerts"] = [said(1, T, "Here")]
    pcs.said["pc-anna audits"] = [{"extId": u("a1"), "creationTime": (T - MIN).isoformat(), "message": "bob turned off web-01", "userReference": {"name": "bob"}, "sourceEntity": {"type": "vm", "extId": u("vm web-01")}}]
    look(n=2)
    st = state(lab, "pc-anna")
    assert "Here" in alerts() and st["no"] == {} and st["ways"]["alerts"] == 1 and st["ways"]["audits"] == 1
    with db.session() as s:
        e = s.scalars(select(LiveEvent).where(LiveEvent.src == lab["pc-anna"])).one()  # once, though it was read twice
        assert (e.what, e.who, e.name, e.obj) == ("bob turned off web-01", "bob", "web-01", f"v:{lab['anna']}:{u('vm web-01')}")


def test_a_part_that_is_refused_leaves_the_others(lab, pcs):
    pcs.refuse = ["serviceability/events"]
    look()
    st = state(lab, "pc-anna")
    assert "events" in st["no"] and not st.get("err") and st["cl"][lab["anna"]]["now"]["cpu"] == 390


def test_a_vm_with_slow_disks_or_no_processor_is_said_after_a_while(lab, pcs):
    pcs.load["pay-db-01"] = {"controllerAvgIoLatencyMicros": 14000, "controllerNumIops": 3900}
    pcs.load["crm-app-01"] = {"hypervisorCpuUsagePpm": 970000}
    pcs.load["web-01"] = {"controllerAvgIoLatencyMicros": 40000, "controllerNumIops": 2}  # slow, but it asks nothing
    pcs.load["web-02"] = {"hypervisorCpuReadyTimePpm": 120000}
    look(T)
    assert alerts(kind="vm") == {}
    for k in range(1, 4):
        look(T + 5 * k * MIN)
    got = alerts(kind="vm")
    assert got["pay-db-01: slow disks"] == ("warn", "Production", "pay-db-01") and got["crm-app-01: CPU at its limit"][0] == "warn"
    assert got["web-02: waits for a processor"][0] == "crit" and not any("web-01:" in k for k in got)
    pcs.load.clear()
    look(T + 20 * MIN)
    assert alerts(kind="vm") == {}


def test_the_numbers_come_only_when_they_are_asked_by_name(lab, pcs):
    pcs.load["only when asked by name"] = {}
    look()
    assert state(lab, "pc-anna")["ways"]["select"] == 1
    with db.session() as s:
        assert len(get_setting(s, live.vms_key(lab["pc-anna"]))["v"]) == 11


def test_a_prism_central_that_refuses_a_list_without_names_is_asked_with_them(lab, pcs):
    """2.8 (Jerem, 24 December 2026, 21:34): "Not given, vms: Prism Central answered 400 to /api/vmm/v4.0/ahv/stats/vms."."""
    from itfactory import livepc

    pcs.load["refuses a list that names none"] = {}
    look()
    got = state(lab, "pc-anna")
    assert got["ways"]["select"] == 2 and "vms" not in (got.get("no") or {}), got.get("no")
    with db.session() as s:
        assert len(get_setting(s, live.vms_key(lab["pc-anna"]))["v"]) == 11
    look(T + 5 * MIN)  # the way it takes is kept: no refused call the next time
    assert state(lab, "pc-anna")["ways"]["select"] == 2
    assert livepc.SELECTS[2].startswith("&$select=stats/hypervisorCpuUsagePpm,") and all(n in livepc.SELECTS[2] for n in ("controllerNumIops", "hostSwapUsedBytes"))
    # what Prism Central says is in the message, short and in one line
    body = {"data": {"error": [{"message": "The request  is invalid.", "validationErrorMessages": [{"message": "x" * 400}]}]}}
    assert livepc.said(body).startswith(" Prism Central says: The request is invalid. xxx") and len(livepc.said(body)) < 330 and livepc.said({}) == "" and livepc.said(None) == ""


def test_a_host_above_its_limit_and_a_full_datastore(lab, vc):
    h = vc.hosts[0]
    vc.load(h, 32, 2600, 512, 80000, 210)  # 96% of its CPU
    vc.props["datastore-1"]["summary"].freeSpace = 1000 << 30
    vc.props["datastore-11"]["summary"].accessible = False
    look()
    assert "The datastore san-prod-01 is 95% full" in alerts() and "vcenter cannot reach the datastore esx-dmz-1-local" in alerts() and not any("uses" in k for k in alerts())
    look(T + 10 * MIN)
    got = alerts()
    assert got["esx-dmz-1.lab.test uses 96% of its CPU"] == ("crit", "Production", "esx-dmz-1.lab.test")
    vc.load(h, 32, 2600, 512, 77000, 210)  # 93%: still critical, it does not come and go
    look(T + 11 * MIN)
    assert alerts()["esx-dmz-1.lab.test uses 93% of its CPU"][0] == "crit"
    vc.load(h, 32, 2600, 512, 20000, 210)
    vc.down.add(vc.hosts[1]._moId)
    look(T + 12 * MIN)
    got = alerts()
    assert not any("uses" in k for k in got) and got["esx-dmz-2.lab.test: Does not answer"][0] == "crit"


def test_the_vms_the_alarms_and_the_events_of_vcenter(lab, vc):
    proxy, web = vc.vms[0][0], vc.vms[1][0]
    vc.use(proxy, cpu=2600, top=5200, mem=3000, size=4096, ready=7, balloon=900, swapped=300)
    vc.use(web, on=False)
    vc.perf["dmz-proxy-01"] = {"datastore.maxTotalLatency.latest": [12, 14, 16], "net.usage.average": [500, 700], "net.droppedRx.summation": [0, 5, 5], "disk.usage.average": [1000],
                               "datastore.numberReadAveraged.average": {"san": [30], "nfs": [10]}, "datastore.numberWriteAveraged.average": {"san": [60]}}
    vc.alarm(vc.hosts[0], "Host connection and power state", at=T - 3 * MIN)
    vc.alarm(vc.clusters[0], "vSphere HA failover in progress", "yellow", at=T - MIN)
    vc.event(vim.event.DrsVmMigratedEvent, "DRS moved dmz-proxy-01 from esx-dmz-2 to esx-dmz-1", T - 2 * MIN, vm=proxy, who="vSphere DRS")
    vc.event(vim.event.HostConnectionLostEvent, "Lost connection to esx-dmz-2", T - 2 * MIN, host=vc.hosts[1])
    vc.event(vim.event.UserLoginSessionEvent, "User x logged in", T - MIN)
    look()
    ref = f"v:{lab['vsphere-dmz']}:vm-31"
    with db.session() as s:
        got = get_setting(s, live.vms_key(lab["vcenter"]))["v"]
        assert got == {ref: [500, 732, 14000, 100, 1000, 600, 70, 1200, 2]}
        ev = {e.what: (e.who, e.name, e.obj, e.sev) for e in s.scalars(select(LiveEvent).where(LiveEvent.src == lab["vcenter"]))}
    assert ev == {"DRS moved dmz-proxy-01 from esx-dmz-2 to esx-dmz-1": ("vSphere DRS", "dmz-proxy-01", ref, ""), "Lost connection to esx-dmz-2": ("LAB\\dave", "esx-dmz-2.lab.test", "", "crit")}
    got = alerts(kind="said")
    assert got["esx-dmz-1.lab.test: Host connection and power state"] == ("crit", "Production", "esx-dmz-1.lab.test") and got["vsphere-dmz: vSphere HA failover in progress"][0] == "warn"
    n = len(vc.login)
    look(T + MIN)
    assert len(vc.login) == n  # the session stays open: no sign-in each minute in the events of vCenter
    vc.alarms.clear()
    look(T + 2 * MIN)
    assert alerts(kind="said") == {}


def test_a_vcenter_that_takes_fewer_vms_at_once_and_a_session_that_ended(lab, vc):
    for v, _h, _g in vc.vms:
        vc.use(v)
        vc.perf[vc.props[v._moId]["name"]] = {"datastore.maxTotalLatency.latest": [3]}
    vc.perf_most = 1
    look()
    with db.session() as s:
        assert {v[2] for v in get_setting(s, live.vms_key(lab["vcenter"]))["v"].values()} == {3000}
    n = len(vc.login)
    vc.props["SessionManager"]["currentSession"] = None
    look(T + MIN)
    assert len(vc.login) == n + 1 and not state(lab, "vcenter").get("err")


def test_the_jobs_and_the_backups_of_hycu(lab, hy):
    hy.vm("pay-db-01", u("vm pay-db-01"), "Gold", "RED")
    hy.vm("crm-web-01", u("vm crm-web-01"), "Silver")
    hy.vm("web-old-01", u("vm web-old-01"))
    hy.vm("stage-01", "another-id")  # found by its name
    hy.point("pay-db-01", T - dt.timedelta(hours=30))
    hy.point("crm-web-01", T - dt.timedelta(hours=5))
    hy.job("Virtual machine backup: pay-db-01", T - dt.timedelta(hours=4), "ERROR", errorMessage="Not enough space on the target nas-02")
    hy.job("Virtual machine backup: pay-db-01", T - 31 * MIN, "FATAL", errorMessage="Not enough space on the target nas-02")
    run = hy.job("Virtual machine backup: crm-web-01", T - 7 * MIN, "EXECUTING", progress=72)
    hy.target("nas-02", 20480, 0)
    hy.target("nas-01", 20480, 7000)
    hy.target("bad", 100, 50, health="RED", testErrorMessage={"detailsDescriptionEn": "It cannot be written"})
    hy.licence = {"expirationDate": fakehycu.ms(T + dt.timedelta(days=5, hours=1)), "daysLeft": 5}
    look()
    b = state(lab, "hycu-01")["backup"]
    assert b["ver"] == "5.1.1" and [(v["n"], v["prot"], v["env"], bool(v["ref"])) for v in b["vms"]] == [
        ("crm-web-01", True, "Production", True), ("pay-db-01", True, "Production", True), ("stage-01", False, "Staging", True), ("web-old-01", False, "Production", True)]
    assert (b["jobs"][0]["vm"], b["jobs"][0]["st"], b["jobs"][0]["far"]) == ("crm-web-01", "runs", 72)
    got = alerts(by="HYCU")
    assert got["The backup of pay-db-01 failed twice"] == ("crit", "Production", "pay-db-01")
    assert got["1 VM of Production has no backup"][0] == "warn" and got["1 VM of Production has no good backup in time"][2] == "pay-db-01" and got["1 VM of Staging has no backup"]
    assert got["The target nas-02 is 100% full"][0] == "crit" and got["The target bad is not well"][0] == "crit" and not any("nas-01" in k for k in got)
    assert any(k.startswith("The licence of HYCU ends") and v[0] == "crit" for k, v in got.items()) and not any("API key" in k for k in got)
    # it ends well, and the failed one runs again
    run |= {"status": "OK", "endTime": fakehycu.ms(T + MIN)}
    hy.job("Virtual machine backup: pay-db-01", T + MIN, "OK", endTime=fakehycu.ms(T + 2 * MIN))
    hy.calls.clear()
    look(T + 3 * MIN)
    assert len(hy.calls) == 2  # the controller and its jobs: the lists come each 15 minutes
    got = alerts(by="HYCU")
    assert "The backup of pay-db-01 failed twice" not in got and "1 VM of Production has no good backup in time" not in got
    with db.session() as s:
        assert {e.what for e in s.scalars(select(LiveEvent).where(LiveEvent.src == lab["hycu-01"]))} == {"Virtual machine backup: pay-db-01: good", "Virtual machine backup: crm-web-01: good"}


def test_another_version_of_hycu_and_a_key_it_wants_encoded(lab, hy):
    hy.encoded = hy.old = True
    hy.refuse = {"vms/backups"}
    hy.vm("pay-db-01", u("vm pay-db-01"), "Gold")
    hy.point("pay-db-01", T - dt.timedelta(hours=2))
    hy.job("VM_BACKUP pay-db-01", T - dt.timedelta(hours=2), "OK")
    hy.job("VM_BACKUP pay-db-01", T - dt.timedelta(days=9), "ERROR")
    look()
    st = state(lab, "hycu-01")
    assert st["ways"]["key"] == 1 and st["no"] == {} and [x["st"] for x in st["backup"]["jobs"]] == ["good"] and st["backup"]["vms"][0]["good"]


def test_the_api_key_that_ends_and_the_one_that_is_refused(lab, hy, admin):
    with db.session() as s:
        e = s.get(Element, lab["hycu-01"])
        e.meta = {"hycu": e.meta["hycu"] | {"ends": (T + dt.timedelta(days=20)).date().isoformat()}}
        s.commit()
    look()
    assert next(v for k, v in alerts().items() if k.startswith("The API key of IT Factory in HYCU ends on"))[0] == "warn"
    hy.fetch = lambda *a: (401, {})
    from itfactory import hycu
    hycu.fetch = hy.fetch
    look(T + MIN)
    assert state(lab, "hycu-01")["err"].startswith("HYCU refused the API key")


def test_a_source_that_does_not_answer(lab, pcs):
    look()
    pcs.down.add(fakepc.P1)
    look(T + MIN, 2)
    assert "cannot be reached" in state(lab, "pc-anna")["err"] and state(lab, "pc-anna")["cl"][lab["anna"]] and not alerts(kind="source")
    look(T + 4 * MIN)
    assert alerts(kind="source")["pc-anna does not answer to live monitoring"][0] == "warn"
    look(T + 17 * MIN)
    assert alerts(kind="source")["pc-anna does not answer to live monitoring"][0] == "crit"
    pcs.down.clear()
    look(T + 18 * MIN)
    assert alerts(kind="source") == {} and not state(lab, "pc-anna").get("err")


def test_two_servers_do_not_read_the_same_source_twice(lab, pcs):
    look()
    assert live.read_all(T + dt.timedelta(seconds=20)) == 0 and live.read_all(T + MIN) == 4


def test_the_hours_become_one_point_and_the_old_ones_go(lab):
    obj, day = "c:x", T.replace(hour=0, minute=0, second=0)
    with db.session() as s:
        put_setting(s, "live_rolled", {"to": (day + dt.timedelta(hours=1)).isoformat()})
        live.add_points(s, [(obj, day + dt.timedelta(hours=1, minutes=m), [m * 10, 500, -1, 1, 2, 3]) for m in range(60)] + [(obj, day - dt.timedelta(days=9), [1, 1, 1, 1, 1, 1])])
        live.add_points(s, [(obj, day + dt.timedelta(hours=2), [7, 7, 7, 7, 7, 7])])
        s.commit()
        assert live.roll(s, day + dt.timedelta(hours=2, minutes=5)) == 1 and live.roll(s, day + dt.timedelta(hours=2, minutes=6)) == 0
        s.commit()
        (at, v), = live.points(s, obj, day - dt.timedelta(days=30), "h")
        assert at == day + dt.timedelta(hours=1) and v == [295, 500, -1, 1, 2, 3, 590, 500, -1, 1, 2, 3]
        assert len(live.points(s, obj, day - dt.timedelta(days=30))) == 61  # the one of nine days ago is gone


def test_the_vms_that_are_too_big(lab):
    with db.session() as s:
        for d in range(6):
            live._put(s, "h", [("v:c:lazy", T.replace(hour=0, minute=0, second=0) - dt.timedelta(days=d), [1, 40, *[1] * 8, 70, *[1] * 8]), ("v:c:busy", T.replace(hour=0, minute=0, second=0) - dt.timedelta(days=d), [1, 40, *[1] * 8, 470, *[1] * 8])])
        live._too_big(s, T)
        assert get_setting(s, "live_big")["v"] == {"v:c:lazy": 70}


def test_syslog_and_prometheus_are_told(lab, pcs, monkeypatch):
    from itfactory import syslog
    lines = []
    monkeypatch.setattr(syslog.sender, "add", lines.extend)
    pcs.said["pc-anna alerts"] = [said(1, T, "Here", originatingClusterUUID=u("anna"))]
    look(n=2)
    pcs.said["pc-anna alerts"] = []
    look(T + 2 * MIN)
    assert [(x[3], x[4]) for x in lines if "Here" in x[5]] == [("Critical alert", "anna"), ("Alert over", "anna")]
    with db.session() as s:
        got = {n: rows for n, _w, rows in live.metrics(s)}
    assert got["itfactory_live_enabled"] == [({}, 1)] and ({"source": "pc-anna", "kind": "Prism"}, 1) in got["itfactory_live_source_up"] and ({"cluster": "anna"}, 0.39) in got["itfactory_live_cluster_cpu_ratio"]
    assert all(x["severity"] in ("critical", "warning", "info") for x, _n in got["itfactory_live_alerts"]) and got["itfactory_live_alerts"]
    import pathlib
    import re
    board = (pathlib.Path(live.__file__).parent / "monitoring" / "grafana-dashboard.json").read_text()
    asked = set(re.findall(r"itfactory_live_\w+", board))
    assert len(asked) == 7 and asked <= set(got) | {"itfactory_live_cluster_disk_latency_seconds"}


def test_the_red_button_stops_it(lab, monkeypatch):
    from itfactory import red
    monkeypatch.setattr(red, "closed_all", lambda s: True)
    assert live.read_all(T) == 0


def test_a_restore_starts_them_again(lab, pcs):
    """The page of Administration says so: they are not in the backup, and those of another day do not stay beside the content that comes back."""
    from itfactory import dbmove
    pcs.said["pc-anna audits"] = [{"extId": u("a1"), "creationTime": (T - MIN).isoformat(), "message": "Updated VM pay-db-01", "userReference": {"name": "carol"}}]
    look()
    data = dbmove.backup(db.db.engine, "a long password")
    dbmove.restore(db.db.engine, data, "a long password")
    with db.session() as s:
        assert [s.scalar(select(x).limit(1)) for x in (LiveSeries, LiveAlert, LiveEvent)] == [None, None, None] and live.config(s)["on"]
    pcs.said["pc-anna audits"].append({"extId": u("a2"), "creationTime": (T + MIN / 2).isoformat(), "message": "Updated VM pay-db-01 again", "userReference": {"name": "dave"}})
    look(T + MIN)
    with db.session() as s:
        assert s.scalar(select(LiveEvent.who).limit(1)) == "dave"
