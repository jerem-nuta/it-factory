"""2.2: Cluster booking with deployment (Administration, Cluster deployment; Cluster booking, Clusters to deploy).

Admins set the three methods (a Foundation VM, the Foundation Central API, ZTF), and the clusters that can be booked:
their nodes, addresses, IPMI and admin password. Everyone books one; an admin checks it, then deploys it; at the end of
the booking an admin keeps it, destroys it or re-images it. The work itself is in itfactory/deploycl.py.
"""

import json
import re

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..answer import APIRouter
from .. import accfor, crypto, deploycl, net
from ..core import Ctx, Stop, admin, client_ip, put_setting, signed_in
from ..tables import Account, AccountPassword, Booking, ClusterDef, Element, Subnet, new_id, now
from .bookings import LIVE, history, note, today

router = APIRouter(prefix="/api")
NAME = re.compile(r"^[a-z][a-z0-9-]{0,38}[a-z0-9]$")
FILE = re.compile(r"^[A-Za-z0-9._+-]{1,200}$")
SERIAL = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
USER = re.compile(r"^[A-Za-z0-9._@-]{1,32}$")


def live_booking(s, d: ClusterDef) -> Booking | None:
    """The booking that holds it now or later (booked, not ended), or whose cluster still stands."""
    for b in s.scalars(select(Booking).where(Booking.st.in_(LIVE)).order_by(Booking.start)):
        if (b.clusters or [""])[0] != d.id:
            continue
        dep = deploycl.dep_of(b)
        if deploycl.deployed(dep) or deploycl.running(dep) or (b.end >= today() and not dep.get("ended")):
            return b
    return None


def state_of(s, d: ClusterDef) -> tuple[str, Booking | None]:
    """free, booked, deploying, ready, failed, ending, over (the dates passed, not ended yet) or kept."""
    if d.kept:
        return "kept", None
    b = live_booking(s, d)
    if b is None:
        return "free", None
    dep = deploycl.dep_of(b)
    r = deploycl.last_run(dep)
    if deploycl.running(dep):
        return ("deploying" if r.get("what") == "deploy" else "ending"), b
    if deploycl.deployed(dep):
        return ("over" if b.end < today() else "ready" if r.get("state") == "ok" or r.get("what") not in ("deploy", "continue") else "failed"), b
    if r.get("what") in ("deploy", "continue") and r.get("state") == "failed":
        return "failed", b
    return "booked", b


def run_view(dep: dict) -> dict:
    """What a page shows of the last run: never a password (they are masked when written)."""
    r = deploycl.last_run(dep)
    if not r:
        return {}
    state = r.get("state", "")
    if state == "running" and not deploycl.running(dep):
        state = "stopped"
    return {"what": r.get("what", ""), "state": state, "at": r.get("at", ""), "end": r.get("end", ""), "by": r.get("by", ""), "steps": r.get("steps", []),
            "text": r.get("text", "") if state != "stopped" else "IT Factory restarted during this run: look at the cluster, then run it again or end the booking.",
            "task": r.get("task", ""), "canContinue": can_continue(dep)}


def can_continue(dep: dict) -> bool:
    """2.3: a deployment that stopped after the cluster was created can go on from there."""
    r = deploycl.last_run(dep)
    return r.get("what") in ("deploy", "continue") and r.get("state") != "ok" and not deploycl.running(dep) and deploycl.deployed(dep)


def def_view(s, d: ClusterDef, is_admin: bool, subs: dict) -> dict:
    """One cluster that can be booked, as the pages show it: admins also see how it is deployed."""
    st, b = state_of(s, d)
    sub = subs.get(d.subnet_id)
    out = {"id": d.id, "name": d.name, "where": d.where, "model": d.model, "n": d.n, "rf": d.rf, "aos": d.aos, "ahv": d.ahv, "vip": d.vip, "dsip": d.dsip,
           "nodes": [{"pos": x["pos"], "name": x["name"], "host": x["host"], "cvm": x["cvm"], "ipmi": x["ipmi"]} for x in deploycl.nodes(d)],
           "vlan": sub.vlan if sub else "", "subnet": sub.name if sub else "", "st": st, "booking": b.id if b else "", "kept": d.kept}
    if is_admin:
        out |= {"meth": d.meth, "serial": d.serial, "subnetId": d.subnet_id, "host0": d.host0, "cvm0": d.cvm0, "ipmi0": d.ipmi0, "aosFile": d.aos_file,
                "ahvFile": d.ahv_file, "ipmiUser": d.ipmi_user, "ipmiMode": d.ipmi_mode, "ipmiAcc": d.ipmi_acc, "ipmiPer": d.ipmi_per,
                "ipmiRotate": d.ipmi_rotate, "adm": d.adm, "admAcc": d.adm_acc, "pc": d.pc, "dns": d.dns, "ntp": d.ntp, "domain": d.domain,
                "pins": len(d.pins or {})}
    return out


def view(c: Ctx) -> dict:
    """For Cluster booking and Administration, Cluster deployment."""
    s = c.s
    subs = {x.id: x for x in s.scalars(select(Subnet))}
    out = {"defs": [def_view(s, d, c.is_admin, subs) for d in s.scalars(select(ClusterDef).order_by(ClusterDef.name))], "meth": deploycl.METHODS}
    if c.is_admin:
        out["cfg"] = deploycl.settings(s)
    return out


def dep_summary(b: Booking) -> dict:
    """With each booking of a cluster to deploy, for the calendar and the lists."""
    dep = deploycl.dep_of(b)
    r = run_view(dep)
    return {"made": deploycl.deployed(dep), "ended": dep.get("ended", ""), "run": {k: r[k] for k in ("what", "state", "end", "text")} if r else {},
            "running": deploycl.running(dep), "nodes": dep.get("nodes", [])}


# ---------- the methods

class SettingsIn(BaseModel):
    """What the browser sends to PUT /api/deploy-settings."""
    fvm: str = Field("", max_length=300)
    fc: str = Field("", max_length=32)
    fcAcc: str = Field("", max_length=32)
    img: str = Field("", max_length=300)
    reg: bool = False


@router.put("/deploy-settings")
def change_settings(body: SettingsIn, c: Ctx = Depends(admin)):
    """Change the methods: PUT /api/deploy-settings. Admins only.

    Activity: "Cluster deployment settings changed".
    """
    fvm, img = body.fvm.strip().rstrip("/"), body.img.strip()
    if fvm and not re.fullmatch(r"https?://[A-Za-z0-9.-]+(:\d{1,5})?", fvm):
        raise Stop(400, "Foundation VM: give its address, such as http://foundation01.emeagso2026.local:8000.")
    if img and not re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d{1,5})?(/[A-Za-z0-9._~%+-]*)*/", img):
        raise Stop(400, "Images: give an https address that ends with /, such as https://naboo.emeagso2026.local/nutanix/.")
    if body.fc:
        pc = c.s.get(Element, body.fc)
        if pc is None or pc.kind != "Prism Central":
            raise Stop(400, "Foundation Central: choose a Prism Central of Components.")
        if not ((pc.meta or {}).get("prism") or {}).get("url"):
            raise Stop(400, f"{pc.name} has no address of Prism yet: set it in its page, Versions from Prism.")
    if body.fcAcc and c.s.get(Account, body.fcAcc) is None:
        raise Stop(400, "Choose the account of Foundation Central in the vault.")
    before = deploycl.settings(c.s)
    after = {"fvm": fvm, "fc": body.fc, "fcAcc": body.fcAcc, "img": img, "reg": body.reg}
    put_setting(c.s, deploycl.SETTING, after)
    if after != before:
        pc = c.s.get(Element, body.fc) if body.fc else None
        acc = c.s.get(Account, body.fcAcc) if body.fcAcc else None
        c.audit("Cluster deployment settings changed", "", f"Foundation VM {fvm or 'none'}; Foundation Central on {pc.name if pc else 'none'} as {acc.label if acc else 'nobody'}; "
                f"images {img or 'none'}; ZTF registers the clusters: {'yes' if body.reg else 'no'}")
    return c.done()


@router.post("/deploy-settings/check")
def check_settings(c: Ctx = Depends(admin)):
    """Check before running, for the methods: POST /api/deploy-settings/check. Admins only."""
    import httpx

    from .. import web, ztf
    s, cfg, rows = c.s, deploycl.settings(c.s), []
    if cfg["fvm"]:
        try:
            deploycl._target(cfg["fvm"], http_ok=True)
            with web.client(web.published_cas(s), timeout=15) as cl:
                st, doc, _ = deploycl._http(cl, "GET", cfg["fvm"] + "/foundation/version", None)
            rows.append(deploycl._ok("Foundation VM", f"Foundation {str(doc).strip()[:40]}") if st == 200 else deploycl._bad("Foundation VM", f"It answered {st} to GET /foundation/version."))
            if cfg["fvm"].startswith("http:"):
                rows.append(deploycl._warn("Clear text", "Foundation answers in http: the IPMI passwords cross the lab network in clear."))
        except net.Refused as e:
            rows.append(deploycl._bad("Foundation VM", str(e)))
        except httpx.HTTPError as e:
            rows.append(deploycl._bad("Foundation VM", f"{cfg['fvm']} cannot be reached. {web.why(e)}"))
    if cfg["fc"]:
        d = ClusterDef(name="x", meth="fc", n=3, serial="", subnet_id="", ipmi0="", adm="gen", adm_acc="", ipmi_mode="same", ipmi_acc="", ipmi_per=[], pc="")
        lab = deploycl.Lab(s, d)
        r, _ = deploycl._fc_nodes(lab, d, [])
        rows += r
    if cfg["img"]:
        try:
            web.check_target(cfg["img"])
            with web.client(web.published_cas(s), timeout=15) as cl:
                st, _, _ = deploycl._http(cl, "GET", cfg["img"], None)
            rows.append(deploycl._ok("Images", f"{cfg['img']} answers ({st})") if st < 500 else deploycl._bad("Images", f"{cfg['img']} answered {st}."))
        except net.Refused as e:
            rows.append(deploycl._bad("Images", str(e)))
        except httpx.HTTPError as e:
            rows.append(deploycl._bad("Images", f"{cfg['img']} cannot be reached. {web.why(e)}"))
    try:
        h = ztf.health()
        rows.append(deploycl._ok("ZTF", f"The container it-factory-ztf answers: {h.get('ztf') or 'ZTF'}"))
    except ztf.ZtfError as e:
        rows.append(deploycl._warn("ZTF", str(e)))
    if not rows:
        rows.append(deploycl._bad("Methods", "Nothing is set yet."))
    return {"lines": rows}


# ---------- the clusters that can be booked

class DefIn(BaseModel):
    """What the browser sends to POST /api/cluster-defs and PUT /api/cluster-defs/{def_id}."""
    name: str = Field(min_length=1, max_length=40)
    where: str = Field("", max_length=80)
    model: str = Field("", max_length=40)
    n: int = Field(3, ge=3, le=4)
    aos: str = Field("", max_length=30)
    ahv: str = Field("", max_length=30)
    aosFile: str = Field("", max_length=200)
    ahvFile: str = Field("", max_length=200)
    meth: str = Field("fnd", pattern="^(fnd|fc|ztf)$")
    serial: str = Field("", max_length=40)
    subnet: str = Field("", max_length=32)
    host0: str = Field("", max_length=15)
    cvm0: str = Field("", max_length=15)
    ipmi0: str = Field("", max_length=15)
    vip: str = Field("", max_length=15)
    dsip: str = Field("", max_length=15)
    ipmiUser: str = Field("ADMIN", max_length=32)
    ipmiMode: str = Field("same", pattern="^(same|node)$")
    ipmiAcc: str = Field("", max_length=32)
    ipmiPer: list[str] = Field(default_factory=list, max_length=4)  # vault account ids, one per node
    ipmiNew: list[str] = Field(default_factory=list, max_length=4)  # or a password typed once: it becomes the vault account of the IPMI of <node>
    ipmiRotate: bool = False
    adm: str = Field("gen", pattern="^(gen|acc)$")
    admAcc: str = Field("", max_length=32)
    pc: str = Field("", max_length=32)
    dns: list[str] = Field(default_factory=list, max_length=3)
    ntp: list[str] = Field(default_factory=list, max_length=3)
    domain: str = Field("", max_length=200)


def _v4(ip: str, what: str) -> str:
    ip = ip.strip()
    if not net.is_v4(ip):
        raise Stop(400, f"{what}: {ip[:15] or 'nothing'} is not an IPv4 address.")
    return ip


def _fill(c: Ctx, d: ClusterDef, body: DefIn, old: ClusterDef | None) -> list[str]:
    """Check what the browser sent and put it in d. Gives the vault accounts made from passwords typed once."""
    from .clusters import Place
    s = c.s
    name = body.name.strip().lower()
    if not NAME.match(name):
        raise Stop(400, "Name: small letters, digits and dashes, 2 to 40, starting with a letter, such as bk-paris-01.")
    other = s.scalar(select(ClusterDef).where(ClusterDef.name == name))
    if other is not None and other.id != d.id:
        raise Stop(409, "Another cluster that can be booked has this name.")
    if s.scalar(select(Element.id).where(Element.name.in_([name] + [f"{name}-{k + 1}" for k in range(body.n)]))):
        raise Stop(409, f"A component of Components already has the name {name} or the name of one of its parts ({name}-1...).")
    for f, what in ((body.aosFile, "The AOS package"), (body.ahvFile, "The AHV ISO")):
        if not FILE.match(f.strip()):
            raise Stop(400, f"{what}: its file name, as on the image server or the Foundation VM, without folder.")
    if not SERIAL.match(body.serial.strip()):
        raise Stop(400, "Block serial: letters, digits, dash and underscore, as on the block or in Foundation Central.")
    sub = s.get(Subnet, body.subnet)
    if sub is None:
        raise Stop(400, "Choose the subnet of the hosts and CVMs, in Network.")
    if not sub.gw:
        raise Stop(400, f"{sub.name} has no gateway: give it one in Network first; Foundation needs it.")
    d.name, d.where, d.model, d.n, d.rf = name, " ".join(body.where.split()), " ".join(body.model.split()), body.n, 2
    d.aos, d.ahv, d.aos_file, d.ahv_file = body.aos.strip(), body.ahv.strip(), body.aosFile.strip(), body.ahvFile.strip()
    d.meth, d.serial, d.subnet_id = body.meth, body.serial.strip(), sub.id
    d.host0, d.cvm0, d.vip, d.dsip = _v4(body.host0, "Hosts from"), _v4(body.cvm0, "CVMs from"), _v4(body.vip, "VIP"), _v4(body.dsip, "DSIP")
    d.ipmi0 = _v4(body.ipmi0, "IPMI from")
    subs = list(s.scalars(select(Subnet)))
    isub = deploycl.subnet_of(subs, d.ipmi0)
    if isub is None:
        raise Stop(400, f"IPMI: {d.ipmi0} is in no subnet of Network. Add the subnet of the IPMI first.")
    if not isub.gw:
        raise Stop(400, f"{isub.name}, the subnet of the IPMI, has no gateway: give it one in Network first.")
    seen: dict[str, str] = {}
    for ip, part, role in deploycl.addresses(d):
        where = isub if role == "IPMI" else sub
        n = net.num(ip)
        if not (where.lo < n < where.hi):
            raise Stop(400, f"{role} of {part} would be {ip}: outside {where.name} ({where.cidr}).")
        if ip == where.gw:
            raise Stop(400, f"{role} of {part} would be {ip}, the gateway of {where.name}.")
        if ip in seen:
            raise Stop(400, f"{ip} would be both {seen[ip]} and {role} of {part}.")
        seen[ip] = f"{role} of {part}"
    if old is not None:
        deploycl.release(s, old)
        s.flush()
    p = Place(c)
    for ip, part, role in deploycl.addresses(d):
        why = p.clash(ip, part)
        if why:
            raise Stop(409, f"{ip} ({role} of {part}) is {why}.")
    user = body.ipmiUser.strip()
    if not USER.match(user):
        raise Stop(400, "IPMI user: letters, digits, dot, dash, underscore or @, 32 at most.")
    d.ipmi_user, d.ipmi_mode, d.ipmi_rotate = user, body.ipmiMode, body.ipmiRotate
    made = []
    if body.ipmiMode == "same":
        if not body.ipmiAcc or s.get(Account, body.ipmiAcc) is None:
            raise Stop(400, "IPMI: choose the vault account of every node.")
        d.ipmi_acc, d.ipmi_per = body.ipmiAcc, []
    else:
        per = []
        for k in range(body.n):
            acc = (body.ipmiPer + [""] * 4)[k]
            typed = (body.ipmiNew + [""] * 4)[k]
            node = f"{name}-{k + 1}"
            if acc and acc != "new":
                if s.get(Account, acc) is None:
                    raise Stop(400, f"IPMI of {node}: this vault account no longer exists.")
                per.append(acc)
            elif len(typed) >= 8:
                if len(typed) > 200:
                    raise Stop(400, f"IPMI of {node}: this password is too long.")
                a = accfor.kept(s, user, f"IPMI of {node}", f"ipmi-{node}")
                if a is None:
                    a = Account(id=new_id(), name=user, use=f"IPMI of {node}", descr=f"IPMI ({user}) of {node}", cats=[], restricted=True, pw_mode="one", teams=[])
                    s.add(a)
                    s.flush()
                row = s.get(AccountPassword, (a.id, ""))
                sealed = crypto.box().seal(typed, f"account password:{a.id}:")
                if row:
                    row.secret, row.changed = sealed, now()
                else:
                    s.add(AccountPassword(account_id=a.id, env="", secret=sealed))
                per.append(a.id)
                made.append(a.label)
            else:
                raise Stop(400, f"IPMI of {node}: choose its vault account, or type its password (8 characters at least).")
        d.ipmi_acc, d.ipmi_per = "", per
    if body.adm == "acc" and (not body.admAcc or s.get(Account, body.admAcc) is None):
        raise Stop(400, "Password of admin: choose the vault account.")
    d.adm, d.adm_acc = body.adm, body.admAcc if body.adm == "acc" else ""
    if body.pc:
        pc = s.get(Element, body.pc)
        if pc is None or pc.kind != "Prism Central":
            raise Stop(400, "Choose a Prism Central of Components, or none.")
    d.pc = body.pc
    dns = [x.strip() for x in body.dns if x.strip()]
    ntp = [x.strip() for x in body.ntp if x.strip()]
    if not dns or not all(net.is_v4(x) for x in dns):
        raise Stop(400, "DNS servers: one to three IPv4 addresses.")
    if not ntp or not all(net.is_v4(x) or net.is_fqdn(x) for x in ntp):
        raise Stop(400, "NTP servers: one to three addresses or names.")
    dom = body.domain.strip().lower().strip(".")
    if dom and not net.is_fqdn("x." + dom):
        raise Stop(400, "Domain: such as emeagso2026.local, or nothing.")
    d.dns, d.ntp, d.domain = dns, ntp, dom
    d.pins, d.changed = {}, now()  # saved again: the certificates of the BMCs are seen again at the next check
    return made


def _get(c: Ctx, def_id: str) -> ClusterDef:
    d = c.s.get(ClusterDef, def_id)
    if d is None:
        raise Stop(404, "This cluster no longer exists in Cluster deployment.")
    return d


def _words(d: ClusterDef) -> str:
    x = deploycl.nodes(d)
    return (f"{d.n} nodes {d.model} (block {d.serial}), AOS {d.aos}, AHV {d.ahv}, with {deploycl.METHODS[d.meth]}; VIP {d.vip}, DSIP {d.dsip}; "
            f"hosts {x[0]['host']} to {x[-1]['host']}, CVMs {x[0]['cvm']} to {x[-1]['cvm']}, IPMI {x[0]['ipmi']} to {x[-1]['ipmi']}")


@router.post("/cluster-defs")
def add_def(body: DefIn, c: Ctx = Depends(admin)):
    """Add a cluster that can be booked: POST /api/cluster-defs. Admins only.

    Activity: "Bookable cluster added", "Account created".
    """
    d = ClusterDef(id=new_id(), at=now())
    made = _fill(c, d, body, None)
    c.s.add(d)
    c.s.flush()
    deploycl.hold(c.s, d, c.me)
    for a in made:
        c.audit("Account created", a, "IPMI password typed once, for Cluster deployment")
    c.audit("Bookable cluster added", d.name, _words(d))
    return c.done(id=d.id)


@router.put("/cluster-defs/{def_id}")
def edit_def(def_id: str, body: DefIn, c: Ctx = Depends(admin)):
    """Change a cluster that can be booked: PUT /api/cluster-defs/{def_id}. Admins only.

    Activity: "Bookable cluster changed", "Account created".
    """
    d = _get(c, def_id)
    if d.kept:
        raise Stop(409, f"{d.name} is kept as a cluster of the lab: it can only be deleted here.")
    st, _ = state_of(c.s, d)
    if st != "free":
        raise Stop(409, f"{d.name} is booked: change it once its booking is over.")
    old = ClusterDef(**{k: getattr(d, k) for k in ("name", "n", "host0", "cvm0", "ipmi0", "vip", "dsip")})
    made = _fill(c, d, body, old)
    c.s.flush()
    deploycl.hold(c.s, d, c.me)
    for a in made:
        c.audit("Account created", a, "IPMI password typed once, for Cluster deployment")
    c.audit("Bookable cluster changed", d.name, _words(d))
    return c.done()


@router.delete("/cluster-defs/{def_id}")
def delete_def(def_id: str, c: Ctx = Depends(admin)):
    """Delete a cluster that can be booked: DELETE /api/cluster-defs/{def_id}. Admins only.

    Its addresses are freed in Network, unless it was kept: they are its components' then. Its past bookings stay.
    Activity: "Bookable cluster deleted".
    """
    d = _get(c, def_id)
    st, _ = state_of(c.s, d)
    if st not in ("free", "kept"):
        raise Stop(409, f"{d.name} is booked or deployed: end its booking first.")
    if not d.kept:
        deploycl.release(c.s, d)
    c.audit("Bookable cluster deleted", d.name, "kept as a cluster of the lab, in Components" if d.kept else "its addresses are free again in Network")
    c.s.delete(d)
    return c.done()


# ---------- booking one, deploying it, ending its booking

def book(c: Ctx, d: ClusterDef, start, end, what: str, why: str, max_days: int) -> Booking:
    """A booking of a cluster to deploy (called by POST /api/bookings): never shared, so the dates must be free."""
    s = c.s
    if d.kept:
        raise Stop(400, f"{d.name} is kept as a cluster of the lab: it can no longer be booked.")
    if (end - start).days + 1 > max_days:
        raise Stop(400, f"A booking is at most {max_days} days.")
    for b in s.scalars(select(Booking).where(Booking.st.in_(LIVE))):
        if (b.clusters or [""])[0] != d.id:
            continue
        dep = deploycl.dep_of(b)
        ends = date_max(b.end, today()) if deploycl.deployed(dep) or deploycl.running(dep) else b.end
        if dep.get("ended") or ends < start or b.start > end:
            continue
        raise Stop(409, f"{d.name} is booked by {b.who_name or b.who} from {b.start.strftime('%m/%d/%Y')} to {b.end.strftime('%m/%d/%Y')}"
                   + (" and still deployed" if deploycl.deployed(dep) else "") + ": choose other dates.")
    x = Booking(who=c.me, who_name=c.name, clusters=[d.id], start=start, end=end, what=what, size="whole", cpu="", mem="", disk="", net="none",
                net_text="", rep=False, after="clean", why=why, st="booked", dep=json.dumps({}))
    note(x, f"asked by {c.name}, booked at once; an admin deploys it")
    s.add(x)
    s.flush()
    c.audit("Cluster booked", d.name, f"{start.isoformat()} to {end.isoformat()}, {what}; to deploy")
    return x


def date_max(a, b):
    """The later of two dates."""
    return a if a > b else b


def _booking(c: Ctx, booking_id: str) -> tuple[Booking, ClusterDef]:
    b = c.s.get(Booking, booking_id, with_for_update=True)
    d = c.s.get(ClusterDef, (b.clusters or [""])[0]) if b else None
    if b is None or d is None:
        raise Stop(404, "This booking of a cluster to deploy no longer exists.")
    return b, d


class OnIn(BaseModel):
    """What the browser sends to deploy: the nodes to deploy, in the order of the cluster's nodes."""
    on: list[bool] = Field(default_factory=list, max_length=4)


@router.post("/bookings/{booking_id}/deploy/check")
def deploy_check(booking_id: str, body: OnIn, c: Ctx = Depends(admin)):
    """Check before running: POST /api/bookings/{booking_id}/deploy/check. Admins only. Nothing is changed but the certificates first seen."""
    b, d = _booking(c, booking_id)
    rows, _ = deploycl.check(c.s, b, d, body.on)
    c.s.commit()
    return {"lines": rows}


@router.post("/bookings/{booking_id}/deploy")
def deploy(booking_id: str, body: OnIn, c: Ctx = Depends(admin)):
    """Deploy: POST /api/bookings/{booking_id}/deploy. Admins only. Checked again in the run, before anything is sent.

    Activity: "Cluster deployment started", then "Cluster deployed" or "Cluster deployment failed".
    """
    b, d = _booking(c, booking_id)
    dep = deploycl.dep_of(b)
    if b.st != "booked" or dep.get("ended"):
        raise Stop(400, "This booking is over.")
    if deploycl.running(dep):
        raise Stop(409, "A run is going on for this cluster.")
    if deploycl.deployed(dep):
        raise Stop(409, f"{d.name} is deployed: end the booking (re-image or destroy) before deploying it again.")
    if b.end < today():
        raise Stop(400, "The dates of this booking are over.")
    on = (body.on + [True] * d.n)[:d.n]
    if sum(on) < 3:
        raise Stop(400, "Tick at least 3 nodes: RF2 needs 3.")
    deploycl.begin(b, "deploy", c.name, d.name, c.me)
    note(b, f"deployment started by {c.name}")
    picked = [x["pos"] for x in deploycl.nodes(d) if on[x["i"]]]
    c.audit("Cluster deployment started", d.name, f"for {b.who_name or b.who}, nodes {', '.join(picked)}, with {deploycl.METHODS[d.meth]}")
    c.s.commit()
    deploycl.deploy(b.id, on, c.me, c.name, client_ip(c.request))
    return c.done()


@router.post("/bookings/{booking_id}/deploy/continue")
def deploy_continue(booking_id: str, c: Ctx = Depends(admin)):
    """Continue a deployment that stopped after the cluster was created: POST /api/bookings/{booking_id}/deploy/continue. Admins only.

    The steps after the creation run again, each one checking first: admin's password (kept encrypted until it is in
    the vault), the vault, the data services IP, IPMI, Components.
    Activity: "Cluster deployment continued", then "Cluster deployed" or "Cluster deployment failed".
    """
    b, d = _booking(c, booking_id)
    dep = deploycl.dep_of(b)
    if deploycl.running(dep):
        raise Stop(409, "A run is going on for this cluster.")
    if dep.get("ended") or not can_continue(dep):
        raise Stop(409, f"There is nothing to continue: {d.name} was not created by the last deployment, or it ended well.")
    deploycl.begin(b, "continue", c.name, d.name, c.me)
    note(b, f"deployment continued by {c.name}")
    c.audit("Cluster deployment continued", d.name, f"for {b.who_name or b.who}")
    c.s.commit()
    deploycl.resume(b.id, c.me, c.name, client_ip(c.request))
    return c.done()


class FinishIn(BaseModel):
    """What the browser sends to POST /api/bookings/{booking_id}/finish."""
    how: str = Field(pattern="^(keep|destroy|reimage)$")
    typed: str = Field("", max_length=60)


@router.post("/bookings/{booking_id}/finish")
def finish(booking_id: str, body: FinishIn, c: Ctx = Depends(admin)):
    """End the booking of a deployed cluster: POST /api/bookings/{booking_id}/finish. Admins only.

    Keep it, destroy it or re-image it; destroying and re-imaging need its name typed.
    Activity: "Cluster booking end started", then "Cluster kept", "Cluster destroyed" or "Cluster re-imaged".
    """
    b, d = _booking(c, booking_id)
    dep = deploycl.dep_of(b)
    if deploycl.running(dep):
        raise Stop(409, "A run is going on for this cluster.")
    if not deploycl.deployed(dep):
        raise Stop(400, f"{d.name} is not deployed for this booking: cancel the booking instead, or let it end.")
    if body.how != "keep" and body.typed.strip() != d.name:
        raise Stop(400, f"Type {d.name} to confirm: its VMs and data are lost.")
    deploycl.begin(b, body.how, c.name, d.name, c.me)
    words = {"keep": "kept as a cluster of the lab", "destroy": "the cluster destroyed", "reimage": "the nodes re-imaged"}[body.how]
    note(b, f"end started by {c.name}: {words}")
    c.audit("Cluster booking end started", d.name, f"{b.who_name or b.who}: {words}")
    c.s.commit()
    deploycl.finish(b.id, body.how, c.me, c.name, client_ip(c.request))
    return c.done()


@router.get("/bookings/{booking_id}/run")
def run_state(booking_id: str, c: Ctx = Depends(signed_in)):
    """The last run of a cluster to deploy, while the page follows it: GET /api/bookings/{booking_id}/run.

    The person who booked, or an admin.
    """
    b = c.s.get(Booking, booking_id)
    if b is None or (b.who != c.me and not c.is_admin) or c.s.get(ClusterDef, (b.clusters or [""])[0]) is None:
        raise Stop(404, "This booking of a cluster to deploy no longer exists.")
    dep = deploycl.dep_of(b)
    return {"run": run_view(dep), "running": deploycl.running(dep), "made": deploycl.deployed(dep), "ended": dep.get("ended", ""), "log": history(b)}
