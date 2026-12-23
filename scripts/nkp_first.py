#!/usr/bin/env python3
"""The first cluster of NKP, made from this server (2.7b). Run by the updater as root, never by the web application.

Jerem, 23 December 2026, 11:59: "We can't use the local server directly ?" nkp starts a small temporary cluster in Docker (kind), which makes the
real one in Prism Central, moves the management there, installs the platform applications, and is removed.

    RUN_FILE=/run/.../job.json RUN_OUT=/run/.../job.out python3 scripts/nkp_first.py          make it
    python3 scripts/nkp_first.py clean                                                       remove what a failed one left here

RUN_FILE is JSON: {"version", "files": where the program is, "net": the network of the small cluster, "options": {option: value}, "secret":
{"pc_user", "pc_password", "mirror_password"}, "ca": PEM, "mirror_ca": PEM, "ssh": public key}. The options are those of OPTIONS below, each checked by
its kind, and never go through a shell. The program, kubectl and the bootstrap image must be those root allowed (/etc/it-factory/nkp-allowed): they are
copied where only root writes, and the copy is compared. RUN_OUT gets the kubeconfig and the account of the dashboard, for IT Factory alone.
Only the Python standard library is used.
"""

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

ALLOWED = os.environ.get("NKP_ALLOWED", "/etc/it-factory/nkp-allowed")
WORK = os.environ.get("NKP_WORK", "/var/lib/it-factory-nkp")
APP_UID = 10001
STEPS = ["This server is checked", "A small cluster starts here", "The nodes are made in Prism Central", "The new cluster manages itself", "The platform applications", "The small cluster is removed"]
IP = r"(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)"
KIND = {"name": r"[a-z0-9]([a-z0-9-]{0,38}[a-z0-9])?", "ip": IP, "range": IP + "-" + IP, "cidr": IP + r"/\d\d?", "num": r"[1-9]\d{0,4}", "yes": r"true",
        "text": r"[A-Za-z0-9_][A-Za-z0-9 ._()/:+@-]{0,199}", "url": r"https://[A-Za-z0-9.-]+(:\d{1,5})?(/[A-Za-z0-9._/-]*)?", "dns": r"(?=.{1,253}$)[a-z0-9-]+(\.[a-z0-9-]+)+", "time": r"\d{1,3}m"}
OPTIONS = {"cluster-name": "name", "endpoint": "url", "control-plane-endpoint-ip": "ip", "kubernetes-service-load-balancer-ip-range": "range", "csi-storage-container": "text",
           "kubernetes-pod-network-cidr": "cidr", "kubernetes-service-cidr": "cidr", "cluster-hostname": "dns", "ssh-username": "name", "insecure": "yes", "airgapped": "yes", "timeout": "time",
           "registry-mirror-url": "url", "registry-mirror-username": "text",
           **{f"{w}-{k}": t for w in ("control-plane", "worker") for k, t in (("prism-element-cluster", "text"), ("subnets", "text"), ("vm-image", "text"), ("replicas", "num"), ("vcpus", "num"),
                                                                              ("memory", "num"), ("disk-size", "num"), ("pc-project", "text"))}}
# what nkp says as it goes, and the step it belongs to; a line that is not known changes nothing
SAYS = [(2, r"cluster infrastructure to be ready|creating cluster resources|generating cluster resources|control-?planes? to be ready|machines? to be ready"),
        (3, r"moving|pivot|capi components.*(target|new cluster|self)|self-managed"), (4, r"kommander|platform applications|helmrelease|appdeployment"),
        (5, r"delet\w+ (the )?bootstrap|bootstrap cluster deleted")]
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\r")


class Stop(Exception):
    """Said on the page."""


def say(text: str) -> None:
    print(text, flush=True)


def step(n: int) -> None:
    say(f"STEP {n + 1} {STEPS[n]}")


def sh(*cmd: str, check: bool = True, **kw) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if check and r.returncode:
        raise Stop(f"{cmd[0]} {cmd[1] if len(cmd) > 1 else ''}: {((r.stderr or r.stdout).strip().splitlines() or ['it failed'])[-1][:300]}")
    return r.stdout


def small() -> list[str]:
    """The containers of a temporary cluster of nkp on this server, nobody else's."""
    out = sh("docker", "ps", "-a", "--filter", "label=io.x-k8s.kind.cluster", "--format", '{{.Names}} {{.Label "io.x-k8s.kind.cluster"}}', check=False)
    return [x.split()[0] for x in out.splitlines() if len(x.split()) == 2 and x.split()[1].startswith("konvoy-capi-bootstrapper")]


def clean() -> None:
    """Remove the temporary cluster and the files. What was made in Prism Central is not touched."""
    for name in small():
        sh("docker", "rm", "-f", "-v", name, check=False)
        say(f"Removed: {name}")
    if os.path.isdir(WORK) and os.path.basename(WORK) == "it-factory-nkp":
        shutil.rmtree(WORK, ignore_errors=True)
    say("Nothing of the temporary cluster is left on this server.")


def allowed(version: str) -> list[str]:
    try:
        with open(ALLOWED) as f:
            for x in f:
                p = x.split()
                if len(p) == 4 and p[0] == version:
                    return p[1:]
    except OSError:
        pass
    raise Stop(f"NKP {version} is not allowed on this server yet: paste the line that the page gives, once (scripts/nkp-allow.sh).")


def take(src: str, dst: str, want: str, mode: int) -> None:
    """Copy a file where only root writes, and compare the copy."""
    h = hashlib.sha256()
    fd = os.open(src, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as a, open(dst, "wb") as b:
        while piece := a.read(8 << 20):
            h.update(piece)
            b.write(piece)
    os.chmod(dst, mode)
    if h.hexdigest() != want:
        os.remove(dst)
        raise Stop(f"{os.path.basename(src)} is not the file that was allowed on this server: its SHA-256 is {h.hexdigest()}. Nothing was run.")


def options(job: dict) -> list[str]:
    """The options, one by one, each of its kind."""
    out = []
    for k, v in job["options"].items():
        v = str(v)
        if k not in OPTIONS or not re.fullmatch(KIND[OPTIONS[k]], v):
            raise Stop(f"The option {str(k)[:60]} is refused.")
        out.append(f"--{k}" if v == "true" and OPTIONS[k] == "yes" else f"--{k}={v}")
    return out


def room(need_gb: int = 8, disk_gb: int = 20) -> None:
    with open(os.environ.get("NKP_MEMINFO", "/proc/meminfo")) as f:
        free = next(int(x.split()[1]) for x in f if x.startswith("MemAvailable")) / 1048576
    if free < need_gb:
        raise Stop(f"{free:.1f} GB of memory are free, and {need_gb} are needed for the time of the install.")
    root = sh("docker", "info", "--format", "{{.DockerRootDir}}").strip()
    left = min((shutil.disk_usage(d).free for d in (root, "/var/lib/containerd") if d and os.path.isdir(d)), default=0) / 1e9
    if left < disk_gb:
        raise Stop(f"{left:.0f} GB are free on the disk of Docker, and {disk_gb} are needed.")
    say(f"{free:.0f} GB of memory and {left:.0f} GB of disk are free")


def network(cidr: str) -> None:
    """The network of the small cluster, called kind: the one asked for, so that it covers no network of the lab."""
    have = sh("docker", "network", "inspect", "kind", "--format", "{{range .IPAM.Config}}{{.Subnet}} {{end}}|{{len .Containers}}", check=False).strip()
    if have:
        nets, _, n = have.partition("|")
        if cidr in nets.split():
            return
        if n != "0":
            raise Stop("The network kind of this server is used by something else.")
        sh("docker", "network", "rm", "kind")
    sh("docker", "network", "create", "kind", "--driver", "bridge", "--subnet", cidr, "-o", "com.docker.network.bridge.enable_ip_masquerade=true")


def make(job: dict) -> dict:
    version, secret = str(job["version"]), job["secret"]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version) or not re.fullmatch(KIND["cidr"], job["net"]):
        raise Stop("This request is refused.")
    args = options(job)
    name = job["options"]["cluster-name"]
    step(0)
    want = allowed(version)
    if small():
        raise Stop("A temporary cluster is on this server already, from another install: Clean up first.")
    room()
    os.makedirs(WORK, mode=0o700, exist_ok=True)
    os.chmod(WORK, 0o700)
    at = lambda x: os.path.join(WORK, x)  # noqa: E731
    for x, sha, mode in (("nkp", want[0], 0o500), ("kubectl", want[1], 0o500), ("bootstrap.tar", want[2], 0o400)):
        take(os.path.join(job["files"], x), at(x), sha, mode)
    say(f"nkp {version}, kubectl and the bootstrap image are those allowed here")
    for x, text, opt in (("ca.pem", job.get("ca"), "additional-trust-bundle"), ("mirror.pem", job.get("mirror_ca"), "registry-mirror-cacert"), ("ssh.pub", job.get("ssh"), "ssh-public-key-file")):
        if text:
            with open(at(x), "w") as f:
                f.write(text)
            args.append(f"--{opt}={at(x)}")
    env = {"PATH": f"{WORK}:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "HOME": WORK, "LANG": "C.UTF-8", "NO_COLOR": "1",
           "NUTANIX_USER": secret["pc_user"], "NUTANIX_PASSWORD": secret["pc_password"]}
    said = sh(at("nkp"), "create", "cluster", "nutanix", "--help", env=env, cwd=WORK)
    if job.get("ca") and re.search(r"--additional-trust-bundle.*base64", said, re.I):
        args = [f"--additional-trust-bundle={base64.b64encode(job['ca'].encode()).decode()}" if x.startswith("--additional-trust-bundle=") else x for x in args]
    miss = [x.split("=", 1)[0] for x in args if not re.search(rf"{re.escape(x.split('=', 1)[0])}\b", said)]
    if miss:
        raise Stop(f"This version of nkp has no option {', '.join(miss)}. Nothing was made.")
    if secret.get("mirror_password"):
        args.append(f"--registry-mirror-password={secret['mirror_password']}")
    step(1)
    sh("docker", "load", "-q", "-i", at("bootstrap.tar"))
    os.remove(at("bootstrap.tar"))
    network(job["net"])
    p = subprocess.Popen([at("nkp"), "create", "cluster", "nutanix", *args, "--self-managed"], env=env, cwd=WORK, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    here, hide = 1, sorted((v for k, v in secret.items() if v and k.endswith("password")), key=len, reverse=True)  # not the user name: "admin" is in many lines
    last = ""
    for x in p.stdout:
        x = ANSI.sub("", x).rstrip()
        for h in hide:
            x = x.replace(h, "••••••")
        if not x.strip():
            continue
        last = x
        n = next((n for n, pat in SAYS if n > here and re.search(pat, x, re.I)), 0)
        if n:
            here = n
            step(n)
        say(x[:280])
    if p.wait():
        raise Stop(f"nkp stopped: {last[-300:]}")
    if here < 5:
        step(5)
    conf = at(f"{name}.conf")
    text = open(conf).read() if os.path.exists(conf) else sh(at("nkp"), "get", "kubeconfig", f"--cluster-name={name}", env=env, cwd=WORK)
    if "server:" not in text:
        raise Stop("The cluster is made, but nkp gave no kubeconfig: sudo nkp get kubeconfig on this server.")
    with open(conf, "w") as f:
        f.write(text)
    os.chmod(conf, 0o600)
    board = sh(at("nkp"), "get", "dashboard", f"--kubeconfig={conf}", env=env, cwd=WORK, check=False)
    find = lambda k: (re.search(rf"{k}[^:]*:\s*(\S+)", board, re.I) or [None, ""])[1]  # noqa: E731
    return {"name": name, "kubeconfig": text, "url": (re.search(r"https://\S+", board) or [""])[0], "user": find("user"), "password": find("pass")}


def main() -> int:
    if sys.argv[1:] == ["clean"]:
        clean()
        return 0
    say("STEPS " + "|".join(STEPS))
    try:
        with open(os.environ["RUN_FILE"]) as f:
            job = json.load(f)
        got = make(job)
        fd = os.open(os.environ["RUN_OUT"], os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(got, f)
        if os.geteuid() == 0:
            os.chown(os.environ["RUN_OUT"], APP_UID, APP_UID)
        clean()
        return 0
    except Stop as e:
        say(str(e))
        return 1
    except (KeyError, ValueError, TypeError, OSError) as e:
        say(f"The request could not be read, or a file is missing: {type(e).__name__} {str(e)[:200]}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
