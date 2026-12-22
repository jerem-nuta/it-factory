"""2.6b: may the account that writes really write on this Prism Central?

Jerem, 20 December 2026, 20:22: "the task failed because wrong account for pc admin account (it used the read only account). Two way : blocked if
there is an issue of the account". Test it only read something, so the account of the readings passed, and its first delete was refused.

Two things are known, and both stop an operation at its check, before the last button:

- **The role.** Prism Central says who has which role (v4 iam: authn/users, authn/user-groups, authz/authorization-policies, authz/roles, which a
  Prism Viewer may read too). An account whose roles are all Nutanix's own viewers only reads. A role can also come from a group of the
  directory: the groups of the account are asked to the directory, by their whole DN. What cannot be read is not guessed: can is None.
- **A refusal.** A write answered 403 is kept, with the part of the API that refused: the same kind of operation is stopped until the account
  changes, Test it is pressed, or a write of that kind passes.

An admin may say that the account writes, whatever its role says (Settings): IT Factory read the roles of a Prism Central it does not know.
"""

import contextlib
import contextvars
import datetime as dt
import re

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from . import db, directory, ntnxapi, prismnet
from .core import get_setting
from .net import Refused
from .tables import Account, Directory, Element, Setting

KEY = "itops_may"
FRESH, UNSURE = dt.timedelta(minutes=10), dt.timedelta(minutes=1)  # a role that may write, and one not known, are asked again after that; one that may not, each time
ADMINS = ("super admin", "prism admin", "internal super admin")
WRITES = ("POST", "PUT", "PATCH", "DELETE")
PAGES = 20  # of 100
# the part of the API a step writes in: what it does, or what it deletes or creates again
AREA = {"rename": "networking", "subnet": "networking", "container": "clustermgmt", "move": "vmm", "tag": "vmm", "category": "prism",
        "policy": "microseg", "mode": "microseg", "rules": "microseg", "protect": "datapolicies", "ppcats": "datapolicies", "vg": "volumes", "plan": "nutanix", "planmap": "nutanix", "dr": "nutanix"}
NOTED: contextvars.ContextVar = contextvars.ContextVar("what a step was refused", default=None)


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def _keep(pc: str, acc: str, **new) -> dict:
    """Keep what is known of a Prism Central, in a transaction of its own: the one of the page may be undone."""
    with db.session() as s:
        s.execute(insert(Setting).values(key=KEY, value={}).on_conflict_do_nothing())
        kept = s.get(Setting, KEY, with_for_update=True)
        row = kept.value.get(pc) or {}
        row = (row if row.get("acc") == acc else {"acc": acc}) | new
        kept.value = {**kept.value, pc: row}
        s.commit()
    return row


def _all(s) -> dict:
    """What is kept, read in the database now: another transaction writes it."""
    return s.scalar(select(Setting.value).where(Setting.key == KEY)) or {}


def known(s, pc: str, acc: str) -> dict:
    """What is known of this account there; nothing of another one."""
    row = _all(s).get(pc) or {}
    return row if row.get("acc") == acc else {}


# ---------- the refusals


def area_of(st: dict) -> str:
    """The part of the API a step writes in."""
    return AREA.get(st.get("what") if st["do"] in ("delete", "again") else st["do"], "")


def places(steps: list[dict]) -> dict[str, set[str]]:
    """Where these steps write: Prism Central (its id) -> the parts of its API."""
    from . import itops

    out: dict[str, set[str]] = {}
    for st in steps:
        if itops.own_step(st) or itops.in_vcenter(st) or st["do"] in ("network", "setting"):
            continue
        at = st["st"] if st["do"] == "dr" else st
        for i in at.get("pcs") or [at.get("pc")]:
            if i:
                out.setdefault(i, set()).add(area_of(st))
    return out


def watch(get, pc: str, acc: str):
    """The same get: a write that Prism Central answers 403 is kept, and one that passes ends what was kept."""

    def call(method: str, path: str, body: dict | None = None, headers: dict | None = None):
        st, ans, hdrs = get(method, path, body, headers)
        if method in WRITES and not path.endswith("/list"):  # v3 reads its lists with a POST
            area = path.split("/")[2] if path.count("/") > 2 else ""
            if st == 403:
                _refused(pc, acc, area, prismnet._error(ans))
            elif 200 <= st < 300:
                _passed(pc, acc, area)
        return st, ans, hdrs

    return call


def _refused(pc: str, acc: str, area: str, said: str) -> None:
    if NOTED.get() is not None:
        NOTED.get().append(said)
    with db.session() as s:
        no = dict(known(s, pc, acc).get("no") or {})
    _keep(pc, acc, no=no | {area: {"at": _now().isoformat(timespec="seconds"), "said": said[:200]}})


def _passed(pc: str, acc: str, area: str) -> None:
    with db.session() as s:
        row = known(s, pc, acc)
    if area in (row.get("no") or {}):
        _keep(pc, acc, no={k: v for k, v in row["no"].items() if k != area})


# ---------- the role


def _ids(x) -> set[str]:
    """The ids of a filter of Prism Central: {"anyof": [...]}, {"eq": "..."}, a list, or one id."""
    if isinstance(x, dict):
        return set().union(*(_ids(v) for v in x.values())) if x else set()
    if isinstance(x, list):
        return set().union(*(_ids(v) for v in x)) if x else set()
    return {str(x)} if x else set()


def _who(policy: dict) -> tuple[set[str], set[str]]:
    """The users and the groups an authorization policy is for."""
    users, groups = set(), set()
    for i in policy.get("identities") or []:
        i = i.get("$reserved") or i if isinstance(i, dict) else {}
        u = i.get("user") if isinstance(i.get("user"), dict) else {}
        users |= _ids(u.get("uuid"))
        groups |= _ids(u.get("group")) | _ids((i.get("usergroup") or i.get("user_group") or {}))
    return users, groups


def _list(get, v: str, what: str, query: str = "") -> list[dict]:
    """A whole list of the part iam. Refused when it is not read whole: half of the roles would be a wrong answer."""
    out = []
    for page in range(PAGES):
        st, ans, _ = get("GET", f"/api/iam/{v}/{what}?$page={page}&$limit=100{query}")
        if st != 200:
            raise Refused(f"it answered {st} to {what}")
        rows = [x for x in ans.get("data") or [] if isinstance(x, dict)]
        out += rows
        total = (ans.get("metadata") or {}).get("totalAvailableResults")
        if len(rows) < 100 or (isinstance(total, int) and len(out) >= total):
            return out
    raise Refused(f"{what} is too long")


def _dn(text: str) -> str:
    """A DN to compare: small letters, no space around its commas and its equals."""
    return re.sub(r"\s*([,=])\s*", r"\1", text.strip().lower())


def _groups(s, login: str) -> set[str] | None:
    """The DNs of the groups of an account of the directory, the ones inside others too. None: no directory says it."""
    from .routes.sign_in import open_directory

    name, _, domain = login.partition("@")
    if "\\" in login:
        domain, _, name = login.partition("\\")
    for d in s.scalars(select(Directory).where(Directory.on.is_(True))):
        conf = open_directory(s, d)
        if domain and conf.is_ad and domain.lower() not in (conf.name.lower(), conf.name.split(".")[0].lower()):
            continue
        try:
            with directory.service(conf) as conn:
                who = directory.find_person(conn, conf, login if "@" in login else name) or directory.find_person(conn, conf, name)
                if who is not None:
                    return {_dn(x) for x in directory.group_dns(conn, conf, who)}
        except directory.DirectoryProblem:
            continue
    return None


def _short(login: str) -> str:
    """A login without its domain, in small letters."""
    return login.rpartition("\\")[2].partition("@")[0].lower()


def role(s, get, login: str) -> dict:
    """{"can": True, False or None, "roles": [names], "said": why it is not known}."""
    try:
        v = ntnxapi.TESTED
        st, ans, _ = get("GET", f"/api/iam/{v}/authn/users?$page=0&$limit=1&$filter=username eq '{login.replace(chr(39), chr(39) * 2)}'")
        if st == 404:
            v = ntnxapi.asked(get, "iam") or v
        mine = [x for x in ans.get("data") or [] if isinstance(x, dict) and str(x.get("username") or "").lower() == login.lower()] if st == 200 else []
        if not mine:  # the filter minds the case, and the name can be there with or without its domain
            short = _short(login)
            users = _list(get, v, "authn/users")
            mine = [x for x in users if str(x.get("username") or "").lower() == login.lower()]
            if not mine:
                near = [x for x in users if _short(str(x.get("username") or "")) == short]
                mine = near if len(near) == 1 else []
        if not mine:
            return {"can": None, "roles": [], "said": "it is not in the list of users"}
        me = str(mine[0].get("extId") or "")
        names = {str(x.get("extId") or ""): x for x in _list(get, v, "authz/roles")}
        direct, by_group = set(), {}
        for p in _list(get, v, "authz/authorization-policies"):
            users_, groups_ = _who(p)
            r = str(p.get("role") or "")
            if me in users_:
                direct.add(r)
            for g in groups_:
                by_group.setdefault(g, set()).add(r)
        got = set(direct)
        more = {g for g, rs in by_group.items() if any(not _reads(names.get(r)) for r in rs)}
        if by_group and (more or not direct) and not any(_admin(names.get(r)) for r in direct) and str(mine[0].get("userType") or "").upper() not in ("LOCAL", "SERVICE_ACCOUNT"):
            dns = {str(x.get("extId") or ""): _dn(str(x.get("distinguishedName") or "")) for x in _list(get, v, "authn/user-groups")}
            mine_ = _groups(s, login)
            if mine_ is None or any(not dns.get(g) for g in (more or by_group)):
                return {"can": None, "roles": _names(names, got), "said": "its groups could not be read"}
            for g in by_group:
                if dns.get(g) in mine_:
                    got |= by_group[g]
    except Refused as e:
        return {"can": None, "roles": [], "said": str(e)}
    if not got:
        return {"can": None, "roles": [], "said": "no role names it"}
    if any(_admin(names.get(r)) for r in got):
        can = True
    elif all(_reads(names.get(r)) for r in got):
        can = False
    else:
        can = None
    return {"can": can, "roles": _names(names, got), "said": "" if can is not None else "it is a role IT Factory does not know"}


def _name(r: dict | None) -> str:
    return str((r or {}).get("displayName") or "").strip()


def _names(names: dict, ids: set[str]) -> list[str]:
    return sorted({_name(names.get(i)) or "a role with no name" for i in ids})[:6]


def _admin(r: dict | None) -> bool:
    return _name(r).lower() in ADMINS


def _reads(r: dict | None) -> bool:
    """One of Nutanix's own roles that only read: Prism Viewer, Disaster Recovery Viewer, Flow Viewer... One made by hand is not judged by its name."""
    return bool(r) and bool(r.get("isSystemDefined")) and _name(r).lower().endswith("viewer")


# ---------- what an operation asks


def look(s, pc: str, acc: str, get, login: str) -> dict:
    """Ask the role now, and keep it. An answer of another shape than the one expected says nothing: it never stops the page that asks."""
    try:
        got = role(s, get, login)
    except httpx.HTTPError:
        raise
    except Exception:  # noqa: BLE001
        got = {"can": None, "roles": [], "said": "its role could not be read"}
    return _keep(pc, acc, at=_now().isoformat(timespec="seconds"), **got)


def _said(roles: list[str]) -> str:
    return f"its role{'s' if len(roles) > 1 else ''} there {'are' if len(roles) > 1 else 'is'} {' and '.join(roles)}"


def stops(s, pc: Element, acc: str, areas: set[str]) -> str:
    """Why nothing may be written on this Prism Central with this account, or an empty text. A Prism Central that does not answer says nothing here."""
    from . import itops

    a = s.get(Account, acc) if acc else None
    if a is None:
        return ""
    row = known(s, pc.id, acc)
    keep = FRESH if row.get("can") is True else UNSURE if row.get("can") is None and not row.get("no") else None
    if keep is None or not row.get("at") or _now() - dt.datetime.fromisoformat(row["at"]) >= keep:
        with contextlib.suppress(Refused, httpx.HTTPError):
            with itops.writer(s, pc.id, acc) as get:
                row = look(s, pc.id, acc, get, a.name)
    if row.get("can") is False and itops.setting(s).get("sure") != acc:
        return f"{a.label} only reads on {pc.name}: {_said(row['roles'])}. Choose another account in IT operations, Settings, or give it Prism Admin in {pc.name}."
    if row.get("can") is not True:
        for k, x in (row.get("no") or {}).items():
            if k in areas:
                return (f"{pc.name} refused {a.label} the last time it wrote this, {_when(x['at'])}" + (f" ({x['said']})" if x["said"] else "")
                        + f". Give it Prism Admin in {pc.name}, then press Test it in IT operations, Settings, or choose another account there.")
    return ""


def warns(s, pc: Element, acc: str, areas: set[str]) -> str:
    """An account with the right role was refused the last time: an approval policy, or a policy for some clusters only."""
    row = known(s, pc.id, acc)
    if row.get("can") is True:
        for k, x in (row.get("no") or {}).items():
            if k in areas:
                return (f"{pc.name} refused this the last time, {_when(x['at'])}" + (f": {x['said']}" if x["said"] else "")
                        + ". The role of the account is the right one: look for an approval policy there.")
    return ""


def _when(at: str) -> str:
    from .state import ZONE

    t = dt.datetime.fromisoformat(at).astimezone(ZONE)
    return f"on {t.day} {t:%B at %H:%M}"


def tried(s, pc: Element, acc: str, get, login: str) -> dict:
    """Test it, for one Prism Central: the role asked now, and the refusals forgotten. {"may": True, False or None, "role", "said"}."""
    row = look(s, pc.id, acc, get, login)
    if row["can"] is not False and row.get("no"):
        row = _keep(pc.id, acc, no={})
    role_ = " and ".join(row["roles"])
    if row["can"] is True:
        return {"may": True, "role": role_, "said": f"Signs in, every part answers, and it may write: {_said(row['roles'])}."}
    if row["can"] is False:
        return {"may": False, "role": role_, "said": f"Signs in, but it only reads: {_said(row['roles'])}. Give it Prism Admin there, or choose another account."}
    return {"may": None, "role": role_, "said": "Signs in, and every part answers. IT Factory cannot say if it may write: "
            + (f"{_said(row['roles'])}, and " if row["roles"] else "") + f"{row['said'] or 'its role is not known'}. The first change will tell."}


def only_reads(s, acc: str) -> list[dict]:
    """The Prism Centrals where this account only reads, as last seen: [{"pc", "roles"}]."""
    if not acc or (get_setting(s, "itops") or {}).get("sure") == acc:
        return []
    cfg = _all(s)
    return [{"pc": e.name, "roles": cfg[e.id]["roles"]} for e in sorted(s.scalars(select(Element).where(Element.kind == "Prism Central")), key=lambda e: e.name.lower())
            if (cfg.get(e.id) or {}).get("acc") == acc and cfg[e.id].get("can") is False]
