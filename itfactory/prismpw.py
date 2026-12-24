"""2.7e: the passwords of Prism, reading only (Jerem, 24 December 2026, 11:46: "rotate admin password automaticaly and update on vault for pc and pe").

The first part of what he asked: what each Prism Central says of its system users. One list of Prism Central (clustermgmt,
system-user-passwords) holds the admin of the Prism Central and of each cluster, and also nutanix on the CVMs, the users of the AHV
hosts and the IPMI: the user, where, when its password was changed, when it ends, and whether it is still the one Nutanix ships.
No password is in that list, and IT Factory asks for none. Beside each line: the vault account kept for it (2.6h), or that there is none.

Not here: the change itself. It writes the admin password of a Prism Central or of a cluster; it comes once this reading has run on a
real Prism Central (which version of the API it has is not known), first by hand with its steps shown, then on a schedule.
"""

import datetime as dt

from . import accfor, prism
from .core import Ctx, get_setting, put_setting
from .tables import Element

PART = "passwords"
VERSIONS = ("v4.4", "v4.3", "v4.2", "v4.1", "v4.0")  # the list is in the client 4.4 of Nutanix; an older Prism Central may have it under its own version, or not at all
TYPES = {"PC": "Prism Central", "AOS": "Cluster (Prism Element)", "AHV": "AHV host", "IPMI": "IPMI"}
SAYS = {"SECURE": "Secure", "DEFAULT": "Password of Nutanix", "NOPASSWD": "No password", "MULTIPLE_ISSUES": "Several issues"}
SOON = 14  # days before the end that count as soon


def _s(x, n: int = 120) -> str:
    return str(x or "")[:n]


def _ip(x) -> str:
    if isinstance(x, dict):
        for k in ("ipv4", "ipv6"):
            if isinstance(x.get(k), dict) and x[k].get("value"):
                return _s(x[k]["value"], 60)
        return _s(x.get("value"), 60)
    return _s(x, 60)


def read(get) -> dict | None:
    """The system users of a Prism Central, as it lists them. None when it has no such list."""
    for v in VERSIONS:
        got = prism._try(prism._pages, get, f"/api/clustermgmt/{v}/config/system-user-passwords")
        if got is not None:
            rows = [
                {
                    "id": _s(r.get("extId"), 64),
                    "user": _s(r.get("username")),
                    "type": _s(r.get("systemType"), 12),
                    "host": _ip(r.get("hostIp")),
                    "cluster": _s(r.get("clusterExtId"), 64),
                    "changed": _s(r.get("lastUpdateTime"), 40),
                    "ends": _s(r.get("expiryTime"), 40),
                    "status": _s(r.get("status"), 20),
                    "hsp": bool(r.get("hasHspInUse")),
                }
                for r in got
                if isinstance(r, dict) and r.get("username")
            ]
            return {"v": v, "rows": rows}
    return None


def keep(s, pc: Element, got: dict | None, clusters: dict[str, str], when: str) -> list[str]:
    """Keep what a reading gave. A Prism Central that did not give the list keeps what was kept."""
    if got is None:
        return []
    for r in got["rows"]:
        r["on"] = clusters.get(r.pop("cluster", ""), "")
    put_setting(s, prism.pc_key(PART, pc), {"at": when, "pc": pc.name, "v": got["v"], "rows": got["rows"]})
    return [f"{len(got['rows'])} system user(s)"] if got["rows"] else []


def _days(text: str, now: dt.datetime) -> int | None:
    try:
        t = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=dt.UTC)).date().toordinal() - now.date().toordinal()


def view(c: Ctx) -> dict:
    """The page, for admins: each Prism Central with its system users, and the vault account kept for each admin."""
    s, now, out = c.s, dt.datetime.now(dt.UTC), []
    n = {"all": 0, "default": 0, "soon": 0, "novault": 0}
    for pc in s.query(Element).filter(Element.kind == "Prism Central").order_by(Element.name):
        kept = get_setting(s, prism.pc_key(PART, pc), None) or {}
        rows = []
        for r in kept.get("rows", []):
            use = accfor.words("Prism Central", pc.name) if r["type"] == "PC" else f"Prism Element {r['on']}" if r["type"] == "AOS" and r["on"] else ""
            acc = accfor.find(s, r["user"], use) if use else None
            left = _days(r["ends"], now) if r["ends"] else None
            mine = r["type"] in ("PC", "AOS") and r["user"].lower() == "admin"  # the admin of a Prism Central or of a cluster: the ones the vault keeps
            rows.append({
                "user": r["user"], "type": r["type"], "what": TYPES.get(r["type"], r["type"]), "where": pc.name if r["type"] == "PC" else r["on"] or r["host"], "host": r["host"],
                "says": SAYS.get(r["status"], r["status"].replace("_", " ").capitalize()), "bad": r["status"] not in ("SECURE", ""), "changed": r["changed"], "ends": r["ends"], "left": left,
                "vault": acc.label if acc else "", "vaultId": acc.id if acc else "", "admin": mine,
            })  # fmt: skip
            n["all"] += 1
            n["default"] += r["status"] == "DEFAULT"
            n["soon"] += left is not None and left <= SOON
            n["novault"] += mine and acc is None
        rows.sort(key=lambda x: (list(TYPES).index(x["type"]) if x["type"] in TYPES else 9, x["where"], x["user"]))
        out.append({"pc": pc.name, "at": kept.get("at", ""), "v": kept.get("v", ""), "read": "rows" in kept, "rows": rows})
    return {"pcs": out, "n": n, "soon": SOON}
