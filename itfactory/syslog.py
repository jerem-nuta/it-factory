"""Activity sent to a syslog server or SIEM (RFC 5424), over TLS (RFC 5425), TCP (RFC 6587, octet counting) or UDP.

Lines leave from a thread of their own, so nobody waits for the syslog server. When it cannot be reached, lines
wait in memory (up to WAITING_MAX) and leave when it is back; past that, the oldest are dropped and counted.
"""

import collections
import os
import re
import socket
import ssl
import tempfile
import threading
import time

from . import config, db, web

WAITING_MAX = 10_000
FACILITIES = {"user": 1, "daemon": 3, "auth": 4, "authpriv": 10, **{f"local{i}": 16 + i for i in range(8)}}
PORTS = {"tls": 6514, "tcp": 514, "udp": 514}
SIGNIN = {"Signed in", "Signed out", "Sign-in refused", "Emergency sign-in", "Directory not available",
          "Phone code turned on", "Phone code changed", "Phone code turned off", "Phone code reset", "New recovery codes"}
SEVERITY = {"Emergency sign-in": 1, "Directory not available": 3, "Sign-in refused": 4, "Syslog test": 6,
            "Critical alert": 2, "Warning alert": 4, "Alert over": 6}  # 2.7c: live monitoring
HOST_RE = re.compile(r"^(?=.{1,253}$)[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$|^\d{1,3}(\.\d{1,3}){3}$|^[0-9a-f:]+$", re.I)
DEFAULT = {"on": False, "host": "", "port": 6514, "proto": "tls", "fac": "local0", "what": "all", "cc": False, "cert": ""}
PEN = "32473"  # the private enterprise number that RFC 5612 sets aside for examples and documentation


def _escape(value: str, most: int = 1000) -> str:
    value = re.sub(r"[\r\n\t]+", " ", str(value))[:most]
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("]", "\\]")


def line(conf: dict, at, who: str, ip: str, action: str, target: str = "", detail: str = "") -> bytes:
    """One line, RFC 5424. The structured data has each field apart; the message reads as a sentence."""
    pri = FACILITIES.get(conf.get("fac"), 16) * 8 + SEVERITY.get(action, 5)
    stamp = at.astimezone().isoformat(timespec="milliseconds")
    pairs = [("who", who), ("ip", ip), ("action", action), ("target", target), ("detail", detail)]
    data = f"[itfactory@{PEN} " + " ".join(f'{k}="{_escape(v)}"' for k, v in pairs if v) + "]"
    words = re.sub(r"[\r\n]+", " ", action + (f": {target}" if target else "") + (f" by {who}" if who else "") + (f" from {ip}" if ip else ""))
    kind = "signin" if action in SIGNIN else "activity"
    text = f"<{pri}>1 {stamp} {(config.HOST or '-')[:255]} itfactory - {kind} {data} {words}"
    return text.encode("utf-8")[: 2048 if conf.get("proto") == "udp" else 16384]


def check(conf: dict) -> str:
    """What is wrong with these settings, in words, or an empty string."""
    if not conf.get("on"):
        return ""
    host = str(conf.get("host", "")).strip()
    if not host or not HOST_RE.match(host):
        return "Enter a server name or address, such as siem.example.com."
    if not isinstance(conf.get("port"), int) or not 1 <= conf["port"] <= 65535:
        return "Use a port from 1 to 65535."
    if conf.get("proto") not in PORTS:
        return "Choose TLS, TCP or UDP."
    if conf.get("fac") not in FACILITIES:
        return "Choose a facility."
    if conf.get("what") not in ("all", "signin"):
        return "Choose what to send."
    return ""


class Link:
    """One connection to the syslog server."""

    def __init__(self, conf: dict, key: str, cas: str, timeout: float = 5):
        self.conf, self.udp = conf, conf["proto"] == "udp"
        host, port = conf["host"], conf["port"]
        if self.udp:
            info = socket.getaddrinfo(host, port, type=socket.SOCK_DGRAM)[0]
            self.sock = socket.socket(info[0], socket.SOCK_DGRAM)
            self.sock.connect(info[4])
            return
        raw = socket.create_connection((host, port), timeout=timeout)
        if conf["proto"] == "tls":
            try:
                ctx = web.tls(cas)
                if conf.get("cc") and conf.get("cert") and key:
                    # The ssl module only reads a client key from a file: one in /tmp (memory), gone at once.
                    fd, path = tempfile.mkstemp(dir="/tmp", suffix=".pem")
                    try:
                        os.write(fd, (conf["cert"].strip() + "\n" + key.strip() + "\n").encode())
                        os.close(fd)
                        ctx.load_cert_chain(path)
                    finally:
                        os.unlink(path)
                raw = ctx.wrap_socket(raw, server_hostname=host)
            except BaseException:
                raw.close()
                raise
        self.sock = raw

    def send(self, data: bytes) -> None:
        if self.udp:
            self.sock.send(data)
        else:
            self.sock.sendall(str(len(data)).encode() + b" " + data)

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


def explain(e: BaseException, where: str) -> str:
    if isinstance(e, ssl.SSLCertVerificationError):
        return f"{where} answered, but its certificate is not trusted ({e.verify_message}). Add its CA in Certificates, or use a certificate from a public CA."
    if isinstance(e, ssl.SSLError):
        return f"{where} answered, but the TLS handshake failed ({e.reason or e}). Check that it speaks TLS on this port, and if it asks for a client certificate."
    if isinstance(e, socket.gaierror):
        return f"{where.rpartition(':')[0]} is not a name that the DNS knows."
    if isinstance(e, ConnectionRefusedError):
        return f"Could not reach {where}: connection refused. Check the address, the port, and that the firewall lets IT Factory out."
    if isinstance(e, (TimeoutError, socket.timeout)):
        return f"{where} did not answer within 5 seconds. Check the address, the port, and that the firewall lets IT Factory out."
    return f"Could not send to {where}: {e}"


def test(conf: dict, key: str, cas: str) -> tuple[bool, str]:
    """Send one test line now, with these settings (saved or not)."""
    from .tables import now
    where = f"{conf['host']}:{conf['port']}"
    started = time.monotonic()
    try:
        link = Link(conf, key, cas)
        try:
            link.send(line(conf, now(), "", "", "Syslog test", "", "IT Factory test message"))
        finally:
            link.close()
    except (OSError, ValueError) as e:
        return False, explain(e, where)
    ms = round((time.monotonic() - started) * 1000)
    if conf["proto"] == "udp":
        return True, f"Test message sent to {where} over UDP. UDP never answers: look for \"IT Factory test message\" on the server."
    return True, f"Test message delivered to {where} over {conf['proto'].upper()} in {ms} ms. Look for \"IT Factory test message\" on the server."


class Sender:
    def __init__(self):
        self.lock = threading.Condition()
        self.waiting: collections.deque = collections.deque()
        self.sent = self.dropped = 0
        self.up: bool | None = None  # None: nothing tried yet
        self.problem, self.problem_at = "", None
        self.conf: dict | None = None  # read from the database when first needed, and again after each save
        self.key = self.cas = ""
        self.thread: threading.Thread | None = None

    def load(self) -> None:
        from .core import get_setting, secret_setting
        with db.session() as s:
            conf = get_setting(s, "syslog", DEFAULT)
            key = secret_setting(s, "syslog") if conf.get("cc") else ""
            cas = web.published_cas(s)
        with self.lock:
            self.conf, self.key, self.cas = conf, key, cas
            self.lock.notify_all()

    def reload(self) -> None:
        self.conf = None
        self.load()
        with self.lock:
            if not self.conf.get("on"):
                self.waiting.clear()
            self.up, self.problem = None, ""

    def add(self, lines: list) -> None:
        if self.conf is None:
            try:
                self.load()
            except Exception:  # noqa: BLE001  no database, no key: no syslog, and the sign-in goes on
                return
        conf = self.conf
        if not conf or not conf.get("on"):
            return
        with self.lock:
            for at, who, ip, action, target, detail in lines:
                if conf.get("what") == "signin" and action not in SIGNIN:
                    continue
                if len(self.waiting) >= WAITING_MAX:
                    self.waiting.popleft()
                    self.dropped += 1
                self.waiting.append(line(conf, at, who, ip, action, target, detail))
            self.lock.notify_all()
            if self.thread is None or not self.thread.is_alive():
                self.thread = threading.Thread(target=self._run, name="syslog", daemon=True)
                self.thread.start()

    def _run(self) -> None:
        link, pause = None, 1.0
        while True:
            with self.lock:
                while not self.waiting:
                    if link is not None:
                        self.lock.wait(30)
                        if not self.waiting:  # quiet: let the connection go, a new one opens for the next line
                            link.close()
                            link = None
                        continue
                    self.lock.wait()
                conf, key, cas, data = self.conf, self.key, self.cas, self.waiting[0]
            if not conf or not conf.get("on"):
                with self.lock:
                    self.waiting.clear()
                continue
            try:
                if link is None or link.conf is not conf:
                    if link is not None:
                        link.close()
                    link = Link(conf, key, cas)
                link.send(data)
            except (OSError, ValueError) as e:
                if link is not None:
                    link.close()
                link = None
                with self.lock:
                    from .tables import now
                    self.up, self.problem, self.problem_at = False, explain(e, f"{conf['host']}:{conf['port']}"), now()
                time.sleep(pause)
                pause = min(pause * 2, 60)
                continue
            pause = 1.0
            with self.lock:
                if self.waiting and self.waiting[0] is data:
                    self.waiting.popleft()
                self.sent += 1
                self.up = True

    def status(self) -> dict:
        with self.lock:
            return {"sent": self.sent, "waiting": len(self.waiting), "dropped": self.dropped, "up": self.up,
                    "problem": self.problem, "problemAt": self.problem_at.isoformat() if self.problem_at else ""}


sender = Sender()


def send_now(who: str, ip: str, action: str, target: str = "", detail: str = "") -> bool:
    """2.4b: one line sent at once, and waited for: a password shown on a read-only server. False when syslog is off or cannot take it.

    Over TLS or TCP the line is in the hands of the syslog server when this returns True; over UDP nothing answers, so True
    means only that it left (DEPLOYMENT: use TLS for a read-only server).
    """
    from .tables import now
    if sender.conf is None:
        try:
            sender.load()
        except Exception:  # noqa: BLE001  no database, no key: no syslog, so no password
            return False
    conf = sender.conf
    if not conf or not conf.get("on"):
        return False
    try:
        link = Link(conf, sender.key, sender.cas)
        try:
            link.send(line(conf, now(), who, ip, action, target, detail))
        finally:
            link.close()
    except (OSError, ValueError):
        return False
    return True

