"""2.7e: PostgreSQL 17 from source (Jerem, 23 December 2026, 20:57): the sets pg17 and pg17-ha come from the script of 18, with the versions NDB lists for 17."""

import re
import subprocess

import pytest

from itfactory import buildsets


@pytest.mark.parametrize("system", list(buildsets.SYSTEMS))
def test_the_script_of_17_names_17_everywhere(system, tmp_path):
    one, ha = buildsets.script("pg17", system), buildsets.script("pg17-ha", system)
    for text in (one, ha):
        assert not re.search(r"18\.6|REL_18|pg18|/opt/pgsql/18|PostgreSQL 18", text), "nothing of 18 is left"
        assert "REL_17_11        083ac033419f690758508e08c1736089384bbee8" in text and "PG=/opt/pgsql/17 " in text and "is PostgreSQL 17.11" in text
        f = tmp_path / "s.sh"
        f.write_text(text)
        assert subprocess.run(["bash", "-n", str(f)], capture_output=True).returncode == 0  # noqa: S603, S607
    assert "do_patroni" not in one and "ETCD=" not in one and "do_server" in one, "the single instance has nothing of the high availability"
    assert "PATRONI=4.0.5\n" in ha and "patroni==4.0.5 --hash=sha256:9d8954f2cb4fa616db55584158726d3d6d4c34aa9b969c9c66cd33dd23aa1087" in ha
    assert "ETCD=3.5.12 " in ha and "ETCD_SHA=f2ff0cb43ce119f55a85012255609b61c64263baea83aa7c8e6846c0938adca5" in ha
    assert [s["t"] for s in buildsets.steps(ha) if s["k"] in ("postgresql", "etcd", "patroni")] == ["PostgreSQL 17.11", "etcd 3.5.12", "Patroni 4.0.5"]


def test_what_ndb_lists_with_17(admin):
    assert buildsets.version("pg17", "rocky97") == "17.11" and buildsets.version("pg18-ha", "rocky97") == "18.6"
    ha = buildsets.script("pg17-ha", "rocky97")
    assert "HAPROXY:-2.8.9" in ha and "KEEPALIVED=2.2.8" in ha and "v2.2.8          a3f90a1683d9a7d4e3f465fab14bfd8fce3599c9" in ha, "HAProxy and Keepalived as NDB lists them with 17 on Rocky Linux 9.7"
    assert "HAPROXY:-3.4.6" in buildsets.script("pg18-ha", "rocky97"), "18 keeps its own"
    assert buildsets.SAYS[("pg17", "rocky97")] == (True, "17.0 to 17.12 for a single instance") and buildsets.SAYS[("pg17-ha", "rocky97")][0] and not buildsets.SAYS[("pg17", "ubuntu2404")][0]
    said = {x["t"]: x for x in buildsets.says("pg17-ha", "rocky97")}
    assert "Patroni 4.0.5, etcd 3.5.12" in said and "HAProxy 2.8.9, Keepalived 2.2.8" in said
    r = admin.get("/api/library/sets/pg17-ha/rocky97")
    assert r.status_code == 200 and "REL_17_11" in r.json()["script"] and admin.get("/api/library/sets/pg17/rocky97").json()["script"] == buildsets.script("pg17", "rocky97")


def test_the_library_still_knows_the_versions_the_sets_use(admin):
    """Found by the demo on 24 December: the script now has words in place of its versions, and the library read them from it (500)."""
    from itfactory import libversions

    pins = libversions.pins()
    assert list(pins["postgresql"]) == ["18.6", "17.11"] and list(pins["etcd"]) == ["3.6.14", "3.5.12"] and list(pins["patroni"]) == ["4.1.5", "4.0.5"]
    assert pins["haproxy"]["2.8.9"] == ["Rocky Linux 9.7"] and "@" not in str(pins)
    for product in ("etcd", "patroni", "postgresql"):
        assert admin.get(f"/api/library/versions/{product}?what=Release%20file").status_code == 200
