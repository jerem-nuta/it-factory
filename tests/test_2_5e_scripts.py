"""2.5e: what the scripts give IT Factory in a container of its own (docker compose run) is something that the image can run.

The image starts "python -m itfactory" (Dockerfile, ENTRYPOINT) and adds the words that come after the name of the service. From 2.3 to 2.5d three
commands repeated "python -m itfactory", which refuses "python" as a command. So with two servers a failover and Make it the primary stopped before
they changed anything, and so did the move to your own PostgreSQL. No server of the lab had a second one yet.
"""

import pathlib
import re
import subprocess
import sys

import pytest
import yaml

HERE = pathlib.Path(__file__).resolve().parent.parent
RUN = re.compile(r"docker compose run ([^|&;>\n]*)")


def runs():
    """Every docker compose run of IT Factory's image, in the scripts and in the guide: (file, options, words after app)."""
    for f in [*sorted((HERE / "scripts").glob("*.sh")), HERE / "DEPLOYMENT.md"]:
        for m in RUN.finditer(f.read_text()):
            options, word, rest = m.group(1).partition(" app")
            if word:
                yield f.name, options.split(), rest.split()


def commands() -> set[str]:
    """What python -m itfactory takes."""
    out = subprocess.run([sys.executable, "-m", "itfactory", "--help"], cwd=HERE, capture_output=True, text=True, check=True).stdout
    return set(re.findall(r"^ {4}([a-z][a-z0-9-]+)(?: |$)", out, re.M))


def test_the_image_starts_itfactory():
    assert 'ENTRYPOINT ["python", "-m", "itfactory"]' in (HERE / "Dockerfile").read_text()


def test_every_command_given_to_the_image_is_one_it_has():
    known, seen = commands(), list(runs())
    assert {"version-check", "use-database", "copy-database", "change-master-key"} <= known
    assert len(seen) >= 6, seen
    for f, options, words in seen:
        if "--entrypoint" in options:
            assert options[options.index("--entrypoint") + 1] == "sh" and words[0] == "-c", (f, words)
        elif words == ['"$@"']:  # 2.5f: app_once, which gives its own words: each one that calls it
            called = set(re.findall(r"app_once ([a-z][a-z-]+)", (HERE / "scripts" / f).read_text()))
            assert called == {"drill-marks", "drill-mark"} and called <= known, (f, called)
        else:
            assert words and words[0].strip("\"'") in known, f"{f}: docker compose run ... app {' '.join(words[:4])}: the image has no command {words[:1]}"


def test_every_service_of_the_image_gets_a_command_it_has():
    """The keeper of a read-only server (2.4b) had "python -m itfactory keeper" too: it never started, and no password could be opened there."""
    known, seen = commands(), {}
    for f in sorted(HERE.glob("docker-compose*.yml")):
        for name, x in (yaml.safe_load(f.read_text()).get("services") or {}).items():
            if "ITFACTORY_IMAGE" in str(x.get("image", "")):
                seen[f"{f.name} {name}"] = x
                assert not x.get("command") or x["command"][0] in known, (f.name, name, x["command"])
                # the health check of the image asks for the web page: a container without it has its own
                assert not x.get("command") or x.get("healthcheck", {}).get("test"), (f.name, name)
    assert {"docker-compose.yml app", "docker-compose.yml flows", "docker-compose.readonly.yml keeper"} <= set(seen)


@pytest.mark.parametrize("words", [["python", "-m", "itfactory", "version-check"], ["sh", "-c", "true"]])
def test_what_the_scripts_said_before_is_refused(words):
    r = subprocess.run([sys.executable, "-m", "itfactory", *words], cwd=HERE, capture_output=True, text=True)
    assert r.returncode == 2 and "invalid choice" in r.stderr


TWO = ('me_init() { :; }; need_root() { :; }; held() { [ ! -e moved ]; }; where() { echo "eth0 10.0.0.11 24"; }; git() { echo abc; }; sleep() { :; };'
       ' vip() { echo "vip $*" >> calls; }; hajson init itf-1 10.0.0.11 A; hajson add itf-2 10.0.0.12 B replica;')


def _primary(tmp_path, promote: str, follows: str):
    """Make itf-2 the primary, with two servers: docker and the other server stand in, and say what they were asked."""
    from test_2_3b_ha3 import sh
    (tmp_path / ".env").write_text("ITFACTORY_VIP=10.0.0.10\nDB_PASSWORD=x\n")
    (tmp_path / "ssh").mkdir(exist_ok=True)
    (tmp_path / "ssh" / "known_hosts").write_text("10.0.0.12 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIHostKeyOfItf2\n")
    (tmp_path / "bin").mkdir(exist_ok=True)
    (tmp_path / "bin" / "docker").write_text(f'#!/bin/sh\necho "docker $*" >> "{tmp_path}/calls"\ncase "$*" in *pg_stat_replication*) echo 0;; esac\n')
    (tmp_path / "bin" / "docker").chmod(0o755)
    on = ('on() { echo "on $*" >> calls; case "$2" in remote-commit) echo abc;; remote-promote) ' + promote + ";; remote-in-recovery) " + follows + ";; esac; };")
    return sh(TWO + on + " primary itf-2", tmp_path)


def test_a_server_that_does_not_take_over_gives_the_work_back(tmp_path):
    r = _primary(tmp_path, "echo 'Install on this server the same version'; return 1", "echo t")
    calls = (tmp_path / "calls").read_text().splitlines()
    assert r.returncode == 1 and "itf-2 did not take over: IT Factory started again here, and itf-2 still follows." in r.stderr, r.stderr
    assert calls.index("docker compose stop app flows ztf") < calls.index("on 10.0.0.12 remote-promote") < calls.index("docker compose up -d")
    assert "vip" not in " ".join(calls)


@pytest.mark.parametrize("follows", ["echo f", "return 255"])
def test_never_two_databases_that_take_changes(tmp_path, follows):
    """It takes changes already, or it does not answer any more: IT Factory must not start again here."""
    r = _primary(tmp_path, "return 1", follows)
    calls = (tmp_path / "calls").read_text().splitlines()
    assert r.returncode == 1 and "IT Factory stays stopped here" in r.stderr, r.stderr
    assert "docker compose up -d" not in calls
