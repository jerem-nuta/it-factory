"""2.6h: what an account opens, beside its user name.

Jerem, 22 December 2026, 17:20: "avoid multiple users account with same username. For admins for ansible awx and admin for prism central 1 or
admin for prism central 2".

An account of the vault is its user name and what it is for: admin for AWX, admin for Prism Central pc-1, admin for Prism Central pc-2. The two
together are unique. IT Factory signs in with the user name alone (Account.name); pages, messages and Activity show both (Account.label).
"""

import re

from sqlalchemy import func, select

from .tables import Account, Element

WORDS = {"Database service": "NDB"}  # the type of a component as people say it
OWN = re.compile(r"^(admin|administrator|root|nutanix)$|@vsphere\.local$", re.I)  # a user that each system has for itself: never one account for two
SIZE = 120


def words(kind: str, name: str) -> str:
    """What an account opens, from a component: Prism Central pc-1."""
    return f"{WORDS.get(kind, kind)} {name}".strip()[:SIZE]


def clean(text: str) -> str:
    """What was typed, on one line, without spaces around it."""
    return " ".join(text.split())[:SIZE]


def find(s, name: str, use: str) -> Account | None:
    """The account with this user name, for this, whatever the capitals of what it is for."""
    return s.scalar(select(Account).where(Account.name == name, func.lower(Account.use) == use.lower()))


def kept(s, name: str, use: str, old: str = "") -> Account | None:
    """The account IT Factory keeps for this: with its user name and what it opens, or under the one name it had until 2.6g (old)."""
    return find(s, name, use) or (s.scalar(select(Account).where(Account.name == old, Account.use == "")) if old else None)


def free(s, name: str, use: str, more: str) -> str:
    """What a new account opens, with more words when this user name has it already (the same database name in two NDBs)."""
    n, out = 1, use
    while find(s, name, out) is not None:
        out, n = f"{use}, {more}{f' ({n})' if n > 1 else ''}"[:SIZE], n + 1
    return out


def fill(c, account_id: str, x: Element) -> None:
    """The admin (or root…) chosen to read a component says it: nothing when it is filled already, or when another component reads with it."""
    a = c.s.get(Account, account_id) if account_id else None
    if a is None or a.use or not OWN.search(a.name):
        return
    for m in c.s.scalars(select(Element.meta).where(Element.id != x.id)):
        if any(isinstance(v, dict) and v.get("acc") == a.id for v in (m or {}).values()):
            return
    use = words(x.kind, x.name)
    if find(c.s, a.name, use) is None:
        a.use = use
        c.audit("Account changed", a.label, "what it is for, filled from the component that is read with it")


def follow(c, before: str, x: Element) -> None:
    """A component that changes its name or its type: the accounts that said the old one say the new one."""
    use = words(x.kind, x.name)
    if use == before:
        return
    for a in c.s.scalars(select(Account).where(Account.use == before)):
        if find(c.s, a.name, use) is None:
            a.use = use
            c.audit("Account changed", a.label, f"what it is for, renamed with its component (was {before})")
