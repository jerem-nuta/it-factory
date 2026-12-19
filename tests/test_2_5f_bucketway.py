"""2.5f: the database has one way out, to the bucket of Restore to any minute, and to nothing else.

Its network has none (docker-compose.yml), on purpose. On real containers pgBackRest could not reach Nutanix Objects from there (19 December): a
relay of IT Factory takes its connections to the bucket (itfactory/bucketway.py), on a network that scripts/pitr.sh writes in a file of Compose."""

import asyncio
import json
import os
import pathlib
import subprocess

import pytest
import yaml

from itfactory import bucketway

HERE = pathlib.Path(__file__).resolve().parent.parent
REPO = "ENDPOINT=objects.lab.test\nPORT=9443\nREGION=us-east-1\nBUCKET=it-factory-pitr\nACCESS=AKLAB\nSECRET=s\nPASS=" + "a" * 64 + "\n"


async def through(what: bytes, answer) -> tuple[bytes, list]:
    """What a client of the relay gets for what it says, and what the bucket heard. The relay is on 127.0.0.2, the bucket on 127.0.0.1, same port."""
    heard = []

    async def bucket(r, w):
        heard.append(await r.read())  # until the client has said everything: its end goes through too
        w.write(answer)
        await w.drain()
        w.close()
    far = await asyncio.start_server(bucket, "127.0.0.1", 0)
    port = far.sockets[0].getsockname()[1]
    near = await bucketway.serve("127.0.0.1", port, "127.0.0.2")
    async with far, near:
        r, w = await asyncio.open_connection("127.0.0.2", port)
        w.write(what)
        w.write_eof()
        got = await asyncio.wait_for(r.read(), 20)
        w.close()
    return got, heard


def test_the_bytes_go_both_ways():
    up, down = os.urandom(3_000_000), os.urandom(5_000_000)
    got, heard = asyncio.run(through(up, down))
    assert got == down and heard == [up]


def test_a_bucket_that_does_not_answer_is_said_once(capsys):
    async def nobody():
        s = await asyncio.start_server(lambda r, w: w.close(), "127.0.0.1", 0)
        port = s.sockets[0].getsockname()[1]
        s.close()
        await s.wait_closed()
        near = await bucketway.serve("127.0.0.1", port, "127.0.0.2")
        async with near:
            for _ in range(3):
                r, w = await asyncio.open_connection("127.0.0.2", port)
                assert await asyncio.wait_for(r.read(), 10) == b""  # closed at once: pgBackRest says so, and tries again
                w.close()
        return port
    bucketway._said.clear()
    port = asyncio.run(nobody())
    said = capsys.readouterr().err.splitlines()
    assert len(said) == 1 and said[0].startswith(f"The bucket does not answer: 127.0.0.1:{port}")


@pytest.fixture
def box(tmp_path):
    """A folder of IT Factory with the functions of scripts/pitr.sh, and a docker that writes down what it is asked."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "ha.sh").write_text((HERE / "scripts" / "ha.sh").read_text())
    (tmp_path / "scripts" / "pitr.sh").write_text((HERE / "scripts" / "pitr.sh").read_text().split('\ncase "${1:-}" in')[0] + '\neval "$RUN"\n')
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "docker").write_text('#!/bin/bash\necho "$*" >> "$CALLS"\n')
    (tmp_path / "bin" / "docker").chmod(0o755)
    (tmp_path / ".env").write_text("COMPOSE_PROFILES=builtin-db,flows\nDB_PASSWORD=x\n")
    (tmp_path / "repo.env").write_text(REPO)

    def run(what: str) -> str:
        env = {"PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "CALLS": str(tmp_path / "calls"), "RUN": what, "PITR_REPO": str(tmp_path / "repo.env"),
               "PITR_WAY": str(tmp_path / "way.yml"), "PITR_STATUS": str(tmp_path / "pitr.json"), "PITR_DIR": str(tmp_path / "pb"), "PITR_PG_UID": str(os.getuid())}
        r = subprocess.run(["/bin/bash", "scripts/pitr.sh"], cwd=tmp_path, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return r.stdout
    run.at = tmp_path
    run.calls = lambda: (tmp_path / "calls").read_text().splitlines() if (tmp_path / "calls").exists() else []
    return run


def listed(box) -> list[str]:
    return [x for x in (box.at / ".env").read_text().splitlines() if x.startswith("COMPOSE_FILE")]


def test_the_relay_has_nothing_and_leads_to_the_bucket_only(box):
    box("way_out; way_out")
    way = str(box.at / "way.yml")
    assert listed(box) == [f"COMPOSE_FILE=docker-compose.yml:{way}"]  # once, after the file of the code
    d = yaml.safe_load((box.at / "way.yml").read_text())
    b, db = d["services"]["bucket"], d["services"]["db"]
    assert b["environment"] == {"BUCKET_HOST": "objects.lab.test", "BUCKET_PORT": "9443"}
    assert not set(b) & {"volumes", "ports", "secrets", "env_file", "privileged"} and b["read_only"] is True and b["cap_drop"] == ["ALL"] and b["profiles"] == ["builtin-db"]
    assert db["extra_hosts"] == ["objects.lab.test:" + b["networks"]["bucket"]["ipv4_address"]] and db["networks"] == ["database", "bucket"]
    assert d["networks"]["bucket"]["internal"] is True and "default" in b["networks"]
    compose = yaml.safe_load((HERE / "docker-compose.yml").read_text())
    assert compose["services"]["db"]["networks"] == ["database"] and compose["networks"]["database"]["internal"] is True  # without Restore to any minute: no way out at all
    assert b["image"] == compose["services"]["app"]["image"]


def test_it_goes_with_restore_to_any_minute(box):
    (box.at / ".env").write_text("COMPOSE_PROFILES=builtin-db\nCOMPOSE_FILE=docker-compose.yml:/etc/it-factory/compose-replication.yml\n")
    box("way_out")
    assert listed(box) == [f"COMPOSE_FILE=docker-compose.yml:/etc/it-factory/compose-replication.yml:{box.at / 'way.yml'}"]
    box("way_off")
    assert listed(box) == ["COMPOSE_FILE=docker-compose.yml:/etc/it-factory/compose-replication.yml"] and not (box.at / "way.yml").exists()
    calls = box.calls()
    assert "compose --profile builtin-db rm -sf bucket" in calls and "compose up -d db" in calls and "network rm it-factory_bucket" in calls


def test_a_server_that_is_removed_keeps_no_key_of_the_bucket(box):
    """On real servers (19 December) itf-2 kept the keys of the bucket, its relay and its nightly backup after Remove."""
    box("way_out; conf_write")
    for f in ("repo.env", "way.yml", "pb/pgbackrest.conf"):
        assert (box.at / f).exists(), f
    (box.at / "calls").unlink(missing_ok=True)
    box("off_here leave")
    for f in ("repo.env", "way.yml", "pb/pgbackrest.conf"):
        assert not (box.at / f).exists(), f
    assert "compose --profile builtin-db rm -sf db" in box.calls() and not [x for x in box.calls() if " up " in x]  # its database stops, and does not start again
    assert listed(box) == ["COMPOSE_FILE=docker-compose.yml"] and json.loads((box.at / "pitr.json").read_text()) == {"on": False}
    (box.at / "repo.env").write_text(REPO)
    (box.at / "calls").unlink(missing_ok=True)
    leave = (HERE / "scripts" / "ha.sh").read_text().split("\nr_leave() {")[1].split("\n}\n")[0].replace("/opt/it-factory", str(box.at))
    (box.at / "scripts" / "pitr.sh").write_text('echo "pitr $*" >> "$CALLS"\n')
    env = {"PATH": f"{box.at / 'bin'}:{os.environ['PATH']}", "CALLS": str(box.at / "calls"), "PITR_REPO": str(box.at / "repo.env")}
    r = subprocess.run(["/bin/bash", "-c", "set -euo pipefail\nr_leave() {" + leave + "\n}\nr_leave"], cwd=box.at, env=env, capture_output=True, text=True)
    assert r.returncode == 0 and "left IT Factory" in r.stdout, r.stderr
    assert box.calls() == ["pitr remote-pitr-leave", "compose down"]


def test_three_servers_do_not_need_it(box):
    """PostgreSQL is on the network of its server then: Add two servers takes the relay out."""
    box("way_out")
    (box.at / ".env").write_text((box.at / ".env").read_text().replace("builtin-db", "ha3"))
    box("conf_write")
    assert not (box.at / "way.yml").exists() and listed(box) == ["COMPOSE_FILE=docker-compose.yml"] and "compose up -d db" not in box.calls()
    assert "repo1-s3-endpoint=objects.lab.test" in (box.at / "pb" / "pgbackrest.conf").read_text()


def test_patroni_restarts_once_each_server_has_seen_the_new_setting(box):
    """On real servers (19 December): a restart asked two seconds after the new setting restarted nothing, and Add two servers left Restore to any minute
    without its first backup. Patroni reads a new setting every 10 seconds, then says "Pending restart"."""
    (box.at / ".env").write_text("COMPOSE_PROFILES=ha3\n")
    members = [{"Member": f"itf-{i}", "Role": r, "State": s} for i, r, s in ((1, "Leader", "running"), (2, "Sync Standby", "streaming"), (3, "Replica", "stopped"))]

    def seen(*names):
        return json.dumps([m | ({"Pending restart": "*"} if m["Member"] in names else {}) for m in members])
    for i, x in enumerate([seen(), seen("itf-2"), seen("itf-1", "itf-2"), seen()]):
        (box.at / f"list{i}").write_text(x)
    (box.at / "bin" / "docker").write_text(f"""#!/bin/bash
echo "$*" >> "$CALLS"
n=$(grep -c 'patronictl list' "$CALLS"); r=$(grep -c 'patronictl restart' "$CALLS")
case "$*" in
  *"patronictl list"*) cat {box.at}/list$(( n > 4 ? 3 : n - 1 ));;
  *"show archive_mode"*) [ "$r" = 0 ] && echo off || echo on;;
  *"select 1"*) echo 1;;
esac
""")
    (box.at / "bin" / "sleep").write_text("#!/bin/sh\n")
    (box.at / "bin" / "sleep").chmod(0o755)
    assert box("pl_restart archive_mode on && echo done").strip() == "done"
    calls = [x for x in box.calls() if "patronictl" in x]
    at = next(i for i, x in enumerate(calls) if "restart" in x)
    assert at == 3 and calls[at].endswith("--force --pending"), calls  # not at the first look, nor when one of the two that run has seen it
    (box.at / "calls").write_text("compose --profile ha3 exec -T pg patronictl restart x\n")
    assert box("pl_restart archive_mode on && echo done").strip() == "done"
    assert len([x for x in box.calls() if "patronictl restart" in x]) == 1  # it was so already: no second restart


def test_the_restored_minute_has_the_same_way(box):
    assert box('way_args; echo "${WAY_ARGS[*]}"').strip() == ""
    box("way_out")
    assert box('way_args; echo "${WAY_ARGS[*]}"').strip() == "--network it-factory_bucket --add-host objects.lab.test:198.18.76.2"
    (box.at / ".env").write_text("COMPOSE_PROFILES=ha3\n")  # three servers: as PostgreSQL under Patroni, which found the bucket where a bridge did not (19 December)
    (box.at / "way.yml").unlink()
    assert box('way_args; echo "${WAY_ARGS[*]}"').strip() == "--network host"


@pytest.mark.parametrize(("says", "ok", "bad"), [
    ("", True, []),  # 2.50 has no word when all is right
    ("stanza: it-factory\nstatus: ok\n", True, []),
    ("stanza: it-factory\nstatus: error\n  backup: 20261219-062822F, status: invalid, total files checked: 966, total valid files: 965\n    checksum invalid: 1\n"
     "  backup: 20261220-013500F, status: valid, total files checked: 966, total valid files: 966\n", False, ["20261219-062822F"]),
    ("ERROR: [055]: unable to load info file\n", False, [])])
def test_a_damaged_file_of_the_bucket_is_said(box, says, ok, bad):
    """Tried with pgBackRest 2.50 on 19 December: verify ends with 0 even when a file is damaged or gone. Its words say it."""
    (box.at / "says").write_text(says)
    (box.at / "bin" / "docker").write_text(f'#!/bin/bash\necho "$*" >> "$CALLS"\ncat {box.at}/says\n')
    d = json.loads(box("bucket_read"))
    assert (d["ok"], d["bad"]) == (ok, bad) and d["at"].endswith("Z")
    assert any("pgbackrest --stanza=it-factory verify --output=text" in x for x in box.calls())


def test_an_address_is_not_a_name(maint, tmp_path, monkeypatch):
    from itfactory.routes import pitr
    monkeypatch.setattr(pitr, "mode", lambda: "builtin")
    r = maint.post("/api/pitr/on", json={"endpoint": "https://10.68.40.90:443", "bucket": "it-factory-pitr", "access": "AK", "secret": "SK"})
    assert r.status_code == 400 and "Give the name of Nutanix Objects" in r.json()["error"]
