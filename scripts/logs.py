#!/usr/bin/env python3
"""2.3b: the logs of IT Factory and of its servers in one zip, for troubleshooting. Passwords, keys and tokens are masked.

On an IT Factory server, as root:
    cd /opt/it-factory && sudo bash scripts/logs.sh               this server, the last 24 hours: the zip goes in your home folder
    cd /opt/it-factory && sudo bash scripts/logs.sh --since 7d    1h, 24h or 7d
    cd /opt/it-factory && sudo bash scripts/logs.sh --all         every server of Deployment and recovery, one folder each
Maintenance, Logs asks for the same through the logs service of the server (scripts/updater.py --logs). The zip is sent
nowhere: it stays on the server, or goes only to the browser of the maintenance admin who asked for it.

Never read into the zip: the master key, private keys, the database itself. Masked in every line: the values of
passwords, secrets, tokens and keys (key=value, key: value, "key": "value"), user:password@ in addresses, Authorization
headers, private key blocks, web tokens, and the passwords this server keeps (.env, the moving address, the tokens of the
add-ons and of monitoring) wherever they appear. Only the Python standard library: it works when IT Factory does not start.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import pwd
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import zipfile

APP = pathlib.Path(os.environ.get("ITFACTORY_APP") or pathlib.Path(__file__).resolve().parent.parent)
ETC = pathlib.Path(os.environ.get("ITFACTORY_ETC", "/etc/it-factory"))
UPDATES = pathlib.Path(os.environ.get("ITFACTORY_UPDATES_DIR", "/var/lib/it-factory-updates"))
HAJSON = pathlib.Path(os.environ.get("HA_JSON", str(ETC / "ha.json")))
UPDATER = pathlib.Path("/usr/local/sbin/it-factory-updater")
SINCE = {"1h": 3600, "24h": 86400, "7d": 7 * 86400}
SAID = {"1h": "the last hour", "24h": "the last 24 hours", "7d": "the last 7 days"}
AUDIT = {"1h": "yesterday", "24h": "yesterday", "7d": "week-ago"}  # the nearest start that ausearch understands
MAX_TEXT = 20 * 1024 * 1024  # one file of the zip: a longer log keeps its end
MAX_REMOTE = 400 * 1024 * 1024  # what the zip of another server may hold, unpacked
ENV = {**os.environ, "LC_ALL": "C.UTF-8", "LANG": "C.UTF-8", "SYSTEMD_PAGER": "", "PAGER": "cat", "SYSTEMD_COLORS": "0",
       "NO_COLOR": "1", "COMPOSE_ANSI": "never"}

# ---------- masking
def ci(word: str) -> str:
    """A word in any case. Written out rather than with re.I, which is ten times slower on big logs."""
    return "".join(f"[{c.lower()}{c.upper()}]" if c.isalpha() else re.escape(c) for c in word)


WORD = "(?:" + "|".join([ci("password"), ci("passwd"), ci("passphrase"), ci("pwd"), ci("secret"), ci("token"),
                         ci("api") + "[_-]?" + ci("key"), ci("access") + "[_-]?" + ci("key"), ci("private") + "[_-]?" + ci("key"),
                         ci("credential") + "[sS]?", "_" + ci("pass") + r"\b", r"\b" + ci("pass") + r"\b"]) + ")"
PEM = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)", re.S)
PEM_END = re.compile(r"\A(?:(?!-----BEGIN ).)*?-----END [A-Z0-9 ]*PRIVATE KEY-----", re.S)  # the log began inside a key
IN_URL = re.compile(r"(://[^\s:/@'\"<>]+:)[^\s@/'\"<>]+@")  # user:password@host
AUTH = re.compile("(" + ci("authorization") + r"[\"']?[ \t]*[:=][ \t]*[\"']?(?:(?:" + "|".join(ci(x) for x in ("bearer", "basic", "negotiate", "ntlm", "digest", "token"))
                  + r")[ \t]+)?)[^\s\"',;]+")
BEARER = re.compile(r"\b((?:" + ci("bearer") + "|" + ci("basic") + r")[ \t]+)[A-Za-z0-9+/=._~-]{12,}")
VALUE = re.compile("(" + WORD + r"[\w.-]*[\"']?[ \t]*[:=][ \t]*)(\"[^\"\n]*\"|'[^'\n]*'|(?![\"'])[^\s\"',;&}<>]+)")  # key=value, "key": "value"
AUTH_PASS = re.compile(r"(\bauth_pass[ \t]+)\S+")  # Keepalived
JWT = re.compile(r"\beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}")


def _hide(m: re.Match) -> str:
    v = m.group(2)
    return m.group(1) + ('"***"' if v[0] == '"' else "'***'" if v[0] == "'" else "***")


def mask(text: str, known: list[str]) -> str:
    """The text with every secret it may hold replaced by ***."""
    for s in known:
        text = text.replace(s, "***")
    if "PRIVATE KEY-----" in text:
        text = PEM.sub("[a private key was removed]", text)
        if "PRIVATE KEY-----" in text:
            text = PEM_END.sub("[the end of a private key was removed]", text)
    if "://" in text:
        text = IN_URL.sub(r"\1***@", text)
    text = AUTH.sub(r"\1***", text)
    text = BEARER.sub(r"\1***", text)
    text = VALUE.sub(_hide, text)
    text = AUTH_PASS.sub(r"\1***", text)
    return JWT.sub("***", text) if "eyJ" in text else text


def known_secrets(env: dict) -> list[str]:
    """The passwords and tokens this server keeps, so that they are masked wherever they appear. Their files never go in the zip."""
    found = [v for k, v in env.items() if re.search(WORD, k)]
    found += [v for k, v in read_env(ETC / "vip.conf").items() if re.search(WORD, k)]
    for folder in (ETC / "addons", ETC / "monitoring"):
        for f in sorted(folder.glob("*.token")) if folder.is_dir() else []:
            found.append(cat(f).strip())
    return sorted({s for s in found if len(s) >= 6}, key=len, reverse=True)


# ---------- reading the server
def cat(path) -> str:
    try:
        return pathlib.Path(path).read_text(errors="replace")
    except OSError:
        return ""


def read_env(path) -> dict:
    out = {}
    for line in cat(path).splitlines():
        k, eq, v = line.strip().partition("=")
        if eq and k and not k.startswith("#"):
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def sh(cmd: list[str], timeout: int = 60, data: bytes | None = None, tail: int = 0) -> str:
    """What a command says (its errors too), or why it says nothing. Never stops the collection."""
    io = {"input": data} if data is not None else {"stdin": subprocess.DEVNULL}
    try:
        r = subprocess.run(cmd, cwd=str(APP) if APP.is_dir() else None, stdout=subprocess.PIPE,  # noqa: S603  fixed commands
                           stderr=subprocess.STDOUT, timeout=timeout, env=ENV, check=False, **io)
    except FileNotFoundError:
        return f"({cmd[0]} is not on this server)\n"
    except subprocess.TimeoutExpired as e:
        return (e.stdout or b"").decode("utf-8", "replace") + f"\n(stopped after {timeout} seconds: {' '.join(cmd)})\n"
    out = r.stdout.decode("utf-8", "replace")
    if tail:
        lines = out.splitlines()
        out = (f"(the last {tail} of {len(lines)} lines)\n" if len(lines) > tail else "") + "\n".join(lines[-tail:]) + "\n"
    return out + (f"(exit code {r.returncode})\n" if r.returncode else "")


def ok(cmd: list[str], timeout: int = 60) -> str | None:
    """What a command prints when it works, else None (to decide, never shown as such)."""
    try:
        r = subprocess.run(cmd, cwd=str(APP) if APP.is_dir() else None, capture_output=True, stdin=subprocess.DEVNULL,  # noqa: S603  fixed commands
                           timeout=timeout, env=ENV, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def mtime(f: pathlib.Path) -> float:
    try:
        return f.stat().st_mtime
    except OSError:
        return 0.0


def sections(parts) -> str:
    return "\n".join(f"===== {title}\n{text.rstrip()}\n" for title, text in parts)


def held(address: str) -> bool:
    """Whether this server has the address now."""
    return bool(address) and bool((ok(["ip", "-o", "-4", "addr", "show", "to", address], 5) or "").strip())


def server_name(env: dict) -> str:
    name = (env.get("ITFACTORY_COPY_NAME") or socket.gethostname().split(".")[0]).lower()
    return re.sub(r"[^a-z0-9-]+", "-", name).strip("-")[:32] or "server"


def git(*args) -> list[str]:
    return ["git", "-C", str(APP), "-c", "safe.directory=*", *args]


def about(env: dict, me: str) -> str:
    v = re.search(r'__version__\s*=\s*"([^"]+)"', cat(APP / "itfactory" / "__init__.py"))
    up = re.search(r'^VERSION = "(\d+)"', cat(UPDATER), re.M)
    vip = env.get("ITFACTORY_VIP", "")
    return "\n".join([
        f"Version:          {v.group(1) if v else 'unknown'}",
        f"Code:             {APP}, at {(ok(git('describe', '--tags', '--always', '--dirty'), 10) or 'unknown').strip()}",
        f"This server:      {me} ({socket.getfqdn()})",
        f"Name of the page: {env.get('ITFACTORY_HOST', 'not set')}",
        f"Moving address:   {vip} ({'held by this server' if held(vip) else 'not held by this server'})" if vip else "Moving address:   none",
        f"Add-ons on:       {env.get('COMPOSE_PROFILES', '') or 'none'}",
        f"Updater:          version {up.group(1)}" if up else "Updater:          not installed",
        f"Logs service:     {'installed' if pathlib.Path('/etc/systemd/system/it-factory-logs.path').exists() else 'not installed'}",
    ]) + "\n"


def certificate(env: dict) -> str:
    """The certificate the page shows to browsers, read on this server: names, issuer, dates."""
    host, port = env.get("ITFACTORY_HOST") or "localhost", env.get("HTTPS_PORT") or "443"
    try:
        raw = subprocess.run(["openssl", "s_client", "-connect", f"127.0.0.1:{port}", "-servername", host], input=b"",  # noqa: S603, S607
                             capture_output=True, timeout=15, env=ENV, check=False).stdout
    except (OSError, subprocess.SubprocessError) as e:
        return f"(could not read it: {e})\n"
    if b"BEGIN CERTIFICATE" not in raw:
        return f"(nothing answers with a certificate on 127.0.0.1:{port})\n"
    return sh(["openssl", "x509", "-noout", "-subject", "-issuer", "-dates", "-ext", "subjectAltName"], 10, data=raw)


def summary(env: dict, me: str) -> str:
    no_virtual = ["-x", "tmpfs", "-x", "devtmpfs", "-x", "overlay", "-x", "squashfs"]
    return sections([
        ("IT Factory", about(env, me)),
        ("What scripts/check.sh says", sh(["bash", "scripts/check.sh"], 120)),
        ("Server", sh(["hostnamectl"], 10)),
        ("System", cat("/etc/os-release") or "(no /etc/os-release)"),
        ("Kernel", sh(["uname", "-a"], 5)),
        ("Up since", sh(["uptime"], 5)),
        ("Time", sh(["timedatectl"], 10) + sh(["chronyc", "tracking"], 10)),
        ("Processors and load", sh(["nproc"], 5) + cat("/proc/loadavg")),
        ("Memory", sh(["free", "-m"], 5)),
        ("Disks", sh(["df", "-hT", *no_virtual], 20)),
        ("Disks, files", sh(["df", "-i", *no_virtual], 20)),
        ("SELinux", sh(["getenforce"], 5)),
        ("Docker", sh(["docker", "version"], 30) + sh(["docker", "compose", "version"], 30)),
        ("Docker, disk use", sh(["docker", "system", "df"], 120)),
        ("The certificate of the page", certificate(env)),
    ])


INSPECT = ("{{.Name}}  state={{.State.Status}}  health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}  "
           "restarts={{.RestartCount}}  started={{.State.StartedAt}}  finished={{.State.FinishedAt}}  exit={{.State.ExitCode}}  "
           "oom={{.State.OOMKilled}}  image={{.Config.Image}}"
           "{{if .State.Health}}{{range .State.Health.Log}}\n    check at {{.End}}: exit {{.ExitCode}} {{.Output}}{{end}}{{end}}")


def containers(out, since: str) -> list[str]:
    """containers/status.txt, then one log per container of IT Factory. Returns what could not be read."""
    ids = [x for x in (ok(["docker", "compose", "ps", "-a", "-q"], 60) or "").split() if re.fullmatch(r"[0-9a-f]{12,64}", x)]
    out.text("containers/status.txt", sections([
        ("docker compose ps -a", sh(["docker", "compose", "ps", "-a"], 60)),
        ("Each container: state, health, restarts, the last health checks", sh(["docker", "inspect", "--format", INSPECT, *ids], 60) if ids else "(no container)\n"),
        ("Use now", sh(["docker", "stats", "--no-stream", "--format", "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}\t{{.BlockIO}}", *ids], 60) if ids else "(no container)\n"),
    ]))
    names = [x for x in (ok(["docker", "compose", "ps", "-a", "--services"], 60) or "").split() if re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,62}", x)]
    if not names:
        return ["the containers: docker compose lists none (is Docker running? see system/docker.log)"]
    for name in names:
        out.text(f"containers/{name}.log", sh(["docker", "compose", "logs", "--no-color", "--timestamps", "--since", f"{SINCE[since]}s", name], 300))
    return []


def system(out, since: str, start: str) -> None:
    j = ["journalctl", "--no-pager", "-o", "short-iso", "--since", start]
    out.text("system/it-factory-services.log", sh([*j, "-u", "it-factory*"], 120))
    out.text("system/docker.log", sh([*j, "-u", "docker.service", "-u", "containerd.service"], 120))
    out.text("system/keepalived.txt", sections([
        ("scripts/ha.sh status", sh(["bash", "scripts/ha.sh", "status"], 30)),
        ("/etc/keepalived/keepalived.conf", cat("/etc/keepalived/keepalived.conf") or "(none: no moving address on this server)\n"),
        ("journalctl -u keepalived", sh([*j, "-u", "keepalived.service"], 120)),
    ]))
    out.text("system/errors.log", sections([
        ("Errors of the system (journalctl -p err)", sh([*j, "-p", "err"], 120)),
        ("Warnings of the kernel (journalctl -k -p warning)", sh([*j, "-k", "-p", "warning"], 120)),
    ]))
    out.text("system/selinux.txt", sections([
        ("SELinux", sh(["getenforce"], 5)),
        (f"Denials since {AUDIT[since]} (ausearch)", sh(["ausearch", "-m", "AVC,USER_AVC,SELINUX_ERR,USER_SELINUX_ERR", "-ts", AUDIT[since], "-i"], 120, tail=3000)),
    ]))
    host = read_env(APP / ".env").get("ITFACTORY_HOST", "")
    out.text("system/network.txt", sections([
        ("Addresses", sh(["ip", "-br", "addr"], 10)),
        ("Routes", sh(["ip", "route"], 10)),
        ("/etc/resolv.conf", cat("/etc/resolv.conf")),
        (f"The name of the page, as this server finds it ({host or 'not set'})", sh(["getent", "hosts", host], 15) if host else "(not set)\n"),
        ("Listening ports", sh(["ss", "-ltnup"], 10)),
        ("Firewall: active zones", sh(["firewall-cmd", "--get-active-zones"], 20)),
        ("Firewall: the zone of this server", sh(["firewall-cmd", "--list-all"], 20)),
    ]))
    out.text("system/services.txt", sections([
        ("Failed services", sh(["systemctl", "--failed", "--no-pager"], 20)),
        ("IT Factory's services, Docker, Keepalived", sh(["systemctl", "status", "--no-pager", "-n", "0", "it-factory-updater.path", "it-factory-logs.path",
                                                          "it-factory-backup.timer", "docker.service", "keepalived.service"], 20)),
    ]))


def settings(out) -> None:
    out.text("it-factory/env.txt", "# The .env of IT Factory; secrets masked\n" + (cat(APP / ".env") or "(no .env: scripts/setup.sh was not run)\n"))
    out.text("it-factory/servers.txt", sections([
        ("scripts/ha.sh servers", sh(["bash", "scripts/ha.sh", "servers"], 30)),
        (str(HAJSON), cat(HAJSON) or "(none: one server)\n"),
        ("/etc/it-factory/replication: role, peer, pg_hba.conf", "\n".join(f"--- {f.name}\n{cat(f)}" for f in sorted((ETC / "replication").glob("*"))
                                                                   if f.name in ("role", "peer", "pg_hba.conf")) or "(none)\n"),
        ("/etc/it-factory/standby.conf", cat(ETC / "standby.conf") or "(none)\n"),
        ("Compose overrides of this server", "\n".join(f"--- {f}\n{cat(f)}" for f in sorted(ETC.glob("compose-*.yml"))) or "(none)\n"),
    ]))
    status = sorted((UPDATES / "status").glob("*.json"), key=mtime, reverse=True)[:20]
    out.text("it-factory/updates.txt", sections([
        ("/etc/it-factory/updater.conf", cat(ETC / "updater.conf") or "(none: the updater is not installed)\n"),
        ("updater.json", cat(UPDATES / "updater.json") or "(none)\n"),
        ("history.json: the updates installed", cat(UPDATES / "history.json") or "(none)\n"),
        ("gone.json: the updates taken back", cat(UPDATES / "gone.json") or "(none)\n"),
        ("The last 20 answers of the updater", "\n".join(f"--- {f.name}\n{cat(f)}" for f in status) or "(none)\n"),
        ("Waiting requests", sh(["ls", "-l", "--time-style=long-iso", str(UPDATES / "requests"), str(UPDATES / "inbox"), str(UPDATES / "logs" / "requests")], 10)),
    ]))
    out.text("it-factory/code.txt", sections([
        ("git describe", sh(git("describe", "--tags", "--always", "--dirty"), 10)),
        ("git status", sh(git("status", "--short", "--branch"), 20)),
        ("The last 15 commits", sh(git("log", "-15", "--format=%h %cd %d %s", "--date=format:%Y-%m-%d %H:%M"), 20)),
    ]))
    out.text("it-factory/backups.txt", sh(["ls", "-l", "--time-style=long-iso", str(APP / "backups")], 10))


SQL = [
    "SELECT version()",
    "SELECT pg_is_in_recovery() AS standby, pg_postmaster_start_time() AS started, now() AS now",
    "SELECT application_name, client_addr, state, sync_state, write_lag, flush_lag, replay_lag FROM pg_stat_replication",
    "SELECT status, sender_host, sender_port, latest_end_time FROM pg_stat_wal_receiver",
    "SELECT now() - pg_last_xact_replay_timestamp() AS standby_behind_by WHERE pg_is_in_recovery()",
    "SELECT pg_size_pretty(pg_database_size(current_database())) AS size",
    "SELECT count(*) AS connections, current_setting('max_connections') AS max_connections FROM pg_stat_activity",
    "SELECT version_num AS tables_version FROM alembic_version",
    "SELECT pid, usename, application_name, client_addr, state, now() - query_start AS running_for, wait_event_type, wait_event, "
    "left(query, 160) AS query FROM pg_stat_activity WHERE state <> 'idle' AND pid <> pg_backend_pid() ORDER BY query_start LIMIT 20",
    "SELECT relname, n_live_tup, n_dead_tup, last_autovacuum FROM pg_stat_user_tables ORDER BY n_live_tup DESC LIMIT 15",
]


def database(out) -> list[str]:
    args = [x for q in SQL for x in ("-c", q)]
    ha3 = ["docker", "compose", "--profile", "ha3", "exec", "-T"]
    if (ok(["docker", "compose", "--profile", "ha3", "ps", "-q", "--status", "running", "pg"], 30) or "").strip():
        # 2.3b, three servers: PostgreSQL under Patroni here (the leader or a replica), what Patroni and etcd say
        out.text("database/state.txt", sh([*ha3, "pg", "psql", "-U", "postgres", "-d", "itfactory", "-X", "-P", "pager=off", *args], 120))
        out.text("database/patroni.txt", sh([*ha3, "pg", "patronictl", "list", "-e"], 60) + "\n" + sh([*ha3, "pg", "patronictl", "history"], 60))
        out.text("database/etcd.txt", "\n".join(sh([*ha3, "etcd", "etcdctl", *a], 60) for a in (["endpoint", "status", "--cluster", "-w", "table"],
                                                                                         ["endpoint", "health", "--cluster"], ["member", "list", "-w", "table"])))
        return []
    if not (ok(["docker", "compose", "ps", "-q", "--status", "running", "db"], 30) or "").strip():
        out.text("database/state.txt", "The built-in database does not run on this server (stopped, or IT Factory uses its own PostgreSQL).\n")
        return []
    out.text("database/state.txt", sh(["docker", "compose", "exec", "-T", "db", "psql", "-U", "itfactory", "-d", "itfactory", "-X", "-P", "pager=off", *args], 120))
    return []


# ---------- the zip
class Zip:
    """The zip being made. Every text goes in masked, under one top folder (unzipped, it makes one folder)."""

    def __init__(self, path: str, top: str, known: list[str]):
        self.z = zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=6)
        self.top, self.known, self.folder = top, known, ""

    def text(self, name: str, text: str) -> None:
        text = mask(text, self.known)
        if len(text) > MAX_TEXT:
            cut = text.find("\n", len(text) - MAX_TEXT) + 1 or len(text) - MAX_TEXT
            text = f"(The first {cut // 1048576 + 1} MB were left out: only the end of this log is kept.)\n" + text[cut:]
        info = zipfile.ZipInfo(f"{self.top}/{self.folder}{name}", time.localtime()[:6])
        info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
        self.z.writestr(info, text.encode("utf-8", "replace"))

    def merge(self, path: str, me: str) -> str:
        """The zip of another server: its server folder goes in this one, next to ours. Returns its folder name."""
        total, name = 0, ""
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                parts = pathlib.PurePosixPath(i.filename).parts
                if i.is_dir() or len(parts) < 3 or any(p in ("..", "") or p.startswith("/") for p in parts):
                    continue  # its README (ours says it all), or a name that would leave the folder
                total += i.file_size
                if total > MAX_REMOTE:
                    break
                name = parts[1] if parts[1] != me else parts[1] + "-other"
                with z.open(i) as f:
                    data = f.read(MAX_TEXT + 1048576)
                saved, self.folder = self.folder, ""
                self.text("/".join([name, *parts[2:]]), data.decode("utf-8", "replace"))
                self.folder = saved
        return name

    def close(self) -> None:
        self.z.close()


def other_servers(me: str) -> list[dict]:
    try:
        servers = json.loads(cat(HAJSON) or "{}").get("servers") or []
    except ValueError:
        return []
    ok = re.compile(r"^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$")
    return [{"name": str(x.get("name", ""))[:32], "ip": x["ip"]} for x in servers
            if isinstance(x, dict) and ok.match(str(x.get("ip", ""))) and x.get("name") != me and not held(x["ip"])]


def fetch(x: dict, since: str, folder: str) -> tuple[str, str]:
    """The zip of another server, made there (ha.sh logs-of: the servers' key, then remote-logs). (path, "") or ("", why)."""
    path = os.path.join(folder, f"{x['name'] or 'server'}.zip")
    try:
        with open(path, "wb") as f:
            r = subprocess.run(["bash", "scripts/ha.sh", "logs-of", x["ip"], since], cwd=str(APP), stdin=subprocess.DEVNULL,  # noqa: S603, S607
                               stdout=f, stderr=subprocess.PIPE, timeout=900, env=ENV, check=False)
    except subprocess.TimeoutExpired:
        return "", "no answer in 15 minutes"
    except OSError as e:
        return "", str(e)
    if r.returncode or not zipfile.is_zipfile(path):
        said = r.stderr.decode("utf-8", "replace").strip().splitlines()
        return "", (said[-1] if said else "it sent no zip")[:300]
    return path, ""


def home() -> pathlib.Path:
    """The home folder of the person who ran sudo, so that they can copy the zip to their PC; else root's."""
    user = os.environ.get("SUDO_USER", "")
    if user and user != "root":
        try:
            return pathlib.Path(pwd.getpwnam(user).pw_dir)
        except KeyError:
            pass
    return pathlib.Path.home()


def readme(me: str, since: str, by: str, servers: list[str], missed: list[str], started: dt.datetime, seconds: float) -> str:
    asked = f"Asked by {by} in Maintenance, Logs." if by else f"Made from the shell{' by ' + os.environ['SUDO_USER'] if os.environ.get('SUDO_USER') else ''}."
    lines = [
        f"IT Factory logs, made on {me} on {started:%d %B %Y at %H:%M} ({time.strftime('%Z')}), for {SAID[since]}, in {seconds:.0f} seconds.",
        f"Servers: {', '.join(servers)}.",
        asked,
        "",
        "Passwords, keys and tokens are masked (***). The master key, the private keys and the database are never read into this zip.",
        "IT Factory sent this zip nowhere: it is yours to keep, or to give to whoever helps you.",
        "",
        "In the folder of each server:",
        "  summary.txt         version, what check.sh says, the server, time, disks, memory, Docker, the certificate of the page",
        "  containers/         the state of each container (health, restarts), then the log of each container",
        "  system/             IT Factory's services (updater, logs, backup), Docker, Keepalived, errors, SELinux, network, firewall",
        "  it-factory/         the settings (.env, secrets masked), the servers, the updates, the code (Git), the backups",
        "  database/state.txt  replication, size, connections, the version of the tables, what runs now",
        "  database/patroni.txt, etcd.txt  with three servers: the members, who leads, the failovers, the health of etcd",
    ]
    if missed:
        lines += ["", "Not in this zip:", *(f"  {m}" for m in missed)]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description="The logs of IT Factory in one zip, for troubleshooting. Passwords, keys and tokens are masked.")
    a.add_argument("--since", choices=list(SINCE), default="24h", help="1h, 24h (default) or 7d")
    a.add_argument("--all", action="store_true", help="every server of Deployment and recovery, through the servers' key")
    a.add_argument("--out", help="where to write the zip (default: your home folder)")
    a.add_argument("--stdout", action="store_true", help="write the zip on standard output (ha.sh remote-logs)")
    a.add_argument("--progress", action="store_true", help="say STEPS, STEP n and RESULT for the updater")
    a.add_argument("--by", default="", help="who asked, for the README")
    o = a.parse_args(argv)
    if os.geteuid() != 0 and os.environ.get("ITFACTORY_LOGS_ANY_USER") != "1":
        print("Run it with sudo: cd /opt/it-factory && sudo bash scripts/logs.sh", file=sys.stderr)
        return 1
    started, t0 = dt.datetime.now(), time.time()
    env = read_env(APP / ".env")
    me = server_name(env)
    top = f"it-factory-logs-{'all' if o.all else me}-{started:%Y%m%d-%H%M}"
    by = re.sub(r"[\x00-\x1f\x7f]", "", o.by)[:120]
    others = other_servers(me) if o.all else []
    labels = ["The summary of the server", "The containers and their logs", "The logs of the system", "The settings, the servers and the updates",
              "The database", *(f"The logs of {x['name']}" for x in others), "Close the zip"]

    def step(n: int) -> None:
        if o.progress:
            print(f"STEP {n} {labels[n - 1]}", flush=True)
        elif not o.stdout:
            print(f"{n}/{len(labels)} {labels[n - 1]}", flush=True)

    if o.progress:
        print("STEPS " + "|".join(labels), flush=True)
    # on disk rather than in /tmp (memory on some servers): the zip of every server may be large. mkdtemp: private, 0700
    work = tempfile.mkdtemp(prefix="it-factory-logs-", dir="/var/tmp" if os.access("/var/tmp", os.W_OK) else None)  # noqa: S108
    target = pathlib.Path(o.out) if o.out else pathlib.Path(work) / f"{top}.zip" if o.stdout else home() / f"{top}.zip"
    old = os.umask(0o077)
    try:
        z = Zip(str(target), top, known_secrets(env))
        z.folder = f"{me}/"
        missed: list[str] = []
        step(1)
        z.text("summary.txt", summary(env, me))
        step(2)
        missed += containers(z, o.since)
        step(3)
        system(z, o.since, (started - dt.timedelta(seconds=SINCE[o.since])).strftime("%Y-%m-%d %H:%M:%S"))
        step(4)
        settings(z)
        step(5)
        missed += database(z)
        servers = [f"{me} (this one)"]
        for n, x in enumerate(others, 6):
            step(n)
            path, why = fetch(x, o.since, work)
            if path:
                servers.append(z.merge(path, me) or x["name"])
            else:
                missed.append(f"{x['name']} ({x['ip']}): {why}")
                print(f"{x['name']} ({x['ip']}) did not give its logs: {why}", file=sys.stderr if o.stdout else sys.stdout, flush=True)
        step(len(labels))
        z.folder = ""
        z.text("README.txt", readme(me, o.since, by, servers, missed, started, time.time() - t0))
        z.close()
        with zipfile.ZipFile(target) as check:
            bad = check.testzip()
        if bad:
            print(f"The zip is damaged ({bad}).", file=sys.stderr)
            return 1
        size = target.stat().st_size
        if o.stdout:
            with open(target, "rb") as f:
                shutil.copyfileobj(f, sys.stdout.buffer)
            sys.stdout.buffer.flush()
        elif o.progress:
            print("RESULT " + json.dumps({"file": f"{top}.zip", "size": size, "servers": servers, "missed": missed}), flush=True)
        else:
            user = os.environ.get("SUDO_USER", "")
            if user and user != "root" and not o.out:
                try:
                    os.chown(target, pwd.getpwnam(user).pw_uid, pwd.getpwnam(user).pw_gid)
                except (KeyError, OSError):
                    pass
            print(f"Saved: {target} ({f'{size / 1048576:.1f} MB' if size >= 1048576 else f'{size // 1024 or 1} KB'}). Passwords, keys and tokens are masked; see README.txt inside.")
            if user and user != "root":
                print(f"To copy it to your PC, run this on your PC:\n  scp {user}@{socket.getfqdn()}:{target} .")
        return 0
    finally:
        os.umask(old)
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
