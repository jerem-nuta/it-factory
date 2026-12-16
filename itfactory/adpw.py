"""AD passwords (2.2): a change with the current password, a reset by a delegated account, and the checks behind them.

Active Directory keeps the password in `unicodePwd`, which nobody can read and which it lets anyone write only over
an encrypted connection. Two writes exist:

- a change: "remove the current password, add this new one". AD checks the current one. AD gives the right to do it
  (Change Password) to everyone by default, so the read-only account of IT Factory can send it for a person who typed
  their current password, even an expired one;
- a reset: "replace it with this one". It needs the Reset Password right, which an admin gives to a separate account
  (`svc-it-factory-reset`) on the OUs that may be reset, with the rights to write `pwdLastSet` and `lockoutTime`.

Nothing here keeps a password: the caller gets the new one back and decides where it goes.
"""

import re
import secrets
import string
import struct
import uuid

from ldap3 import BASE, MODIFY_ADD, MODIFY_DELETE, MODIFY_REPLACE, SUBTREE
from ldap3.core.exceptions import (LDAPConstraintViolationResult, LDAPException, LDAPInsufficientAccessRightsResult, LDAPInvalidCredentialsResult,
                                   LDAPNoSuchObjectResult, LDAPUnwillingToPerformResult)
from ldap3.protocol.microsoft import security_descriptor_control
from ldap3.utils.conv import escape_filter_chars

from . import directory as dr

RESET_PASSWORD = "00299570-246d-11d0-a768-00aa006e0529"  # noqa: S105  the GUID of the extended right "Reset Password", not a password
USER_CLASS = "bf967aba-0de6-11d0-a285-00aa003049e2"
PWD_LAST_SET = "bf967a0a-0de6-11d0-a285-00aa003049e2"  # noqa: S105  the GUID of the attribute pwdLastSet
LOCKOUT_TIME = "28630ebf-41d5-11d1-a9c1-0000f80367c1"
# Groups AD protects with AdminSDHolder: a delegated reset never applies to their members, and IT Factory refuses them first
PROTECTED_DOMAIN = {512: "Domain Admins", 516: "Domain Controllers", 518: "Schema Admins", 519: "Enterprise Admins", 521: "Read-only Domain Controllers",
                    526: "Key Admins", 527: "Enterprise Key Admins"}
PROTECTED_BUILTIN = {544: "Administrators", 548: "Account Operators", 549: "Server Operators", 550: "Print Operators", 551: "Backup Operators", 552: "Replicator"}
SYMBOLS = "-_!@#%+=.:"


class Refused(Exception):
    """AD refused the change or the reset. The message is for the person; `wrong` when the current password was not right."""

    def __init__(self, text: str, wrong: bool = False):
        super().__init__(text)
        self.wrong = wrong


def _q(password: str) -> bytes:
    """The value AD wants for unicodePwd: the password in double quotes, in UTF-16LE."""
    return f'"{password}"'.encode("utf-16-le")


def _first(v) -> str:
    if isinstance(v, (list, tuple)):
        v = v[0] if v else ""
    return str(v or "")


def _num(v) -> int:
    if isinstance(v, (list, tuple)):
        v = v[0] if v else 0
    if hasattr(v, "total_seconds"):  # ldap3 gives some intervals as timedelta
        return int(abs(v.total_seconds()) * 10_000_000)
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def policy(conn, d: dr.Directory) -> dict:
    """The password rules of the domain: length, complexity, history, minimum and maximum age (in days)."""
    conn.search(d.base, "(objectClass=*)", BASE, attributes=["minPwdLength", "pwdHistoryLength", "pwdProperties", "minPwdAge", "maxPwdAge"])
    a = conn.response[0]["attributes"] if conn.response else {}
    day = 864_000_000_000
    return {"len": _num(a.get("minPwdLength")), "history": _num(a.get("pwdHistoryLength")), "complex": bool(_num(a.get("pwdProperties")) & 1),
            "minAge": round(abs(_num(a.get("minPwdAge"))) / day, 2), "maxAge": round(abs(_num(a.get("maxPwdAge"))) / day, 2)}


def rules_text(p: dict, login: str = "") -> list[str]:
    """The rules as people read them."""
    out = [f"At least {max(p.get('len') or 0, 1)} characters"]
    if p.get("complex"):
        out.append("3 kinds of: small letters, capitals, digits, symbols")
        if login:
            out.append(f"Not your name ({login})")
    if p.get("history"):
        out.append(f"Not one of your last {p['history']} passwords")
    if p.get("minAge"):
        days = p["minAge"]
        out.append("Changed at most once a day" if days == 1 else f"Changed at most once every {days:g} days")
    return out


def refused_text(p: dict | None) -> str:
    """AD does not say which rule failed: name the usual reasons."""
    why = ["too short or too simple"]
    if p and p.get("history"):
        why.append(f"one of the last {p['history']} passwords")
    if p and p.get("minAge"):
        why.append("changed less than a day ago" if p["minAge"] <= 1 else f"changed less than {p['minAge']:g} days ago")
    said = why[0] if len(why) == 1 else ", ".join(why[:-1]) + ", or " + why[-1]
    return f"AD refused the new password: it may be {said}. Nothing was changed."


def make_password(p: dict | None = None) -> str:
    """A new password that meets the rules: at least 24 characters, every kind, from the system's random source."""
    length = max(24, ((p or {}).get("len") or 0) + 4)
    kinds = [string.ascii_lowercase, string.ascii_uppercase, string.digits, SYMBOLS]
    alphabet = "".join(kinds)
    while True:
        pw = "".join(secrets.choice(alphabet) for _ in range(length))
        if all(any(ch in k for ch in pw) for k in kinds) and pw[0] not in SYMBOLS:
            return pw


def _sid(raw: bytes) -> str:
    raw = bytes(raw)
    if len(raw) < 8:
        return ""
    count = raw[1]
    parts = [int.from_bytes(raw[i:i + 4], "little") for i in range(8, 8 + 4 * count, 4)]
    return "-".join(str(x) for x in ("S", raw[0], int.from_bytes(raw[2:8], "big"), *parts))


def find_account(conn, d: dr.Directory, name: str) -> dict | None:
    """A user account by its sAMAccountName, its UPN or its DN."""
    name = name.strip()
    if "=" in name and "," in name:
        try:
            conn.search(name, "(&(objectCategory=person)(objectClass=user))", BASE, attributes=["sAMAccountName", "cn", "adminCount", "objectSid", "userAccountControl", "lockoutTime"])
        except LDAPNoSuchObjectResult:
            return None
    else:
        safe = escape_filter_chars(name.partition("@")[0] if name.lower().endswith("@" + d.name.lower()) else name)
        conn.search(d.base, f"(&(objectCategory=person)(objectClass=user)(|(sAMAccountName={safe})(userPrincipalName={safe})))", SUBTREE,
                    attributes=["sAMAccountName", "cn", "adminCount", "objectSid", "userAccountControl", "lockoutTime"], size_limit=2)
    found = [r for r in conn.response or [] if r.get("type") == "searchResEntry"]
    return found[0] if len(found) == 1 else None


def groups_sids(conn, dn: str) -> set[str]:
    """Every group the account is in, through other groups too, as SIDs (tokenGroups, worked out by AD)."""
    conn.search(dn, "(objectClass=*)", BASE, attributes=["tokenGroups", "objectSid"])
    if not conn.response:
        return set()
    raw = conn.response[0].get("raw_attributes", {})
    return {_sid(x) for x in raw.get("tokenGroups", [])} | {_sid(x) for x in raw.get("objectSid", [])}


def protected(conn, dn: str) -> str:
    """The protected group this account is in, or "" when there is none."""
    conn.search(dn, "(objectClass=*)", BASE, attributes=["adminCount", "objectSid"])
    entry = conn.response[0] if conn.response else {"attributes": {}, "raw_attributes": {}}
    found = {}
    for sid in groups_sids(conn, dn):
        head, _, rid = sid.rpartition("-")
        if rid.isdigit() and head.startswith("S-1-5-21-") and int(rid) in PROTECTED_DOMAIN:
            found[int(rid)] = PROTECTED_DOMAIN[int(rid)]
        elif rid.isdigit() and head == "S-1-5-32" and int(rid) in PROTECTED_BUILTIN:
            found[1000 + int(rid)] = PROTECTED_BUILTIN[int(rid)]  # the domain group is named first: Domain Admins before Administrators
    if found:
        return found[min(found)]
    if _num(entry["attributes"].get("adminCount")) == 1:
        return "a protected group (adminCount is set)"
    return ""


def norm_dn(dn: str) -> str:
    """A DN to compare: no spaces around the commas, small letters."""
    return re.sub(r"\s*,\s*", ",", dn.strip()).lower()


def in_ous(dn: str, ous: list[str]) -> str:
    """The allowed OU that holds this DN, or ""."""
    low = norm_dn(dn)
    for ou in ous:
        if low.endswith("," + norm_dn(ou)):
            return ou
    return ""


def ou_label(dn: str) -> str:
    """OU=Admin accounts for CN=x,OU=Admin accounts,DC=...: the first OU above the account."""
    parts = re.split(r"(?<!\\),", dn)
    for p in parts[1:]:
        if p.strip().upper().startswith("OU="):
            return p.strip()
    return parts[1].strip() if len(parts) > 1 else ""


def pdc(conn, d: dr.Directory) -> tuple[str, int] | None:
    """The PDC emulator among the servers of this directory: every DC sends it password changes first."""
    try:
        conn.search(d.base, "(objectClass=*)", BASE, attributes=["fSMORoleOwner"])
        owner = _first(conn.response[0]["attributes"].get("fSMORoleOwner")) if conn.response else ""
        server_dn = owner.split(",", 1)[1] if owner.upper().startswith("CN=NTDS SETTINGS,") else ""
        if not server_dn:
            return None
        conn.search(server_dn, "(objectClass=*)", BASE, attributes=["dNSHostName"])
        host = _first(conn.response[0]["attributes"].get("dNSHostName")).lower() if conn.response else ""
    except LDAPException:
        return None
    for h, port in d.servers():
        if h.lower() == host or h.lower().split(".")[0] == host.split(".")[0]:
            return (h, port)
    return None


def change(d: dr.Directory, dn: str, old: str, new: str, p: dict | None = None) -> None:
    """A change: AD checks the current password. Sent with IT Factory's own read-only account (Change Password is everyone's)."""
    if not old or not new:
        raise Refused("Type the current password and the new one.")
    try:
        with dr.service(d, write=True) as conn:
            conn.modify(dn, {"unicodePwd": [(MODIFY_DELETE, [_q(old)]), (MODIFY_ADD, [_q(new)])]})
    except LDAPConstraintViolationResult as e:
        text = str(getattr(e, "message", "") or e)
        if "00000056" in text or "doesn't match" in text or "does not match" in text:
            raise Refused("The current password is not right. Nothing was changed.", wrong=True) from None
        raise Refused(refused_text(p)) from None
    except (LDAPInsufficientAccessRightsResult, LDAPUnwillingToPerformResult):
        raise Refused("AD does not let this account change its own password (“User cannot change password” is ticked on it).") from None
    except LDAPException as e:
        raise dr.DirectoryProblem(f"The change failed: {str(getattr(e, 'message', '') or e)[:150]}") from None


def reset(d: dr.Directory, login: str, password: str, dn: str, new: str, must: bool = True, unlock: bool = True, p: dict | None = None,
          first: tuple[str, int] | None = None) -> str:
    """A reset with the account that has the Reset Password right. Returns the server it was done on."""
    try:
        with dr.service(d, write=True, user=login, password=password, first=first) as conn:
            conn.modify(dn, {"unicodePwd": [(MODIFY_REPLACE, [_q(new)])]})
            if must:
                conn.modify(dn, {"pwdLastSet": [(MODIFY_REPLACE, ["0"])]})
            if unlock:
                conn.modify(dn, {"lockoutTime": [(MODIFY_REPLACE, ["0"])]})
            return conn.itfactory_server[0]
    except LDAPInsufficientAccessRightsResult:
        raise Refused(f"{login} may not do this in {ou_label(dn) or 'this OU'}: give it the right with the command of Administration, Directories, Passwords.") from None
    except LDAPConstraintViolationResult:
        raise Refused(refused_text(p)) from None
    except LDAPInvalidCredentialsResult:
        raise Refused(f"The directory refused {login} or its password: check it in the vault.") from None
    except LDAPException as e:
        raise dr.DirectoryProblem(f"The reset failed: {str(getattr(e, 'message', '') or e)[:150]}") from None


def works(d: dr.Directory, dn: str, password: str, server: tuple[str, int]) -> bool:
    """Signing in with this password works, or AD says it is right but must be changed at the next logon (773)."""
    try:
        return dr.check_password(d, dn, password, server)
    except dr.MustChange:
        return True
    except dr.AccountRefused:
        return False


# ---------- the check of the rights, read from each OU's permissions (nothing is changed)

def _guid(raw: bytes) -> str:
    return str(uuid.UUID(bytes_le=bytes(raw)))


def aces(sd: bytes) -> list[dict]:
    """The access-allowed entries of a security descriptor (self-relative), with their object types and SID."""
    sd = bytes(sd)
    if len(sd) < 20:
        return []
    dacl = struct.unpack_from("<I", sd, 16)[0]
    if not dacl or dacl + 8 > len(sd):
        return []
    count = struct.unpack_from("<H", sd, dacl + 4)[0]
    out, at = [], dacl + 8
    for _ in range(count):
        if at + 4 > len(sd):
            break
        kind, flags, size = struct.unpack_from("<BBH", sd, at)
        body = at + 4
        if kind in (0, 5):  # ACCESS_ALLOWED_ACE, ACCESS_ALLOWED_OBJECT_ACE
            mask = struct.unpack_from("<I", sd, body)[0]
            obj = inh = ""
            pos = body + 4
            if kind == 5:
                oflags = struct.unpack_from("<I", sd, pos)[0]
                pos += 4
                if oflags & 1:
                    obj = _guid(sd[pos:pos + 16])
                    pos += 16
                if oflags & 2:
                    inh = _guid(sd[pos:pos + 16])
                    pos += 16
            out.append({"mask": mask, "flags": flags, "obj": obj, "inh": inh, "sid": _sid(sd[pos:at + size])})
        at += max(size, 4)
    return out


def _grants(entries: list[dict], sids: set[str], right: str, mask_bit: int) -> bool:
    for a in entries:
        if a["sid"] not in sids or not a["flags"] & 0x02:  # must reach the objects under the OU (container inherit)
            continue
        if a["inh"] and a["inh"] != USER_CLASS:
            continue
        if a["mask"] & 0x10000000 or (a["mask"] & 0xF01FF) == 0xF01FF:  # generic all, full control
            return True
        if a["mask"] & mask_bit and (not a["obj"] or a["obj"] == right):
            return True
    return False


def rights(conn, d: dr.Directory, login: str, ous: list[str]) -> dict:
    """For each OU: may this account reset passwords, write pwdLastSet and lockoutTime there? Read from the OU's permissions."""
    acc = find_account(conn, d, login)
    if acc is None:
        return {"found": False, "ous": []}
    sids = groups_sids(conn, acc["dn"])
    out = []
    for ou in ous:
        try:
            conn.search(ou, "(objectClass=*)", BASE, attributes=["nTSecurityDescriptor"], controls=security_descriptor_control(sdflags=0x04))
            raw = conn.response[0].get("raw_attributes", {}).get("nTSecurityDescriptor", [b""])[0] if conn.response else b""
        except LDAPNoSuchObjectResult:
            out.append({"ou": ou, "exists": False, "reset": False, "last": False, "lock": False})
            continue
        entries = aces(raw)
        out.append({"ou": ou, "exists": True, "reset": _grants(entries, sids, RESET_PASSWORD, 0x100),
                    "last": _grants(entries, sids, PWD_LAST_SET, 0x20), "lock": _grants(entries, sids, LOCKOUT_TIME, 0x20)})
    return {"found": True, "dn": acc["dn"], "ous": out}


def dsacls(ou: str, account: str, domain: str) -> str:
    """The command that gives the reset account its three rights on the users of an OU, to run on a DC as a domain admin."""
    who = f"{account}@{domain}"
    return f'dsacls "{ou}" /I:S /G "{who}:CA;Reset Password;user" "{who}:WP;pwdLastSet;user" "{who}:WP;lockoutTime;user"'
