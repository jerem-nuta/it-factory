"""2.3b: three servers (scenario 3), on the server side.

What scripts/ha.sh writes for etcd and Patroni, the address of the database, and how a server joins, leaves or goes back,
with stand-ins for Docker and SSH. The same functions run against real etcd 3.6 and Patroni 4.1 in
checks/2.3b/ha3_cluster.sh (Add two servers, a switchover, a lost leader, Remove and Add again), which needs no Docker.
"""

import json
import os
import shutil
import subprocess
import sys

import pytest
from sqlalchemy import event

from itfactory import db

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HA = os.path.join(HERE, "scripts", "ha.sh")
BASH, OPENSSL = shutil.which("bash") or "/bin/bash", shutil.which("openssl") or "/usr/bin/openssl"
FP = "SHA256:" + "q8Jm1Z0tYbZx7cL0dPj3h3Vt5n0QeYkqf9oR2uWlS1c"
needs_openssl = pytest.mark.skipif(not shutil.which("openssl"), reason="needs openssl")


def sh(script: str, tmp_path, **env) -> subprocess.CompletedProcess:
    """Source ha.sh for its functions, in tmp_path (its .env, the servers' files); a stand-in docker logs its calls."""
    bin_ = tmp_path / "bin"
    bin_.mkdir(exist_ok=True)
    if not (bin_ / "docker").exists():  # a test may give its own
        (bin_ / "docker").write_text(f'#!/bin/sh\necho "$*" >> "{tmp_path}/docker.log"\n')
        (bin_ / "docker").chmod(0o755)
    e = {**os.environ, "HA_LIB": "1", "HA_SSHDIR": str(tmp_path / "ssh"), "HA_JSON": str(tmp_path / "ha.json"), "HA_SECRETS": str(tmp_path),
         "HA_DIR": str(tmp_path / "ha"), "HA_PUBLIC": str(tmp_path / "pub"), "PATH": f"{bin_}:{os.environ['PATH']}", **env}
    return subprocess.run([BASH, "-c", f'source "{HA}"; cd "{tmp_path}"; PGGID=$(id -g); {script}'], env=e, capture_output=True, text=True, stdin=subprocess.DEVNULL)


def test_the_settings_of_etcd_name_every_member_with_tls_both_ways(tmp_path):
    r = sh("ha_etcd_conf itf-2 10.0.0.12 new itf-1=10.0.0.11 itf-2=10.0.0.12 itf-3=10.0.0.13", tmp_path)
    lines = r.stdout.splitlines()
    for want in ("name: itf-2", "listen-peer-urls: https://10.0.0.12:2380", "listen-client-urls: https://10.0.0.12:2379", "initial-cluster-state: new",
                 "initial-cluster: itf-1=https://10.0.0.11:2380,itf-2=https://10.0.0.12:2380,itf-3=https://10.0.0.13:2380", "data-dir: /var/lib/etcd/data"):
        assert want in lines, (want, r.stdout)
    for part in ("client-transport-security:", "peer-transport-security:"):  # a certificate both ways, for clients and members
        i = lines.index(part)
        assert lines[i + 1:i + 5] == ["  cert-file: /etc/it-factory-ha/server.crt", "  key-file: /etc/it-factory-ha/server.key",
                                      "  trusted-ca-file: /etc/it-factory-ha/ca.crt", "  client-cert-auth: true"]
    assert "http://" not in r.stdout


def test_the_settings_of_patroni(tmp_path):
    (tmp_path / "ha").mkdir()
    (tmp_path / "ha" / "passwords").write_text("PG_SUPER=s1s1\nPG_REPL=r1r1\n")
    r = sh("ha_patroni_conf itf-2 10.0.0.12 2 10.0.0.11 10.0.0.12 10.0.0.13", tmp_path)
    t = r.stdout
    for want in ("scope: it-factory\n", "name: itf-2\n", "  listen: 10.0.0.12:8008\n", "  verify_client: required\n", "  hosts: 10.0.0.11:2379,10.0.0.12:2379,10.0.0.13:2379\n",
                 "  protocol: https\n", "    synchronous_mode: true\n", "      use_pg_rewind: true\n", "  listen: 10.0.0.12:5432\n", "    ssl: \"on\"\n",
                 "      password: \"s1s1\"\n      sslmode: verify-ca\n", "      username: replicator\n      password: \"r1r1\"\n      sslmode: verify-ca\n",
                 "  failover_priority: 2\n", "  nofailover: false\n"):
        assert want in t, (want, t)
    hba = [line.strip() for line in t.split("  pg_hba:\n")[1].split("tags:")[0].strip().splitlines()]
    assert hba == ["- local all all trust",
                   "- hostssl replication replicator 10.0.0.11/32 scram-sha-256", "- hostssl all postgres 10.0.0.11/32 scram-sha-256",
                   "- hostssl replication replicator 10.0.0.12/32 scram-sha-256", "- hostssl all postgres 10.0.0.12/32 scram-sha-256",
                   "- hostssl replication replicator 10.0.0.13/32 scram-sha-256", "- hostssl all postgres 10.0.0.13/32 scram-sha-256",
                   "- hostssl itfactory itfactory samenet scram-sha-256"]  # TLS only; the servers' accounts only from the servers


@needs_openssl
def test_the_certificates_of_the_servers_pass_strict_checks(tmp_path):
    """Python 3.13 (Patroni's) verifies strictly: a CA without its key usage, or a certificate without key identifiers, is refused."""
    r = sh(f"ha_ca && ha_issue itf-2 10.0.0.12 {tmp_path} && ha_ca", tmp_path)
    assert r.returncode == 0, r.stderr
    ca, crt = tmp_path / "ha" / "ca.crt", tmp_path / "server.crt"
    v = subprocess.run([OPENSSL, "verify", "-x509_strict", "-CAfile", str(ca), str(crt)], capture_output=True, text=True)
    assert v.returncode == 0, v.stdout + v.stderr
    ext = subprocess.run([OPENSSL, "x509", "-in", str(ca), "-noout", "-ext", "keyUsage,basicConstraints"], capture_output=True, text=True).stdout
    assert "Certificate Sign" in ext and "critical" in ext and "CA:TRUE" in ext
    san = subprocess.run([OPENSSL, "x509", "-in", str(crt), "-noout", "-ext", "subjectAltName,extendedKeyUsage"], capture_output=True, text=True).stdout
    assert "IP Address:10.0.0.12, DNS:itf-2" in san and "TLS Web Server Authentication, TLS Web Client Authentication" in san
    assert oct((tmp_path / "ha" / "ca.key").stat().st_mode)[-3:] == "600" and oct((tmp_path / "server.key").stat().st_mode)[-3:] == "600"
    assert not (tmp_path / "ha" / "ca.cnf").exists()
    pw = (tmp_path / "ha" / "passwords").read_text()  # made once: the second ha_ca kept them
    assert pw.count("PG_SUPER=") == 1 and len(pw.split("PG_REPL=")[1].strip()) == 48


def test_the_address_of_the_database_tries_each_server(tmp_path):
    (tmp_path / ".env").write_text("DB_PASSWORD=abc123\n")
    r = sh('dsn 10.0.0.11 10.0.0.12 10.0.0.13; set_env DATABASE_URL "$(dsn 10.0.0.11 10.0.0.12)"; set_env DATABASE_URL "$(dsn 10.0.0.11 10.0.0.12 10.0.0.13)"; get DATABASE_URL', tmp_path)
    one, kept = r.stdout.splitlines()
    assert one == ("postgresql://itfactory:abc123@/itfactory?host=10.0.0.11:5432&host=10.0.0.12:5432&host=10.0.0.13:5432&target_session_attrs=read-write"
                   "&sslmode=verify-ca&sslrootcert=/run/secrets/ha/ca.crt&connect_timeout=4&keepalives_idle=10&keepalives_interval=5&keepalives_count=3"
                   "&tcp_user_timeout=20000")
    assert kept == one  # set_env keeps it whole when it changes (& and the rest)


def test_the_address_of_three_servers_keeps_its_own_connect_timeout():
    """make_engine gives 8 s to a server, unless the address says how long (4 s for each of three servers)."""
    for url, want in (("postgresql://u:p@/d?host=10.0.0.11:5432&host=10.0.0.12:5432&target_session_attrs=read-write&connect_timeout=4", "4"),
                      ("postgresql://u:p@10.0.0.11/d", "8")):
        seen = {}
        e = db.make_engine(url)

        @event.listens_for(e, "do_connect")
        def grab(dialect, rec, cargs, cparams, seen=seen):
            seen.update(cparams)
            raise RuntimeError("not connected")

        with pytest.raises(Exception, match="not connected"):
            e.connect()
        assert str(seen["connect_timeout"]) == want, seen
        assert seen.get("target_session_attrs", "read-write") == "read-write"


def test_fresh_volumes_never_where_postgresql_takes_changes(tmp_path):
    r = sh("pg_exec() { echo f; }; ha_fresh", tmp_path)
    assert r.returncode == 1 and "PostgreSQL takes changes" in r.stderr and not (tmp_path / "docker.log").exists()
    for answer in ("echo t", "return 1"):  # a replica, or PostgreSQL not running
        (tmp_path / "docker.log").unlink(missing_ok=True)
        r = sh(f"pg_exec() {{ {answer}; }}; ha_fresh", tmp_path)
        assert r.returncode == 0, r.stderr
        assert (tmp_path / "docker.log").read_text().splitlines() == ["compose --profile ha3 rm -sf pg etcd", "volume rm -f it-factory_pg18 it-factory_etcd"]


def test_going_back_leaves_it_factory_on_its_own_database(tmp_path):
    (tmp_path / ".env").write_text("COMPOSE_PROFILES=ha3\nDATABASE_URL=postgresql://itfactory:x@/itfactory?host=10.0.0.11:5432&host=10.0.0.12:5432\nOTHER=1\n")
    r = sh('dc() { echo "dc $*" >> calls; }; on() { echo "on $*" >> calls; }; HA_OLD_PROFILES=builtin-db,flows; HA_OTHERS=(10.0.0.12 10.0.0.13);'
           ' back_one "The copy of the database failed."', tmp_path)
    assert r.returncode == 1 and r.stderr.startswith("The copy of the database failed. IT Factory runs again on its own database here")
    assert (tmp_path / ".env").read_text() == "COMPOSE_PROFILES=builtin-db,flows\nOTHER=1\n"
    assert (tmp_path / "calls").read_text().splitlines() == ["dc stop pg", "on 10.0.0.12 remote-ha-stop", "on 10.0.0.13 remote-ha-stop"]
    assert (tmp_path / "docker.log").read_text().splitlines() == ["compose up -d"]


def test_the_failover_order_follows_the_list(tmp_path):
    r = sh("hajson init itf-1 10.0.0.11 A; hajson add itf-2 10.0.0.12 B replica; hajson add itf-3 10.0.0.13 C replica; echo $(prio_of itf-1) $(prio_of itf-2) $(prio_of itf-3);"
           " hajson drop itf-2; hajson add itf-2 10.0.0.12 B joining; echo $(prio_of itf-1) $(prio_of itf-3) $(prio_of itf-2); hajson members", tmp_path)
    assert r.stdout.splitlines() == ["3 2 1", "3 2 1", "itf-1=10.0.0.11 itf-3=10.0.0.13 itf-2=10.0.0.12"]


def test_a_server_takes_only_the_settings_of_patroni(tmp_path):
    (tmp_path / "ha").mkdir()
    r = sh("echo 'scope: other' | base64 | r_ha_conf", tmp_path)
    assert r.returncode == 1 and "Not the settings of Patroni." in r.stderr and not (tmp_path / "ha" / "patroni.yml").exists()
    r = sh("printf 'scope: it-factory\\nname: itf-2\\n' | base64 | r_ha_conf && cat ha/patroni.yml", tmp_path)
    assert r.returncode == 0 and r.stdout == "scope: it-factory\nname: itf-2\n"
    assert oct((tmp_path / "ha" / "patroni.yml").stat().st_mode)[-3:] == "640"


@needs_openssl
def test_a_server_that_does_not_join_etcd_is_taken_out_again(tmp_path):
    """add_ha3: the new member is added to etcd only once its volumes are empty, just before it starts, and taken out when it does not answer."""
    stubs = ('me_init() { :; }; pin() { :; }; bootstrap() { :; }; send_code() { :; }; send_secrets() { :; }; ha_firewall() { :; };'
             ' where() { echo "eth0 10.0.0.11 24"; }; etcd_ok() { return 1; };'
             ' on() { echo "on $1 $2" >> calls; [ "$2" != remote-ha-files ] || cat > /dev/null; };'
             ' etcd_exec() { echo "etcd ${*:2}" >> calls; [ "$3" != list ] || echo "8e9e05c52164694d, unstarted, itf-3, https://10.0.0.13:2380, , false"; };')
    (tmp_path / ".env").write_text("ITFACTORY_VIP=10.0.0.10\n")
    r = sh(stubs + " hajson init itf-1 10.0.0.11 A; hajson add itf-2 10.0.0.12 B replica; ha_ca; add_ha3 10.0.0.13 itf-3 C " + FP, tmp_path)
    assert r.returncode == 1 and "etcd does not answer with itf-3, so it was taken out of etcd again" in r.stderr
    calls = (tmp_path / "calls").read_text().splitlines()
    want = ["on 10.0.0.13 remote-ha-files", "on 10.0.0.13 remote-ha-build", "on 10.0.0.13 remote-ha-fresh", "etcd member add itf-3 --peer-urls=https://10.0.0.13:2380",
            "on 10.0.0.13 remote-etcd-up", "etcd member list", "etcd member remove 8e9e05c52164694d", "on 10.0.0.13 remote-ha-stop"]
    assert [c for c in calls if c in want] == want, calls  # in that order, with nothing of etcd before the volumes are empty


def test_add_two_starts_the_three_from_empty_volumes():
    text = open(HA).read()
    two = text.split("\nadd_two() {")[1].split("\n}\n")[0]
    assert two.index('on "$ip3" remote-ha-build') < two.index("ha_fresh") < two.index('on "$ip2" remote-ha-fresh') < two.index("dc up -d etcd")
    assert "remote-ha-fresh) r_ha_fresh;;" in text


def test_a_second_try_of_add_two_takes_the_servers_the_first_one_left(tmp_path):
    """After a first try went back, its two servers are still listed as joining: the same two may be added again, nothing else."""
    (tmp_path / "ssh").mkdir()
    (tmp_path / "ssh" / "it-factory-servers").write_text("key")
    (tmp_path / ".env").write_text("COMPOSE_PROFILES=builtin-db\nITFACTORY_VIP=10.0.0.10\n")
    stubs = 'me_init() { :; }; where() { echo "eth0 10.0.0.11 24"; }; pin() { echo "PINNED $1"; exit 0; };'
    base = "hajson init itf-1 10.0.0.11 A; hajson add itf-2 10.0.0.12 B joining; hajson add itf-3 10.0.0.13 C joining;"
    (tmp_path / "j.pw").write_text("pw")
    r = sh(stubs + base + f" add_two 10.0.0.12 itf-2 B {FP} 10.0.0.13 itf-3 C {FP}", tmp_path, HA_JOB="j")
    assert "PINNED 10.0.0.12" in r.stdout, r.stderr  # it goes on to step 1
    r = sh(stubs + base + f" add_two 10.0.0.12 itf-2 B {FP} 10.0.0.14 itf-4 D {FP}", tmp_path, HA_JOB="j")
    assert r.returncode == 1 and "Add two servers starts from one server" in r.stderr  # itf-3 is not one of these two
    r = sh(stubs + "hajson init itf-1 10.0.0.11 A; hajson add itf-2 10.0.0.12 B replica;" + f" add_two 10.0.0.12 itf-2 B {FP} 10.0.0.13 itf-3 C {FP}", tmp_path, HA_JOB="j")
    assert r.returncode == 1 and "Add two servers starts from one server" in r.stderr  # a real replica: remove it first


def test_a_server_the_key_opens_already_needs_no_password(tmp_path):
    (tmp_path / "ssh").mkdir()
    r = sh('on() { echo "on $*"; }; ssh() { echo "ssh used" >&2; return 1; }; bootstrap 10.0.0.12', tmp_path, HA_JOB="none")
    assert r.returncode == 0 and "The servers' key opens 10.0.0.12 already: its password is not needed." in r.stdout and "ssh used" not in r.stderr
    (tmp_path / "j.pw").write_text("pw")
    (tmp_path / "ssh" / "it-factory-servers.pub").write_text("ssh-ed25519 AAAA it-factory-servers\n")
    r = sh('on() { return 1; }; ssh() { echo "ssh used" >&2; return 1; }; setsid() { shift; "$@"; }; bootstrap 10.0.0.12', tmp_path, HA_JOB="j")
    assert r.returncode == 1 and "refused sysadmin with this password" in r.stderr and "ssh used" in r.stderr


def test_backup_and_restore_give_pg_dump_the_address_in_its_own_form(tmp_path):
    """SQLAlchemy takes ?host=ip:port&host=ip:port; libpq (pg_dump, psql) takes ip:port,ip:port. The password never goes in it."""
    (tmp_path / ".env").write_text("DATABASE_URL=postgresql://itfactory:pw9@/itfactory?host=10.0.0.11:5432&host=10.0.0.12:5432&host=10.0.0.13:5432"
                                   "&target_session_attrs=read-write&sslmode=verify-ca&sslrootcert=/run/secrets/ha/ca.crt&connect_timeout=4\n")
    for script in ("backup.sh", "restore.sh"):
        path = os.path.join(HERE, "scripts", script)
        r = subprocess.run([BASH, "-c", f'source <(sed -n "/^env_of()/p;/^libpq_url()/,/^}}/p" "{path}"); libpq_url'], cwd=tmp_path, capture_output=True, text=True)
        assert r.stdout == ("postgresql://itfactory@10.0.0.11:5432,10.0.0.12:5432,10.0.0.13:5432/itfactory?target_session_attrs=read-write&sslmode=verify-ca"
                            "&sslrootcert=/etc/it-factory-ha/ca.crt&connect_timeout=4"), (script, r.stderr)


def test_the_others_are_every_server_but_this_one_and_those_joining(tmp_path):
    (tmp_path / ".env").write_text("ITFACTORY_VIP=10.0.0.10\n")
    r = sh('where() { echo "eth0 10.0.0.11 24"; }; hajson init itf-1 10.0.0.11 A; hajson add itf-2 10.0.0.12 B replica; hajson add itf-3 10.0.0.13 C joining;'
           ' list_others; rm ha.json; list_others; echo end', tmp_path)
    assert r.stdout == "itf-2 10.0.0.12\nend\n", r.stderr


def test_a_server_that_does_not_start_the_new_version_goes_back_to_its_own(tmp_path):
    prev = "a" * 40
    stubs = (f'send_code() {{ echo "send $*" >> calls; }}; on() {{ echo "on ${{*:2}}" >> calls; case "$2" in remote-commit) echo {prev};;'
             ' remote-up) [ "$3" != "$BAD" ] || return 1;; esac; }; hajson init itf-1 10.0.0.11 A; hajson add itf-2 10.0.0.12 B replica;')
    r = sh(stubs + " update_one 10.0.0.12 2.3b", tmp_path, BAD="none")
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "calls").read_text().splitlines() == ["on remote-commit", "send 10.0.0.12", "on remote-build", "on remote-up 2.3b"]
    (tmp_path / "calls").unlink()
    r = sh(stubs + " update_one 10.0.0.12 2.3b", tmp_path, BAD="2.3b")
    assert r.returncode == 1 and "itf-2 did not start 2.3b, so it went back to its own version" in r.stderr
    assert (tmp_path / "calls").read_text().splitlines()[4:] == [f"send 10.0.0.12 {prev}", "on remote-build", "on remote-up "]
    r = sh("update_one 10.0.0.12 'two'", tmp_path)
    assert r.returncode == 1 and "Not an address or a version." in r.stderr


DSN = "postgresql://itfactory:Pg-Secret-9@pg-lab.emeagso2026.local:5432/itfactory?sslmode=verify-full&sslrootcert=%2Fdata%2Fca-bundle.pem"


def external(tmp_path, fail="", away=""):
    """Three servers on Patroni, and stand-ins: docker and the other servers log their calls and what comes on standard
    input. A docker call that matches FAIL fails; the server AWAY does not answer from the step that matches it."""
    (tmp_path / ".env").write_text("ITFACTORY_VIP=10.0.0.10\nCOMPOSE_PROFILES=ha3,flows\nDATABASE_URL=postgresql://itfactory:x@/itfactory?host=10.0.0.11:5432\n")
    (tmp_path / "j.dsn").write_text(DSN)
    (tmp_path / "bin").mkdir(exist_ok=True)
    (tmp_path / "bin" / "docker").write_text(f'#!/bin/sh\necho "$*" >> "{tmp_path}/docker.log"\n'
                                             'case "$*" in "compose run "*" app python "*|"compose run "*" app sh "*) echo "itfactory: invalid choice" >&2; exit 2;; esac\n'
                                             f'case "$*" in *copy-database*|*use-database*) echo "stdin: $(cat)" >> "{tmp_path}/docker.log";; esac\n'
                                             f'case "$*" in *"{fail or "no such call"}"*) exit 1;; esac\n')
    (tmp_path / "bin" / "docker").chmod(0o755)
    return ('me_init() { :; }; where() { echo "eth0 10.0.0.11 24"; }; ha_unfirewall() { echo "unfirewall $1" >> calls; }; up_ok() { :; }; vip_all() { :; };'
            f' sync_list() {{ :; }}; on() {{ echo "on $*" >> calls; x=$(cat); [ -z "$x" ] || echo "stdin: $x" >> calls; [ "$*" != "{away}" ]; }};'
            ' hajson init itf-1 10.0.0.11 A; hajson add itf-2 10.0.0.12 B replica; hajson add itf-3 10.0.0.13 C replica; hajson mode patroni;')


def test_every_server_moves_to_your_postgresql_and_their_databases_stop(tmp_path):
    r = sh(external(tmp_path) + " to_external", tmp_path, HA_JOB="j")
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines()[-1] == 'RESULT {"mode": "external"}' and not (tmp_path / "j.dsn").exists()
    assert "its timer is off: back up your PostgreSQL server" in r.stdout
    d = (tmp_path / "docker.log").read_text()
    assert "Pg-Secret-9" not in "".join(x for x in d.splitlines() if not x.startswith("stdin:"))  # never on a command line
    assert (d.index("app use-database --check") < d.index("compose stop app flows ztf")
            < d.index("compose run --rm -T --no-deps --entrypoint sh app -c") < d.index("app use-database\n"))
    assert f"stdin: {DSN}" in d and "compose --profile ha3 stop pg etcd" in d and "compose --profile builtin-db stop db" in d
    calls = [x for x in (tmp_path / "calls").read_text().splitlines() if not x.startswith("stdin:")]
    assert calls[:4] == ["on 10.0.0.12 remote-external-check", "on 10.0.0.13 remote-external-check", "on 10.0.0.12 remote-app stop", "on 10.0.0.13 remote-app stop"]
    assert "on 10.0.0.12 remote-external-use" in calls and (tmp_path / "calls").read_text().count(f"stdin: {DSN}") == 4
    assert "on 10.0.0.13 remote-external-start 10.0.0.11 10.0.0.12 10.0.0.13" in calls and "unfirewall 10.0.0.12" in calls
    env = (tmp_path / ".env").read_text()
    assert f"DATABASE_URL={DSN}\n" in env and "COMPOSE_PROFILES=flows\n" in env
    hj = json.loads((tmp_path / "ha.json").read_text())
    assert hj["mode"] == "external" and {x["role"] for x in hj["servers"]} == {"app"}
    r = sh(external(tmp_path) + " hajson mode external; to_external", tmp_path, HA_JOB="j")
    assert r.returncode == 1 and "use your PostgreSQL already" in r.stderr


def test_a_server_that_does_not_reach_the_new_database_stops_it_before_anything_stops(tmp_path):
    """The page checks from this server only, and pg_hba.conf often lets in one address."""
    r = sh(external(tmp_path, away="10.0.0.13 remote-external-check") + " to_external", tmp_path, HA_JOB="j")
    assert r.returncode == 1 and "itf-3 (10.0.0.13) does not reach the new database: its pg_hba.conf" in r.stderr and "Nothing was changed." in r.stderr
    assert "remote-app" not in (tmp_path / "calls").read_text() and "compose stop app" not in (tmp_path / "docker.log").read_text()
    r = sh(external(tmp_path, fail="use-database --check") + " to_external", tmp_path, HA_JOB="j")
    assert r.returncode == 1 and "does not reach the new database. Nothing was changed." in r.stderr


def test_a_copy_that_fails_changes_nothing(tmp_path):
    r = sh(external(tmp_path, fail="copy-database") + " to_external", tmp_path, HA_JOB="j")
    assert r.returncode == 1 and "every server goes on with its database, as before" in r.stderr
    calls = [x for x in (tmp_path / "calls").read_text().splitlines() if not x.startswith("stdin:")]
    assert calls[-2:] == ["on 10.0.0.12 remote-app start", "on 10.0.0.13 remote-app start"] and "remote-external-use" not in " ".join(calls)
    assert "COMPOSE_PROFILES=ha3,flows\n" in (tmp_path / ".env").read_text() and json.loads((tmp_path / "ha.json").read_text())["mode"] == "patroni"


def test_a_server_lost_during_the_move_is_left_out(tmp_path):
    """It cannot change anything: its etcd has no majority once the others stop theirs. Remove it when it is back."""
    r = sh(external(tmp_path, away="10.0.0.13 remote-external-use") + " to_external", tmp_path, HA_JOB="j")
    assert r.returncode == 0, r.stderr
    assert "itf-3 (10.0.0.13) did not answer: it is left out" in r.stdout
    calls = (tmp_path / "calls").read_text()
    assert "on 10.0.0.12 remote-external-start" in calls and "on 10.0.0.13 remote-external-start" not in calls


def test_use_database_keeps_the_new_address_sealed_for_the_next_start(tmp_path, monkeypatch):
    """ha.sh to-external runs it on each server, the address on standard input: sealed with the master key, as a move does."""
    from itfactory import config
    env = {**os.environ, "ITFACTORY_DATA": str(tmp_path)}
    r = subprocess.run([sys.executable, "-m", "itfactory", "use-database"], input=config.DATABASE_URL + "\n", env=env, cwd=HERE, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    assert db._read() == {"current": config.DATABASE_URL, "has_previous": False}
    assert config.DATABASE_URL.split("@")[0] not in (tmp_path / "database.json").read_text()  # sealed
    assert "BEGIN CERTIFICATE" in (tmp_path / "ca-bundle.pem").read_text()  # the CAs that check the new server
    r = subprocess.run([sys.executable, "-m", "itfactory", "use-database"], input="mysql://x\n", env=env, cwd=HERE, capture_output=True, text=True)
    assert r.returncode == 1 and "Not the address of a PostgreSQL database." in r.stderr


def test_use_database_check_changes_nothing(tmp_path):
    from itfactory import config
    env = {**os.environ, "ITFACTORY_DATA": str(tmp_path)}
    r = subprocess.run([sys.executable, "-m", "itfactory", "use-database", "--check"], input=config.DATABASE_URL + "\n", env=env, cwd=HERE, capture_output=True, text=True)
    assert r.returncode == 0 and "answers from here" in r.stdout and not (tmp_path / "database.json").exists()
    bad = config.DATABASE_URL.rsplit("/", 1)[0] + "/no_such_database"  # refused by the server
    r = subprocess.run([sys.executable, "-m", "itfactory", "use-database", "--check"], input=bad + "\n", env=env, cwd=HERE, capture_output=True, text=True)
    assert r.returncode == 1 and "does not answer from here: OperationalError" in r.stderr and "pg_hba.conf" in r.stderr
    assert "no_such_database" not in r.stderr and bad.split("@")[0].rsplit(":", 1)[1] not in r.stderr  # neither the address nor its password


def test_on_your_postgresql_the_server_that_runs_the_page_is_not_removed(tmp_path):
    r = sh(external(tmp_path) + " hajson mode external; set_env COMPOSE_PROFILES flows; for n in itf-1 itf-2 itf-3; do hajson role $n app; done; remove itf-1", tmp_path)
    assert r.returncode == 1 and "itf-1 holds the moving address and runs this page" in r.stderr and not (tmp_path / "calls").exists()
    r = sh(external(tmp_path) + " hajson mode external; set_env COMPOSE_PROFILES flows; for n in itf-1 itf-2 itf-3; do hajson role $n app; done; REPL=$PWD; KNOWN=$PWD/known; remove itf-3", tmp_path)
    assert r.returncode == 0, r.stderr
    assert "on 10.0.0.13 remote-leave" in (tmp_path / "calls").read_text() and [x["name"] for x in json.loads((tmp_path / "ha.json").read_text())["servers"]] == ["itf-1", "itf-2"]
