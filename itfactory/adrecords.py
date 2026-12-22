"""2.6k: the DNS records of Active Directory in the pages: the lists, the changes, and what fills Network (addns.py does the reading and the writing).

Jerem, 22 December 2026, 21:52, and "yes" to the pictures at 22:16:
- Network, DNS records: every host name with its address, its reverse record, what Network says of it, and whether it answers;
- a change shows its steps first; the environment that needs another admin waits for one, as in IT operations; Undo puts the old values back;
- before a name goes: its last answer, its VM, the last sign-in of its computer;
- Network, From Active Directory: addresses and subnets to tick and add; what a person typed is never replaced.

Admins only. The names are read again every night once somebody has read them a first time.
"""

import asyncio
import datetime as dt
import ipaddress
import logging
import socket
import threading

from sqlalchemy import func, select

from . import addns, approval, automation, config, db, dnsq, net, red, scanner, vmlists
from .core import EMERGENCY, Ctx, Stop, client_ip, get_setting, put_setting, record
from .directory import AD, DirectoryProblem, service
from .tables import Account, AdDns, Directory, DnsChange, Element, IpAddress, Person, Server, Subnet, new_id, now

log = logging.getLogger("itfactory")
KEY = "addns"  # {"dirs": {directory id: {"acc": the account that writes, "auto": add by itself every night}}}
PAGE = 100
HOUR = 1  # the night reading: from 01:30 on the clock of the server
PORT = 53
QUICK = [22, 443, 3389, 445, 135, 80]
LIVE = 20  # so many names are asked at once before a change
LONG = 30  # days without an answer that are worth a look
FROM = "From Active Directory"
reading = threading.Lock()


# ---------- the directories


def dirs(s) -> list[Directory]:
    """The Active Directories that are turned on."""
    return [d for d in s.scalars(select(Directory).where(Directory.type == AD).order_by(Directory.name)) if d.on]


def cfg(s, dir_id: str) -> dict:
    """The settings of one directory."""
    return {"acc": "", "auto": False, **((get_setting(s, KEY, {}).get("dirs") or {}).get(dir_id) or {})}


def opened(s, dir_id: str):
    """A directory, ready to be asked."""
    from .routes.sign_in import open_directory

    d = s.get(Directory, dir_id)
    if d is None or not d.on or d.type != AD:
        raise Stop(404, "This directory is not an Active Directory that is turned on.")
    return open_directory(s, d)


def writer(s, d) -> tuple[str, str]:
    """The account that writes in the DNS of this directory, opened from the vault: its name to sign in with, and its password."""
    acc = cfg(s, d.id)["acc"]
    if not acc:
        raise Stop(409, f"No account that writes is set for the DNS of {d.name}: Network, DNS records, Settings.")
    try:
        name, password = automation._account(s, {"acc": acc, "env": "", "name": "DNS records"})
    except net.Refused as e:
        raise Stop(409, str(e)) from None
    return (name if "@" in name or "\\" in name else f"{name}@{d.name}"), password


# ---------- the reading


def _scans(s) -> list[tuple[int, int, str, set[str]]]:
    """The last scan of each subnet: (first, last, when, what answered)."""
    return [(x.lo, x.hi, str(x.scan.get("at") or ""), {r["ip"] for r in x.scan.get("results") or []}) for x in s.scalars(select(Subnet).order_by(Subnet.lo)) if x.scan]


def read(s, d, who: str = "", ip: str = "") -> AdDns:
    """Read the DNS of a directory now, and keep it."""
    try:
        with service(d) as conn:
            doc = addns.reading(conn, d)
    except (addns.Refused, DirectoryProblem) as e:
        raise Stop(502, f"{d.name}: {e}") from None
    x = s.get(AdDns, d.id)
    old = x.doc if x is not None else {}
    seen, mine = dict(old.get("seen") or {}), {h[2] for h in doc["hosts"]}
    for _lo, _hi, at, answered in _scans(s):
        for a in answered & mine:
            seen[a] = max(seen.get(a, ""), at)
    doc |= {"seen": {a: t for a, t in seen.items() if a in mine}, "since": old.get("since") or now().isoformat()}
    if x is None:
        x = AdDns(dir_id=d.id)
        s.add(x)
    x.at, x.doc = now(), doc
    s.flush()
    if who:
        record(s, who, ip, "DNS records read", d.name, f"{len(doc['hosts'])} addresses in {len(doc['zones'])} zones")
    return x


def tick(t: dt.datetime | None = None) -> int:
    """Once a minute: the night reading of each directory read before, and what is added by itself. Gives how many were read."""
    local, n = (t or now()).astimezone(), 0
    slot = local.replace(hour=HOUR, minute=30, second=0, microsecond=0)
    if slot > local:
        slot -= dt.timedelta(days=1)
    if not reading.acquire(blocking=False):
        return 0
    try:
        with db.session() as s:
            if red.closed_all(s):
                return 0
            due = [x.dir_id for x in s.scalars(select(AdDns).where(AdDns.at < slot))]
        for i in due:
            with db.session() as s:
                x = s.scalars(select(AdDns).where(AdDns.dir_id == i, AdDns.at < slot).with_for_update(skip_locked=True)).first()
                if x is None:  # another server took it
                    continue
                try:
                    d = opened(s, i)
                    read(s, d)
                    if cfg(s, i)["auto"]:
                        by_itself(s, d)
                    n += 1
                except Stop as e:  # said on the page; tried again tomorrow
                    x.at, x.doc = now(), x.doc | {"err": e.message[:300]}
                s.commit()
    finally:
        reading.release()
    return n


# ---------- the list


class Lab:
    """What the rows need, read once."""

    def __init__(self, s):
        self.s = s
        self.subnets = list(s.scalars(select(Subnet).order_by(Subnet.lo)))
        self.taken = {(i.subnet_id, i.ip): i for i in s.scalars(select(IpAddress))}
        self.scans = {x.id: (str(x.scan.get("at") or ""), {r["ip"] for r in x.scan.get("results") or []}) for x in self.subnets if x.scan}

    def sub(self, ip: str) -> Subnet | None:
        """The smallest subnet of Network that holds an address."""
        n = net.num(ip)
        hit = [x for x in self.subnets if x.lo <= n <= x.hi]
        return min(hit, key=lambda x: x.hi - x.lo) if hit else None


def _back(doc: dict, zs: list[dict], fqdn: str, ip: str) -> dict:
    """The reverse record of a host name."""
    names = (doc.get("back") or {}).get(ip) or []
    if fqdn in names:
        return {"st": "good", "say": "Good"} if len(names) == 1 else {"st": "other", "say": "Says " + ", ".join(n.partition(".")[0] for n in names if n != fqdn) + " too"}
    if names:
        return {"st": "other", "say": f"Says {names[0].partition('.')[0]}"}
    return {"st": "missing", "say": "Missing"} if addns.backward(zs, ip)[0] else {"st": "none", "say": "No reverse zone"}


def _answer(lab: Lab, doc: dict, sub: Subnet | None, ip: str) -> dict:
    """Whether an address answered at the last scan of its subnet, and since when it does not."""
    at, got = lab.scans.get(sub.id, ("", set())) if sub is not None else ("", set())
    if not at:
        return {"st": "none", "say": "Not scanned"}
    if ip in got:
        return {"st": "yes", "say": "Yes", "at": at}
    last = (doc.get("seen") or {}).get(ip, "")
    days = (now() - dt.datetime.fromisoformat(last or doc.get("since") or at)).days
    return {"st": "no", "say": (f"Not for {days} days" if days > 1 else "Not at the last scan") if last else "Never seen", "at": last, "days": days, "old": days >= LONG}


def rows(s, x: AdDns, lab: Lab | None = None) -> list[dict]:
    """Every host name of a directory with an address, in the order of the names."""
    lab, doc, out = lab or Lab(s), x.doc, []
    zs, dcs, more = doc.get("zones") or [], set(doc.get("dcs") or []), doc.get("more") or {}
    for node, z, ip, date in doc.get("hosts") or []:
        fqdn, sub = f"{node}.{zs[z]['n']}", lab.sub(ip)
        rec = lab.taken.get((sub.id, ip)) if sub is not None else None
        host = node.partition(".")[0]
        if sub is None:
            n = {"st": "nosub", "say": "In no subnet"}
        elif rec is None:
            n = {"st": "free", "say": f"{sub.name}, not taken"}
        elif not (rec.host or rec.fqdn):
            n = {"st": "name", "say": f"{sub.name}, without a name"}
        elif rec.fqdn.lower() == fqdn or (not rec.fqdn and rec.host.lower() == host) or (rec.host.lower() == host and not rec.fqdn.lower().startswith(host + ".")):
            n = {"st": "same", "say": sub.name}
        else:
            n = {"st": "other", "say": f"{sub.name}, as {rec.host or rec.fqdn}"}
        b, a = _back(doc, zs, fqdn, ip), _answer(lab, doc, sub, ip)
        dc = fqdn in dcs
        out.append(
            {
                "id": f"{fqdn}|{ip}",
                "n": node,
                "z": zs[z]["n"],
                "ip": ip,
                "date": date,
                "back": b,
                "net": n,
                "ans": a,
                "dc": dc,
                "more": (more.get(fqdn) or [])[:4],
                "look": not dc and (b["st"] == "other" or bool(a.get("old")) or n["st"] in ("other", "nosub")),
            }
        )
    return out


def listing(c: Ctx, dir_id: str = "", q: str = "", show: str = "all", at: int = 0) -> dict:
    """What the page DNS records shows: 100 rows at a time."""
    s, ds = c.s, dirs(c.s)
    kept = {x.dir_id: x for x in s.scalars(select(AdDns))}
    heads = []
    for d in ds:
        k, x = cfg(s, d.id), kept.get(d.id)
        a = s.get(Account, k["acc"]) if k["acc"] else None
        heads.append(
            {
                "id": d.id,
                "name": d.name,
                "at": x.at.isoformat() if x and x.doc.get("zones") else "",
                "err": x.doc.get("err", "") if x else "",
                "acc": k["acc"] if a else "",
                "accName": a.label if a else "",
                "auto": k["auto"],
                "zones": [{"n": z["n"], "c": z.get("c", 0), "rev": z["rev"]} for z in (x.doc.get("zones") or [] if x else [])],
            }
        )
    me = next((h for h in heads if h["id"] == dir_id), None) or next((h for h in heads if h["at"]), None) or (heads[0] if heads else None)
    out = {"dirs": heads, "dir": me["id"] if me else "", "n": {"all": 0, "look": 0, "net": 0}, "rows": [], "more": False, "changes": changes(c, me["id"]) if me else []}
    x = kept.get(me["id"]) if me else None
    if x is None:
        return out
    every = rows(s, x)
    diff = [r for r in every if r["net"]["st"] != "same"]
    out["n"] = {"all": len(every), "look": sum(r["look"] for r in every), "net": len(diff)}
    pick = [r for r in every if r["look"]] if show == "look" else diff if show == "net" else every
    q = q.strip().lower()
    if q:
        pick = [r for r in pick if q in f"{r['n']}.{r['z']}" or q in r["ip"] or q in r["net"]["say"].lower()]
    return out | {"found": len(pick), "rows": pick[at : at + PAGE], "more": len(pick) > at + PAGE}


# ---------- a change


def _fqdn(v) -> str:
    return str(v or "").strip().lower().rstrip(".")


def _picked(body: dict) -> list[tuple[str, str]]:
    out = []
    for r in body.get("rows") or []:
        fqdn, _, ip = str(r).partition("|")
        if not net.is_v4(ip) or not fqdn:
            raise Stop(400, "A line chosen is not one of the list.")
        out.append((_fqdn(fqdn), ip))
    if len(out) > 200:
        raise Stop(400, "200 names at a time, at most.")
    return list(dict.fromkeys(out))


def _alive(ips: list[str]) -> dict[str, bool]:
    """Which of these addresses answer now, to a ping or on a usual port."""
    if not ips:
        return {}
    got, _ = asyncio.run(scanner.scan(ips, True, QUICK, {"done": 0, "dns": ["127.0.0.1"]}))
    return {a: a in {r["ip"] for r in got} for a in ips}


def _users(s, fqdn: str) -> list[str]:
    """Where IT Factory has this name too, in words."""
    out = ["Environments"] if s.scalars(select(Server.f).where(func.lower(Server.f) == fqdn)).first() else []
    return out + [f"the component {e.name}" for e in s.scalars(select(Element)) if fqdn in [str(f).lower() for f in e.fqdns or []]][:3]


def _mine(rec: IpAddress | None, fqdn: str) -> bool:
    """A line of Network that is about this host name."""
    return rec is not None and fqdn.partition(".")[0] in (rec.host.lower(), rec.fqdn.lower().partition(".")[0])


class Plan:
    """One change, before it is written: its steps, what is good to know, what stops it."""

    def __init__(self, s, d, x: AdDns, body: dict, who: str):
        self.s, self.d, self.x, self.who = s, d, x, who
        self.kind = str(body.get("kind") or "")
        self.warn: list[str] = []
        self.bad: list[str] = []
        self.net: list[dict] = []
        self.proof: list[dict] = []
        self.envs: set[str] = set()
        self.lab = Lab(s)
        self.old = _picked(body)
        self.fqdn, self.ip = _fqdn(body.get("fqdn")), str(body.get("ip") or "").strip()
        self.back, self.also = body.get("back") is not False, body.get("net") is not False
        if self.kind not in ("add", "change", "remove"):
            raise Stop(400, "Choose what to do.")
        if self.kind != "add" and not self.old:
            raise Stop(400, "Tick at least one name.")
        if self.kind == "change" and len(self.old) != 1:
            raise Stop(400, "One name at a time is changed.")
        if self.kind != "remove":
            if not net.is_v4(self.ip):
                raise Stop(400, "Give the address, such as 192.0.2.40.")
            if not net.is_fqdn(self.fqdn):
                raise Stop(400, "Give the full name, such as web01.lab.example.")
            if self.kind == "change" and self.old[0] == (self.fqdn, self.ip):
                raise Stop(400, "Nothing changes: give another name or another address.")

    def batch(self, conn) -> addns.Batch:
        """The records, as they are now in the directory, with this change made in memory."""
        b, ttl = addns.Batch(conn, self.d, self.x.doc.get("zones") or None), addns.TTL
        try:
            for fqdn, ip in self.old:
                ttl = b.remove(fqdn, ip, self.back)
            if self.kind != "remove":
                b.add(self.fqdn, self.ip, self.back, ttl)
        except addns.Refused as e:
            raise Stop(409, str(e)) from None
        return b

    def around(self, live: bool = True) -> None:
        """What Network and the other pages say, and what answers now."""
        s, names = self.s, [r[0] for r in self.old]
        every = {r["id"]: r for r in rows(s, self.x, self.lab)}
        ips = [ip for _, ip in self.old] if self.kind == "remove" else [self.ip]
        up = _alive(ips[:LIVE]) if live and self.ip not in [ip for _, ip in self.old] else {}
        for _, ip in self.old + ([(self.fqdn, self.ip)] if self.kind != "remove" else []):
            sub = self.lab.sub(ip)
            self.envs |= {e for e in (sub.envs if sub else [])} or {approval.NONE}
        if config.HOST in names:
            self.warn.append(f"{config.HOST} is the name of IT Factory itself: people open it by this name.")
        for fqdn, ip in self.old:
            r = every.get(f"{fqdn}|{ip}")
            if r and r["date"]:
                self.warn.append(f"{fqdn} was written by its own computer (last on {r['date']}): it may write its address again.")
            if self.kind == "remove" or self.fqdn != fqdn:
                where = _users(s, fqdn)
                if where:
                    self.warn.append(f"{fqdn} is in {' and '.join(where)} too: change it there.")
        if self.kind == "remove":
            self.proof = [self._proof(every.get(f"{f}|{ip}"), f, ip, up) for f, ip in self.old]
        else:
            self._new(every, up)
        self._network()

    def _proof(self, r: dict | None, fqdn: str, ip: str, up: dict[str, bool]) -> dict:
        """What IT Factory knows of a name, before it goes."""
        pc = (self.x.doc.get("computers") or {}).get(fqdn)
        vm = next((f"{v['n']}" + (f", on {names[cl]}" if names.get(cl) else "") for cl, names, v in _vms(self.s, ip, fqdn)), "")
        last = "Now" if up.get(ip) else r["ans"]["at"][:10] if r and r["ans"].get("at") else r["ans"]["say"] if r else ""
        return {
            "id": f"{fqdn}|{ip}",
            "fqdn": fqdn,
            "ip": ip,
            "up": bool(up.get(ip)),
            "last": last,
            "vm": vm,
            "computer": (("Turned off" if pc["off"] else f"Last sign-in {pc['last']}") if pc["last"] or pc["off"] else "Never signed in") if pc else "",
        }

    def _new(self, every: dict, up: dict[str, bool]) -> None:
        others = [r["id"].partition("|")[0] for r in every.values() if r["ip"] == self.ip and (r["id"].partition("|")[0], self.ip) not in self.old]
        sub = self.lab.sub(self.ip)
        rec = self.lab.taken.get((sub.id, self.ip)) if sub is not None else None
        if others:
            self.warn.append(f"{self.ip} is the address of {', '.join(others[:3])} too.")
        if up.get(self.ip):
            self.warn.append(f"{self.ip} answers now: something uses it already.")
        if sub is None:
            self.warn.append(f"{self.ip} is in no subnet of Network.")
        elif net.status(sub, self.ip, {}) == "system":
            self.bad.append(f"{self.ip} cannot be used: it is the first or the last of {sub.cidr}.")
        elif rec is not None and self.also and not _mine(rec, self.fqdn) and not any(_mine(rec, f) for f, _ in self.old) and (rec.host or rec.fqdn):
            self.bad.append(f"{self.ip} is taken in Network by {rec.host or rec.fqdn}: choose another one, or release it first.")
        if not self.warn and not self.bad and up:
            self.warn.append(f"Nothing answers at {self.ip}, and no other name has it.")

    def _network(self) -> None:
        """The lines of Network that follow: [{"do": "free" | "take", "sub", "subName", "ip", ...}]."""
        if not self.also:
            return
        kept = {}
        for fqdn, ip in self.old:
            sub = self.lab.sub(ip)
            rec = self.lab.taken.get((sub.id, ip)) if sub is not None else None
            if _mine(rec, fqdn):
                kept = {"fn": rec.fn, "owner": rec.owner}
                if self.kind == "remove" or ip != self.ip:
                    self.net.append({"do": "free", "sub": sub.id, "subName": sub.name, "ip": ip, "host": rec.host, "fqdn": rec.fqdn, "fn": rec.fn, "owner": rec.owner})
        sub = self.lab.sub(self.ip) if self.kind != "remove" else None
        if sub is not None and not self.bad and not sub.free:
            self.net.append(
                {
                    "do": "take",
                    "sub": sub.id,
                    "subName": sub.name,
                    "ip": self.ip,
                    "host": self.fqdn.partition(".")[0][:63],
                    "fqdn": self.fqdn,
                    "fn": kept.get("fn") or "DNS record",
                    "owner": kept.get("owner") or self.who,
                }
            )

    def steps(self, b: addns.Batch) -> list[dict]:
        """In words, in the order they are written."""
        out = [{"what": x["what"], "detail": x["detail"]} for x in b.steps()]
        free, took = [x["ip"] for x in self.net if x["do"] == "free"], [x for x in self.net if x["do"] == "take"]
        if free or took:
            said = ([f"{', '.join(free[:6])}{' and others' if len(free) > 6 else ''} {'is' if len(free) == 1 else 'are'} free again"] if free else []) + [
                f"{x['ip']} is taken by {x['host']}" for x in took
            ]
            out.append({"what": "Network", "detail": ", ".join(said)})
        return out

    def title(self) -> str:
        """The change in a few words."""
        if self.kind == "add":
            return f"New record {self.fqdn}, {self.ip}"
        if self.kind == "change":
            f, ip = self.old[0]
            return f"{f} moves from {ip} to {self.ip}" if f == self.fqdn else f"{f} becomes {self.fqdn}" + (f", {self.ip}" if ip != self.ip else "")
        return f"{self.old[0][0]} removed" if len(self.old) == 1 else f"{len(self.old)} host names removed"


def _vms(s, ip: str, fqdn: str):
    """The VMs of the last readings with this address, or with this name."""
    host = fqdn.partition(".")[0]
    names = {e.id: e.name for e in s.scalars(select(Element))}
    for cl, k in vmlists.every(s).items():
        for v in k.vms:
            if ip in (v.get("ips") or []) or str(v.get("n") or "").lower() in (host, fqdn):
                yield cl, names, v


def _kept(s, dir_id: str) -> AdDns:
    x = s.get(AdDns, dir_id)
    if x is None or not x.doc.get("zones"):
        raise Stop(409, "Read the DNS records first.")
    return x


def look(c: Ctx, body: dict) -> dict:
    """What a change would write, looked at now in the directory. Writes nothing."""
    d = opened(c.s, str(body.get("dir") or ""))
    p = Plan(c.s, d, _kept(c.s, d.id), body, c.me)
    try:
        with service(d) as conn:
            b = p.batch(conn)
    except DirectoryProblem as e:
        raise Stop(502, f"{d.name}: {e}") from None
    p.around()
    on = approval.where(c.s, p.envs)
    return {
        "title": p.title(),
        "steps": p.steps(b),
        "warn": b.said + p.warn,
        "bad": p.bad,
        "proof": p.proof,
        "on": on,
        "others": approval.approvers(c.s, c.me) if on else [],
        "acc": bool(cfg(c.s, d.id)["acc"]),
        "servers": len(servers(c.s, d, p.fqdn or p.old[0][0])),
    }


def submit(c: Ctx, body: dict) -> DnsChange:
    """The last button: looked at once more, then written, or kept until another admin approves."""
    d = opened(c.s, str(body.get("dir") or ""))
    why = str(body.get("why") or "").strip()[:300]
    if len(why) < 3:
        raise Stop(400, "Say why, in a few words.")
    p = Plan(c.s, d, _kept(c.s, d.id), body, c.me)
    writer(c.s, d)
    p.around(live=False)
    if p.bad:
        raise Stop(409, " ".join(p.bad))
    on = approval.where(c.s, p.envs)
    if on and not approval.approvers(c.s, c.me):
        raise Stop(409, f"Another admin approves {approval.said(on)}, and no other admin has signed in yet.")
    c.s.execute(select(func.pg_advisory_xact_lock(727306)))
    n = (c.s.scalar(select(func.max(DnsChange.num))) or 0) + 1
    x = DnsChange(
        id=new_id(),
        num=n,
        dir_id=d.id,
        kind=p.kind,
        title=p.title()[:200],
        why=why,
        by=c.me,
        state="wait",
        body={k: body.get(k) for k in ("kind", "rows", "fqdn", "ip", "back", "net")},
        doc={"on": on},
    )
    c.s.add(x)
    c.s.flush()
    if on:
        with service(d) as conn:
            x.doc = x.doc | {"steps": p.steps(p.batch(conn))}
        c.audit("DNS change asked", x.title, f"{number(x)}, {d.name}: {why}")
        return x
    _write(c, x, d, p)
    return x


def number(x: DnsChange) -> str:
    """DNS-0007."""
    return f"DNS-{x.num:04d}"


def _write(c: Ctx, x: DnsChange, d, p: Plan) -> None:
    """Write the records, then the lines of Network. What was there is kept, for Undo."""
    login, password = writer(c.s, d)
    try:
        with service(d, write=True, user=login, password=password) as conn:
            b = p.batch(conn)
            steps, nodes = p.steps(b), b.nodes()
            if not nodes:
                raise Stop(409, "Nothing changes: the records are like this already.")
            addns.write(conn, nodes)
    except addns.Refused as e:
        raise Stop(409, str(e)) from None
    except DirectoryProblem as e:
        raise Stop(502, f"{d.name}: {e}") from None
    did = _network(c.s, p.net)
    x.state, x.doc = "written", x.doc | {"steps": steps, "nodes": nodes, "net": did, "expect": _expect(p), "at": now().isoformat()}
    for st in steps:
        c.audit({"add": "DNS record added", "change": "DNS record changed", "remove": "DNS record removed", "undo": "DNS record put back"}[x.kind], st["what"], f"{number(x)}, {st['detail']}: {x.why}")
    _follow(c.s, d, x)


def _expect(p: Plan) -> list[dict]:
    """What the DNS servers must answer after it: [{"n", "ip", "is"}]."""
    out = [{"n": f, "ip": ip, "is": False} for f, ip in p.old if (f, ip) != (p.fqdn, p.ip)]
    return ([{"n": p.fqdn, "ip": p.ip, "is": True}] if p.kind != "remove" else []) + out[:5]


def _network(s, todo: list[dict]) -> list[dict]:
    """The lines of Network: those that could be written."""
    did = []
    for x in todo:
        rec = s.get(IpAddress, (x["sub"], x["ip"]), with_for_update=True)
        if x["do"] == "free" and rec is not None and (rec.host, rec.fqdn) == (x["host"], x["fqdn"]):
            s.delete(rec)
            did.append(x)
        elif x["do"] == "take" and s.get(Subnet, x["sub"]) is not None:
            if rec is None:
                s.add(IpAddress(subnet_id=x["sub"], ip=x["ip"], host=x["host"], fqdn=x["fqdn"], fn=x["fn"], owner=x["owner"]))
                did.append(x)
            else:
                did.append(x | {"was": {"host": rec.host, "fqdn": rec.fqdn, "fn": rec.fn}})
                rec.host, rec.fqdn = x["host"], x["fqdn"]
        s.flush()
    return did


def _follow(s, d, x: DnsChange) -> None:
    """The list of the page follows the change at once, without a whole reading."""
    k = s.get(AdDns, d.id)
    if k is None:
        return
    doc = dict(k.doc)
    zs, hosts, back = doc.get("zones") or [], [list(h) for h in doc.get("hosts") or []], dict(doc.get("back") or {})
    at = {z["n"]: i for i, z in enumerate(zs)}
    for n in x.doc.get("nodes") or []:
        i, recs = at.get(n["zone"]), [addns.read(bytes.fromhex(b)) for b in n["now"]]
        if i is None:
            continue
        if zs[i]["rev"]:
            ip, names = addns.ip_of(n["zone"], n["node"]), sorted(r["v"] for r in recs if r["k"] == addns.PTR)
            back.pop(ip, None)
            if names:
                back[ip] = names
        else:
            hosts = [h for h in hosts if (h[0], h[1]) != (n["node"], i)] + [[n["node"], i, r["v"], r["at"][:10]] for r in recs if r["k"] == addns.A]
    k.doc = doc | {"hosts": sorted(hosts), "back": back}
    s.flush()


def approve(c: Ctx, change_id: str) -> DnsChange:
    """Another admin approves: looked at again, then written."""
    x = _waiting(c, change_id)
    if x.by == c.me:
        raise Stop(403, "Another admin approves your change.")
    if c.me == EMERGENCY:
        raise Stop(403, "The emergency account cannot approve: sign in with your own account.")
    d = opened(c.s, x.dir_id)
    p = Plan(c.s, d, _kept(c.s, d.id), x.body, x.by)
    p.around(live=False)
    if p.bad:
        raise Stop(409, " ".join(p.bad))
    x.answered = c.me
    c.audit("DNS change approved", x.title, f"{number(x)}, asked by {x.by}")
    _write(c, x, d, p)
    return x


def refuse(c: Ctx, change_id: str, reason: str) -> DnsChange:
    """Another admin refuses, or who asked takes it back."""
    x = _waiting(c, change_id)
    if x.by != c.me and len(reason.strip()) < 5:
        raise Stop(400, "Say why, in a few words.")
    x.state, x.answered, x.note = "refused", c.me, reason.strip()[:300]
    c.audit("DNS change refused", x.title, f"{number(x)}: {x.note or 'taken back'}")
    return x


def _waiting(c: Ctx, change_id: str) -> DnsChange:
    x = c.s.get(DnsChange, change_id, with_for_update=True)
    if x is None:
        raise Stop(404, "This change does not exist.")
    if x.state != "wait":
        raise Stop(409, "Somebody answered already.")
    return x


def undo(c: Ctx, change_id: str) -> DnsChange:
    """Put the old values back, when nobody changed these names since."""
    x = c.s.get(DnsChange, change_id, with_for_update=True)
    if x is None:
        raise Stop(404, "This change does not exist.")
    if x.state != "written" or x.kind == "undo":
        raise Stop(409, "Only a change that was written can be undone, once.")
    d = opened(c.s, x.dir_id)
    login, password = writer(c.s, d)
    nodes = addns.undo(x.doc.get("nodes") or [])
    try:
        with service(d, write=True, user=login, password=password) as conn:
            addns.write(conn, nodes)
    except addns.Refused as e:
        raise Stop(409, str(e)) from None
    except DirectoryProblem as e:
        raise Stop(502, f"{d.name}: {e}") from None
    back = [_reverse(n) for n in reversed(x.doc.get("net") or [])]
    did = _network(c.s, [n for n in back if n])
    c.s.execute(select(func.pg_advisory_xact_lock(727306)))
    n = (c.s.scalar(select(func.max(DnsChange.num))) or 0) + 1
    steps = [{"what": s["what"], "detail": "as it was before"} for s in x.doc.get("steps") or []]
    y = DnsChange(
        id=new_id(),
        num=n,
        dir_id=d.id,
        kind="undo",
        title=f"{number(x)} undone: {x.title}"[:200],
        why=f"Undo of {number(x)}",
        by=c.me,
        state="written",
        doc={"nodes": nodes, "net": did, "steps": steps, "expect": [e | {"is": not e["is"]} for e in x.doc.get("expect") or []], "at": now().isoformat()},
    )
    x.state = "undone"
    c.s.add(y)
    c.s.flush()
    for s in steps:
        c.audit("DNS record put back", s["what"], f"{number(y)}, as before {number(x)}")
    _follow(c.s, d, y)
    return y


def _reverse(n: dict) -> dict | None:
    """A line of Network, the other way round."""
    if n["do"] == "free":
        return n | {"do": "take"}
    if n.get("was"):
        return n | {"do": "take", **n["was"]}
    return n | {"do": "free"}


# ---------- after it: the DNS servers


def servers(s, d, fqdn: str) -> list[tuple[str, str]]:
    """The DNS servers that answer for a name: the domain controllers, and those of Administration, DNS. [(name, address)]."""
    out: dict[str, str] = {}
    for ns in get_setting(s, "dns", {}).get("namespaces") or []:
        dom = str(ns.get("domain") or "").lower()
        if fqdn == dom or fqdn.endswith("." + dom):
            for a in ns.get("servers") or []:
                out.setdefault(a, a)
    for h, _p in d.servers():
        a = h if net.is_ip(h) else ""
        if not a:
            try:
                a = socket.gethostbyname(h)
            except OSError:
                continue
        out[a] = h.partition(".")[0] if not net.is_ip(h) else out.get(a, a)
    return [(n, a) for a, n in sorted(out.items(), key=lambda x: x[1])][:8]


async def _ask(name: str, address: str, expect: list[dict]) -> dict:
    """One server: does it answer as it must?"""
    try:
        for e in expect:
            r = await dnsq.ask(address, e["n"], "A", timeout=2.0, port=PORT)
            if (e["ip"] in r.values) != e["is"]:
                return {"n": name, "ok": False, "say": f"still gives {', '.join(r.values)}" if r.values else "does not know the new address yet"}
    except (OSError, ValueError, TimeoutError):
        return {"n": name, "ok": None, "say": "does not answer"}
    return {"n": name, "ok": True, "say": "up to date"}


def follow(c: Ctx, change_id: str) -> dict:
    """One change, with what each DNS server answers now."""
    x = c.s.get(DnsChange, change_id)
    if x is None:
        raise Stop(404, "This change does not exist.")
    ask = x.doc.get("ask") or []
    if x.state in ("written", "undone") and x.doc.get("expect") and not (ask and all(a["ok"] for a in ask)):
        d = opened(c.s, x.dir_id)
        to, expect = servers(c.s, d, x.doc["expect"][0]["n"]), x.doc["expect"]
        c.s.commit()

        async def every() -> list[dict]:
            return list(await asyncio.gather(*(_ask(n, a, expect) for n, a in to)))

        ask = asyncio.run(every())
        x.doc = x.doc | {"ask": ask}
        c.s.commit()
    return view(c, x)


def view(c: Ctx, x: DnsChange) -> dict:
    """A change for the pages."""
    nm = lambda p: ((c.s.get(Person, p) and c.s.get(Person, p).name) or p) if p else ""  # noqa: E731
    return {
        "id": x.id,
        "num": number(x),
        "kind": x.kind,
        "title": x.title,
        "why": x.why,
        "by": nm(x.by),
        "mine": x.by == c.me,
        "at": x.at.isoformat(),
        "state": x.state,
        "answered": nm(x.answered),
        "note": x.note,
        "steps": x.doc.get("steps") or [],
        "ask": x.doc.get("ask") or [],
        "on": x.doc.get("on") or [],
        "canUndo": x.state == "written" and x.kind != "undo",
        "canAnswer": x.state == "wait" and x.by != c.me and c.me != EMERGENCY,
    }


def changes(c: Ctx, dir_id: str, most: int = 12) -> list[dict]:
    """The last changes, those that wait first."""
    xs = c.s.scalars(select(DnsChange).where(DnsChange.dir_id == dir_id).order_by((DnsChange.state == "wait").desc(), DnsChange.num.desc()).limit(most))
    return [view(c, x) for x in xs]


# ---------- the settings


def save(c: Ctx, dir_id: str, body: dict) -> None:
    """The account that writes, and whether new addresses come by themselves every night."""
    d, acc, auto = opened(c.s, dir_id), str(body.get("acc") or ""), bool(body.get("auto"))
    a = c.s.get(Account, acc) if acc else None
    if acc and a is None:
        raise Stop(400, "This vault account does not exist any more.")
    if a is not None and a.approval:
        raise Stop(400, f"{a.label} needs an approval to open: IT Factory cannot use it by itself. Choose an account without approval.")
    all_ = get_setting(c.s, KEY, {})
    put_setting(c.s, KEY, all_ | {"dirs": (all_.get("dirs") or {}) | {dir_id: {"acc": acc, "auto": auto}}})
    c.audit("DNS records changed", d.name, f"written with {a.label if a else 'no account: read only'}; new addresses every night: {'yes' if auto else 'no'}")


def check(c: Ctx, dir_id: str) -> dict:
    """Test the account that writes: it signs in, and what the directory itself lets it do in each zone. Writes nothing."""
    d = opened(c.s, dir_id)
    a = c.s.get(Account, cfg(c.s, dir_id)["acc"])
    login, password = writer(c.s, d)
    c.s.commit()
    try:
        with service(d, user=login, password=password) as conn:
            zs = addns.rights(conn, d)
    except (addns.Refused, DirectoryProblem) as e:
        return {"ok": False, "say": str(e), "zones": []}
    out = [
        {
            "zone": z["zone"],
            "ok": z["make"] and z["change"] is not False,
            "say": "Right given"
            if z["make"] and z["change"]
            else "Can add names. No name there yet, to see the rest"
            if z["make"] and z["change"] is None
            else "Can add names, but not change or remove those that exist"
            if z["make"]
            else "No right",
            "cmd": [] if z["make"] and z["change"] else addns.dsacls(z["dn"], a.name, d.name),
        }
        for z in zs
    ]
    return {"ok": all(z["ok"] for z in out), "say": f"{a.label} signs in to {d.name}", "zones": out}


# ---------- Network, From Active Directory


SAY = {
    "new": "Taken, with its name",
    "name": "Taken without a name today: gets this one",
    "second": "Another name has this address in the list",
    "pool": "In a DHCP or IPAM range: left alone",
    "gateway": "It is the gateway of this subnet",
    "free": "This subnet waits to be given: left alone",
    "nosub": "Add its subnet first",
}


def compare(s, x: AdDns) -> dict:
    """The addresses and the subnets Active Directory has, compared with Network."""
    lab, out, first, same = Lab(s), [], {}, 0
    for r in rows(s, x, lab):
        st, sub = r["net"]["st"], lab.sub(r["ip"])
        if st == "same":
            same += 1
            first.setdefault(r["ip"], r["n"])
            continue
        if sub is not None and st in ("free", "name"):
            what = net.status(sub, r["ip"], {})
            st = (
                "system"
                if what == "system"
                else "free"
                if sub.free
                else "gateway"
                if what == "gateway"
                else "pool"
                if what in ("dhcp", "ipam")
                else "second"
                if r["ip"] in first
                else "new"
                if st == "free"
                else "name"
            )
        if st == "system":
            continue
        if st in ("new", "name"):
            first[r["ip"]] = r["n"]
        said = SAY[st] if st in SAY else f"Network says {r['net']['say'].partition(', as ')[2]}: yours stays"
        out.append({"key": r["id"], "ip": r["ip"], "n": r["n"], "fqdn": f"{r['n']}.{r['z']}", "sub": sub.name if sub else "", "st": st, "say": said, "can": st in ("new", "name")})
    nets = []
    for y in x.doc.get("subnets") or []:
        try:
            n = ipaddress.IPv4Network(y["cidr"])
        except ValueError:
            continue
        lo, hi = int(n.network_address), int(n.broadcast_address)
        there = next((z for z in lab.subnets if (z.lo, z.hi) == (lo, hi)), None)
        over = next((z for z in lab.subnets if z.lo <= hi and lo <= z.hi), None)
        if there is None:
            can = over is None and 16 <= n.prefixlen <= 30
            say = f"New subnet of the site {y['site']}" if can else f"Overlaps {over.name} ({over.cidr})" if over else "Too big or too small for Network: /16 to /30"
            nets.append(
                {"key": str(n), "cidr": str(n), "name": (y["about"] or f"{y['site']} {n.network_address}").strip()[:40], "site": y["site"], "st": "new" if can else "other", "say": say, "can": can}
            )
    order = {"new": 0, "name": 1}
    return {"at": x.at.isoformat(), "same": same, "ips": sorted(out, key=lambda r: (order.get(r["st"], 2), net.num(r["ip"]))), "nets": nets}


def fill(s, x: AdDns, keys: set[str], cidrs: set[str], who: str) -> tuple[list[str], list[str]]:
    """Add these lines, compared once more: (subnets, addresses) in words."""
    got, nets, ips = compare(s, x), [], []
    for y in got["nets"]:
        if y["can"] and y["key"] in cidrs:
            n = ipaddress.IPv4Network(y["cidr"])
            s.add(
                Subnet(
                    id=new_id(),
                    name=y["name"],
                    cidr=y["cidr"],
                    lo=int(n.network_address),
                    hi=int(n.broadcast_address),
                    vlan="",
                    who="all",
                    groups=[],
                    person="",
                    right="take",
                    envs=[],
                    els=[],
                    ranges=[],
                    aliases=[],
                )
            )
            nets.append(f"{y['name']} ({y['cidr']})")
    if nets:
        s.flush()
        got = compare(s, x)  # the addresses inside the new subnets can come now
    lab = Lab(s)
    for y in got["ips"]:
        if not y["can"] or y["key"] not in keys:
            continue
        sub, host = lab.sub(y["ip"]), y["n"].partition(".")[0][:63]
        rec = s.get(IpAddress, (sub.id, y["ip"]), with_for_update=True)
        if rec is None:
            s.add(IpAddress(subnet_id=sub.id, ip=y["ip"], host=host, fqdn=y["fqdn"][:253], fn=FROM, owner=who))
        elif not (rec.host or rec.fqdn):
            rec.host, rec.fqdn = host, y["fqdn"][:253]
        else:
            continue
        ips.append(f"{y['ip']} {host}")
    s.flush()
    return nets, ips


def said(rows_: list[str], most: int = 40) -> str:
    """The first of them, in one line of Activity."""
    return ", ".join(rows_[:most]) + (f" and {len(rows_) - most} others" if len(rows_) > most else "")


def by_itself(s, d) -> int:
    """At the night reading: the new addresses, each offered once. One that an admin releases does not come back."""
    x, key = s.get(AdDns, d.id), f"adds:dns-{d.id}"
    once = set(get_setting(s, key, {}).get("ips") or [])
    new = {y["key"] for y in compare(s, x)["ips"] if y["st"] == "new"}
    _, ips = fill(s, x, new - once, set(), "")
    put_setting(s, key, {"ips": sorted(once | new)[-20000:]})
    if ips:
        record(s, "Active Directory", "", "Addresses added from Active Directory", d.name, f"{len(ips)}: {said(ips)}")
    return len(ips)


def add(c: Ctx, dir_id: str, keys: list[str], cidrs: list[str]) -> dict:
    """The lines ticked."""
    d = opened(c.s, dir_id)
    nets, ips = fill(c.s, _kept(c.s, dir_id), set(keys), set(cidrs), c.me)
    if nets:
        c.audit("Subnets added from Active Directory", d.name, said(nets))
    if ips:
        c.audit("Addresses added from Active Directory", d.name, f"{len(ips)}: {said(ips)}")
    return {"nets": len(nets), "ips": len(ips)}


def read_now(c: Ctx, dir_id: str) -> None:
    """Read now, by hand."""
    d = opened(c.s, dir_id)
    if not reading.acquire(blocking=False):
        raise Stop(409, "The records are being read already. Look again in a minute.")
    try:
        read(c.s, d, c.me, client_ip(c.request))
    finally:
        reading.release()
