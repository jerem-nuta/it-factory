"""Flow logs (2.2): the receiver of the hit logs of Flow Network Security. It runs alone: python -m itfactory flows.

Prism Central sends the hit logs of its security policies over syslog to the container it-factory-flows: TCP (each
message with its length first, RFC 6587 octet counting, or one message a line) or UDP (one message a packet).

Only the Prism Central addresses of the setting "flows" are read. Docker publishes the port itself, past firewalld,
so this list is the check: lines from any other address are dropped and counted. Each line is read for its source,
destination, port, protocol, action and policy, counted, and forgotten. Each minute the totals go to the database:
flow_hour (by hour and pair of addresses, the detail of each VM, kept "vm" days) and flow_day (by day, kept "day"
days). A line that cannot be read is counted; the last five, cut to 300 characters, are kept in the setting
flows_status:<server>, replaced each minute, so that the reader can be fixed. Nothing else of a line is kept.

2.3: each server has its own receiver and its own status (flows_status:<server>); the pages add them up
(statuses, merged). Only the server that holds the moving address receives, but a receiver that just lost it may
still report its last minute: nothing is lost by writing each one apart.

The receiver reads and writes the database and nothing else: it has no master key and opens no secret.
"""

import asyncio
import datetime as dt
import ipaddress
import json
import logging
import os
import re
import time
from collections import Counter, deque

from sqlalchemy import text

from . import db

log = logging.getLogger("itfactory.flows")
PORT = int(os.environ.get("ITFACTORY_FLOWS_PORT", "5514"))
HEARTBEAT = os.environ.get("ITFACTORY_FLOWS_HEARTBEAT", "/tmp/flows-alive")  # noqa: S108  /tmp is the container's own tmpfs
DEFAULTS = {"on": True, "tcp": True, "udp": True, "allow": [], "vm": 14, "day": 90,
            "keep": False,  # 2.3: the senders follow the Prism Centrals of Components
            "fw": False}  # 2.3: also dropped in each server's firewall (then refused senders are no longer seen)
MAX_REFUSED = 64  # refused senders listed one by one; past that, counted in "others" only
MAX_KEYS = 100_000  # different totals in one minute; past that, lines are folded into one "other" total
MAX_LINE = 16_384
MAX_BUFFER = 1 << 20
SAMPLE = 300

ALIASES = {
    "src": ("src", "src_ip", "srcip", "source_ip", "sourceip", "srcaddr", "src_addr", "source_address", "sourceaddress"),
    "dst": ("dst", "dst_ip", "dstip", "dest_ip", "destip", "destination_ip", "destinationip", "dstaddr", "dst_addr", "destination_address"),
    "port": ("dport", "dst_port", "dstport", "dest_port", "destport", "destination_port", "destinationport", "dpt"),
    "proto": ("proto", "protocol", "ip_protocol", "ipprotocol"),
    "action": ("action", "verdict", "decision", "result"),
    "policy": ("policy", "policy_name", "policyname", "rule", "rule_name", "rulename", "policy_uuid", "policyuuid", "rule_uuid", "ruleuuid"),
}
PROTO = {"6": "TCP", "17": "UDP", "1": "ICMP", "58": "ICMPV6"}
KV = re.compile(r"""([A-Za-z_][A-Za-z0-9_.-]*)=("([^"]*)"|'([^']*)'|[^\s,;]+)""")  # key=value; JSON takes the colons


# ---------- one line

def _flatten(obj, out: dict) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)):
                _flatten(v, out)
            else:
                out.setdefault(str(k).lower().replace("-", "_"), v)
    elif isinstance(obj, list):
        for v in obj:
            _flatten(v, out)


def parse(line: str) -> tuple | None:
    """(source, destination, port, protocol, action, policy) of one hit log line, or None when it has no two addresses."""
    fields: dict = {}
    start, end = line.find("{"), line.rfind("}")
    if 0 <= start < end:
        try:
            _flatten(json.loads(line[start:end + 1]), fields)
        except ValueError:
            fields = {}
    if not fields:
        for m in KV.finditer(line):
            fields.setdefault(m.group(1).lower().replace("-", "_"), m.group(3) if m.group(3) is not None else m.group(4) if m.group(4) is not None else m.group(2))

    def get(k: str) -> str:
        return next((str(fields[a]).strip() for a in ALIASES[k] if fields.get(a) not in (None, "")), "")

    try:
        src, dst = str(ipaddress.ip_address(get("src"))), str(ipaddress.ip_address(get("dst")))
    except ValueError:
        return None
    port = get("port")
    port = int(port) if port.isdigit() and int(port) < 65536 else 0
    proto = get("proto").upper()
    return src, dst, port, PROTO.get(proto, proto)[:8] or "ANY", get("action").upper()[:16] or "SEEN", get("policy")[:128]


# ---------- the receiver

class Receiver:
    """Counts what Prism Central sends; one asyncio loop, so no lock is needed."""

    def __init__(self):
        from .hoststats import CgroupRate
        self.ctr = CgroupRate()  # 2.3: this container's CPU, memory and I/O, in each report
        self.cfg = dict(DEFAULTS)
        self.allow: set[str] = set()
        self.totals: Counter = Counter()
        self.samples: deque = deque(maxlen=5)
        self.senders: dict[str, dict] = {}
        self.n = Counter()  # lines, bad, others, off, folded
        self.last_other = ""
        self.refused: dict[str, dict] = {}  # 2.3: each address not allowed: {"n", "last"}
        self.since = dt.datetime.now(dt.timezone.utc)
        self.minute_lines = 0
        self.rate = self.peak = 0.0
        self.peak_at = ""

    def settings(self, value: dict | None) -> None:
        """Take the setting "flows": on, transports, the Prism Central addresses, the days kept."""
        self.cfg = {**DEFAULTS, **(value or {})}
        self.allow = {str(ipaddress.ip_address(a)) for a in self.cfg.get("allow", []) if _ip(a)}

    def allowed(self, peer: str) -> bool:
        """True for a Prism Central of the list; the others are counted."""
        if peer in self.allow:
            return True
        self.n["others"] += 1
        self.last_other = peer
        if peer in self.refused or len(self.refused) < MAX_REFUSED:
            r = self.refused.setdefault(peer, {"n": 0, "last": ""})
            r["n"] += 1
            r["last"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        return False

    def line(self, peer: str, raw: bytes, way: str) -> None:
        """Count one message of a sender, received by tcp or udp."""
        if not self.cfg["on"] or not self.cfg[way]:
            self.n["off"] += 1
            return
        if not self.allowed(peer):
            return
        s = raw[:MAX_LINE].decode("utf-8", "replace").strip()
        if not s:
            return
        self.n["lines"] += 1
        self.minute_lines += 1
        who = self.senders.setdefault(peer, {"n": 0, "bad": 0, "last": ""})
        who["n"] += 1
        who["last"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        key = parse(s)
        if key is None:
            self.n["bad"] += 1
            who["bad"] += 1
            self.samples.append(s[:SAMPLE])
            return
        if key not in self.totals and len(self.totals) >= MAX_KEYS:
            self.n["folded"] += 1
            key = ("0.0.0.0", "0.0.0.0", 0, "ANY", "OTHER", "")  # noqa: S104  a label, not an address to listen on
        self.totals[key] += 1

    def take(self) -> Counter:
        """The totals of the minute that ends, and the rate of lines."""
        out, self.totals = self.totals, Counter()
        self.rate = round(self.minute_lines / 60, 1)
        if self.rate > self.peak:
            self.peak, self.peak_at = self.rate, dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        self.minute_lines = 0
        return out

    def status(self) -> dict:
        """What Administration, Add-ons and /metrics show: counters, senders, the last lines not understood."""
        return {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "since": self.since.isoformat(timespec="seconds"),
                "lines": self.n["lines"], "bad": self.n["bad"], "others": self.n["others"], "lastOther": self.last_other, "off": self.n["off"],
                "folded": self.n["folded"], "rate": self.rate, "peak": self.peak, "peakAt": self.peak_at, "senders": self.senders,
                "samples": list(self.samples), "refused": {k: v for k, v in self.refused.items() if k not in self.allow},
                "container": self.ctr()}


def _ip(a) -> bool:
    try:
        ipaddress.ip_address(str(a))
        return True
    except ValueError:
        return False


class Tcp(asyncio.Protocol):
    """One Prism Central connection: octet counting ("LEN MSG") or one message a line, found from its first byte."""

    def __init__(self, r: Receiver):
        self.r, self.buf, self.peer, self.tr = r, b"", "", None

    def connection_made(self, transport):
        """A connection from an address that is not a Prism Central of the list is closed at once."""
        self.tr, self.peer = transport, (transport.get_extra_info("peername") or ("",))[0]
        if self.peer not in self.r.allow:
            self.r.allowed(self.peer)  # counted as another sender
            transport.close()

    def data_received(self, data: bytes):
        """Cut the stream into messages, whichever framing the sender uses."""
        self.buf += data
        if len(self.buf) > MAX_BUFFER:
            self.r.n["bad"] += 1
            self.buf = b""
            self.tr.close()
            return
        while self.buf:
            sp = self.buf.find(b" ", 0, 11)
            if sp > 0 and self.buf[:sp].isdigit():  # octet counting: the length, a space, the message
                size = int(self.buf[:sp])
                if len(self.buf) < sp + 1 + size:
                    return
                msg, self.buf = self.buf[sp + 1:sp + 1 + size], self.buf[sp + 1 + size:]
            elif sp < 0 and self.buf.isdigit() and len(self.buf) <= 10:
                return  # a length still arriving
            else:  # one message a line
                nl = self.buf.find(b"\n")
                if nl < 0:
                    return
                msg, self.buf = self.buf[:nl], self.buf[nl + 1:]
            self.r.line(self.peer, msg, "tcp")


class Udp(asyncio.DatagramProtocol):
    """One message a packet."""
    def __init__(self, r: Receiver):
        self.r = r

    def datagram_received(self, data: bytes, addr):
        """Count the message of one packet."""
        self.r.line(addr[0], data, "udp")


# ---------- the database

UPSERT = """INSERT INTO {t} (at, src, dst, port, proto, action, policy, n) VALUES (:at, :src, :dst, :port, :proto, :action, :policy, :n)
ON CONFLICT (at, src, dst, port, proto, action, policy) DO UPDATE SET n = {t}.n + excluded.n"""


def me() -> str:
    """The name of this receiver: the name of its server, as the app has it."""
    from .replication import me as name
    return name()


STATUS = "flows_status"  # the 2.2 key, one receiver; 2.3: flows_status:<server>


def statuses(s) -> dict[str, dict]:
    """The last report of each receiver: {server: status}. A 2.2 report (one key, no server) is shown as "it-factory"."""
    rows = s.execute(text("SELECT key, value FROM setting WHERE key = :k OR key LIKE :p"), {"k": STATUS, "p": STATUS + ":%"}).all()
    return {(k.partition(":")[2] or "it-factory"): dict(v) for k, v in rows if v}


def merged(st: dict[str, dict]) -> dict:
    """The reports of every receiver added up, in the shape of one report; plus "receivers" (server, at, rate, lines)."""
    if not st:
        return {}
    xs = sorted(st.items(), key=lambda kv: kv[1].get("at", ""))
    out = {"at": xs[-1][1].get("at", ""), "since": min(x.get("since", "") for _, x in xs), "lastOther": xs[-1][1].get("lastOther", ""),
           "peak": max(x.get("peak", 0) for _, x in xs), "peakAt": max(xs, key=lambda kv: kv[1].get("peak", 0))[1].get("peakAt", ""), "senders": {}, "samples": [],
           "receivers": [{"server": k, "at": x.get("at", ""), "rate": x.get("rate", 0), "lines": x.get("lines", 0)} for k, x in xs]}
    for k in ("lines", "bad", "others", "off", "folded"):
        out[k] = sum(int(x.get(k, 0)) for _, x in xs)
    out["rate"] = round(sum(float(x.get("rate", 0)) for _, x in xs), 1)
    for _, x in xs:
        for ip, v in (x.get("senders") or {}).items():
            cur = out["senders"].setdefault(ip, {"n": 0, "bad": 0, "last": ""})
            cur["n"] += v.get("n", 0)
            cur["bad"] += v.get("bad", 0)
            cur["last"] = max(cur["last"], v.get("last", ""))
        out["samples"] = (out["samples"] + list(x.get("samples") or []))[-5:]
    out["refused"] = {}
    for _, x in xs:
        for ip, v in (x.get("refused") or {}).items():
            cur = out["refused"].setdefault(ip, {"n": 0, "last": ""})
            cur["n"] += v.get("n", 0)
            cur["last"] = max(cur["last"], v.get("last", ""))
    return out


def save(totals: Counter, status: dict, when: dt.datetime, server: str | None = None) -> None:
    """Add a minute of totals to its hour and its day, and keep the status of this receiver. One transaction."""
    hour = when.replace(minute=0, second=0, microsecond=0)
    day = hour.replace(hour=0)
    rows = [{"src": k[0], "dst": k[1], "port": k[2], "proto": k[3], "action": k[4], "policy": k[5], "n": n} for k, n in totals.items()]
    with db.db.engine.begin() as c:
        for table, at in (("flow_hour", hour), ("flow_day", day)):
            for i in range(0, len(rows), 1000):
                c.execute(text(UPSERT.format(t=table)), [{**r, "at": at} for r in rows[i:i + 1000]])
        c.execute(text("INSERT INTO setting (key, value) VALUES (:k, CAST(:v AS jsonb)) ON CONFLICT (key) DO UPDATE SET value = excluded.value"),
                  {"k": f"{STATUS}:{(server or me())[:60]}", "v": json.dumps(status)})


def clean(cfg: dict, when: dt.datetime) -> None:
    """Totals past their days go."""
    with db.db.engine.begin() as c:
        c.execute(text("DELETE FROM flow_hour WHERE at < :t"), {"t": when - dt.timedelta(days=int(cfg["vm"]))})
        c.execute(text("DELETE FROM flow_day WHERE at < :t"), {"t": when - dt.timedelta(days=int(cfg["day"]))})


def read_settings() -> dict:
    """The setting "flows" as stored, or nothing."""
    with db.db.engine.connect() as c:
        row = c.execute(text("SELECT value FROM setting WHERE key = 'flows'")).first()
    return dict(row[0]) if row else {}


def ready() -> bool:
    """True once IT Factory has made the tables of the totals (migration 0016)."""
    with db.db.engine.connect() as c:
        return bool(c.execute(text("SELECT to_regclass('flow_hour') IS NOT NULL")).scalar())


async def serve(r: Receiver, port: int = PORT) -> None:
    """Listen on TCP and UDP; each minute save the totals, read the setting again, and once an hour clean."""
    loop = asyncio.get_running_loop()
    while True:  # IT Factory makes the tables when it starts: wait for them
        try:
            if await loop.run_in_executor(None, ready):
                break
        except Exception as e:  # noqa: BLE001  the database may not be up yet
            log.warning("Waiting for the database: %s", e)
        await asyncio.sleep(5)
    r.settings(await loop.run_in_executor(None, read_settings))
    await loop.create_server(lambda: Tcp(r), "0.0.0.0", port)  # noqa: S104  inside the container; Docker publishes it
    await loop.create_datagram_endpoint(lambda: Udp(r), local_addr=("0.0.0.0", port))  # noqa: S104
    log.info("Receiving hit logs on %s (TCP and UDP) from %s", port, ", ".join(sorted(r.allow)) or "nobody yet")
    last_clean = 0.0
    while True:
        for _ in range(6):
            await asyncio.sleep(10)
            with open(HEARTBEAT, "w") as f:
                f.write(str(time.time()))
        now = dt.datetime.now(dt.timezone.utc)
        totals = r.take()
        try:
            await loop.run_in_executor(None, save, totals, r.status(), now)
            r.settings(await loop.run_in_executor(None, read_settings))
            if time.time() - last_clean > 3600:
                await loop.run_in_executor(None, clean, r.cfg, now)
                last_clean = time.time()
        except Exception as e:  # noqa: BLE001  the next minute tries again; this minute's totals are put back
            log.warning("Could not save the totals: %s", e)
            for k, n in totals.items():
                r.totals[k] += n


def main() -> None:
    """Run the receiver: python -m itfactory flows."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    db.connect()
    asyncio.run(serve(Receiver()))


def healthy(max_age: int = 60) -> bool:
    """True if the receiver wrote its heartbeat in the last minute."""
    try:
        return time.time() - os.path.getmtime(HEARTBEAT) < max_age
    except OSError:
        return False
