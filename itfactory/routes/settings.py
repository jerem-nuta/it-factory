"""Administration: directories, rights, name and HTTPS, maintenance, database, export and activity."""

import datetime as dt
import pathlib
import threading
import time
import uuid
from urllib.parse import quote

import certifi
from cryptography import x509
from fastapi import Depends, File, Form, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError

from ..answer import APIRouter
from .. import config, crypto, db, dbmove, directory, envlines, net, pki, sso, state, web
from ..core import Ctx, Stop, admin, client_ip, general, get_setting, maint, moving, put_setting, record
from ..net import Refused
from ..tables import Audit, Directory, GroupRight, Session, new_id, now
from .sign_in import open_directory

router = APIRouter(prefix="/api")
LDAP_TYPES, SSO_TYPES = (directory.AD, directory.LDAP), (sso.SAML, sso.OIDC)


# ---------- directories

class DirIn(BaseModel):
    """What the browser sends to POST /api/dirs/test and POST /api/dirs."""
    id: str = Field("", pattern="^([0-9a-f]{16})?$")
    is_new: bool = False  # the page chooses the id of a new one, so that it can show the addresses to enter in the provider
    name: str = Field(min_length=1, max_length=120, pattern=r"^[^@|/\\\s][^@|/\\]*$")
    type: str = Field(pattern="^(Active Directory|LDAP|SAML|OpenID Connect)$")
    password: str = Field("", max_length=1024)  # service account password or client secret; empty: keep the present one
    # Active Directory and LDAP
    servers: list[str] = Field(default_factory=list, max_length=10)
    enc: str = Field("LDAPS", pattern="^(LDAPS|StartTLS)$")
    user: str = Field("", max_length=320)
    base: str = Field("", max_length=300)
    attr: str = Field("", max_length=60)
    ca: str = Field("", max_length=100000)
    # SAML and OpenID Connect
    metadata_url: str = Field("", max_length=500)
    metadata_xml: str = Field("", max_length=200000)
    issuer: str = Field("", max_length=500)
    client_id: str = Field("", max_length=200)
    group_attr: str = Field("", max_length=200)
    user_attr: str = Field("", max_length=200)


def _config(body: DirIn) -> dict:
    if body.type in LDAP_TYPES:
        servers = [x.strip().lower() for x in body.servers if x.strip()]
        if not servers or any(not all(ch.isalnum() or ch in ".-:" for ch in x) for x in servers):
            raise Stop(400, "Enter at least one server, such as dc01.myhomelab.local.")
        ca = body.ca.strip()
        if ca:
            ca = "".join(pki.pem(x) for x in pki.read_certificates(ca.encode()))
        return {"servers": servers, "enc": body.enc, "user": body.user.strip(), "base": body.base.strip(), "attr": body.attr.strip(), "ca": ca}
    if body.type == sso.SAML:
        return {"metadata_url": body.metadata_url.strip(), "metadata_xml": body.metadata_xml.strip(), "group_attr": body.group_attr.strip(), "user_attr": body.user_attr.strip()}
    return {"issuer": body.issuer.strip(), "client_id": body.client_id.strip(), "group_attr": body.group_attr.strip(), "user_attr": body.user_attr.strip()}


def _trial(c: Ctx, body: DirIn) -> tuple[list[dict], dict]:
    conf = _config(body)
    d = c.s.get(Directory, body.id) if body.id else None
    password = body.password or (crypto.box().unseal(d.secret, f"directory:{d.id}") if d and d.secret else "")
    cas = web.published_cas(c.s)
    if body.type in LDAP_TYPES:
        return directory.test(directory.Directory(body.id or "new", body.name.strip(), body.type, conf, password, cas)), conf
    steps, found = sso.test(body.type, conf, cas)
    if found and body.type == sso.SAML:
        conf["idp"] = found
    return steps, conf


@router.post("/dirs/test")
def test_directory(body: DirIn, c: Ctx = Depends(admin)):
    """Test directory: POST /api/dirs/test. Admins only."""
    steps, _ = _trial(c, body)
    return {"steps": steps}


@router.post("/dirs")
def save_directory(body: DirIn, c: Ctx = Depends(admin)):
    """Save directory: POST /api/dirs. Admins only. Activity: "Directory added" or "Directory changed", and "Server added" for its servers (2.5c)."""
    d = c.s.get(Directory, body.id) if body.id else None
    if not body.is_new and (d is None or d.type != body.type) or body.is_new and d is not None:
        raise Stop(404, "This directory does not exist.")
    conf = _config(body)
    if body.type == sso.SAML:
        steps, conf = _trial(c, body)
        if "idp" not in conf:
            raise Stop(400, next((x["s"] for x in steps if x["ok"] is False), "The provider's settings cannot be read."))
    if d is None:
        d = Directory(id=body.id or new_id(), type=body.type, on=True)
        c.s.add(d)
        word = "Directory added"
    else:
        word = "Directory changed"
        if d.name.lower() != body.name.strip().lower():  # people are known as login@directory
            c.s.execute(delete(Session).where(Session.dir_id == d.id))
    seen = (d.config or {}).get("seen", [])
    d.name, d.config = body.name.strip(), {**conf, **({"seen": seen} if seen else {})}
    if body.password:
        d.secret = crypto.box().seal(body.password, f"directory:{d.id}")
    try:
        c.s.flush()
    except IntegrityError:
        raise Stop(409, "Another directory already has this name.") from None
    c.audit(word, d.name, d.type)
    added = []
    if d.type in LDAP_TYPES:  # 2.5c: its servers come in Environments too
        c.s.commit()
        added = envlines.from_directory(c.s, d, c.me, client_ip(c.request))
    return c.done(id=d.id, added=added)


def _dir(c: Ctx, dir_id: str) -> Directory:
    d = c.s.get(Directory, dir_id)
    if d is None:
        raise Stop(404, "This directory does not exist.")
    return d


@router.post("/dirs/{dir_id}/switch")
def switch_directory(dir_id: str, c: Ctx = Depends(admin)):
    """Switch directory: POST /api/dirs/{dir_id}/switch. Admins only.

    Activity: "Directory turned on", "Directory turned off".
    """
    d = _dir(c, dir_id)
    if d.on and c.row.dir_id == d.id:
        raise Stop(409, "You signed in with this directory. Sign in another way before turning it off.")
    d.on = not d.on
    c.audit("Directory turned on" if d.on else "Directory turned off", d.name)
    return c.done()


@router.delete("/dirs/{dir_id}")
def delete_directory(dir_id: str, c: Ctx = Depends(admin)):
    """Delete directory: DELETE /api/dirs/{dir_id}. Admins only.

    Activity: "Directory deleted".
    """
    d = _dir(c, dir_id)
    if c.row.dir_id == d.id:
        raise Stop(409, "You signed in with this directory. Sign in another way before deleting it.")
    c.audit("Directory deleted", d.name)
    c.s.execute(delete(Session).where(Session.dir_id == d.id))
    c.s.delete(d)
    return c.done()


@router.get("/dirs/{dir_id}/status")
def status(dir_id: str, c: Ctx = Depends(admin)):
    """One line for the list of directories."""
    d = _dir(c, dir_id)
    if d.type not in LDAP_TYPES:
        return {"status": "Turned on"}
    opened = open_directory(c.s, d)
    c.s.commit()
    steps = directory.test(opened)
    bad = next((x["s"] for x in steps if x["ok"] is False), "")
    n = len(opened.servers())
    return {"status": bad or ("All servers answer" if n > 1 else "The server answers")}


@router.get("/dirs/{dir_id}/groups")
def groups(dir_id: str, q: str = "", c: Ctx = Depends(admin)):
    """Groups: GET /api/dirs/{dir_id}/groups. Admins only."""
    d = _dir(c, dir_id)
    if d.type in SSO_TYPES:
        names = sorted(set(d.config.get("seen", [])) | set(c.s.scalars(select(GroupRight.name).where(GroupRight.dir_id == d.id))), key=str.lower)
        return {"sso": True, "groups": [{"n": n, "dn": "Read from the groups the provider sends at sign-in", "ou": "", "m": None} for n in names if q.lower() in n.lower()]}
    opened = open_directory(c.s, d)
    c.s.commit()
    try:
        return {"sso": False, "groups": directory.list_groups(opened, q[:100])}
    except directory.DirectoryProblem as e:
        raise Stop(503, f"{d.name} cannot be read. {e}") from None


class Rights(BaseModel):
    """Part of what the browser sends."""
    map: dict[str, str] = Field(max_length=500)


@router.put("/rights")
def save_rights(body: Rights, c: Ctx = Depends(admin)):
    """Save rights: PUT /api/rights. Admins only.

    Activity: "Rights changed".
    """
    known = set(c.s.scalars(select(Directory.id)))
    rows = {}
    for key, right in body.map.items():
        dir_id, _, name = key.partition("|")
        if dir_id not in known or not name or right not in ("Admin", "User", "Manager", "Business", "Security"):
            raise Stop(400, "One of these groups cannot be used.")
        rows[(dir_id, name[:256])] = right
    if "Admin" not in rows.values():
        raise Stop(400, "Give at least one group the Admin right.")
    before = {(g.dir_id, g.name): g.right for g in c.s.scalars(select(GroupRight))}
    c.s.execute(delete(GroupRight))
    c.s.add_all(GroupRight(dir_id=d, name=n, right=r) for (d, n), r in rows.items())
    changes = [f"{n}: {before.get((d, n), 'no access')} to {rows.get((d, n), 'no access')}" for d, n in sorted(set(before) | set(rows)) if before.get((d, n)) != rows.get((d, n))]
    c.audit("Rights changed", "", "; ".join(changes))
    return c.done()


# ---------- name, HTTP and HTTPS

def put_tls(s, cert: str, key: str, expires: dt.datetime, own: bool) -> None:
    """Keep the HTTPS certificate and key; own is True for a certificate an admin brought."""
    put_setting(s, "tls", {"cert": cert, "exp": state.day(expires), "own": own, "id": uuid.uuid4().hex}, secret=key)


@router.post("/general")
def save_general(name: str = Form(min_length=1, max_length=24), mode: str = Form(pattern="^(https|http)$"), http: int = Form(ge=1, le=65535),
                 https: int = Form(ge=1, le=65535), cert: str = Form(pattern="^(self|own)$"), password: str = Form(""),
                 cert_file: UploadFile | None = File(None), key_file: UploadFile | None = File(None), c: Ctx = Depends(admin)):
    """Save general: POST /api/general. Admins only.

    Activity: "General settings changed".
    """
    if http == https:
        raise Stop(400, "HTTP and HTTPS need different ports.")
    old = general(c.s)
    detail = [f"{w}: {a} to {b}" for w, a, b in (("name", old["name"], name.strip()), ("access", old["mode"], mode), ("HTTP port", str(old["http"]), str(http)),
                                                 ("HTTPS port", str(old["https"]), str(https))) if a != b]
    if cert_file is not None and cert_file.filename:
        key = key_file.file.read(1024 * 1024) if key_file is not None and key_file.filename else None
        chain, key_pem, expires = pki.read_https(cert_file.file.read(1024 * 1024), key, password)
        put_tls(c.s, chain, key_pem, expires, True)
        detail.append("new HTTPS certificate")
    elif cert == "self" and old["cert"] == "own":
        put_tls(c.s, *pki.self_signed(config.HOST), False)
        detail.append("back to a self-signed certificate")
    elif cert == "own" and old["cert"] == "self":
        raise Stop(400, "Choose a certificate file first.")
    put_setting(c.s, "general", {"name": name.strip() or config.DEFAULT_NAME, "mode": mode, "http": str(http), "https": str(https), "cert": cert})
    c.audit("General settings changed", "", "; ".join(detail))
    return c.done()


class HostIn(BaseModel):
    """What the browser sends to PUT /api/general/host."""
    name: str = Field(min_length=3, max_length=253)


def covers(cert_pem: str, name: str) -> bool:
    """True when the first certificate of a PEM chain is valid for this name (its DNS names, a wildcard one level down)."""
    try:
        first = x509.load_pem_x509_certificates(cert_pem.encode())[0]
    except ValueError:
        return False
    cn, dns, _ = pki.names_of(first)
    names = set(dns) or ({cn.lower()} if cn else set())
    return name in names or ("*." + name.split(".", 1)[-1]) in names


@router.put("/general/host")
def change_host(body: HostIn, c: Ctx = Depends(admin)):
    """The name people type to reach IT Factory (its FQDN), kept in the settings: it replaces ITFACTORY_HOST of .env.

    A self-signed certificate is made again for it. Your own certificate is kept, with a warning when it is not for this name.
    What lives outside IT Factory (DNS, Authentik, Grafana) is listed in the answer, for the admin to do.
    """
    name = body.name.strip().strip(".").lower()
    if not net.is_fqdn(name):
        raise Stop(400, f"{name[:80]} is not a full name, such as it-factory.myhomelab.local.")
    old = config.HOST
    if name == old:
        raise Stop(400, f"IT Factory is already called {name}.")
    put_setting(c.s, "host", {"name": name})
    config.HOST = name  # read by the syslog lines, /metrics and the self-signed certificate from now on
    words = [f"{old} → {name}"]
    tls = get_setting(c.s, "tls") or {}
    own_ok = True
    if general(c.s)["cert"] == "self" or not tls.get("own"):
        put_tls(c.s, *pki.self_signed(name), False)
        words.append("new self-signed certificate")
    else:
        own_ok = covers(tls.get("cert", ""), name)
        if not own_ok:
            words.append("your own certificate is not for this name")
    c.audit("Name of IT Factory changed", name, "; ".join(words))
    return c.done(host=name, old=old, own_ok=own_ok)


@router.post("/general/self-signed")
def renew(c: Ctx = Depends(admin)):
    """Renew: POST /api/general/self-signed. Admins only.

    Activity: "New self-signed certificate created".
    """
    put_tls(c.s, *pki.self_signed(config.HOST), False)
    c.audit("New self-signed certificate created", config.HOST)
    return c.done()


# ---------- maintenance

class Maint(BaseModel):
    """Part of what the browser sends."""
    on: bool
    mode: str = Field("closed", pattern="^(closed|ro)$")
    msg: str = Field("", max_length=300)
    until: str = Field("", max_length=20)


@router.put("/maintenance")
def set_maintenance(body: Maint, c: Ctx = Depends(maint)):
    """Set maintenance: PUT /api/maintenance. Admins only."""
    from ..core import MAINT_TEXT, maintenance
    was = maintenance(c.s)
    since = was["since"] if was["on"] and body.on else f"{now().astimezone(state.ZONE):%H:%M}" if body.on else ""
    put_setting(c.s, "maint", {"on": body.on, "mode": body.mode, "msg": body.msg.strip() or MAINT_TEXT, "until": body.until if body.on else "", "since": since})
    c.audit("Maintenance turned on" if body.on and not was["on"] else "Maintenance changed" if body.on else "Maintenance turned off",
            "", ("Look only" if body.mode == "ro" else "Closed") if body.on else "")
    return c.done()


# ---------- database

class Target(BaseModel):
    """Part of what the browser sends."""
    host: str = Field(min_length=1, max_length=253, pattern=r"^[A-Za-z0-9.:_-]+$")
    port: int = Field(ge=1, le=65535)
    name: str = Field(min_length=1, max_length=63, pattern=r"^[A-Za-z0-9_-]+$")
    user: str = Field(min_length=1, max_length=63)
    password: str = Field(min_length=1, max_length=500)
    enc: str = Field("full", pattern="^(full|any|none)$")


def _dsn(c: Ctx, t: Target) -> str:
    out = f"postgresql://{quote(t.user, safe='')}:{quote(t.password, safe='')}@{t.host}:{t.port}/{t.name}"
    if t.enc == "none":
        return out + "?sslmode=disable"
    if t.enc == "any":
        return out + "?sslmode=require"
    return out + f"?sslmode=verify-full&sslrootcert={quote(ca_bundle(c.s), safe='')}"


def ca_bundle(s) -> str:
    """A file with the public CAs and the CAs published in IT Factory, for PostgreSQL connections."""
    path = pathlib.Path(config.DATA_DIR) / "ca-bundle.pem"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(pathlib.Path(certifi.where()).read_text() + "\n" + web.published_cas(s))
    return str(path)


class Job:
    """The move now running, or the last one."""
    steps: list[dict] = []
    state = "idle"  # idle, running, done, failed
    error = ""


MOVE = ("Stop changes", "Copy everything", "Compare both copies", "Switch to the new server")


@router.post("/db/check")
def check_database(body: Target, c: Ctx = Depends(maint)):
    """Check database: POST /api/db/check. Admins only."""
    return {"steps": dbmove.check(_dsn(c, body), body.enc != "none")}


@router.post("/db/move")
def move_database(body: Target, c: Ctx = Depends(maint)):
    """Move database: POST /api/db/move. Admins only."""
    dsn, who, ip = _dsn(c, body), c.me, (c.request.client.host if c.request.client else "")
    if not all(x["ok"] for x in dbmove.check(dsn, body.enc != "none")):
        raise Stop(400, "This server is not ready. Check it again.")
    if not moving.lock.acquire(blocking=False):
        raise Stop(409, "A move is already running.")
    moving.on = True  # from now on nobody can change anything
    record(c.s, who, ip, "Database move started", f"{body.host}:{body.port}/{body.name}")
    c.s.commit()
    Job.steps, Job.state, Job.error = [{"t": t, "s": "Waiting", "ok": None} for t in MOVE], "running", ""
    threading.Thread(target=_move, args=(dsn, who, ip, f"{body.host}:{body.port}/{body.name}"), daemon=True).start()
    return {}


def _move(dsn: str, who: str, ip: str, label: str) -> None:
    steps = Job.steps

    def mark(i, text="Done", ok=True):
        steps[i].update(s=text, ok=ok)

    at = 0
    try:
        steps[0]["s"] = "In progress"
        time.sleep(3)  # lets the changes already on their way finish
        mark(0)
        at = 1
        steps[1]["s"] = "In progress"
        counts = dbmove.copy(db.db.engine, dsn)
        mark(1, f"{sum(counts.values())} rows copied")
        mark(2, "Identical")
        at = 3
        steps[3]["s"] = "In progress"
        db.switch_to(dsn)
        mark(3)
        with db.session() as s:
            record(s, who, ip, "Database moved", label)
            s.commit()
        Job.state = "done"
    except Exception as e:
        why = "The two copies are different: " + str(e) if isinstance(e, dbmove.Different) else str(e) if isinstance(e, Refused) else dbmove._explain(e)
        if isinstance(e, dbmove.Different):
            mark(1)
            at = 2
        steps[at].update(s=why, ok=False)
        Job.state, Job.error = "failed", why
        with db.session() as s:
            record(s, who, ip, "Database move failed", label, f"{why} ({type(e).__name__})")
            s.commit()
    finally:
        moving.on = False
        moving.lock.release()


@router.get("/db/job")
def job(c: Ctx = Depends(maint)):
    """Job: GET /api/db/job. Admins only."""
    return {"steps": Job.steps, "state": Job.state, "error": Job.error}


@router.post("/db/back")
def go_back(c: Ctx = Depends(maint)):
    """Use the previous database again. What changed since the move stays in the new one."""
    dsn = db.previous_dsn()
    if not dsn:
        raise Stop(404, "There is no previous database.")
    if any(x["ok"] is False for x in dbmove.check(dsn, True)[:4]):
        raise Stop(503, "The previous database does not answer.")
    c.audit("Went back to the previous database")
    c.s.commit()
    db.switch_to(dsn)
    with db.session() as s:
        record(s, c.me, "", "Went back to the previous database")
        s.commit()
    return {"signin": True}  # sessions are not copied, so people sign in again


@router.post("/db/forget")
def forget(c: Ctx = Depends(maint)):
    """Forget: POST /api/db/forget. Admins only.

    Activity: "Previous database forgotten".
    """
    db.forget_previous()
    c.audit("Previous database forgotten")
    return c.done()


class BackupIn(BaseModel):
    """What the browser sends to POST /api/db/backup."""
    password: str = Field(min_length=12, max_length=200)


@router.post("/db/backup")
def backup(body: BackupIn, c: Ctx = Depends(maint)):
    """Backup: POST /api/db/backup. Admins only.

    Activity: "Backup downloaded".
    """
    c.audit("Backup downloaded")
    c.s.commit()
    data = dbmove.backup(db.db.engine, body.password)
    name = f"it-factory-{now().astimezone(state.ZONE):%Y-%m-%d-%H%M}.itfactory"
    return Response(data, media_type="application/octet-stream", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/db/restore")
def restore(file: UploadFile = File(), password: str = Form(), c: Ctx = Depends(maint)):
    """Restore: POST /api/db/restore. Admins only."""
    data = file.file.read(500_000_000)
    who, ip = c.me, (c.request.client.host if c.request.client else "")
    counts = dbmove.restore(db.db.engine, data, password)
    with db.session() as s:
        record(s, who, ip, "Backup restored", file.filename or "", f"{sum(counts.values())} rows")
        s.commit()
    return {"signin": True}


# ---------- export

@router.get("/export/people")
def people(g: str = "", c: Ctx = Depends(admin)):
    """People in these groups, for the spreadsheet. g: "dir|group" values, one per line."""
    wanted: dict[str, list[str]] = {}
    for key in g.split("\n"):
        dir_id, _, name = key.partition("|")
        if name:
            wanted.setdefault(dir_id, []).append(name)
    out, problems = [], []
    todo = [(open_directory(c.s, d), names) for dir_id, names in wanted.items() if (d := c.s.get(Directory, dir_id)) and d.type in LDAP_TYPES]
    c.s.commit()
    for d, names in todo:
        try:
            out += directory.people_in(d, names)
        except directory.DirectoryProblem:
            problems.append(f"{d.name} cannot be reached.")
    return {"people": out, "problems": problems}


@router.post("/export/done")
def exported(c: Ctx = Depends(admin)):
    """Exported: POST /api/export/done. Admins only.

    Activity: "Spreadsheet exported".
    """
    c.audit("Spreadsheet exported")
    c.s.commit()
    return {}


# ---------- activity

SCAN_MAX = 200_000  # records read, decrypted, when a word is only part of a word


@router.get("/audit")
def activity(q: str = "", before: str = "", c: Ctx = Depends(admin)):
    """The latest lines first, 100 at a time.

    People, targets and details are encrypted: a whole word is found through its keyed fingerprint and an index;
    when nothing matches that way, the newest records are read and searched for part of a word.
    """
    base = select(Audit).order_by(Audit.at.desc(), Audit.id)
    if before:
        try:
            base = base.where(Audit.at < dt.datetime.fromisoformat(before))
        except ValueError:
            raise Stop(400, "Not a date.") from None
    words = [w.lower() for w in q.split()[:6]]
    query = base
    for word in words:
        like = "%" + word.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_") + "%"
        query = query.where(or_(Audit.words.contains([crypto.box().fingerprint(word)]), Audit.action.ilike(like), Audit.ip.ilike(like)))
    rows = c.s.scalars(query.limit(101)).all()
    if words and not rows:
        for x in c.s.scalars(base.limit(SCAN_MAX).execution_options(yield_per=2000)):
            text_ = " ".join((x.who, x.action, x.target, x.detail, x.ip)).lower()
            if all(w in text_ for w in words):
                rows.append(x)
                if len(rows) > 100:
                    break
    return {"rows": [{"id": x.id, "at": x.at.isoformat(), "when": state.moment(x.at), "who": x.who, "ip": x.ip, "action": x.action, "target": x.target, "detail": x.detail} for x in rows[:100]],
            "more": len(rows) > 100}
