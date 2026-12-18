"""The approval by another admin: an option of each environment, off at first.

It is chosen in Administration, IT operations, Settings (Jerem, 18 December 10:43: "just add the approval as an option first (not
mandatory). For each environment we can define if we need an approval or not"). It is about what admins do themselves in Prism Central:
IT operations since 2.5a, Disaster recovery since 2.5c (16:28: "Same option as it operations true"). What users ask for always waits for
someone else, whatever the option says: a manager in IT demands, an admin in Disaster recovery.

Any admin approves but the one who asked; the emergency account cannot: it has no name behind it.
"""

from sqlalchemy import select

from . import config
from .core import EMERGENCY, get_setting
from .tables import Element, Person

NONE = "No environment"
ENVS = [*config.ENVIRONMENTS, NONE]


def where(s, envs) -> list[str]:
    """Those of these environments where another admin approves, in the order of IT Factory."""
    on = get_setting(s, "itops", {}).get("approve") or {}
    return [e for e in ENVS if e in set(envs) and on.get(e)]


def needs(s, envs) -> bool:
    """One of these environments needs the approval of another admin: one is enough."""
    return bool(where(s, envs))


def said(envs: list[str]) -> str:
    """These environments in a sentence: "in Production and Lab", "for VMs with no environment"."""
    named = [e for e in envs if e != NONE]
    return " and ".join(([f"in {' and '.join(named)}"] if named else []) + (["for VMs with no environment"] if NONE in envs else []))


def approvers(s, me: str) -> list[str]:
    """The other admins who have signed in: any of them can approve. The emergency account cannot."""
    return sorted(p.name or p.id for p in s.scalars(select(Person).where(Person.role == "Admin")) if p.id not in (me, EMERGENCY))


def env_of(e: Element | None) -> str:
    """The environment of a component."""
    return e.env if e is not None and e.env in ENVS else NONE


def vm_env(e: Element | None, v: dict) -> str:
    """The environment of a VM: its category Environment in Prism Central, or else its cluster."""
    for t in v.get("cats") or []:
        k, _, val = t.partition(": ")
        hit = next((x for x in ENVS if x.lower() == val.lower()), "")
        if k.lower() == "environment" and hit:
            return hit
    return env_of(e)
