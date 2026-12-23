"""Teams, who sees an account, and who may answer a request. One place, used by the pages and by every check."""

import datetime as dt

from sqlalchemy import select

from .tables import AccessRequest, Account, Person, Project, Team, now


def teams_of(s, groups: list[str]) -> list[Team]:
    """The teams whose groups include one of these groups ("dir_id|group", compared without case)."""
    mine = {g.lower() for g in groups}
    return [t for t in s.scalars(select(Team).order_by(Team.name)) if any(g.lower() in mine for g in t.groups)]


def my_team_ids(c) -> set[str]:
    if not hasattr(c, "_teams"):
        c._teams = {t.id for t in teams_of(c.s, c.groups)}
    return c._teams


def can_see(c, a: Account) -> bool:
    """Admins see everything. Others: not "admins only", and in one of its teams when it has some."""
    if c.is_admin:
        return True
    return not a.restricted and (not a.teams or bool(set(a.teams) & my_team_ids(c)))


def must_ask(c, a: Account) -> bool:
    """Someone must agree first, unless one of their teams copies it without asking (2.7a: RBAC settings of the account)."""
    return a.approval is not None and not c.is_admin and not (set(a.approval.get("free") or []) & my_team_ids(c))


def can_answer(c, x: AccessRequest, a: Account) -> bool:
    """Nobody answers their own request. Admins always may; so may the team the account names."""
    if x.who == c.me or a.approval is None:
        return False
    return c.is_admin or (a.approval.get("by", "") in my_team_ids(c))


def settle(s) -> None:
    """An access that is over closes by itself."""
    for x in s.scalars(select(AccessRequest).where(AccessRequest.status == "open", AccessRequest.until <= now())):
        x.status, x.how = "ended", "it closed by itself"


def open_access(c, a: Account) -> AccessRequest | None:
    return c.s.scalar(select(AccessRequest).where(AccessRequest.account_id == a.id, AccessRequest.who == c.me, AccessRequest.status == "open",
                                                  AccessRequest.until > now()))


def can_change(c, p: Project) -> bool:
    """Admins, the owner, or the people of the team that owns it."""
    return c.is_admin or (p.owner_user and p.owner_user == c.me) or (p.owner_team and p.owner_team in my_team_ids(c))


def name_of(s, person: str, cache: dict) -> str:
    if person not in cache:
        row = s.get(Person, person) if person else None
        cache[person] = (row.name if row and row.name else person.split("@")[0]) if person else ""
    return cache[person]


def ms(t: dt.datetime | None) -> int | None:
    return int(t.timestamp() * 1000) if t else None
