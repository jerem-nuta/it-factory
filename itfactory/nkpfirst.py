"""2.7b: the first cluster of NKP, made from the server of IT Factory (samples 5 and 6 of demo-2.7b).

Jerem, 23 December 2026, 11:24: "For nkp i will need also a solution to deploy an nkp cluster"; 11:59: "We can't use the local server directly ?"

nkp makes a first cluster with a small temporary one, in Docker. IT Factory never touches Docker: it checks the form, tries it with nkp itself
(--dry-run), and hands the request to the updater, the service beside it that is root on the server, which runs scripts/nkp_first.py and nothing else.
The passwords go in a one-shot file of the memory (/run/it-factory-ha), removed at the end. The program and the bootstrap image must be those that root
allowed on the server, once for each version (scripts/nkp-allow.sh).

At its end the updater leaves the kubeconfig in the same place, for IT Factory alone. IT Factory keeps it in the vault, applies its two accounts there
(one that reads, one that writes), adds the cluster to Security and to Components, and writes the runbook.
"""

import base64
import datetime as dt
import hashlib
import ipaddress
import json
import logging
import os
import pathlib
import re
import secrets
import ssl
import tempfile

import httpx
import yaml
from sqlalchemy import select

from . import accfor, config, crypto, db, k8s, nkpbox, nkpcli, nkpmake, registry, relay, tasks, web
from .core import Ctx, Stop, record
from .net import Refused
from .tables import Account, AccountPassword, KubeChange, NkpMachine, SecSource, Subnet, new_id, now

log = logging.getLogger("itfactory")
MEM, DISK = 8 * 1024**3, 20 * 10**9
NETS = ("172.30.0.0/16", "172.29.0.0/16", "172.28.0.0/16", "10.213.0.0/16", "192.168.224.0/20")  # for the small cluster: the first that covers nothing
_sha: dict[tuple, str] = {}


def hello() -> dict:
    """What the updater of this server said of it."""
    return relay._read("updater.json") or {}


def sha(p: pathlib.Path) -> str:
    """The SHA-256 of a file of .nkp, computed once."""
    st = p.stat()
    k = (str(p), st.st_mtime_ns, st.st_size)
    if k not in _sha:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            while piece := f.read(8 << 20):
                h.update(piece)
        _sha[k] = h.hexdigest()
    return _sha[k]


def files(version: str) -> dict[str, pathlib.Path]:
    """The three files of a version, taken out of its bundle."""
    home = nkpcli.folder(version)
    return {x: home / x for x in ("nkp", "kubectl", "bootstrap.tar")}


def quiet_net(s, server: dict) -> str:
    """A network for the small cluster that covers no subnet of Network, and none that this server knows."""
    known = [ipaddress.IPv4Network((x.lo, 32 - (x.hi - x.lo + 1).bit_length() + 1)) for x in s.scalars(select(Subnet))]
    for x in server.get("nets") or []:
        try:
            known.append(ipaddress.IPv4Network(x, strict=False))
        except ValueError:
            continue
    return next((n for n in NETS if not any(ipaddress.IPv4Network(n).overlaps(k) for k in known)), "")


def this_server(p: "nkpmake.Plan", version: str) -> dict:
    """The server, checked: the updater, its memory, the disk of Docker, a network, the program allowed. {"net", "allow"}."""
    h, sv = hello(), (hello().get("server") or {})
    out = {"net": "", "allow": ""}
    if not relay.ready() or "nkp-first" not in (h.get("runs") or []):
        p.say("bad", "The updater of this server", "It is not installed, or older than 2.7b: sudo bash scripts/install-updater.sh")
        return out
    gb = lambda n: f"{(n or 0) / 1024**3:.0f} GB"  # noqa: E731
    p.say("ok" if (sv.get("mem") or 0) >= MEM else "bad", "Memory of this server", f"8 GB needed for about one hour, {gb(sv.get('mem'))} free")
    p.say("ok" if (sv.get("disk") or 0) >= DISK else "bad", "Disk of Docker", f"20 GB needed, {(sv.get('disk') or 0) / 1e9:.0f} GB free")
    out["net"] = quiet_net(p.s, sv)
    p.say(
        "ok" if out["net"] else "bad",
        "Its network",
        f"The small cluster uses {out['net']}, which crosses no subnet of Network"
        if out["net"]
        else "Every network IT Factory could use for the small cluster crosses one of yours",
    )
    fs = files(version)
    if not all(f.is_file() for f in fs.values()):
        p.say("bad", f"The files of NKP {version}", "The bundle without internet gives them: load it in the Software library, Container images")
        return out
    want = [sha(fs[x]) for x in ("nkp", "kubectl", "bootstrap.tar")]
    if [version, *want] in (sv.get("nkp") or []):
        p.say("ok", f"Program nkp {version}", "Allowed on this server")
    else:
        out["allow"] = f"cd {h.get('app') or '/opt/it-factory'} && sudo bash scripts/nkp-allow.sh {version} {' '.join(want)}"
        p.say("bad", f"Program nkp {version}", "Not allowed on this server yet: paste the line below on it, once, then Check again")
    return out


def that_machine(p: "nkpmake.Plan", box) -> dict:
    """2.7d: the machine for nkp, looked at now: its memory, its disk, its container tool, a network for the small cluster."""
    try:
        d = nkpbox.parse(nkpbox.call(box, "look", timeout=90))
    except Refused as e:
        p.say("bad", f"{box.name} does not answer", str(e)[:200])
        return {"net": "", "allow": ""}
    gb = lambda n: f"{(n or 0) / 1024**3:.0f} GB"  # noqa: E731
    p.say("ok" if d.get("mem2", 0) >= MEM else "bad", f"Memory of {box.name}", f"8 GB needed for about one hour, {gb(d.get('mem2'))} free")
    p.say("ok" if d.get("disk", 0) >= DISK else "bad", f"Disk of {box.name}", f"20 GB needed, {d.get('disk', 0) / 1e9:.0f} GB free")
    p.say("ok" if d.get("tool") else "bad", "Its container tool", f"{d['tool'].capitalize()} {d.get('toolv', '')}" if d.get("tool") else "No Docker and no Podman there: set the machine up again")
    if d.get("busy") or nkpbox.busy(box):
        p.say("look", f"{box.name} is busy now", f"{box.job_title or 'Another job'}: this one waits for its end, or choose another machine")
    if d.get("small"):
        p.say("bad", "A small cluster is left there", "From an install that stopped: Administration, Kubernetes, Clean it")
    net = quiet_net(p.s, {})
    none = "Every network IT Factory could use for the small cluster crosses one of yours"
    p.say("ok" if net else "bad", "Its network", f"The small cluster uses {net}, which crosses no subnet of Network" if net else none)
    return {"net": net, "allow": ""}


def plan_first(p: "nkpmake.Plan") -> None:
    """The first cluster: only an admin."""
    f, s = p.f, p.s
    if not p.c.is_admin:
        raise Stop(403, "Only an admin makes the first cluster: it is made from the server of IT Factory.")
    version = str(f.get("version") or "")
    if version not in nkpcli.programs(s) or not nkpcli.ready(version):
        raise Stop(400, "Choose the version of NKP: 2.19 or later, from the Software library.")
    form = nkpmake.cluster_form(p)
    creds = nkpmake.account(p.c, str(f.get("acc") or ""))
    host = str(f.get("host") or "").strip().lower()
    opts = [*form["opts"], *([("cluster-hostname", host)] if host else []), ("timeout", "90m", False)]
    if host and (len(host) > 253 or "." not in host or not all(x.replace("-", "").isalnum() for x in host.split("."))):
        raise Stop(400, "The name of the dashboard is written in full, such as nkp.lab.example.")
    m = nkpmake.mirror(p, version)
    if m.get("bundle"):
        raise Stop(400, "The registry inside NKP is not ready in IT Factory yet: load the images in the registry of IT Factory.")
    box = nkpmake.machine(p, form["pc"].id, version)
    got = that_machine(p, box) if box else this_server(p, version)
    ca = "" if f.get("insecure") else web.published_cas(s)
    try:
        prog = None if box else nkpcli.program(s, version)
        docs, cmd = nkpmake.objects(prog, [o for o in opts if o[0] != "timeout"], creds, m, ca, form["ssh"], "", box, version)
        p.say("ok", "nkp says yes", f"Tried without writing anything (dry run): {len(docs)} objects")
        p.more |= {"cmd": cmd + " \\\n  --self-managed", "objects": nkpmake.masked(docs)}
    except Refused as e:
        p.say("bad", "nkp", str(e))
    p.more |= {"allow": got["allow"]}
    p.title = f"First cluster of NKP: {p.cluster}"
    me = box.name if box else tasks.me()
    p.step(f"{me} is checked", "Its memory, its disk, the program: again, " + ("there" if box else "by the updater"))
    p.step(f"A small cluster starts on {me}", "A machine for nkp, apart from IT Factory" if box else "The updater runs it, with one fixed script. The pages of IT Factory never touch Docker")
    p.step(f"The {form['n']} nodes are made on {f.get('pe')}", "By the small cluster")
    p.step(f"{p.cluster} manages itself", "The small cluster gives it the management")
    p.step("The platform applications", "The dashboard, monitoring, certificates")
    p.step("The small cluster is removed", "With its files and the passwords")
    p.step("IT Factory", "Components, Network, Security, the vault, a runbook")
    p.hold = form["every"]
    p.goal = {"new": p.cluster, "n": form["n"], "api": f.get("api")}
    p.job = {
        "box": box.id if box else "",
        "version": version,
        "files": os.path.join((hello().get("server") or {}).get("library") or "", ".nkp", version),
        "net": got["net"],
        "options": {k: "true" if v is True else str(v) for k, v, *_ in [*opts, *m["opts"]] if v not in ("", None, False)},
        "secret": {"pc_user": creds[0], "pc_password": creds[1], "mirror_password": m["password"]},
        "ca": ca,
        "mirror_ca": m["ca"],
        "ssh": form["ssh"],
    }


def one_shot(job: str, data: dict | str) -> None:
    """A request with passwords for the updater: a file of the memory, that the updater removes."""
    if not os.path.isdir(config.SECRETS_DIR) or not os.access(config.SECRETS_DIR, os.W_OK):
        raise Refused("The folder of the one-shot secrets is not there: sudo bash scripts/install-updater.sh")
    fd = os.open(os.path.join(config.SECRETS_DIR, job + ".json"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(data if isinstance(data, str) else json.dumps(data))


def ask(s, op: str, title: str, by: str, by_name: str, data: dict | str | None = None) -> str:
    """Ask the updater of this server to run one script of its list. Gives the job."""
    job = secrets.token_hex(8)
    if data is not None:
        one_shot(job, data)
    relay.ask(s, tasks.me(), "run", job, {"id": job, "action": "run", "op": op, "by": by}, title, by, by_name)
    return job


def send(s, x: KubeChange, p: "nkpmake.Plan") -> None:
    """The last button was pressed, and everything was checked again: hand it to the machine for nkp, or to the updater."""
    if p.job.get("box"):
        box = s.get(NkpMachine, p.job["box"])
        job = nkpbox.start(s, box, "first", {k: v for k, v in p.job.items() if k not in ("box", "files")}, x.title)
        x.info = x.info | {"job": job, "box": box.id, "server": box.name, "cmd": p.more.get("cmd", ""), "version": p.job["version"]}
        record(s, x.who, "", "Kubernetes change written", f"{nkpmake.label(x)}: {x.title}", f"on the machine for nkp {box.name}")
        return
    job = ask(s, "nkp-first", x.title, x.who, x.who_name, p.job)
    x.info = x.info | {"job": job, "server": tasks.me(), "cmd": p.more.get("cmd", ""), "version": p.job["version"]}
    record(s, x.who, "", "Kubernetes change written", f"{nkpmake.label(x)}: {x.title}", f"by the updater of {tasks.me()}")


def tick() -> None:
    """Each minute, on the server that makes it: how far the updater is, and what it left."""
    with db.session() as s:
        ids = [x.id for x in s.scalars(select(KubeChange).where(KubeChange.kind == "first", KubeChange.st == "running")) if (x.info or {}).get("server") == tasks.me() or (x.info or {}).get("box")]
    for i in ids:
        with db.session() as s:
            x = s.get(KubeChange, i, with_for_update={"skip_locked": True})
            if x is None or x.st != "running":
                continue
            try:
                follow(s, x)
            except Exception:  # noqa: BLE001  the next minute tries again
                log.exception("The first cluster of NKP")
                s.rollback()
                continue
            s.commit()


def follow(s, x: KubeChange) -> None:
    """Copy what the updater says; at its end, take the kubeconfig and finish."""
    if x.info.get("box"):
        return follow_box(s, x)
    st = relay.status(s, x.info["job"]) or {}
    x.info = x.info | {"lines": (st.get("lines") or [])[-40:]}
    mark = {"done": "ok", "run": "run", "failed": "bad"}
    for i, y in enumerate((st.get("steps") or [])[:6]):
        want = mark.get(y.get("state", ""), "")
        if want and x.steps[i]["st"] != want:
            nkpmake._step(x, i, want)
    if st.get("state") == "failed":
        i = next((i for i, y in enumerate(x.steps) if y["st"] in ("bad", "run")), 0)
        nkpmake._step(x, i, "run")
        nkpmake.fail(s, x, st.get("error") or "The updater stopped.")
        if i:
            x.info = x.info | {"left": True}  # the small cluster stays, to look at; Clean up removes it
    elif st.get("state") == "done":
        out = os.path.join(config.SECRETS_DIR, x.info["job"] + ".out")
        try:
            with open(out) as f:
                got = json.load(f)
        except (OSError, ValueError):
            nkpmake._step(x, 6, "run")
            nkpmake.fail(s, x, "The cluster is made, but its kubeconfig is not there any more: on the server, nkp get kubeconfig gives it again.")
            return
        nkpmake._step(x, 6, "run")
        made = settle(s, x, got)
        for i in range(7):
            nkpmake._step(x, i, "ok", x.steps[i].get("say") or ("; ".join(made["said"]) if i == 6 else ""))
        x.info = x.info | {"made": made}
        x.st, x.done = "done", now()
        record(s, x.who, "", "Kubernetes change done", f"{nkpmake.label(x)}: {x.title}", "")
        s.commit()
        os.remove(out)


def follow_box(s, x: KubeChange) -> None:
    """2.7d: the same, when a machine for nkp makes it. A machine that does not answer changes nothing: the job goes on there."""
    m, job = s.get(NkpMachine, x.info["box"]), x.info["job"]
    if m is None:
        return nkpmake.fail(s, x, "Its machine for nkp was taken away from the list.")
    try:
        st = nkpbox.status(m, job)
    except Refused as e:
        x.info = x.info | {"quiet": str(e)[:200]}
        return None
    here = max([int(y.split()[1]) for y in st["lines"] if re.fullmatch(r"STEP \d+", y)] or [0])
    x.info = {k: v for k, v in x.info.items() if k != "quiet"} | {"lines": [y for y in st["lines"] if not y.startswith(("STEP ", "STEPS ", "KIND "))][-40:]}
    for i in range(min(here, 6)):
        want = "run" if i == here - 1 and st["st"] == "running" else "ok" if i < here - 1 or st["st"] == "done" else ""
        if want and x.steps[i]["st"] != want:
            nkpmake._step(x, i, want)
    if st["st"] == "running":
        return nkpbox.beat(s, m.id, job)
    if st["st"] != "done":
        i = max(here - 1, 0)
        nkpmake._step(x, i, "run")
        nkpmake.fail(s, x, st["why"] or f"{m.name} does not know this job any more.")
        if i:
            x.info = x.info | {"left": True}
        return nkpbox.free(s, m.id, job, st["why"], False)
    try:
        got = nkpbox.result(m, job)
    except (Refused, ValueError):
        nkpmake._step(x, 6, "run")
        nkpmake.fail(s, x, f"The cluster is made, but its kubeconfig is not on {m.name} any more: there, nkp get kubeconfig gives it again.")
        return nkpbox.free(s, m.id, job, "No kubeconfig", False)
    nkpmake._step(x, 6, "run")
    made = settle(s, x, got)
    for i in range(7):
        nkpmake._step(x, i, "ok", x.steps[i].get("say") or ("; ".join(made["said"]) if i == 6 else ""))
    x.info = x.info | {"made": made}
    x.st, x.done = "done", now()
    record(s, x.who, "", "Kubernetes change done", f"{nkpmake.label(x)}: {x.title}", "")
    nkpbox.free(s, m.id, job, "Made")
    return None


# ---------- what IT Factory does with the new cluster


def kube(text: str) -> dict:
    """The parts of the kubeconfig of an administrator: {"url", "ca", "cert", "key", "token"}."""
    d = yaml.safe_load(text)
    cl, us = d["clusters"][0]["cluster"], d["users"][0]["user"]
    un = lambda v: base64.b64decode(v).decode() if v else ""  # noqa: E731
    return {
        "url": str(cl["server"]).rstrip("/"),
        "ca": un(cl.get("certificate-authority-data")),
        "cert": un(us.get("client-certificate-data")),
        "key": un(us.get("client-key-data")),
        "token": us.get("token") or "",
    }


def call(k: dict, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    """One call to the new cluster, as its administrator. The tests replace it."""
    ctx: ssl.SSLContext = web.tls(k["ca"])
    if k["cert"]:
        with tempfile.TemporaryDirectory(prefix="kube-") as d:  # /tmp is in memory
            for n in ("cert", "key"):
                with open(f"{d}/{n}", "w", opener=lambda a, b: os.open(a, b, 0o600)) as f:
                    f.write(k[n])
            ctx.load_cert_chain(f"{d}/cert", f"{d}/key")
    with httpx.Client(verify=ctx, timeout=30, trust_env=False) as c:
        r = c.request(method, k["url"] + path, json=body, headers={"Authorization": f"Bearer {k['token']}"} if k["token"] else {})
        return r.status_code, r.json() if r.content else {}


WHERE = {
    "ClusterRole": "/apis/rbac.authorization.k8s.io/v1/clusterroles",
    "ClusterRoleBinding": "/apis/rbac.authorization.k8s.io/v1/clusterrolebindings",
    "Namespace": "/api/v1/namespaces",
    "ServiceAccount": "/api/v1/namespaces/{ns}/serviceaccounts",
    "Secret": "/api/v1/namespaces/{ns}/secrets",
}


def apply(k: dict, text: str) -> str:
    """The file of an account of IT Factory, applied as kubectl would. Gives its token."""
    docs = sorted(yaml.safe_load_all(text), key=lambda x: x["kind"] != "Namespace")
    for x in docs:
        st, d = call(k, "POST", WHERE[x["kind"]].format(ns=x["metadata"].get("namespace", "")), x)
        if st not in (200, 201, 409):
            raise Refused(f"{x['kind']} {x['metadata']['name']}: {str(d.get('message') or st)[:200]}")
    m = next(x for x in docs if x["kind"] == "Secret")["metadata"]
    import time

    for _ in range(10):
        st, d = call(k, "GET", f"/api/v1/namespaces/{m['namespace']}/secrets/{m['name']}")
        if st == 200 and (d.get("data") or {}).get("token"):
            return base64.b64decode(d["data"]["token"]).decode()
        time.sleep(PAUSE)
    raise Refused("The cluster made no token for the account of IT Factory.")


PAUSE = 1.5


def vault(s, name: str, use: str, descr: str, value: str) -> str:
    """An account of the vault, for admins only."""
    use = accfor.free(s, name, use, "NKP")
    a = Account(id=new_id(), name=name, use=use, descr=descr[:300], restricted=True, pw_mode="one", cats=["Kubernetes"])
    s.add(a)
    s.flush()
    s.add(AccountPassword(account_id=a.id, env="", secret=crypto.box().seal(value, f"account password:{a.id}:")))
    return a.id


def settle(s, x: KubeChange, got: dict) -> dict:
    """The vault first, so that nothing is lost; then the two accounts, Security, Components. What fails is said, and left to do by hand."""
    k, said, todo = kube(got["kubeconfig"]), [], []
    name = x.cluster
    vault(s, "kubernetes-admin", f"Kubernetes {name}", f"The kubeconfig of the administrator of {name}: only when nothing else works", got["kubeconfig"])
    if got.get("password"):
        vault(s, got.get("user") or "admin", f"NKP dashboard {name}", got.get("url") or "", got["password"])
    said.append("the kubeconfig and the dashboard in the vault")
    s.commit()  # kept, whatever comes next
    e = nkpmake.component(s, x, httpx.URL(k["url"]).host)
    said.append("in Components")
    try:
        read, write = apply(k, k8s.YAML), apply(k, nkpmake.YAML)
        meta = {
            "url": k["url"],
            "ca": k["ca"],
            "account": vault(s, f"k8s-{name}-read", "", f"Read-only ServiceAccount of the Kubernetes cluster {name}, for Security", read),
            "user": "system:serviceaccount:itfactory-read:itfactory-reader",
            "writer": vault(s, f"k8s-{name}-write", "", f"ServiceAccount of {name} that changes the clusters of NKP", write),
            "writerUser": "system:serviceaccount:itfactory-write:itfactory-writer",
            "writerAt": now().isoformat(timespec="minutes"),
        }
        src = SecSource(id=new_id(), kind="k8s", ref="", name=name, meta=meta)
        s.add(src)
        s.flush()
        x.source = src.id
        said.append("read by Security, with an account that cannot read a Secret")
        s.commit()
        try:
            k8s.read(s, src)
        except k8s.Refused as err:
            todo.append(f"Security could not read it yet: {err}")
    except (Refused, httpx.HTTPError) as err:
        todo.append(
            f"The accounts of IT Factory are not on {name} ({err if isinstance(err, Refused) else web.why(err)}): add it in Security, Sources, then in Administration, Kubernetes"
        )
    host = x.form.get("host") or ""
    if host:
        todo.append(f"In the DNS: {host} to {x.form.get('lbFrom')}")
    todo.append("Connect NKP to your directory, so that nobody uses the administrator every day")
    return {"id": e.id, "url": got.get("url", ""), "said": said, "todo": todo}


def runbook(x: KubeChange) -> str:
    """The runbook of a first cluster: what was asked, the command, what happened, how to do it by hand."""
    f, i = x.form, x.info
    rows = [
        ("Version", f"NKP {f.get('version', '')}"),
        ("Prism cluster", f.get("pe")),
        ("Subnet", f.get("subnet")),
        ("Address of the API", f.get("api")),
        ("Load balancer", f"{f.get('lbFrom')} to {f.get('lbTo')}"),
        ("Image of the nodes", f.get("image")),
        ("Control plane", f"{f.get('cp')} nodes, {f.get('cpCpu')} vCPU, {f.get('cpMem')} GB"),
        ("Workers", f"{f.get('workers')} nodes, {f.get('wCpu')} vCPU, {f.get('wMem')} GB"),
    ]
    out = [
        f"# {x.cluster}: the first cluster of NKP",
        "",
        f"{nkpmake.label(x)}, asked by {x.who_name}, {x.at:%d %B %Y %H:%M} UTC, made from {i.get('server', '')}.",
        "",
        "| | |",
        "|---|---|",
    ]
    out += [f"| {a} | {b or ''} |" for a, b in rows]
    out += [
        "",
        "## The command",
        "",
        "The passwords are not in it. `NUTANIX_USER` and `NUTANIX_PASSWORD` are read from the environment.",
        "",
        "```bash",
        "read -rp 'User of Prism Central: ' NUTANIX_USER; export NUTANIX_USER",
        "read -rsp 'Password: ' NUTANIX_PASSWORD; export NUTANIX_PASSWORD; echo",
        "docker load -i bootstrap.tar",
        i.get("cmd", ""),
        "```",
        "",
        "## What happened",
        "",
    ]
    for n, y in enumerate(x.steps, 1):
        a, b = y.get("from"), y.get("to")
        took = f", {round((dt.datetime.fromisoformat(b) - dt.datetime.fromisoformat(a)).total_seconds() / 60)} min" if a and b else ""
        out.append(f"{n}. {y['t']}: {'done' if y['st'] == 'ok' else y['st'] or 'not begun'}{took}. {y.get('say', '')}".rstrip())
    out += [
        "",
        "## Checks",
        "",
        "```bash",
        "kubectl get nodes -o wide",
        "kubectl get clusters,machines -A",
        "kubectl -n kommander wait --for condition=Ready helmreleases --all --timeout 20m",
        "```",
    ]
    if (i.get("made") or {}).get("todo"):
        out += ["", "## To do by hand", "", *[f"- {t}" for t in i["made"]["todo"]]]
    return "\n".join(out) + "\n"


def clean(c: Ctx, x: KubeChange) -> None:
    """Remove the small cluster that a failed install left on the server. Nothing is removed in Prism Central."""
    if x.kind != "first" or not (x.info or {}).get("left"):
        raise Stop(409, "Nothing is left to clean up.")
    if x.info.get("box"):
        m = c.s.get(NkpMachine, x.info["box"])
        if m is not None:
            try:
                nkpbox.call(m, "clean", timeout=300)
            except Refused as e:
                raise Stop(502, str(e)) from None
    else:
        ask(c.s, "nkp-clean", f"Clean up after {x.cluster}", c.me, c.name)
    x.info = x.info | {"left": False}
    nkpmake.free(c.s, x)
    c.audit("Kubernetes install cleaned up", f"{nkpmake.label(x)}: {x.title}")


def hub_server(c: Ctx) -> None:
    """This server signs in to Docker Hub, or signs out, as Administration, Software library says."""
    st = registry.setting(c.s)
    if not relay.ready() or "hub-login" not in (hello().get("runs") or []):
        raise Refused("The updater of this server is not installed, or older than 2.7b: sudo bash scripts/install-updater.sh")
    if st["hub"]["server"] and st["hub"]["user"]:
        user, token = registry.hub_account(c.s)
        ask(c.s, "hub-login", "This server signs in to Docker Hub", c.me, c.name, f"{user}\n{token}\n")
    else:
        ask(c.s, "hub-logout", "This server signs out of Docker Hub", c.me, c.name)
