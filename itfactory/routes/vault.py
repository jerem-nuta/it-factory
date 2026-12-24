"""Service accounts, the servers they are used on, and personal secrets."""

import json
import re

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from ..answer import APIRouter
from .. import access, accessto, accfor, config, crypto, kubeconfig, net, pki, readonly, state
from ..core import Ctx, Stop, admin, signed_in
from ..tables import Account, AccountPassword, AccountPlace, AccountServer, Element, IpAddress, PersonalSecret, Server, Team, now

router = APIRouter(prefix="/api")
Category = Field(default_factory=list, max_length=30)


def clean(names: list[str]) -> list[str]:
    """Category names without spaces around them and without repeats."""
    return list(dict.fromkeys(n.strip()[:40] for n in names if n.strip()))


# ---------- service accounts

class Approval(BaseModel):
    """Part of what the browser sends."""
    by: str = Field("", max_length=32)  # a team id, or "" for admins
    max: int = Field(4, ge=1, le=168)
    free: list[str] = Field(default_factory=list, max_length=50)  # 2.7a: the teams that copy it without asking


class Key(BaseModel):
    """Part of what the browser sends."""
    do: str = Field("keep", pattern="^(keep|new|import|remove)$")
    text: str = Field("", max_length=20000)


class AccountIn(BaseModel):
    """What the browser sends to POST /api/accounts and PUT /api/accounts/{account_id}."""
    name: str = Field(min_length=1, max_length=120)
    use: str | None = Field(None, max_length=120)  # 2.6h: what it opens; None: as it is
    desc: str = Field("", max_length=300)
    cats: list[str] = Category
    restricted: bool = False
    pwMode: str = Field("one", pattern="^(one|env)$")
    passwords: dict[str, str] = Field(default_factory=dict)  # only those to change; "" is the one for every server
    key: Key = Key()
    srv: list[str] = Field(default_factory=list, max_length=2000)
    els: list[str] | None = Field(None, max_length=200)  # 2.7a: the applications and components it shows on; None: as they are
    envs: list[str] | None = Field(None, max_length=20)  # 2.7a: the whole environments it shows on; None: as they are
    teams: list[str] = Field(default_factory=list, max_length=50)  # who sees it, when not everyone
    approval: Approval | None = None  # people must ask before they see the password




def _seen(c: Ctx, account_id: str) -> Account:
    a = c.s.get(Account, account_id)
    if a is None or not access.can_see(c, a):  # a user cannot even tell that a hidden account exists
        raise Stop(404, "This account does not exist.")
    return a


def _save(c: Ctx, a: Account, body: AccountIn, new: bool) -> None:
    s, box = c.s, crypto.box()
    a.name, a.descr, a.cats, a.restricted, a.pw_mode = body.name.strip(), body.desc.strip(), clean(body.cats), body.restricted, body.pwMode
    known = set(s.scalars(select(Team.id)))
    a.teams = [] if body.restricted else [x for x in dict.fromkeys(body.teams) if x in known]
    if body.approval and body.approval.by and body.approval.by not in known:
        raise Stop(400, "This team does not exist any more. Choose another one.")
    a.approval = None if body.restricted or body.approval is None else {"by": body.approval.by, "max": body.approval.max}
    free = [x for x in dict.fromkeys(body.approval.free) if x in known and (not a.teams or x in a.teams)] if a.approval else []
    if free:
        a.approval = {**a.approval, "free": free}
    if not a.name:
        raise Stop(400, "Enter a name.")
    if body.use is not None or new:
        a.use = accfor.clean(body.use or "")
    with s.no_autoflush:
        same = accfor.find(s, a.name, a.use)
    if same is not None and same is not a:
        raise Stop(409, f"{same.label} is in the vault already. Say what this one opens, such as the name of its Prism Central." if not a.use else f"{same.label} is in the vault already.")
    if new:
        s.add(a)
    try:
        s.flush()
    except IntegrityError:
        raise Stop(409, "Another account already has this user name, for the same thing.") from None
    keep = [""] if body.pwMode == "one" else config.ENVIRONMENTS
    s.execute(delete(AccountPassword).where(AccountPassword.account_id == a.id, AccountPassword.env.not_in(keep)))
    changed = []
    for env, value in body.passwords.items():
        if env not in keep or not value:
            continue
        if len(value) > 1000:
            raise Stop(400, "This password is too long.")
        row = s.get(AccountPassword, (a.id, env))
        sealed = box.seal(value, f"account password:{a.id}:{env}")
        if row:
            row.secret, row.changed = sealed, now()
        else:
            s.add(AccountPassword(account_id=a.id, env=env, secret=sealed))
        changed.append(env or "every server")
    if changed:
        a.seen_note = ""  # the password that someone saw is not the one any more
    if body.key.do == "remove":
        a.public_key, a.secret = "", None
    elif body.key.do == "new":
        private, a.public_key = pki.ssh_key("ed25519", a.name)
        a.secret = box.seal(private, f"account key:{a.id}")
    elif body.key.do == "import":
        if "PRIVATE KEY" in body.key.text:
            private, a.public_key = pki.read_ssh_private(body.key.text, a.name)
            a.secret = box.seal(private, f"account key:{a.id}")
        else:
            a.public_key, a.secret = pki.check_ssh_public(body.key.text), None
    _link(c, a, body.srv)
    where = _places(c, a, body.els, body.envs)
    detail = [f"password changed for {', '.join(changed)}" if changed else "", {"new": "new SSH key", "import": "SSH key imported", "remove": "SSH key removed"}.get(body.key.do, ""),
              "admins only" if a.restricted else "", "seen by some teams" if a.teams else "", "approval needed" if a.approval else "", where]
    c.audit("Account created" if new else "Account changed", a.label, ", ".join(x for x in detail if x))


def _link(c: Ctx, a: Account, servers: list[str]) -> None:
    known = set(c.s.scalars(select(Server.id)))
    c.s.execute(delete(AccountServer).where(AccountServer.account_id == a.id))
    c.s.add_all(AccountServer(account_id=a.id, server_id=x) for x in dict.fromkeys(servers) if x in known)


def _places(c: Ctx, a: Account, els: list[str] | None, envs: list[str] | None) -> str:
    """2.7a: the applications, components and environments an account shows on. Gives the words for Activity when they changed."""
    s = c.s
    have = list(s.scalars(select(AccountPlace).where(AccountPlace.account_id == a.id)))
    was = {p.element_id or p.env for p in have}
    names = dict(s.execute(select(Element.id, Element.name)).all())
    want = {x: x for x in (config.ENVIRONMENTS if envs is None else envs) if x in config.ENVIRONMENTS and (envs is not None or x in was)}
    want |= {x: names[x] for x in (was if els is None else els) if x in names}
    for p in have:
        if (p.element_id or p.env) not in want:
            s.delete(p)
    s.add_all(AccountPlace(account_id=a.id, element_id=x if x in names else None, env="" if x in names else x) for x in want if x not in was)
    s.flush()
    return "" if was == set(want) else f"shows on {', '.join(want.values())}" if want else "shows on no application and no environment"


@router.post("/accounts")
def create_account(body: AccountIn, c: Ctx = Depends(admin)):
    """Create account: POST /api/accounts. Admins only."""
    a = Account()
    _save(c, a, body, True)
    return c.done(id=a.id)


@router.put("/accounts/{account_id}")
def change_account(account_id: str, body: AccountIn, c: Ctx = Depends(admin)):
    """Change account: PUT /api/accounts/{account_id}. Admins only."""
    _save(c, _seen(c, account_id), body, False)
    return c.done()


@router.delete("/accounts/{account_id}")
def delete_account(account_id: str, c: Ctx = Depends(admin)):
    """Delete account: DELETE /api/accounts/{account_id}. Admins only.

    Activity: "Account deleted".
    """
    a = _seen(c, account_id)
    c.audit("Account deleted", a.label)
    c.s.delete(a)
    return c.done()


class Add(BaseModel):
    """Part of what the browser sends."""
    category: str = Field("", max_length=40)
    server: str = Field("", max_length=32)
    element: str = Field("", max_length=32)  # 2.7a: an application or another component
    env: str = Field("", max_length=40)  # 2.7a: a whole environment


@router.post("/accounts/{account_id}/add")
def add_to_account(account_id: str, body: Add, c: Ctx = Depends(admin)):
    """Add one category or one server, with the + buttons."""
    a = _seen(c, account_id)
    if body.category.strip():
        a.cats = clean([*a.cats, body.category])
        c.audit("Account changed", a.label, f"category {body.category.strip()} added")
    if body.server:
        x = c.s.get(Server, body.server)
        if x is None:
            raise Stop(404, "This server does not exist.")
        if c.s.get(AccountServer, (a.id, x.id)) is None:
            c.s.add(AccountServer(account_id=a.id, server_id=x.id))
            c.audit("Account changed", a.label, f"server {x.f} added")
    if body.element or body.env:
        _place(c, a, body, True)
    return c.done()


def _place(c: Ctx, a: Account, body: Add, on: bool) -> None:
    """2.7a: show an account on one component or one environment more, or not any more."""
    e = c.s.get(Element, body.element) if body.element else None
    if e is None and (body.element or body.env not in config.ENVIRONMENTS):
        raise Stop(404, "This component does not exist." if body.element else "This environment does not exist.")
    which = [AccountPlace.element_id == e.id] if e is not None else [AccountPlace.element_id.is_(None), AccountPlace.env == body.env]
    p = c.s.scalar(select(AccountPlace).where(AccountPlace.account_id == a.id, *which))
    if on == (p is not None):
        return
    if on:
        c.s.add(AccountPlace(account_id=a.id, element_id=e.id if e is not None else None, env="" if e is not None else body.env))
    else:
        c.s.delete(p)
    c.audit("Account changed", a.label, f"{'shows' if on else 'no longer shows'} on {e.name if e is not None else body.env}")


@router.post("/accounts/{account_id}/remove")
def remove_from_account(account_id: str, body: Add, c: Ctx = Depends(admin)):
    """2.6d: take one category off, with its x on the account (Jerem, 21 December 2026, 07:41: "you can't or need to change")."""
    a = _seen(c, account_id)
    k = body.category.strip()
    if k and k in a.cats:
        a.cats = [x for x in a.cats if x != k]
        c.audit("Account changed", a.label, f"category {k} removed")
    if body.element or body.env:
        _place(c, a, body, False)
    return c.done()


@router.get("/access")
def access_to(of: str, c: Ctx = Depends(signed_in)):
    """2.7a: the accounts this person may use on one thing: GET /api/access?of=c:<component>, v:<cluster>:<VM>, s:<server> or e:<environment>. Anyone signed in, for what they see."""
    return accessto.of(c, of[:300])


@router.delete("/accounts/{account_id}/servers/{server_id}")
def remove_server(account_id: str, server_id: str, c: Ctx = Depends(admin)):
    """The account no longer works on this server. Only the link goes: the account and the server stay."""
    a = _seen(c, account_id)
    link = c.s.get(AccountServer, (a.id, server_id))
    if link is not None:
        x = c.s.get(Server, server_id)
        c.s.delete(link)
        c.audit("Account changed", a.label, f"server {x.f if x else server_id} removed")
    return c.done()


def _allowed(c: Ctx, a: Account) -> None:
    """An account that needs approval opens only during an access someone else agreed to. The first look is remembered."""
    if not access.must_ask(c, a):
        return
    access.settle(c.s)
    x = access.open_access(c, a)
    if x is None:
        raise Stop(403, "Someone must agree before you see this password. Ask for access first.")
    if x.seen is None:
        x.seen = now()
        a.seen_note = f"{c.name} saw this password on {x.seen.astimezone(state.ZONE):%-d %B %Y}. Change it."


class Reveal(BaseModel):
    """What the browser sends to POST /api/accounts/{account_id}/reveal and POST /api/secrets/{secret_id}/reveal."""
    env: str = Field("", max_length=40)
    how: str = Field("show", pattern="^(show|copy)$")


@router.post("/accounts/{account_id}/reveal")
def reveal(account_id: str, body: Reveal, c: Ctx = Depends(signed_in)):
    """Reveal: POST /api/accounts/{account_id}/reveal. Anyone signed in.

    Activity: "Password shown", "Password copied".
    """
    a = _seen(c, account_id)
    _allowed(c, a)
    row = c.s.get(AccountPassword, (a.id, body.env))
    if row is None:
        raise Stop(404, "This account has no password yet.")
    action = "Password shown" if body.how == "show" else "Password copied"
    if config.READONLY:  # 2.4b: Activity and syslog take the line first; the keeper opens it for this person
        readonly.first_the_line(c, action, a.label, body.env)
        return {"value": crypto.box().unseal(row.secret, f"account password:{a.id}:{body.env}")}
    value = crypto.box().unseal(row.secret, f"account password:{a.id}:{body.env}")
    c.audit(action, a.label, body.env)
    c.s.commit()
    return {"value": value}


@router.post("/accounts/{account_id}/key")
def private_key(account_id: str, c: Ctx = Depends(signed_in)):
    """Private key: POST /api/accounts/{account_id}/key. Anyone signed in.

    Activity: "SSH private key downloaded".
    """
    a = _seen(c, account_id)
    _allowed(c, a)
    if a.secret is None:
        raise Stop(404, "IT Factory only has the public key of this account.")
    if config.READONLY:  # 2.4b: the line first
        readonly.first_the_line(c, "SSH private key downloaded", a.label)
        value = crypto.box().unseal(a.secret, f"account key:{a.id}")
        return {"name": re.sub(r"[^A-Za-z0-9._-]+", "-", a.label) + ".key", "value": value}
    value = crypto.box().unseal(a.secret, f"account key:{a.id}")
    c.audit("SSH private key downloaded", a.label)
    c.s.commit()
    return {"name": re.sub(r"[^A-Za-z0-9._-]+", "-", a.label) + ".key", "value": value}


# ---------- environments

class ServerIn(BaseModel):
    """What the browser sends to POST /api/servers and PUT /api/servers/{server_id}."""
    f: str = Field(min_length=1, max_length=253)
    ip: str = Field(min_length=1, max_length=200)
    env: str = Field(max_length=40)
    cats: list[str] = Category
    acc: list[str] = Field(default_factory=list, max_length=500)  # accounts to link, for a new server


def _fill(c: Ctx, x: Server, body: ServerIn) -> None:
    name, ips = body.f.strip().lower(), [i for i in re.split(r"[\s,;]+", body.ip) if i]
    if not net.is_name(name):
        raise Stop(400, "Enter the name of the server, such as web01.myhomelab.local.")
    bad = [i for i in ips if not net.is_ip(i)]
    if bad or not ips:
        raise Stop(400, f"Not an IP address: {', '.join(bad)}" if bad else "Enter an IP address.")
    if body.env not in config.ENVIRONMENTS:
        raise Stop(400, "Choose an environment.")
    x.f, x.ip, x.env, x.cats = name, ", ".join(dict.fromkeys(ips)), body.env, clean(body.cats)
    c.s.add(x)
    try:
        c.s.flush()
    except IntegrityError:
        raise Stop(409, "This server is already listed.") from None


@router.post("/servers")
def create_server(body: ServerIn, c: Ctx = Depends(admin)):
    """Create server: POST /api/servers. Admins only.

    Activity: "Server added".
    """
    x = Server()
    _fill(c, x, body)
    for account_id in dict.fromkeys(body.acc):
        c.s.add(AccountServer(account_id=_seen(c, account_id).id, server_id=x.id))
    c.audit("Server added", x.f, f"{x.ip}, {x.env}")
    return c.done(id=x.id)


@router.put("/servers/{server_id}")
def change_server(server_id: str, body: ServerIn, c: Ctx = Depends(admin)):
    """Change server: PUT /api/servers/{server_id}. Admins only.

    Activity: "Server changed", "IP address changed".
    """
    x = c.s.get(Server, server_id)
    if x is None:
        raise Stop(404, "This server does not exist.")
    before, cats = x.f, list(x.cats or [])
    _fill(c, x, body)
    added, gone = [k for k in x.cats if k not in cats], [k for k in cats if k not in x.cats]
    what = "".join([f"; categories added: {', '.join(added)}" if added else "", f"; categories removed: {', '.join(gone)}" if gone else ""])
    c.audit("Server changed", x.f, f"{x.ip}, {x.env}{what}")
    # Its taken addresses in Network that carry the old name follow the new one
    if before != x.f:
        for row in c.s.scalars(select(IpAddress).where(IpAddress.fqdn == before, IpAddress.ip.in_(re.split(r"[\s,;]+", x.ip)))):
            row.fqdn, row.host = x.f, x.f.partition(".")[0]
            c.audit("IP address changed", row.ip, f"{x.f}, renamed with its server (was {before})")
    return c.done()


@router.delete("/servers/{server_id}")
def delete_server(server_id: str, c: Ctx = Depends(admin)):
    """Delete server: DELETE /api/servers/{server_id}. Admins only.

    Activity: "Server deleted".
    """
    x = c.s.get(Server, server_id)
    if x is None:
        raise Stop(404, "This server does not exist.")
    c.audit("Server deleted", x.f)
    c.s.delete(x)
    return c.done()


# ---------- my secrets

class SecretIn(BaseModel):
    """What the browser sends to POST /api/secrets."""
    kind: str = Field(pattern="^(password|ed25519|rsa)$")
    name: str = Field(min_length=1, max_length=120)
    value: str = Field("", max_length=1000)
    comment: str = Field("", max_length=120)
    user: str = Field("", max_length=200)  # 2.6d: the user name that goes with a password


class UserIn(BaseModel):
    """2.6d: the user name of a personal password (Jerem, 21 December 2026, 09:44: "add the copy username also with the account")."""
    user: str = Field("", max_length=200)


def _user(text: str) -> str:
    """A user name as kept: one line. Kept like the name of the secret; the password stays sealed."""
    u = text.strip()
    if any(ch in u for ch in "\r\n\t"):
        raise Stop(400, "A user name is one line.")
    return u


def _mine(c: Ctx, secret_id: str) -> PersonalSecret:
    x = c.s.get(PersonalSecret, secret_id)
    if x is None or x.owner != c.me:  # admins included
        raise Stop(404, "This secret does not exist.")
    return x


def store(c: Ctx, name: str, type_: str, value: str, public: str = "", key_of: str | None = None) -> PersonalSecret:
    """Encrypt and keep a personal secret."""
    from ..tables import new_id
    x = PersonalSecret(id=new_id(), owner=c.me, name=name[:120], type=type_, public=public, key_of=key_of)
    x.secret = crypto.box().seal(value, f"personal secret:{x.id}")
    c.s.add(x)
    return x


@router.post("/secrets")
def create_secret(body: SecretIn, c: Ctx = Depends(signed_in)):
    """Create secret: POST /api/secrets. Anyone signed in.

    Activity: "Personal secret saved".
    """
    name = body.name.strip()
    if not name:
        raise Stop(400, "Enter a name.")
    if body.kind == "password":
        if not body.value:
            raise Stop(400, "Enter a password.")
        store(c, name, "Password", body.value, public=_user(body.user))
    else:
        private, public = pki.ssh_key(body.kind, re.sub(r"[^\w@.+-]+", "-", body.comment.strip()))
        store(c, name, "SSH key, Ed25519" if body.kind == "ed25519" else "SSH key, RSA 4096", private, public)
    c.audit("Personal secret saved", "", body.kind)  # admins read the activity, so never the name
    return c.done()


@router.put("/secrets/{secret_id}/user")
def secret_user(secret_id: str, body: UserIn, c: Ctx = Depends(signed_in)):
    """2.6d: set or take off the user name of a personal password: PUT /api/secrets/{secret_id}/user. Its owner only.

    Activity: "Personal secret changed" (never its name nor the user name).
    """
    x = _mine(c, secret_id)
    if x.type != "Password":
        raise Stop(400, "Only a password has a user name.")
    x.public = _user(body.user)
    c.audit("Personal secret changed", "", "user name")
    return c.done()


@router.post("/secrets/{secret_id}/reveal")
def reveal_secret(secret_id: str, body: Reveal, c: Ctx = Depends(signed_in)):
    """Reveal secret: POST /api/secrets/{secret_id}/reveal. Anyone signed in.

    Activity: "Personal secret opened".
    """
    x = _mine(c, secret_id)
    if config.READONLY:  # 2.4b: the line first
        readonly.first_the_line(c, "Personal secret opened", "", x.type)
        return {"value": crypto.box().unseal(x.secret, f"personal secret:{x.id}")}
    value = crypto.box().unseal(x.secret, f"personal secret:{x.id}")
    c.audit("Personal secret opened", "", x.type)
    c.s.commit()
    return {"value": value}


# ---------- 2.4c: kubeconfigs in My secrets (Jerem, 17 December 16:06)

class KubeIn(BaseModel):
    """A kubeconfig, dropped or pasted. Never kept in a log; what it says without its secrets is kept beside it."""
    name: str = Field("", max_length=120)
    purpose: str = Field("", max_length=200)
    text: str = Field(min_length=10, max_length=300_000)


def _kube_public(sm: dict, purpose: str) -> str:
    return json.dumps({**sm, "purpose": purpose.strip()[:200]}, ensure_ascii=False)


@router.post("/secrets/kubeconfig")
def add_kubeconfig(body: KubeIn, c: Ctx = Depends(signed_in)):
    """Add a kubeconfig: POST /api/secrets/kubeconfig. Anyone signed in, for themselves only.

    Checked first (YAML or JSON, kind Config, each context with its cluster and its user, 256 KB at most), then sealed whole. A command it
    holds stays text: IT Factory never runs it. Activity: "Personal secret saved" (kubeconfig), never its name or content.
    """
    cfg = kubeconfig.parse(body.text)
    sm = kubeconfig.summary(cfg)
    name = body.name.strip() or sm["current"] or (sm["contexts"][0]["name"] if sm["contexts"] else "kubeconfig")
    x = store(c, name, "kubeconfig", body.text, _kube_public(sm, body.purpose))
    x.expires = kubeconfig.expires(sm)
    c.audit("Personal secret saved", "", "kubeconfig")
    return c.done(id=x.id)


@router.put("/secrets/{secret_id}/kubeconfig")
def replace_kubeconfig(secret_id: str, body: KubeIn, c: Ctx = Depends(signed_in)):
    """Replace a kubeconfig with a new file: PUT /api/secrets/{secret_id}/kubeconfig. Its owner only. Activity: "Personal secret replaced"."""
    x = _mine(c, secret_id)
    if x.type != "kubeconfig":
        raise Stop(400, "This secret is not a kubeconfig.")
    cfg = kubeconfig.parse(body.text)
    sm = kubeconfig.summary(cfg)
    x.secret = crypto.box().seal(body.text, f"personal secret:{x.id}")
    x.public = _kube_public(sm, body.purpose or json.loads(x.public or "{}").get("purpose", ""))
    x.expires = kubeconfig.expires(sm)
    if body.name.strip():
        x.name = body.name.strip()[:120]
    c.audit("Personal secret replaced", "", "kubeconfig")
    return c.done()


class KubeGet(BaseModel):
    """What the browser asks of a kubeconfig: the file with its keys hidden, the whole file (Show the key, Copy, Download), or one context."""
    how: str = Field("hidden", pattern="^(hidden|show|copy|download|context)$")
    context: str = Field("", max_length=253)


@router.post("/secrets/{secret_id}/kubeconfig/get")
def get_kubeconfig(secret_id: str, body: KubeGet, c: Ctx = Depends(signed_in)):
    """A kubeconfig, for its owner: POST /api/secrets/{secret_id}/kubeconfig/get.

    Activity: "Kubeconfig shown", "Kubeconfig copied", "Kubeconfig downloaded" (and one context), never its name or content.
    """
    x = _mine(c, secret_id)
    if x.type != "kubeconfig":
        raise Stop(400, "This secret is not a kubeconfig.")
    action = {"hidden": "Kubeconfig shown, keys hidden", "show": "Kubeconfig shown", "copy": "Kubeconfig copied", "download": "Kubeconfig downloaded",
              "context": "Kubeconfig downloaded, one context"}[body.how]
    if config.READONLY:  # 2.4b: the line first, and the keeper opens it for this person
        readonly.first_the_line(c, action, "", "kubeconfig")
    text = crypto.box().unseal(x.secret, f"personal secret:{x.id}")
    if not config.READONLY:
        c.audit(action, "", "kubeconfig")
        c.s.commit()
    cfg = kubeconfig.parse(text)
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", x.name).strip("-") or "kubeconfig"
    if body.how == "hidden":
        return {"text": kubeconfig.hidden(cfg)}
    if body.how == "context":
        return {"text": kubeconfig.cut(cfg, body.context), "name": f"{safe}-{re.sub(r'[^A-Za-z0-9._-]+', '-', body.context)}.yaml"}
    return {"text": text, "name": f"{safe}.yaml"}


@router.delete("/secrets/{secret_id}")
def delete_secret(secret_id: str, c: Ctx = Depends(signed_in)):
    """Delete secret: DELETE /api/secrets/{secret_id}. Anyone signed in.

    Activity: "Personal secret deleted".
    """
    x = _mine(c, secret_id)
    c.audit("Personal secret deleted", "", x.type)
    c.s.delete(x)
    return c.done()


@router.get("/admin/prism-passwords")
def prism_passwords(c: Ctx = Depends(admin)):
    """2.7e: what each Prism Central says of its system users: the admin of the Prism Central and of each cluster, nutanix, AHV, IPMI.

    When each password was changed, when it ends, whether it is still the one Nutanix ships, and the vault account kept for it. Reading
    only: no password is read, none is changed. Admins only.
    """
    from .. import prismpw

    return prismpw.view(c)
