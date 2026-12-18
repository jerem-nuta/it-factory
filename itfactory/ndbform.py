"""2.5e: how an NDB is built: its form, and the VMs it runs on.

Jerem, 18 December 19:57: "ndb management can be multicluster and ha / multicluster : 1 management plane and different 1 ndb agent vms on each
cluster / ha : 2 ha proxy (vip), 3 api nodes, 3 repository nodes (postgresql) and still one ndb vm agent per cluster".

NDB's API does not list its own VMs, so they are found among the VMs of the last readings:
- an address of the NDB (its component, its URL) that a VM has: this VM is the server. NDB in high availability answers on a virtual address
  that its HAProxy VMs hold, and no VM has it for itself;
- the names: NDB gives its VMs the prefix NDB when the form is left empty, and NDBAgent to the agents (NDB 2.5 Administration Guide); a
  VM whose name has "ndb" or "era" says its role by its other words (haproxy, api, repo, agent);
- a VM that NDB knows as a DB server is never one of its own.
An admin can say it in place of this: the setting of the component, meta ndb.form: {"form", "vms": {role: [reference of a VM]}}.

The order to start it is the other way round of the one Nutanix gives to stop it (same guide, NDB Shutdown: the API servers, then HAProxy, then
the repository): the repository, HAProxy, the API servers; the agents last, they call the server.
"""

import re
from urllib.parse import urlsplit

SINGLE, MULTI, HA = "single", "multi", "ha"
FORMS = {SINGLE: "Single", MULTI: "Multi-cluster", HA: "High availability"}
# role: its name on the page, one of them, what is said under it
ROLES = {"server": ("NDB server", "The server", "One VM does it all: the pages, the API and the repository"), "proxy": ("HAProxy", "HAProxy", "They hold the address of NDB"),
         "api": ("API nodes", "API node", "The pages and the API"), "repo": ("Repository", "Repository", "The data of NDB, in PostgreSQL"),
         "agent": ("Agents", "Agent", "One VM on each cluster where it deploys")}
WORDS = (("agent", re.compile(r"agent")), ("proxy", re.compile(r"ha[-_ ]?proxy|(?:^|[-_ ])(?:ha|lb|vip)[-_ ]?\d*$")), ("repo", re.compile(r"repo|postgres|pgsql|(?:^|[-_ ])(?:pg|db)[-_ ]?\d+$")),
         ("api", re.compile(r"api")))
MINE = re.compile(r"(?:^|[-_ .])(?:ndb|era)|^(?:ndb|era)|ndb(?:$|[-_ .\d])", re.I)
START = {HA: (("repo", "Its data: first"), ("proxy", "The way to the repository and to the API"), ("api", "They need the repository"), ("agent", "One on each cluster")),
         MULTI: (("server", "The server"), ("agent", "One on each cluster")), SINGLE: (("server", "The server"),)}


def role_of(name: str) -> str:
    """What a VM of NDB does, by its name; "" when it does not say."""
    low = name.lower()
    return next((r for r, word in WORDS if word.search(low)), "")


def addresses(e) -> set[str]:
    """Where NDB answers: the addresses of its component, and the one in its URL."""
    host = urlsplit(str(((e.meta or {}).get("ndb") or {}).get("url") or "")).hostname or ""
    return {str(a) for a in e.ips or []} | ({host} if host else set())


def _vm(w, ref: str) -> dict | None:
    hit = w.vms.get(ref)
    if hit is None:
        return None
    cl, v = hit
    return {"ref": ref, "id": v.get("id") or v["n"], "cl": cl.id, "n": v["n"], "on": cl.name, "host": str(v.get("host") or ""), "ip": (v.get("ips") or [""])[0], "p": str(v.get("p") or "").upper()}


def found(w, e, kept: dict) -> tuple[str, dict[str, list[str]], str]:
    """(form, {role: [VM]}, how it was found), from the readings alone."""
    its = addresses(e)
    other = {ref for (nid, _i), (ref, _how) in w.dbs().vm.items() if nid == e.id}  # its DB servers
    roles: dict[str, list[str]] = {}
    holder = next((ref for ref, (_cl, v) in w.vms.items() if its & {str(a) for a in v.get("ips") or []} and ref not in other), "")
    loose = []
    for ref, (_cl, v) in sorted(w.vms.items(), key=lambda x: x[1][1]["n"].lower()):
        if ref in other or ref == holder or not MINE.search(v["n"]):
            continue
        r = role_of(v["n"])
        if r:
            roles.setdefault(r, []).append(ref)
        else:
            loose.append(ref)
    core = [r for r in ("proxy", "api", "repo") if roles.get(r)]
    if holder and not (len(core) == 3 or role_of(w.vms[holder][1]["n"]) in ("proxy", "api")):
        roles = {"server": [holder]} | ({"agent": roles["agent"]} if roles.get("agent") else {})
        return MULTI if roles.get("agent") or len(kept.get("clusters") or []) > 1 else SINGLE, roles, f"{w.vms[holder][1]['n']} has its address"
    if holder:
        roles.setdefault(role_of(w.vms[holder][1]["n"]) or "api", []).insert(0, holder)
    if len(core) >= 2:
        return HA, roles, "An address that no VM has for itself, and VMs with the names of its parts" if not holder else "VMs with the names of its parts"
    if loose and not holder and len(loose) == 1 and not its:
        return MULTI if roles.get("agent") else SINGLE, {"server": loose} | ({"agent": roles["agent"]} if roles.get("agent") else {}), "The only VM with its name"
    return "", {k: v for k, v in roles.items() if k == "agent"}, "No VM of the readings has its address, and no VM has the names of its parts"


def form(w, e, kept: dict) -> dict:
    """The form of an NDB for its page: {"form", "name", "by": "admin" or "", "how", "roles": [{"id", "name", "one", "what", "vms"}], "start", "vip", "missing"}."""
    said = ((e.meta or {}).get("ndb") or {}).get("form") or {}
    kind, roles, how = found(w, e, kept)
    auto = {"form": kind, "name": FORMS.get(kind, ""), "how": how}
    if said.get("form") in FORMS:
        kind, roles, how = said["form"], said.get("vms") or {}, ""
    out = []
    order = ("proxy", "api", "repo", "agent") if kind == HA else ("server", "agent")
    missing = []
    for r in order:
        refs = roles.get(r) or []
        vms = [x for x in (_vm(w, ref) for ref in refs) if x]
        missing += [ref for ref in refs if ref not in w.vms]
        if vms or (r != "agent" and kind):
            name, one, what = ROLES[r]
            out.append({"id": r, "name": name, "one": one, "what": what, "vms": vms})
    agents = {x["on"].lower() for role in out if role["id"] == "agent" for x in role["vms"]}
    its = addresses(e)
    held = {a for _cl, v in w.vms.values() for a in v.get("ips") or []}
    return {"form": kind, "name": FORMS.get(kind, ""), "by": "admin" if said.get("form") in FORMS else "", "how": how, "auto": auto, "roles": out, "gone": len(missing),
            "vip": next((a for a in sorted(its) if a not in held and re.fullmatch(r"[\d.]+", a)), "") if kind == HA else "",
            "start": [{"id": r, "name": ROLES[r][0], "why": why} for r, why in START.get(kind, ()) if r != "agent" or agents or kind != SINGLE],
            "clusters": [{"name": str(c.get("name") or ""), "status": str(c.get("status") or "")} for c in kept.get("clusters") or []], "agents": sorted(agents)}


def candidates(w, e) -> list[dict]:
    """The VMs an admin chooses from, those with a name of NDB first."""
    other = {ref for (nid, _i), (ref, _how) in w.dbs().vm.items() if nid == e.id}
    rows = [x | {"role": role_of(x["n"]) if MINE.search(x["n"]) else "", "mine": bool(MINE.search(x["n"]))} for x in (_vm(w, ref) for ref in w.vms if ref not in other) if x]
    return sorted(rows, key=lambda x: (not x["mine"], x["n"].lower()))
