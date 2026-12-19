"""2.5g: Clean up by owner, each owner confirms first (Jerem, 19 December 10:04; the sample validated at 10:36).

An admin asks the owners; each owner, or anyone of the owner's team, answers Delete it or Keep it for each item. An answer never deletes:
the admin deletes after, in Clean up, where only what can go is offered. 14 days to answer; Keep holds for 90 days.
"""

import datetime as dt

from sqlalchemy import func, select

from . import access
from .core import Ctx, Stop
from .tables import CleanupAsk, now

DAYS, KEEP_DAYS, OPEN_DAYS, MOST = 14, 90, 30, 300  # OPEN_DAYS: after it, the owner no longer sees the question; the admin still sees "No answer"


def key(r: dict) -> str:
    """The key of a row of Clean up: what|pc|id."""
    return f"{r['what']}|{r['pc']}|{r['id']}"


def label(a: CleanupAsk) -> str:
    """CLN-0001."""
    return f"CLN-{a.num:04d}"


def _when(x) -> dt.datetime | None:
    return dt.datetime.fromisoformat(x) if isinstance(x, str) and x else x


def states(c: Ctx) -> dict[str, dict]:
    """For each item key, what its owner says: {"st": waiting | go | kept | late, "num", "ask", "due", "note", "by", "at"}. The newest ask wins."""
    out, t = {}, now()
    for a in c.s.scalars(select(CleanupAsk).order_by(CleanupAsk.num)):
        for it in a.items:
            ans, at = it.get("answer") or "", _when(it.get("at"))
            if ans == "keep" and at and t - at > dt.timedelta(days=KEEP_DAYS):
                out.pop(it["key"], None)  # kept long ago: as if never asked
                continue
            st = {"go": "go", "keep": "kept"}.get(ans) or ("late" if t > a.due else "waiting")
            out[it["key"]] = {"st": st, "num": label(a), "ask": a.id, "due": a.due.date().isoformat(), "note": it.get("note") or "", "by": it.get("byName") or "",
                              "at": at.date().isoformat() if at else "", "until": (at + dt.timedelta(days=KEEP_DAYS)).date().isoformat() if ans == "keep" and at else ""}
    return out


def may_delete(row: dict, st: dict | None) -> str:
    """"" when the admin may delete it, else why not, in words."""
    if not row.get("owner", {}).get("key"):
        return ""
    if st is None:
        return f"ask its owner first ({row['owner']['name']})"
    if st["st"] == "waiting":
        return f"it waits for the answer of {row['owner']['name']} ({st['num']}, by {st['due']})"
    if st["st"] == "kept":
        return f"{st['by'] or row['owner']['name']} keeps it: {st['note']} (until {st['until']})"
    return ""


def ask(c: Ctx, rows: list[dict], keys: list[str]) -> dict:
    """One question to each owner of the rows ticked, with only their own items."""
    want, sts = set(keys), states(c)
    groups: dict[str, list[dict]] = {}
    for r in rows:
        k = key(r)
        if k in want and r.get("owner", {}).get("key") and k not in sts:
            groups.setdefault(r["owner"]["key"], []).append(r)
    if not groups:
        raise Stop(400, "Nothing to ask: tick items that have an owner and were not asked yet.")
    n = (c.s.scalar(select(func.max(CleanupAsk.num))) or 0) + 1
    made = []
    for owner, mine in groups.items():
        a = CleanupAsk(num=n, owner=owner, owner_name=mine[0]["owner"]["name"], who=c.me, who_name=c.name, due=now() + dt.timedelta(days=DAYS),
                       items=[{"key": key(r), **{f: r.get(f, "") for f in ("what", "pc", "id", "name", "on", "why")}, "answer": "", "note": ""} for r in mine[:MOST]])
        c.s.add(a)
        c.audit("Clean up asked", mine[0]["owner"]["name"], f"{label(a)}: {len(a.items)} item(s), by {a.due.date().isoformat()}")
        made.append(label(a))
        n += 1
    return {"asked": made, "items": sum(len(v[:MOST]) for v in groups.values())}


def is_open(a: CleanupAsk) -> bool:
    """The owner sees it and can answer: 30 days from the ask."""
    return a.st == "open" and now() < a.at + dt.timedelta(days=OPEN_DAYS)


def _mine(c: Ctx, a: CleanupAsk) -> bool:
    if a.owner == "p:" + c.me:
        return True
    return a.owner.startswith("t:") and a.owner[2:] in {t.id for t in access.teams_of(c.s, c.groups)}


def show(a: CleanupAsk) -> dict:
    """What the page of a question shows."""
    return {"id": a.id, "num": label(a), "owner": a.owner_name, "team": a.owner.startswith("t:"), "who": a.who_name, "st": a.st, "at": a.at.date().isoformat(), "due": a.due.date().isoformat(),
            "late": a.st == "open" and now() > a.due, "reminded": a.reminded.date().isoformat() if a.reminded else "",
            "items": [{k: it.get(k, "") for k in ("key", "what", "name", "on", "why", "answer", "note", "byName")} for it in a.items]}


def to_answer(c: Ctx) -> list[dict]:
    """The open questions this person answers, as an owner or one of the owner's team."""
    rows = c.s.scalars(select(CleanupAsk).where(CleanupAsk.st == "open").order_by(CleanupAsk.num.desc()))
    return [show(a) for a in rows if is_open(a) and _mine(c, a)]


def one(c: Ctx, ask_id: str) -> CleanupAsk:
    """A question its owner, a member of its team or an admin can open."""
    a = c.s.get(CleanupAsk, ask_id)
    if a is None or not (_mine(c, a) or c.is_admin):
        raise Stop(404, "This question is not there.")
    return a


def answer(c: Ctx, ask_id: str, answers: list[dict]) -> dict:
    """The owner says, for each item, Delete it or Keep it (with why). They can change it while the question is open."""
    a = one(c, ask_id)
    if not _mine(c, a):
        raise Stop(403, f"Only {a.owner_name} answers this question.")
    if not is_open(a):
        raise Stop(409, "This question is closed.")
    by = {str(x.get("key")): x for x in answers if isinstance(x, dict)}
    items, n = [], 0
    for it in a.items:
        x = by.get(it["key"])
        if x is not None:
            ans, note = str(x.get("answer") or ""), str(x.get("note") or "").strip()[:300]
            if ans not in ("go", "keep"):
                raise Stop(400, f"{it['name']}: Delete it or Keep it.")
            if ans == "keep" and not note:
                raise Stop(400, f"{it['name']}: say why you keep it.")
            it = it | {"answer": ans, "note": note if ans == "keep" else "", "by": c.me, "byName": c.name, "at": now().isoformat()}
            n += 1
        items.append(it)
    a.items, a.changed = items, now()
    goes = sum(1 for it in items if it.get("answer") == "go")
    c.audit("Clean up answered", label(a), f"{goes} can go, {sum(1 for it in items if it.get('answer') == 'keep')} kept, {sum(1 for it in items if not it.get('answer'))} not answered")
    return show(a)


def remind(c: Ctx, ask_id: str) -> dict:
    """An admin reminds the owner: the date is shown and written in Activity."""
    a = one(c, ask_id)
    if a.st != "open":
        raise Stop(409, "This question is closed.")
    a.reminded = now()
    c.audit("Clean up reminded", a.owner_name, label(a))
    return show(a)

