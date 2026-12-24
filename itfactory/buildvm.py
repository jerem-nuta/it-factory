"""2.6g: a build set made on a VM of the person, over SSH (samples 7 to 9 of 2.6g).

Jerem, 22 December 2026, 13:58: "User give a ssh access to his vm with 2 disks storage and you remotely Setup the server ?"; 14:04: "aggregate of 4 disks
for the data and 2 for the logs"; 14:07: for NDB "services must be stops and not automaticaly started"; 14:12: a runbook and a script after each build.

1. host_key(): the SSH key of the VM is read and shown; nothing is sent before a person accepts it.
2. check(): signs in with what was typed, and reads: the system, the disks, the network. Nothing is written on the VM.
3. start(): with the same password, typed once and never kept, IT Factory puts its files in /var/lib/it-factory-build (root), a key made for this
   build, and a sudo rule for one program of that folder (buildkit/ctl.sh). From there on it uses that key only.
4. follow(): the steps run as a unit of systemd in the VM, so a closed page, a lost connection or a restart of IT Factory do not stop them. Then
   the VM restarts, the final tests run, the runbook and the script are kept with the build, and the key, the rule and the folder are removed.

A build that fails leaves the VM as it is: Go on from the step, or Leave this VM (removes the key). The private key of a build is sealed in its row
and deleted with the end of the build.
"""

import base64
import hashlib
import io
import ipaddress
import logging
import re
import shlex
import socket
import tarfile
import threading
import time

from sqlalchemy import select

from . import buildsets, crypto, db, library, tasks
from .core import Ctx, Stop, record
from .net import Refused
from .tables import LibraryBuild, LibraryFile, new_id, now

log = logging.getLogger("itfactory")
HOME = "/var/lib/it-factory-build"
HOST = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9.-]{0,252}[A-Za-z0-9])?$")
USER = re.compile(r"^[a-z_][a-z0-9_.@\\-]{0,63}$", re.I)
DISK = re.compile(r"^[a-z][a-z0-9]{1,15}$")
NDBUSER = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
PROXY = re.compile(r"^https?://[A-Za-z0-9.-]+(:\d{1,5})?/?$")
LOOPBACK_OK = False  # tests: a trial VM on this machine
INLINE = False  # tests: follow in the request
EXTRA: dict[str, str] = {}  # tests: more settings for the script
PAUSE = 4.0  # seconds between two looks at a build
LOST = 1800  # seconds without an answer of the VM before the build is called lost
LOG_MAX = 1_500_000


# ---------- SSH


def target(host: str, port: int) -> None:
    """A name or an address of the lab, never this server itself."""
    if not HOST.match(host) or not 0 < port < 65536:
        raise Stop(400, "This is not the name or the address of a VM.")
    try:
        found = {i[4][0] for i in socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)}
    except (socket.gaierror, UnicodeError):
        raise Stop(400, f"The name {host} is unknown to the DNS.") from None
    for a in found:
        ip = ipaddress.ip_address(a.partition("%")[0])
        if (ip.is_loopback and not LOOPBACK_OK) or ip.is_link_local or ip.is_unspecified or ip.is_multicast:
            raise Stop(400, "This address is not the one of a VM.")


def print_of(key) -> str:
    """The fingerprint of a host key, written as ssh writes it (SHA256:…)."""
    return "SHA256:" + base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode().rstrip("=")


def host_key(host: str, port: int) -> dict:
    """The SSH key a VM shows, before any user or password is sent."""
    import paramiko

    target(host, port)
    t = None
    try:
        t = paramiko.Transport(socket.create_connection((host, port), timeout=10))
        t.start_client(timeout=15)
        k = t.get_remote_server_key()
        return {"type": k.get_name().removeprefix("ssh-"), "fp": print_of(k)}
    except (paramiko.SSHException, OSError, EOFError) as e:
        raise Stop(502, f"{host} does not answer on port {port} (SSH): {type(e).__name__}.") from None
    finally:
        if t is not None:
            t.close()


class _Same:
    """paramiko: only the host key the person accepted."""

    def __init__(self, fp: str):
        self.fp = fp

    def missing_host_key(self, client, hostname, key):
        if print_of(key) != self.fp:
            raise Refused(f"The SSH key of {hostname} is not the one that was accepted. Stopped: nothing was sent.")


def private_key(text: str):
    """A private key pasted by the person, or the one of a build."""
    import paramiko

    for kind in (paramiko.Ed25519Key, paramiko.ECDSAKey, paramiko.RSAKey):
        try:
            return kind.from_private_key(io.StringIO(text.strip() + "\n"))
        except paramiko.PasswordRequiredException:
            raise Refused("This private key has a passphrase: use a password, or a key without one.") from None
        except (paramiko.SSHException, ValueError, IndexError, TypeError):
            continue
    raise Refused("This is not a private key that can be read (OpenSSH or PEM: Ed25519, ECDSA or RSA).")


class Vm:
    """One connection. `way` is how a command becomes root: '' (is root), 'n' (sudo asks nothing), 'S' (sudo takes the password)."""

    def __init__(self, host: str, port: int, user: str, fp: str, password: str = "", key: str = ""):
        import paramiko

        self.host, self.user, self.password, self.way = host, user, password, ""
        self.cl = paramiko.SSHClient()
        self.cl.set_missing_host_key_policy(_Same(fp))
        try:
            self.cl.connect(
                host,
                port=port,
                username=user,
                password=password or None,
                pkey=private_key(key) if key else None,
                timeout=15,
                banner_timeout=20,
                auth_timeout=20,
                allow_agent=False,
                look_for_keys=False,
            )
        except paramiko.AuthenticationException:
            self.cl.close()
            raise Refused(f"{host} refused the user {user}, or its {'key' if key else 'password'}.") from None
        except (paramiko.SSHException, OSError, EOFError) as e:
            self.cl.close()
            raise Refused(f"{host} cannot be reached over SSH: {type(e).__name__}.") from None
        self.cl.get_transport().set_keepalive(20)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.cl.close()

    def run(self, command: str, data=b"", timeout: float = 60, most: int = 4_000_000) -> tuple[int, str, str]:
        """(exit code, what it said, its errors). data: bytes, or pieces of bytes, given on its input."""
        ch = self.cl.get_transport().open_session(timeout=20)
        out, err, end = b"", b"", time.monotonic() + timeout
        try:
            ch.exec_command(command)
            for piece in [data] if isinstance(data, bytes) else data:
                if piece:
                    ch.sendall(piece)
                    end = time.monotonic() + timeout
            ch.shutdown_write()
            while True:
                busy = False
                if ch.recv_ready():
                    out, busy = out + ch.recv(1 << 20), True
                if ch.recv_stderr_ready():
                    err, busy = err + ch.recv_stderr(1 << 16), True
                if not busy and ch.exit_status_ready() and not ch.recv_ready() and not ch.recv_stderr_ready():
                    return ch.recv_exit_status(), out.decode(errors="replace"), err.decode(errors="replace")
                if len(out) > most:
                    raise Refused("The VM says too much.")
                if time.monotonic() > end:
                    raise Refused(f"{self.host} does not answer any more.")
                if not busy:
                    time.sleep(0.05)
        except (OSError, EOFError) as e:
            raise Refused(f"The connection to {self.host} was cut: {type(e).__name__}.") from None
        finally:
            ch.close()

    def become_root(self) -> str:
        """Find how to be root. Gives a word for the page."""
        code, out, _ = self.run("id -u; sudo -n true 2>/dev/null && echo free", timeout=20)
        if out.split()[:1] == ["0"]:
            self.way = "root"
            return "it is root"
        if "free" in out:
            self.way = "n"
            return "without a password"
        if not self.password:
            raise Refused(f"sudo asks a password for {self.user}: type it too.")
        self.way = "S"
        code, _, err = self.run("sudo -S -p '' -k true", (self.password + "\n").encode(), timeout=30)
        if code:
            raise Refused(f"{self.user} may not use sudo on {self.host}: {(err.strip().splitlines() or ['refused'])[-1][:160]}")
        return "with its password"

    def root(self, command: str, data=b"", timeout: float = 60) -> tuple[int, str, str]:
        """The same, as root. The password goes on the input of sudo, never on a command line."""
        if self.way == "S":
            first = (self.password + "\n").encode()
            data = first + data if isinstance(data, bytes) else self._then(first, data)
            return self.run(f"sudo -S -p '' -k {command}", data, timeout)
        return self.run(("sudo -n " if self.way == "n" else "") + command, data, timeout)

    @staticmethod
    def _then(first: bytes, more):
        yield first
        yield from more

    def ctl(self, words: str, data=b"", timeout: float = 60) -> str:
        """buildkit/ctl.sh, with the key of the build."""
        code, out, err = self.run(("" if self.user == "root" else "sudo -n ") + f"{HOME}/ctl.sh {words}", data, timeout)
        if code:
            raise Refused((err.strip() or out.strip() or f"ctl.sh {words.split()[0]} failed")[-300:])
        return out


# ---------- the check


def _signin(f: dict) -> tuple[str, int, str, str, str, str]:
    host, port, user = str(f.get("host") or "").strip(), int(f.get("port") or 22), str(f.get("user") or "").strip()
    if not USER.match(user):
        raise Stop(400, "Type the user of the VM.")
    if not str(f.get("fp") or "").startswith("SHA256:"):
        raise Stop(400, "Accept the SSH key of the VM first.")
    if not f.get("password") and not f.get("key"):
        raise Stop(400, "Type the password of this user, or paste its private key.")
    target(host, port)
    return host, port, user, str(f["fp"]), str(f.get("password") or ""), str(f.get("key") or "")


def _kit(f: dict) -> str:
    kit = str(f.get("kit") or "")
    if kit not in buildsets.KITS:
        raise Stop(400, "Choose the set.")
    return kit


def check(f: dict) -> dict:
    """What the VM is, and whether this set can be built on it. Reads only: the script goes through the input of bash, no file is written."""
    kit, (host, port, user, fp, password, key) = _kit(f), _signin(f)
    env = " ".join(_words(_env(f, kit)))
    try:
        with Vm(host, port, user, fp, password, key) as vm:
            code, rel, _ = vm.run('. /etc/os-release; echo "$ID|$VERSION_ID|$PRETTY_NAME"', timeout=20)
            i, v, name = (rel.strip().split("|") + ["", "", ""])[:3]
            system = next((k for k, y in buildsets.SYSTEMS.items() if y["id"] == i and (v == y["major"] or v.startswith(y["major"] + "."))), "")
            if not system:
                raise Stop(400, f"This VM runs {name or 'a system that does not say its name'}. A build needs {', '.join(y['label'] for y in buildsets.SYSTEMS.values())}.")
            sudo = vm.become_root()
            code, out, err = vm.root(f"env {env} bash -s look", buildsets.script(kit, system).encode(), timeout=120)
            busy = "yes" in vm.root("sh -c 'test -e /var/lib/it-factory-build && echo yes || true'", timeout=20)[1]
    except Refused as e:
        raise Stop(502, str(e)) from None
    facts, _, text = out.partition("---\n")
    if not text:
        raise Stop(502, f"The VM did not answer as expected: {(err.strip() or out.strip())[-200:]}")
    rows = [x.split("|") for x in facts.splitlines()]
    one = {r[0]: "|".join(r[1:]) for r in rows if r[0] != "disk"}
    disks = [{"name": r[1], "size": int(r[2] or 0), "use": r[3]} for r in rows if r[0] == "disk"]
    lines = [{"s": x[2:4], "t": x[8:]} for x in text.splitlines() if re.match(r"  (OK|KO|LOOK) ", x)]
    for x in lines:
        x["s"] = {"OK": "ok", "KO": "bad", "LO": "look"}[x["s"]]
    return {
        "system": system,
        "os": name,
        "hostname": one.get("name", ""),
        "cpu": int(one.get("cpu") or 0),
        "memory": int(one.get("memory") or 0),
        "gcc": one.get("gcc", ""),
        "python": one.get("python", ""),
        "sudo": sudo,
        "disks": disks,
        "lines": lines,
        "ready": code == 0 and not busy,
        "busy": busy,
        "says": buildsets.says(kit, system),
        "listed": buildsets.SAYS[(kit, system)][0],
        "steps": buildsets.steps(buildsets.script(kit, system), f.get("aim") == "server"),
        "plan": plan_of(text),
    }


def plan_of(text: str) -> dict:
    """The disks the script would take: {"software": [..], "data": [..], "logs": [..]}."""
    out = {}
    for k, words in (("software", "software"), ("data", "data, striped"), ("logs", "logs, striped")):
        m = re.search(rf"^  OK    {words}: (.*)$", text, re.M)
        out[k] = [d.removeprefix("/dev/") for d in m.group(1).split()] if m else []
    return out


def _env(f: dict, kit: str) -> dict[str, str]:
    """The settings of the script, checked one by one."""
    layout, names = str(f.get("layout") or "auto"), {}
    if layout not in ("auto", "none", "named"):
        raise Stop(400, "Choose the disks.")
    if layout == "named":
        for k, var in (("software", "SOFTWARE_DISK"), ("data", "DATA_DISKS"), ("logs", "LOG_DISKS")):
            ds = [str(d) for d in (f.get(k) or [])]
            if any(not DISK.match(d) for d in ds):
                raise Stop(400, "A disk has a name that is refused.")
            names[var] = " ".join(ds)
        every = [d for v in names.values() for d in v.split()]
        if len(names["SOFTWARE_DISK"].split()) != 1:
            raise Stop(400, "Choose one disk for the software.")
        if len(set(every)) != len(every):
            raise Stop(400, "The same disk is chosen twice.")
        if bool(names["DATA_DISKS"]) != bool(names["LOG_DISKS"]):
            raise Stop(400, "Choose disks for the data and for the logs, or for none of them.")
    else:
        names["LAYOUT"] = layout
    proxy = str(f.get("proxy") or "").strip()
    if proxy:
        if not PROXY.match(proxy):
            raise Stop(400, "The proxy is written http://name:port, without a user or a password.")
        names["PROXY"] = proxy
    if buildsets.KITS[kit]["server"]:
        names["FOR"] = "server" if f.get("aim") == "server" else "image"
    user = str(f.get("ndbuser") or "ndb").strip()
    if names.get("FOR") != "server":  # 2.7e: the user NDB signs in with; "none" when the VM has one already
        if not NDBUSER.match(user):
            raise Stop(400, "The user for NDB has small letters, digits, - and _ only, or is the word none.")
        names["NDB_USER"] = user
    return names | EXTRA


def _words(names: dict[str, str]) -> list[str]:
    """The same, quoted for a shell."""
    return [f"{k}={shlex.quote(v)}" for k, v in names.items()]


# ---------- the build


def change(bid: str, fn) -> LibraryBuild:
    """Change the row of a build, alone on it."""
    with db.session() as s:
        x = s.scalars(select(LibraryBuild).where(LibraryBuild.id == bid).with_for_update()).one()
        m = dict(x.meta)
        fn(x, m)
        x.meta = m
        s.commit()
        s.refresh(x)
        s.expunge(x)
        return x


def _key() -> tuple[str, str]:
    """A key made for one build: (private, public)."""
    from cryptography.hazmat.primitives import serialization as z
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    k = Ed25519PrivateKey.generate()
    return (k.private_bytes(z.Encoding.PEM, z.PrivateFormat.OpenSSH, z.NoEncryption()).decode(), k.public_key().public_bytes(z.Encoding.OpenSSH, z.PublicFormat.OpenSSH).decode())


def start(c: Ctx, f: dict) -> str:
    """Put the files and the key on the VM, then build. The disks named here are the only ones that are formatted. Gives the id of the build."""
    library.boss(c)
    kit, (host, port, user, fp, password, key) = _kit(f), _signin(f)
    system = str(f.get("system") or "")
    if system not in buildsets.SYSTEMS:
        raise Stop(400, "Check the VM first.")
    if f.get("layout") not in ("none", "named"):
        raise Stop(400, "Check the VM first: the disks to format are not named.")
    if f.get("layout") == "named" and f.get("format") is not True:
        raise Stop(400, "Say that the disks may be formatted.")
    env, pack = _env(f, kit), None
    if f.get("sources"):
        pack = c.s.get(LibraryFile, str(f["sources"]))
        if pack is None or pack.kind != "Source pack" or pack.state != "kept" or library.there(pack):
            raise Stop(400, "This pack of sources is not in the library of this server.")
    if c.s.scalars(select(LibraryBuild).where(LibraryBuild.vm == host, LibraryBuild.state == "running")).first():
        raise Stop(409, f"A build runs on {host} already.")
    script, priv_pub = buildsets.script(kit, system), _key()
    settings = "\n".join([f"SET={kit}", *_words(env), "CONFIRM=FORMAT", *([f"SOURCES_URL=file://{HOME}/sources.tar.gz"] if pack else [f"PACK={HOME}/sources.tar.gz"] if f.get("keep") else [])]) + "\n"
    x = LibraryBuild(
        id=new_id(),
        kit=kit,
        system=system,
        vm=host,
        state="running",
        by=c.me,
        script=script,
        runbook="",
        log="",
        meta={
            "port": port,
            "user": user,
            "fp": fp,
            "for": "server" if env.get("FOR") == "server" else "image",
            "ndbuser": env.get("NDB_USER", ""),
            "phase": "start",
            "steps": buildsets.steps(script, env.get("FOR") == "server"),
            "done": {},
            "cur": "",
            "tail": [],
            "os": str(f.get("os") or "")[:80],
            "cpu": int(f.get("cpu") or 0),
            "byName": c.name,
            "keep": bool(f.get("keep")) and not pack,
            "disks": {k: list(f.get(k) or []) for k in ("software", "data", "logs")} if f.get("layout") == "named" else {},
            "files": [pack.sha] if pack else [],
            "pack": pack.id if pack else "",
            "haproxy": EXTRA.get("HAPROXY", ""),
        },
    )
    x.meta = x.meta | {"key": base64.b64encode(crypto.box().seal(priv_pub[0], f"build:{x.id}")).decode()}
    c.s.add(x)
    c.s.flush()
    try:
        with Vm(host, port, user, fp, password, key) as vm:
            vm.become_root()
            _install(vm, script, settings, priv_pub[1] + f" it-factory-build-{x.id}\n")
    except Refused as e:
        raise Stop(502, str(e)) from None
    n = len((x.meta["disks"].get("software") or []) + (x.meta["disks"].get("data") or []) + (x.meta["disks"].get("logs") or []))
    c.audit(
        "Build started",
        f"{kit} on {host}",
        f"{buildsets.SYSTEMS[system]['label']}, {f'{n} disks formatted: ' + ', '.join(d for v in x.meta['disks'].values() for d in v) if n else 'no disk formatted'}. Host key {fp}",
    )
    _task(c.s, x, c.me, c.name)
    c.s.commit()
    _go(x.id)
    return x.id


def _task(s, x: LibraryBuild, by: str, name: str) -> None:
    x.task = tasks.begin(s, "build", x.id, f"{x.kit} on {x.vm}", by=by, by_name=name, steps=len(x.meta["steps"]) + 2)


def _install(vm: Vm, script: str, settings: str, pub: str) -> None:
    """The folder of the build, in one go: the script, ctl.sh, the settings, the public key; then the key and the sudo rule."""
    pile = io.BytesIO()
    with tarfile.open(fileobj=pile, mode="w") as t:
        for name, text, mode in (("build.sh", script, 0o700), ("ctl.sh", (buildsets.HERE / "ctl.sh").read_text(), 0o700), ("settings", settings, 0o600), ("key.pub", pub, 0o600)):
            i = tarfile.TarInfo(name)
            i.size, i.mode = len(text.encode()), mode
            t.addfile(i, io.BytesIO(text.encode()))
    put = (
        f"test ! -e {HOME} || {{ echo 'another build of IT Factory is on this VM' >&2; exit 1; }}; "
        f"umask 077; mkdir -p {HOME}; tar -x --no-same-owner -C {HOME} -f - && {HOME}/ctl.sh first {shlex.quote(vm.user)}"
    )
    code, out, err = vm.root(f"bash -c {shlex.quote(put)}", pile.getvalue(), timeout=60)
    if code or "ready" not in out:
        raise Refused(f"The files of the build could not be put on the VM: {(err.strip() or out.strip())[-240:]}")


def _go(bid: str) -> None:
    if INLINE:
        follow(bid)
    else:
        threading.Thread(target=follow, args=(bid,), daemon=True).start()


def _vm(x: LibraryBuild) -> Vm:
    return Vm(x.vm, x.meta["port"], x.meta["user"], x.meta["fp"], key=crypto.box().unseal(base64.b64decode(x.meta["key"]), f"build:{x.id}"))


def _status(text: str) -> tuple[dict, str]:
    head, _, more = text.partition("---\n")
    st: dict = {"done": {}, "tail": [], "log": ""}
    for line in head.splitlines():
        k, _, v = line.partition("|")
        if k == "done":
            a, _, b = v.partition("|")
            st["done"][a] = int(b or 0)
        elif k == "tail":
            st["tail"].append(v)
        else:
            st[k] = v
    return st, more


class _Stopped(Exception):
    """The person pressed Stop."""


class _Taken(Exception):
    """Another server follows this build now."""


def follow(bid: str) -> None:
    """From where the build is to its end. Called at the start, by Go on, and after a restart of IT Factory."""
    with db.session() as s:
        x = s.get(LibraryBuild, bid)
        tid, host, kit = x.task, x.vm, x.kit
    w = tasks.Work(tid)
    try:
        _run(bid, w)
        w.end("done", "Built and tested.")
    except _Taken:
        return
    except _Stopped:
        change(bid, lambda x, m: (setattr(x, "state", "stopped"), setattr(x, "done", now()), m.pop("stop", None)))
        w.end("stopped", "Stopped. The VM is left as it is.")
    except Exception as e:
        why = str(e) if isinstance(e, Refused) else f"Something went wrong: {type(e).__name__}."
        if not isinstance(e, Refused):
            log.exception("build %s", bid)
        x = change(bid, lambda x, m: (setattr(x, "state", "failed"), setattr(x, "done", now()), m.update(why=why[:600])))
        w.end("failed", why[:300])
        with db.session() as s:
            record(s, x.by, "", "Build failed", f"{kit} on {host}", why[:300])
            s.commit()


def _run(bid: str, w: tasks.Work) -> None:
    """The phases: start (the sources go to the VM), build, restart, tests, end."""
    with db.session() as s:
        x = s.get(LibraryBuild, bid)
        s.expunge(x)
    m, kit = x.meta, x.kit
    vm, quiet = None, time.monotonic()
    names = {st["k"]: st["t"] for st in m["steps"]}
    order = list(names)

    def ask(words: str, data=b"", timeout: float = 60, once: bool = False) -> str:
        """ctl.sh, on a connection made again when it was cut. `once`: said once only, a second time could do it twice."""
        nonlocal vm, quiet
        while True:
            try:
                vm = vm or _vm(x)
                got = vm.ctl(words, data, timeout)
                quiet = time.monotonic()
                return got
            except Refused as e:
                cut = "ctl.sh" not in str(e) and any(t in str(e) for t in ("cannot be reached", "was cut", "does not answer"))
                if vm is not None:
                    vm.cl.close()
                    vm = None
                if not cut or once or time.monotonic() - quiet > LOST:
                    raise
                w.beat()
                time.sleep(PAUSE)
            except Exception as e:
                if vm is not None:
                    vm.cl.close()
                    vm = None
                if once or time.monotonic() - quiet > LOST:
                    raise Refused(f"The connection to {x.vm} was cut: {type(e).__name__}.") from None
                w.beat()
                time.sleep(PAUSE)

    def wait(out: str) -> int:
        """Until the unit ends: the steps, the log and the current step go in the row. Gives its exit code."""
        while True:
            with db.session() as s:
                at = s.get(LibraryBuild, bid)
                size, stop = at.meta.get("size", 0), at.meta.get("stop")
            if w.lost:
                raise _Taken
            if stop or w.stop:
                ask("stop")
                raise _Stopped
            st, more = _status(ask(f"status {size}"))
            cur = next((k for k in order if k not in st["done"]), "")

            def put(b, mm, st=st, more=more, cur=cur):
                b.log = (b.log + more)[-LOG_MAX:]
                mm.update(done=st["done"], cur=cur if out == "run.out" else "", tail=st["tail"] if st.get("log") == cur else [], size=mm.get("size", 0) + len(more.encode()))
                mm.setdefault("since", {}).setdefault(cur, time.time())

            change(bid, put)
            w.step(names.get(cur, "The final tests"), len(st["done"]) + 1, len(order) + 2)
            if st.get("code", "") != "" and st.get("unit") != "active":
                rest = _status(ask(f"status {size + len(more.encode())}"))[1]

                def last(b, mm, rest=rest):
                    b.log = (b.log + rest)[-LOG_MAX:]
                    mm["size"] = mm.get("size", 0) + len(rest.encode())

                change(bid, last)
                return int(st["code"])
            if st.get("unit") != "active" and st.get("code", "") == "":
                time.sleep(2)
                st, _ = _status(ask(f"status {size}"))
                if st.get("unit") != "active" and st.get("code", "") == "":
                    raise Refused("The build stopped without saying why: the VM restarted, or its unit was killed. Look at the VM, then Go on from this step.")
            time.sleep(PAUSE)

    try:
        if m["phase"] == "start":
            if m.get("pack"):
                w.step("The sources go to the VM", 1, len(order) + 2)
                with db.session() as s:
                    f = s.get(LibraryFile, m["pack"])
                    p, sha = library.path(f), f.sha
                ask(f"put sources.tar.gz {sha}", _pieces(p, w), timeout=900, once=True)
            ask(f"forget {kit}")
            ask("run run.out all", once=True)
            m = change(bid, lambda b, mm: mm.update(phase="build", size=0)).meta
        if m["phase"] == "build":
            if wait("run.out"):
                with db.session() as s:
                    b = s.get(LibraryBuild, bid)
                    cur, end = b.meta.get("cur", ""), b.log[-3000:]
                bad = [t[8:] for t in end.splitlines() if t.startswith("  KO ")]
                raise Refused(f"Stopped at the step {names.get(cur, 'before the first step')}. " + (bad[-1] if bad else "Its log says why."))
            _ = change(bid, lambda b, mm: mm.update(phase="pack", cur=""))
            m = _.meta
        if m["phase"] == "pack":
            if m.get("keep"):
                w.step("The sources go to the library", len(order) + 1, len(order) + 2)
                _take_pack(bid, ask, w)
            boot = _status(ask("status 999999999"))[0]["boot"]
            m = change(bid, lambda b, mm: mm.update(phase="restart", boot=boot)).meta
        if m["phase"] == "restart":
            w.step("The VM restarts", len(order) + 1, len(order) + 2)
            if _status(ask("status 999999999"))[0]["boot"] == m["boot"]:
                ask("reboot")
            until = time.monotonic() + 900
            while _status(ask("status 999999999"))[0]["boot"] == m["boot"]:
                if time.monotonic() > until:
                    raise Refused("The VM did not restart in 15 minutes.")
                w.beat()
                time.sleep(PAUSE)
            time.sleep(PAUSE)
            ask("run after.out validate", once=True)
            m = change(bid, lambda b, mm: mm.update(phase="tests")).meta
        if m["phase"] == "tests":
            w.step("The final tests, after the restart", len(order) + 2, len(order) + 2)
            code = wait("after.out")
            after = ask("get after.out")
            change(bid, lambda b, mm: mm.update(after=after[-20000:]))
            if code:
                raise Refused("The final tests after the restart are not all good: " + "; ".join(t[8:] for t in after.splitlines() if t.startswith("  KO "))[:300])
            m = change(bid, lambda b, mm: mm.update(phase="end")).meta
        if m["phase"] == "end":
            _end(bid, ask("get run.out", timeout=120))
            ask("end", once=True)
            change(bid, lambda b, mm: (mm.pop("key", None), mm.update(clean=True, cur="", tail=[])))
    finally:
        if vm is not None:
            vm.cl.close()


def _pieces(p, w):
    with open(p, "rb") as f:
        while piece := f.read(1 << 18):
            w.beat()
            yield piece


def _end(bid: str, out: str) -> None:
    """The runbook is made, the build is good."""

    def put(b, m):
        when = b.at.strftime("%-d %B %Y")
        b.runbook = buildsets.runbook(
            b.kit,
            b.system,
            b.script,
            out,
            m["after"],
            m["done"],
            {
                "day": when,
                "host": b.vm,
                "system": m.get("os") or buildsets.SYSTEMS[b.system]["label"],
                "by": m.get("byName") or b.by,
                "cpu": m.get("cpu") or "?",
                "for": m["for"],
                "haproxy": m.get("haproxy"),
            },
        )
        b.state, b.done = "good", now()
        m.update(phase="done", why="")

    x = change(bid, put)
    with db.session() as s:
        record(
            s,
            x.by,
            "",
            "Build good",
            f"{x.kit} on {x.vm}",
            f"{buildsets.SYSTEMS[x.system]['label']}, in {buildsets.time_of(sum(x.meta['done'].values()))}; its runbook and its script are kept with it",
        )
        s.commit()


def _take_pack(bid: str, ask, w) -> None:
    """The sources of this build come to the library, in one file: the next VM needs no Internet for them. A failure here never fails the build."""
    try:
        size, sha = ask("pack").split()
        with db.session() as s:
            b = s.get(LibraryBuild, bid)
            d = library.disk()
            if not d["ok"] or int(size) > d["free"] - 2 * 1024**3:
                raise Refused(d["why"] or "not enough room in the library")
            f = LibraryFile(
                id=new_id(),
                product=buildsets.KITS[b.kit]["product"],
                version=buildsets.version(b.kit, b.system),
                kind="Source pack",
                platform=buildsets.SYSTEMS[b.system]["label"],
                name=f"sources-{b.kit}-{b.system}-{b.at:%Y%m%d}.tar.gz",
                size=int(size),
                sha=sha,
                state="part",
                server=tasks.me(),
                way="build",
                by=b.by,
                meta={"sum": "computed on the VM of the build; each source in it was compared there"},
            )
            s.add(f)
            s.flush()
            fid, p = f.id, library.path(f)
            s.commit()
        _download(bid, p, w)
        with db.session() as s:
            f = s.get(LibraryFile, fid)
            if library.sha_of(p, w.beat) != sha:
                library.remove(s, f)
                s.commit()
                raise Refused("its SHA-256 differs")
            library.keep(s, f)
            record(s, f.by, "", "Library file kept", f.name, f"The sources of a build, SHA-256 {sha[:16]}…")
            s.commit()
        change(bid, lambda b, m: m.update(files=[*m.get("files", []), sha], packed=fid))
    except Exception as e:
        said = (str(e) if isinstance(e, Refused) else type(e).__name__)[:200]
        change(bid, lambda b, m: m.update(packWhy=said))


def _download(bid: str, p, w) -> None:
    with db.session() as s:
        x = s.get(LibraryBuild, bid)
        s.expunge(x)
    with _vm(x) as vm, open(p, "wb") as f:
        ch = vm.cl.get_transport().open_session(timeout=20)
        ch.settimeout(120)
        ch.exec_command(("" if vm.user == "root" else "sudo -n ") + f"{HOME}/ctl.sh get sources.tar.gz")
        while piece := ch.recv(1 << 20):
            f.write(piece)
            w.beat()
        if ch.recv_exit_status():
            raise Refused("the VM did not give it")


# ---------- the buttons of a build


def stop(c: Ctx, x: LibraryBuild) -> None:
    """Stop after this look: the unit of the VM is stopped, the VM is left as it is."""
    library.boss(c)
    if x.state != "running":
        raise Stop(400, "This build does not run.")
    change(x.id, lambda b, m: m.update(stop=True))
    c.audit("Build stopped", f"{x.kit} on {x.vm}")


def again(c: Ctx, x: LibraryBuild) -> None:
    """Go on from the step where it stopped. The script is the same, so is its key."""
    library.boss(c)
    if x.state not in ("failed", "stopped") or not x.meta.get("key"):
        raise Stop(400, "This build cannot go on.")
    m = x.meta
    cur = m.get("cur") or ""
    try:
        with _vm(x) as vm:
            st, _ = _status(vm.ctl("status 999999999"))
            if st.get("unit") == "active":
                pass
            elif m["phase"] == "build":
                vm.ctl(f"run run.out from {cur}" if st["done"] else "run run.out all")
            elif m["phase"] == "tests":
                vm.ctl("run after.out validate")
    except Refused as e:
        raise Stop(502, str(e)) from None
    x.state, x.done = "running", None
    x.meta = {k: v for k, v in m.items() if k not in ("why", "stop")} | {"since": {}}
    c.audit("Build went on", f"{x.kit} on {x.vm}", f"From the step {cur}" if m["phase"] == "build" else m["phase"])
    _task(c.s, x, c.me, c.name)
    c.s.commit()
    _go(x.id)


def leave(c: Ctx, x: LibraryBuild) -> None:
    """A build that will not go on: the key, the sudo rule and the folder are removed from the VM. What was built stays there."""
    library.boss(c)
    if x.state == "running" or not x.meta.get("key"):
        raise Stop(400, "Nothing of IT Factory is left on this VM.")
    try:
        with _vm(x) as vm:
            vm.ctl("stop")
            vm.ctl("end")
        said = "The key, the sudo rule and the folder are removed from the VM"
    except Refused as e:
        said = f"The VM did not answer ({e}): the key was deleted here, so what is left on the VM opens nothing"
    x.meta = {k: v for k, v in x.meta.items() if k != "key"} | {"clean": True}
    c.audit("Build left", f"{x.kit} on {x.vm}", said)


def _lost(row: dict) -> None:
    """The server that followed a build stopped: another one, or the same one again, follows it from where it is."""
    with db.session() as s:
        x = s.get(LibraryBuild, row["ref"])
        if x is None or x.state != "running":
            return
        _task(s, x, x.by, x.meta.get("byName", ""))
        s.commit()
        bid = x.id
    _go(bid)


tasks.WORDS |= {"build": "Build", "library": "Software library"}
tasks.STOPPABLE.add("build")
tasks.HANDLERS["build"] = _lost
