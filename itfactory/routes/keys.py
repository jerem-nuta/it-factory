"""2.4b: Maintenance, Keys: the master key, the vault key, the key shares, and the read-only servers that use them.

The protection of the read-only server's passwords agreed on 17 December (itfactory/keys.py). Maintenance admins only; giving
the vault its own key and making the shares take a fresh phone code, and are written in Activity (and so in syslog).
"""

import datetime as dt
import re

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select, text

from ..answer import APIRouter
from .. import __version__, breakglass, crypto, keys, replication
from ..core import Ctx, Stop, get_setting, maint
from ..tables import ReadonlyServer, now
from . import updates

router = APIRouter(prefix="/api/keys")
HOLDER = re.compile(r"^[^\x00-\x1f<>]{1,80}$")


def left(s) -> int:
    """Vault values still sealed with the master key."""
    n = 0
    for table, _ids, col, _place in keys.VAULT_VALUES:
        n += s.execute(text(f"SELECT count(*) FROM {table} WHERE {col} IS NOT NULL AND get_byte({col}, 0) <> 2")).scalar() or 0  # noqa: S608  fixed names
    for table, col, _place in keys.VAULT_COLUMNS:
        n += s.execute(text(f"SELECT count(*) FROM {table} WHERE {col} IS NOT NULL AND get_byte({col}, 0) <> 2")).scalar() or 0  # noqa: S608
    return n


def _version_ok(v: str) -> bool:
    """2.4b or later (versions X.Y[letter])."""
    m = re.match(r"^(\d+)\.(\d+)([a-z]?)", v or "")
    return bool(m) and (int(m[1]), int(m[2]), m[3] or "") >= (2, 4, "b")


def backup(s) -> dict:
    """The last backup IT Factory knows of: the one made by the last update, or the last export to S3."""
    best = None
    hist = updates._read("history.json", [])
    if hist and isinstance(hist, list) and hist[0].get("when"):
        try:
            best = dt.datetime.strptime(hist[0]["when"], "%m/%d/%Y %H:%M").astimezone()
        except ValueError:
            pass
    s3c, _ = replication.s3_settings(s)
    if s3c.get("lastOk"):
        t = dt.datetime.fromisoformat(s3c["lastOk"])
        best = t if best is None or t > best else best
    return {"at": best.isoformat(timespec="minutes") if best else "", "ok": bool(best) and now() - best < dt.timedelta(hours=24)}


def view(c: Ctx) -> dict:
    """What Maintenance, Keys shows."""
    s = c.s
    box = crypto.box()
    st = keys.state(s)
    here = box.vault_id.hex() if box.vault_id else ""
    cps = [x for x in replication.copies(s) if x["alive"]]
    servers = [{"name": x["name"], "v": x["v"], "me": x["me"], "ok": _version_ok(x["v"]), "vault": bool(here) and x.get("vault") == here} for x in cps]
    u = get_setting(s, "unlock", None)
    bg = (get_setting(s, breakglass.KEY, {}) or {}).get("last") or None
    ro = s.scalars(select(ReadonlyServer).order_by(ReadonlyServer.name)).all()
    return {"master": {"id": box.key_id.hex()[:8], "file": "/etc/it-factory/master.key"},
            "vault": {"on": bool(st.get("on")), "id": (st.get("id") or here)[:8], "here": bool(here), "at": st.get("at", ""), "by": st.get("by", ""),
                      "values": st.get("values", 0), "left": left(s), "file": "/etc/it-factory/vault/vault.key"},
            "servers": servers, "version": __version__, "backup": backup(s),
            "shares": {"made": bool(u), "at": (u or {}).get("at", ""), "by": (u or {}).get("by", ""),
                       "holders": [{"n": x["n"], "holder": x.get("holder", ""), "at": x.get("at", (u or {}).get("at", ""))} for x in (u or {}).get("shares", [])]},
            "escrow": (get_setting(s, "escrow", None) or {}).get("at", ""),
            "breakglass": {"at": bg.get("at", ""), "master": bool(bg.get("master")), "vault": bool(bg.get("vault"))} if bg else None,
            "readonly": [{"name": x.name, "address": x.address, "site": (x.meta or {}).get("site", "")} for x in ro]}


@router.get("")
def keys_view(c: Ctx = Depends(maint)):
    """Maintenance, Keys: GET /api/keys. Maintenance admins only."""
    return view(c)


class VaultIn(BaseModel):
    """What the browser sends to POST /api/keys/vault."""
    code: str = Field("", max_length=12)
    backup: bool = False  # the person made a backup by hand (sudo bash scripts/backup.sh), when IT Factory knows of none today


@router.post("/vault")
def give_vault(body: VaultIn, c: Ctx = Depends(maint)):
    """Give the vault its own key: POST /api/keys/vault. Maintenance admins, with a fresh phone code.

    Every vault value sealed again with the vault key in one transaction: all or nothing. Refused while a server has no vault
    key, or the same one, or runs a version before 2.4b. Activity: "Vault given its own key".
    """
    v = view(c)
    old = [x["name"] for x in v["servers"] if not x["ok"]]
    if old:
        raise Stop(409, "Every server must run 2.4b first: " + ", ".join(old) + " does not.")
    if not v["backup"]["ok"] and not body.backup:
        raise Stop(409, "Make a backup first: sudo bash scripts/backup.sh on this server, then tick that you made it.")
    breakglass.fresh_code(c, body.code, "Giving the vault its own key", "Vault key not given")
    done = keys.give_vault_key(c.s, c.name or c.me)
    c.audit("Vault given its own key", f"key id {done['id'][:8]}", f"{done['values']} values sealed again with the vault key")
    c.s.commit()
    return view(c)


class SharesIn(BaseModel):
    """What the browser sends to POST /api/keys/shares. The shares are shown once, and kept nowhere."""
    code: str = Field("", max_length=12)
    holders: list[str] = Field(min_length=3, max_length=3)


@router.post("/shares")
def make_shares(body: SharesIn, c: Ctx = Depends(maint)):
    """Make the key shares, or new ones: POST /api/keys/shares. Maintenance admins, with a fresh phone code.

    Three shares, any two of which open both keys on a read-only server when the primary is gone. Shown once here: IT Factory
    keeps only a fingerprint of each. New shares make the old ones useless. Activity: "Key shares made".
    """
    holders = [h.strip() for h in body.holders]
    if not all(HOLDER.match(h) for h in holders):
        raise Stop(400, "Name the three holders, one for each share.")
    if len({h.lower() for h in holders}) < 3:
        raise Stop(400, "Three different holders: two shares in the same hands open everything.")
    breakglass.fresh_code(c, body.code, "Making the key shares", "Key shares not made")
    texts = keys.make_shares(c.s, c.name or c.me, holders)
    c.audit("Key shares made", "3 shares, any 2 open", ", ".join(f"{i + 1}: {h}" for i, h in enumerate(holders)))
    c.s.commit()
    return {**view(c), "given": [{"n": i + 1, "holder": h, "text": t} for i, (h, t) in enumerate(zip(holders, texts, strict=True))]}
