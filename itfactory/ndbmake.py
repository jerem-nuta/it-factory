"""2.6e: a PostgreSQL database made by NDB 2.12, single VM or high availability (Patroni).

The requests are those Jerem's NDB 2.12 gave on 21 December 2026 (its API Equivalent: a single VM at 10:20, high availability at 10:23, the
sharing at 10:45 and 13:20, the delete at 13:22). The addresses are those of Nutanix's own Terraform provider, and POST /policy/access was read
in his browser (13:20). Samples 1 to 7 of 2.6e, taken as validated by Jerem at 18:32 ("Ok").

Who runs it (10:11: "when someone can asks with his specific account a database it will use his own name, as well as if someone need to do it
for another person so then the workflow will be to add the request user in ndb and share elements with him"):
- the person who asks, with their own NDB login, typed at Run and never kept: NDB records them as the owner;
- someone for another person: the NDB account of IT Factory (the one that reads, Super Admin), then the database is shared with that person
  in NDB, at the level of its tag.
And with an Active Directory group, in NDB, at the second level of its tag (21 December, 23:04): who manages Databases picks any group of AD,
anyone else one of the AD groups they are in.

Before anything is sent, the passwords are made and saved: in the vault for admins, and in the owner's My secrets. Each step is shown first
(Check before running) and kept in a task, as IT operations does.
"""

import datetime as dt
import re
import secrets
import string
import threading
import time

import httpx

from . import accfor, crypto, db, tasks, web
from .core import Stop, get_setting, put_setting, record
from .net import Refused
from .tables import Account, AccountPassword, Element, PersonalSecret, new_id, now

ENGINE = "postgres_database"
# 2.6e (21 December, 23:24: "prepare for other databases next"): the engines of NDB. PostgreSQL is ready; each other one waits for the requests of
# its forms on Jerem's NDB 2.12 (their API Equivalent), then gets its own BUILD and its own part of the form. Its databaseType is its key.
ENGINES = {
    "postgres_database": {"name": "PostgreSQL", "ready": True, "port": 5432, "ha": "Patroni, HAProxy and a virtual IP"},
    "oracle_database": {"name": "Oracle", "ready": False, "port": 1521, "ha": "RAC, or Data Guard (add-on)"},
    "sqlserver_database": {"name": "SQL Server", "ready": False, "port": 1433, "ha": "Always On availability group"},
    "mysql_database": {"name": "MySQL", "ready": False, "port": 3306, "ha": ""},
    "mariadb_database": {"name": "MariaDB", "ready": False, "port": 3306, "ha": ""},
    "mongodb_database": {"name": "MongoDB", "ready": False, "port": 27017, "ha": "replica set"},
}
RULES = "dbrules"  # Administration, Databases: the setting; what it does not say is DEFAULTS
KEY = "dbmade"  # the databases IT Factory asked NDB for: {id: {...}}
TAGS = ("Lab", "Staging", "Production")
SHARE = {"Lab": ("FULL", "FULL"), "Staging": ("FULL", "VIEW"), "Production": ("VIEW", "VIEW")}  # the owner, an AD group (13:20, proposed)
KEPT = {"Lab": 0, "Staging": 7, "Production": 7}  # days the backups of a deleted database stay (13:22, 13:24)
LEVELS = ("VIEW", "MANAGE", "FULL")  # of an entity sharing in NDB 2.11 and later
DEFAULTS = {"share": {k: list(v) for k, v in SHARE.items()}, "kept": dict(KEPT), "longest": {"Lab": 0, "Staging": 90, "Production": 90},
            "engines": {ENGINE: True}, "maxSize": {"Lab": 0, "Staging": 0, "Production": 0}, "maxAdd": 0, "snapshot": "17:00"}  # 0: no limit


def rules(s) -> dict:
    """The rules of Administration, Databases, over the defaults."""
    got = get_setting(s, RULES, {}) or {}
    out = {k: (dict(v) | (got.get(k) or {}) if isinstance(v, dict) else got.get(k, v)) for k, v in DEFAULTS.items()}
    return out


def check_rules(r: dict) -> list[str]:
    """What is wrong in rules an admin sends."""
    bad = []
    for tag in TAGS:
        lv = (r.get("share") or {}).get(tag) or []
        if len(lv) != 2 or any(x not in LEVELS for x in lv):
            bad.append(f"{tag}: the owner and the AD group get VIEW, MANAGE or FULL.")
        kept, longest = (r.get("kept") or {}).get(tag), (r.get("longest") or {}).get(tag)
        if not isinstance(kept, int) or not 0 <= kept <= 365 or not isinstance(longest, int) or not 0 <= longest <= 365 or (kept and longest < kept):
            bad.append(f"{tag}: the backups are kept 0 to 365 days, and longer at most at least as long.")
        size = (r.get("maxSize") or {}).get(tag)
        if not isinstance(size, int) or not 0 <= size <= 65536:
            bad.append(f"{tag}: the largest size is 0 (no limit) to 65536 GB.")
    if not isinstance(r.get("maxAdd"), int) or not 0 <= r["maxAdd"] <= 16384:
        bad.append("Added at once: 0 (no limit) to 16384 GB.")
    for k, on in (r.get("engines") or {}).items():
        if k not in ENGINES or not isinstance(on, bool) or (on and not ENGINES[k]["ready"]):
            bad.append(f"{ENGINES.get(k, {}).get('name', k)} is not ready in IT Factory yet.")
    if not re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", str(r.get("snapshot", ""))):
        bad.append("The snapshot time is HH:MM.")
    return bad
INLINE = False  # tests: run in the request instead of a thread
WAIT, EVERY = 3 * 3600, 15  # an operation of NDB is followed 3 hours at most, every 15 seconds
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,62}")
GROUPS = "/groups"  # the groups of NDB: the address is to confirm on Jerem's NDB 2.12
STEPS = ("Passwords made and saved", "NDB creates the database", "Its progress", "Tags", "The owner in NDB", "Shared with the owner", "Shared with the AD group")


# ---------- calls to NDB

def call(c: httpx.Client, base: str, method: str, path: str, auth, body=None) -> tuple[int, object]:
    """One call to NDB. The tests replace this function with a stand-in NDB."""
    r = c.request(method, base + path, auth=auth, json=body, headers={"Accept": "application/json"})
    try:
        return r.status_code, r.json() if r.content else {}
    except ValueError:
        return r.status_code, {"message": r.text[:300]}


def _ndb(s, ndb_id: str) -> tuple[Element, dict]:
    e = s.get(Element, ndb_id)
    cfg = ((e.meta or {}).get("ndb") or {}) if e else {}
    if e is None or not cfg.get("url"):
        raise Stop(404, "This NDB is not in Components, or its address is not set.")
    return e, cfg


def reader(s, cfg: dict) -> httpx.BasicAuth:
    """The NDB account of IT Factory: the vault account that reads this NDB (Super Admin, 10:07 and 10:09)."""
    from .automation import _account
    return httpx.BasicAuth(*_account(s, {"acc": cfg.get("acc", ""), "env": cfg.get("env", ""), "name": "NDB"}))


def _said(body) -> str:
    if isinstance(body, dict):
        return str(body.get("message") or body.get("errorMessage") or body.get("reason") or body.get("error") or "")[:300]
    return ""


def ask(s, cfg: dict, method: str, path: str, auth=None, body=None, ok=(200, 201, 202)) -> object:
    """One call to this NDB; NDB's own words when it refuses."""
    web.check_target(cfg["url"])
    try:
        with web.client(web.published_cas(s), timeout=60) as c:
            st, got = call(c, cfg["url"].rstrip("/"), method, "/era/v0.9" + path, auth or reader(s, cfg), body)
    except httpx.HTTPError as x:
        raise Refused(f"NDB cannot be reached. {web.why(x)}") from None
    if st == 401:
        raise Refused("NDB refused the user name or the password.")
    if st not in ok:
        raise Refused(f"NDB answered {st}" + (f": {_said(got)}" if _said(got) else "."))
    return got


def _rows(got) -> list:
    if isinstance(got, list):
        return got
    return next((got[k] for k in ("entities", "data", "profiles") if isinstance(got, dict) and isinstance(got.get(k), list)), [])


# ---------- what the form offers

def choices(s, ndb_id: str, engine: str = ENGINE) -> dict:
    """The profiles of PostgreSQL on this NDB, its service levels and its Nutanix clusters: the choices of the form, read now."""
    _e, cfg = _ndb(s, ndb_id)
    if engine not in ENGINES or not ENGINES[engine]["ready"]:
        raise Stop(400, f"{ENGINES.get(engine, {}).get('name', engine)} is not ready in IT Factory yet.")
    profiles = _rows(ask(s, cfg, "GET", f"/profiles?engine={engine}"))
    out: dict = {"software": [], "compute": [], "network": [], "params": []}
    kinds = {"software": "software", "compute": "compute", "network": "network", "database_parameter": "params"}
    for p in profiles:
        k = kinds.get(str(p.get("type", "")).lower())
        eng = str(p.get("engineType") or engine)
        if not k or (k != "compute" and eng != engine):
            continue
        row = {"id": p.get("id"), "name": p.get("name"), "topology": str(p.get("topology") or "ALL").lower(), "status": p.get("status", "")}
        if k == "software":
            row["versions"] = [{"id": v.get("id"), "name": v.get("name"), "published": bool(v.get("published")), "deprecated": bool(v.get("deprecated"))}
                               for v in p.get("versions") or []]
        if k == "compute":
            props = {x.get("name"): x.get("value") for v in (p.get("versions") or [{}])[:1] for x in v.get("properties") or []}
            row |= {"vcpu": props.get("CPUS"), "cores": props.get("CORE_PER_CPU"), "mem": props.get("MEMORY_SIZE")}
        out[k].append(row)
    out["slas"] = [{"id": x.get("id"), "name": x.get("name")} for x in _rows(ask(s, cfg, "GET", "/slas"))]
    out["clusters"] = [{"id": x.get("id"), "name": x.get("name")} for x in _rows(ask(s, cfg, "GET", "/clusters"))]
    return out


def password(n: int = 20) -> str:
    """A password NDB takes for PostgreSQL: a letter first, and no ^ ' ; (the guide of PostgreSQL 2.12, p. 6)."""
    more = "-_.!@#%+="
    pick = string.ascii_letters + string.digits + more
    while True:
        p = secrets.choice(string.ascii_letters) + "".join(secrets.choice(pick) for _ in range(n - 1))
        if any(ch.isdigit() for ch in p) and any(ch in more for ch in p) and any(ch.islower() for ch in p) and any(ch.isupper() for ch in p):
            return p


# ---------- the request NDB takes (as Jerem's NDB 2.12 sends it)

def _snap(at: str) -> dict:
    h, _, m = (at or "17:00").partition(":")
    return {"hours": int(h), "minutes": int(m or 0), "seconds": 0}


def provision(f: dict, db_password: str, vm_password: str, ssh_key: str) -> dict:
    """The body of POST /databases/provision for PostgreSQL, single VM or high availability."""
    ha, more = bool(f.get("ha")), f.get("more") or {}
    day = str(now().day)
    sched = {"snapshotTimeOfDay": _snap(f.get("snapshot", "17:00")),
             "continuousSchedule": {"enabled": True, "logBackupInterval": int(more.get("logEvery", 30)), "snapshotsPerDay": 1},
             "weeklySchedule": {"enabled": True, "dayOfWeek": "MONDAY"}, "monthlySchedule": {"enabled": True, "dayOfMonth": day},
             "quartelySchedule": {"enabled": True, "startMonth": "JANUARY", "dayOfMonth": day},  # NDB's own spelling
             "yearlySchedule": {"enabled": False, "dayOfMonth": 31, "month": "DECEMBER"}}
    tm = {"name": f"{f['name']}_TM", "description": "", "schedule": sched, "tags": [], "autoTuneLogDrive": True}
    args = [("listener_port", str(more.get("port", 5432))), ("database_size", str(int(f["size"]))), ("auto_tune_staging_drive", True),
            ("allocate_pg_hugepage", False), ("cluster_database", False), ("cte_intent", True), ("ensure_vm_host_distribution", False),
            ("enable_peer_auth", False), ("enable_tde", False), ("db_user", more.get("user", "postgres")), ("db_password", db_password),
            ("database_names", f.get("db") or f["name"])]
    if more.get("collate"):
        args += [("lc_collate", more["collate"]), ("lc_ctype", more.get("ctype") or more["collate"])]
    body: dict = {"databaseType": ENGINE, "name": f["name"], "softwareProfileId": f["software"], "softwareProfileVersionId": f["version"],
                  "computeProfileId": f["compute"], "networkProfileId": f["network"], "dbParameterProfileId": f["params"],
                  "createDbserver": True, "nxClusterId": f["cluster"], "sshPublicKey": ssh_key, "vmPassword": vm_password, "autoTuneStagingDrive": True}
    if not ha:
        tm["slaId"] = f["sla"]
        args.append(("dbserver_description", f.get("desc", "")))
        body |= {"nodeCount": 1, "clustered": False, "nodes": [{"properties": [], "vmName": f["vm"], "networkProfileId": f["network"]}]}
    else:
        nodes = f["nodes"]
        tm["slaDetails"] = {"primarySla": {"slaId": f["sla"], "nxClusterIds": sorted({n["cluster"] for n in nodes}, key=[n["cluster"] for n in nodes].index)}}
        args = args[:1] + [("proxy_read_port", str(more.get("readPort", 5001))), ("proxy_write_port", str(more.get("writePort", 5000)))] + args[1:]
        args += [("deploy_haproxy", True), ("failover_mode", "Automatic"), ("node_type", "database"), ("enable_synchronous_mode", bool(more.get("sync", True))),
                 ("provision_virtual_ip", True), ("archive_wal_expire_days", str(more.get("walDays", 2))), ("backup_policy", "primary_only"),
                 ("cluster_name", f["name"]), ("patroni_cluster_name", more.get("patroni", "patroni"))]
        if more.get("archive"):
            args.append(("remote_archive_destination", more["archive"]))
        proxies = [{"properties": [{"name": "node_type", "value": "haproxy"}], "vmName": f"{f['name']}_haproxy{i}", "nxClusterName": None,
                    "nxClusterId": f.get("proxyCluster") or nodes[0]["cluster"], "ipInfos": None} for i in (1, 2)]
        dbs = [{"vmName": n["vm"], "properties": [{"name": "role", "value": n.get("role", "Secondary")}, {"name": "failover_mode", "value": "Automatic"},
                                                    {"name": "node_type", "value": "database"}]
                + ([{"name": "remote_archive_destination", "value": more["archive"]}] if more.get("archive") else []),
                "nxClusterName": None, "networkProfileId": f["network"], "computeProfileId": f["compute"], "nxClusterId": n["cluster"]} for n in nodes]
        body |= {"nodeCount": len(proxies) + len(dbs), "clustered": True, "nodes": proxies + dbs}
    body["timeMachineInfo"] = tm
    body["actionArguments"] = [{"name": k, "value": v} for k, v in args]
    return body


BUILD = {ENGINE: provision}  # the request of each ready engine; the others come with the requests of their forms


# ---------- the check

def check(s, c, f: dict) -> dict:
    """What would be done, in order, and what stops it. Nothing is written."""
    problems = []
    if not NAME.fullmatch(f.get("name", "")):
        problems.append("A name in NDB starts with a letter, then letters, digits, - and _ (63 at most).")
    if f.get("tag") not in TAGS:
        problems.append("Choose the tag: Lab, Staging or Production.")
    try:
        if int(f.get("size") or 0) < 1:
            problems.append("Give the size, in GB.")
    except ValueError:
        problems.append("The size is a number of GB.")
    for k, what in (("software", "a software profile"), ("version", "its version"), ("compute", "a compute profile"), ("network", "a network profile"),
                    ("params", "a profile of database parameters"), ("sla", "a service level"), ("cluster", "the Nutanix cluster")):
        if not f.get(k):
            problems.append(f"Choose {what}.")
    if f.get("ha"):
        nodes = f.get("nodes") or []
        if len(nodes) < 3 or sum(n.get("role") == "Primary" for n in nodes) != 1:
            problems.append("High availability: three database VMs at least, one of them Primary.")
    elif not NAME.fullmatch(f.get("vm", "")):
        problems.append("Give the name of the VM.")
    _e, _cfg = _ndb(s, f.get("ndb", ""))
    made = get_setting(s, KEY, {})
    if any(x.get("ndb") == f.get("ndb") and x.get("name", "").lower() == f.get("name", "").lower() and x.get("state") != "deleted" for x in made.values()):
        problems.append(f"{f.get('name')} is asked already on this NDB.")
    owner = (f.get("for") or c.me).strip()
    own = owner == c.me and bool(f.get("own", True))
    r = rules(s)
    lv = r["share"].get(f.get("tag", ""), ["VIEW", "VIEW"])
    engine = f.get("engine") or ENGINE
    if engine not in ENGINES or not ENGINES[engine]["ready"] or not r["engines"].get(engine):
        problems.append(f"{ENGINES.get(engine, {}).get('name', engine)} is not offered: Administration, Databases.")
    top = r["maxSize"].get(f.get("tag", ""), 0)
    if top and str(f.get("size") or "0").isdigit() and int(f.get("size") or 0) > top:
        problems.append(f"In {f.get('tag')}, a database is {top} GB at most.")
    steps = [{"what": STEPS[0], "how": f"in the My secrets of {owner}, and in the vault for admins"},
             {"what": STEPS[1], "how": "POST /era/v0.9/databases/provision, " + ("with your own NDB login" if own else "with the NDB account of IT Factory")},
             {"what": STEPS[2], "how": "GET /era/v0.9/operations/…"},
             {"what": STEPS[3], "how": f"Owner: {owner} · Environment: {f.get('tag', '')} · PATCH /era/v0.9/databases/…"}]
    if not own:
        steps += [{"what": STEPS[4], "how": f"{owner}: found in NDB, else said"}, {"what": STEPS[5], "how": f"{lv[0]} · POST /era/v0.9/policy/access"}]
    if f.get("group"):
        steps.append({"what": STEPS[6], "how": f"{f['group']}: {lv[1]}, found in NDB by its name"})
    return {"steps": steps, "problems": problems, "own": own, "owner": owner}


# ---------- the run

def start(s, c, f: dict, login: str = "", password_: str = "") -> str:
    """Check, keep the ask, begin the task and run it (in a thread). Gives the task id. The person's NDB password lives in memory only."""
    plan = check(s, c, f)
    if plan["problems"]:
        raise Stop(400, plan["problems"][0], problems=plan["problems"])
    if plan["own"] and not (login and password_):
        raise Stop(400, "Type your NDB user name and password: NDB then records you as the owner.")
    did = new_id()
    made = get_setting(s, KEY, {})
    made[did] = {"ndb": f["ndb"], "name": f["name"], "tag": f["tag"], "owner": plan["owner"], "by": c.me, "group": f.get("group", ""), "engine": f.get("engine") or ENGINE, "ha": bool(f.get("ha")),
                 "state": "asked", "at": now().isoformat(timespec="seconds"), "form": {k: v for k, v in f.items() if k not in ("password",)}}
    put_setting(s, KEY, made)
    tid = tasks.begin(s, "ndb-make", did, f"New database {f['name']}", by=c.me, steps=len(plan["steps"]), see="admin")
    c.audit("Database asked", f["name"], f"{f['tag']}, for {plan['owner']}, " + ("with their own NDB login" if plan["own"] else "with the NDB account of IT Factory"))
    s.commit()
    auth = httpx.BasicAuth(login, password_) if plan["own"] else None
    if INLINE:
        run(tid, did, auth)
    else:
        threading.Thread(target=run, args=(tid, did, auth), daemon=True).start()
    return tid


def _save_passwords(s, x: dict, db_pw: str, vm_pw: str) -> str:
    """The two passwords, in the vault (admins only) and in the owner's My secrets, before NDB has them. Gives the SSH public key to send."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519
    use = accfor.free(s, "postgres", accfor.words("PostgreSQL", x["name"]), getattr(s.get(Element, x["ndb"]), "name", x["ndb"][:8]))
    a = Account(id=new_id(), name="postgres", use=use, descr=f"PostgreSQL {x['name']}, made by NDB for {x['owner']}", restricted=True, pw_mode="one", cats=["Database"])
    s.add(a)
    s.flush()
    s.add(AccountPassword(account_id=a.id, env="", secret=crypto.box().seal(db_pw, f"account password:{a.id}:")))
    for what, value, user in ((f"{x['name']} database", db_pw, "postgres"), (f"{x['name']} VM", vm_pw, "era")):
        p = PersonalSecret(id=new_id(), owner=x["owner"], name=what[:120], type="Password", public=user)
        p.secret = crypto.box().seal(value, f"personal secret:{p.id}")
        s.add(p)
    mine = s.get(PersonalSecret, x["form"].get("sshKey") or "")
    if mine is not None and mine.owner == x["owner"] and mine.type.startswith("SSH key") and mine.public.startswith("ssh-"):
        return mine.public  # an SSH key of the owner's My secrets
    key = ed25519.Ed25519PrivateKey.generate()
    pub = key.public_key().public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH).decode() + f" {x['name']}"
    priv = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH, serialization.NoEncryption()).decode()
    k = PersonalSecret(id=new_id(), owner=x["owner"], name=f"{x['name']} SSH key"[:120], type="SSH key, Ed25519", public=pub)
    k.secret = crypto.box().seal(priv, f"personal secret:{k.id}")
    s.add(k)
    return pub


def _tag(s, cfg: dict, name: str) -> str:
    """The id of a tag of databases in NDB, made when it is not there (with the NDB account of IT Factory)."""
    for t in _rows(ask(s, cfg, "GET", "/tags?entityType=DATABASE")):
        if str(t.get("name", "")).lower() == name.lower():
            return str(t.get("id"))
    got = ask(s, cfg, "POST", "/tags", body={"name": name, "description": "Written by IT Factory", "entityType": "DATABASE", "required": False, "status": "ENABLED"})
    return str((got or {}).get("id", "")) if isinstance(got, dict) else ""


def _user(s, cfg: dict, who: str) -> str:
    """The NDB user of this person (by their user name, without the domain), or ''."""
    short = who.split("@")[0].lower()
    for u in _rows(ask(s, cfg, "GET", "/users")):
        if str(u.get("username", "")).split("@")[0].lower() == short:
            return str(u.get("id"))
    return ""


def _short(name: str) -> str:
    """LAB, then a backslash, then Network; Network@lab.example and CN=Network,OU=… are all Network."""
    n = str(name or "").strip()
    if n.upper().startswith("CN="):
        n = n[3:].split(",")[0]
    return n.split("\\")[-1].split("@")[0].lower()


def _group(s, cfg: dict, names: list[str]) -> str:
    """The id in NDB of the first of these AD groups that NDB knows, or ''."""
    want = [_short(n) for n in names]
    found = {_short(g.get("name") or g.get("groupName") or ""): str(g.get("id")) for g in _rows(ask(s, cfg, "GET", GROUPS))}
    return next((found[w] for w in want if w in found), "")


def _share(s, cfg: dict, entity: str, level: str, user: str = "", group: str = "", why: str = "") -> str:
    """POST /policy/access. A Super Admin user or group is refused by NDB: they see everything already."""
    body = {"entityType": "DATABASE", "entityId": entity, "userId": user or None, "groupId": group or None, "accessLevel": level, "description": why}
    try:
        ask(s, cfg, "POST", "/policy/access", body=body)
    except Refused as x:
        if "super admin" in str(x).lower():
            return "sees everything already (Super Admin)"
        raise
    return level


def _follow(s, cfg: dict, op: str, auth, work, i: int = 3, n: int = len(STEPS)) -> None:
    """GET /operations/{id} until it ends; the steps of NDB said in the task."""
    end = time.monotonic() + WAIT
    while time.monotonic() < end:
        got = ask(s, cfg, "GET", f"/operations/{op}", auth)
        st = str((got or {}).get("status", "")).upper() if isinstance(got, dict) else ""
        pct = (got or {}).get("percentageComplete") if isinstance(got, dict) else None
        if st in ("5", "SUCCESS", "COMPLETED") or str(pct) == "100":
            return
        if st in ("4", "FAILED", "FAILURE", "ABORTED", "STOPPED"):
            raise Refused("NDB stopped the operation" + (f": {_said(got)}" if _said(got) else "") + ". Its VMs are where NDB left them.")
        work.step(f"NDB: {pct or 0} %", i, n)
        if not INLINE:
            time.sleep(EVERY)
    raise Refused("NDB did not end the operation in 3 hours: it goes on in NDB, IT Factory stopped following it.")


def run(task_id: str, did: str, auth) -> None:
    """The steps of one ask, in order. A step that fails ends the task with NDB's own words; what was done stays."""
    work = tasks.Work(task_id)
    work.start()
    with db.session() as s:
        made = get_setting(s, KEY, {})
        x = made.get(did)
        if x is None:
            work.end("failed", "This ask is not kept any more.")
            return
        f = x["form"]
        try:
            _e, cfg = _ndb(s, x["ndb"])
            work.step(STEPS[0], 1, len(STEPS))
            db_pw, vm_pw = password(), password()
            key = _save_passwords(s, x, db_pw, vm_pw)
            s.commit()
            work.step(STEPS[1], 2, len(STEPS))
            got = ask(s, cfg, "POST", "/databases/provision", auth, BUILD[f.get("engine") or ENGINE](f, db_pw, vm_pw, key))
            op = str((got or {}).get("operationId", "")) if isinstance(got, dict) else ""
            entity = str((got or {}).get("entityId") or (got or {}).get("id") or "") if isinstance(got, dict) else ""
            x |= {"state": "being made", "op": op, "entity": entity}
            put_setting(s, KEY, {**get_setting(s, KEY, {}), did: x})
            s.commit()
            if op:
                _follow(s, cfg, op, auth, work)
            work.step(STEPS[3], 4, len(STEPS))
            tags = [{"tagId": _tag(s, cfg, "Owner"), "tagName": "Owner", "value": x["owner"]}, {"tagId": _tag(s, cfg, "Environment"), "tagName": "Environment", "value": x["tag"]}]
            if entity:
                ask(s, cfg, "PATCH", f"/databases/{entity}", body={"tags": tags})
            shared = {}
            lv = rules(s)["share"].get(x["tag"], ["VIEW", "VIEW"])
            if auth is None and entity:  # for another person: they see it in NDB under their own name
                work.step(STEPS[4], 5, len(STEPS))
                uid = _user(s, cfg, x["owner"])
                if not uid:
                    raise Refused(f"{x['owner']} is not a user of NDB: the database is made but not shared with them. Add them in NDB (from the directory), then share it there.")
                work.step(STEPS[5], 6, len(STEPS))
                shared[x["owner"]] = _share(s, cfg, entity, lv[0], user=uid, why=f"IT Factory, for {x['owner']}")
            if x.get("group") and entity:  # the database stays made when NDB cannot share it with the group
                work.step(STEPS[6], 7, len(STEPS))
                try:
                    gid = _group(s, cfg, [x["group"]])
                    shared[x["group"]] = (_share(s, cfg, entity, lv[1], group=gid, why=f"IT Factory, for {x['owner']}") if gid
                                          else f"not shared: add the AD group {x['group']} in NDB")
                except Refused as why:
                    shared[x["group"]] = f"not shared: {why}"
            x |= {"state": "made", "shared": shared, "done": now().isoformat(timespec="seconds")}
            put_setting(s, KEY, {**get_setting(s, KEY, {}), did: x})
            record(s, x["by"], "", "Database made", x["name"], f"{x['tag']}, owner {x['owner']}" + (f", shared: {', '.join(f'{k} {v}' for k, v in shared.items())}" if shared else ""))
            s.commit()
            work.end("done", f"{x['name']} is made, owner {x['owner']}")
        except (Refused, Stop) as why:
            s.rollback()
            words = str(getattr(why, "message", "") or why)[:500]
            x = get_setting(s, KEY, {}).get(did, x) | {"state": "failed", "why": words}
            put_setting(s, KEY, {**get_setting(s, KEY, {}), did: x})
            record(s, x["by"], "", "Database not made", x["name"], words)
            s.commit()
            work.end("failed", words)


# ---------- 2.6e: after it is made: more storage, delete with its backups kept, keep longer, delete them now

TM_DELETE = "/tms/{tm}"  # the time machine of a deleted database: the address is to confirm on Jerem's NDB 2.12
KEEP_MAX = 90  # days after the delete, at most, that its backups may be kept
WARN = 3  # the owner is told from 3 days before; the day before in red
DEL_STEPS = ("Read in NDB", "NDB deletes the database", "Its progress", "Its VMs")


def row(s, did: str) -> dict:
    """One database IT Factory asked NDB for."""
    x = get_setting(s, KEY, {}).get(did)
    if x is None:
        raise Stop(404, "IT Factory did not ask NDB for this database.")
    return x


def _keep(s, did: str, x: dict) -> None:
    put_setting(s, KEY, {**get_setting(s, KEY, {}), did: x})


def may_change(c, x: dict, boss: bool) -> None:
    """Its owner (or who asked for it) in Lab and Staging; who manages Databases everywhere."""
    if boss:
        return
    if c.me not in (x.get("owner"), x.get("by")):
        raise Stop(403, "Only its owner, or who manages Databases, changes this database.")
    if x.get("tag") == "Production":
        raise Stop(403, "In Production, who manages Databases changes it: ask it in IT demands.")


def _login(c, x: dict, boss: bool, login: str, pw: str):
    """The person's own NDB login (typed, never kept); who manages Databases works with the NDB account of IT Factory."""
    if boss:
        return None
    if not (login and pw):
        raise Stop(400, "Type your NDB user name and password.")
    return httpx.BasicAuth(login, pw)


def _detail(s, cfg: dict, entity: str, auth=None) -> dict:
    got = ask(s, cfg, "GET", f"/databases/{entity}?detailed=true", auth)
    return got if isinstance(got, dict) else {}


def delete_plan(s, x: dict) -> dict:
    """What Delete does, in order, and how long its backups stay (by its tag)."""
    kept = rules(s)["kept"].get(x.get("tag", ""), 0)
    until = (now() + dt.timedelta(days=kept)).date().isoformat() if kept else ""
    steps = [{"what": DEL_STEPS[0], "how": "GET /era/v0.9/databases/…: its time machine and its VMs"},
             {"what": DEL_STEPS[1], "how": "DELETE /era/v0.9/databases/… · " + (f"its backups kept until {until}" if kept else "its backups too")},
             {"what": DEL_STEPS[2], "how": "GET /era/v0.9/operations/…"},
             {"what": DEL_STEPS[3], "how": ("the 3 database VMs and the 2 HAProxy VMs, with their disks and snapshots" if x.get("ha") else "its VM, with its disks and snapshots")}]
    problems = [] if x.get("state") == "made" else [f"{x.get('name')} is {x.get('state')}: only a made database is deleted."]
    return {"steps": steps, "problems": problems, "kept": kept, "until": until}


def delete_start(s, c, did: str, auth) -> str:
    """Begin the delete as a task, and run it (in a thread). Gives the task id."""
    x = row(s, did)
    plan = delete_plan(s, x)
    if plan["problems"]:
        raise Stop(400, plan["problems"][0])
    x |= {"state": "being deleted", "deletedBy": c.me}
    _keep(s, did, x)
    tid = tasks.begin(s, "ndb-delete", did, f"Delete database {x['name']}", by=c.me, steps=len(DEL_STEPS), see="admin")
    c.audit("Database delete asked", x["name"], f"{x['tag']}, " + (f"backups kept until {plan['until']}" if plan["kept"] else "backups deleted too"))
    s.commit()
    if INLINE:
        run_delete(tid, did, auth)
    else:
        threading.Thread(target=run_delete, args=(tid, did, auth), daemon=True).start()
    return tid


def _vms(s, cfg: dict, d: dict, x: dict) -> list[str]:
    """The DB server VMs of this database: its nodes, and for high availability its HAProxy VMs (found by their names)."""
    ids = [str(n.get("dbserverId")) for n in d.get("databaseNodes") or [] if n.get("dbserverId")]
    if x.get("ha"):
        names = {f"{x['name']}_haproxy1".lower(), f"{x['name']}_haproxy2".lower()}
        ids += [str(v.get("id")) for v in _rows(ask(s, cfg, "GET", "/dbservers")) if str(v.get("name", "")).lower() in names]
    return list(dict.fromkeys(ids))


def run_delete(task_id: str, did: str, auth) -> None:
    """The steps of a delete. When NDB refuses, the database stays made, with NDB's words on its row."""
    work = tasks.Work(task_id)
    work.start()
    n = len(DEL_STEPS)
    with db.session() as s:
        x = row(s, did)
        try:
            _e, cfg = _ndb(s, x["ndb"])
            kept = rules(s)["kept"].get(x["tag"], 0)
            work.step(DEL_STEPS[0], 1, n)
            d = _detail(s, cfg, x["entity"], auth)
            vms = _vms(s, cfg, d, x)
            work.step(DEL_STEPS[1], 2, n)
            got = ask(s, cfg, "DELETE", f"/databases/{x['entity']}", auth, {"delete": True, "remove": False, "softRemove": False, "forced": False,
                                                                           "deleteTimeMachine": not kept, "deleteLogicalCluster": True})
            op = str((got or {}).get("operationId", "")) if isinstance(got, dict) else ""
            if op:
                _follow(s, cfg, op, auth, work, 3, n)
            work.step(DEL_STEPS[3], 4, n)
            left = []
            for vm in vms:  # with the NDB account of IT Factory: a VM is removed whoever asked
                try:
                    v = ask(s, cfg, "DELETE", f"/dbservers/{vm}", body={"delete": True, "remove": False, "softRemove": False, "deleteVgs": True, "deleteVmSnapshots": True})
                    vop = str((v or {}).get("operationId", "")) if isinstance(v, dict) else ""
                    if vop:
                        _follow(s, cfg, vop, None, work, 4, n)
                except Refused as why:
                    left.append(f"{vm}: {why}")
            day = now()
            x |= {"state": "backups kept" if kept else "deleted", "deleted": day.isoformat(timespec="seconds"), "tm": str(d.get("timeMachineId") or ""),
                  "until": (day + dt.timedelta(days=kept)).date().isoformat() if kept else "", "told": 0, "why": "; ".join(left)}
            _keep(s, did, x)
            record(s, x.get("deletedBy", ""), "", "Database deleted", x["name"], (f"backups kept until {x['until']}" if kept else "with its backups")
                   + (f"; VMs left in NDB: {len(left)}" if left else ""))
            s.commit()
            work.end("done", f"{x['name']} is deleted" + (f", its backups kept until {x['until']}" if kept else ""))
        except (Refused, Stop) as why:
            s.rollback()
            words = str(getattr(why, "message", "") or why)[:500]
            x = row(s, did) | {"state": "made", "why": f"Not deleted: {words}"}
            _keep(s, did, x)
            record(s, x.get("deletedBy", ""), "", "Database not deleted", x["name"], words)
            s.commit()
            work.end("failed", words)


def keep_longer(s, c, did: str, until: str) -> dict:
    """Keep longer: a later date, 90 days after the delete at most."""
    x = row(s, did)
    if x.get("state") != "backups kept":
        raise Stop(400, "Its backups are not kept now.")
    try:
        day = dt.date.fromisoformat(until)
    except ValueError:
        raise Stop(400, "Give a date.") from None
    most = rules(s)["longest"].get(x.get("tag", ""), KEEP_MAX)
    last = (dt.datetime.fromisoformat(x["deleted"]) + dt.timedelta(days=most)).date()
    if day <= now().date() or day > last:
        raise Stop(400, f"A date after today, until {last.isoformat()} at most ({most} days after the delete).")
    x |= {"until": day.isoformat(), "told": 0}
    _keep(s, did, x)
    c.audit("Database backups kept longer", x["name"], f"until {x['until']}")
    s.commit()
    return x


def forget_backups(s, did: str, who: str) -> None:
    """Delete the time machine of a deleted database (with the NDB account of IT Factory): at its date, or at once (Delete now)."""
    x = row(s, did)
    _e, cfg = _ndb(s, x["ndb"])
    try:
        if x.get("tm"):
            ask(s, cfg, "DELETE", TM_DELETE.format(tm=x["tm"]), body={"delete": True, "forced": False})
    except Refused as why:
        x |= {"why": f"Backups not deleted: {why}"}
        _keep(s, did, x)
        record(s, who, "", "Database backups not deleted", x["name"], str(why))
        s.commit()
        raise
    x |= {"state": "deleted", "until": "", "why": "", "gone": now().isoformat(timespec="seconds")}
    _keep(s, did, x)
    record(s, who, "", "Database backups deleted", x["name"], "at their date" if who == "IT Factory" else "Delete now")
    s.commit()


def days_left(x: dict, today: dt.date | None = None) -> int:
    """Days until its backups are deleted."""
    return (dt.date.fromisoformat(x["until"]) - (today or now().date())).days if x.get("until") else 0


def tick(t: dt.datetime | None = None) -> None:
    """Each minute: tell from 3 days before, then the day before (Activity and syslog, once each); at the date, delete the backups."""
    today = (t or now()).date()
    with db.session() as s:
        for did, x in get_setting(s, KEY, {}).items():
            if x.get("state") != "backups kept" or not x.get("until"):
                continue
            left = days_left(x, today)
            if left <= 0:
                try:
                    forget_backups(s, did, "IT Factory")
                except (Refused, Stop):
                    pass  # said in Activity and on the row; tried again the next minute only after Keep longer or Delete now
                continue
            stage = 2 if left <= 1 else 1 if left <= WARN else 0
            if stage > x.get("told", 0):
                record(s, "IT Factory", "", "Database backups end soon", x["name"], f"{x['until']}, in {left} day{'s' if left > 1 else ''}, owner {x['owner']}")
                _keep(s, did, x | {"told": stage})
                s.commit()


STORAGE_STEPS = ("NDB adds the storage", "Its progress")


def storage(s, c, did: str, add: int, auth, pre: str = "", post: str = "") -> str:
    """POST /databases/{id}/update/extend-storage, as Jerem's NDB 2.12 sends it (11:48)."""
    x = row(s, did)
    if x.get("state") != "made":
        raise Stop(400, f"{x.get('name')} is {x.get('state')}.")
    top = rules(s)["maxAdd"] or 16384
    if not 1 <= add <= top:
        raise Stop(400, f"Give the GB to add, from 1 to {top}.")
    most = rules(s)["maxSize"].get(x.get("tag", ""), 0)
    now_ = int((x.get("form") or {}).get("size") or 0) + int(x.get("added") or 0)
    if most and now_ + add > most:
        raise Stop(400, f"In {x.get('tag')}, a database is {most} GB at most: {now_} GB now.")
    tid = tasks.begin(s, "ndb-storage", did, f"More storage for {x['name']}", by=c.me, steps=len(STORAGE_STEPS), see="admin")
    c.audit("Database storage asked", x["name"], f"+{add} GB")
    s.commit()
    work_dir = "/tmp"  # noqa: S108  on the database VM, as NDB sends it
    body = {"actionArguments": [{"name": "working_dir", "value": work_dir}, {"name": "pre_script_cmd", "value": pre}, {"name": "post_script_cmd", "value": post},
                                {"name": "data_storage_size", "value": add}, {"name": "skip_dr_check", "value": "false"}], "applicationType": x.get("engine") or ENGINE}

    def go():
        work = tasks.Work(tid)
        work.start()
        with db.session() as s2:
            y = row(s2, did)
            try:
                _e, cfg = _ndb(s2, y["ndb"])
                work.step(STORAGE_STEPS[0], 1, 2)
                got = ask(s2, cfg, "POST", f"/databases/{y['entity']}/update/extend-storage", auth, body)
                op = str((got or {}).get("operationId", "")) if isinstance(got, dict) else ""
                if op:
                    _follow(s2, cfg, op, auth, work, 2, 2)
                y |= {"added": int(y.get("added") or 0) + add}
                _keep(s2, did, y)
                record(s2, c.me, "", "Database storage added", y["name"], f"+{add} GB")
                s2.commit()
                work.end("done", f"{y['name']}: +{add} GB")
            except (Refused, Stop) as why:
                s2.rollback()
                words = str(getattr(why, "message", "") or why)[:500]
                record(s2, c.me, "", "Database storage not added", y["name"], words)
                s2.commit()
                work.end("failed", words)
    if INLINE:
        go()
    else:
        threading.Thread(target=go, daemon=True).start()
    return tid
