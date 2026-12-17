"""2.4b: the keeper of a read-only server: the vault key in a process of its own (layer 5 of the protection agreed 17 December).

It runs in a container with no network and no disk (`python -m itfactory keeper`), its memory locked and never dumped. IT Factory,
in the next container, talks to it over a Unix socket in memory: it loads the vault key once the server is opened, then asks
for one vault value at a time, for a named person. The keeper writes each opening on its standard output, which the host's
journal keeps and forwards to syslog, and keeps the limits: 30 values a person and 200 for the server in an hour; past the
server's limit, or at the end of the opening (12 hours), it forgets the key and the vault closes.

Requests and answers are one line of JSON each:
    {"op": "load", "key": base64, "until": ISO time}   -> {"ok": true}
    {"op": "open", "who": name, "place": text, "blob": base64}   -> {"value": base64} | {"error": text, "closed": bool}
    {"op": "status"}   -> {"open": bool, "left": seconds, "reason": text, "opened": n}
    {"op": "close", "why": text}   -> {"ok": true}
"""

import base64
import ctypes
import datetime as dt
import json
import os
import socket
import sys
import threading
import time

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PER_PERSON, PER_SERVER, HOUR = 30, 200, 3600
VAULT = b"\x02"


def _harden() -> None:
    """Memory locked (never in swap) and the process not dumpable (no core file, no ptrace by others)."""
    try:
        libc = ctypes.CDLL("libc.so.6", use_errno=True)
        libc.mlockall(1 | 2)  # MCL_CURRENT | MCL_FUTURE
        libc.prctl(4, 0, 0, 0, 0)  # PR_SET_DUMPABLE 0
    except OSError:
        pass


class Keeper:
    """What the keeper holds: the vault key, until when, and the openings of the last hour."""

    def __init__(self, say=None):
        self._aes: AESGCM | None = None
        self.vault_id = b""
        self.until = 0.0
        self.reason = "not opened yet"
        self.opened: list[tuple[float, str]] = []
        self.lock = threading.Lock()
        self.say = say or (lambda line: print(line, flush=True))

    def load(self, key: bytes, until: str) -> dict:
        """The vault key, sent once by IT Factory when the server is opened."""
        from .crypto import vault_id
        with self.lock:
            self._aes, self.vault_id = AESGCM(key), vault_id(key)
            self.until = dt.datetime.fromisoformat(until).timestamp()
            self.reason, self.opened = "", []
        self.say(f"it-factory-keeper: vault opened until {until}")
        return {"ok": True}

    def close(self, why: str) -> dict:
        """Forget the key."""
        with self.lock:
            was = self._aes is not None
            self._aes, self.vault_id, self.until, self.reason = None, b"", 0.0, why
        if was:
            self.say(f"it-factory-keeper: vault closed: {why}")
        return {"ok": True}

    def left(self) -> int:
        """Seconds until the vault closes by itself; 0 when it is closed."""
        if self._aes is None:
            return 0
        n = int(self.until - time.time())
        if n <= 0:
            self.close("closed at " + time.strftime("%H:%M", time.localtime(self.until)))
            return 0
        return n

    def status(self, who: str = "") -> dict:
        """Open or not, seconds left, why it closed, openings in the last hour (all, and this person's)."""
        left = self.left()
        hour = time.time() - HOUR
        return {"open": left > 0, "left": left, "reason": self.reason, "opened": sum(1 for t, _ in self.opened if t > hour),
                "mine": sum(1 for t, w in self.opened if t > hour and w == who) if who else 0}

    def open(self, who: str, place: str, blob: bytes) -> dict:
        """One vault value, for a named person, within the limits."""
        if not who:
            return {"error": "Nobody named: the keeper opens a value for a person only.", "closed": False}
        if self.left() <= 0:
            return {"error": "The vault of this read-only server is closed: " + (self.reason or "it was not opened") + ".", "closed": True}
        now = time.time()
        with self.lock:
            self.opened = [(t, w) for t, w in self.opened if t > now - HOUR]
            mine = sum(1 for _, w in self.opened if w == who)
            full = len(self.opened) >= PER_SERVER
            if not full and mine < PER_PERSON:
                self.opened.append((now, who))
        if full:
            self.close(f"{PER_SERVER + 1} secrets in an hour ({PER_SERVER} at most)")
            return {"error": f"The vault closed: {PER_SERVER} passwords were opened on this server in an hour. A maintenance admin opens it again.", "closed": True}
        if mine >= PER_PERSON:
            self.say(f"it-factory-keeper: refused for {who}: {PER_PERSON} values in an hour")
            return {"error": f"{PER_PERSON} passwords opened by you in the last hour: the limit of a read-only server. Wait, or use the primary.", "closed": False}
        if blob[:1] != VAULT or blob[1:5] != self.vault_id:
            return {"error": "This value was not sealed with the vault key this server holds.", "closed": False}
        try:
            value = self._aes.decrypt(blob[5:17], blob[17:], place.encode())
        except InvalidTag:
            return {"error": "This value cannot be opened: it was changed or moved.", "closed": False}
        self.say(f"it-factory-keeper: opened {place.split(':')[0]} for {who}")
        return {"value": base64.b64encode(value).decode()}

    def answer(self, line: bytes) -> dict:
        """One request, one answer."""
        try:
            q = json.loads(line)
            op = q.get("op")
            if op == "load":
                return self.load(base64.b64decode(q["key"]), q["until"])
            if op == "open":
                return self.open(str(q.get("who", ""))[:320], str(q.get("place", ""))[:200], base64.b64decode(q["blob"]))
            if op == "status":
                return self.status(str(q.get("who", ""))[:320])
            if op == "close":
                return self.close(str(q.get("why", "closed by IT Factory"))[:200])
        except (ValueError, KeyError, TypeError) as e:
            return {"error": f"A request the keeper does not understand: {type(e).__name__}.", "closed": False}
        return {"error": "Unknown request.", "closed": False}


def serve(path: str, keeper: Keeper | None = None) -> None:
    """Answer on the Unix socket at path, one connection at a time per thread. Runs until the process stops."""
    _harden()
    keeper = keeper or Keeper()
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(path)
    os.chmod(path, 0o660)
    srv.listen(8)

    def one(conn: socket.socket) -> None:
        with conn, conn.makefile("rwb") as f:
            for line in f:
                f.write(json.dumps(keeper.answer(line)).encode() + b"\n")
                f.flush()
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=one, args=(conn,), daemon=True).start()


class Client:
    """IT Factory's side: what crypto.Box calls on a read-only server to open a vault value (crypto.Box.keeper)."""

    def __init__(self, path: str, timeout: float = 5):
        self.path, self.timeout = path, timeout

    def ask(self, q: dict) -> dict:
        """One request to the keeper."""
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(self.timeout)
            s.connect(self.path)
            with s.makefile("rwb") as f:
                f.write(json.dumps(q).encode() + b"\n")
                f.flush()
                return json.loads(f.readline())

    def open(self, blob: bytes, place: str, who: str) -> bytes:
        """A vault value, or crypto.KeyProblem with the keeper's words."""
        from .crypto import KeyProblem
        try:
            r = self.ask({"op": "open", "who": who, "place": place, "blob": base64.b64encode(bytes(blob)).decode()})
        except OSError:
            raise KeyProblem("The keeper of this read-only server does not answer: no password can be opened here.") from None
        if "error" in r:
            raise KeyProblem(r["error"])
        return base64.b64decode(r["value"])


def main() -> None:
    """Run as python -m itfactory keeper, on its socket path."""
    from . import config
    path = sys.argv[2] if len(sys.argv) > 2 else config.KEEPER_SOCKET
    print(f"it-factory-keeper: listening on {path}", flush=True)
    serve(path)
