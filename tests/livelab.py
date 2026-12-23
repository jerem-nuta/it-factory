"""2.7c: a lab with something to look at, for the demo (make_demo.py) and to see the pages (checks/2.7c/serve_live.py).

A day of numbers, a disk that went out and the VMs it slows, a host short of memory, a datastore that fills up, a backup that failed twice. On the
stand-ins fakepc.py, fakevc.py and fakehycu.py.
"""

import datetime as dt
import math
import random

import fakehycu
import fakepc
from pyVmomi import vim

u = fakepc.u
GB = 1 << 30
MIN = dt.timedelta(minutes=1)


def said(i, at, title, sev="CRITICAL", **more) -> dict:
    """An alert of Prism Central."""
    return {"extId": u(f"alert {i}"), "title": title, "message": more.pop("message", title), "severity": sev, "creationTime": at.isoformat(), "lastUpdatedTime": at.isoformat(), "isResolved": False,
            "isAcknowledged": False, **more}


def hycu(admin) -> str:
    """The HYCU of the lab in Components, read with its key; live monitoring is started. Gives its id."""
    from itfactory import db, live
    from itfactory.core import put_setting
    from itfactory.tables import Element
    key = admin.post("/api/accounts", json={"name": "itf-hycu", "desc": "Key of HYCU, reads only", "passwords": {"": fakehycu.API_KEY}}).json()["id"]
    with db.session() as s:
        h = Element(name="hycu-01", kind="Backup", meta={"hycu": {"url": fakehycu.URL, "acc": key, "env": "", "way": "key", "ends": "2099-06-30"}})
        s.add(h)
        put_setting(s, live.KEY, {"on": True})
        s.commit()
        return h.id


def fill(ids, pcs, vc, hy) -> None:
    """Everything that happened, then half an hour of looks."""
    from itfactory import db, live
    from itfactory.core import put_setting
    from itfactory.tables import now
    t0 = now().replace(second=5, microsecond=0)
    begin = t0 - dt.timedelta(minutes=26)
    # the past: a day by the minute, and two weeks by the hour
    rnd, rows = random.Random(7), []  # noqa: S311  the same drawing each time, not a secret

    def past(obj, make):
        t = t0 - dt.timedelta(days=1)
        while t < begin:
            rows.append((obj, t, make(t)))
            t += 5 * MIN

    def wave(t, a, b):
        return round(a + b * math.sin(t.timestamp() / 86400 * 2 * math.pi) + rnd.gauss(0, b / 5))
    with db.session() as s:
        past(f"c:{ids['anna']}", lambda t: [wave(t, 390, 80), wave(t, 580, 20), wave(t, 900, 150), wave(t, 5200, 1500), 88000, 512])
        past(f"c:{ids['angharad']}", lambda t: [wave(t, 310, 60), wave(t, 690, 15), -1, -1, -1, -1])
        past(f"p:{ids['angharad']}", lambda t: [-1, -1, wave(t, 900, 150), wave(t, 3100, 900), 41000, 420])
        past(f"c:{ids['vsphere-dmz']}", lambda t: [wave(t, 330, 60), wave(t, 640, 30), -1, -1, -1, -1])
        past(f"v:{ids['anna']}:{u('vm pay-db-01')}", lambda t: [wave(t, 420, 60), wave(t, 705, 10), wave(t, 2000, 300), wave(t, 1500, 300), 21000, wave(t, 18000, 6000), 6, 0, 0])
        live.add_points(s, [(o, t, [max(-1, x) for x in v]) for o, t, v in rows])
        for d in range(15):
            day = (t0 - dt.timedelta(days=15 - d)).replace(hour=0, minute=0, second=0)
            live._put(s, "h", [(f"s:{ids['vcenter']}:datastore-1", day, [n for h in range(24) for n in (h, 700 + d * 11, 17000, 700 + d * 11, 17000)])])
            if d > 6:
                live._put(s, "h", [(f"v:{ids['vortirgen']}:{u('vm jenkins-01')}", day, [n for h in range(24) for n in (h, 40, *[1] * 8, 90, *[1] * 8)])])
        put_setting(s, "live_rolled", {"to": t0.replace(minute=0, second=0).isoformat()})
        s.commit()
    for v, _h, _g in vc.vms:
        vc.use(v, cpu=1300, mem=2600)
    vc.perf["dmz-proxy-01"] = {"datastore.maxTotalLatency.latest": [3, 4], "net.usage.average": [900], "virtualDisk.totalReadLatency.average": {"scsi0:0": [2]},
                               "virtualDisk.totalWriteLatency.average": {"scsi0:0": [4]}, "virtualDisk.numberReadAveraged.average": {"scsi0:0": [30]},
                               "virtualDisk.numberWriteAveraged.average": {"scsi0:0": [55]}}
    vc.props["datastore-1"]["summary"].freeSpace = 2860 * GB
    vc.props["datastore-12"]["summary"].accessible = False
    vc.load(vc.hosts[1], 32, 2600, 512, 30000, 478)
    vc.event(vim.event.DrsVmMigratedEvent, "DRS moved dmz-web-01 from esx-dmz-1.lab.test to esx-dmz-2.lab.test in vsphere-dmz", begin + 9 * MIN, vm=vc.vms[1][0], who="vSphere DRS")
    pcs.load["pay-db-01"] = {"controllerAvgIoLatencyMicros": 14000, "controllerNumIops": 3900, "hypervisorCpuUsagePpm": 460000, "hypervisorMemoryUsagePpm": 710000, "hypervisorNumReceivedBytes": 300_000_000}
    pcs.load["crm-db-01"] = {"controllerAvgIoLatencyMicros": 12000, "controllerNumIops": 800}
    pcs.load["crm-app-01"] = {"hypervisorCpuUsagePpm": 970000}
    pcs.load["vortirgen-2"] = {"hypervisorCpuUsagePpm": 830000}
    pcs.said["pc-anna alerts"] = [said(1, begin + 3 * MIN, "Disk is offline", message="Disk S6B0NG0R of node anna-3 is marked offline: its data is copied again", originatingClusterUUID=u("anna"), clusterName="anna"),
                                  said(2, t0 - dt.timedelta(days=30), "NTP server is not reachable", "WARNING", originatingClusterUUID=u("anna"), clusterName="anna"),
                                  said(3, t0 - dt.timedelta(days=12), "A password is the default one", "WARNING", originatingClusterUUID=u("angharad"), clusterName="angharad")]
    changes = ((-9, "Updated VM pay-db-01: memory from 6 GB to 8 GB", "carol", "pay-db-01"), (4, "Powered off VM web-old-02", "bob", "web-old-02"),
               (12, "Created VM web-02 from template web", "alice", "web-02"))
    pcs.said["pc-anna audits"] = [{"extId": u(f"a{i}"), "creationTime": (begin + k * MIN).isoformat(), "message": m, "userReference": {"name": w}, "sourceEntity": {"type": "vm", "extId": u("vm " + n)}}
                                  for i, (k, m, w, n) in enumerate(changes)]
    for n, policy, comp in (("pay-db-01", "Gold", "RED"), ("crm-db-01", "Gold", "GREEN"), ("crm-web-01", "Silver", "GREEN"), ("web-old-01", "", ""), ("stage-01", "Bronze", "YELLOW"), ("reports-01", "", "")):
        hy.vm(n, u("vm " + n), policy, comp)
    H = dt.timedelta(hours=1)
    for n, h in (("pay-db-01", 28), ("crm-db-01", 3), ("crm-web-01", 11), ("stage-01", 60)):
        hy.point(n, t0 - h * H)
    for n, h, st in (("crm-db-01", 3, "OK"), ("crm-web-01", 11, "OK"), ("pay-db-01", 4, "ERROR"), ("pay-db-01", .5, "ERROR")):
        hy.job(f"Virtual machine backup: {n}", t0 - h * H, st, endTime=fakehycu.ms(t0 - h * H + 6 * MIN), **({"errorMessage": "Not enough space on the target nas-02"} if st == "ERROR" else {}))
    hy.job("Virtual machine backup: crm-app-01", t0 - 7 * MIN, "EXECUTING", progress=72, transferredBytes=9 * GB)
    hy.job("Virtual machine backup: web-01", t0 - 2 * MIN, "QUEUED")
    hy.target("nas-01", 20480, 7300)
    hy.target("nas-02", 20480, 0, health="RED", testErrorMessage={"detailsDescriptionEn": "No space left on the target"})
    hy.target("itf-archive", 20480, 11000, type="S3_OBJECTS")
    hy.licence = {"expirationDate": fakehycu.ms(t0 + dt.timedelta(days=21, hours=2)), "daysLeft": 21}
    for k in range(27):
        live.read_all(begin + k * MIN)
    with db.session() as s:
        live._too_big(s, t0)
        s.commit()
