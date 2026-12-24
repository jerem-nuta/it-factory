"""2.7e: files brought to the server with scp, taken into the Software library.

Jerem, 23 December 2026, 20:38: "i can grab a file which authorize the download using scp and upload it". A file too big for a browser, or that
a person already has on a jump host, is copied into the folder `inbox` of the library (on the server: LIBRARY_DIR/inbox). The page lists what is
there; the person says what it is and pastes the SHA-256 that its vendor gives; IT Factory moves it into the library and compares, as for an
upload (library.finish). A file whose SHA-256 differs is removed, as an upload is. Nothing is read from a file before that, and none is run.
"""

import contextlib
import os
import time

from . import library
from .core import Ctx, Stop

INBOX = "inbox"
QUIET = 30  # seconds without a change before a file is taken: scp may still be writing it


def folder():
    """Where scp puts the files: made at the first look, and open to the users of the server (sticky, as /tmp)."""
    d = library.folder() / INBOX
    if not d.is_dir():
        d.mkdir(mode=0o700, exist_ok=True)
        with contextlib.suppress(OSError):
            d.chmod(0o1777)
    return d


def _files():
    out = []
    with os.scandir(folder()) as it:
        for e in it:
            if e.name.startswith(".") or not e.is_file(follow_symlinks=False):
                continue
            st = e.stat(follow_symlinks=False)
            out.append((e.name, st.st_size, st.st_mtime))
    return sorted(out)


def rows(c: Ctx) -> dict:
    """The page: each file of the inbox, what its name says, and whether it can be taken."""
    library.boss(c)
    now_ = time.time()
    out = []
    for name, size, at in _files()[:200]:
        ok = bool(library.NAME.match(name))
        why = "" if ok else "Its name has a space or a character that is refused: rename it on the server."
        if ok and not size:
            why = "It is empty."
        elif ok and now_ - at < QUIET:
            why = "It is still being copied: look again in a moment."
        out.append({"name": name, "size": size, "why": why} | (library.guess(name) if ok else {}))
    return {"rows": out, "folder": f"{INBOX}/", "host": "LIBRARY_DIR/inbox"}


def take(c: Ctx, f: dict) -> str:
    """Move one file of the inbox into the library and compare its SHA-256. Gives the task."""
    library.boss(c)
    name = str(f.get("name") or "")
    if not library.NAME.match(name):
        raise Stop(400, "Choose a file of the inbox.")
    p = folder() / name
    if p.is_symlink() or not p.is_file() or p.resolve().parent != folder().resolve():
        raise Stop(404, f"{name} is not in the inbox any more.")
    st = p.stat()
    if time.time() - st.st_mtime < QUIET:
        raise Stop(409, f"{name} is still being copied: wait for the end of scp, then take it.")
    form = {k: f.get(k) for k in ("product", "version", "kind", "platform", "release", "patch", "sha")}
    x = library.begin(c, form | {"name": name, "size": st.st_size, "sum": "typed by hand, file brought with scp"})
    try:
        os.replace(p, library.path(x))
    except OSError as e:
        raise Stop(500, f"{name} could not be moved into the library: {type(e).__name__}. The inbox must be on the disk of the library.") from None
    with contextlib.suppress(OSError):  # a file of another user of the server: its owner stays, IT Factory only needs to read it
        library.path(x).chmod(0o600)
    x.way = "inbox"
    x.meta = x.meta | {"have": list(range(library.parts(st.st_size)))}
    c.audit("Library file taken from the inbox", name, f"{library.PRODUCTS[x.product]['label']} {x.version}, {st.st_size / 1e9:.2f} GB")
    c.s.flush()
    return library.finish(c, x.id)
