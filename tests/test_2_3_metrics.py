"""2.3: server and job metrics. The host, this container and the database read from inside the container; each server
writes its last minute; Logs and monitoring and /metrics show every server and the jobs of the task table."""

import datetime as dt
import json

from conftest import sql
from itfactory import db, flows, hoststats
from itfactory.tables import Task, new_id, now


def fake_host(root, busy, total, reads, written, usec, mem=500_000_000):
    """A /proc and a cgroup folder, as a container sees them."""
    proc, cg = root / "proc", root / "cg"
    proc.mkdir(exist_ok=True)
    cg.mkdir(exist_ok=True)
    idle = total - busy
    (proc / "stat").write_text(f"cpu  {busy} 0 0 {idle} 0 0 0 0 0 0\ncpu0 1 2 3 4\n")
    (proc / "meminfo").write_text("MemTotal:       16000000 kB\nMemFree:         1000000 kB\nMemAvailable:    6000000 kB\n")
    (proc / "diskstats").write_text(f"   8       0 sda {reads} 0 {reads * 8} 0 {written} 0 {written * 8} 0 0 0 0\n"
                                    f"   8       1 sda1 999 0 999 0 999 0 999 0 0 0 0\n"
                                    f"   8      16 sdb {reads * 2} 0 {reads * 16} 0 0 0 0 0 0 0 0\n"
                                    f"   7       0 loop0 5 0 5 0 0 0 0 0 0 0 0\n")
    (cg / "cpu.stat").write_text(f"usage_usec {usec}\nuser_usec 1\nsystem_usec 1\n")
    (cg / "memory.current").write_text(f"{mem}\n")
    (cg / "io.stat").write_text(f"8:0 rbytes={reads * 4096} wbytes={written * 4096} rios={reads} wios={written} dbytes=0 dios=0\n")
    return str(proc), str(cg)


def test_the_host_and_the_container_are_read_from_inside(tmp_path, monkeypatch):
    monkeypatch.setattr(hoststats, "ncpu", lambda: 4)
    proc, cg = fake_host(tmp_path, 1000, 10000, 100, 50, 1_000_000)
    smp = hoststats.Sampler(proc, cg)
    assert smp.sample(t=100.0) is None  # the first reading only sets the start
    fake_host(tmp_path, 1500, 11000, 300, 150, 3_000_000)  # 10 seconds later
    p = smp.sample(t=110.0)
    assert p["cpu"] == 50.0  # 500 busy of 1000
    assert p["mem"] == {"total": 16_384_000_000, "available": 6_144_000_000, "used": 10_240_000_000}
    assert set(p["disks"]) == {"sda", "sdb"}  # never a partition or a loop device
    assert p["disks"]["sda"] == {"rio": 20.0, "wio": 10.0, "rmb": 0.08, "wmb": 0.04}
    assert p["app"]["cpu"] == 5.0  # 2 s of CPU in 10 s, on 4 CPUs
    assert p["app"]["mem"] == 500_000_000 and p["app"]["rio"] == 20.0 and p["app"]["wmb"] == 0.04
    assert "db" not in p  # no database given


def test_outside_a_container_there_is_no_container(tmp_path):
    proc, _ = fake_host(tmp_path, 1, 2, 1, 1, 1)
    assert hoststats.cgroup(str(tmp_path / "nothing")) is None
    smp = hoststats.Sampler(proc, str(tmp_path / "nothing"))
    smp.sample(t=1.0)
    assert "app" not in smp.sample(t=11.0)


def test_the_database_numbers(tmp_path):
    proc, cg = fake_host(tmp_path, 1, 2, 1, 1, 1)
    smp = hoststats.Sampler(proc, cg)
    db.connect()
    with db.session() as s:
        smp.sample(s, t=1.0)
        p = smp.sample(s, t=11.0)
    assert p["db"]["conns"] >= 1 and p["db"]["size"] > 1_000_000
    assert p["db"]["reads"] >= 0 and p["db"]["writes"] >= 0  # pg_stat_io (PostgreSQL 16 and later)


def test_one_point_a_minute_for_the_page():
    smp = hoststats.Sampler("/nonexistent", "/nonexistent")
    for i, (cpu, iops) in enumerate(((10, 4), (30, 8), (50, 0))):
        smp.points.append({"at": f"2026-12-16T20:0{i // 2}:{i * 10:02d}+00:00", "cpu": cpu, "mem": {"used": 100 + i},
                           "disks": {"sda": {"rio": iops, "wio": 0, "rmb": 1, "wmb": 0}}, "db": {"reads": 1, "writes": 2}})
    assert smp.minutes() == [{"at": "2026-12-16T20:00", "cpu": 20.0, "mem": 101, "iops": 6.0, "mbs": 1.0, "db": 3.0},
                             {"at": "2026-12-16T20:01", "cpu": 50.0, "mem": 102, "iops": 0.0, "mbs": 1.0, "db": 3.0}]


def report(name, at, cpu=12.5):
    return {"at": at, "cpus": 4, "hour": [{"at": at[:16], "cpu": cpu, "mem": 9e9, "iops": 30, "mbs": 2, "db": 40}],
            "last": {"at": at, "cpu": cpu, "mem": {"total": 16e9, "available": 7e9, "used": 9e9},
                     "disks": {"sdb": {"rio": 12, "wio": 18, "rmb": 0.5, "wmb": 1.5}},
                     "app": {"cpu": 3.5, "mem": 420e6, "rio": 1, "wio": 2, "rmb": 0, "wmb": 0.1}, "db": {"reads": 25, "writes": 15, "conns": 9, "size": 88e6}}}


def add_task(kind, state, ended=None, title="", detail="", server="itf-1"):
    with db.session() as s:
        x = Task(id=new_id(), kind=kind, title=title, server=server, state=state, by="", by_name="", started=now(), beat=now(), ended=ended, detail=detail)
        s.add(x)
        s.commit()
        return x.id


def test_the_page_shows_every_server_and_the_jobs(admin, user):
    fresh = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=10)).isoformat(timespec="seconds")
    for name, at in (("itf-1", fresh), ("itf-2", old)):
        sql("INSERT INTO setting (key, value) VALUES (:k, CAST(:v AS jsonb))", k=f"hoststats:{name}", v=json.dumps(report(name, at)))
    r = flows.Receiver()
    st = {**r.status(), "container": {"cpu": 0.4, "mem": 90e6, "rio": 0, "wio": 0, "rmb": 0, "wmb": 0}}
    sql("INSERT INTO setting (key, value) VALUES ('flows_status:itf-1', CAST(:v AS jsonb))", v=json.dumps(st))
    t = now()
    add_task("scan", "running", title="Scan of servers-40")
    add_task("scan", "done", ended=t)
    add_task("automation", "failed", ended=t - dt.timedelta(hours=2), title="DEM-0042, step 2", detail="Prism answered 403")
    add_task("automation", "lost", ended=t - dt.timedelta(hours=1), title="DEM-0043", detail="Its server itf-2 stopped during: step 1")
    add_task("prism", "failed", ended=t - dt.timedelta(days=2))  # older than a day
    assert user.get("/api/monitor/servers").status_code == 403
    v = admin.get("/api/monitor/servers").json()
    one, two = v["servers"]
    assert (one["name"], one["fresh"], two["fresh"]) == ("itf-1", True, False)
    assert [c["name"] for c in one["containers"]] == ["it-factory-app", "it-factory-flows"] and one["cpu"] == 12.5
    assert v["db"] == {"reads": 25, "writes": 15, "conns": 9, "size": 88e6}  # from a server that reports
    j = v["jobs"]
    assert j["live"] == [{"kind": "scan", "what": "Scan", "state": "running", "n": 1}] and j["done"] == [{"kind": "scan", "what": "Scan", "n": 1}]
    assert j["failed"] == [{"kind": "automation", "what": "Automation", "n": 2, "lost": 1,
                            "last": {"title": "DEM-0043", "detail": "Its server itf-2 stopped during: step 1", "at": j["failed"][0]["last"]["at"], "server": "itf-1", "state": "lost"}}]


def test_metrics_of_the_servers_and_the_jobs(admin):
    from itfactory.routes import monitor
    at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    sql("INSERT INTO setting (key, value) VALUES ('hoststats:itf-1', CAST(:v AS jsonb))", v=json.dumps(report("itf-1", at)))
    add_task("deploy", "queued")
    add_task("automation", "failed", ended=now(), title="DEM-0042")
    monitor._Cache.at = 0.0
    assert admin.put("/api/monitor", json={"on": True}).status_code == 200
    token = admin.post("/api/monitor/token").json()["token"]
    m = admin.get("/metrics", headers={"Authorization": "Bearer " + token}).text
    for line in ('itfactory_host_cpu_percent{server="itf-1"} 12.5', 'itfactory_host_memory_bytes{server="itf-1",state="available"} 7000000000.0',
                 'itfactory_disk_iops{server="itf-1",device="sdb",op="write"} 18', 'itfactory_disk_bytes_per_second{server="itf-1",device="sdb",op="write"} 1500000',
                 'itfactory_container_cpu_percent{server="itf-1",container="it-factory-app"} 3.5', 'itfactory_db_io_per_second{op="read"} 25',
                 "itfactory_db_connections 9", 'itfactory_jobs{kind="deploy",state="queued"} 1', 'itfactory_job_failures_last_day{kind="automation"} 1',
                 "itfactory_tasks_lost_last_day 0", 'itfactory_server_report_timestamp_seconds{server="itf-1"}'):
        assert line in m, line


def test_the_dashboard_has_the_new_panels():
    import pathlib
    here = pathlib.Path(__file__).resolve().parent.parent
    a = (here / "itfactory" / "monitoring" / "grafana-dashboard.json").read_text()
    assert a == (here / "helm" / "it-factory" / "files" / "grafana-dashboard.json").read_text()
    titles = [p["title"] for p in json.loads(a)["panels"]]
    assert "Servers (2.3)" in titles and "Jobs (2.3)" in titles and "CPU of each server" in titles
    assert len({p["id"] for p in json.loads(a)["panels"]}) == len(titles)
