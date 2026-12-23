#!/usr/bin/env python3
"""The IT Factory updater: installs a signed update chosen in Administration, Updates, and goes back when asked or when it fails.

From 2.2 it also turns the add-ons on and off, as asked in Administration, Add-ons: only the actions of ADDONS, a fixed list of
the setup scripts of the add-ons, never a command typed in the page.

2.3b: with --logs it is the logs service (it-factory-logs.service, apart, so that it answers while an update runs): it makes
the zip asked in Maintenance, Logs with scripts/logs.py (secrets masked), readable by IT Factory only, kept one day.

It runs on the server as root, started by systemd when IT Factory leaves a request in /var/lib/it-factory-updates/requests.
IT Factory itself cannot change its own files: its container is read-only. This program only ever installs code from a Git tag
signed by a key listed in /etc/it-factory/update-signers, and that continues from the version in use.

Installed by scripts/install-updater.sh as /usr/local/sbin/it-factory-updater. Only the Python standard library is used.
"""

import contextlib
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

CONF = os.environ.get("ITFACTORY_UPDATER_CONF", "/etc/it-factory/updater.conf")
VERSION = "4"  # 2: add-ons (2.2); 3: Deployment and recovery (2.3b); 4: the scripts of NKP and of Docker Hub (2.7b)
ID = re.compile(r"^[a-f0-9]{16}$")
TAG = re.compile(r"^refs/tags/(release-([0-9]+\.[0-9]+[a-z]?))$")
PLAIN = re.compile(r"^refs/tags/v([0-9]+\.[0-9]+[a-z]?)$")  # a version that is not signed
# 2.2: the add-ons an admin turns on and off in Administration, Add-ons. Nothing else is ever run for them.
ADDONS = {
    ("flows", "on"): ["bash", "scripts/setup-flows.sh"],
    ("flows", "off"): ["bash", "scripts/setup-flows.sh", "off"],
    ("flows", "firewall"): ["bash", "scripts/setup-flows.sh", "firewall"],  # 2.3: the allowed senders in this server's firewall
    ("ztf", "on"): ["bash", "scripts/setup-ztf.sh"],
    ("ztf", "off"): ["bash", "scripts/setup-ztf.sh", "off"],
    ("registry", "on"): ["bash", "scripts/setup-registry.sh"],  # 2.7b: the container registry
    ("registry", "off"): ["bash", "scripts/setup-registry.sh", "off"],
}
ADDON_MAX = 80 * 60  # building ZTF the first time takes 10 to 20 minutes; a stuck build is stopped (the service allows 90)
# 2.3b: Deployment and recovery, asked by a maintenance admin. Each op runs scripts/ha.sh with arguments checked here, one
# by one, by their kind; ha.sh checks them again. A typed password or the servers' key comes as a one-shot file in SECRETS
# (tmpfs, made by install-updater.sh), which ha.sh reads and removes; what is left of a job is removed at its end.
SECRETS = os.environ.get("ITFACTORY_SECRETS", "/run/it-factory-ha")
ARG = {"ip": re.compile(r"^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$"),
       "name": re.compile(r"^[a-z][a-z0-9-]{0,31}$"),
       "site": re.compile(r"^[A-Za-z0-9][A-Za-z0-9 .,()'-]{0,59}$"),
       "fp": re.compile(r"^SHA256:[A-Za-z0-9+/]{43}$"),
       "dns": re.compile(r"^(?=.{1,253}$)[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$"),  # 2.4b
       "yesno": re.compile(r"^(yes|no)$"),
       "kind": re.compile(r"^(full|diff)$"), "when": re.compile(r"^20\d\d-[01]\d-[0-3]\dT[0-2]\d:[0-5]\d:[0-5]\dZ$")}  # 2.5f
HA = {"key-install": [], "hostkey": ["ip"], "check-key": [], "add": ["ip", "name", "site", "fp"],
      "add-two": ["ip", "name", "site", "fp", "ip", "name", "site", "fp"], "remove": ["name"], "primary": ["name"], "drill": [], "rejoin": ["name"], "to-external": [],
      "readonly-add": ["ip", "name", "site", "fp", "dns", "yesno"], "readonly-remove": ["name"],  # 2.4b: read-only servers
      # 2.5f, Restore to any minute (scripts/pitr.sh): the bucket and its keys come as a one-shot file
      "pitr-on": [], "pitr-off": [], "pitr-backup": ["kind"], "pitr-restore": ["when"], "pitr-keep": [], "pitr-switch": [], "pitr-drop": []}
# 2.7b: scripts that take their request as a one-shot file of SECRETS (<job>.json), and may leave an answer for IT Factory alone (<job>.out): the first
# cluster of NKP, made with the Docker of this server, and the sign-in of this server to Docker Hub. Each script checks its request itself.
RUN = {"look": (["true"], False),  # nothing: hello() after it says what this server has now
       "nkp-first": (["python3", "scripts/nkp_first.py"], True), "nkp-clean": (["python3", "scripts/nkp_first.py", "clean"], False),
       "hub-login": (["bash", "scripts/hub-login.sh"], True), "hub-logout": (["bash", "scripts/hub-login.sh", "out"], False)}
HA_MAX = 150 * 60  # installing Docker and copying the database on a new server; the service allows 160
ONE_MAX = 40 * 60  # 2.3b: a new version on one other server (its code, its images, its start)
STEP = re.compile(r"^STEP (\d{1,2}) (.{1,200})$")
# 2.3b: Maintenance, Logs (--logs). IT Factory runs as user and group 10001: the zip is root's, readable by its group only.
LOGS_SINCE, LOGS_WHICH = ("1h", "24h", "7d"), ("this", "all")
LOGS_MAX = 30 * 60  # the zip of every server, over SSH; the service allows 35
LOGS_KEEP, LOGS_AGE, APP_GID = 5, 86400, 10001


def conf() -> dict:
    c = {"app_dir": "/opt/it-factory", "updates_dir": "/var/lib/it-factory-updates", "signers": "/etc/it-factory/update-signers",
         "compose": ["docker", "compose"], "backup": ["bash", "scripts/backup.sh"], "restore": ["bash", "scripts/restore.sh"],
         "check": ["bash", "scripts/check.sh"], "wait": 120, "ha": ["bash", "scripts/ha.sh"]}
    if os.path.exists(CONF):
        with open(CONF) as f:
            for line in f:
                k, _, v = line.strip().partition("=")
                if k and not k.startswith("#"):
                    c[k.strip()] = json.loads(v) if v.strip().startswith(("[", "{")) or v.strip().isdigit() else v.strip()
    return c


C = conf()
APP, U = C["app_dir"], C["updates_dir"]


def now() -> str:
    return dt.datetime.now().strftime("%m/%d/%Y %H:%M")


def utc() -> str:
    """The same moment for the page of the add-ons, which shows it in the time of the browser."""
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def run(cmd: list[str], check=True, **kw) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, cwd=APP, capture_output=True, text=True, **kw)
    if check and r.returncode:
        raise Failed([words(r)] if words(r) else [f"{cmd[0]} failed"])
    return r


def words(r: subprocess.CompletedProcess) -> str:
    """Why a command failed: its lines "fatal:" and "error:", else its last line. 2.6g: Git says the reason first and "index-pack died" last."""
    lines = [x.strip() for x in (r.stderr or r.stdout).splitlines() if x.strip()]
    said = [x for x in lines if x.startswith(("fatal:", "error:"))]
    return " ".join((said[:3] or lines[-1:]))[:400]


class Failed(Exception):
    def __init__(self, lines):
        super().__init__(lines[0] if lines else "failed")


def git(*args, check=True):
    return run(["git", "-c", "safe.directory=*", *args], check=check)


def write(path: str, data) -> None:
    tmp = path + ".part"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=1)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def read(path: str, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def version_at(rev: str) -> str:
    text = git("show", f"{rev}:itfactory/__init__.py").stdout
    m = re.search(r'__version__\s*=\s*"([^"]+)"', text)
    return m.group(1) if m else ""


def news_at(rev: str, ver: str) -> list[str]:
    """The sentences of this version's row in README.md."""
    r = git("show", f"{rev}:README.md", check=False)
    for line in r.stdout.splitlines():
        cells = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0] == ver:
            return [s.strip().rstrip(".") for s in re.split(r"(?<=\.)\s+(?=[A-Z\"])", cells[1].replace("`", "")) if s.strip()][:8]
    return []


def signers() -> list[str]:
    out = []
    try:
        with open(C["signers"]) as f:
            for line in f:
                p = line.split()
                if len(p) >= 3 and not line.startswith("#"):
                    fp = subprocess.run(["ssh-keygen", "-lf", "-"], input=" ".join(p[-2:]), capture_output=True, text=True).stdout.split()
                    out.append(p[0] + (f" ({fp[1]})" if len(fp) > 1 else ""))
    except OSError:
        pass
    return out


SHOWN = ("COMPOSE_PROFILES", "FLOWS_ADDRESS", "FLOWS_PORT", "ZTF_IMAGE", "ZTF_BASE_IMAGE", "ITFACTORY_VIP")  # never a password of .env


def env() -> dict:
    """The lines of the .env of IT Factory that Administration, Add-ons shows."""
    out = {}
    try:
        with open(f"{APP}/.env") as f:
            for line in f:
                k, _, v = line.strip().partition("=")
                if k in SHOWN:
                    out[k] = v.strip().strip('"')[:200]
    except OSError:
        pass
    return out


def hello() -> None:
    """Tell IT Factory the updater is here, which keys may sign, which add-ons are on, and (2.3b) its servers."""
    e = env()
    vip = e.get("ITFACTORY_VIP", "")
    write(f"{U}/updater.json", {"updater": VERSION, "signers": signers(), "at": now(), "app": APP,
                                "profiles": [p for p in e.pop("COMPOSE_PROFILES", "").split(",") if p], "env": e,
                                "vip": {"address": vip, "here": holds(vip)} if vip else {},
                                "ips": addresses(),
                                "ha": read("/etc/it-factory/ha.json", {}), "secrets": os.path.isdir(SECRETS),
                                "pitr": read("/etc/it-factory/pitr.json", {}), "server": server(), "runs": sorted(RUN),
                                "origin": git("config", "--get", "remote.origin.url", check=False).stdout.strip()[:300]})


def ha_ok(op, args) -> bool:
    """An op of the fixed list, with as many arguments as it takes, each of its kind."""
    if not isinstance(op, str) or op not in HA or not isinstance(args, list) or len(args) != len(HA[op]):
        return False
    return all(isinstance(a, str) and ARG[k].match(a) for k, a in zip(HA[op], args, strict=True))


def addresses() -> list[str]:
    """2.5f: the IPv4 addresses of this server: IT Factory, in its container, finds itself in the list of servers with them (itfactory/aside.py)."""
    try:
        out = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=5).stdout  # noqa: S603, S607  fixed command
    except (OSError, subprocess.SubprocessError):
        return []
    return [x for x in out.split() if re.fullmatch(r"[0-9]{1,3}(\.[0-9]{1,3}){3}", x)][:32]


def holds(address: str) -> bool:
    """2.3: whether this server holds the moving address now (the app in its container cannot see the host's addresses)."""
    try:
        out = subprocess.run(["ip", "-o", "-4", "addr", "show", "to", address], capture_output=True, text=True, timeout=5).stdout  # noqa: S603, S607  fixed command
    except (OSError, subprocess.SubprocessError):
        return False
    return bool(out.strip())


def addon(job: str, by: str, name: str, turn: str) -> None:
    """Run the setup script of one add-on, saying each line it prints on the page as it goes."""
    path = f"{U}/status/{job}.json"
    st = {"id": job, "action": "addon", "addon": name, "turn": turn, "by": by, "state": "running", "started": now(), "startedAt": utc(), "lines": []}
    write(path, st)
    p = subprocess.Popen(ADDONS[(name, turn)], cwd=APP, stdin=subprocess.DEVNULL,  # noqa: S603  a fixed list
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    timer = threading.Timer(ADDON_MAX, p.kill)
    timer.start()
    said = time.time()
    try:
        for line in p.stdout:
            st["lines"] = (st["lines"] + [line.rstrip()[:300]])[-80:]
            if time.time() - said > 2:
                write(path, st)
                said = time.time()
        rc = p.wait()
    finally:
        timer.cancel()
    st |= {"state": "done" if rc == 0 else "failed", "rc": rc, "ended": now(), "endedAt": utc()}
    if rc and rc < 0:
        st["lines"].append(f"Stopped after {ADDON_MAX // 60} minutes.")
    write(path, st)
    hello()


def follow(p: subprocess.Popen, st: dict, path: str) -> None:
    """Read what a script says: its steps (STEPS a|b|c, then STEP n label), and FINGERPRINT and RESULT for the page.

    Every other line is shown as it comes, the last 80.
    """
    said = time.time()
    for raw in p.stdout:
        line = raw.rstrip()[:300]
        if line.startswith("STEPS "):  # 2.5e: the whole line: eleven steps are longer than 300 characters
            st["steps"] = [{"label": x[:200], "state": ""} for x in raw.rstrip()[6:4000].split("|")][:20]
        elif (m := STEP.match(line)) and st["steps"]:
            n = min(int(m.group(1)), len(st["steps"])) - 1
            for i, s in enumerate(st["steps"]):
                s["state"] = "done" if i < n else "run" if i == n else s["state"] if s["state"] == "failed" else ""
        elif line.startswith("FINGERPRINT "):
            st["fingerprint"] = line[12:80]
        elif line.startswith("STOPPED "):  # 2.5e: where the script stopped; the first one is the closest to the cause
            st.setdefault("at", line[8:200])
        elif line.startswith("RESULT "):
            try:
                st["result"] = json.loads(line[7:])
            except ValueError:
                pass
        else:
            st["lines"] = (st["lines"] + [line])[-80:]
        if time.time() - said > 1 or line.startswith("STEP "):  # 2.5f: a step shows as it starts: a long one says nothing more until its end
            write(path, st)
            said = time.time()


def ha(job: str, by: str, op: str, args: list[str]) -> None:
    """2.3b: run one op of Deployment and recovery.

    ha.sh says its steps (STEPS a|b|c, then STEP n label), and lines FINGERPRINT and RESULT for the page; every other
    line is shown as it comes, the last 80.
    """
    path = f"{U}/status/{job}.json"
    st = {"id": job, "action": "ha", "op": op, "args": args, "by": by, "state": "running", "started": now(), "startedAt": utc(), "lines": [], "steps": []}
    write(path, st)
    p = subprocess.Popen(["bash", "scripts/ha.sh", op, *args], cwd=APP, stdin=subprocess.DEVNULL,  # noqa: S603, S607  a fixed list, checked arguments
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                         env={**os.environ, "HA_JOB": job, "HA_SECRETS": SECRETS, "HA_BY": by})
    timer = threading.Timer(HA_MAX, p.kill)
    timer.start()
    try:
        follow(p, st, path)
        rc = p.wait()
    finally:
        timer.cancel()
        for f in os.listdir(SECRETS) if os.path.isdir(SECRETS) else []:
            if f.startswith(job + "."):
                os.remove(os.path.join(SECRETS, f))
    for s in st["steps"]:
        if s["state"] == "run":
            s["state"] = "done" if rc == 0 else "failed"
    st |= {"state": "done" if rc == 0 else "failed", "rc": rc, "ended": now(), "endedAt": utc()}
    if rc:
        st["error"] = next((x for x in reversed(st["lines"]) if x.strip()), "It stopped.")[:400] if rc > 0 else f"Stopped after {HA_MAX // 60} minutes."
        st["error"] += f" (It stopped on {st['at']}.)" if rc > 0 and st.get("at") else ""
    hello()  # before the end is said: a page that sees the end reads what changed
    write(path, st)
    if op in ("primary", "drill"):  # 2.5e: IT Factory may run on the other server now: the end of the job goes there, for its page
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            subprocess.run(["bash", "scripts/ha.sh", "job-end", job], cwd=APP, stdin=subprocess.DEVNULL, capture_output=True, timeout=90)  # noqa: S603, S607


def script(job: str, by: str, op: str) -> None:
    """2.7b: one script of RUN. It says its steps as ha.sh does. Its request is removed at the end; its answer stays for IT Factory, which removes it."""
    path, ask, out = f"{U}/status/{job}.json", os.path.join(SECRETS, job + ".json"), os.path.join(SECRETS, job + ".out")
    st = {"id": job, "action": "run", "op": op, "by": by, "state": "running", "started": now(), "startedAt": utc(), "lines": [], "steps": []}
    write(path, st)
    cmd, needs = RUN[op]
    rc = 1
    if needs and not os.path.isfile(ask):
        st["lines"].append("The request is not there any more: ask again.")
    else:
        p = subprocess.Popen(cmd, cwd=APP, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",  # noqa: S603  a fixed list
                             env={**os.environ, "RUN_FILE": ask, "RUN_OUT": out})
        timer = threading.Timer(HA_MAX, p.kill)
        timer.start()
        try:
            follow(p, st, path)
            rc = p.wait()
        finally:
            timer.cancel()
            if os.path.exists(ask):
                os.remove(ask)
    for s in st["steps"]:
        if s["state"] == "run":
            s["state"] = "done" if rc == 0 else "failed"
    st |= {"state": "done" if rc == 0 else "failed", "rc": rc, "ended": now(), "endedAt": utc()}
    if rc:
        st["error"] = (next((x for x in reversed(st["lines"]) if x.strip()), "It stopped.") if rc > 0 else f"Stopped after {HA_MAX // 60} minutes.")[:400]
    write(path, st)


def server() -> dict:
    """2.7b: what the page New cluster says of this server: its memory, the disk of Docker, its networks, and the versions of nkp allowed here."""
    out: dict = {"nkp": [], "nets": []}
    try:
        with open("/proc/meminfo") as f:
            out["mem"] = next(int(x.split()[1]) * 1024 for x in f if x.startswith("MemAvailable"))
        root = subprocess.run(["docker", "info", "--format", "{{.DockerRootDir}}"], capture_output=True, text=True, timeout=10).stdout.strip()  # noqa: S603, S607
        # Docker 29 keeps its images in the folder of containerd, which can be on another disk: the smaller one counts.
        out["disk"] = min((shutil.disk_usage(d).free for d in (root, "/var/lib/containerd") if d and os.path.isdir(d)), default=0)
        routes = subprocess.run(["ip", "-o", "-4", "route", "show"], capture_output=True, text=True, timeout=5).stdout  # noqa: S603, S607
        out["nets"] = [x.split()[0] for x in routes.splitlines() if "/" in x.split()[0]][:60]
        lib = env_all("LIBRARY_DIR")
        out["library"] = lib or subprocess.run(["docker", "volume", "inspect", "it-factory_library", "--format", "{{.Mountpoint}}"], capture_output=True, text=True, timeout=10).stdout.strip()  # noqa: S603, S607
    except (OSError, StopIteration, subprocess.SubprocessError):
        pass
    try:
        with open("/etc/it-factory/nkp-allowed") as f:
            out["nkp"] = [x.split() for x in f if len(x.split()) == 4][:50]
    except OSError:
        pass
    return out


def env_all(key: str) -> str:
    """One line of .env that is not a password."""
    try:
        with open(f"{APP}/.env") as f:
            return next((x.strip().partition("=")[2].strip().strip('"') for x in f if x.startswith(key + "=")), "")
    except OSError:
        return ""


def logs(job: str, by: str, since: str, which: str) -> None:
    """2.3b: Maintenance, Logs. scripts/logs.py makes the zip (secrets masked); it becomes readable by IT Factory only."""
    path, part, out = f"{U}/status/{job}.json", f"{U}/logs/{job}.zip.part", f"{U}/logs/{job}.zip"
    st = {"id": job, "action": "logs", "since": since, "which": which, "by": by, "state": "running", "started": now(), "startedAt": utc(),
          "lines": [], "steps": []}
    write(path, st)
    cmd = ["python3", "scripts/logs.py", "--since", since, "--out", part, "--progress", "--by", by, *(["--all"] if which == "all" else [])]
    p = subprocess.Popen(cmd, cwd=APP, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,  # noqa: S603, S607  fixed, checked
                         text=True, errors="replace")
    timer = threading.Timer(LOGS_MAX, p.kill)
    timer.start()
    try:
        follow(p, st, path)
        rc = p.wait()
    finally:
        timer.cancel()
    if rc == 0 and os.path.isfile(part):
        try:
            os.chown(part, 0, APP_GID)
        except PermissionError:
            pass  # the tests run it as a plain user
        os.chmod(part, 0o640)
        os.replace(part, out)
        name = str((st.get("result") or {}).get("file") or "")
        st |= {"file": name if re.fullmatch(r"it-factory-logs-[a-z0-9-]{1,40}-\d{8}-\d{4}\.zip", name) else f"it-factory-logs-{job}.zip",
               "size": os.path.getsize(out)}
    elif os.path.exists(part):
        os.remove(part)
    for s in st["steps"]:
        if s["state"] == "run":
            s["state"] = "done" if rc == 0 else "failed"
    st |= {"state": "done" if rc == 0 and os.path.isfile(out) else "failed", "rc": rc, "ended": now(), "endedAt": utc()}
    if st["state"] == "failed":
        st["error"] = next((x for x in reversed(st["lines"]) if x.strip()), "It stopped.")[:300] if rc >= 0 else f"Stopped after {LOGS_MAX // 60} minutes."
    write(path, st)


def clean_logs() -> None:
    """The zips of logs go after a day, and only the newest few are kept."""
    try:
        files = sorted((f for f in os.listdir(f"{U}/logs") if f.endswith((".zip", ".zip.part"))), key=lambda f: -os.path.getmtime(f"{U}/logs/{f}"))
    except OSError:
        return
    for n, f in enumerate(files):
        age = time.time() - os.path.getmtime(f"{U}/logs/{f}")
        if (f.endswith(".part") and age > LOGS_MAX + 300) or (f.endswith(".zip") and (n >= LOGS_KEEP or age > LOGS_AGE)):
            os.remove(f"{U}/logs/{f}")


def main_logs() -> int:
    """2.3b: the logs service (--logs): the requests of Maintenance, Logs, in logs/requests, apart from the updater's."""
    os.makedirs(f"{U}/logs/requests", exist_ok=True)
    os.makedirs(f"{U}/status", exist_ok=True)
    for name in sorted(os.listdir(f"{U}/logs/requests")):
        path = f"{U}/logs/requests/{name}"
        req = read(path, {})
        try:
            os.remove(path)
        except OSError:
            pass
        job, by = str(req.get("id", "")), re.sub(r"[\x00-\x1f\x7f]", "", str(req.get("by", "")))[:120]
        if not ID.match(job) or req.get("action") != "logs" or req.get("since") not in LOGS_SINCE or req.get("which") not in LOGS_WHICH:
            continue
        try:
            logs(job, by, req["since"], req["which"])
        except Exception as e:  # noqa: BLE001 - always leave an answer for the page
            st = read(f"{U}/status/{job}.json", {"id": job})
            write(f"{U}/status/{job}.json", {**st, "state": "failed", "error": f"The logs service stopped: {e}"})
    clean_logs()
    return 0


# ---------- checks
def check(job: str) -> dict:
    """Four checks, in order; the first that fails stops the others. Returns the status, with the fetched tag when all pass."""
    bundle = f"{U}/inbox/{job}.bundle"
    checks: list = []
    out = {"id": job, "state": "checked", "checks": checks}

    def add(ok: bool, label: str, detail: str = "") -> bool:
        checks.append({"ok": ok, "label": label, "detail": detail})
        return ok

    def rest(*labels):
        checks.extend({"ok": None, "label": x, "detail": "Not checked"} for x in labels)
        out["state"] = "refused"
        return out

    size = os.path.getsize(bundle) if os.path.exists(bundle) else 0
    heads = git("bundle", "list-heads", bundle, check=False) if size else None
    tags = [m for m in (TAG.match(line.split()[-1]) for line in (heads.stdout.splitlines() if heads and not heads.returncode else []) if line.split()) if m]
    plain = [m[1] for m in (PLAIN.match(line.split()[-1]) for line in (heads.stdout.splitlines() if heads and not heads.returncode else []) if line.split()) if m]
    if not tags and len(plain) == 1:  # 2.5a: the .update file, as it was sent
        add(False, f"This is {plain[0]}, not signed yet", f"On your PC, in your it-factory folder: bash scripts/sign-update.sh it-factory-{plain[0]}.update (with its folder). "
            f"Then upload the file it makes, it-factory-{plain[0]}-signed.bundle. Nothing was changed.")
        return rest("It continues from the version in use", "Signed by an allowed key", "Version")
    if not add(len(tags) == 1, "It is an IT Factory update" if len(tags) == 1 else "It is not an IT Factory update",
               f"{size // 1024 or 1} KB" if len(tags) == 1 else "It must be a file made by scripts/sign-update.sh. Nothing was changed."):
        return rest("It continues from the version in use", "Signed by an allowed key", "Version")
    tag, ver = tags[0].group(1), tags[0].group(2)
    here_ver, head = version_at("HEAD"), git("rev-parse", "HEAD").stdout.strip()
    verify = git("bundle", "verify", bundle, check=False)
    if verify.returncode:
        add(False, "It needs an earlier update first", f"This update continues from a version this server does not have yet ({here_ver} is in use). Install the update before it first.")
        return rest("Signed by an allowed key", "Version " + ver)
    ref = f"refs/it-factory-update/{tag}"
    # 2.6g (Jerem's server, 22 December 2026, 15:57, "index-pack died"): a file that Git cannot unpack is a check that says no, with what to compare
    got = git("fetch", "--no-tags", "--force", bundle, f"refs/tags/{tag}:{ref}", check=False)
    if got.returncode:
        with open(bundle, "rb") as f:
            sha = hashlib.sha256(f.read()).hexdigest()  # 100 MB at most
        room = shutil.disk_usage(APP).free // 1048576
        add(False, "This server cannot unpack the file" if room > 300 else "The disk of this server is full",
            f"{words(got)} Free on the disk of {APP}: {room} MB. The file that came here: {size} bytes, SHA-256 {sha}. On your PC, sha256sum it-factory-{ver}-signed.bundle must say the same: "
            "if not, choose the file again. Nothing was changed.")
        return rest("It continues from the version in use", "Signed by an allowed key", "Version " + ver)
    target = git("rev-parse", f"{ref}^{{commit}}").stdout.strip()
    if target == head:
        add(False, f"{ver} is already installed", "Nothing to do.")
        return rest("Signed by an allowed key", "Version " + ver)
    if git("merge-base", "--is-ancestor", head, target, check=False).returncode:
        add(False, "It does not continue from the version in use", f"It was made from another history than {here_ver}. Nothing was changed.")
        return rest("Signed by an allowed key", "Version " + ver)
    add(True, f"It continues from {here_ver}, the version in use")
    sig = git("-c", "gpg.format=ssh", "-c", "gpg.ssh.program=ssh-keygen", "-c", f"gpg.ssh.allowedSignersFile={C['signers']}", "verify-tag", "--raw", ref, check=False)
    good = re.search(r'Good "git" signature for (\S+) with (\S+) key (\S+)', sig.stderr + sig.stdout)
    if not add(bool(good) and sig.returncode == 0, "Signed by an allowed key" if good else "Not signed by an allowed key",
               f"{good.group(1)} ({good.group(3)})" if good else "It has no signature, or one from a key that is not in /etc/it-factory/update-signers. Nothing was changed."):
        return rest("Version " + ver)
    inside = version_at(target)
    made = "Made " + git("log", "-1", "--format=%cd", "--date=format:%m/%d/%Y", target).stdout.strip() if inside == ver else f"The tag says {ver} but the code says {inside}. Nothing was changed."
    if not add(inside == ver, "Version " + ver, made):
        out["state"] = "refused"
        return out
    out |= {"version": ver, "from": here_ver, "tag": tag, "commit": target, "news": news_at(target, ver), "signer": good.group(1)}
    return out


# ---------- install, go back
STEPS_UP = ["Check the file again, on the server", "Make a backup", "Bring in the new code", "Build the new version", "Restart IT Factory", "Check that it works"]


class Job:
    def __init__(self, job: str, labels: list[str], base: dict):
        self.path, self.st = f"{U}/status/{job}.json", {**base, "state": "running", "steps": [{"label": x, "state": ""} for x in labels], "started": now()}
        self.save()

    def save(self):
        write(self.path, self.st)

    def step(self, i: int, state: str = "run"):
        for n, s in enumerate(self.st["steps"]):
            s["state"] = ("failed" if s["state"] == "failed" else "done") if n < i else state if n == i else ""
        self.save()

    def end(self, state: str, error: str = ""):
        self.st |= {"state": state, "error": error, "ended": now()}
        for s in self.st["steps"]:
            if s["state"] == "run":
                s["state"] = "done" if state in ("done", "rolledback") else "failed"
        self.save()


def compose(*args):
    return run([*C["compose"], *args])


def fine() -> set[str]:
    """What check.sh finds in order now, by name (without what it says between brackets, such as the version)."""
    out = run(C["check"], check=False).stdout
    return {x[8:].split(" (")[0].strip() for x in out.splitlines() if x.startswith("OK ")}


DNS = re.compile(r"the name \S+ points to the moving address")


def works(ver: str, was: set[str]) -> str:
    """Empty when IT Factory answers with the expected version, and everything that was in order before (was) still is; else what is not.

    2.5e: a name that is not in the DNS yet, or a check that this version adds, is shown by check.sh, and does not undo an update.
    2.6j: nor does where a name points in the DNS, even when it was right before (Jerem's server, 22 December 2026, 18:58): no update changes it.
    """
    end = time.time() + int(C["wait"])
    while True:
        out = run(C["check"], check=False).stdout
        m = re.search(r'"version":\s*"([^"]+)"', out)
        bad = [x[8:].strip() for x in out.splitlines() if x.startswith("PROBLEM ") and any(x[8:].startswith(n) for n in was if n) and not DNS.match(x[8:])]
        if m and m.group(1) == ver and not bad:
            return ""
        if time.time() > end:
            return "; ".join(bad)[:300] or (f"{m.group(1)} answers" if m else "it does not answer")
        time.sleep(5)


def newest_backup(before: set) -> str:
    files = sorted(f for f in os.listdir(f"{APP}/backups") if f.startswith("it-factory-") and f.endswith(".dump"))
    new = [f for f in files if f not in before]
    if not new:
        raise Failed(["The backup did not make a file."])
    return "backups/" + new[-1]


def put_code(commit: str) -> None:
    branch = git("symbolic-ref", "--short", "-q", "HEAD", check=False).stdout.strip()
    if branch:
        git("reset", "--hard", commit)  # main moves to the signed version (or back)
    else:
        git("checkout", "--force", commit)


def without_minutes(commit: str) -> None:
    """2.5f: before the code of a version that does not have Restore to any minute is put back, it is turned off, on every server.

    Else PostgreSQL would go on giving each change to a program that finds nothing any more, keep them all, and fill the disk.
    """
    if os.path.exists(C.get("pitr", "/etc/it-factory/pitr-repo.env")) and git("cat-file", "-e", f"{commit}:scripts/pitr.sh", check=False).returncode:
        run(["bash", "scripts/pitr.sh", "off"])


def keep_updater() -> None:
    """When the new version brings a new updater, use it from the next request on."""
    src = f"{APP}/scripts/updater.py"
    if os.path.exists(src) and os.path.exists("/usr/local/sbin") and os.access("/usr/local/sbin", os.W_OK) and C.get("self_update", "yes") == "yes":
        shutil.copyfile(src, "/usr/local/sbin/it-factory-updater")
        os.chmod("/usr/local/sbin/it-factory-updater", 0o700)


def fresh(me: str = __file__, start=os.execve) -> None:
    """2.6j: after a git pull, the updater of the code in use takes the place of this one, before it does anything.

    Jerem's server, 22 December 2026: IT Factory came by git pull up to 2.6f, its updater was still from before 2.5e, and undid two good updates.
    """
    src = f"{APP}/scripts/updater.py"
    if os.environ.get("IT_FACTORY_FRESH") or os.path.realpath(me) != "/usr/local/sbin/it-factory-updater" or not os.path.exists(src):
        return
    with open(src, "rb") as a, open(me, "rb") as b:
        if a.read() == b.read():
            return
    keep_updater()
    start(sys.executable, [sys.executable, me, *sys.argv[1:]], {**os.environ, "IT_FACTORY_FRESH": "yes"})


def follow_others(j: Job, version: str) -> list[dict]:
    """2.3b: after this server took VERSION, each other server of Deployment and recovery takes it, one at a time.

    ha.sh update-one brings this server's code there, builds it and starts it (a standby stays stopped); one that fails
    goes back to its own code (the database keeps the tables of VERSION, which the version before reads). Returns those
    that kept their version, with why.
    """
    r = run([*C["ha"], "others"], check=False, timeout=60)
    servers = [x.split() for x in r.stdout.splitlines() if len(x.split()) == 2] if r.returncode == 0 else []
    base, kept = len(j.st["steps"]), []
    j.st["steps"] += [{"label": f"Bring {version} to {name}", "state": ""} for name, _ in servers]
    for i, (name, ip) in enumerate(servers):
        j.step(base + i)
        try:
            r = run([*C["ha"], "update-one", ip, version], check=False, timeout=ONE_MAX)
            why = "" if r.returncode == 0 else (((r.stderr or r.stdout).strip().splitlines() or ["It did not answer."])[-1])[:300]
        except subprocess.TimeoutExpired:
            why = f"It did not end within {ONE_MAX // 60} minutes."
        if why:
            j.st["steps"][base + i]["state"] = "failed"
            kept.append({"name": name, "why": why})
            j.save()
    return kept


def install(job: str, by: str) -> None:
    j = Job(job, STEPS_UP, {"id": job, "action": "install", "by": by})
    j.step(0)
    st = check(job)
    j.st |= {k: st.get(k) for k in ("version", "from", "tag", "commit", "news", "checks", "signer")}
    if st["state"] != "checked":
        return j.end("refused", "The file did not pass the checks again. Nothing was changed.")
    j.step(1)
    before = set(os.listdir(f"{APP}/backups")) if os.path.isdir(f"{APP}/backups") else set()
    prev_commit, prev_ver = git("rev-parse", "HEAD").stdout.strip(), version_at("HEAD")
    was = fine()
    try:
        run(C["backup"])
        backup = newest_backup(before)
    except Failed as e:
        return j.end("failed", f"The backup failed, so nothing was changed: {e}")
    j.st["backup"] = backup
    try:
        j.step(2)
        git("update-ref", f"refs/tags/{st['tag']}", f"refs/it-factory-update/{st['tag']}")
        put_code(st["commit"])
        j.step(3)
        compose("build", "app")
        j.step(4)
        compose("up", "-d")
        j.step(5)
        if why := works(st["version"], was):
            raise Failed([f"{st['version']} did not pass its checks: {why}."])
    except Failed as e:
        go_back(j, prev_commit, prev_ver, backup, f"{e} Going back to {prev_ver}.", was)
        return
    keep_updater()
    hist = read(f"{U}/history.json", [])
    write(f"{U}/history.json", [{"ver": st["version"], "from": prev_ver, "when": now(), "by": by, "backup": backup, "commit": st["commit"], "prev": prev_commit, "signer": st["signer"]}, *hist][:30])
    if kept := follow_others(j, st["version"]):
        j.st["kept"] = kept
    j.end("done")


def go_back(j: Job, commit: str, ver: str, backup: str, why: str, was: set[str]) -> None:
    """Automatic: the new version failed. Back to the code and the data of just before."""
    for s in j.st["steps"]:
        if s["state"] == "run":
            s["state"] = "failed"
    j.st["steps"] += [{"label": x, "state": ""} for x in [f"Put back the code of {ver}", "Restore the backup made before", "Check that it works"]]
    j.st["error"] = why
    n = len(j.st["steps"]) - 3
    try:
        j.step(n, "run")
        without_minutes(commit)
        put_code(commit)
        compose("build", "app")
        j.step(n + 1)
        run([*C["restore"], backup, "--yes"])
        j.step(n + 2)
        bad = works(ver, was)
    except Failed as e:
        return j.end("broken", f"{why} Going back failed too: {e}. See Help in DEPLOYMENT.md.")
    j.end("broken" if bad else "rolledback", f"{why} {ver} does not pass its checks either: {bad}. See Help in DEPLOYMENT.md." if bad else why)


def back(job: str, by: str) -> None:
    """Asked in Administration, Updates: back to the version before the one in use, with the backup made just before it was installed."""
    hist = read(f"{U}/history.json", [])
    if not hist:
        write(f"{U}/status/{job}.json", {"id": job, "action": "back", "state": "refused", "error": "There is no earlier version to go back to.", "steps": []})
        return
    cur = hist[0]
    prev_ver = version_at(cur["prev"])
    j = Job(job, ["Make a backup of now, in case", f"Put back the code of {prev_ver}", f"Restore the backup made before {cur['ver']}", "Restart IT Factory", "Check that it works"],
            {"id": job, "action": "back", "by": by, "version": prev_ver, "from": cur["ver"]})
    before = set(os.listdir(f"{APP}/backups")) if os.path.isdir(f"{APP}/backups") else set()
    was = fine()
    try:
        j.step(0)
        run(C["backup"])
        j.st["backup"] = newest_backup(before)
        j.step(1)
        without_minutes(cur["prev"])
        put_code(cur["prev"])
        compose("build", "app")
        j.step(2)
        run([*C["restore"], cur["backup"], "--yes"])
        j.step(3)
        compose("up", "-d")
        j.step(4)
        if why := works(prev_ver, was):
            raise Failed([f"{prev_ver} does not pass its checks: {why}."])
    except Failed as e:
        return j.end("broken", f"Going back failed: {e}. The backup of just before is {j.st.get('backup', 'not made')}. See Help in DEPLOYMENT.md.")
    write(f"{U}/history.json", hist[1:])
    gone = read(f"{U}/gone.json", [])
    write(f"{U}/gone.json", [{"ver": cur["ver"], "when": now(), "by": by}, *gone][:30])
    if kept := follow_others(j, prev_ver):
        j.st["kept"] = kept
    j.end("done")


def main() -> int:
    fresh()
    if sys.argv[1:] == ["--logs"]:
        return main_logs()
    if sys.argv[1:] == ["--hello"]:  # 2.5e: another server changed the list of servers or took the moving address (scripts/ha.sh, tell_page)
        if os.path.isdir(U):
            hello()
        return 0
    for d in ("inbox", "requests", "status"):
        os.makedirs(f"{U}/{d}", exist_ok=True)
    hello()
    for name in sorted(os.listdir(f"{U}/requests")):
        path = f"{U}/requests/{name}"
        req = read(path, {})
        try:
            os.remove(path)
        except OSError:
            pass
        job, action, by = str(req.get("id", "")), req.get("action"), str(req.get("by", ""))[:320]
        if not ID.match(job) or action not in ("check", "install", "back", "addon", "ha", "run"):
            continue
        if action == "run" and not (isinstance(req.get("op"), str) and req["op"] in RUN):
            continue
        if action == "addon" and not (isinstance(req.get("addon"), str) and isinstance(req.get("turn"), str) and (req["addon"], req["turn"]) in ADDONS):
            continue
        if action == "ha" and not ha_ok(req.get("op"), req.get("args")):
            continue
        try:
            if action == "check":
                write(f"{U}/status/{job}.json", check(job))
            elif action == "install":
                install(job, by)
            elif action == "addon":
                addon(job, by, req["addon"], req["turn"])
            elif action == "ha":
                ha(job, by, req["op"], req["args"])
            elif action == "run":
                script(job, by, req["op"])
                hello()
            else:
                back(job, by)
        except Exception as e:  # noqa: BLE001 - always leave an answer for the page
            st = read(f"{U}/status/{job}.json", {"id": job})
            write(f"{U}/status/{job}.json", {**st, "state": "failed", "error": f"The updater stopped: {e}"})
        # old uploads and answers go after a week
    for d in ("inbox", "status"):
        for f in os.listdir(f"{U}/{d}"):
            if time.time() - os.path.getmtime(f"{U}/{d}/{f}") > 7 * 86400:
                os.remove(f"{U}/{d}/{f}")
    clean_logs()
    return 0


if __name__ == "__main__":
    sys.exit(main())
