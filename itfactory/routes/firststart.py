"""2.3b: First start, an assistant for the first admin (Jerem, 16 December 15:01).

It takes a new IT Factory through what it needs, in order: the certificate authorities of the lab, its name and HTTPS
certificate, DNS namespaces, the directory and its groups, the maintenance admins, the Prism Centrals and vCenters with
their accounts, Environments, then backups and copies. Each step reads what is there already, so the assistant can stop
and go on later; each one opens the page that does it. Prism Central and vCenter have a short form here, which writes
through the usual routes (a vault account, a component, its Environments row, its reading). From 2.5a, the reading adds what it finds
(adds.py): the clusters, their nodes and CVMs or ESXi hosts, the switches, the subnets.

2.6c (Jerem, 20 December 2026, 21:49: "For the init task can we add also ndb, Nutanix central, flow security central and nkp clusters ?"): four
steps after vCenter. NDB has a short form too (read with the account typed, then added and read as Components, Edit, NDB does); Nutanix
Central is added on the Prism Central it runs on, and managing the others; Flow Security Central is added to the map and Environments, not
read (what its API gives is to see on the lab first); the NKP clusters open Security, Add a Kubernetes cluster.

Shown to admins after sign-in until it is hidden (setting "firststart"). Activity is the one of each route used.
"""

import ipaddress
import re

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from ..answer import APIRouter
from .. import accfor, config, crypto, itops, ndb, net, prism, vcenter, web
from ..core import Ctx, Stop, admin, general, get_setting, maint_group, put_setting
from ..tables import Account, AccountPassword, AccountServer, Dependency, Directory, Element, GroupRight, LocalAccount, SecSource, Server, new_id
from . import components, vault
from . import vcenter as vcenters

router = APIRouter()
SETTING = "firststart"  # {"hidden": bool, "skipped": [step ids], "by": who hid it}
OPTIONAL = ("vcenter", "ndb", "central", "security", "nkp", "itops", "extras")  # steps that may stay undone
FQDN = re.compile(r"^(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9-]{0,62})(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,62}))*$")


def _of(s, kind: str) -> list[Element]:
    return list(s.scalars(select(Element).where(Element.kind == kind).order_by(Element.name)))


def _listed(s, x: Element) -> bool:
    """Whether the component has its row in Environments, by its first name (as New cluster and envRow write it)."""
    names = [n.lower() for n in [*(x.fqdns or []), x.name] if n]
    return bool(names) and bool(s.scalar(select(func.count()).select_from(Server).where(func.lower(Server.f).in_(names))))


def _read_state(x: Element) -> tuple[str, str]:
    """Where the reading of a Prism Central, or of a vCenter (2.5a), stands: (state, words)."""
    p = (x.meta or {}).get("vc" if x.kind == "vCenter" else "ndb" if x.kind == "Database service" else "prism") or {}
    if not p.get("url"):
        return "todo", "no account to read it yet"
    if p.get("err"):
        return "bad", str(p["err"])[:200]
    if p.get("at"):
        return "ok", "read"  # the page adds when, in the time of the browser
    return "todo", "not read yet"


def _list(xs: list[Element], part: str) -> list[dict]:
    if not part:  # 2.6c: Nutanix Central and Flow Security Central are not read
        return [{"id": x.id, "name": x.name, "state": "", "words": "in Components and Environments", "at": ""} for x in xs]
    return [{"id": x.id, "name": x.name, "state": _read_state(x)[0], "words": _read_state(x)[1], "at": str(((x.meta or {}).get(part) or {}).get("at") or "")} for x in xs]


def steps(c: Ctx) -> list[dict]:
    """Each step: id, title, what it is for, done, what is there now, the page that does it."""
    s = c.s
    g, host = general(s), get_setting(s, "host").get("name", "")
    cas = len([x for x in web.published_cas(s).split("-----END CERTIFICATE-----") if "BEGIN CERTIFICATE" in x])
    spaces = get_setting(s, "dns").get("namespaces") or []
    dirs = s.scalar(select(func.count()).select_from(Directory).where(Directory.on.is_(True))) or 0
    rights = dict(s.execute(select(GroupRight.right, func.count()).group_by(GroupRight.right)).all())
    mg, locals_ = maint_group(s), s.scalar(select(func.count()).select_from(LocalAccount)) or 0
    pcs, vcs = _of(s, "Prism Central"), _of(s, "vCenter")
    read = [x for x in pcs if _read_state(x)[0] == "ok"]
    unlisted = [x.name for x in pcs + vcs if not _listed(s, x)]
    s3, syslog, flows = get_setting(s, "s3"), get_setting(s, "syslog"), get_setting(s, "flows")
    acc = itops.account(s)
    ndbs, ncs, scs = [x for x in _of(s, "Database service") if (x.meta or {}).get("ndb")], _of(s, "Nutanix Central"), _of(s, SECURITY)
    k8s = list(s.scalars(select(SecSource).where(SecSource.kind == "k8s")))
    writes = (s.get(Account, acc).name if s.get(Account, acc) else "") if acc else ""
    return [
        {"id": "cas", "title": "Certificate authorities of the lab", "page": "CertAdmin",
         "why": "Publish your root CA and sub CA, so that IT Factory trusts your directory, your Prism Centrals and your vCenters.",
         "done": cas > 0, "now": f"{cas} published" if cas else "none published yet"},
        {"id": "name", "title": "Name and HTTPS certificate", "page": "General",
         "why": "The name people use, on the moving address, and your own certificate for it in place of the self-signed one.",
         "done": bool(host) and g.get("cert") != "self",
         "now": f"{host or config.HOST}, " + ("your own certificate" if g.get("cert") != "self" else "a self-signed certificate")},
        {"id": "dns", "title": "DNS namespaces", "page": "Dns",
         "why": "The DNS servers that name the addresses found by scans, and that Create in Prism gives to new subnets.",
         "done": bool(spaces), "now": ", ".join(f"{n.get('name') or n.get('domain')}" for n in spaces) or "none yet"},
        {"id": "directory", "title": "Directory and rights", "page": "Settings", "page2": "Groups",
         "why": "Active Directory (or FreeIPA), then the groups that get Admin, User and Manager.",
         "done": dirs > 0 and rights.get("Admin", 0) > 0,
         "now": f"{dirs} director{'y' if dirs == 1 else 'ies'}, " + (", ".join(f"{n} {r}" for r, n in sorted(rights.items())) or "no group with a right yet")},
        {"id": "maint", "title": "Maintenance admins", "page": "MaintAdmins", "maint": True,
         "why": "The directory group of the maintenance admins (with a phone code), and a named local account for you, for when the directory is down.",
         "done": bool(mg), "now": (f"group {mg['name']}" if mg else "no group yet") + f", {locals_} named local account{'' if locals_ == 1 else 's'}"},
        {"id": "prism", "title": "Prism Centrals", "form": "prism",
         "why": "Each Prism Central with a read-only account. IT Factory reads it, then adds what it finds: its clusters, nodes, CVMs, switches and subnets. "
                "Its VMs, policies and recovery plans show on their own pages.",
         "done": bool(read), "now": "; ".join(f"{x.name}: {_read_state(x)[1]}" for x in pcs) or "none yet",
         "list": _list(pcs, "prism")},
        {"id": "vcenter", "title": "vCenters", "form": "vcenter", "optional": True,
         "why": "Each vCenter with a read-only account. IT Factory reads it, then adds what it finds: its clusters, ESXi hosts, switches and subnets. Leave it when there is no VMware.",
         "done": any(_read_state(x)[0] == "ok" for x in vcs), "now": "; ".join(f"{x.name}: {_read_state(x)[1]}" for x in vcs) or "none yet", "list": _list(vcs, "vc")},
        # 2.6c: NDB, Nutanix Central, Flow Security Central, the NKP clusters
        {"id": "ndb", "title": "NDB", "form": "ndb", "optional": True,
         "why": "Each NDB with a read-only account. IT Factory reads its DB servers, databases, time machines and networks; it is placed where its databases run.",
         "done": bool(ndbs), "now": "; ".join(f"{x.name}: {_read_state(x)[1]}" for x in ndbs) or "none yet", "list": _list(ndbs, "ndb")},
        {"id": "central", "title": "Nutanix Central", "form": "central", "optional": True,
         "why": "On the Prism Central it runs on, and above the others it manages, on the map.",
         "done": bool(ncs), "now": ", ".join(x.name for x in ncs) or "none yet", "list": _list(ncs, "")},
        {"id": "security", "title": "Flow Security Central", "form": "security", "optional": True,
         "why": "On the map and in Environments. What its API gives is to check on your lab first: IT Factory does not read it yet.",
         "done": bool(scs), "now": ", ".join(x.name for x in scs) or "none yet", "list": _list(scs, "")},
        {"id": "nkp", "title": "NKP clusters", "page": "Security", "optional": True,
         "why": "Security, Add a Kubernetes cluster: the YAML of a read-only account to apply on each cluster, then its address and token. Its nodes, namespaces and policies come.",
         "done": bool(k8s), "now": ", ".join(x.name for x in k8s) or "none yet"},
        {"id": "env", "title": "Environments", "action": "env",
         "why": "A row in Environments for each Prism Central and vCenter, so that their accounts open from there.",
         "done": bool(pcs) and not unlisted, "now": ("not listed yet: " + ", ".join(unlisted)) if unlisted else ("all listed" if pcs else "add a Prism Central first")},
        {"id": "backup", "title": "Backups and copies", "page": "Replication", "maint": True,
         "why": "The nightly backup runs on the server (DEPLOYMENT.md, step 9). Here: the encrypted export to Nutanix Objects, off the server.",
         "done": bool(s3.get("on")), "now": "export to " + s3.get("bucket", "") if s3.get("on") else "no export to S3 yet"},
        {"id": "itops", "title": "IT operations", "page": "Operations", "optional": True,  # 2.5a
         "why": "The vault account that may change your Prism Centrals: subnets, containers, policies and plans, each step shown before it is written.",
         "done": bool(writes), "now": f"writes with {writes}" if writes else "no account that writes yet"},
        {"id": "extras", "title": "Syslog and Flow logs", "page": "Monitoring", "page2": "Addons", "optional": True,
         "why": "Activity sent to your syslog server, and the Flow logs of each Prism Central for VM traffic.",
         "done": bool(syslog.get("on")) or bool(flows.get("allow")),
         "now": ("syslog on" if syslog.get("on") else "syslog off") + ", " + (f"Flow logs from {len(flows.get('allow') or [])} sender(s)" if flows.get("allow") else "no Flow logs")},
    ]


def view(c: Ctx) -> dict:
    """What the page shows: the steps, how many of the needed ones are done, and the choices of the forms."""
    st = steps(c)
    saved = get_setting(c.s, SETTING)
    skipped = set(saved.get("skipped") or [])
    for x in st:
        x["skipped"] = x["id"] in skipped and not x["done"]
    need = [x for x in st if not x.get("optional")]
    return {"steps": st, "hidden": bool(saved.get("hidden")), "done": sum(1 for x in need if x["done"] or x["skipped"]), "total": len(need),
            "finished": all(x["done"] or x["skipped"] for x in need), "envs": config.ENVIRONMENTS, "maint": c.is_maint,
            "regions": sorted({str((x.meta or {}).get("region")) for x in _of(c.s, "Prism Central") if (x.meta or {}).get("region")})}


def show(s) -> bool:
    """For the state of an admin: open the assistant after sign-in."""
    return not get_setting(s, SETTING).get("hidden")


@router.get("/api/first-start")
def first_start(c: Ctx = Depends(admin)):
    """First start: GET /api/first-start. Admins only."""
    return view(c)


class FirstStartIn(BaseModel):
    """What the browser sends to PUT /api/first-start: hide or show the assistant, skip a step or take it back."""
    hidden: bool | None = None
    skip: str = Field("", max_length=20)
    unskip: str = Field("", max_length=20)


@router.put("/api/first-start")
def change(body: FirstStartIn, c: Ctx = Depends(admin)):
    """Hide, show, skip: PUT /api/first-start. Admins only."""
    saved = get_setting(c.s, SETTING)
    ids = {x["id"] for x in steps(c)}
    skipped = [x for x in saved.get("skipped") or [] if x in ids]
    if body.skip in ids and body.skip not in skipped:
        skipped.append(body.skip)
    if body.unskip in skipped:
        skipped.remove(body.unskip)
    hidden = saved.get("hidden", False) if body.hidden is None else body.hidden
    put_setting(c.s, SETTING, {"hidden": hidden, "skipped": skipped, "by": c.me})
    if body.hidden is not None and body.hidden != saved.get("hidden", False):
        c.audit("First start hidden" if hidden else "First start shown again")
    c.s.commit()
    return view(c)


class PlaceIn(BaseModel):
    """What the browser sends to POST /api/first-start/prism and /vcenter. The password is kept only in the vault."""
    fqdn: str = Field(min_length=1, max_length=253)
    ip: str = Field("", max_length=45)
    region: str = Field("", max_length=60)
    env: str = Field("", max_length=40)
    login: str = Field("", max_length=256)
    password: str = Field("", max_length=1000)
    acc: str = Field("", max_length=64)  # 2.6f (Jerem, 22 December 2026, 06:40): an account of the vault, in place of typing one
    add: bool = True  # 2.5a: add what the readings find


def _check(body: PlaceIn, what: str) -> tuple[str, str, str]:
    fqdn, ip, login = body.fqdn.strip().rstrip(".").lower(), body.ip.strip(), body.login.strip()
    if not FQDN.match(fqdn):
        raise Stop(400, f"Give the name of the {what}, such as {'pc-anna' if what == 'Prism Central' else 'ndb01' if what == 'NDB' else 'vc01'}.emeagso2026.local.")
    if ip:
        try:
            ipaddress.IPv4Address(ip)
        except ValueError:
            raise Stop(400, f"{ip[:45]} is not an IPv4 address.") from None
    if not body.acc and any(ch.isspace() for ch in login):
        raise Stop(400, "The user name has no spaces, such as svc-itf-ro@emeagso2026.local.")
    if body.env and body.env not in config.ENVIRONMENTS:
        raise Stop(400, "Choose one of the environments.")
    return fqdn, ip, login


def _is_ip(name: str) -> bool:
    try:
        ipaddress.IPv4Address(name)
        return True
    except ValueError:
        return False


def _who(c: Ctx, body: PlaceIn) -> tuple[str, str, Account | None]:
    """2.6f: the account to read with: one of the vault (without approval, with its password), or the one typed."""
    if body.acc:
        a = c.s.get(Account, body.acc)
        row = c.s.get(AccountPassword, (a.id, "")) if a else None
        if a is None or row is None:
            raise Stop(400, "This account of the vault has no password for every environment: choose another, or type one.")
        if a.approval:
            raise Stop(409, f"{a.label} needs an approval to open: IT Factory cannot read with it by itself. Choose an account that does not.")
        return a.name, crypto.box().unseal(row.secret, f"account password:{a.id}:"), a
    if not body.login.strip() or not body.password:
        raise Stop(400, "Type the user name and the password, or choose an account of the vault.")
    return body.login.strip(), body.password, None


def _account(c: Ctx, login: str, password: str, why: str, kind: str, fqdn: str) -> Account:
    """The vault account typed: the one already there when its password is the same, or a new one (admins only).

    2.6h: a service account reads several of them. An admin, a root or an administrator@vsphere.local belongs to one system: it is kept
    for this one, and so is a user name that the vault has with another password.
    """
    same = lambda a: (r := c.s.get(AccountPassword, (a.id, ""))) is not None and crypto.box().unseal(r.secret, f"account password:{a.id}:") == password  # noqa: E731
    use = accfor.words(kind, fqdn if _is_ip(fqdn) else fqdn.split(".")[0])
    own = bool(accfor.OWN.search(login))
    there = list(c.s.scalars(select(Account).where(Account.name == login)))  # the name is sealed with AES-SIV: the same text gives the same value
    a = next((a for a in there if a.use.lower() == use.lower()), None)
    if a is not None and not same(a):
        raise Stop(409, f"{a.label} is in the vault already, with another password. Type the one kept in the vault, or change it in the vault first.")
    if a is None and not own:
        a = next((a for a in there if same(a)), None)
    if a is not None:
        if a.approval:
            raise Stop(409, f"{a.label} needs an approval to open: IT Factory cannot read with it. Choose an account that does not.")
        return a
    a = Account()
    vault._save(c, a, vault.AccountIn(name=login, use=use if own or there else "", desc=why[:300], restricted=True, pwMode="one", passwords={"": password}), True)
    return a


def _component(c: Ctx, kind: str, fqdn: str, ip: str, region: str, env: str) -> Element:
    by_ip = _is_ip(fqdn)  # 2.6f: an address typed as its name: the component keeps the whole address (it was named "10")
    name = fqdn if by_ip else fqdn.split(".")[0]
    if c.s.scalar(select(Element.id).where(func.lower(Element.name) == name.lower())):
        raise Stop(409, f"A component is called {name} already: open it in Administration, Components.")
    ips = list(dict.fromkeys([fqdn] if by_ip else []) | dict.fromkeys([ip] if ip else []))
    body = components.ComponentIn(name=name, kind=kind, fqdns=[] if by_ip else [fqdn], ips=ips, env=env or config.ENVIRONMENTS[0], envRow=True,
                                  region=(region.strip() or None) if kind == "Prism Central" else None)
    out = components.add_component(body, c)
    return c.s.get(Element, out["id"])


def _link(c: Ctx, a: Account, x: Element) -> None:
    """The account opens from the Environments row of the component (User name and Password next to Open)."""
    f = (x.fqdns or [x.name])[0]
    sid = c.s.scalar(select(Server.id).where(func.lower(Server.f) == f.lower()))
    if sid:
        have = [r for r in c.s.scalars(select(AccountServer.server_id).where(AccountServer.account_id == a.id))]
        vault._link(c, a, [*have, sid])
        c.s.commit()


@router.post("/api/first-start/prism")
def add_prism(body: PlaceIn, c: Ctx = Depends(admin)):
    """Add a Prism Central: POST /api/first-start/prism. Admins only.

    Read first with the account typed, so that nothing is written when it does not open. Then: the account in the vault
    (admins only), the component with its Environments row, its Prism reading set and done, as Administration, Components does.
    """
    fqdn, ip, _ = _check(body, "Prism Central")
    login, password, have = _who(c, body)
    url = f"https://{fqdn}:9440"
    try:
        prism.read(url, login, password, web.published_cas(c.s), central=True)
    except (prism.Refused, net.Refused) as e:
        raise Stop(400, f"{fqdn} did not open with this account: {e}") from None
    a = have or _account(c, login, password, f"Read-only, to read {fqdn} (First start)", "Prism Central", fqdn)
    x = _component(c, "Prism Central", fqdn, ip, body.region, body.env)
    _link(c, a, x)
    out = components.set_prism(x.id, components.PrismIn(url=url, acc=a.id, env="", on=True, add=body.add), c)
    return {**view(c), "ok": out.get("ok", False), "lines": out.get("lines") or [], "error": out.get("error", ""), "id": x.id}


@router.post("/api/first-start/vcenter")
def add_vcenter(body: PlaceIn, c: Ctx = Depends(admin)):
    """Add a vCenter: POST /api/first-start/vcenter. Admins only.

    Opened first with the account typed, so that nothing is written when it does not open. Then: the account in the vault (admins only),
    the component with its Environments row, its reading set and done, as Administration, Components does (2.5a; not read here before).
    """
    fqdn, ip, _ = _check(body, "vCenter")
    login, password, have = _who(c, body)
    url = f"https://{fqdn}"
    try:
        vcenter.check(url, login, password, web.published_cas(c.s))
    except net.Refused as e:
        raise Stop(400, f"{fqdn} did not open with this account: {e}") from None
    a = have or _account(c, login, password, f"Read-only, to read {fqdn} (First start)", "vCenter", fqdn)
    x = _component(c, "vCenter", fqdn, ip, "", body.env)
    _link(c, a, x)
    out = vcenters.set_vcenter(x.id, vcenters.VcIn(url=url, acc=a.id, env="", on=True, add=body.add), c)
    return {**view(c), "ok": out.get("ok", False), "lines": out.get("lines") or [], "error": out.get("error", ""), "id": x.id}


SECURITY = "Security Central"  # the component type of Flow Security Central (2.6c)


@router.post("/api/first-start/ndb")
def add_ndb(body: PlaceIn, c: Ctx = Depends(admin)):
    """2.6c: add an NDB: POST /api/first-start/ndb. Admins only.

    Read first with the account typed, so that nothing is written when it does not open. Then: the account in the vault (admins only), the
    component of the type Database service with its Environments row, and its reading set and done, as Components, Edit, NDB does.
    """
    fqdn, ip, _ = _check(body, "NDB")
    login, password, have = _who(c, body)
    url = f"https://{fqdn}"
    try:
        ndb.read(url, login, password, web.published_cas(c.s))
    except net.Refused as e:
        raise Stop(400, f"{fqdn} did not open with this account: {e}") from None
    a = have or _account(c, login, password, f"Read-only, to read {fqdn} (First start)", "Database service", fqdn)
    x = _component(c, "Database service", fqdn, ip, "", body.env)
    _link(c, a, x)
    from .ndb import NdbIn, set_ndb

    out = set_ndb(x.id, NdbIn(url=url, acc=a.id, env="", on=True, add=body.add), c)
    return {**view(c), "ok": not out.get("error"), "lines": out.get("lines") or [], "error": out.get("error", ""), "id": x.id}


class PartIn(BaseModel):
    """2.6c: Nutanix Central or Flow Security Central: its name, its address, its environment; for Nutanix Central, the Prism Central it runs on."""
    fqdn: str = Field(min_length=1, max_length=253)
    ip: str = Field("", max_length=45)
    env: str = Field("", max_length=40)
    on: str = Field("", max_length=32)


def _part(c: Ctx, body: PartIn, kind: str) -> Element:
    fqdn, ip = body.fqdn.strip().rstrip(".").lower(), body.ip.strip()
    if not FQDN.match(fqdn):
        raise Stop(400, f"Give the name of {kind}, such as {kind.lower().replace(' ', '-')}.lab.example.")
    try:
        ip and ipaddress.IPv4Address(ip)
    except ValueError:
        raise Stop(400, f"{ip[:45]} is not an IPv4 address.") from None
    if body.env and body.env not in config.ENVIRONMENTS:
        raise Stop(400, "Choose one of the environments.")
    return _component(c, kind, fqdn, ip, "", body.env)


@router.post("/api/first-start/central")
def add_central(body: PartIn, c: Ctx = Depends(admin)):
    """2.6c: add Nutanix Central: POST /api/first-start/central. Admins only.

    It needs the Prism Central it runs on; the other Prism Centrals need it, with limits: on the map it is above them. Activity: "Component added".
    """
    host = c.s.get(Element, body.on) if body.on else None
    if host is None or host.kind != "Prism Central":
        raise Stop(400, "Choose the Prism Central it runs on.")
    x = _part(c, body, "Nutanix Central")
    c.s.add(Dependency(element_id=x.id, needs_id=host.id, kind="stop"))
    others = [p for p in _of(c.s, "Prism Central") if p.id != host.id]
    for p in others:
        if not c.s.get(Dependency, (p.id, x.id)):
            c.s.add(Dependency(element_id=p.id, needs_id=x.id, kind="limit"))
    c.audit("Nutanix Central added", x.name, f"on {host.name}" + (f", manages {', '.join(p.name for p in others)}" if others else ""))
    c.s.commit()
    return {**view(c), "ok": True, "lines": [f"{x.name} is on {host.name}" + (f", and manages {', '.join(p.name for p in others)}" if others else "")], "error": "", "id": x.id}


@router.post("/api/first-start/security")
def add_security(body: PartIn, c: Ctx = Depends(admin)):
    """2.6c: add Flow Security Central: POST /api/first-start/security. Admins only. It is not read: Activity: "Component added"."""
    x = _part(c, body, SECURITY)
    c.s.commit()
    return {**view(c), "ok": True, "lines": [f"{x.name} is in Components and Environments. IT Factory does not read it yet."], "error": "", "id": x.id}


@router.post("/api/first-start/environments")
def list_them(c: Ctx = Depends(admin)):
    """Give each Prism Central and vCenter its row in Environments: POST /api/first-start/environments. Admins only.

    Activity: "Listed in Environments".
    """
    added = []
    for x in _of(c.s, "Prism Central") + _of(c.s, "vCenter"):
        if _listed(c.s, x):
            continue
        f = (x.fqdns or [x.name])[0]
        c.s.add(Server(id=new_id(), f=f, ip=(x.ips or [""])[0], env=x.env or config.ENVIRONMENTS[0], cats=[]))
        added.append(f)
    if added:
        c.audit("Listed in Environments", ", ".join(added)[:400], "From First start")
    c.s.commit()
    return {**view(c), "added": added}
