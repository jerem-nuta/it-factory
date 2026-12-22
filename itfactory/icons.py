"""2.6j: the icons of tools, databases and products.

Jerem, 22 December 2026, 18:43: "add and automaticaly resize the application icons (jpeg, png for Ansible, awx , terraform, posgresql".

IT Factory ships none: a logo belongs to its owner, and an admin chooses the picture. The browser takes the empty border off and makes it SIDE
pixels (core/icon.ts); here the PNG is cleaned (pictures.py) and refused when it is not small. One icon serves everywhere its key is shown.
"""

import hashlib
import re

from sqlalchemy import select

from . import devops, library, menus, pictures
from .core import Ctx, Stop
from .tables import AppIcon, DevopsTool, now

SIDE, MOST = 128, 200 * 1024
ONE = re.compile(r"^tool-[0-9a-zA-Z]{1,32}$")
ENGINES = {"postgresql": "PostgreSQL", "mysql": "MySQL", "mariadb": "MariaDB", "mongodb": "MongoDB", "oracle": "Oracle Database", "sqlserver": "SQL Server"}

WORDS = {"postgresql": ("postgres", "pgsql"), "mariadb": ("mariadb",), "mysql": ("mysql",), "mongodb": ("mongo",), "oracle": ("oracle",), "sqlserver": ("sql server", "mssql", "sqlserver")}


def keys() -> dict[str, dict]:
    """What may have an icon: the tools, the databases, and the products of the library."""
    out = {k: {"label": t["label"], "group": "DevOps tools"} for k, t in devops.TOOLS.items() if k != "other"}
    out |= {k: {"label": n, "group": "Databases"} for k, n in ENGINES.items()}
    for k, p in library.PRODUCTS.items():
        if k not in out and k not in ("other", "golden"):
            out[k] = {"label": p["label"], "group": "Command line tools" if p["group"] == "cli" else "Software library"}
    return out


def engine(e) -> str:
    """The database engine a component is, for its icon: from what its versions say, its type, then its name. Empty when nothing says it."""
    said = " ".join([*(str(x.get("product") or "") for x in (e.meta or {}).get("vers") or []), e.kind or "", e.name or ""]).lower()
    return next((k for k, words in WORDS.items() if any(w in said for w in words)), "")


def hashes(s) -> dict[str, str]:
    """The icons there are, for the pages: {key: hash}. The pictures themselves are asked one by one, and kept by the browser."""
    return {k: h for k, h in s.execute(select(AppIcon.key, AppIcon.hash))}


def may(c: Ctx) -> None:
    """Admins, and who manages the DevOps tools."""
    if not menus.manages(c, "devops"):
        raise Stop(403, "Icons are changed by the admins, and by who manages the DevOps tools.")


def known(c: Ctx, key: str) -> str:
    """The name of what this icon is for."""
    if ONE.match(key):
        x = c.s.get(DevopsTool, key[5:])
        if x is None:
            raise Stop(404, "This tool is not in the list.")
        return x.name
    if key not in keys():
        raise Stop(404, "Nothing here has this icon.")
    return keys()[key]["label"]


def put(c: Ctx, key: str, data: bytes, name: str) -> str:
    """Keep an icon. Gives its hash."""
    may(c)
    label = known(c, key)
    if len(data) > MOST:
        raise Stop(400, "This icon is larger than 200 KB once it is small: choose a simpler picture.")
    try:
        kind, clean, w, h = pictures.clean(data)
    except pictures.BadPicture as e:
        raise Stop(400, str(e)) from None
    if kind != pictures.PNG or w > SIDE or h > SIDE:
        raise Stop(400, f"An icon is a PNG of {SIDE} by {SIDE} pixels: the page makes it so from your picture.")
    x = c.s.get(AppIcon, key) or AppIcon(key=key)
    x.data, x.hash, x.name, x.by, x.changed = clean, hashlib.sha256(clean).hexdigest()[:16], name.replace("\\", "/").rsplit("/", 1)[-1][:200], c.me, now()
    c.s.add(x)
    c.audit("Icon changed", label, x.name)
    return x.hash


def drop(c: Ctx, key: str) -> None:
    """Back to the initials."""
    may(c)
    x = c.s.get(AppIcon, key)
    if x is None:
        raise Stop(404, "It has no icon.")
    label = known(c, key)
    c.s.delete(x)
    c.audit("Icon removed", label)
