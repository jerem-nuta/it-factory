"""2.7b: the program nkp on the server of IT Factory, and the images of an NKP version put in a registry (samples 2 and 3 of demo-2.7b).

Jerem, 23 December 2026, 11:58: "CAN we add the nkp cli directly on the factory ?"; 11:59: "We can't use the local server directly ?"; 12:00: "We
Will start with 2.19". He uploads the bundle without internet, or the program alone, in the Software library, where its SHA-256 is compared with the
one of Nutanix. IT Factory takes the program out of it, in the folder .nkp of the library, and runs it here as its own user, without a shell, with an
environment of its own: PATH, a home that goes after, and for a cluster the account of Prism Central.

**What the program can do is asked of the program**: options() reads its --help. An option that this version does not have is said by its name before
anything runs: the public pages show 2.12 to 2.17, and he uses 2.19.

The bundle is a .tar.gz with, among others, nkp, kubectl, konvoy-bootstrap-image-vX.tar and container-images/*-image-bundle-vX.tar, each made by
mindthegap: its images.yaml says every image in it, which is how a version is known to be complete.
"""

import contextlib
import datetime as dt
import logging
import os
import pathlib
import re
import selectors
import shutil
import subprocess
import tarfile
import tempfile
import threading
import time

import yaml
from sqlalchemy import select

from . import db, library, registry, tasks
from .core import Ctx, Stop, get_setting, put_setting, record
from .net import Refused
from .tables import LibraryFile, now

log = logging.getLogger("itfactory")
KEY = "nkpload"  # the load that runs, or the last one: {id, v, to, file, st, steps, lines, by, name, at, end, n, all}
FIRST = (2, 19)  # nothing is written with an older one
INLINE = False  # tests
PAUSE = 3.0  # seconds between two looks at a load on a machine for nkp
PARTS = {  # in the order they are sent: what the page calls them, the name of the file in the bundle
    "platform": ("Platform", "Kubernetes, network, storage. Always needed", r"konvoy-image-bundle-v[\w.+-]+\.tar"),
    "apps": ("Platform applications", "Dashboard, monitoring, certificates", r"kommander-image-bundle-v[\w.+-]+\.tar"),
    "catalog": ("Catalog applications", "Only if you offer them to the teams", r"nkp-catalog-applications-image-bundle-v[\w.+-]+\.tar"),
}
KEEPS = {"nkp": r"nkp", "kubectl": r"kubectl", "bootstrap.tar": r"konvoy-bootstrap-image-v[\w.+-]+\.tar"}  # what stays after the bundle is deleted
STEPS = ("The bundle is opened", "The images go to the registry", "Every image is read again")
SENT = re.compile(r"✓ \[(\d+)/(\d+)\] Pushing (\S+)")
OPTION = re.compile(r"^\s+(?:-\w, )?--([a-z0-9][a-z0-9-]*)", re.M)
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\r")


# ---------- the program


def folder(version: str = "") -> pathlib.Path:
    """Where the programs are: /library/.nkp/2.19.0/nkp."""
    if version and not re.fullmatch(r"\d+\.\d+\.\d+[A-Za-z0-9.-]{0,20}", version):
        raise Refused("This is not a version of NKP.")
    return library.folder() / ".nkp" / version if version else library.folder() / ".nkp"


def numbers(v: str) -> tuple[int, ...]:
    """2.19.0 as numbers, to compare."""
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def ready(v: str) -> bool:
    """Whether a version may write: 2.19 or later."""
    return numbers(v)[:2] >= FIRST


def _files(s) -> list[LibraryFile]:
    return [x for x in s.scalars(select(LibraryFile).where(LibraryFile.product == "nkp", LibraryFile.state == "kept").order_by(LibraryFile.at.desc())) if not library.there(x)]


def bundles(s) -> list[dict]:
    """The bundles of the library that this server holds."""
    return [
        {"id": x.id, "name": x.name, "v": x.version, "size": x.size, "by": x.by, "at": x.at.isoformat()}
        for x in _files(s)
        if x.kind == "Bundle" and x.name.endswith((".tar.gz", ".tgz", ".tar"))
    ]


def programs(s) -> list[str]:
    """The versions whose program this server has, or can take out of a file of the library: the newest first."""
    out = {x.version for x in _files(s) if x.kind in ("Program", "Bundle") and re.fullmatch(r"\d+\.\d+\.\d+", x.version)}
    with contextlib.suppress(OSError):
        out |= {p.name for p in folder().iterdir() if (p / "nkp").is_file()}
    return sorted(out, key=numbers, reverse=True)


def program(s, version: str) -> pathlib.Path:
    """The program of this version, taken out of the library the first time."""
    at = folder(version) / "nkp"
    if at.is_file():
        return at
    x = next((x for k in ("Program", "Bundle") for x in _files(s) if x.kind == k and x.version == version), None)
    if x is None:
        raise Refused(f"The program nkp {version} is not in the Software library: upload nkp_v{version}_linux_amd64.tar.gz, or the bundle without internet.")
    unpack(library.path(x), version, {})
    if not at.is_file():
        raise Refused(f"{x.name} holds no program nkp.")
    return at


def unpack(file: pathlib.Path, version: str, parts: dict[str, pathlib.Path], beat=lambda n: None) -> dict[str, pathlib.Path]:
    """Take the program and the asked parts out of a bundle, read once from its start to its end. Only plain files with the names above are taken.

    parts: {part: where to put it}. Gives those found.
    """
    home, found = folder(version), {}
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    want = {k: re.compile(r"(?:^|/)" + PARTS[k][2] + "$") for k in parts}
    keeps = {k: re.compile(r"^(?:\./)?(?:nkp-v[^/]+/)?(?:cli/)?" + v + "$") for k, v in KEEPS.items()}  # at its top: another nkp deeper is not the program
    try:
        with open(file, "rb") as raw, tarfile.open(fileobj=raw, mode="r|*") as t:
            for m in t:
                beat(raw.tell())
                if not m.isreg():
                    continue
                k = next((k for k, p in want.items() if p.search(m.name)), "")
                keep = "" if k else next((k for k, p in keeps.items() if p.search(m.name)), "")
                if not k and not keep:
                    continue
                to = parts[k] if k else home / keep
                tmp = to.with_name(to.name + ".part")
                with open(tmp, "wb") as out:
                    src = t.extractfile(m)
                    while piece := src.read(8 * 1024 * 1024):
                        out.write(piece)
                        beat(raw.tell())
                os.chmod(tmp, 0o500 if keep in ("nkp", "kubectl") else 0o400)
                os.replace(tmp, to)
                if k:
                    found[k] = to
    except (tarfile.TarError, EOFError, OSError) as e:
        raise Refused(f"The file could not be opened whole: {type(e).__name__}. {str(e)[:120]}") from None
    return found


def listed(bundle: pathlib.Path) -> list[str]:
    """Every image of a part, as name:tag, from its images.yaml. The name of the registry it came from is dropped, as when it is pushed."""
    with tarfile.open(bundle) as t:
        m = next((m for m in t if m.isreg() and m.name.lstrip("./") == "images.yaml"), None)
        if m is None or m.size > 20_000_000:
            raise Refused(f"{bundle.name} does not say which images it holds.")
        return names(t.extractfile(m).read())


def names(text: bytes | str) -> list[str]:
    """The images an images.yaml names."""
    try:
        d = yaml.safe_load(text)
    except yaml.YAMLError:
        raise Refused("The list of images of this bundle cannot be read.") from None
    out = []
    for reg in (d or {}).values():
        for name, tags in ((reg or {}).get("images") or {}).items():
            out += [f"{name}:{t}" for t in tags]
    return sorted(set(out))


def run(args: list[str], env: dict[str, str] | None = None, timeout: float = 120, tell=None, stop=lambda: False, hide: tuple[str, ...] = (), cwd: str = "") -> tuple[int, str]:
    """Run the program: (exit code, what it said, both ways together). tell(line) for each line. No shell; nothing of IT Factory's own environment goes with it."""
    with tempfile.TemporaryDirectory(prefix="nkp-") as home:
        full = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": home, "TMPDIR": home, "LANG": "C.UTF-8", "NO_COLOR": "1"} | (env or {})
        try:
            p = subprocess.Popen(args, env=full, cwd=cwd or home, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)  # noqa: S603  a program of the library, a list of arguments
        except PermissionError:
            raise Refused("The disk of the library does not let a program run (noexec): mount it without noexec.") from None
        except OSError as e:
            raise Refused(f"The program nkp does not start on this server: {e.strerror}.") from None
        end, kept, rest = time.monotonic() + timeout, [], b""
        sel = selectors.DefaultSelector()
        sel.register(p.stdout, selectors.EVENT_READ)
        why = ""
        try:
            while True:
                if stop() or time.monotonic() > end:
                    why = "Stopped, as asked." if stop() else f"It did not end within {int(timeout // 60) or 1} minutes."
                    p.terminate()
                    with contextlib.suppress(subprocess.TimeoutExpired):
                        p.wait(10)
                    p.kill()
                    break
                if not sel.select(0.5):
                    continue
                got = os.read(p.stdout.fileno(), 65536)
                if not got:
                    break
                *lines, rest = (rest + got).split(b"\n")
                for x in lines:
                    kept.append(clean(x, hide))
                    if tell:
                        tell(kept[-1])
            if rest:
                kept.append(clean(rest, hide))
            if why:
                raise Refused(why)
            return p.wait(30), "\n".join(kept)
        finally:
            sel.close()
            p.stdout.close()


def clean(line: bytes | str, hide: tuple[str, ...] = ()) -> str:
    """A line of the program, without its colours, and never with a password."""
    t = ANSI.sub("", line.decode(errors="replace") if isinstance(line, bytes) else line).rstrip()
    for h in hide:
        t = t.replace(h, "••••••") if h else t
    return t


_known: dict[tuple, set[str]] = {}


def options(prog: pathlib.Path, *words: str) -> set[str]:
    """The options a command of this program has: asked once of its --help."""
    k = (str(prog), prog.stat().st_mtime, words)
    if k not in _known:
        code, said = run([str(prog), *words, "--help"], timeout=60)
        got = set(OPTION.findall(said))
        if code or not got:
            raise Refused(f"This program has no command nkp {' '.join(words)}: {said.strip().splitlines()[-1][:200] if said.strip() else 'it says nothing'}")
        _known[k] = got
    return _known[k]


def line(prog: pathlib.Path, words: tuple[str, ...], opts: list[tuple]) -> list[str]:
    """The arguments of a command. opts: (option, value) or (option, value, False) for one that may be left out; True as a value: a switch.

    An option this version does not have stops here, by its name.
    """
    have, out, miss = options(prog, *words), [str(prog), *words], []
    for name, value, *needed in opts:
        if value in ("", None, False):
            continue
        if name not in have:
            if needed != [False]:
                miss.append(f"--{name}")
            continue
        out.append(f"--{name}" if value is True else f"--{name}={value}")
    if miss:
        raise Refused(
            f"This version of nkp has no option {', '.join(miss)} for {' '.join(words)}. Nothing was run. Send the --help of this command: IT Factory needs a correction."
        )
    return out


def shown(args: list[str], hide: tuple[str, ...] = ()) -> str:
    """The command, for a page: one option on each line, no password, no path of this server."""
    out = [" ".join(["nkp", *(a for a in args[1:] if not a.startswith("--"))])]
    out += [a if "=" not in a else f"{a.split('=', 1)[0]} {a.split('=', 1)[1]}" for a in args[1:] if a.startswith("--")]
    return clean(" \\\n  ".join(out), hide)


# ---------- the images of a version


def state(s) -> dict:
    """The load that runs, or the last one."""
    st = get_setting(s, KEY, {}) or {}
    if st.get("st") == "running" and (t := tasks.last(s, "images", st["id"])) is not None and t.state not in tasks.LIVE:
        st = {**st, "st": "failed", "why": st.get("why") or "IT Factory stopped during it. Load it again: only what is missing is sent."}
    return st


def check(c: Ctx, f: dict) -> dict:
    """What would be loaded, where, and what stops it (sample 2). Nothing is written but the small test image."""
    registry.need(c, "load")
    s, to, lines = c.s, str(f.get("to") or "own"), []

    def say(lv: str, t: str, more: str = "") -> None:
        lines.append({"lv": lv, "t": t, "more": more})

    x = next((x for x in _files(s) if x.id == f.get("file") and x.kind == "Bundle"), None)
    if x is None:
        raise Stop(400, "Choose the bundle: a file of the Software library, product Nutanix Kubernetes Platform, kind Bundle.")
    parts = [k for k in PARTS if k == "platform" or k in (f.get("parts") or [])]
    if not ready(x.version):
        say("bad", f"NKP {x.version}", "IT Factory writes with 2.19 and later")
    room, free, lib = 2 * x.size, library.disk()["free"], "Room on the disk of the library"
    here = to == "own" and registry.on()
    if here and registry.same_disk():  # the library and the registry share one disk: both are counted together
        here, room, lib = False, room + x.size * 1.1, "Room on the disk of the library and the registry"
    say("ok" if free > room else "bad", lib, f"{room / 1e9:.0f} GB needed during the load, {free / 1e9:.0f} GB free")
    if here:
        d = registry.disk()
        say("ok" if d["free"] > x.size * 1.1 else "bad", "Room on the disk of the registry", f"{x.size * 1.1 / 1e9:.0f} GB needed, {d['free'] / 1e9:.0f} GB free")
    try:
        why = registry.of(s, to, True).works()
        say("bad" if why else "ok", "The registry answers", why or "A small test image was written, read and removed")
    except Refused as e:
        say("bad", "The registry answers", str(e))
    was = (registry.versions(s).get(to) or {}).get(x.version)
    say("ok", "Not loaded yet" if not was else "Loaded already", f"Version {x.version} is not in this registry" if not was else "An image that is there already is not sent again")
    now_ = state(s)
    if now_.get("st") == "running":
        say("bad", "Another load runs", f"NKP {now_['v']}: wait for its end")
    from . import nkpbox

    box = nkpbox.pick(s, "", str(f.get("box") or ""))
    if box is not None:  # 2.7d
        wait = nkpbox.busy(box)
        say("look" if wait else "ok", f"Sent from {box.name}", f"It is busy now: {box.job_title}" if wait else "A machine for nkp reads the bundle from this library over HTTPS, and sends the images")
    elif f.get("box"):
        say("bad", "The machine for nkp", "It is not ready any more")
    ok = not any(y["lv"] == "bad" for y in lines)
    return {"box": box.id if box else "", "v": x.version, "name": x.name, "size": x.size, "parts": parts, "lines": lines, "ok": ok, "where": registry.label(s, to)}


def load(c: Ctx, f: dict) -> str:
    """Load it: a task that goes on when the page is closed."""
    got = check(c, f)
    if not got["ok"]:
        raise Stop(409, "; ".join(f"{x['t']}: {x['more']}" for x in got["lines"] if x["lv"] == "bad"))
    s = c.s
    to = str(f.get("to") or "own")
    tid = tasks.begin(s, "images", "", f"NKP {got['v']} to the registry", by=c.me, by_name=c.name, steps=len(STEPS))
    s.flush()
    from .tables import Task

    s.get(Task, tid).ref = tid
    put_setting(
        s,
        KEY,
        {
            "id": tid,
            "v": got["v"],
            "to": to,
            "where": got["where"],
            "file": f["file"],
            "parts": got["parts"],
            "box": got["box"],
            "gone": bool(f.get("gone")),
            "st": "running",
            "at": now().isoformat(timespec="seconds"),
            "end": "",
            "by": c.me,
            "name": c.name,
            "why": "",
            "lines": [],
            "n": 0,
            "all": 0,
            "steps": [{"t": t, "st": "", "say": "", "sec": None} for t in STEPS],
        },
    )
    c.audit("NKP images loading", f"NKP {got['v']}", f"{got['name']} to {got['where']}: {', '.join(PARTS[k][0] for k in got['parts'])}")
    s.commit()
    if INLINE:
        _load(tid)
    else:
        threading.Thread(target=_load, args=(tid,), daemon=True).start()
    return tid


def stop(c: Ctx) -> None:
    """Stop the load: what was sent stays, and is not sent again."""
    registry.need(c, "load")
    st = state(c.s)
    t = tasks.live(c.s, "images", st.get("id", "-"))
    if st.get("st") != "running" or t is None:
        raise Stop(409, "Nothing is being loaded.")
    t.stop = True
    c.audit("NKP images: stop asked", f"NKP {st['v']}")


class _Load:
    """What a load says of itself, kept in its setting: written every two seconds at most."""

    def __init__(self, tid: str):
        self.work, self.last, self.t0 = tasks.Work(tid), 0.0, time.monotonic()
        with db.session() as s:
            self.st = get_setting(s, KEY, {})
        self.i = -1

    def save(self, force: bool = False) -> None:
        if force or time.monotonic() - self.last > 2:
            with db.session() as s:
                if (get_setting(s, KEY, {}) or {}).get("id") == self.st["id"]:
                    put_setting(s, KEY, self.st)
                    s.commit()
            self.work.beat()
            self.last = time.monotonic()

    def halted(self) -> bool:
        """Whether someone pressed Stop. Says too that the load is alive."""
        self.work.beat()
        return self.work.stop or self.work.lost

    def step(self, i: int) -> None:
        self.done()
        self.i, self.t0 = i, time.monotonic()
        self.st["steps"][i]["st"] = "run"
        if self.work.step(STEPS[i], i + 1):
            raise Refused("Stopped, as asked.")
        self.save(True)

    def done(self) -> None:
        if self.i >= 0:
            self.st["steps"][self.i] |= {"st": "ok", "sec": round(time.monotonic() - self.t0)}

    def say(self, text: str) -> None:
        self.st["steps"][self.i]["say"] = text
        self.save()

    def line(self, text: str) -> None:
        if text.strip():
            self.st["lines"] = (self.st["lines"] + [f"{dt.datetime.now():%H:%M:%S}  {re.sub(r'^[0-9-]{10} [0-9:]{8} (INF|WRN|ERR) *', '', text)[:240]}"])[-60:]


def _load(tid: str) -> None:
    j = _Load(tid)
    st, v = j.st, j.st["v"]
    work = folder() / f"load-{tid[:12]}"
    try:
        with db.session() as s:
            x = s.get(LibraryFile, st["file"])
            file, size, by = library.path(x), x.size, st["by"]
        work.mkdir(mode=0o700, parents=True, exist_ok=True)
        if st.get("box"):
            return _finish(j, st, v, by, *_by_box(j, st, v, size))
        j.step(0)

        def reading(at: int) -> None:
            if j.halted():
                raise Refused("Stopped, as asked.")
            j.say(f"{100 * at // max(1, size)} % read")

        found = unpack(file, v, {k: work / f"{k}.tar" for k in st["parts"]}, reading)
        miss = [PARTS[k][0] for k in st["parts"] if k not in found]
        if miss:
            raise Refused(f"The bundle does not hold: {', '.join(miss)}.")
        images = {k: listed(p) for k, p in found.items()}
        st["all"] = sum(len(i) for i in images.values())
        j.say(f"{len(found)} part{'s' if len(found) > 1 else ''}, {st['all']} images")
        j.step(1)
        with db.session() as s:
            prog = program(s, v)
        with contextlib.ExitStack() as after:
            if st["to"] == "own":
                user, pw = after.enter_context(registry.once())
                with db.session() as s:
                    r = registry.own(s, True)
                    ca = registry.ca_pem(s)
            else:
                with db.session() as s:
                    r = registry.other(s, st["to"], True)
                    ca = r.cas
                user, pw = r.auth
            (work / "ca.pem").write_text(ca)
            gone = 0
            for k, p in found.items():

                def tell(x: str, k=k, gone=gone) -> None:
                    m = SENT.search(x)
                    if m:
                        st["n"] = gone + int(m.group(1))
                        j.work.count(st["n"], st["all"])
                        j.st["steps"][1]["say"] = f"{PARTS[k][0]}: {m.group(1)} of {m.group(2)} images"
                    j.line(x)
                    j.save()

                args = line(
                    prog,
                    ("push", "bundle"),
                    [
                        ("bundle", str(p)),
                        ("to-registry", r.url + (f"/{r.base}" if r.base else "")),
                        ("to-registry-username", user),
                        ("to-registry-password", pw),
                        ("to-registry-ca-cert-file", str(work / "ca.pem") if ca.strip() else ""),
                        ("on-existing-tag", "skip", False),
                        ("image-push-concurrency", "4", False),
                    ],
                )
                code, said = run(args, timeout=4 * 3600, tell=tell, stop=j.halted, hide=(pw,), cwd=str(work))
                if code:
                    raise Refused(f"nkp push bundle stopped on {PARTS[k][0]}: {next((x.strip() for x in reversed(said.splitlines()) if x.strip()), 'it said nothing')[-300:]}")
                gone += len(images[k])
                st["n"] = gone
        _finish(j, st, v, by, images, r, sum(p.stat().st_size for p in found.values()))
    except Exception as e:  # noqa: BLE001  the page always gets an end
        _failed(j, st, e)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _finish(j: "_Load", st: dict, v: str, by: str, images: dict[str, list[str]], r, total: int) -> None:
    """Every image is read again in the registry, then the version is kept as loaded."""
    if True:
        j.say(f"{st['all']} images sent, or there already")
        j.step(2)
        lost, n = [], 0
        for xs in images.values():
            for i in xs:
                if j.halted():
                    raise Refused("Stopped, as asked.")
                name, _, tag = i.rpartition(":")
                if not r.has(name, tag):
                    lost.append(i)
                n += 1
                j.say(f"{n} of {st['all']} images")
        with db.session() as s:
            registry.keep_version(s, st["to"], v, {"images": images, "size": total, "at": now().isoformat(timespec="minutes"), "by": by, "name": st["name"], "ok": not lost})
            if lost:
                record(s, by, "", "NKP images not complete", f"NKP {v}", f"{len(lost)} missing: {', '.join(lost[:5])}")
            else:
                record(s, by, "", "NKP images loaded", f"NKP {v}", f"{st['all']} images in {st['where']}, each read again")
                if st["gone"] and (x := s.get(LibraryFile, st["file"])) is not None:
                    library.remove(s, x)
                    record(s, by, "", "Library file deleted", x.name, "After its images went to the registry. The program nkp and the bootstrap image stay")
            s.commit()
        if lost:
            raise Refused(f"{len(lost)} images are not in the registry, such as {lost[0]}. Load it again: only what is missing is sent.")
        j.say(f"{st['all']} images, all there")
        j.done()
        st |= {"st": "done", "end": now().isoformat(timespec="seconds")}
        j.save(True)
        j.work.end("done", f"NKP {v}: {st['all']} images in {st['where']}")


def _failed(j: "_Load", st: dict, e: Exception) -> None:
    if True:
        if not isinstance(e, Refused):
            log.exception("The images of NKP")
        why = str(e) if isinstance(e, Refused) else f"It stopped: {type(e).__name__}."
        if j.i >= 0:
            st["steps"][j.i] |= {"st": "bad", "sec": round(time.monotonic() - j.t0)}
        halted = "as asked" in why
        st |= {"st": "stopped" if halted else "failed", "why": why, "end": now().isoformat(timespec="seconds")}
        j.save(True)
        j.work.end("stopped" if halted else "failed", why)


class _By:
    """Who asked, for a link of the library made by a load."""

    def __init__(self, s, me: str):
        self.s, self.me = s, me


def _by_box(j: "_Load", st: dict, v: str, size: int) -> tuple[dict[str, list[str]], object, int]:
    """2.7d: a machine for nkp reads the bundle from the library over HTTPS and sends its images. Gives (the images by part, the registry, the size)."""
    from . import libimages, nkpbox
    from .tables import NkpMachine

    j.step(0)
    with contextlib.ExitStack() as after:
        with db.session() as s:
            m = s.get(NkpMachine, st["box"])
            if m is None:
                raise Refused("The machine for nkp was taken away from the list.")
            nkpbox.ensure(s, m, v)
            token, _ = library.link(_By(s, st["by"]), s.get(LibraryFile, st["file"]), 12)
            link_ca = registry.ca_pem(s)
            if st["to"] == "own":
                user, pw = after.enter_context(registry.once())
                r, ca = registry.own(s, True), link_ca
            else:
                r = registry.other(s, st["to"], True)
                ca, (user, pw) = r.cas, r.auth
            job = {
                "version": v,
                "url": f"{libimages.base()}/library/f/{token}",
                "ca": link_ca,
                "parts": {k: r"(?:^|/)" + PARTS[k][2] + "$" for k in st["parts"]},
                "registry": {"url": r.url + (f"/{r.base}" if r.base else ""), "user": user, "password": pw, "ca": ca},
            }
            jid = nkpbox.start(s, m, "push", job, f"NKP {v} to the registry")
            s.commit()
            s.expunge(m)
        seen, part, gone, quiet, got = 0, "", 0, 0.0, {}
        try:
            while True:
                if j.halted():
                    with contextlib.suppress(Refused):
                        nkpbox.call(m, f"stop {jid}")
                    raise Refused("Stopped, as asked.")
                try:
                    now_ = nkpbox.status(m, jid, seen)
                    quiet = 0.0
                except Refused as e:
                    quiet = quiet or time.monotonic()
                    if time.monotonic() - quiet > 900:
                        raise Refused(f"{m.name} has not answered for 15 minutes: {str(e)[:160]}. The load may go on there: look at the machine.") from None
                    time.sleep(PAUSE)
                    continue
                for x in now_["lines"]:
                    x = clean(x, (pw,))
                    if x == "STEP 2":
                        j.say("The parts are on the machine")
                        j.step(1)
                    elif x.startswith("PART "):
                        gone, part = gone + got.get(part, 0), x[5:]
                    elif (hit := SENT.search(x)) is not None:
                        got[part] = int(hit.group(2))
                        st["n"], st["all"] = gone + int(hit.group(1)), max(st["all"], gone + int(hit.group(2)))
                        j.work.count(st["n"], st["all"])
                        j.st["steps"][1]["say"] = f"{PARTS.get(part, (part,))[0]}: {hit.group(1)} of {hit.group(2)} images"
                        j.line(x)
                    elif not x.startswith(("STEP ", "STEPS ", "KIND ")):
                        if j.i == 0:
                            j.say(x[:120])
                        j.line(x)
                seen = now_["n"]
                j.save()
                if now_["st"] == "done":
                    break
                if now_["st"] != "running":
                    raise Refused(now_["why"] or f"{m.name} does not know this load any more.")
                with db.session() as s:
                    nkpbox.beat(s, m.id, jid)
                    s.commit()
                time.sleep(PAUSE)
            images = {k: names(text) for k, text in nkpbox.result(m, jid)["images"].items()}
        except Exception as e:
            with db.session() as s:
                nkpbox.free(s, m.id, jid, str(e)[:200] if isinstance(e, Refused) else type(e).__name__, False)
                s.commit()
            raise
        with db.session() as s:
            nkpbox.free(s, m.id, jid, f"{sum(len(i) for i in images.values())} images sent")
            s.commit()
    st["all"] = st["n"] = sum(len(i) for i in images.values())
    return images, r, size
