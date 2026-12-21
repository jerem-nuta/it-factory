"""2.3: a small DNS client over UDP, for DNS namespaces: reverse names during scans, and Test it.

The scans of a subnet in a namespace ask that namespace's servers, not the server's own resolver: a lab can have
192.168.1.0/24 known by its home router and 10.10.10.0/24 by FreeIPA. Only PTR, A and SOA questions; no library.
"""

import asyncio
import ipaddress
import secrets
import socket
import struct
import time

TYPES = {"A": 1, "SOA": 6, "PTR": 12, "AAAA": 28}
RCODES = {0: "answered", 1: "format error", 2: "server failure", 3: "no such name", 4: "not implemented", 5: "refused"}


class Answer:
    """What one server said: rcode, the answers of the type asked, and how long it took."""

    def __init__(self, rcode: int, values: list[str], ms: int, aa: bool = False):
        """Keep what the server said. aa: it answered with authority (2.6d), as the servers of a zone do and a forwarder does not."""
        self.rcode, self.values, self.ms, self.aa = rcode, values, ms, aa


def question(name: str, qtype: int, qid: int) -> bytes:
    """A query with recursion desired."""
    labels = b"".join(bytes([len(p)]) + p.encode("idna") for p in name.rstrip(".").split(".") if p)
    return struct.pack(">HHHHHH", qid, 0x0100, 1, 0, 0, 0) + labels + b"\0" + struct.pack(">HH", qtype, 1)


def _name(msg: bytes, i: int, depth: int = 0) -> tuple[str, int]:
    """A name at offset i, compression followed; gives the name and the offset after it."""
    parts, end = [], None
    while True:
        if i >= len(msg) or depth > 20:
            raise ValueError("bad name")
        n = msg[i]
        if n & 0xC0 == 0xC0:
            if end is None:
                end = i + 2
            i = ((n & 0x3F) << 8) | msg[i + 1]
            depth += 1
            continue
        if n == 0:
            return ".".join(parts), (end if end is not None else i + 1)
        parts.append(msg[i + 1:i + 1 + n].decode("ascii", "replace"))
        i += 1 + n


def parse(msg: bytes, qid: int, qtype: int) -> tuple[int, list[str]]:
    """The rcode and the answers of type qtype."""
    if len(msg) < 12:
        raise ValueError("too short")
    rid, flags, qd, an = struct.unpack(">HHHH", msg[:8])
    if rid != qid or not flags & 0x8000:
        raise ValueError("not our answer")
    i = 12
    for _ in range(qd):
        _, i = _name(msg, i)
        i += 4
    out = []
    for _ in range(an):
        _, i = _name(msg, i)
        rtype, _, _, rdlen = struct.unpack(">HHIH", msg[i:i + 10])
        i += 10
        data = msg[i:i + rdlen]
        if rtype == qtype:
            if rtype == 1 and rdlen == 4:
                out.append(socket.inet_ntoa(data))
            elif rtype == 28 and rdlen == 16:
                out.append(str(ipaddress.IPv6Address(data)))
            elif rtype in (12, 6):
                out.append(_name(msg, i)[0])
        i += rdlen
    return flags & 0x000F, out


class _Proto(asyncio.DatagramProtocol):
    def __init__(self, fut: asyncio.Future):
        self.fut = fut

    def datagram_received(self, data, addr):
        if not self.fut.done():
            self.fut.set_result(data)

    def error_received(self, exc):
        if not self.fut.done():
            self.fut.set_exception(exc)


async def ask(server: str, name: str, qtype: str = "A", timeout: float = 2.0, port: int = 53) -> Answer:
    """One question to one server. Raises TimeoutError or OSError."""
    qid, t0 = secrets.randbelow(65536), time.monotonic()
    loop = asyncio.get_running_loop()
    fut = loop.create_future()
    tr, _ = await loop.create_datagram_endpoint(lambda: _Proto(fut), remote_addr=(server, port))
    try:
        tr.sendto(question(name, TYPES[qtype], qid))
        while True:
            data = await asyncio.wait_for(asyncio.shield(fut), max(0.05, timeout - (time.monotonic() - t0)))
            try:
                rcode, values = parse(data, qid, TYPES[qtype])
                return Answer(rcode, values, round((time.monotonic() - t0) * 1000), bool(struct.unpack(">H", data[2:4])[0] & 0x0400))
            except ValueError:  # another packet: keep waiting for ours
                fut = loop.create_future()
                tr.get_protocol().fut = fut
    finally:
        tr.close()


def reverse(ip: str) -> str:
    """The in-addr.arpa (or ip6.arpa) name of an address."""
    return ipaddress.ip_address(ip).reverse_pointer


async def ptr(ip: str, servers: list[str], timeout: float = 2.0, port: int = 53) -> str:
    """The reverse name of ip from the first server that answers with one, or ""."""
    for sv in servers:
        try:
            a = await ask(sv, reverse(ip), "PTR", timeout, port)
        except (OSError, asyncio.TimeoutError, ValueError):
            continue
        if a.rcode == 0 and a.values:
            return a.values[0].lower().rstrip(".")
        if a.rcode == 3:  # this server knows there is no name: do not ask the next one
            return ""
    return ""


async def test(domain: str, servers: list[str], timeout: float = 2.0, port: int = 53) -> list[dict]:
    """Test it: ask each server for the zone of the domain (SOA), at the same time."""
    async def one(sv: str) -> dict:
        try:
            a = await ask(sv, domain, "SOA", timeout, port)
        except (asyncio.TimeoutError, TimeoutError):
            return {"server": sv, "ok": False, "says": f"No answer in {timeout:g} seconds."}
        except (OSError, ValueError) as e:
            return {"server": sv, "ok": False, "says": f"Cannot ask it: {getattr(e, 'strerror', None) or e}."}
        if a.rcode == 0:
            return {"server": sv, "ok": True, "ms": a.ms, "says": f"Answers for {domain} in {a.ms} ms."}
        return {"server": sv, "ok": False, "ms": a.ms, "says": f"It answered: {RCODES.get(a.rcode, a.rcode)} for {domain}."}
    return list(await asyncio.gather(*(one(s) for s in servers)))
