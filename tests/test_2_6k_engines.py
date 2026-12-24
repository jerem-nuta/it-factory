"""2.6k: the build sets of MySQL, MariaDB and MongoDB: what each script builds on each system, its runbook, and who sees it. The scripts themselves ran on a VM (docs/ARCHITECTURE.md, 2.6k)."""

import re

import pytest

from itfactory import buildsets, db, libversions
from itfactory.core import get_setting, put_setting
from itfactory import library

NEW = [(k, y) for k in buildsets.MORE for y in buildsets.SYSTEMS]


@pytest.mark.parametrize(("kit", "system"), NEW)
def test_a_script_says_its_version_and_checks_every_source(kit, system):
    text, k, ver = buildsets.script(kit, system), buildsets.KITS[kit], buildsets.version(kit, system)
    assert re.search(rf"^DB={re.escape(ver)} ", text, re.M) and f"SOFT={k['home']}" in text.replace('"', "")
    src = re.search(r"^SOURCES='\n(.*?)'", text, re.S | re.M)[1].strip().split("\n")
    files = [x for x in re.search(r"^FILES='(.*?)'", text, re.S | re.M)[1].strip().split("\n") if x]
    assert all(re.fullmatch(r"\S+\s+https://github\.com/\S+\s+\S+\s+[0-9a-f]{40}( libmariadb)?", x) for x in src), "a source is a commit, never a name that can move"
    assert all(re.fullmatch(r"\S+\s+https://\S+\s+[0-9a-f]{64}", x) for x in files), "a file has its SHA-256"
    assert bool(files) == (kit == "mongodb" or ver.startswith("8.0.4")), (kit, ver)
    assert "patroni" not in text.lower() and "/opt/pgsql" not in text
    names = [s["k"] for s in buildsets.steps(text)]
    assert ("test-ha" in names) == (kit != "mariadb") and "server" not in names and "server" in [s["k"] for s in buildsets.steps(text, True)]
    assert '" p || true; echo; [[ "$p" =~' in text, "register-on with no keyboard says why it stops"
    assert (text.find("install -d -m 755 /etc/my.cnf.d") < text.find("ninja -C $SRC/build install") and "/etc/my.cnf.d" in text) == (kit == "mariadb"), "the /etc/my.cnf of MariaDB names this folder"


@pytest.mark.parametrize(("kit", "system"), NEW)
@pytest.mark.parametrize("aim", ["image", "server"])
def test_the_runbook_speaks_of_its_engine(kit, system, aim):
    text, k = buildsets.script(kit, system), buildsets.KITS[kit]
    m = {"day": "22 December 2026", "host": "build-01.lab.example", "system": "x", "by": "Alice Admin", "cpu": 4, "for": aim}
    r = buildsets.runbook(kit, system, text, "== The VM\n  OK    x\nReady. Nothing was changed.\n\n", "ALL GOOD: 9 groups of tests", {}, m)
    assert not re.search(r"postgres|pgsql|pgdata|5432|pgvector", r, re.I), re.search(r".*(postgres|pgsql|pgdata|5432|pgvector).*", r, re.I)
    assert k["home"] in r and f"listens on {k['port']}" in r and buildsets.version(kit, system) in r and "@FILE@" not in r and "{" not in r.split("## 6.")[1].split("\n")[0]
    six = r[r.index("## 6. "):r.index("## 7. ")]
    if aim == "server":
        assert "Use it" in six and "systemctl status" in six and "register-on" not in six
    else:
        assert f"bash {buildsets.file(kit, system)} register-on" in six and f"software home: `{k['home']}`" in six
        assert ("SELINUX=disabled" in six) == (kit == "mongodb" and system.startswith("rocky"))


def test_who_sees_a_set_is_who_sees_its_product(admin, user):
    sets = lambda who: [k["key"] for k in who.get("/api/library").json()["sets"]]  # noqa: E731
    assert sets(admin) == ["pg18", "pg18-ha", "pg17", "pg17-ha", "mysql", "mariadb", "mongodb"]  # 2.7e: PostgreSQL 17
    with db.session() as s:
        r = get_setting(s, library.KEY, {})
        put_setting(s, library.KEY, r | {"products": {k: {"groups": ["DB-Admins"]} for k in ("postgresql", "mongodb")}})
        s.commit()
    if user.get("/api/library").status_code == 200:
        assert sets(user) == ["mysql", "mariadb"]
        assert user.get("/api/library/sets/mongodb/rocky97").status_code == 404 and user.get("/api/library/sets/mysql/rocky97").status_code == 200
    one = admin.get("/api/library/sets/mongodb/ubuntu2404").json()
    assert (one["engine"], one["home"], one["server"], one["listed"]) == ("MongoDB", "/opt/ndb/mongodb", True, False)


def test_the_versions_say_which_set_uses_them():
    p = libversions.pins()
    assert p["mysql"] == {"8.4.5": ["Rocky Linux 9.7"], "8.4.11": ["Rocky Linux 10"], "8.0.45": ["Ubuntu 24.04"]} and p["mongodb"] == {"8.0.34": [y["label"] for y in buildsets.SYSTEMS.values()]}
