"""2.7e: "Is it ready for NDB?" (Jerem, 23 December 2026, 20:31 and 20:36: the reference VM as his documents of Nutanix say it).

A step of every build set, ndb, puts on the VM what ndb_linux_prechecks.sh looks for, and the final tests end with its checks."""

import subprocess

import pytest

from itfactory import buildsets, buildvm


@pytest.mark.parametrize("kit", list(buildsets.KITS))
def test_every_set_has_the_step_and_ends_its_tests_with_it(kit, tmp_path):
    for system in buildsets.SYSTEMS:
        text = buildsets.script(kit, system)
        names = [s["k"] for s in buildsets.steps(text)]
        assert names.index("ndb") == names.index("settings") + 1, "right after the settings, before the tests"
        assert "ndb" not in [s["k"] for s in buildsets.steps(text, True)], "a server to use now gets no user for NDB"
        assert 'NDB_USER="${NDB_USER:-ndb}"' in text and "NOPASSWD: ALL" in text and "/etc/sudoers.d/90-ndb" in text and "visudo -cf" in text
        assert '[ "$FOR" = server ] || { say "== Is it ready for NDB?"; group ok_ndb; }' in text, "the last of the final tests"
        assert "passwd " not in text.replace("passwd -S", "").replace("sudo passwd $u", "").replace("getent passwd", ""), "the script never sets a password"
        assert "setenforce 0" in text and "\n  setenforce" not in text and "sed -i 's/^SELINUX" not in text.split("ok_ndb(){")[1].split("\n}\n")[0], "SELinux is said, not changed"
        assert "firewalld " not in text.split("do_ndb(){")[1].split("\n}\n")[0], "no firewall appears at the next start"
        f = tmp_path / "s.sh"
        f.write_text(text)
        assert subprocess.run(["bash", "-n", str(f)], capture_output=True).returncode == 0  # noqa: S603, S607
    why = next(s["why"] for s in buildsets.steps(buildsets.script(kit, "rocky97")) if s["k"] == "ndb")
    assert "no password here" in why and "ndb_linux_prechecks.sh" in why


def test_the_limits_of_his_document_are_for_postgres_only():
    assert "> /etc/security/limits.d/90-postgres.conf" in buildsets.script("pg17", "rocky97") and "'soft nproc 192276'" in buildsets.script("pg18-ha", "ubuntu2404")
    assert "limits.d" not in buildsets.script("mysql", "rocky97") and "postgres" not in buildsets.script("mongodb", "rocky10").split("do_ndb(){")[1].split("ok_ndb(){")[0]


def test_the_user_for_ndb_is_a_setting_of_the_build():
    f = {"layout": "auto"}
    assert buildvm._env(f, "pg18")["NDB_USER"] == "ndb" and buildvm._env(f | {"ndbuser": "era_drive"}, "pg17-ha")["NDB_USER"] == "era_drive"
    assert buildvm._env(f | {"ndbuser": "none"}, "mysql")["NDB_USER"] == "none"
    assert "NDB_USER" not in buildvm._env(f | {"aim": "server", "ndbuser": "x; reboot"}, "pg18"), "not asked, and not read, for a server to use now"
    for bad in ("x; reboot", "Ndb", "a b", "$(id)", "n" * 40, "-x"):
        with pytest.raises(buildvm.Stop) as e:
            buildvm._env(f | {"ndbuser": bad}, "pg18")
        assert e.value.status == 400 and "small letters" in e.value.message


def test_a_step_that_fails_says_it_where_the_rest_is_said():
    text = buildsets.script("mariadb", "ubuntu2404")
    assert 'exec > >(tee -a "$LOG") 2>&1; exec 3>&1' in text and "failed(){ trap - ERR; exec >&3 2>&1;" in text, "not in the log of the step alone"


M = {"day": "24 December 2026", "host": "db-01", "system": "Rocky Linux 9.7", "by": "Alice Admin", "cpu": 4, "for": "image"}


def test_the_runbook_says_what_is_left_to_him():
    for kit, kind in (
        ("pg17", '-t postgres_database -n ndb -c "$CLUSTER"'),
        ("pg18-ha", '-t postgres_database -n ndb -c "$CLUSTER"'),
        ("mysql", '-t mysql_database -n ndb -u mysql -c "$CLUSTER"'),
        ("mongodb", "ndb_linux_prechecks.sh -h"),
    ):
        text = buildsets.script(kit, "rocky97")
        book = buildsets.runbook(kit, "rocky97", text, "", "  OK    x", {}, M | {"ndbuser": "ndb"})
        assert "Is it ready for NDB?" in book and "sudo passwd ndb" in book and kind in book and "Nutanix KB-20450" in book
        assert "register-on" in book and "the user `ndb` with its password or key" in book and "@NDB" not in book and "<" not in book.split("## 6.")[1]
        assert ("pip_packages" in book) == kit.endswith("-ha")
    book = buildsets.runbook("pg17", "rocky97", buildsets.script("pg17", "rocky97"), "", "", {}, M | {"ndbuser": "none"})
    assert "made no user for NDB" in book and "sudo passwd" not in book.split("## 6.")[1] and "/opt/pgsql/17`" in book and "pgsql/18" not in book
    book = buildsets.runbook("pg17", "rocky97", buildsets.script("pg17", "rocky97"), "", "", {}, M | {"for": "server"})
    assert "/opt/pgsql/17/bin/createdb" in book and "pgsql/18" not in book, "2.7e: the runbook of 17 named the folder of 18"
