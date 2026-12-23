"""2.7c: the storage and the numbers of a cluster on ESXi come from its vCenter (Jerem, 23 December 2026, 22:04 and 22:14)."""

import datetime as dt

import fakevc
import pytest
from itfactory import db, prism, vcenter
from itfactory.tables import Element

GB = 1 << 30


@pytest.fixture
def world(monkeypatch):
    """vsphere-dmz with a SAN and a local disk, angharad (Nutanix on ESXi) with two containers, a host in no cluster."""
    w = fakevc.World()
    dmz = [w.host(f"host-1{n}", f"esx-dmz-{n}.lab.test", vmks=[("vmk0", "Management Network", f"10.68.40.9{n}")]) for n in (1, 2, 3)]
    ang = [w.host(f"host-2{n}", f"angharad-{n}.lab.test", vmks=[("vmk0", "Management Network", f"10.68.40.8{n}")]) for n in (1, 2)]
    lone = w.host("host-31", "esx-alone.lab.test", vmks=[("vmk0", "Management Network", "10.68.40.99")])
    san = w.store("datastore-1", "san-01", cap=1000, free=400)
    w.cluster("domain-c8", "vsphere-dmz", dmz, [san, w.store("datastore-2", "local-esx-1", cap=200, free=190, shared=False), w.store("datastore-3", "old-nfs", "NFS", 500, 0, nas="10.0.0.80", ok=False),
                                                w.store("datastore-4", "secret", secret=True)])
    w.cluster("domain-c9", "angharad", ang, [w.store("datastore-5", "ctr-vms", "NFS", 700, 500, nas="192.168.5.2"), w.store("datastore-6", "ctr-iso", "NFS", 510, 500, nas="192.168.5.2"), san])
    w.lone("domain-s30", "esx-alone.lab.test", lone, [w.store("datastore-7", "alone-disk", cap=300, free=30, shared=False)])
    w.load(dmz[0], 20, 2000, 256, 10000, 64)
    w.load(dmz[1], 20, 2000, 256, 30000, 192)
    w.load(ang[0], 10, 3000, 512, 15000, 128)
    w.load(ang[1], 10, 3000, 512, 3000, 256)
    w.vm("vm-31", "dmz-proxy-01", dmz[0], "x")
    w.vm("vm-41", "alone-01", lone, "x")
    return w.install(monkeypatch)


@pytest.fixture
def ids(world, admin):
    with db.session() as s:
        ang = Element(name="angharad", kind="Nutanix ESXi cluster", meta={
            "cap": {"sto": 4000 * GB, "stoUsed": 3600 * GB, "stoFree": 400 * GB, "cpuPct": 71.0, "mem": 900 * GB, "memUsed": 800 * GB, "statsAt": "x"},
            "sto": {"at": "x", "containers": [{"id": "c1", "name": "ctr-vms", "max": 4000 * GB, "used": 300 * GB, "rf": 2, "comp": True, "dedup": "NONE", "ec": "OFF", "internal": False},
                                              {"id": "c2", "name": "ctr-never-mounted", "max": 4000 * GB, "used": 0, "rf": 2, "comp": False, "dedup": "NONE", "ec": "OFF", "internal": False}]}})
        s.add(ang)
        s.commit()
    return fakevc.components(admin, admin.post("/api/accounts", json={"name": "svc-itf-ro", "desc": "Reads", "pwMode": "one", "passwords": {"": "Read-0nly-123"}}).json()["id"])


def test_the_datastores_of_every_cluster_and_host_with_the_numbers_of_vcenter(admin, ids):
    st = admin.get("/api/storage").json()
    box = {(x["cluster"], x["name"]): x for x in st["containers"]}
    assert set(box) == {("vsphere-dmz", "san-01"), ("vsphere-dmz", "local-esx-1"), ("vsphere-dmz", "old-nfs"), ("angharad", "ctr-vms"), ("angharad", "ctr-iso"), ("angharad", "san-01"),
                        ("angharad", "ctr-never-mounted"), ("esx-alone.lab.test", "alone-disk")}
    # a datastore of vCenter: its numbers, and which other cluster sees it
    assert (box["vsphere-dmz", "san-01"]["pct"], box["vsphere-dmz", "san-01"]["also"], box["vsphere-dmz", "san-01"]["from"]) == (60, ["angharad"], "vCenter")
    # a container of Nutanix: the size vCenter shows, the copies Prism knows
    c = box["angharad", "ctr-vms"]
    assert (c["max"], c["used"], c["pct"], c["rf"], c["comp"], c["disk"], c["type"]) == (700 * GB, 200 * GB, 29, 2, True, 300 * GB, "NFS")
    assert box["angharad", "ctr-never-mounted"]["from"] == "Prism"
    # one that vCenter cannot reach is not full: it has no number
    nfs = box["vsphere-dmz", "old-nfs"]
    assert (nfs["ok"], nfs["pct"], nfs["level"], nfs["used"]) == (False, None, "", None)
    alone = box["esx-alone.lab.test", "alone-disk"]
    assert (alone["pct"], alone["level"], alone["alone"]) == (90, "warn", True)


def test_a_cluster_counts_each_disk_once(admin, ids):
    st = admin.get("/api/storage").json()
    cl = {x["name"]: x for x in st["clusters"]}
    dmz = cl["vsphere-dmz"]
    assert (dmz["sto"], dmz["used"], dmz["lost"], dmz["phys"]) == (1200 * GB, 610 * GB, 1, None)  # "secret" is said, "old-nfs" is not counted
    # two containers share the disks of the cluster: 200 + 10 used, 500 free once, and the SAN
    ang = cl["angharad"]
    assert (ang["sto"], ang["used"], ang["free"]) == ((710 + 1000) * GB, (210 + 600) * GB, 900 * GB)
    # its Nutanix disks are the ones that fill up: 90%, and the cluster says so
    assert (ang["phys"]["pct"], ang["pct"], ang["level"]) == (90, 47, "warn")
    assert (cl["esx-alone.lab.test"]["kind"], cl["esx-alone.lab.test"]["vms"]) == ("ESXi host, in no cluster", 1)
    # the vCenter: the SAN that two clusters see is there once
    assert st["tops"]["vcenter"]["sto"] == (1200 + 710 + 300) * GB


def test_the_cpu_and_the_memory_of_vcenter_stay_when_prism_is_read(admin, ids):
    with db.session() as s:
        dmz, ang = s.get(Element, ids["vsphere-dmz"]).meta["cap"], s.get(Element, ids["angharad"]).meta["cap"]
    assert (dmz["cpuPct"], dmz["memUsed"], dmz["hz"]) == (50.0, 256 * GB, 80_000_000_000)  # the third host says nothing: left out of both sides
    assert (ang["cpuPct"], ang["mem"], ang["memUsed"], ang["sto"]) == (30.0, 1024 * GB, 384 * GB, 4000 * GB)  # Prism keeps the disks
    now = dt.datetime.now(dt.timezone.utc)
    prism_says = {**ang, "cpuPct": 71.0, "memUsed": 800 * GB}
    assert vcenter.kept(prism_says, now.isoformat())["cpuPct"] == 30.0
    assert vcenter.kept(prism_says, (now + dt.timedelta(days=3)).isoformat()) == {}  # nobody reads this vCenter any more
    assert vcenter.kept({}, now.isoformat()) == {} and vcenter.kept({"vc": {"at": "no date"}}, now.isoformat()) == {}


def test_a_reading_of_prism_leaves_the_numbers_of_vcenter(admin, ids):
    with db.session() as s:
        ang, pc = s.get(Element, ids["angharad"]), Element(name="pc", kind="Prism Central", meta={})
        s.add(pc)
        s.flush()
        got = {"clusters": [{"id": "u", "name": "angharad"}], "hosts": [], "stats": {"u": {"cpuPpm": 910000, "mem": 900 * GB, "memPpm": 990000, "sto": 5000 * GB, "stoUsed": 1000 * GB}}}
        prism.keep_inventory(s, pc, got, {"u": ang}, dt.datetime.now(dt.timezone.utc).isoformat())
        cap = ang.meta["cap"]
        assert (cap["cpuPct"], cap["memUsed"], cap["sto"], cap["stoUsed"]) == (30.0, 384 * GB, 5000 * GB, 1000 * GB)


def test_a_host_that_is_not_connected_or_in_maintenance_is_not_counted(world):
    world.down.add("host-12")
    got = vcenter.read(fakevc.URL, "x", "y", "")
    inv = vcenter.inventory(got)
    dmz = next(c for c in inv["clusters"] if c["name"] == "vsphere-dmz")
    assert vcenter.numbers(inv, dmz)["cpuPct"] == 25.0
    for h in inv["hosts"]:
        h["maint"] = True
    assert vcenter.numbers(inv, dmz) == {}
    assert [(x["name"], len(x["ds"])) for x in inv["alone"]] == [("esx-alone.lab.test", 1)]


def test_an_owner_sees_no_size_and_no_other_host(ids, carol):
    st = carol.get("/api/storage").json()
    assert st["clusters"] == [] and st["containers"] == [] and "alone" not in str(st)


def test_the_account_of_a_vcenter_may_have_one_password_for_every_environment(admin):
    from itfactory.tables import Account
    from sqlalchemy import select

    r = admin.post("/api/accounts", json={"name": "svc-read", "desc": "Reads", "pwMode": "one", "passwords": {"": "one-for-all-123"}})
    with db.session() as s:
        a = s.scalars(select(Account).where(Account.name == "svc-read")).first()
        assert a is not None, r.text
        cfg = {"acc": a.id, "env": "Production"}
        assert vcenter.credentials(s, cfg) == prism.credentials(s, cfg) == ("svc-read", "one-for-all-123")


