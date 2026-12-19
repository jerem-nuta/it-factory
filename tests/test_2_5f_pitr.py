"""2.5f: Restore to any minute, the page side (scripts/pitr.sh itself runs for real in checks/2.5f/pitr_real.sh).

Maintenance admins only; the bucket is tried before anything; each action is a request for the updater of this server; the keys of the bucket
cross over as a one-shot file, and are sealed here; the break-glass file carries them."""

import datetime as dt
import json

import pytest
from itfactory import breakglass, config, replication
from itfactory.core import put_setting
from itfactory.net import Refused
from itfactory.routes import pitr
from test_2_3b_ha_page import box, finish, request  # noqa: F401

from conftest import audit as lines
from conftest import sql
from itfactory import db


def audit():
    """The lines of Activity, without the space of an empty detail."""
    return [x.strip() for x in lines()]


ON = {"on": True, "bucket": "it-factory-pitr", "endpoint": "objects.lab.test", "at": "2026-12-19T01:35:00Z", "state": "ok", "stored": 9_800_000_000,
      "from": "2026-11-19T01:40:00Z", "checked": {"at": "2026-12-13T02:10:00Z", "ok": True},
      "backups": [{"label": "20261213-013500F", "type": "full", "start": "2026-12-13T01:35:00Z", "stop": "2026-12-13T01:40:00Z", "size": 900, "stored": 300, "db": 1}]}
COPY = {"when": "2026-12-16T09:41:00Z", "at": "2026-12-19T08:00:00Z", "counts": {"account": 412, "element": 96, "demand": 31, "audit": 9001}}
BODY = {"endpoint": "https://objects.lab.test:9443/", "bucket": "it-factory-pitr", "access": "AKLAB", "secret": "lab-secret-key"}
ROUTES = (("get", "/api/pitr"), ("post", "/api/pitr/on"), ("post", "/api/pitr/off"), ("post", "/api/pitr/backup"), ("post", "/api/pitr/restore"), ("post", "/api/pitr/keep"),
          ("post", "/api/pitr/switch"), ("post", "/api/pitr/drop"), ("get", "/api/pitr/file/it-factory-minute-2026-12-16-094100.dump"))


class Bucket:
    """A bucket that answers; says is what it was made with."""
    made: list = []
    says = ""

    def __init__(self, endpoint, bucket, access, secret, region, cas):
        if Bucket.says == "no":
            raise Refused("Give the access key and the secret key.")
        Bucket.made.append((endpoint, bucket, access, secret, region))
        self.keys = []

    def put(self, key, data):
        if Bucket.says == "refused":
            raise Refused("The bucket refused: SignatureDoesNotMatch.")
        self.keys.append(key)

    def list(self, key):
        return [{"key": k} for k in self.keys if Bucket.says != "hidden"]

    def delete(self, key):
        self.keys.remove(key)


@pytest.fixture
def lab(box, monkeypatch):  # noqa: F811
    Bucket.made, Bucket.says = [], ""
    monkeypatch.setattr(pitr.s3, "Bucket", Bucket)
    box.hello(profiles=["builtin-db"], pitr={})
    return box


def secret_of(lab, job):
    return json.loads((lab.sec / f"{job}.s3").read_text())


def test_only_maintenance_admins(admin, user, lab):
    for b in (admin, user):
        for how, path in ROUTES:
            assert getattr(b, how)(path).status_code == 403, path


def test_turn_it_on(maint, lab):
    v = maint.get("/api/pitr").json()
    assert v["ready"] and not v["on"] and v["mode"] == "builtin" and v["cfg"]["hasSecret"] is False and v["last"] is None and set(v["now"]) == {"account", "element", "demand", "audit"}
    for says, word in (("no", "Give the access key"), ("refused", "SignatureDoesNotMatch"), ("hidden", "does not list it")):  # the bucket is tried first: nothing is asked
        Bucket.says = says
        r = maint.post("/api/pitr/on", json=BODY)
        assert r.status_code == 400 and word in r.json()["error"] and not list((lab.up / "requests").iterdir())
    Bucket.says = ""
    r = maint.post("/api/pitr/on", json=BODY)
    assert r.status_code == 200, r.text
    job = r.json()["id"]
    assert request(lab, job) == {"id": job, "action": "ha", "op": "pitr-on", "args": [], "by": "emergency@local"}
    s = secret_of(lab, job)
    assert {k: s[k] for k in ("endpoint", "port", "region", "bucket", "access", "secret")} == {"endpoint": "objects.lab.test", "port": "9443", "region": "us-east-1", "bucket": "it-factory-pitr",
                                                                                               "access": "AKLAB", "secret": "lab-secret-key"}
    assert len(s["pass"]) == 64 and set(s["pass"]) <= set("0123456789abcdef") and "BEGIN CERTIFICATE" in s["ca"]
    assert r.json()["running"] == {"id": job, "title": "Turn on Restore to any minute", "op": "pitr-on"} and r.json()["cfg"]["hasSecret"]
    for (row,) in sql("SELECT value::text FROM setting UNION ALL SELECT args::text FROM task"):
        assert "lab-secret-key" not in str(row) and s["pass"] not in str(row)  # sealed, never in the value
    assert maint.post("/api/pitr/on", json=BODY).status_code == 409  # one change at a time
    lab.hello(profiles=["builtin-db"], pitr=ON)
    finish(lab, job, result={"on": True})
    v = maint.get("/api/pitr").json()
    assert v["on"] and v["state"]["from"] == ON["from"] and v["last"]["op"] == "pitr-on" and v["last"]["state"] == "done" and v["running"] is None and set(v["archived"]) == {"at", "bad"}
    a = audit()
    assert "emergency@local Restore to any minute asked it-factory-pitr on https://objects.lab.test:9443" in a and sum("Restore to any minute turned on" in x for x in a) == 1
    assert not any("lab-secret-key" in x or s["pass"] in x for x in a)


def test_the_same_bucket_keeps_its_encryption_key(maint, lab):
    first = secret_of(lab, maint.post("/api/pitr/on", json=BODY).json()["id"])["pass"]
    for job in [p.stem for p in (lab.up / "requests").iterdir()]:
        finish(lab, job, state="failed", error="pgBackRest: no answer")
    again = maint.post("/api/pitr/on", json=BODY | {"secret": ""})  # empty: the one saved
    assert again.status_code == 200, again.text
    s = secret_of(lab, again.json()["id"])
    assert s["pass"] == first and s["secret"] == "lab-secret-key"
    finish(lab, again.json()["id"])
    other = secret_of(lab, maint.post("/api/pitr/on", json=BODY | {"bucket": "another-bucket"}).json()["id"])
    assert other["pass"] != first
    assert any("Restore to any minute not turned on" in x and "no answer" in x for x in audit())


def test_the_address_and_the_keys_of_the_export(maint, lab):
    assert "no address or no keys yet" in maint.post("/api/pitr/on", json={"export": True}).json()["error"]
    with db.session() as s:
        put_setting(s, "s3", replication.S3 | {"endpoint": "https://s3.lab.test", "bucket": "it-factory-exports", "access": "AKEXP"}, json.dumps({"secret": "exp-secret", "password": "x" * 12}))
        s.commit()
    r = maint.post("/api/pitr/on", json={"export": True})
    s = secret_of(lab, r.json()["id"])
    assert (s["endpoint"], s["port"], s["bucket"], s["access"], s["secret"]) == ("s3.lab.test", "443", "it-factory-pitr", "AKEXP", "exp-secret")


def test_your_own_postgresql(maint, lab):
    lab.hello(profiles=["flows"])
    v = maint.get("/api/pitr").json()
    assert not v["ready"] and v["mode"] == "external" and "your own PostgreSQL" in v["why"]
    assert maint.post("/api/pitr/on", json=BODY).status_code == 409 and maint.post("/api/pitr/backup", json={}).status_code == 409


def test_restore_a_minute_then_keep_switch_or_drop(maint, lab):
    assert "not on" in maint.post("/api/pitr/restore", json={"when": COPY["when"]}).json()["error"]
    lab.hello(profiles=["builtin-db"], pitr=ON | {"from": ""})
    assert "no backup" in maint.post("/api/pitr/restore", json={"when": COPY["when"]}).json()["error"]
    lab.hello(profiles=["builtin-db"], pitr=ON)
    ahead = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for when, word in (("2026-12-16 09:41", "to the second"), ("2026-02-31T10:00:00Z", "does not exist"), (ahead, "still to come"), ("2026-11-01T00:00:00Z", "before the oldest")):
        r = maint.post("/api/pitr/restore", json={"when": when})
        assert r.status_code == 400 and word in r.json()["error"], when
    for path in ("keep", "switch", "drop"):
        assert "no restored minute" in maint.post(f"/api/pitr/{path}", json={"confirm": "switch"}).json()["error"]
    job = maint.post("/api/pitr/restore", json={"when": COPY["when"]}).json()["id"]
    assert request(lab, job)["args"] == [COPY["when"]] and request(lab, job)["op"] == "pitr-restore"
    lab.hello(profiles=["builtin-db"], pitr=ON | {"copy": COPY})
    finish(lab, job, result={"restored": COPY["when"]})
    v = maint.get("/api/pitr").json()
    assert v["state"]["copy"]["counts"]["account"] == 412 and v["last"]["title"] == "Restore 2026-12-16 09:41:00 UTC beside the database"
    job = maint.post("/api/pitr/keep").json()["id"]
    assert request(lab, job)["op"] == "pitr-keep"
    finish(lab, job)
    assert "Type switch" in maint.post("/api/pitr/switch", json={"confirm": "yes"}).json()["error"]
    job = maint.post("/api/pitr/switch", json={"confirm": "Switch"}).json()["id"]
    assert request(lab, job)["op"] == "pitr-switch"
    finish(lab, job)
    job = maint.post("/api/pitr/drop").json()["id"]
    assert request(lab, job)["op"] == "pitr-drop"
    finish(lab, job)
    maint.get("/api/pitr")
    a = [x.split("emergency@local ", 1)[-1] for x in audit()]
    assert f"Minute restored, beside the database {COPY['when']}" in a and f"Switch to a restored minute asked {COPY['when']}" in a and any(x.startswith("Restored minute dropped") for x in a)


def test_after_a_switch_the_database_that_comes_says_it_once(maint, lab):
    sw = {"when": COPY["when"], "before": "backups/it-factory-2026-12-19-091500.dump", "at": "2026-12-19T08:15:30Z"}
    lab.hello(profiles=["builtin-db"], pitr=ON | {"switched": sw})
    for _ in range(2):
        maint.get("/api/pitr")
    assert [x for x in audit() if "Everyone on a restored minute" in x] == [f"emergency@local Everyone on a restored minute {COPY['when']} The database before is in {sw['before']} on the server"]


def test_back_up_now_and_turn_it_off(maint, lab):
    lab.hello(profiles=["builtin-db", "ha3"], pitr=ON)
    assert maint.get("/api/pitr").json()["mode"] == "patroni"
    job = maint.post("/api/pitr/backup", json={"kind": "full"}).json()["id"]
    assert request(lab, job)["args"] == ["full"]
    finish(lab, job)
    assert maint.post("/api/pitr/backup", json={"kind": "incr"}).status_code == 400
    assert "Type off" in maint.post("/api/pitr/off", json={}).json()["error"]
    job = maint.post("/api/pitr/off", json={"confirm": "off"}).json()["id"]
    assert request(lab, job)["op"] == "pitr-off"


def test_the_file_of_a_minute(maint, lab):
    name = "it-factory-minute-2026-12-16-094100.dump"
    assert maint.get(f"/api/pitr/file/{name}").status_code == 404
    (lab.up / "minutes").mkdir()
    (lab.up / "minutes" / name).write_bytes(b"PGDMP-of-that-minute")
    (lab.up / "minutes" / "other.txt").write_text("no")
    lab.hello(profiles=["builtin-db"], pitr=ON)
    assert [(f["name"], f["size"]) for f in maint.get("/api/pitr").json()["files"]] == [(name, 20)]
    r = maint.get(f"/api/pitr/file/{name}")
    assert r.content == b"PGDMP-of-that-minute" and name in r.headers["content-disposition"] and r.headers["cache-control"] == "no-store"
    assert maint.get("/api/pitr/file/other.txt").status_code == 404 and maint.get("/api/pitr/file/..%2Fupdater.json").status_code == 404
    assert any(f"Restored minute downloaded {name}" in x for x in audit())


def test_the_break_glass_file_has_the_bucket(maint, lab):
    with db.session() as s:
        assert breakglass._bucket(s) == (None, "")
    maint.post("/api/pitr/on", json=BODY)
    with db.session() as s:
        d, mark = breakglass._bucket(s)
        assert d["bucket"] == "it-factory-pitr" and d["secret"] == "lab-secret-key" and len(d["pass"]) == 64
        assert breakglass._stale(s, {"master": True}) and not breakglass._stale(s, {"master": True, "bucket": mark}) and not breakglass._stale(s, {"master": False})
    assert maint.get("/api/break-glass").json()["bucket"] is True
    assert "d.bucket.pass" in breakglass.SCRIPT and config.UPDATES_DIR


def test_check_sh_says_whether_the_changes_reach_the_bucket(maint, lab):
    from itfactory import __main__ as cli
    what = "the changes reach the bucket of Restore to any minute"

    def said():
        with db.session() as s:
            return {w: (st, why) for st, w, why in cli.ha_checks(s)}.get(what)
    assert said() is None  # it is off: nothing to say
    lab.hello(profiles=["builtin-db"], pitr=ON)
    assert said() == ("no", "none yet: Maintenance, Restore to any minute")  # the PostgreSQL of the tests archives nothing
