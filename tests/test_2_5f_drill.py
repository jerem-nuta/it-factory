"""2.5f: the failover drill, and the old primary that comes back (scripts/ha.sh drill and rejoin, itfactory/drill.py, routes/ha.py).

Both are tried on real servers too: checks/docker (two servers), checks/2.5f/drill_ha3.sh (three, with etcd and Patroni).
"""

import json
import threading

import pytest
from conftest import audit, sql
from test_2_3b_ha3 import sh
from test_2_3b_ha_page import TWO, box, finish, make_key, request  # noqa: F401  box is a fixture
from test_2_5e_servers import JOB, updater

from itfactory import aside, db, drill
from itfactory.routes import ha

AFTER = {"servers": [{**TWO["servers"][0], "role": "down"}, {**TWO["servers"][1], "role": "primary"}]}  # after a failover: the page of itf-2


# ---------- the marks

def test_the_marks_stop_with_the_database_and_the_last_one_is_found():
    said, engine = [], db.db.engine

    def lose():  # the session of the marks ends, as when PostgreSQL stops
        while not said:
            pass
        threading.Event().wait(0.7)
        sql("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE pid <> pg_backend_pid() AND query LIKE 'INSERT INTO setting%'")
    t = threading.Thread(target=lose)
    t.start()
    n = drill.write(engine, most=20, say=lambda: said.append(1))
    t.join()
    assert n >= 3 and said == [1]
    assert drill.read(engine) == n  # nothing was lost
    assert drill.read(engine) == -1 and not sql("SELECT 1 FROM setting WHERE key = 'drill_mark'")  # it leaves nothing behind


def test_the_marks_end_by_themselves_when_nothing_is_lost():
    assert 2 <= drill.write(db.db.engine, most=0.9) <= 6
    assert drill.read(db.db.engine) >= 2


# ---------- the page

def test_the_drill_is_for_maintenance_admins_and_typed(maint, admin, box):  # noqa: F811
    assert admin.post("/api/ha/drill", json={"confirm": "drill"}).status_code == 403
    make_key(maint, box)
    assert "needs a second server" in maint.post("/api/ha/drill", json={"confirm": "drill"}).json()["error"]
    box.hello(ha=TWO)
    assert maint.post("/api/ha/drill", json={"confirm": "yes"}).json()["error"] == "Type drill to confirm."
    r = maint.post("/api/ha/drill", json={"confirm": " Drill "})
    assert r.status_code == 200, r.text
    assert request(box, r.json()["id"])["op"] == "drill" and "Failover drill asked" in "\n".join(audit())
    d = {"at": "2026-12-19T03:00:00Z", "lost": "itf-1", "next": "itf-2", "seconds": 31, "marks": 412, "gone": 0, "servers": 2, "note": ""}
    finish(box, r.json()["id"], result={"drill": d})
    v = maint.get("/api/ha").json()["drill"]
    assert v["words"] == "itf-2 took over from itf-1 in 31 seconds. Nothing was lost."
    assert "Failover drill done" in "\n".join(audit())
    box.hello(ha={**TWO, "mode": "external"})
    assert "yours to try" in maint.post("/api/ha/drill", json={"confirm": "drill"}).json()["error"]


@pytest.mark.parametrize(("gone", "note", "words"), [
    (7, "", "itf-2 took over from itf-1 in 31 seconds. The last 1.4 seconds of changes were lost."),
    (-1, "itf-1 is not back as a replica yet.", "itf-2 took over from itf-1 in 31 seconds. What was lost could not be read. itf-1 is not back as a replica yet."),
])
def test_what_the_drill_says(gone, note, words):
    from itfactory.routes.ha import drill_words
    assert drill_words({"lost": "itf-1", "next": "itf-2", "seconds": 31, "gone": gone, "note": note}) == words


@pytest.mark.parametrize(("answer", "back"), [(None, ""), ({}, "stopped"), ({"status": "stepped aside", "server": "itf-1"}, "aside"), ({"status": "ok", "server": "itf-1"}, "running")])
def test_the_page_says_how_the_old_primary_is_and_who_holds_the_address(maint, box, monkeypatch, answer, back):  # noqa: F811
    box.hello(ha=AFTER)
    monkeypatch.setattr(aside, "seen", lambda ip: {"status": "ok", "server": "itf-2"} if ip == "10.68.40.70" else answer)
    v = maint.get("/api/ha").json()
    assert v["holder"] == "itf-2" and v["scenario"] == 2
    old, new = v["servers"]
    assert old["role"] == "down" and old["away"] and old["back"] == back and "back" not in new


def test_a_server_that_is_lost_is_asked_once_in_five_seconds(monkeypatch):
    asked = []
    monkeypatch.setattr(aside, "ask", lambda ip, timeout: asked.append((ip, timeout)))
    monkeypatch.setattr(aside, "SEEN", {})
    assert [aside.seen("10.0.0.11") for _ in range(3)] == [None] * 3 and asked == [("10.0.0.11", 1)]


def test_bring_it_back(maint, admin, box, monkeypatch):  # noqa: F811
    make_key(maint, box)
    box.hello(ha=TWO)
    monkeypatch.setattr(aside, "seen", lambda ip: {})
    monkeypatch.setattr(ha, "_lag", lambda c: {"10.68.40.72": {"state": "streaming", "bytes": 0}})
    assert "away" not in maint.get("/api/ha").json()["servers"][1]
    assert admin.post("/api/ha/servers/itf-1/rejoin").status_code == 403
    assert maint.post("/api/ha/servers/itf-9/rejoin").status_code == 404
    assert "nothing to bring back" in maint.post("/api/ha/servers/itf-2/rejoin").json()["error"]
    box.hello(ha={**AFTER, "mode": "patroni"})
    assert "by itself" in maint.post("/api/ha/servers/itf-1/rejoin").json()["error"]
    monkeypatch.setattr(ha, "_lag", lambda c: {})  # a replica that is away: for a minute, or for too long to catch up
    box.hello(ha=TWO)
    assert maint.get("/api/ha").json()["servers"][1]["away"]
    box.hello(ha=AFTER)
    r = maint.post("/api/ha/servers/itf-1/rejoin")
    assert r.status_code == 200, r.text
    assert request(box, r.json()["id"]) | {"by": ""} == {"id": r.json()["id"], "action": "ha", "op": "rejoin", "args": ["itf-1"], "by": ""}
    assert "Server asked back" in "\n".join(audit())
    finish(box, r.json()["id"], result={"back": "itf-1"})
    maint.get("/api/ha")
    assert "Server back" in "\n".join(audit())


# ---------- the script

SERVERS = '[ -s "$HAJSON" ] || { hajson init itf-2 10.0.0.12 B; hajson add itf-1 10.0.0.11 A down; };'
PLAY = ('need_root() { :; }; held() { true; }; where() { echo "eth0 10.0.0.12 24"; }; git() { echo abc; }; sleep() { :; }; send_secrets() { echo "secrets $1" >> calls; };'
        ' send_code() { echo "code $1" >> calls; }; replicate() { echo "replicate $1" >> calls; }; streams() { true; }; sync_list() { echo list >> calls; };'
        ' pitr_join() { echo "pitr $1" >> calls; }; vip() { echo "vip $HA_PEERS $*" >> calls; }; me_open() { :; };')


def _rejoin(tmp_path, there="abc", more="", name="itf-1"):
    (tmp_path / ".env").write_text("ITFACTORY_VIP=10.0.0.10\n")
    on = f'on() {{ echo "on $*" >> calls; case "$2" in remote-commit) echo {there};; esac; }};'
    return sh(SERVERS + PLAY + on + more + f" rejoin {name}", tmp_path), (tmp_path / "calls").read_text().splitlines() if (tmp_path / "calls").exists() else []


def test_the_old_primary_follows_again(tmp_path):
    r, calls = _rejoin(tmp_path)
    assert r.returncode == 0 and 'RESULT {"back": "itf-1"}' in r.stdout, r.stdout + r.stderr
    assert calls == ["on 10.0.0.11 remote-ping", "on 10.0.0.11 remote-commit", "on 10.0.0.11 remote-park", "secrets 10.0.0.11", "replicate 10.0.0.11",
                     "vip 10.0.0.11 10.0.0.10", "on 10.0.0.11 remote-vip 10.0.0.10 100 10.0.0.12", "list", "pitr 10.0.0.11", "on 10.0.0.11 remote-check"]
    assert "itf-1        10.0.0.11       replica" in sh("hajson list", tmp_path).stdout


def test_it_gets_the_newer_version_before_its_database_is_kept(tmp_path):
    """The script there must know remote-park: the code goes first, and the images are built after."""
    r, calls = _rejoin(tmp_path, there="older")
    assert r.returncode == 0, r.stderr
    assert calls.index("code 10.0.0.11") < calls.index("on 10.0.0.11 remote-park") < calls.index("replicate 10.0.0.11") < calls.index("on 10.0.0.11 remote-build")


def test_a_server_that_does_not_answer_changes_nothing(tmp_path):
    r, calls = _rejoin(tmp_path, more='on() { echo "on $*" >> calls; return 255; };')
    assert r.returncode == 1 and "start its VM, wait a minute, then try again. Nothing was changed." in r.stderr
    assert calls == ["on 10.0.0.11 remote-ping"]
    assert "itf-1        10.0.0.11       down" in sh("hajson list", tmp_path).stdout


def test_a_replica_that_was_away_too_long_is_copied_again(tmp_path):
    sh("hajson init itf-2 10.0.0.12 B; hajson add itf-1 10.0.0.11 A replica", tmp_path)
    r, calls = _rejoin(tmp_path)  # it follows
    assert r.returncode == 1 and "follows this server already" in r.stderr and calls == []
    r, calls = _rejoin(tmp_path, more='streams() { [ -e calls ] && grep -q "remote-vip" calls; };')
    assert r.returncode == 0 and "replicate 10.0.0.11" in calls, r.stderr


def test_one_that_never_left_is_not_brought_back(tmp_path):
    r, calls = _rejoin(tmp_path, name="itf-2")
    assert r.returncode == 1 and "does not wait to come back (primary)" in r.stderr and calls == []


@pytest.mark.parametrize(("recovery", "copy", "said"), [
    ("f", "echo 'Saved: /opt/it-factory/backups/it-factory-2026-12-19-043105.dump (812 bytes)'", "is kept there in /opt/it-factory/backups/aside-2026-12-19-043105.dump."),
    ("f", "echo 'No space left on device'; false", "could not be kept in a file: No space left on device"),
    ("t", "echo never; false", "follows another one already"),
    ("", "echo never; false", "does not start: nothing to keep"),
])
def test_the_database_of_before_is_kept_in_a_file(tmp_path, recovery, copy, said):
    r = sh(f'cd() {{ :; }}; sleep() {{ :; }}; r_in_recovery() {{ echo "{recovery}"; }}; bash() {{ {copy}; }}; mv() {{ echo "mv $*" >> calls; }}; r_park', tmp_path)
    assert r.returncode == 0 and said in r.stdout, r.stdout + r.stderr
    assert "compose stop app flows ztf" in (tmp_path / "docker.log").read_text()
    if "aside-" in said:
        assert (tmp_path / "calls").read_text() == "mv /opt/it-factory/backups/it-factory-2026-12-19-043105.dump /opt/it-factory/backups/aside-2026-12-19-043105.dump\n"


# ---------- what the page sees while a step runs

def test_a_step_shows_as_soon_as_it_starts(tmp_path):
    """Until 2.5e a step that started within a second of the one before showed only with its next line: at its end, for a backup of 40 seconds."""
    seen = tmp_path / "seen.json"
    up = updater(tmp_path, f"echo 'STEPS One|Two'\necho 'STEP 1 One'\necho words\necho 'STEP 2 Two'\nsleep 0.6\ncp {tmp_path}/updates/status/{JOB}.json {seen}\n",
                 request={"op": "remove", "args": ["itf-2"]})
    assert [x["state"] for x in json.loads(seen.read_text())["steps"]] == ["done", "run"]
    assert [x["state"] for x in json.loads((up / "status" / f"{JOB}.json").read_text())["steps"]] == ["done", "done"]
