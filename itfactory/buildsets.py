"""2.6g: the build sets: what a golden image is built from, on each system, what NDB says of it, the script of the build and its runbook.

Jerem, 22 December 2026: from source, "The compiler is in the golden images" (10:46); PostgreSQL alone and with high availability, "2 different"
profiles (14:07), both built on one VM, "Pg ha is just a single vm with ndb" (14:10); Rocky Linux 9.7, Rocky Linux 10 and Ubuntu 24.04 (13:34 to
13:36); after a build "attach a md file and script documented with orders , commands and validation test" (14:12). MySQL, MariaDB and MongoDB since
2.6k (22:16: "yes and add mysql, mariadb, mongodb").

One script holds everything: buildkit/postgresql.sh, or buildkit/frame.sh with the parts of mysql.sh, mariadb.sh or mongodb.sh; what they share (the
disks, the run) is written once, in postgresql.sh. The words between @ are filled here for a set and a system. The runbook is made from the
script that ran and from what it answered, so the two never differ. What NDB lists is from the release notes of NDB 2.12: it warns, never blocks.
"""

import hashlib
import pathlib
import re

from . import __version__

HERE = pathlib.Path(__file__).parent / "buildkit"
NDB = "2.12"
SYSTEMS = {
    "rocky97": {
        "label": "Rocky Linux 9.7",
        "match": r"rocky\ 9.*",
        "id": "rocky",
        "major": "9",
        "haproxy": "3.4.6",
        "keepalived": "2.4.3",
        "commit": "53701f5648fb457fce5c3417fd309f286fbd1335",
    },
    "rocky10": {
        "label": "Rocky Linux 10",
        "match": r"rocky\ 10.*",
        "id": "rocky",
        "major": "10",
        "haproxy": "3.4.6",
        "keepalived": "2.4.3",
        "commit": "53701f5648fb457fce5c3417fd309f286fbd1335",
    },
    "ubuntu2404": {
        "label": "Ubuntu 24.04",
        "match": r"ubuntu\ 24.04",
        "id": "ubuntu",
        "major": "24.04",
        "haproxy": "2.9.16",
        "keepalived": "2.2.8",
        "commit": "a3f90a1683d9a7d4e3f465fab14bfd8fce3599c9",
    },
}
KITS = {
    "pg18": {
        "label": "PostgreSQL 18, single instance",
        "profile": "PostgreSQL",
        "holds": "PostgreSQL 18.6, pgBackRest, pgvector, PostGIS",
        "note": "Single instance",
        "file": "postgresql.sh",
        "engine": "PostgreSQL",
        "product": "postgresql",
        "products": ["postgresql", "pgvector", "postgis", "pgbackrest"],
        "home": "/opt/pgsql",
        "data": "/pgdata",
        "logs": "/pgwal",
        "port": 5432,
        "time": "About 25 minutes with 2 vCPU.",
        "server": True,
    },
    "pg18-ha": {
        "label": "PostgreSQL 18 with high availability",
        "profile": "PostgreSQL HA",
        "holds": "The set pg18, with Patroni, etcd, HAProxy and Keepalived",
        "note": "Built on one VM too: NDB makes the cluster from it",
        "file": "postgresql.sh",
        "engine": "PostgreSQL",
        "product": "postgresql",
        "products": ["postgresql", "pgvector", "postgis", "pgbackrest", "patroni", "etcd", "haproxy", "keepalived"],
        "home": "/opt/pgsql",
        "data": "/pgdata",
        "logs": "/pgwal",
        "port": 5432,
        "time": "About 25 minutes with 2 vCPU.",
        "server": False,
    },
    # 2.7e (Jerem, 23 December 2026, 20:57: "no postgresql 17 will be also source and compilation"): the same script, with the versions NDB lists for 17
    "pg17": {
        "label": "PostgreSQL 17, single instance",
        "profile": "PostgreSQL",
        "holds": "PostgreSQL 17.11, pgBackRest, pgvector, PostGIS",
        "note": "Single instance",
        "file": "postgresql.sh",
        "engine": "PostgreSQL",
        "product": "postgresql",
        "products": ["postgresql", "pgvector", "postgis", "pgbackrest"],
        "home": "/opt/pgsql",
        "data": "/pgdata",
        "logs": "/pgwal",
        "port": 5432,
        "time": "About 25 minutes with 2 vCPU.",
        "server": True,
    },
    "pg17-ha": {
        "label": "PostgreSQL 17 with high availability",
        "profile": "PostgreSQL HA",
        "holds": "The set pg17, with Patroni, etcd, HAProxy and Keepalived",
        "note": "Built on one VM too: NDB makes the cluster from it",
        "file": "postgresql.sh",
        "engine": "PostgreSQL",
        "product": "postgresql",
        "products": ["postgresql", "pgvector", "postgis", "pgbackrest", "patroni", "etcd", "haproxy", "keepalived"],
        "home": "/opt/pgsql",
        "data": "/pgdata",
        "logs": "/pgwal",
        "port": 5432,
        "time": "About 25 minutes with 2 vCPU.",
        "server": False,
    },
}
MORE = {  # 2.6k: the sets of frame.sh, on each system: the version built, its commit, and what NDB 2.12 says of it
    "mysql": {
        "rocky97": ("8.4.5", "c4fab44baa42499d548b898c6fbdd27e72a48009", True, "8.4.5, and 8.0.36 to 8.0.43"),
        "rocky10": ("8.4.11", "99960bf74fa919347e4f4e3ca47672f333d6e91f", False, "NDB lists RHEL 10.2 with 8.4.10 and 8.4.11, not Rocky Linux 10"),
        "ubuntu2404": ("8.0.45", "666701570c392a6052341b6ddb9c21869bb1d733", True, "8.0.36 to 8.0.45, not 8.4"),
    },
    "mariadb": {
        "rocky97": ("10.11.20", "520b19798e0efd2424f71e504aef0eab4e238a4a", True, "10.11 only, for a single instance"),
        "rocky10": ("11.8.4", "c21d462e6adb8dfb5925b8a85900550ce1b3f2b6", False, "NDB lists RHEL 10.2 with 11.8.4, not Rocky Linux 10"),
        "ubuntu2404": ("11.8.4", "c21d462e6adb8dfb5925b8a85900550ce1b3f2b6", True, "11.8.4, for a single instance"),
    },
    "mongodb": {
        "rocky97": ("8.0.34", "", True, "8.0.0 to 8.0.34"),
        "rocky10": ("8.0.34", "", False, "NDB lists no MongoDB on version 10"),
        "ubuntu2404": ("8.0.34", "", False, "NDB lists 8.0 on Ubuntu 22.04, not on 24.04"),
    },
}
KITS |= {
    "mysql": {
        "label": "MySQL, single instance or high availability",
        "profile": "MySQL",
        "holds": "MySQL Community, Group Replication, Clone, MySQL Router",
        "note": "One image for both: NDB makes the group from it",
        "file": "mysql.sh",
        "engine": "MySQL",
        "product": "mysql",
        "products": ["mysql"],
        "home": "/opt/mysql",
        "data": "/mysqldata",
        "logs": "/mysqllogs",
        "port": 3306,
        "time": "More than an hour with 2 vCPU: give the VM 4 to 8 for the build.",
        "server": True,
        "says": [],
    },
    "mariadb": {
        "label": "MariaDB, single instance",
        "profile": "MariaDB",
        "holds": "MariaDB Community, with mariadb-backup",
        "note": "Single instance: NDB has no high availability for it",
        "file": "mariadb.sh",
        "engine": "MariaDB",
        "product": "mariadb",
        "products": ["mariadb"],
        "home": "/opt/mariadb",
        "data": "/mariadata",
        "logs": "/marialogs",
        "port": 3306,
        "time": "About 45 minutes with 2 vCPU: give the VM 4 to 8 for the build.",
        "server": True,
        "says": [],
    },
    "mongodb": {
        "label": "MongoDB, single instance or replica set",
        "profile": "MongoDB",
        "holds": "MongoDB Community, mongosh, the database tools",
        "note": "One image for both. The official release files, not compiled",
        "file": "mongodb.sh",
        "engine": "MongoDB",
        "product": "mongodb",
        "products": ["mongodb"],
        "home": "/opt/ndb/mongodb",
        "data": "/mongodata",
        "logs": "/mongologs",
        "port": 27017,
        "time": "About 5 minutes, and the time to fetch its files.",
        "server": True,
        "says": [],
    },
}
# 2.7e: what changes with the major version of PostgreSQL: its tag and commit, and for high availability the Patroni and etcd that NDB lists with it
PG = {
    "18": {
        "v": "18.6",
        "tag": "REL_18_6",
        "commit": "724edf9bde9d356724ad384a2e196edc3c9f80f7",
        "patroni": "4.1.5",
        "patroni_sha": "7aad8c1539e6c51c269a8005169dd54ddc7668437b7900fa6099d7894e224c84",
        "etcd": "3.6.14",
        "etcd_sha": "ffe840ff9295808e88cce2794a18a5ac87f12a5203c8314d0bf6aa119b41bac5",
    },
    "17": {
        "v": "17.11",
        "tag": "REL_17_11",
        "commit": "083ac033419f690758508e08c1736089384bbee8",
        "patroni": "4.0.5",
        "patroni_sha": "9d8954f2cb4fa616db55584158726d3d6d4c34aa9b969c9c66cd33dd23aa1087",
        "etcd": "3.5.12",
        "etcd_sha": "f2ff0cb43ce119f55a85012255609b61c64263baea83aa7c8e6846c0938adca5",
        # NDB 2.12 lists, with PostgreSQL 17 in high availability on Rocky Linux 9.7: HAProxy 2.8.9 and Keepalived 2.2.8
        "ha": {"rocky97": ("2.8.9", "2.2.8", "a3f90a1683d9a7d4e3f465fab14bfd8fce3599c9")},
    },
}


def major(kit: str) -> str:
    """The major version of PostgreSQL of a set: 18 for pg18 and pg18-ha. An empty text for another engine."""
    m = re.fullmatch(r"pg(\d+)(-ha)?", kit)
    return m[1] if m else ""


def ha_of(kit: str, system: str) -> tuple[str, str, str]:
    """HAProxy, Keepalived and the commit of Keepalived for a set on a system."""
    y = SYSTEMS[system]
    return PG.get(major(kit), {}).get("ha", {}).get(system) or (y["haproxy"], y["keepalived"], y["commit"])


SINGLE = ("pg18", "pg17")
SAYS: dict[tuple[str, str], tuple[bool, str]] = {  # set, system: listed by NDB, and what it says
    ("pg17", "rocky97"): (True, "17.0 to 17.12 for a single instance"),
    ("pg17", "rocky10"): (False, "NDB lists RHEL 10.2, not Rocky Linux 10"),
    ("pg17", "ubuntu2404"): (False, "Not in the list of NDB that IT Factory has for 17 on this system: built the same way, without the word of Nutanix"),
    ("pg17-ha", "rocky97"): (True, "17.2 to 17.11 for high availability"),
    ("pg17-ha", "rocky10"): (False, "NDB lists no high availability on version 10"),
    ("pg17-ha", "ubuntu2404"): (False, "Not in the list of NDB that IT Factory has for 17 on this system: built the same way, without the word of Nutanix"),
    ("pg18", "rocky97"): (True, "18.0 to 18.7 for a single instance"),
    ("pg18", "rocky10"): (False, "NDB lists RHEL 10.2, not Rocky Linux 10"),
    ("pg18", "ubuntu2404"): (True, "18.0 to 18.7 for a single instance"),
    ("pg18-ha", "rocky97"): (True, "18.0 to 18.6 for high availability"),
    ("pg18-ha", "rocky10"): (False, "NDB lists no high availability on version 10"),
    ("pg18-ha", "ubuntu2404"): (True, "18.0 to 18.6 for high availability"),
} | {(k, y): (ok, why) for k, on in MORE.items() for y, (_, _, ok, why) in on.items()}
QUALIFIED = "pgvector and PostGIS: with PostgreSQL 18, NDB qualifies them on RHEL 10.2 only. They work here, without the word of Nutanix."


def says(kit: str, system: str) -> list[dict]:
    """What NDB 2.12 says of this set on this system, line by line."""
    y, (ok, why) = SYSTEMS[system], SAYS[(kit, system)]
    if kit in MORE:
        return [{"t": f"{KITS[kit]['engine']} {MORE[kit][system][0]} on {y['label']}", "ok": ok, "note": why}, *KITS[kit]["says"]]
    out = [{"t": f"{KITS[kit]['label']} on {y['label']}", "ok": ok, "note": why}, {"t": "pgBackRest 2.59", "ok": True, "note": "2.56 to 2.59"}]
    g = PG[major(kit)]
    if kit.endswith("-ha"):
        hap, keep, _ = ha_of(kit, system)
        out += [
            {"t": f"Patroni {g['patroni']}, etcd {g['etcd']}", "ok": ok, "note": "or 4.0.5 and 3.5.12" if g["patroni"] == "4.1.5" else "the pair NDB lists with PostgreSQL 17"},
            {
                "t": f"HAProxy {hap}, Keepalived {keep}",
                "ok": ok,
                "note": "the versions listed for " + ("Rocky Linux 9.7" if system == "rocky10" else y["label"]),
            },
        ]
    return [*out, {"t": "pgvector 0.8.1, PostGIS 3.6.1", "ok": False, "note": "qualified on RHEL 10.2 only with PostgreSQL 18" if major(kit) == "18" else "not qualified by NDB with this build"}]


def version(kit: str, system: str) -> str:
    """The version of the database a set builds on a system."""
    return MORE[kit][system][0] if kit in MORE else PG[major(kit)]["v"]


def file(kit: str, system: str) -> str:
    """The name of the script of a set on a system."""
    return f"{kit}-{system}.sh"


def script(kit: str, system: str) -> str:
    """The script of this set on this system."""
    y, k = SYSTEMS[system], KITS[kit]
    ha = f"The version NDB {NDB} lists for {'Rocky Linux 9.7: it lists no high availability for version 10' if system == 'rocky10' else y['label']}."
    asks = (
        "fstrim.timer, so that free space goes back to the storage. The AppArmor profile of rsyslogd is turned off (ERA-60339)."
        if y["id"] == "ubuntu"
        else "fstrim.timer, so that free space goes back to the storage; use_devicesfile = 0 in lvm.conf, so that a copy finds its disks; and firewalld without its conflict with nftables."
    )
    words = {
        "TITLE": f"{kit} on {y['label']}",
        "OS": y["label"],
        "PROFILE": k["profile"],
        "VERSION": __version__,
        "FILE": file(kit, system),
        "SET": kit,
        "SYSTEM": y["id"],
        "OS_MATCH": y["match"],
        "HA_WHY": ha,
        "SETTINGS_WHY": asks,
        "FOR_LINE": "#   FOR      image (default): every service stopped, for NDB; server: a first database, started, to use now\n" if kit in SINGLE else "",
    }
    if kit not in MORE:
        g = PG[major(kit)]
        hap, keep, commit = ha_of(kit, system)
        words |= {
            "HAPROXY": hap,
            "KEEPALIVED": keep,
            "KEEPALIVED_COMMIT": commit,
            "PGM": major(kit),
            "PGV": g["v"],
            "PGTAG": g["tag"],
            "PGCOMMIT": g["commit"],
            "SINGLE": f"pg{major(kit)}",
            "ETCD": g["etcd"],
            "ETCD_SHA": g["etcd_sha"],
            "PATRONI": g["patroni"],
            "PATRONI_SHA": g["patroni_sha"],
        }
    else:
        words |= {"HAPROXY": y["haproxy"], "KEEPALIVED": y["keepalived"], "KEEPALIVED_COMMIT": y["commit"]}
    text = _framed(kit, system) if kit in MORE else (HERE / k["file"]).read_text()
    for w, v in words.items():
        text = text.replace(f"@{w}@", v)
    left = re.search(r"@[A-Z_]{2,}@", text)
    if left:
        raise ValueError(f"{left.group(0)} is not filled")
    if kit in MORE:
        return text
    if kit in SINGLE:  # nothing of the high availability in the script of the single instance: shorter to read, nothing to get wrong
        text = _without_ha(text)
    else:
        i, j = text.index("#@ server |"), text.index("#@ clean |")
        text = (text[:i] + text[j:]).replace('FOR="${FOR:-image}"', "FOR=image")
    return text


def _cut(text: str, a: str, b: str) -> str:
    """What is between two lines of a script, the first one with it."""
    i = text.index("\n" + a) + 1
    return text[i : text.index("\n" + b, i) + 1]


def _framed(kit: str, system: str) -> str:
    """frame.sh with the parts of an engine in it, and with what it shares with PostgreSQL: the disks, the settings, the way it runs."""
    k, (db, commit, _, _) = KITS[kit], MORE[kit][system]
    text, pg = (HERE / "frame.sh").read_text(), (HERE / "postgresql.sh").read_text()
    parts = {m[1]: m[2].strip("\n") for m in re.finditer(r"^#: (\w+)\n(.*?)(?=^#: |\Z)", (HERE / k["file"]).read_text(), re.S | re.M)}
    shared = {
        "helpers": _cut(pg, "say(){", "data_at(){") + _cut(pg, "is(){", "\n"),
        "disks": _cut(pg, "disks_empty(){", "#@ disks |"),
        "pack": _cut(pg, "pack(){", "\n"),
        "settings": _cut(pg, "#@ settings |", "#@ ndb |").replace("/opt/pgsql /opt/patroni /usr/local", "$SOFT /usr/local"),
        "ndb": re.sub(r"^  printf 'postgres %s.*?90-postgres\.conf\n", "", _cut(pg, "#@ ndb |", "#@ test |"), flags=re.S | re.M),  # the limits of postgres: its own
        "look": _cut(pg, "look(){", "# ----"),
        "run": pg[pg.index("\nrun(){") + 1 :],
    }
    for what, texts in (("PART", parts), ("SHARED", shared)):
        text = re.sub(rf"^@{what} (\w+)@$", lambda m, texts=texts: texts[m[1]].rstrip("\n"), text, flags=re.M)
    for w, v in {"HOME": k["home"], "DATA": k["data"], "LOGS": k["logs"], "ENGINE": k["engine"], "DB": db, "COMMIT": commit, **_engine(kit, system, db)}.items():
        text = text.replace(f"@{w}@", v)
    return text


def _engine(kit: str, system: str, db: str) -> dict[str, str]:
    """What changes in the parts of an engine with its version and the system."""
    if kit == "mysql":
        old = db.startswith("8.0.")
        boost = "https://archives.boost.io/release/1.77.0/source/boost_1_77_0.tar.bz2"  # 8.4 has its own in its source
        return {
            "SOURCES_WHY": "From the project's own GitHub, at a fixed version.",
            "BOOST": f"boost_1_77_0.tar.bz2  {boost}  fc9f85fc030e233142908241af7a846e60630aa7388de9a5fafb1f3a26840854" if old else "",
            "BOOST_SITE": boost if old else "",
            "STATUS": "show master status" if old else "show binary log status",
            "RECOVERY": "change replication source to source_user='repl', source_password='Try-Only-1'",
        }
    if kit == "mariadb":
        return {
            "SOURCES_WHY": "From the project's own GitHub, at a fixed version, with the connector it needs.",
            "FMT": "11.0.2            0c9fce2ffefecfdce794e1859584e25877b7b592" if db.startswith("10.") else "12.0.0            e424e3f2e607da02742f73db84873b8084fc714c",
        }
    platform, sha = {
        "rocky97": ("rhel93", "6caa90892d5b3693789d1955761237ac686ac0a8b7bede201aacc25dc20be677"),
        "rocky10": ("rhel10", "e35cc984522d24b922b0c7d3d1c81bee99060a72adf5e1820b312e9cbb23bdd8"),
        "ubuntu2404": ("ubuntu2404", "3e55cdcf7013fbc805d29d8195230df4b23c7688733ee15ad58ac6bc2a416611"),
    }[system]
    return {
        "SOURCES_WHY": "The release files of MongoDB and of mongosh, and the source of the database tools, each from its own project.",
        "PLATFORM": platform,
        "SHA": sha,
        "DBUSER": "mongodb" if SYSTEMS[system]["id"] == "ubuntu" else "mongod",
    }


def _words(kit: str, system: str) -> dict[str, str]:
    """What the runbook says of an engine of frame.sh: what it holds, where its sources are, how to use it, how to give it to NDB."""
    k, db, rocky = KITS[kit], MORE[kit][system][0], SYSTEMS[system]["id"] == "rocky"
    home, unit = k["home"], {"mysql": "mysqld", "mariadb": "mariadb", "mongodb": "mongod"}[kit]
    look = f"Stop, start and look: `systemctl stop {unit}`, `systemctl start {unit}`, `systemctl status {unit}`."
    if kit == "mongodb":
        use = f"""## 6. Use it

The first person who signs in is made from the VM itself, once: MongoDB then asks everybody for a password. The command asks for the name and the password:

```bash
sudo mongosh --quiet admin --eval 'db.createUser({{user: "admin", pwd: passwordPrompt(), roles: ["root"]}})'
```

**Check:** `mongosh -u admin --authenticationDatabase admin --eval 'db.version()'` asks for the password and answers `{db}`. {look}
"""
    else:
        client, more = ("mysql", " require ssl") if kit == "mysql" else ("mariadb", "")
        use = f"""## 6. Use it

A first user, with a database of the same name. The password is typed, and shown nowhere:

```bash
read -rp "Name of the user: " DBUSER
read -rsp "Its password: " DBPASS; echo
sudo {client} <<< "create database \\`$DBUSER\\`; create user '$DBUSER'@'%' identified by '$DBPASS'{more}; grant all on \\`$DBUSER\\`.* to '$DBUSER'@'%'"
```

**Check:** `sudo {client} -e 'show databases'` shows it. The database user `root` answers to root of the VM only. {look}
"""
    first = (
        """**SELinux first.** Before a VM with MongoDB is registered to make a software profile, the guide of NDB 2.11 asks for SELinux **disabled**.
This build leaves it as it was, because it protects the whole VM: turn it off on this image only, after the tests above, then restart.

```bash
sudo sed -i 's/^SELINUX=.*/SELINUX=disabled/' /etc/selinux/config
sudo reboot
```

**Check:** `getenforce` answers `Disabled`. The same guide says how to turn it on again on a server NDB made: *Configuring SELinux in MongoDB*.

"""
        if kit == "mongodb" and rocky
        else ""
    )
    kinds = {"mysql": "single instance and high availability", "mariadb": "a single instance", "mongodb": "a single instance and a replica set"}[kit]
    give = f"""## 6. Give it to NDB

By hand until IT Factory does it (planned for 2.9). {first}@NDB_FIRST@
Then, in NDB:

1. NDB registers a database that runs. Start one for the time of the registration (step 2 stops it). It never starts with the VM:

```bash
sudo bash @FILE@ register-on
```

2. **Database Server VMs**, **List**, **Register**, **{k["engine"]}**. Give the address of the VM, the user `@NDB_USER@` with its password or key, and the software home: `{home}`. Then:

```bash
sudo bash @FILE@ register-off
```

3. **Profiles**, **Software**, **Create**, **{k["engine"]}**, with this VM. It is good for {kinds}.
4. Keep the same SSH key or password for every version of the profile: NDB uses the one of the latest version for all of them (ERA-71763).

**Check:** the profile is **Ready**, then deploy a small test database from it.
"""
    out = {
        "mysql": {
            "build": f"MySQL {db} with Group Replication, Clone and MySQL Router",
            "disk": "40",
            "sites": "`github.com`" + (", `archives.boost.io`" if db.startswith("8.0.") else ""),
            "note": "For high availability, NDB makes a group of three servers or more from this one image, and MySQL Router in front.",
        },
        "mariadb": {"build": f"MariaDB {db} with mariadb-backup", "disk": "40", "sites": "`github.com`", "note": "NDB makes single instances of it, no high availability."},
        "mongodb": {
            "build": f"MongoDB {db}, mongosh 2.14.4 and the database tools 100.14.0",
            "sites": "`fastdl.mongodb.org`, `github.com`",
            "note": "MongoDB and mongosh are the official release files, checked with their SHA-256; the database tools are compiled here.",
        },
    }[kit]
    return out | {"use": use, "give": give}


def _ndb_first(user: str, kind: str, more: str = "", ha: bool = False) -> str:
    """The first lines of part 6 of a runbook: the user NDB signs in with, and the checks of NDB itself."""
    if user == "none":
        who = "This build made no user for NDB (`NDB_USER=none`): yours needs `sudo` without a password, cron, and the umask 0002."
        user = "ndb"
    else:
        who = f"""The final tests above end with **Is it ready for NDB?**: what its checks look for is on the VM,
with the user `{user}`, which has `sudo` without a password and no password of its own.

Give `{user}` a password (none of `; : ! ( )` in it, Nutanix KB-20450), or put an SSH key in its home:

```bash
sudo passwd {user}
```"""
    run = f'-t {kind} -n {user}{more} -c "$CLUSTER"' if kind else "-h"
    pip = " Its line `pip_packages` can say NO: Patroni and its packages are in `/opt/patroni`, not in the Python of the system." if ha else ""
    ask = 'read -rp "Address of the cluster (Prism Element): " CLUSTER\n' if kind else ""
    types = "" if kind else " For this engine the name of its type (`-t`) is not in the documents IT Factory was given: `-h` lists them. Then: `-t TYPE -n USER -c ADDRESS`."
    return f"""{who}

The checks of NDB itself, if you have its script (`ndb_linux_prechecks.sh`, from Nutanix), put in `/tmp` of the VM.{types}{pip}

```bash
{ask}sudo -iu {user} bash /tmp/ndb_linux_prechecks.sh {run}
```

**Check:** its summary says the machine can be onboarded.
"""


def _without_ha(text: str) -> str:
    """The script without the steps of the high availability."""
    for a, b in (("#@ etcd |", "#@ settings |"), ("#@ test-ha |", "test_off(){"), ("SOURCES_HA='", "ETCD="), ("ETCD=", "FAILS=0"), ("sources_ha(){", "ok_sources(){")):
        i, j = text.index(a), text.index(b)
        text = text[:i] + text[j:]
    return text


def steps(text: str, server: bool = False) -> list[dict]:
    """The steps of a script, in order: name, title, why."""
    return [{"k": s, "t": t, "why": w} for s, t, w in re.findall(r"^#@ (\S+) \| (.*?) \| (.*)$", text, re.M) if s not in (("off", "ndb") if server else ("server",))]


# ---------- the runbook


def body(text: str, fn: str) -> str:
    """The commands of a function, as they are typed in a shell (local makes sense in a function only)."""
    m = re.search(rf"^{re.escape(fn)}\(\)\{{ (.*) \}}$", text, re.M) or re.search(rf"^{re.escape(fn)}\(\)\{{[^\n]*\n(.*?)\n\}}$", text, re.S | re.M)
    if not m:
        return ""
    lines = [x[2:] if x.startswith("  ") else x for x in m.group(1).split("\n") if x.strip() and "shellcheck" not in x]

    def plain(m):
        kept = re.findall(r"\w+=(?:\"[^\"]*\"|\S+)", m.group(2))
        return m.group(1) + ("; ".join(kept) + (m.group(3) if m.group(3) == ";" else "") if kept else "")

    lines = [re.sub(r"(^\s*|; )local ([^;\n]*)(;|$)", plain, x).replace("; ;", ";") for x in lines]
    return "\n".join(x.lstrip() if x.startswith(" ") and not x.startswith("  ") else x for x in lines if x.strip()).strip("\n")


def said(out: str, step: str) -> str:
    """What a step answered: its last run, when it ran twice."""
    m = re.findall(rf"^== {re.escape(step)}, [0-9:]+\n(.*?)\n   done in", out, re.S | re.M)
    return "\n".join(x[2:] if x.startswith("  ") else x for x in m[-1].split("\n")) if m else ""


def time_of(sec: int) -> str:
    """A length of time in words."""
    return f"{sec // 60} min {sec % 60} s" if sec >= 60 else f"{sec} s"


def runbook(kit: str, system: str, text: str, out: str, after: str, took: dict[str, int], m: dict) -> str:
    """The runbook of a build, from its script, what it answered (out), what the final tests answered after the restart (after), and its times."""
    y, k, f = SYSTEMS[system], KITS[kit], file(kit, system)
    ha, server = kit.endswith("-ha") and kit not in MORE, m.get("for") == "server"
    todo, sha, total = steps(text, server), hashlib.sha256(text.encode()).hexdigest(), sum(took.values())
    listed, why = SAYS[(kit, system)]
    before = "\n".join(x for x in out.split("\n\n== disks,")[0].strip().split("\n") if re.match(r"  (OK|LOOK|KO) |==|Ready", x))
    env, user = "FOR=server " if server else "", str(m.get("ndbuser") or "ndb")
    named = "ndb" if user == "none" else user
    mine, home = kit in MORE, k["home"]
    names = {"rocky": "`dl.rockylinux.org` or your Rocky Linux mirror (its CRB repository too), and EPEL", "ubuntu": "the Ubuntu packages"}[y["id"]]
    words = _words(kit, system) if mine else {}
    sites = "`github.com`" + (", `pypi.org`, `files.pythonhosted.org`, `www.haproxy.org`" if ha else "")
    sites = words.get("sites", sites)
    g = PG.get(major(kit)) or PG["18"]
    build = words.get("build") or f"PostgreSQL {g['v']}, pgvector 0.8.1, PostGIS 3.6.1, pgBackRest 2.59" + (
        f", etcd {g['etcd']}, Patroni {g['patroni']}, HAProxy {m.get('haproxy') or ha_of(kit, system)[0]} and Keepalived {ha_of(kit, system)[1]}" if ha else ""
    )
    aim = (
        f"a server to use now: {k['engine']} runs, and starts with the VM"
        if server
        else f"the image NDB needs for a **{k['profile']}** software profile: everything installed, tested, and **stopped**"
    )
    p = [
        f"""# {kit} on {y["label"]}: the runbook

One VM, from an empty {y["label"]} to {aim}. It holds {build}.

Made by IT Factory {__version__} from the build of {m["day"]} on `{m["host"]}` ({m["system"]}), started by {m["by"]}. Two files go together:

| File | What it is |
|---|---|
| `{f}` | The script. It does everything below, in this order, with the same checks |
| `{f.replace(".sh", ".md")}` | This page, made from the script and from the answers of that build |

**NDB {NDB}:** {"listed" if listed else "**not listed**"}, {why}. {words.get("note", QUALIFIED)}

## 1. The VM

| | At least | Why |
|---|---|---|
| System | {y["label"]}, x86_64 | {"The versions are those NDB " + NDB + " lists for it" if listed else "For tests: NDB " + NDB + " does not list it"} |
| vCPU, memory | 2 vCPU, 4 GB (4 vCPU and 8 GB build faster) | The compilers |
| Disk 1 | {words.get("disk", "30")} GB | The system, and the sources during the build |
| Disk 2, **empty** | 10 GB | The software, on `{home}`: NDB wants it apart from the system |
| 4 + 2 more disks, empty, only if you want them | The same size in each group | Data striped over 4 on `{k["data"]}`, logs over 2 on `{k["logs"]}`{"" if server else ". An image does not need them"} |
| Access | SSH, and a user with `sudo` | |
| Network | HTTPS to {sites} and {names}, straight or through a proxy | The sources and the packages |

## 2. Get on the server

**On your PC**, in the folder of the two files:

```bash
read -rp "Address of the VM: " VM
read -rp "User with sudo on it: " VMUSER
scp {f} "$VMUSER@$VM:"
ssh "$VMUSER@$VM"
```

**On the VM**, check that the script arrived whole:

```bash
echo "{sha}  {f}" | sha256sum -c
```

**It must answer** `{f}: OK`.

## 3. The quick way: let the script do it

**1. Look first.** It reads the VM and says which disk it would use for what. It changes nothing.

```bash
sudo {env}bash {f} check
```

**Check:** the last line is `Ready. Nothing was changed.` Behind a proxy, put it in front of every command of the script: `sudo {env}PROXY=http://proxy.lab.example:3128 bash {f} check`

**2. Build.** It shows the disks it will format and waits until you type `FORMAT`. Use `tmux`, so that a lost connection does not stop it.

```bash
tmux new -s build
```

```bash
sudo {env}bash {f} all
```

**Check:** near the end, `ALL GOOD`.

**3. Restart, then test again.** {k["engine"] + " must come back by itself." if server else "This is the test that proves nothing starts by itself."}

```bash
sudo reboot
```

```bash
sudo {env}bash {f} validate
```

**Check:** `ALL GOOD` again. {"The server is ready" if server else "The VM is ready for NDB"}: go to [part 6](#6-{"use-it" if server else "give-it-to-ndb"}).

**Other ways to run it:**

| You want | Command |
|---|---|
| To name the disks yourself | `sudo {env}SOFTWARE_DISK=sdb DATA_DISKS="sdc sdd sde sdf" LOG_DISKS="sdg sdh" bash {f} all` |
| To go on after a failure | `sudo {env}bash {f} from {"names" if mine else "geo"}` (with the step it named) |
| The list of the steps | `sudo {env}bash {f} steps` |

## 4. The same, step by step

One step at a time, in this order. The script runs the step, then its check, and stops there. **Do not go on after a line that says `KO`.**

Under each step are the commands it runs, to read them or to type them yourself. To type them, open a root shell and load the settings first; nothing runs yet:

```bash
sudo -i
```

```bash
S=$(ls /home/*/{f} /root/{f} 2>/dev/null | head -1)
source <(sed '/ the checks before$/,$d' "$S"); set +eu
```
"""
    ]
    for i, x in enumerate(todo, 1):
        s = x["k"]
        p.append(f"""### 4.{i} {x["t"]}

{x["why"]}

**Run it, with its check** ({time_of(took.get(s, 0))} on {m["cpu"]} vCPU):

```bash
sudo {env}bash {f} only {s}
```

**The commands:**

```bash
{body(text, "do_" + s)}
```

**The check:**

```bash
{body(text, "ok_" + s)}
```

**It answered:**

```text
{said(out, s)}
```
""")
    p.append(f"""## 5. The final tests

After the restart, on the VM:

```bash
sudo {env}bash {f} validate
```

**It answered** (every line must say `OK`; a `LOOK` line is something left to you):

```text
{after.strip()}
```
""")
    p.append(
        (words["use"] if server else words["give"].replace("@FILE@", f).replace("@NDB_FIRST@", _ndb_first(user, {"mysql": "mysql_database"}.get(kit, ""), " -u mysql")).replace("@NDB_USER@", named))
        if mine
        else """## 6. Use it

A first user, then a database of its own. The first command asks for the password of the user:

```bash
read -rp "Name of the user: " DBUSER
sudo -u postgres /opt/pgsql/@PGM@/bin/createuser --createdb --pwprompt "$DBUSER"
sudo -u postgres /opt/pgsql/@PGM@/bin/createdb --owner "$DBUSER" "$DBUSER"
```

**Check:** `sudo -u postgres /opt/pgsql/@PGM@/bin/psql -l` shows the database. Stop, start and look: `systemctl stop postgresql`, `systemctl start postgresql`, `systemctl status postgresql`.
"""
        if server
        else f"""## 6. Give it to NDB

By hand until IT Factory does it (planned for 2.9). {_ndb_first(user, "postgres_database", ha=ha)}
Then, in NDB:

1. NDB registers a PostgreSQL that runs, with its WAL on. Start one for the time of the registration (step 2 stops it). It never starts with the VM:

```bash
sudo bash {f} register-on
```

2. **Database Server VMs**, **List**, **Register**, **PostgreSQL**. Give the address of the VM, the user `{named}` with its password or key, and **PG Home**: `/opt/pgsql/{major(kit)}`. Then:

```bash
sudo bash {f} register-off
```

3. **Profiles**, **Software**, **Create**, **PostgreSQL**, **{"HA Instance" if ha else "Instance"}**, with this VM.
4. Keep the same SSH key or password for every version of the profile: NDB uses the one of the latest version for all of them (ERA-71763).

**Check:** the profile is **Ready**, then deploy a small test database from it.
"""
    )
    p.append(
        f"""## 7. If a step stops

The script says which step, shows the end of its log, and leaves everything as it is.

| You see | Do this |
|---|---|
| `KO … is not the commit …` or a SHA-256 that differs | Stop. The source is not the one that was tested. Do not go around it |
| `does not reach …` | Give the proxy with `PROXY=`, or a pack of the sources with `SOURCES_URL=` (IT Factory keeps one in its library after a build) |
| `… empty disks: name them` | Name them with `SOFTWARE_DISK`, `DATA_DISKS`, `LOG_DISKS` |
| `KO something listens on {k["port"]}` | A database was already there: use a clean VM |
| A compiler error | The whole log is in `/var/log/{kit}-build.log.STEP`. Then `from STEP` |

## 8. This build

| Step | Time |
|---|---|
"""
        + "\n".join(f"| {x['t']} | {time_of(took.get(x['k'], 0))} |" for x in todo)
        + f"""
| **All** | **{time_of(total)}** |

What the script said before it started:

```text
{before}
```
"""
    )
    return "\n".join(p).replace("@PGM@", "" if mine else major(kit))
