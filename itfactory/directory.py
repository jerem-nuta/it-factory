"""Sign-in and group lookup in Active Directory and LDAP. Every connection is encrypted and the server's certificate is checked."""

import contextlib
import datetime as dt
import logging
import re
import ssl
import time

from ldap3 import BASE, NONE, SUBTREE, Connection, Server, Tls
from ldap3.core.exceptions import (LDAPBindError, LDAPCertificateError, LDAPException, LDAPInvalidCredentialsResult,
                                   LDAPSocketOpenError, LDAPStartTLSError)
from ldap3.core.tls import check_hostname
from ldap3.utils.conv import escape_filter_chars

from . import web

log = logging.getLogger("itfactory")
TIMEOUT = 5
AD, LDAP = "Active Directory", "LDAP"
NESTED = "1.2.840.113556.1.4.1941"  # Active Directory: also look inside groups that are members of groups
_down: dict[str, float] = {}  # servers that did not answer, tried last for one minute


class DirectoryProblem(Exception):
    """The directory cannot be used at the moment. The message is for admins."""


class MustChange(Exception):
    """2.2: AD says the password is right but has expired (532) or must be changed at this logon (773)."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class AccountRefused(Exception):
    """2.2: AD refuses the account itself: locked (775), disabled (533), account expired (701). The message is for the person."""

    TEXT = {"775": "Your account is locked after too many wrong passwords. It unlocks by itself after a while, or ask the directory team.",
            "533": "Your account is disabled in the directory. Ask your manager or the directory team.",
            "701": "Your account has reached its end date in the directory. Ask your manager to extend it."}

    def __init__(self, code: str):
        super().__init__(self.TEXT.get(code, "The directory refused this account."))
        self.code = code


def ad_code(e: Exception) -> str:
    """The reason code AD puts in a refused sign-in: "... AcceptSecurityContext error, data 773, v1db1" gives 773."""
    m = re.search(r"\bdata ([0-9a-f]{3,4})\b", str(getattr(e, "message", "") or e))
    return m.group(1) if m else ""


class Directory:
    """Settings of one directory, with its password opened."""

    def __init__(self, id: str, name: str, type: str, config: dict, password: str, extra_ca: str = ""):
        self.id, self.name, self.type, self.config, self.password = id, name, type, config, password
        self.ca = "\n".join(x for x in (config.get("ca", ""), extra_ca) if x.strip())

    @property
    def is_ad(self) -> bool:
        return self.type == AD

    @property
    def base(self) -> str:
        return self.config.get("base", "").strip() or ",".join("DC=" + p for p in self.name.split("."))

    @property
    def login_attribute(self) -> str:
        return re.sub(r"[^A-Za-z0-9-]", "", self.config.get("attr", "")) or ("sAMAccountName" if self.is_ad else "uid")

    @property
    def starttls(self) -> bool:
        return self.config.get("enc") == "StartTLS"

    def servers(self) -> list[tuple[str, int]]:
        out = []
        for text in self.config.get("servers", []):
            host, _, port = text.strip().partition(":")
            if host:
                out.append((host, int(port) if port.isdigit() else (389 if self.starttls else 636)))
        return sorted(out, key=lambda s: time.monotonic() - _down.get(f"{s[0]}:{s[1]}", -1e9) < 60)


class _Tls(Tls):
    """ldap3's TLS, with the certificate check of every other call of IT Factory (web.tls).

    The system CAs and the published ones, where a published sub CA is enough. 2.4f: ldap3 built its own check, which also
    wanted the root CA above a sub CA, so the directory failed while Certificates said "Calls to it will work" (Jerem's first
    install, 18 December 13:02).
    """

    def wrap_socket(self, connection, do_handshake=False):
        ctx = web.tls(self.ca_certs_data or "")
        ctx.check_hostname = False  # ldap3 checks the name just below, as it always did
        wrapped = ctx.wrap_socket(connection.socket, server_side=False, do_handshake_on_connect=do_handshake, server_hostname=self.sni)
        if do_handshake:
            check_hostname(wrapped, connection.server.host, self.valid_names)
        connection.socket = wrapped


def _open(d: Directory, host: str, port: int, user: str, password: str, write: bool = False) -> Connection:
    tls = _Tls(validate=ssl.CERT_REQUIRED, ca_certs_data=d.ca or None, sni=host)
    server = Server(host, port=port, use_ssl=not d.starttls, tls=tls, get_info=NONE, connect_timeout=TIMEOUT)
    c = Connection(server, user=user, password=password, receive_timeout=TIMEOUT * 2, raise_exceptions=True, read_only=not write,
                   auto_referrals=False, client_strategy="SYNC")
    try:
        c.open()
        if d.starttls:
            c.start_tls()
        c.bind()
        return c
    except BaseException:
        with contextlib.suppress(Exception):
            c.unbind()
        raise


def _why(e: Exception) -> str:
    text = str(e)
    if isinstance(e, LDAPCertificateError) or "certificate" in text.lower() or "doesn't match" in text:
        if "match" in text:
            return "its certificate is for another name"
        if "expired" in text:
            return "its certificate has expired"
        return "its certificate is not signed by a trusted CA"
    if isinstance(e, LDAPInvalidCredentialsResult):
        return "it refused the service account or its password"
    if isinstance(e, LDAPStartTLSError):
        return "it refused StartTLS"
    if "refused" in text:
        return "it refused the connection"
    if "getaddrinfo" in text or "invalid server address" in text or "name resolution" in text.lower() or "Name or service" in text:
        return "its name is unknown to the DNS"
    if "timed out" in text or "timeout" in text.lower():
        return "it does not answer"
    return "it does not answer" if isinstance(e, LDAPSocketOpenError) else f"unexpected answer: {_plain(text)[:120]}"


def _plain(text: str) -> str:
    """Text that can always be sent to a browser."""
    return text.encode("utf-8", "replace").decode()


def _unexpected(e: Exception) -> str:
    """An error nothing here foresaw, in words: its kind and what it says, for whoever reads the page."""
    return f"unexpected error, {type(e).__name__}: {_plain(str(e))[:160]}. The log of the server has the details"


@contextlib.contextmanager
def service(d: Directory, write: bool = False, user: str | None = None, password: str | None = None, first: tuple[str, int] | None = None):
    """A connection signed in with the service account, on the first server that answers.

    2.2: `write` opens it for changes (a password change), `user` and `password` sign in with another account
    (the account that resets passwords), `first` tries that server first (the PDC emulator).
    """
    problems, conn = [], None
    servers = d.servers()
    if first and first in servers:
        servers = [first] + [x for x in servers if x != first]
    for host, port in servers:
        try:
            conn = _open(d, host, port, d.config.get("user", "") if user is None else user, d.password if password is None else password, write)
            _down.pop(f"{host}:{port}", None)
            break
        except LDAPInvalidCredentialsResult as e:
            if user is None:  # the service account itself: the same on every server
                _down[f"{host}:{port}"] = time.monotonic()
                problems.append(f"{host}: {_why(e)}")
                continue
            raise DirectoryProblem(f"{host}: it refused {user} or its password") from None
        except (LDAPException, OSError, ssl.SSLError, ValueError) as e:
            _down[f"{host}:{port}"] = time.monotonic()
            problems.append(f"{host}: {_why(e)}")
    if conn is None:
        raise DirectoryProblem("; ".join(problems) or "No server is set.")
    try:
        conn.itfactory_server = (conn.server.host, conn.server.port)
        yield conn
    finally:
        with contextlib.suppress(Exception):
            conn.unbind()


def _search(conn: Connection, base: str, query: str, attributes: list[str], scope=SUBTREE, limit: int = 0, page: int = 500) -> list[dict]:
    """All results, page by page, without referrals."""
    out, cookie = [], None
    while True:
        try:
            conn.search(base, query, search_scope=scope, attributes=attributes, paged_size=page, paged_cookie=cookie)
        except LDAPException as e:
            if out:
                break
            raise DirectoryProblem(f"The search failed: {str(e)[:150]}") from None
        out += [r for r in conn.response or [] if r.get("type") == "searchResEntry"]
        cookie = (conn.result.get("controls") or {}).get("1.2.840.113556.1.4.319", {}).get("value", {}).get("cookie")
        if not cookie or (limit and len(out) >= limit):
            break
    return out[:limit] if limit else out


def _one(entry: dict, name: str) -> str:
    v = entry["attributes"].get(name)
    if isinstance(v, (list, tuple)):
        v = v[0] if v else ""
    return v.decode(errors="replace") if isinstance(v, bytes) else str(v or "")


def _many(entry: dict, name: str) -> list[str]:
    v = entry["attributes"].get(name) or []
    return [str(x) for x in (v if isinstance(v, (list, tuple)) else [v])]


def _sid(entry: dict) -> str:
    """Windows security identifier, as text."""
    raw = (entry.get("raw_attributes", {}).get("objectSid") or [b""])[0]
    if len(raw) < 12:
        return ""
    parts = [int.from_bytes(raw[i:i + 4], "little") for i in range(8, 8 + 4 * raw[1], 4)]
    return "-".join(str(x) for x in ("S", raw[0], int.from_bytes(raw[2:8], "big"), *parts))


def rdn(dn: str) -> str:
    """The first name in a DN: CN=Admins,OU=Groups,... gives Admins."""
    first = re.split(r"(?<!\\),", dn, maxsplit=1)[0]
    value = first.partition("=")[2]
    return re.sub(r"\\(.)", r"\1", value)


def _person_filter(d: Directory) -> str:
    return "(&(objectCategory=person)(objectClass=user))" if d.is_ad else "(|(objectClass=person)(objectClass=posixAccount))"


_PERSON = {True: ["sAMAccountName", "userPrincipalName", "displayName", "cn", "userAccountControl", "lockoutTime", "pwdLastSet", "memberOf",
                  "primaryGroupID", "objectSid", "msDS-User-Account-Control-Computed", "msDS-UserPasswordExpiryTimeComputed"],
           False: ["uid", "cn", "displayName", "memberOf", "nsAccountLock", "krbPrincipalName"]}


def find_person(conn: Connection, d: Directory, login: str) -> dict | None:
    safe = escape_filter_chars(login)
    who = f"({d.login_attribute}={safe})"
    if d.is_ad:
        who = f"(|{who}(userPrincipalName={safe})(userPrincipalName={safe}@{escape_filter_chars(d.name)}))"
    attributes = list(dict.fromkeys([*_PERSON[d.is_ad], d.login_attribute]))
    found = _search(conn, d.base, f"(&{_person_filter(d)}{who})", attributes, limit=3)
    if len(found) > 1:
        raise DirectoryProblem(f"{login} matches several people in {d.name}.")
    return found[0] if found else None


def state_of(d: Directory, entry: dict) -> str:
    """Enabled, Disabled, Locked or Password expired."""
    if not d.is_ad:
        return "Disabled" if _one(entry, "nsAccountLock").lower() == "true" else "Enabled"
    flags = lambda n: int(_one(entry, n) or 0) if (_one(entry, n) or "0").lstrip("-").isdigit() else 0  # noqa: E731
    computed = flags("msDS-User-Account-Control-Computed")
    if flags("userAccountControl") & 0x2:
        return "Disabled"
    if computed & 0x10:
        return "Locked"
    if computed & 0x800000:
        return "Password expired"
    return "Enabled"


def groups_of(conn: Connection, d: Directory, entry: dict) -> list[str]:
    """Every group this person is in, including through other groups."""
    dn = escape_filter_chars(entry["dn"])
    if d.is_ad:
        names = {_one(g, "sAMAccountName") for g in _search(conn, d.base, f"(&(objectClass=group)(member:{NESTED}:={dn}))", ["sAMAccountName"])}
        sid, primary = _sid(entry), _one(entry, "primaryGroupID")
        if sid and primary:  # "Domain Users" is not listed as a normal membership
            main = f"{sid.rpartition('-')[0]}-{primary}"
            names |= {_one(g, "sAMAccountName") for g in _search(conn, d.base, f"(&(objectClass=group)(objectSid={main}))", ["sAMAccountName"])}
    else:
        uid = escape_filter_chars(_one(entry, d.login_attribute))
        found = _search(conn, d.base, f"(|(member={dn})(uniqueMember={dn})(memberUid={uid}))", ["cn"])
        names = {_one(g, "cn") for g in found} | {rdn(g) for g in _many(entry, "memberOf")}
    return sorted(n for n in names if n)


def group_dns(conn: Connection, d: Directory, entry: dict) -> list[str]:
    """2.6b: the DN of every group this person is in, including through other groups: to compare them with the groups of a Prism Central."""
    dn = escape_filter_chars(entry["dn"])
    if not d.is_ad:
        uid = escape_filter_chars(_one(entry, d.login_attribute))
        return [g["dn"] for g in _search(conn, d.base, f"(|(member={dn})(uniqueMember={dn})(memberUid={uid}))", ["cn"])] + _many(entry, "memberOf")
    out = [g["dn"] for g in _search(conn, d.base, f"(&(objectClass=group)(member:{NESTED}:={dn}))", ["cn"])]
    sid, primary = _sid(entry), _one(entry, "primaryGroupID")
    if sid and primary:  # "Domain Users" is not listed as a normal membership
        out += [g["dn"] for g in _search(conn, d.base, f"(&(objectClass=group)(objectSid={sid.rpartition('-')[0]}-{primary}))", ["cn"])]
    return out


def check_password(d: Directory, dn: str, password: str, server: tuple[str, int]) -> bool:
    """Sign in as this person. An empty password is always refused: LDAP would accept it as anonymous."""
    if not password.strip("\0") or not dn:
        return False
    try:
        c = _open(d, *server, dn, password)
    except (LDAPInvalidCredentialsResult, LDAPBindError) as e:
        code = ad_code(e) if d.is_ad else ""
        if code in ("532", "773"):  # AD gives these only when the password is right
            raise MustChange(code) from None
        if code in AccountRefused.TEXT:
            raise AccountRefused(code) from None
        return False
    except LDAPException as e:
        if getattr(e, "result", None) in (19, 49, 50, 53):  # refused: locked, disabled, outside allowed hours...
            return False
        raise DirectoryProblem(f"{server[0]}: {_why(e)}") from None
    except (OSError, ssl.SSLError) as e:
        raise DirectoryProblem(f"{server[0]}: {_why(e)}") from None
    c.unbind()
    return True


def sign_in(d: Directory, login: str, password: str) -> dict | None:
    """The person's name and groups, or None if the name or the password is wrong."""
    login = login.strip()
    if "\\" in login:
        login = login.rpartition("\\")[2]
    if login.lower().endswith("@" + d.name.lower()):
        login = login[: -len(d.name) - 1]
    if not login or not password:
        return None
    with service(d) as conn:
        entry = find_person(conn, d, login)
        if entry is None or state_of(d, entry) == "Disabled":
            return None
        try:
            ok = check_password(d, entry["dn"], password, conn.itfactory_server)
        except MustChange as e:
            e.dn = entry["dn"]  # for the change at sign-in (2.2)
            raise
        if not ok:
            return None
        name = _one(entry, d.login_attribute).lower()
        return {"login": name, "id": f"{name}@{d.name.lower()}", "upn": _one(entry, "userPrincipalName"), "dn": entry["dn"],
                "name": _one(entry, "displayName") or _one(entry, "cn") or name, "groups": groups_of(conn, d, entry),
                "ends": password_ends(entry) if d.is_ad else None}


def filetime(raw) -> dt.datetime | None:
    """An AD date (100-nanosecond steps since 1601, as text, a number, or a datetime from ldap3), in UTC. None for never or not set."""
    if isinstance(raw, (list, tuple)):
        raw = raw[0] if raw else None
    if isinstance(raw, dt.datetime):
        return raw.astimezone(dt.UTC) if 1601 < raw.year < 9000 else None
    try:
        v = int(raw)
    except (TypeError, ValueError):
        return None
    if v <= 0 or v >= 0x7FFFFFFFFFFFFFFF:
        return None
    return dt.datetime(1601, 1, 1, tzinfo=dt.UTC) + dt.timedelta(microseconds=v // 10)


def password_ends(entry: dict) -> str | None:
    """2.2: when the AD password ends, from msDS-UserPasswordExpiryTimeComputed (AD works it out, fine-grained policies included).

    None when it never ends. Returned as an ISO date and time in UTC.
    """
    when = filetime(entry["attributes"].get("msDS-UserPasswordExpiryTimeComputed"))
    return when.isoformat(timespec="seconds") if when else None


# ---------- for the admin pages

def _group_filter(d: Directory) -> str:
    return "(objectClass=group)" if d.is_ad else "(|(objectClass=groupOfNames)(objectClass=groupOfUniqueNames)(objectClass=posixGroup)(objectClass=ipausergroup))"


def list_groups(d: Directory, search: str = "", limit: int = 400) -> list[dict]:
    name = "sAMAccountName" if d.is_ad else "cn"
    safe = escape_filter_chars(search.strip())
    query = f"(&{_group_filter(d)}({name}=*{safe}*))" if safe else _group_filter(d)
    with service(d) as conn:
        found = _search(conn, d.base, query, [name, "member"] if d.is_ad else [name, "member", "uniqueMember", "memberUid"], limit=limit)
    out = []
    for g in found:
        dn = g["dn"]
        parent = re.split(r"(?<!\\),", dn, maxsplit=1)[1] if "," in dn else ""
        count = len(_many(g, "member")) + (0 if d.is_ad else len(_many(g, "uniqueMember")) + len(_many(g, "memberUid")))
        out.append({"n": _one(g, name), "dn": dn, "ou": rdn(parent) or parent, "m": count})
    return sorted((g for g in out if g["n"]), key=lambda g: g["n"].lower())


def find_groups(d: Directory, search: str = "", limit: int = 20) -> list[dict]:
    """2.5c: the groups whose name starts with this text, then those that hold it, for a list under a box while someone types.

    Light: the name only, never the members (list_groups counts them, for Groups and rights).
    """
    name = "sAMAccountName" if d.is_ad else "cn"
    safe = escape_filter_chars(search.strip())
    out: dict[str, dict] = {}
    with service(d) as conn:
        for text in ([f"{safe}*", f"*{safe}*"] if safe else ["*"]):
            for g in _search(conn, d.base, f"(&{_group_filter(d)}({name}={text}))", [name], limit=limit, page=limit):
                parent = re.split(r"(?<!\\),", g["dn"], maxsplit=1)[1] if "," in g["dn"] else ""
                if _one(g, name):
                    out.setdefault(_one(g, name).lower(), {"n": _one(g, name), "ou": rdn(parent) or parent, "first": text[0] != "*" or not safe})
            if len(out) >= limit:
                break
    return [{"n": g["n"], "ou": g["ou"]} for g in sorted(out.values(), key=lambda g: (not g["first"], g["n"].lower()))[:limit]]


def group_named(d: Directory, name: str) -> str:
    """2.5c: the name of this group as the directory writes it, or "" when there is none."""
    attr = "sAMAccountName" if d.is_ad else "cn"
    with service(d) as conn:
        found = _search(conn, d.base, f"(&{_group_filter(d)}({attr}={escape_filter_chars(name.strip())}))", [attr], limit=1, page=1)
    return _one(found[0], attr) if found else ""


def people_in(d: Directory, groups: list[str]) -> list[dict]:
    """Everyone in these groups, with their login, status and all their groups. Used by the export."""
    name = "sAMAccountName" if d.is_ad else "cn"
    people: dict[str, dict] = {}
    with service(d) as conn:
        for g in groups:
            found = _search(conn, d.base, f"(&{_group_filter(d)}({name}={escape_filter_chars(g)}))", [name, "member", "uniqueMember", "memberUid"]
                            if not d.is_ad else [name], limit=2)
            for group in found:
                dn = escape_filter_chars(group["dn"])
                if d.is_ad:
                    members = _search(conn, d.base, f"(&{_person_filter(d)}(memberOf:{NESTED}:={dn}))", _PERSON[True])
                else:
                    members = _search(conn, d.base, f"(&{_person_filter(d)}(memberOf={dn}))", list(dict.fromkeys([*_PERSON[False], d.login_attribute])))
                    have = {m["dn"].lower() for m in members}
                    for dn2 in _many(group, "member") + _many(group, "uniqueMember"):
                        if dn2.lower() not in have:
                            with contextlib.suppress(DirectoryProblem):
                                members += _search(conn, dn2, _person_filter(d), _PERSON[False], scope=BASE)
                    for uid in _many(group, "memberUid"):
                        e = find_person(conn, d, uid)
                        if e and e["dn"].lower() not in have:
                            members.append(e)
                for m in members:
                    p = people.setdefault(m["dn"].lower(), {"entry": m, "of": set()})
                    p["of"].add(g)
        out = []
        for p in people.values():
            e = p["entry"]
            login = _one(e, d.login_attribute)
            out.append({"dir": d.id, "name": _one(e, "displayName") or _one(e, "cn"), "sam": _one(e, "sAMAccountName"),
                        "login": _one(e, "userPrincipalName") or f"{login}@{d.name}", "status": state_of(d, e),
                        "groups": sorted(set(groups_of(conn, d, e)) | p["of"]), "of": sorted(p["of"])})
    return sorted(out, key=lambda x: x["name"].lower())


def test(d: Directory) -> list[dict]:
    """Try every server. Returns the steps shown on the Connection page."""
    steps = [{"t": t, "s": "Not tested", "ok": None} for t in
             ("Reach every server", "Check their certificates", "Sign in with the service account", "Find users and groups")]
    servers = d.servers()
    if not servers:
        steps[0].update(s="Add a server first", ok=False)
        return steps
    user = d.config.get("user", "").strip()
    known = bool(user and d.password) or not (user or d.is_ad)  # an LDAP server may let anyone read, AD does not
    reached, trusted, signed = [], [], []
    for host, port in servers:
        try:
            _open(d, host, port, user if known else "", d.password if known else "").unbind()
            reached.append(None), trusted.append(None)
            signed.append(None if known else "Type the service account and its password")  # 2.5c: the servers are tried without them
        except LDAPInvalidCredentialsResult as e:
            reached.append(None), trusted.append(None), signed.append(f"{host}: {_why(e)}")
        except (LDAPException, OSError, ssl.SSLError, ValueError) as e:
            why = _why(e)
            (trusted if "certificate" in why else reached).append(f"{host}: {why}")
        except Exception as e:  # 2.5c: a test says what went wrong, whatever it is; the log has the rest
            log.exception("Test of the directory %s, server %s", d.name, host)
            reached.append(f"{host}: {_unexpected(e)}")
    for step, result in zip(steps[:3], (reached, trusted, signed), strict=True):  # 2.4f: the fourth step, the search, comes after
        bad = list(dict.fromkeys(r for r in result if r))
        if bad:
            step.update(s="; ".join(bad), ok=False)
        elif result:
            step.update(s="Passed", ok=True)
    if steps[0]["ok"] is None and trusted:
        steps[0].update(s="Passed", ok=True)
    if any(r is None for r in signed):
        try:
            with service(d) as conn:
                users = _search(conn, d.base, _person_filter(d), [d.login_attribute], limit=1000)
                groups = _search(conn, d.base, _group_filter(d), ["cn"], limit=1000)
            steps[3].update(s=f"{len(users)} people and {len(groups)} groups found" if users and groups else "Nothing found. Check the search base.", ok=bool(users and groups))
        except DirectoryProblem as e:
            steps[3].update(s=str(e), ok=False)
        except Exception as e:  # 2.5c: as above
            log.exception("Test of the directory %s, its search", d.name)
            steps[3].update(s=_unexpected(e), ok=False)
    return steps
