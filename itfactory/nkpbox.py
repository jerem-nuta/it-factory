"""2.7d: the machines for nkp. The program nkp runs on Linux VMs of its own, never on the server of IT Factory, which holds the vault.

Jerem, 24 December 2026, 08:41: "the setup of remote node for nkp cli instead of on the server"; 09:00: "Is it possible to have multiple nkp cli box
to distribute the deployment ?"

1. key(): the SSH key the machine shows is read first; nothing is sent before an admin compared it.
2. look(): signs in with what was typed and reads what the machine has (nkpkit/box.py look, given on the input of python3). Nothing is written.
3. setup(): with the same password, typed once and never kept: a user of its own, a key made here and kept sealed, a sudo rule for box.py alone, a
   container tool when there is none, then the programs of one version of NKP from the library, compared on both sides, and a trial.
4. From there IT Factory speaks to the machine with that key only: call(). A trial (exec) is answered at once; a job (start) goes on there when the
   line is cut, and status() and out() read it. One job at a time on a machine: take() gives it to one job, free() gives it back.

Until a machine is ready, nkp runs where 2.7b ran it. As soon as one is ready for a Prism Central, the trials, the first cluster and the loads of
that Prism Central go there.
"""

import datetime as dt
import io
import json
import logging
import pathlib
import re
import secrets
import shlex
import tarfile
import threading
import time

from sqlalchemy import select

from . import buildvm, config, db, nkpcli, registry, tasks, web
from .core import Ctx, Stop, record
from .net import Refused
from .tables import Element, NkpMachine, new_id, now

log = logging.getLogger("itfactory")
USER = "itfactory-nkp"
HOME = "/var/lib/it-factory-nkp"
BOX = pathlib.Path(__file__).parent / "nkpkit" / "box.py"
NAME = re.compile(r"^[a-z0-9]([a-z0-9-]{0,38}[a-z0-9])?$")
NAMES = ("nkp", "kubectl", "bootstrap.tar")
GIB = 1024**3
MEM, DISK, DISK_LOW = 8 * GIB, 100 * 10**9, 30 * 10**9
LEASE = dt.timedelta(minutes=15)  # a job that says nothing for this long has lost its machine
INLINE = False  # tests
VM = buildvm.Vm  # tests: a pretended machine
KEY = buildvm.host_key
STEPS = ("Its user, its key and its sudo rule", "A container tool", "The programs of NKP", "A trial")


# ---------- what a machine says


def parse(text: str) -> dict:
    """The lines of box.py look, as a dict."""
    d: dict = {"reach": {}, "progs": {}}
    for line in text.splitlines():
        k, *v = line.split("|")
        if k == "reach" and len(v) == 2:
            d["reach"][v[0]] = v[1]
        elif k == "prog" and len(v) == 4:
            d["progs"][v[0]] = v[1:]
        elif k == "os" and len(v) == 3:
            d["os"], d["osv"], d["system"] = v
        elif k in ("mem", "disk") and len(v) == 2 and all(x.isdigit() for x in v):
            d[k], d[k + "2"] = int(v[0]), int(v[1])
        elif k == "tool" and len(v) == 2:
            d["tool"], d["toolv"] = v
        elif k in ("cpu", "clock", "small") and v and v[0].isdigit():
            d[k] = int(v[0])
        elif k in ("name", "python", "kit", "busy") and v:
            d[k] = v[0]
    return d


def targets(s, pcs: list[str]) -> dict[str, str]:
    """{host:port: what it is}: what the machine must reach."""
    out = {}
    for e in s.scalars(select(Element).where(Element.id.in_(pcs or [""]))):
        u = ((e.meta or {}).get("prism") or {}).get("url", "")
        if u:
            import httpx

            x = httpx.URL(u)
            out[f"{x.host}:{x.port or 9440}"] = e.name
    out[f"{config.HOST}:{config.HTTPS_PORT}"] = "IT Factory"
    if registry.on():
        out[registry.address()] = "The registry of IT Factory"
    return out


def lines(d: dict, want: dict[str, str]) -> list[dict]:
    """What an admin reads about a machine (samples 1 and 2): [{"lv": ok, look or bad, "t", "more"}]."""
    out = []

    def say(lv: str, t: str, more: str = "") -> None:
        out.append({"lv": lv, "t": t, "more": more})

    gb = lambda n: f"{n / GIB:.0f} GB"  # noqa: E731
    mem, free = d.get("mem", 0), d.get("disk", 0)
    say("ok" if d.get("mem2", 0) >= MEM and mem >= MEM + 2 * GIB else "bad", f"{d.get('cpu', 0)} vCPU and {gb(mem)} of memory", f"{gb(d.get('mem2', 0))} free now. The small cluster of nkp needs 8 GB")
    say("ok" if free >= DISK else "look" if free >= DISK_LOW else "bad", f"{free / 1e9:.0f} GB free on its disk", "100 GB are good for one NKP version and its images; 30 at the very least")
    v = tuple(int(x) for x in re.findall(r"\d+", d.get("python", "0"))[:2])
    if v < (3, 8):
        say("bad", f"Python {d.get('python', '?')}", "IT Factory needs Python 3.8 or later there")
    if d.get("tool"):
        say("ok", f"{d['tool'].capitalize()} {d.get('toolv', '')}".strip(), "nkp starts its small cluster with it")
    else:
        say("look", "No Docker and no Podman", "Podman is installed from the repositories of the machine when you set it up")
    for x, what in want.items():
        got = d["reach"].get(x, "")
        say("ok" if got == "ok" else "bad", f"It reaches {what}" if got == "ok" else f"It does not reach {what}", f"{x}" + ("" if got == "ok" else f": {got or 'not tried'}"))
    off = abs(d.get("clock", 0) - time.time()) if d.get("clock") else 0
    say("ok" if off < 30 else "look", "Its clock is right" if off < 30 else "Its clock is not right", f"{off:.0f} s from this server" + ("" if off < 30 else ": certificates may be refused"))
    if d.get("small"):
        say("look", "A small cluster is left there", "From an install that stopped: Clean it")
    return out


# ---------- before it is ours: the key it shows, and a look with what was typed


def _signin(f: dict) -> tuple[str, int, str, str, str, str]:
    host, user = str(f.get("host") or "").strip().lower(), str(f.get("user") or "").strip()
    try:
        port = int(f.get("port") or 22)
    except (TypeError, ValueError):
        raise Stop(400, "The port is a number.") from None
    buildvm.target(host, port)
    if not buildvm.USER.match(user):
        raise Stop(400, "Type the user that signs in on the machine.")
    fp, password, key = str(f.get("fp") or ""), str(f.get("password") or ""), str(f.get("key") or "")
    if not fp.startswith("SHA256:"):
        raise Stop(400, "Compare the SSH key of the machine first.")
    if not password and not key.strip():
        raise Stop(400, "Type the password of this user, or paste its private key.")
    return host, port, user, fp, password, key


def look(c: Ctx, f: dict) -> dict:
    """Sign in with what was typed, and read. Nothing is written on the machine, and nothing typed is kept."""
    host, port, user, fp, password, key = _signin(f)
    pcs = [str(x) for x in f.get("pcs") or []][:20]
    want = targets(c.s, pcs)
    try:
        with VM(host, port, user, fp, password, key) as vm:
            how = vm.become_root()
            code, out, err = vm.root("python3 - look " + " ".join(shlex.quote(x) for x in want), BOX.read_bytes(), timeout=90)
    except Refused as e:
        raise Stop(502, str(e)) from None
    if code:
        old = "SyntaxError" in err or "not found" in err
        raise Stop(502, "The machine needs Python 3.8 or later." if old else f"The machine could not be read: {(err.strip() or out.strip())[-200:]}")
    d = parse(out)
    got = lines(d, want)
    return {"system": d.get("system", ""), "name": d.get("name", ""), "sudo": how, "lines": got, "ok": not any(x["lv"] == "bad" for x in got), "kit": bool(d.get("kit")),
            "versions": [v for v in nkpcli.programs(c.s) if nkpcli.ready(v)]}


# ---------- set it up


def _key() -> tuple[str, str]:
    private, public = buildvm._key()
    return private, public.split(" it-factory")[0].strip()


def _files(s, version: str) -> dict[str, pathlib.Path]:
    """The three files of a version, in the library of this server."""
    nkpcli.program(s, version)
    fs = {n: nkpcli.folder(version) / n for n in NAMES}
    miss = [n for n, p in fs.items() if not p.is_file()]
    if miss:
        raise Refused(f"The library has no {', '.join(miss)} for NKP {version}: the bundle without internet gives them.")
    return fs


def setup(c: Ctx, f: dict) -> str:
    """The last button of sample 1. Gives the id of the machine; a task shows the steps."""
    host, port, user, fp, password, key = _signin(f)
    name, version = str(f.get("name") or "").strip().lower(), str(f.get("version") or "")
    pcs = [str(x) for x in f.get("pcs") or []][:20]
    if not NAME.match(name):
        raise Stop(400, "The name of the machine: small letters, digits and dashes.")
    s = c.s
    if s.scalars(select(NkpMachine).where((NkpMachine.name == name) | (NkpMachine.host == host))).first() is not None:
        raise Stop(409, "This machine is in the list already.")
    if version and (version not in nkpcli.programs(s) or not nkpcli.ready(version)):
        raise Stop(400, "Choose a version of NKP of the Software library, 2.19 or later.")
    more = [x.strip() for x in str(f.get("from") or "").split(",") if x.strip()]
    if any(not re.fullmatch(r"(\d{1,3}\.){3}\d{1,3}", x) for x in more) or len(more) > 6:
        raise Stop(400, "The other servers of IT Factory are IPv4 addresses, with commas between them.")
    private, public = _key()
    meta = {"steps": [{"t": t, "st": "", "say": ""} for t in STEPS], "version": version}
    m = NkpMachine(id=new_id(), name=name, host=host, port=port, user=USER, fp=fp, key=private, pcs=pcs, st="new", meta=meta, by=c.me)
    s.add(m)
    s.flush()
    c.audit("NKP machine added", name, f"{host}, set up as {user}; its password was typed once and is not kept")
    tid = tasks.begin(s, "nkpbox", m.id, f"Set up {name} for nkp", by=c.me, by_name=c.name, steps=len(STEPS))
    s.commit()
    args = (tid, m.id, (host, port, user, fp, password, key), public, more, version)
    if INLINE:
        _setup(*args)
    else:
        threading.Thread(target=_setup, args=args, daemon=True).start()
    return m.id


def _mark(mid: str, i: int, st: str, say: str = "") -> None:
    with db.session() as s:
        m = s.get(NkpMachine, mid, with_for_update=True)
        steps = [dict(x) for x in m.meta["steps"]]
        steps[i] |= {"st": st, "say": say or steps[i]["say"]}
        m.meta = m.meta | {"steps": steps}
        s.commit()


def _setup(tid: str, mid: str, signin: tuple, public: str, more: list[str], version: str) -> None:
    w, i = tasks.Work(tid), 0
    host, port, user, fp, password, key = signin
    try:
        with db.session() as s:
            ca = web.published_cas(s)
            try:
                ca = registry.ca_pem(s).strip() + "\n" + ca  # what signed the certificate of IT Factory comes first
            except Refused:
                pass
        pile = io.BytesIO()
        with tarfile.open(fileobj=pile, mode="w") as t:
            for n, text, mode in (("box.py", BOX.read_text(), 0o700), ("key.pub", public + "\n", 0o600), ("ca.pem", ca, 0o600)):
                info = tarfile.TarInfo(n)
                info.size, info.mode = len(text.encode()), mode
                t.addfile(info, io.BytesIO(text.encode()))
        w.step(STEPS[0], 0)
        _mark(mid, 0, "run")
        with VM(host, port, user, fp, password, key) as vm:
            vm.become_root()
            _, out, _ = vm.run("echo $SSH_CONNECTION", timeout=20)
            src = ",".join(dict.fromkeys([(out.split() or [""])[0], *more]))
            put = f"umask 077; mkdir -p {HOME} && tar -x --no-same-owner -C {HOME} -f - && python3 {HOME}/box.py install {USER} {shlex.quote(src)}"
            code, out, err = vm.root(f"bash -c {shlex.quote(put)}", pile.getvalue(), timeout=1200)
        if code or "ready" not in out:
            i = 1 if "user|ready" in out else 0
            raise Refused((err.strip() or out.strip() or "The machine said nothing.")[-300:])
        _mark(mid, 0, "ok", f"{USER}, from {src} only")
        _mark(mid, 1, "ok", "Podman was installed" if "tool|installed" in out else "It was there")
        i = 2
        with db.session() as s:
            m = s.get(NkpMachine, mid)
            s.expunge(m)
        if version:
            w.step(STEPS[2], 2)
            _mark(mid, 2, "run")
            with db.session() as s:
                send(s, m, version, lambda n, of: w.count(n, of))
            _mark(mid, 2, "ok", f"nkp and kubectl {version}, their SHA-256 compared on both sides")
            i = 3
            w.step(STEPS[3], 3)
            _mark(mid, 3, "run")
            have = options(m, version, ("create", "cluster", "nutanix"))
            _mark(mid, 3, "ok", f"nkp {version} runs there: {len(have)} options for a new cluster")
        else:
            _mark(mid, 2, "ok", "None chosen: a version is copied when it is first used")
            _mark(mid, 3, "ok", "IT Factory signs in with its key")
        refresh(mid)
        with db.session() as s:
            m = s.get(NkpMachine, mid, with_for_update=True)
            m.st = "ready"
            record(s, m.by, "", "NKP machine ready", m.name, f"{m.host}: IT Factory signs in as {USER} with its own key")
            s.commit()
        w.end("done", f"{m.name} is ready.")
    except Exception as e:  # noqa: BLE001  the page always gets an end
        why = str(e) if isinstance(e, (Refused, Stop)) else f"It stopped: {type(e).__name__}."
        if isinstance(e, Stop):
            why = e.message
        if not isinstance(e, (Refused, Stop)):
            log.exception("The machine for nkp")
        _mark(mid, i, "bad", why[:300])
        with db.session() as s:
            m = s.get(NkpMachine, mid, with_for_update=True)
            m.st, m.meta = "failed", m.meta | {"why": why[:400]}
            record(s, m.by, "", "NKP machine not set up", m.name, why[:300])
            s.commit()
        w.end("failed", why[:300])


# ---------- with its key


def call(m: NkpMachine, words: str, data=b"", timeout: float = 60) -> str:
    """box.py on the machine, as root through its one sudo rule. What it refuses is said as it says it."""
    with VM(m.host, m.port, m.user, m.fp, key=m.key) as vm:
        code, out, err = vm.run(f"sudo -n {HOME}/box.py {words}", data, timeout)
    if code:
        raise Refused((err.strip() or out.strip() or f"{m.name} refused: {words.split()[0]}")[-400:])
    return out


def refresh(mid: str) -> dict:
    """Look at a machine again, with its key, and keep what it says."""
    with db.session() as s:
        m = s.get(NkpMachine, mid)
        if m is None:
            raise Stop(404, "This machine is not in the list.")
        want = targets(s, m.pcs)
        s.expunge(m)
    try:
        d, why = parse(call(m, "look " + " ".join(shlex.quote(x) for x in want), timeout=90)), ""
    except Refused as e:
        d, why = {}, str(e)
    with db.session() as s:
        m = s.get(NkpMachine, mid, with_for_update=True)
        if d:
            new = {"look": {k: v for k, v in d.items() if k != "progs"}, "lines": lines(d, want), "progs": d["progs"], "seen": now().isoformat(timespec="seconds")}
            m.meta = {k: v for k, v in m.meta.items() if k != "why"} | new
            if m.st == "lost":
                m.st = "ready"
            if m.job and not d.get("busy") and (m.lease is None or m.lease < now()):
                m.job, m.job_title, m.lease = "", "", None  # its job ended and nobody said so
        elif m.st == "ready":
            m.st, m.meta = "lost", m.meta | {"why": why[:300]}
        s.commit()
    return d


def send(s, m: NkpMachine, version: str, tell=lambda n, of: None) -> None:
    """The programs of a version go to the machine, each compared there with the SHA-256 this server reads here."""
    from .nkpfirst import sha

    fs = _files(s, version)
    total, gone = sum(p.stat().st_size for p in fs.values()), 0

    def pieces(p: pathlib.Path):
        nonlocal gone
        with open(p, "rb") as f:
            while piece := f.read(4 << 20):
                gone += len(piece)
                tell(gone, total)
                yield piece

    for n, p in fs.items():
        call(m, f"put {version} {n} {sha(p)}", pieces(p), timeout=900)


def ensure(s, m: NkpMachine, version: str) -> None:
    """The machine has this version, the same files as the library: else they are sent now."""
    from .nkpfirst import sha

    want = [sha(p) for p in _files(s, version).values()]
    if (m.meta.get("progs") or {}).get(version) == want:
        return
    d = parse(call(m, "look", timeout=90))
    if d["progs"].get(version) != want:
        send(s, m, version)
        d = parse(call(m, "look", timeout=90))
        if d["progs"].get(version) != want:
            raise Refused(f"{m.name} does not hold the files of NKP {version} of the library.")
    row = s.get(NkpMachine, m.id)
    row.meta = row.meta | {"progs": d["progs"]}
    m.meta = row.meta


# ---------- which machine


def ready(s) -> list[NkpMachine]:
    """The machines that can take a job."""
    return list(s.scalars(select(NkpMachine).where(NkpMachine.st == "ready").order_by(NkpMachine.name)))


def busy(m: NkpMachine) -> bool:
    """Whether a job holds this machine now."""
    return bool(m.job) and m.lease is not None and m.lease > now()


def pick(s, pc_id: str = "", wish: str = "", free_only: bool = False) -> NkpMachine | None:
    """The machine for a job on this Prism Central (sample 11): the one asked for; else one that is free; among them the one with the most room."""
    xs = [m for m in ready(s) if not pc_id or not m.pcs or pc_id in m.pcs]
    if wish:
        xs = [m for m in xs if m.id == wish]
    if free_only:
        xs = [m for m in xs if not busy(m)]
    return max(xs, key=lambda m: (not busy(m), (m.meta.get("look") or {}).get("disk", 0)), default=None)


def take(s, mid: str, job: str, title: str) -> NkpMachine:
    """One job at a time: the row is locked while it is given."""
    m = s.get(NkpMachine, mid, with_for_update=True)
    if m is None or m.st != "ready":
        raise Refused("This machine is not ready any more.")
    if busy(m) and m.job != job:
        raise Refused(f"{m.name} is busy: {m.job_title}. Wait for its end, or choose another machine.")
    m.job, m.job_title, m.lease = job, title[:300], now() + LEASE
    return m


def beat(s, mid: str, job: str) -> None:
    """The job is alive: it keeps its machine."""
    m = s.get(NkpMachine, mid, with_for_update=True)
    if m is not None and m.job == job:
        m.lease = now() + LEASE


def free(s, mid: str, job: str, said: str = "", ok: bool = True) -> None:
    """The job ended: the machine is free, and its list of jobs says what ran."""
    m = s.get(NkpMachine, mid, with_for_update=True)
    if m is None or m.job != job:
        return
    ran = [{"at": now().isoformat(timespec="minutes"), "t": m.job_title, "ok": ok, "say": said[:200]}, *(m.meta.get("ran") or [])][:20]
    m.meta = m.meta | {"ran": ran}
    m.job, m.job_title, m.lease = "", "", None


# ---------- a trial, answered at once


_known: dict[tuple, set[str]] = {}


def _exec(m: NkpMachine, version: str, body: dict, timeout: float) -> tuple[int, str]:
    got = json.loads(call(m, f"exec {version}", json.dumps(body | {"timeout": int(timeout)}).encode(), timeout + 30))
    return int(got["code"]), str(got["out"])


def options(m: NkpMachine, version: str, words: tuple[str, ...]) -> set[str]:
    """The options a command of nkp has on this machine: asked once of its --help."""
    k = (m.id, version, tuple((m.meta.get("progs") or {}).get(version) or ()), words)
    if k not in _known:
        code, said = _exec(m, version, {"words": list(words), "help": True}, 60)
        got = set(nkpcli.OPTION.findall(said))
        if code or not got:
            raise Refused(f"The nkp of {m.name} has no command {' '.join(words)}: {said.strip().splitlines()[-1][:200] if said.strip() else 'it says nothing'}")
        _known[k] = got
    return _known[k]


def trial(m: NkpMachine, version: str, opts: list[tuple], env: dict, files: dict[str, str], timeout: float = 180) -> tuple[int, str, list[str]]:
    """Run nkp create cluster nutanix --dry-run on the machine: (exit code, what it said, the command as a page shows it)."""
    have, send_, miss = options(m, version, ("create", "cluster", "nutanix")), {}, []
    for name, value, *needed in opts:
        if value in ("", None, False):
            continue
        if name not in have:
            if needed != [False]:
                miss.append(f"--{name}")
            continue
        send_[name] = "true" if value is True else str(value)
    if miss:
        raise Refused(f"This version of nkp has no option {', '.join(miss)} for create cluster nutanix. Nothing was run. Send the --help of this command: IT Factory needs a correction.")
    code, out = _exec(m, version, {"words": ["create", "cluster", "nutanix"], "options": send_, "env": env, "files": files}, timeout)
    args = ["nkp", "create", "cluster", "nutanix", *(f"--{k}" if v == "true" and k in ("dry-run", "insecure", "airgapped") else f"--{k}={v}" for k, v in send_.items())]
    return code, out, args


# ---------- a job that goes on there


def start(s, m: NkpMachine, kind: str, job: dict, title: str) -> str:
    """Give the machine to a job and start it there. Passwords go on the input of box.py, over SSH, and stay in the memory of the machine."""
    i = secrets.token_hex(8)
    take(s, m.id, i, title)
    s.flush()
    try:
        call(m, f"start {kind} {i}", json.dumps(job).encode(), timeout=60)
    except Refused as e:
        free(s, m.id, i, str(e), False)
        if str(e).startswith("busy|"):
            raise Refused(f"{m.name} runs another job already. Wait for its end.") from None
        raise
    return i


def status(m: NkpMachine, job: str, start_at: int = 0) -> dict:
    """{"st": running, done, failed or unknown, "why", "n": lines in all, "lines": from start_at, "steps": how many began}."""
    head, _, body = call(m, f"status {job} {start_at}", timeout=60).partition("---\n")
    st, why, n = "unknown", "", 0
    for x in head.splitlines():
        k, *v = x.split("|", 2)
        if k == "state":
            st, why = v[0], (v[1] if len(v) > 1 else "")
        elif k == "lines":
            n = int(v[0])
    return {"st": st, "why": why, "n": n, "lines": body.splitlines()}


def result(m: NkpMachine, job: str) -> dict:
    """What a job left for IT Factory, read once: the machine deletes it."""
    return json.loads(call(m, f"out {job}", timeout=60))


# ---------- the page of Administration


def view(c: Ctx) -> dict:
    """Administration, Kubernetes, the machines for nkp (samples 2 and 11)."""
    s = c.s
    names = {e.id: e.name for e in s.scalars(select(Element).where(Element.kind == "Prism Central"))}
    rows = []
    for m in s.scalars(select(NkpMachine).order_by(NkpMachine.name)):
        d = m.meta.get("look") or {}
        rows.append({
            "id": m.id, "name": m.name, "host": m.host, "st": m.st, "why": m.meta.get("why", ""), "pcs": [{"id": p, "name": names.get(p, "?")} for p in m.pcs],
            "busy": busy(m), "job": m.job_title if busy(m) else "", "free": d.get("disk", 0), "disk": d.get("disk2", 0), "cpu": d.get("cpu", 0), "mem": d.get("mem", 0),
            "system": d.get("system", ""), "tool": f"{d.get('tool', '')} {d.get('toolv', '')}".strip(),
            "versions": sorted(m.meta.get("progs") or {}, key=nkpcli.numbers, reverse=True), "seen": m.meta.get("seen", ""), "lines": m.meta.get("lines") or [], "steps": m.meta.get("steps") or [],
            "ran": m.meta.get("ran") or [],
        })
    return {"rows": rows, "pcs": [{"id": k, "name": v} for k, v in sorted(names.items(), key=lambda x: x[1])], "versions": [v for v in nkpcli.programs(s) if nkpcli.ready(v)], "user": USER,
            "server": not any(r["st"] == "ready" for r in rows)}


def get(c: Ctx, mid: str) -> NkpMachine:
    """One machine, its row locked."""
    m = c.s.get(NkpMachine, mid, with_for_update=True)
    if m is None:
        raise Stop(404, "This machine is not in the list.")
    return m


def change(c: Ctx, mid: str, f: dict) -> None:
    """The Prism Centrals a machine works for."""
    m = get(c, mid)
    m.pcs = [str(x) for x in f.get("pcs") or []][:20]
    c.audit("NKP machine changed", m.name, f"It works for {len(m.pcs) or 'every'} Prism Central")


def act(c: Ctx, mid: str, what: str, version: str = "") -> None:
    """Look again, Stop its job, Clean it, Add or remove a version, Take it away."""
    m = get(c, mid)
    if what not in ("look", "stop") and busy(m):
        raise Stop(409, f"{m.name} is busy: {m.job_title}.")
    name = m.name
    c.s.expunge(m)
    try:
        if what == "stop":  # a job that hangs: its change then says that it stopped, and the machine is free at the next look of its follower
            if not m.job:
                raise Stop(409, f"{name} runs no job.")
            call(m, f"stop {m.job}", timeout=120)
            c.audit("NKP job stopped on a machine", name, m.job_title[:200])
            c.s.commit()
            return
        if what == "look":
            c.s.commit()
            if not refresh(mid):
                raise Stop(502, f"{name} does not answer.")
            return
        if what == "clean":
            call(m, "clean", timeout=300)
            c.audit("NKP machine cleaned", name, "What a stopped install left there is removed. Nothing is touched in Prism Central")
        elif what == "version":
            if version not in nkpcli.programs(c.s) or not nkpcli.ready(version):
                raise Stop(400, "Choose a version of the Software library, 2.19 or later.")
            send(c.s, m, version)
            c.audit("NKP version copied to a machine", name, f"NKP {version}")
        elif what == "drop":
            call(m, f"drop {nkpcli.folder(version).name}")
            c.audit("NKP version removed from a machine", name, f"NKP {version}")
        elif what == "leave":
            if m.st in ("ready", "lost"):
                try:
                    call(m, "leave", timeout=300)
                    said = "Its sudo rule, its folder and its programs are removed there. The user stays, without a use"
                except Refused as e:
                    said = f"The machine did not answer ({str(e)[:120]}): nothing was removed there"
            else:
                said = "It was never set up"
            row = c.s.get(NkpMachine, mid)
            c.s.delete(row)
            c.audit("NKP machine taken away", name, said)
            c.s.commit()
            return
        else:
            raise Stop(404, "There is no such button.")
    except Refused as e:
        raise Stop(502, str(e)) from None
    c.s.commit()
    refresh(mid)


def tick() -> None:
    """Each ten minutes: every machine is looked at, so that the list says what is true."""
    if int(time.time() // 60) % 10:
        return
    with db.session() as s:
        ids = [m.id for m in s.scalars(select(NkpMachine).where(NkpMachine.st.in_(("ready", "lost"))))]
    for i in ids:
        try:
            refresh(i)
        except Exception:  # noqa: BLE001  the next time tries again
            log.exception("The machines for nkp")
