#!/usr/bin/env python3
"""The program of IT Factory on a machine for nkp (2.7d). It runs there as root, and only through sudo, by the user that IT Factory made for itself.

Jerem, 24 December 2026, 08:41: "the setup of remote node for nkp cli instead of on the server". The program nkp no longer runs on the server of IT
Factory, which holds the vault: it runs on a Linux VM of its own. IT Factory puts this file in /var/lib/it-factory-nkp, with a sudo rule for this
file alone, and speaks to it over SSH with a key of its own. Only the Python standard library is used.

    box.py install USER FROM     the user, its key, the sudo rule, a container tool; the folder was just unpacked (key.pub, ca.pem)
    box.py look [HOST:PORT ...]  what the machine has, and what it reaches; nothing is changed
    box.py put VERSION NAME SHA  a file of a version (nkp, kubectl, bootstrap.tar) on the input, compared
    box.py drop VERSION          a version leaves
    box.py exec VERSION          on the input, JSON {"words", "options", "help", "env", "files", "timeout"}: a --help, or a trial with --dry-run. Answers JSON
    box.py start KIND ID         on the input, the job as JSON, passwords included; it goes on when the line is cut (first, push)
    box.py job ID                the job itself, in a unit of systemd
    box.py status ID [FROM]      its state, and its lines from the line FROM
    box.py out ID                what it left for IT Factory (a kubeconfig, the list of images), once
    box.py stop ID | clean | leave

A job is read in memory and its file removed before anything runs. Options are checked one by one and never go through a shell.
"""

import base64
import hashlib
import json
import os
import pwd
import re
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import tarfile
import time
import urllib.request

VERSION = "1"
HOME = os.environ.get("NKP_BOX_HOME", "/var/lib/it-factory-nkp")
RUN = os.environ.get("NKP_BOX_RUN", "/run/it-factory-nkp")
SUDOERS = os.environ.get("NKP_BOX_SUDOERS", "/etc/sudoers.d/it-factory-nkp")
MEMINFO = os.environ.get("NKP_MEMINFO", "/proc/meminfo")
NAMES = {"nkp": 0o500, "kubectl": 0o500, "bootstrap.tar": 0o400}
V = r"\d+\.\d+\.\d+"
NUM = r"\d+\.\d+(\.\d+)?"
ID = r"[a-f0-9]{8,32}"
STEPS = {
    "first": ["This machine is checked", "A small cluster starts here", "The nodes are made in Prism Central", "The new cluster manages itself", "The platform applications",
              "The small cluster is removed"],
    "push": ["The bundle is read", "The images go to the registry"],
}
IP = r"(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)"
KIND = {"name": r"[a-z0-9]([a-z0-9-]{0,38}[a-z0-9])?", "ip": IP, "range": IP + "-" + IP, "cidr": IP + r"/\d\d?", "num": r"[1-9]\d{0,4}", "yes": r"true",
        "text": r"[A-Za-z0-9_][A-Za-z0-9 ._()/:+@-]{0,199}", "url": r"https://[A-Za-z0-9.-]+(:\d{1,5})?(/[A-Za-z0-9._/-]*)?", "dns": r"(?=.{1,253}$)[a-z0-9-]+(\.[a-z0-9-]+)+", "time": r"\d{1,3}m",
        "ns": r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?", "file": r"\./[a-z][a-z.]{1,20}", "out": r"yaml"}
OPTIONS = {"cluster-name": "name", "endpoint": "url", "control-plane-endpoint-ip": "ip", "kubernetes-service-load-balancer-ip-range": "range", "csi-storage-container": "text",
           "kubernetes-pod-network-cidr": "cidr", "kubernetes-service-cidr": "cidr", "cluster-hostname": "dns", "ssh-username": "name", "insecure": "yes", "airgapped": "yes", "timeout": "time",
           "registry-mirror-url": "url", "registry-mirror-username": "text", "registry-mirror-password": "any", "namespace": "ns", "dry-run": "yes", "output": "out",
           "registry-mirror-cacert": "file", "ssh-public-key-file": "file", "additional-trust-bundle": "file", "kubeconfig": "file",
           **{f"{w}-{k}": t for w in ("control-plane", "worker") for k, t in (("prism-element-cluster", "text"), ("subnets", "text"), ("vm-image", "text"), ("replicas", "num"), ("vcpus", "num"),
                                                                              ("memory", "num"), ("disk-size", "num"), ("pc-project", "text"))}}
SAYS = [(2, r"cluster infrastructure to be ready|creating cluster resources|generating cluster resources|control-?planes? to be ready|machines? to be ready"),
        (3, r"moving|pivot|capi components.*(target|new cluster|self)|self-managed"), (4, r"kommander|platform applications|helmrelease|appdeployment"),
        (5, r"delet\w+ (the )?bootstrap|bootstrap cluster deleted")]
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\r")
PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"


class Stop(Exception):
    """Said to IT Factory, and on the page."""


def sh(*cmd: str, check: bool = True, **kw) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    except OSError as e:
        if check:
            raise Stop(f"{cmd[0]} does not start: {e.strerror}") from None
        return ""
    if check and r.returncode:
        raise Stop(f"{cmd[0]} {cmd[1] if len(cmd) > 1 else ''}: {((r.stderr or r.stdout).strip().splitlines() or ['it failed'])[-1][:300]}")
    return r.stdout


def tool() -> str:
    """The container tool of this machine: docker when it is there, else podman, else nothing."""
    return next((t for t in ("docker", "podman") if shutil.which(t, path=os.environ.get("PATH", PATH))), "")


def sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while piece := f.read(8 << 20):
            h.update(piece)
    return h.hexdigest()


def at(*parts: str) -> str:
    return os.path.join(HOME, *parts)


def version(v: str) -> str:
    if not re.fullmatch(V, v):
        raise Stop("This is not a version of NKP.")
    return v


def job_id(i: str) -> str:
    if not re.fullmatch(ID, i):
        raise Stop("This is not a job.")
    return i


# ---------- what the machine has


def small() -> list[str]:
    """The containers of a temporary cluster of nkp on this machine, nobody else's."""
    t = tool()
    out = sh(t, "ps", "-a", "--filter", "label=io.x-k8s.kind.cluster", "--format", '{{.Names}} {{.Label "io.x-k8s.kind.cluster"}}', check=False) if t else ""
    return [x.split()[0] for x in out.splitlines() if len(x.split()) == 2 and x.split()[1].startswith("konvoy-capi-bootstrapper")]


def memory() -> tuple[int, int]:
    """(all, free) in bytes."""
    got = {}
    with open(MEMINFO) as f:
        for x in f:
            k, _, v = x.partition(":")
            got[k] = int(v.split()[0]) * 1024
    return got.get("MemTotal", 0), got.get("MemAvailable", 0)


def running() -> str:
    """The job that runs now, or nothing."""
    try:
        for n in sorted(os.listdir(at("jobs"))):
            if n.endswith(".state"):
                with open(at("jobs", n)) as f:
                    st = f.read().split("|")
                if st[0] == "running" and alive(st[1] if len(st) > 1 else ""):
                    return n[:-6]
    except OSError:
        pass
    return ""


def alive(pid: str) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except (ValueError, OSError):
        return False


def look(reach: list[str]) -> None:
    try:
        with open("/etc/os-release") as f:
            rel = dict(x.strip().split("=", 1) for x in f if "=" in x)
    except OSError:
        rel = {}
    print(f"os|{rel.get('ID', '').strip(chr(34))}|{rel.get('VERSION_ID', '').strip(chr(34))}|{rel.get('PRETTY_NAME', 'Linux').strip(chr(34))}")
    print(f"name|{socket.gethostname()}")
    print(f"cpu|{os.cpu_count() or 0}")
    print("mem|%d|%d" % memory())
    where = HOME if os.path.isdir(HOME) else "/var/lib"
    print(f"disk|{shutil.disk_usage(where).free}|{shutil.disk_usage(where).total}")
    t = tool()
    said = sh(t, "--version", check=False).strip() if t else ""
    print(f"tool|{t}|{(re.search(NUM, said) or [''])[0]}")
    print(f"python|{sys.version_info[0]}.{sys.version_info[1]}")
    print(f"clock|{int(time.time())}")
    print(f"kit|{VERSION if os.path.isfile(at('box.py')) else ''}")
    print(f"busy|{running()}")
    print(f"small|{len(small())}")
    for x in reach[:12]:
        host, _, port = x.rpartition(":")
        if not re.fullmatch(r"[A-Za-z0-9.-]{1,253}", host) or not port.isdigit():
            continue
        try:
            socket.create_connection((host, int(port)), timeout=4).close()
            print(f"reach|{x}|ok")
        except OSError as e:
            print(f"reach|{x}|{type(e).__name__}")
    try:
        for v in sorted(os.listdir(at("programs"))):
            if re.fullmatch(V, v):
                print("prog|" + v + "|" + "|".join(sha(at("programs", v, n)) if os.path.isfile(at("programs", v, n)) else "-" for n in NAMES))
    except OSError:
        pass


# ---------- set up, and leave


def install(user: str, source: str) -> None:
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", user) or not re.fullmatch(IP + r"(," + IP + r"){0,7}", source):
        raise Stop("This request is refused.")
    with open(at("key.pub")) as f:
        pub = f.read().strip()
    if not re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/=]{60,100}", pub):
        raise Stop("This is not the key of IT Factory.")
    try:
        pwd.getpwnam(user)
    except KeyError:
        sh("useradd", "--system", "--create-home", "--shell", "/bin/sh", user)
    who = pwd.getpwnam(user)
    d = os.path.join(who.pw_dir, ".ssh")
    os.makedirs(d, mode=0o700, exist_ok=True)
    with open(os.path.join(d, "authorized_keys"), "w") as f:
        f.write(f'from="{source}",restrict {pub} it-factory\n')
    for p in (d, os.path.join(d, "authorized_keys")):
        os.chown(p, who.pw_uid, who.pw_gid)
    os.chmod(os.path.join(d, "authorized_keys"), 0o600)
    if shutil.which("restorecon"):
        sh("restorecon", "-R", d, check=False)
    rule = f"{user} ALL=(root) NOPASSWD: {at('box.py')}\nDefaults:{user} !requiretty\n"
    tmp = SUDOERS + ".new"
    with open(tmp, "w") as f:
        f.write(rule)
    os.chmod(tmp, 0o440)
    if shutil.which("visudo"):
        sh("visudo", "-cf", tmp)
    os.replace(tmp, SUDOERS)
    print("user|ready")
    if not tool():
        if shutil.which("dnf"):
            sh("dnf", "-y", "-q", "install", "podman", timeout=900)
        elif shutil.which("apt-get"):
            sh("apt-get", "-y", "-q", "install", "podman", timeout=900, env={"PATH": PATH, "DEBIAN_FRONTEND": "noninteractive"})
        if not tool():
            raise Stop("No Docker and no Podman on this machine, and its repositories have no Podman: install one of them, then Set it up again.")
        print("tool|installed")
    for x in ("programs", "jobs"):
        os.makedirs(at(x), mode=0o700, exist_ok=True)
    os.chmod(at("box.py"), 0o700)
    print("ready")


def leave() -> None:
    """Take IT Factory away from this machine. What nkp made in Prism Central is not touched."""
    if running():
        raise Stop("A job runs on this machine: wait for its end, or stop it.")
    clean()
    if os.path.isfile(SUDOERS):
        os.remove(SUDOERS)
    if os.path.basename(HOME) == "it-factory-nkp":
        shutil.rmtree(HOME, ignore_errors=True)
    print("left")


def clean() -> None:
    t = tool()
    for name in small():
        sh(t, "rm", "-f", "-v", name, check=False)
        print(f"Removed: {name}")
    for d in (at("jobs"), RUN):
        if os.path.isdir(d):
            for n in os.listdir(d):
                p = os.path.join(d, n)
                shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else os.remove(p)
    print("clean")


# ---------- the programs


def put(v: str, name: str, want: str) -> None:
    if name not in NAMES or not re.fullmatch(r"[0-9a-f]{64}", want):
        raise Stop("This file is refused.")
    d = at("programs", version(v))
    os.makedirs(d, mode=0o700, exist_ok=True)
    tmp, h = os.path.join(d, name + ".part"), hashlib.sha256()
    with open(tmp, "wb") as out:
        while piece := sys.stdin.buffer.read(4 << 20):
            h.update(piece)
            out.write(piece)
    if h.hexdigest() != want:
        os.remove(tmp)
        raise Stop(f"{name} did not come whole: its SHA-256 is {h.hexdigest()}. Nothing was kept.")
    os.chmod(tmp, NAMES[name])
    os.replace(tmp, os.path.join(d, name))
    print("kept")


def drop(v: str) -> None:
    shutil.rmtree(at("programs", version(v)), ignore_errors=True)
    print("dropped")


def program(v: str) -> str:
    p = at("programs", version(v), "nkp")
    if not os.path.isfile(p):
        raise Stop(f"The program nkp {v} is not on this machine.")
    return p


def options(opts: dict, where: str = "") -> list[str]:
    """The options, one by one, each of its kind. A file is one that IT Factory sent with the request."""
    out = []
    for k, v in opts.items():
        v = str(v)
        kind = OPTIONS.get(k, "")
        if not kind or (kind != "any" and not re.fullmatch(KIND[kind], v)) or (kind == "any" and ("\n" in v or len(v) > 500)):
            raise Stop(f"The option {str(k)[:60]} is refused.")
        if kind == "file":
            v = os.path.join(where, v[2:])
        out.append(f"--{k}" if v == "true" and kind == "yes" else f"--{k}={v}")
    return out


def env_for(home: str, more: dict | None = None) -> dict:
    e = {"PATH": f"{home}:{PATH}", "HOME": home, "TMPDIR": home, "LANG": "C.UTF-8", "NO_COLOR": "1"}
    if tool() == "podman":
        e["KIND_EXPERIMENTAL_PROVIDER"] = "podman"
    for k, v in (more or {}).items():
        if k in ("NUTANIX_USER", "NUTANIX_PASSWORD") and isinstance(v, str) and "\n" not in v:
            e[k] = v
    return e


def files_in(d: str, files: dict) -> None:
    for n, text in (files or {}).items():
        if not re.fullmatch(r"[a-z][a-z.]{1,20}", n) or not isinstance(text, str) or len(text) > 2_000_000:
            raise Stop("A file of this request is refused.")
        fd = os.open(os.path.join(d, n), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(text)


def execute(v: str) -> None:
    """A --help, or a trial that writes nothing: only these two."""
    r = json.load(sys.stdin)
    words, opts = [str(x) for x in r.get("words") or []], r.get("options") or {}
    if tuple(words) not in (("create", "cluster", "nutanix"), ("push", "bundle"), ("create", "image", "nutanix"), ("upgrade",), ("upgrade", "nkp"), ("upgrade", "cluster", "nutanix")):
        raise Stop("This command is not one that IT Factory tries.")
    helps = bool(r.get("help"))
    if not helps and (words != ["create", "cluster", "nutanix"] or opts.get("dry-run") != "true"):
        raise Stop("Only a trial with --dry-run is run this way.")
    os.makedirs(RUN, mode=0o700, exist_ok=True)
    d = os.path.join(RUN, "try-" + os.urandom(6).hex())
    os.mkdir(d, 0o700)
    try:
        files_in(d, r.get("files"))
        args = [program(v), *words, *(["--help"] if helps else options(opts, d))]
        try:
            p = subprocess.run(args, env=env_for(d, r.get("env")), cwd=d, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=min(int(r.get("timeout") or 120), 600))
            code, out = p.returncode, p.stdout.decode(errors="replace")
        except subprocess.TimeoutExpired:
            code, out = 124, "It did not end in time."
        print(json.dumps({"code": code, "out": ANSI.sub("", out)[-4_000_000:]}))
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---------- a job that goes on when the line is cut


def start(kind: str, i: str) -> None:
    if kind not in STEPS:
        raise Stop("This is not a job of IT Factory.")
    job_id(i)
    busy = running()
    if busy:
        raise Stop(f"busy|{busy}")
    text = sys.stdin.read()
    json.loads(text)["version"]  # a request that cannot be read stops here
    os.makedirs(RUN, mode=0o700, exist_ok=True)
    os.makedirs(at("jobs"), mode=0o700, exist_ok=True)
    fd = os.open(os.path.join(RUN, i + ".json"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    with open(at("jobs", i + ".log"), "w") as f:
        f.write("KIND " + kind + "\nSTEPS " + "|".join(STEPS[kind]) + "\n")
    with open(at("jobs", i + ".state"), "w") as f:
        f.write("running|0|")
    me = [sys.executable, os.path.abspath(__file__), "job", i]
    if shutil.which("systemd-run") and os.path.isdir("/run/systemd/system") and not os.environ.get("NKP_BOX_PLAIN"):
        sh("systemd-run", "--quiet", "--collect", f"--unit=it-factory-nkp-{i}", "--property=KillMode=control-group", f"--setenv=PATH={os.environ.get('PATH', PATH)}", *me)
    else:
        subprocess.Popen(me, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    print("started")


class Log:
    """The lines of a job, with its steps."""

    def __init__(self, i: str, hide: list[str]):
        self.path, self.hide, self.here = at("jobs", i + ".log"), sorted((h for h in hide if h), key=len, reverse=True), -1

    def say(self, text: str) -> None:
        text = ANSI.sub("", text).rstrip()
        for h in self.hide:
            text = text.replace(h, "••••••")
        if text.strip():
            with open(self.path, "a") as f:
                f.write(text[:400] + "\n")

    def step(self, n: int) -> None:
        if n > self.here:
            self.here = n
            self.say(f"STEP {n + 1}")


def job(i: str) -> int:
    job_id(i)
    state = at("jobs", i + ".state")
    with open(state, "w") as f:
        f.write(f"running|{os.getpid()}|")
    log, kind = Log(i, []), ""
    try:
        p = os.path.join(RUN, i + ".json")
        with open(p) as f:
            j = json.load(f)
        os.remove(p)
        with open(at("jobs", i + ".log")) as f:
            kind = f.readline().split()[1]
        log.hide = sorted((str(v) for k, v in (j.get("secret") or {}).items() if v and k.endswith("password")), key=len, reverse=True)
        got = {"first": first, "push": push}[kind](j, log, i)
        fd = os.open(at("jobs", i + ".out"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(got, f)
        with open(state, "w") as f:
            f.write("done||")
        return 0
    except Stop as e:
        why = str(e)
    except (KeyError, ValueError, TypeError, OSError) as e:
        why = f"The request could not be read, or a file is missing: {type(e).__name__} {str(e)[:200]}"
    log.say(why)
    with open(state, "w") as f:
        f.write("failed||" + why.replace("\n", " ")[:500])
    return 1


def status(i: str, start_at: int = 0) -> None:
    job_id(i)
    try:
        with open(at("jobs", i + ".state")) as f:
            st, pid, why = (f.read().split("|", 2) + ["", ""])[:3]
        with open(at("jobs", i + ".log")) as f:
            lines = f.read().splitlines()
    except OSError:
        print("state|unknown|")
        return
    if st == "running" and pid != "0" and not alive(pid):
        st, why = "failed", "It stopped without a word: the machine restarted, or the job was killed."
    print(f"state|{st}|{why}")
    print(f"lines|{len(lines)}")
    print("---")
    print("\n".join(lines[max(0, start_at):][-400:]))


def out(i: str) -> None:
    p = at("jobs", job_id(i) + ".out")
    with open(p) as f:
        sys.stdout.write(f.read())
    os.remove(p)


def stop(i: str) -> None:
    job_id(i)
    if shutil.which("systemctl") and os.path.isdir("/run/systemd/system"):
        sh("systemctl", "stop", f"it-factory-nkp-{i}", check=False)
    try:
        with open(at("jobs", i + ".state")) as f:
            st, pid, _ = (f.read().split("|", 2) + ["", ""])[:3]
        if st == "running":
            if alive(pid):
                os.killpg(int(pid), signal.SIGTERM)
            with open(at("jobs", i + ".state"), "w") as f:
                f.write("failed||Stopped, as asked.")
    except (OSError, ValueError):
        pass
    print("stopped")


# ---------- the first cluster


def network(t: str, cidr: str) -> None:
    """The network of the small cluster, called kind: the one asked for, so that it covers no network of the lab."""
    have = sh(t, "network", "inspect", "kind", "--format", "{{range .IPAM.Config}}{{.Subnet}} {{end}}|{{len .Containers}}", check=False).strip()
    if have:
        nets, _, n = have.partition("|")
        if cidr in nets.split():
            return
        if n not in ("0", ""):
            raise Stop("The network kind of this machine is used by something else.")
        sh(t, "network", "rm", "kind")
    sh(t, "network", "create", "kind", "--driver", "bridge", "--subnet", cidr)


def first(j: dict, log: Log, i: str) -> dict:
    v, secret = version(str(j["version"])), j["secret"]
    if not re.fullmatch(KIND["cidr"], j["net"]):
        raise Stop("This request is refused.")
    name = j["options"]["cluster-name"]
    log.step(0)
    t = tool()
    if not t:
        raise Stop("No Docker and no Podman on this machine.")
    if small():
        raise Stop("A temporary cluster is on this machine already, from another install: Clean it first.")
    free = memory()[1] / 1073741824
    if free < 8:
        raise Stop(f"{free:.1f} GB of memory are free, and 8 are needed for the time of the install.")
    left = shutil.disk_usage(HOME).free / 1e9
    if left < 20:
        raise Stop(f"{left:.0f} GB are free on the disk, and 20 are needed.")
    log.say(f"{free:.0f} GB of memory and {left:.0f} GB of disk are free, with {t}")
    work = at("jobs", i)
    os.mkdir(work, 0o700)
    for n in NAMES:
        if not os.path.isfile(at("programs", v, n)):
            raise Stop(f"{n} of NKP {v} is not on this machine.")
    for n in ("nkp", "kubectl"):
        os.symlink(at("programs", v, n), os.path.join(work, n))
    files_in(work, {n: text for n, text in (("ca.pem", j.get("ca")), ("mirror.pem", j.get("mirror_ca")), ("ssh.pub", j.get("ssh"))) if text})
    opts = dict(j["options"])
    for n, opt in (("ca.pem", "additional-trust-bundle"), ("mirror.pem", "registry-mirror-cacert"), ("ssh.pub", "ssh-public-key-file")):
        if os.path.exists(os.path.join(work, n)):
            opts[opt] = "./" + n
    if secret.get("mirror_password"):
        opts["registry-mirror-password"] = secret["mirror_password"]
    args, env = options(opts, work), env_for(work, {"NUTANIX_USER": secret["pc_user"], "NUTANIX_PASSWORD": secret["pc_password"]})
    said = sh(program(v), "create", "cluster", "nutanix", "--help", env=env, cwd=work)
    if j.get("ca") and re.search(r"--additional-trust-bundle.*base64", said, re.I):
        args = [f"--additional-trust-bundle={base64.b64encode(j['ca'].encode()).decode()}" if x.startswith("--additional-trust-bundle=") else x for x in args]
    miss = [x.split("=", 1)[0] for x in args if not re.search(rf"{re.escape(x.split('=', 1)[0])}\b", said)]
    if miss:
        raise Stop(f"This version of nkp has no option {', '.join(miss)}. Nothing was made.")
    log.step(1)
    sh(t, "load", "-q", "-i", at("programs", v, "bootstrap.tar"))
    network(t, j["net"])
    p = subprocess.Popen([program(v), "create", "cluster", "nutanix", *args, "--self-managed"], env=env, cwd=work, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, errors="replace")
    last = ""
    for x in p.stdout:
        x = ANSI.sub("", x).rstrip()
        if not x.strip():
            continue
        last = x
        n = next((n for n, pat in SAYS if n > log.here and re.search(pat, x, re.I)), 0)
        if n:
            log.step(n)
        log.say(x[:280])
    if p.wait():
        raise Stop(f"nkp stopped: {last[-300:]}")
    log.step(5)
    conf = os.path.join(work, f"{name}.conf")
    text = open(conf).read() if os.path.exists(conf) else sh(program(v), "get", "kubeconfig", f"--cluster-name={name}", env=env, cwd=work)
    if "server:" not in text:
        raise Stop("The cluster is made, but nkp gave no kubeconfig: sudo nkp get kubeconfig on this machine.")
    with open(conf, "w") as f:
        f.write(text)
    os.chmod(conf, 0o600)
    board = sh(program(v), "get", "dashboard", f"--kubeconfig={conf}", env=env, cwd=work, check=False)
    find = lambda k: (re.search(rf"{k}[^:]*:\s*(\S+)", board, re.I) or [None, ""])[1]  # noqa: E731
    got = {"name": name, "kubeconfig": text, "url": (re.search(r"https://\S+", board) or [""])[0], "user": find("user"), "password": find("pass")}
    for c in small():
        sh(t, "rm", "-f", "-v", c, check=False)
    shutil.rmtree(work, ignore_errors=True)
    return got


# ---------- the images of a version, to a registry


def push(j: dict, log: Log, i: str) -> dict:
    """Read the bundle from the library of IT Factory over HTTPS, keep the parts asked, and send each one with nkp push bundle."""
    v, reg, parts = version(str(j["version"])), j["registry"], j["parts"]
    if not re.fullmatch(KIND["url"] + r"[A-Za-z0-9_-]*", j["url"]) or not re.fullmatch(KIND["url"], reg["url"]) or not isinstance(parts, dict) or not 0 < len(parts) < 12:
        raise Stop("This request is refused.")
    want = {k: re.compile(p) for k, p in parts.items() if re.fullmatch(r"[a-z]{1,12}", k)}
    work = at("jobs", i)
    os.mkdir(work, 0o700)
    log.step(0)
    found, images = {}, {}
    try:
        ctx = ssl.create_default_context(cadata=j["ca"]) if j.get("ca") else ssl.create_default_context()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=ctx))
        with opener.open(j["url"], timeout=60) as r:
            if j.get("whole"):
                k = next(iter(want))
                found[k] = os.path.join(work, k + ".tar")
                with open(found[k], "wb") as o:
                    shutil.copyfileobj(r, o, 8 << 20)
            else:
                with tarfile.open(fileobj=r, mode="r|*") as t:
                    for m in t:
                        k = next((k for k, p in want.items() if p.search(m.name)), "") if m.isreg() else ""
                        if k:
                            found[k] = os.path.join(work, k + ".tar")
                            with open(found[k], "wb") as o:
                                shutil.copyfileobj(t.extractfile(m), o, 8 << 20)
                            log.say(f"{k}: {m.size / 1e9:.1f} GB")
    except (OSError, tarfile.TarError, EOFError, ValueError) as e:
        raise Stop(f"The bundle could not be read from IT Factory: {type(e).__name__} {str(e)[:160]}") from None
    miss = [k for k in want if k not in found]
    if miss:
        raise Stop(f"The bundle does not hold: {', '.join(miss)}.")
    for k, p in found.items():
        with tarfile.open(p) as t:
            m = next((m for m in t if m.isreg() and m.name.lstrip("./") == "images.yaml"), None)
            if m is None or m.size > 20_000_000:
                raise Stop(f"The part {k} does not say which images it holds.")
            images[k] = t.extractfile(m).read().decode(errors="replace")
    files_in(work, {"ca.pem": reg["ca"]} if reg.get("ca") else {})
    log.hide = [reg["password"]]
    said = sh(program(v), "push", "bundle", "--help", env=env_for(work), cwd=work)
    log.step(1)
    for k, p in found.items():
        args = [f"--bundle={p}", f"--to-registry={reg['url']}", f"--to-registry-username={reg['user']}", f"--to-registry-password={reg['password']}"]
        if reg.get("ca"):
            args.append(f"--to-registry-ca-cert-file={os.path.join(work, 'ca.pem')}")
        args += [x for x in ("--on-existing-tag=skip", "--image-push-concurrency=4") if re.search(re.escape(x.split("=")[0]) + r"\b", said)]
        log.say(f"PART {k}")
        q = subprocess.Popen([program(v), "push", "bundle", *args], env=env_for(work), cwd=work, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             errors="replace")
        last = ""
        for x in q.stdout:
            if x.strip():
                last = x
                log.say(x)
        if q.wait():
            raise Stop(f"nkp push bundle stopped on the part {k}: {ANSI.sub('', last).strip()[-300:]}")
    shutil.rmtree(work, ignore_errors=True)
    return {"images": images}


def main(a: list[str]) -> int:
    try:
        do, rest = (a[0] if a else ""), a[1:]
        if do == "look":
            look(rest)
        elif do == "install" and len(rest) == 2:
            install(*rest)
        elif do == "put" and len(rest) == 3:
            put(*rest)
        elif do == "drop" and len(rest) == 1:
            drop(rest[0])
        elif do == "exec" and len(rest) == 1:
            execute(version(rest[0]))
        elif do == "start" and len(rest) == 2:
            start(*rest)
        elif do == "job" and len(rest) == 1:
            return job(rest[0])
        elif do == "status" and rest:
            status(rest[0], int(rest[1]) if len(rest) > 1 and rest[1].isdigit() else 0)
        elif do == "out" and len(rest) == 1:
            out(rest[0])
        elif do == "stop" and len(rest) == 1:
            stop(rest[0])
        elif do == "clean":
            if running():
                raise Stop("A job runs on this machine: wait for its end, or stop it.")
            clean()
        elif do == "leave":
            leave()
        else:
            raise Stop("box.py does not know this.")
        return 0
    except Stop as e:
        print(str(e), file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"{type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
