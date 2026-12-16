"""Job server of the it-factory-ztf container: IT Factory hands it ZTF jobs over the internal network "addons".

Python standard library only. It never gets the Docker socket and publishes no port.

A job is one ZTF command (plan, apply, refresh, destroy) for one cluster, with the files input.yml and global.yml
and the passwords of this run. The passwords go into a variables file in /run/ztf (memory, a tmpfs), given to ztf
with --var-file and deleted when the command ends: input.yml only names them, as {var.ipmi_password}. Every
password is masked in the log. The ZTF state of each cluster stays in /state/<cluster>/state.yml, so the destroy
at the end of a booking finds what apply made.

Every call but /health carries "Authorization: Bearer <token>", the token of /run/secrets/ztf.token.
"""

import hmac
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN_FILE = os.environ.get("ZTF_TOKEN_FILE", "/run/secrets/ztf.token")
STATE = os.environ.get("ZTF_STATE", "/state")
WORK = os.environ.get("ZTF_WORK", "/run/ztf")
ZTF = os.environ.get("ZTF_BIN", "ztf")
PORT = int(os.environ.get("ZTF_PORT", "8790"))
MAX_SECONDS = int(os.environ.get("ZTF_MAX_SECONDS", str(6 * 3600)))  # imaging a cluster takes hours, not days
ACTIONS = {"plan": [], "refresh": [], "apply": ["--auto-approve"], "destroy": ["--auto-approve"]}
CLUSTER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,62}$")
VAR = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
MAX_BODY = 1 << 20
MAX_STATE = 512 << 10  # 2.3: the state of a cluster, sent by IT Factory with each job
KEEP_JOBS = 50
MAX_LINES = 20000
MASK = "••••••"

jobs: dict[str, dict] = {}
lock = threading.Lock()


def token() -> str:
    """The token IT Factory must give, read again at each call so that a new one needs no restart."""
    with open(TOKEN_FILE, encoding="utf-8") as f:
        return f.read().strip()


def ztf_version() -> str:
    """The version line of ztf, shown by /health."""
    try:
        out = subprocess.run([ZTF, "--version"], capture_output=True, text=True, timeout=30).stdout  # noqa: S603  fixed command
        return out.strip().splitlines()[-1] if out.strip() else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def masker(secrets: dict[str, str]):
    """Replace every password (four characters or more) by dots, longest first."""
    values = sorted({v for v in secrets.values() if len(v) >= 4}, key=len, reverse=True)
    return lambda line: re.sub("|".join(re.escape(v) for v in values), MASK, line) if values else line


def yaml_vars(secrets: dict[str, str]) -> str:
    """A YAML file of quoted strings: JSON strings are valid YAML, so no YAML library is needed."""
    return "".join(f"{k}: {json.dumps(v)}\n" for k, v in sorted(secrets.items()))


def check(body: dict) -> str:
    """The reason a job is refused, or an empty string."""
    if not isinstance(body, dict):
        return "Send a JSON object."
    if body.get("action") not in ACTIONS:
        return "action: plan, refresh, apply or destroy."
    if not isinstance(body.get("cluster"), str) or not CLUSTER.match(body["cluster"]):
        return "cluster: letters, digits, dot, dash and underscore, 63 at most."
    if not isinstance(body.get("input"), str) or not body["input"].strip():
        return "input: the content of input.yml."
    if not isinstance(body.get("global", ""), str):
        return "global: the content of global.yml."
    secrets = body.get("secrets", {})
    if not isinstance(secrets, dict) or not all(isinstance(k, str) and VAR.match(k) and isinstance(v, str) for k, v in secrets.items()):
        return "secrets: names of letters, digits and underscore, each with a text value."
    names = set(re.findall(r"\{var\.([A-Za-z_][A-Za-z0-9_]*)\}", body["input"] + body.get("global", "")))
    if names - set(secrets):
        return "No value for " + ", ".join(sorted(names - set(secrets))) + "."
    if not isinstance(body.get("state", ""), str) or len(body.get("state", "")) > MAX_STATE:
        return f"state: the content of state.yml, {MAX_STATE // 1024} KB at most."
    leaked = [k for k, v in secrets.items() if len(v) >= 4 and (v in body["input"] or v in body.get("global", ""))]
    if leaked:
        return "A password is written in the files: name it as {var." + leaked[0] + "} instead."
    return ""


def run(job: dict, body: dict) -> None:
    """Run one ZTF command; the passwords exist only in /run/ztf while it runs."""
    secrets = body.get("secrets", {})
    hide = masker(secrets)
    here = tempfile.mkdtemp(prefix=job["id"][:8] + "-", dir=WORK)
    state_dir = os.path.join(STATE, job["cluster"])
    try:
        os.makedirs(state_dir, mode=0o700, exist_ok=True)
        files = {"input.yml": body["input"], "global.yml": body.get("global", ""), "vars.yml": yaml_vars(secrets)}
        for name, text in files.items():
            fd = os.open(os.path.join(here, name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
        state = os.path.join(state_dir, "state.yml")
        if body.get("state"):  # 2.3: IT Factory keeps the state in its database and sends it: any server goes on with a cluster
            fd = os.open(state + ".part", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(body["state"])
            os.replace(state + ".part", state)
        if not os.path.exists(state):
            subprocess.run([ZTF, "init", "-s", state, "-f"], cwd=here, capture_output=True, timeout=60)  # noqa: S603  fixed command, paths made here
        args = [ZTF, job["action"], "-i", os.path.join(here, "input.yml"), "-g", os.path.join(here, "global.yml"),
                "-s", state, "--var-file", os.path.join(here, "vars.yml"), *ACTIONS[job["action"]]]
        env = {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"), "HOME": here, "ZTF_LOG_FILE": os.path.join(here, "ztf.log"), "LANG": "C.UTF-8"}
        p = subprocess.Popen(args, cwd=here, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")  # noqa: S603  fixed command
        with lock:
            job.update(state="running", started=time.time(), proc=p)
        timer = threading.Timer(MAX_SECONDS, p.kill)
        timer.start()
        try:
            for line in p.stdout:
                with lock:
                    if len(job["lines"]) < MAX_LINES:
                        job["lines"].append(hide(line.rstrip("\n")))
            rc = p.wait()
        finally:
            timer.cancel()
        with lock:
            stopped = job.get("stopping")
            job.update(state="stopped" if stopped else "ok" if rc == 0 else "failed", rc=rc, ended=time.time())
            if rc != 0 and not stopped and time.time() - job["started"] >= MAX_SECONDS:
                job["lines"].append(f"Stopped after {MAX_SECONDS // 3600} hours.")
    except Exception as e:  # noqa: BLE001  a job that cannot start fails, the server goes on
        with lock:
            job.update(state="failed", rc=-1, ended=time.time())
            job["lines"].append(hide(f"Could not run ztf: {e}"))
    finally:
        shutil.rmtree(here, ignore_errors=True)
        with lock:
            job.pop("proc", None)


def public(job: dict) -> dict:
    """What a caller sees of a job: never its lines in full, never a password."""
    return {k: job[k] for k in ("id", "cluster", "action", "state", "rc", "queued", "started", "ended")} | {"lines": len(job["lines"])}


class Handler(BaseHTTPRequestHandler):
    """The HTTP API: /health, /jobs, /jobs/<id>, /jobs/<id>/log, /jobs/<id>/stop, /state/<cluster> (2.3), /state/<cluster>/forget."""
    server_version = "it-factory-ztf"
    sys_version = ""

    def log_message(self, *_):  # no access log: paths carry no secret, but nothing is needed either
        """No access log: nothing in it would help, and less is kept."""
        pass

    def answer(self, code: int, body: dict) -> None:
        """Send one JSON answer."""
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def allowed(self) -> bool:
        """True with the right token; otherwise answer 401."""
        given = self.headers.get("Authorization", "")
        if given.startswith("Bearer ") and hmac.compare_digest(given[7:].strip().encode(), token().encode()):
            return True
        self.answer(401, {"error": "Give the token of /run/secrets/ztf.token."})
        return False

    def do_GET(self):  # noqa: N802  the name http.server calls
        """/health without a token; a job or its log with it."""
        path, _, query = self.path.partition("?")
        if path == "/health":
            with lock:
                busy = sum(j["state"] in ("queued", "running") for j in jobs.values())
            return self.answer(200, {"ok": True, "ztf": VERSION, "running": busy})
        if not self.allowed():
            return None
        st = re.fullmatch(r"/state/([^/]+)", path)
        if st:  # 2.3: the state of a cluster, for IT Factory to keep in its database
            name = st.group(1)
            if not CLUSTER.match(name):
                return self.answer(400, {"error": "cluster: letters, digits, dot, dash and underscore, 63 at most."})
            try:
                with open(os.path.join(STATE, name, "state.yml"), encoding="utf-8") as f:
                    return self.answer(200, {"cluster": name, "state": f.read(MAX_STATE + 1)[:MAX_STATE]})
            except OSError:
                return self.answer(200, {"cluster": name, "state": ""})
        m = re.fullmatch(r"/jobs/([0-9a-f-]{36})(/log)?", path)
        with lock:
            job = jobs.get(m.group(1)) if m else None
            if job is None:
                return self.answer(404, {"error": "No such job."})
            if m.group(2):
                start = int(dict(x.split("=", 1) for x in query.split("&") if "=" in x).get("from", "0") or 0)
                return self.answer(200, {"lines": job["lines"][start:start + 2000], "next": min(len(job["lines"]), start + 2000), "state": job["state"]})
            return self.answer(200, public(job))

    def do_POST(self):  # noqa: N802  the name http.server calls
        """Start a job, or stop one."""
        if not self.allowed():
            return None
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            return self.answer(413, {"error": "1 MB at most."})
        forget = re.fullmatch(r"/state/([^/]+)/forget", self.path)
        if forget:  # the end of a booking: the next deployment of this cluster starts from an empty state
            name = forget.group(1)
            if not CLUSTER.match(name):
                return self.answer(400, {"error": "cluster: letters, digits, dot, dash and underscore, 63 at most."})
            with lock:
                if any(j["cluster"] == name and j["state"] in ("queued", "running") for j in jobs.values()):
                    return self.answer(409, {"error": f"A job for {name} is running: wait for its end."})
                shutil.rmtree(os.path.join(STATE, name), ignore_errors=True)
            return self.answer(200, {"ok": True, "cluster": name})
        stop = re.fullmatch(r"/jobs/([0-9a-f-]{36})/stop", self.path)
        if stop:
            with lock:
                job = jobs.get(stop.group(1))
                if job is None:
                    return self.answer(404, {"error": "No such job."})
                if job.get("proc"):
                    job["stopping"] = True
                    job["proc"].terminate()
                return self.answer(200, public(job))
        if self.path != "/jobs":
            return self.answer(404, {"error": "No such address."})
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self.answer(400, {"error": "Send a JSON object."})
        why = check(body)
        if why:
            return self.answer(400, {"error": why})
        with lock:
            if any(j["cluster"] == body["cluster"] and j["state"] in ("queued", "running") for j in jobs.values()):
                return self.answer(409, {"error": f"A job for {body['cluster']} is already running: one at a time per cluster."})
            job = {"id": str(uuid.uuid4()), "cluster": body["cluster"], "action": body["action"], "state": "queued", "rc": None,
                   "queued": time.time(), "started": None, "ended": None, "lines": []}
            jobs[job["id"]] = job
            for old in sorted((j for j in jobs.values() if j["state"] not in ("queued", "running")), key=lambda j: j["queued"])[:-KEEP_JOBS]:
                jobs.pop(old["id"], None)
        threading.Thread(target=run, args=(job, body), daemon=True).start()
        return self.answer(202, public(job))


VERSION = ""

if __name__ == "__main__":
    os.makedirs(WORK, mode=0o700, exist_ok=True)
    token()  # stop at once when the token is missing
    VERSION = ztf_version()
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()  # noqa: S104  only on the internal network "addons", no published port
