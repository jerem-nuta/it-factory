"""2.7e: Nutanix Files and Nutanix Objects, reading only.

Jerem, 23 December 2026, 21:26: "grab informations on files and objects (folders, rights, stores and so on through a read only account)".

At each reading of a Prism Central, with the account that reads (a Viewer is enough), two more parts of the inventory:

    GET /api/files/v4.0/config/file-servers                                        the file servers
    GET /api/files/v4.0/config/file-servers/{id}/mount-targets                     their shares (SMB) and exports (NFS), with who may open them
    GET /api/files/v4.0/config/file-servers/{id}/mount-targets/{id}/quota-policies the quotas of a share
    GET /api/objects/v4.1/config/object-stores  (v4.0 when 4.1 is not there)       the object stores
    GET /api/objects/v4.1/config/object-stores/{id}/buckets                        their buckets

The names of the fields are those of Nutanix's packages ntnx-files-py-client 4.0.1 and ntnx-objects-py-client 4.1.3. A part that Prism Central
does not give (no Files, no Objects, an older version, an account that may not) keeps what was read before, and says so. Nothing is written.

Kept as two settings for each Prism Central (prism.pc_key("files", pc), prism.pc_key("objects", pc)). Not read here, because Prism Central
does not give them: the rights of the folders inside a share (NTFS, over SMB) and the policy of a bucket (S3).

Who sees what: the menus Files and Object storage (menus.py) decide who opens the pages. A person who only sees a menu gets the shares that one
of their directory groups, or their own login, may open, and the buckets they own; who manages the menu, and the admins, get everything.
"""

import ipaddress
import logging
import re

from sqlalchemy import select

from . import menus, prism, vmlists
from .core import Ctx, Stop, get_setting, put_setting
from .net import Refused
from .tables import Account, Element

log = logging.getLogger("itfactory")
FILES, OBJECTS = "files", "objects"
EVERYONE = {"everyone", "authenticated users", "domain users", "users", "builtin\\users", "*"}  # what opens a share to every person of the directory
CAN = {"READ": "Reads", "CHANGE": "Changes", "FULL_CONTROL": "Full control", "READ_ONLY": "Reads", "READ_WRITE": "Changes", "NO_ACCESS": "Nothing"}
MOST_QUOTAS = 200  # shares whose quotas are asked at one reading: one call each


def _s(x, n: int = 200) -> str:
    return str(x or "")[:n]


def _share(m: dict) -> dict:
    smb = m["smbProperties"] if isinstance(m.get("smbProperties"), dict) else {}
    nfs = m["nfsProperties"] if isinstance(m.get("nfsProperties"), dict) else {}
    acl = [{"who": _s(a.get("userOrGroupName")), "allow": a.get("permissionType") != "DENY", "can": _s(a.get("accessType"), 20)}
           for a in smb.get("shareACL") or [] if isinstance(a, dict) and a.get("userOrGroupName")]
    clients = [{"clients": [_s(c) for c in x.get("clients") or []][:50], "can": _s(x.get("accessType"), 20), "squash": _s(x.get("squashType"), 20)}
               for x in nfs.get("clientExceptions") or [] if isinstance(x, dict)]
    return {
        "id": _s(m.get("extId"), 64), "name": _s(m.get("name")), "path": _s(m.get("path"), 400), "desc": _s(m.get("description"), 300), "proto": _s(m.get("protocol"), 20),
        "proto2": _s(m.get("secondaryProtocol"), 20), "type": _s(m.get("type"), 20), "max": m.get("maxSizeGB") or 0, "parent": _s(m.get("parentMountTargetExtId"), 64),
        "state": _s(m.get("state") or m.get("statusType"), 30), "abe": bool(smb.get("isAccessBasedEnumerationEnabled")), "enc": bool(smb.get("isSmb3EncryptionEnabled")), "acl": acl[:200],
        "nfs": {"can": _s(nfs.get("accessType"), 20), "squash": _s(nfs.get("squashType"), 20), "auth": _s(nfs.get("authenticationType"), 20), "clients": clients[:100]} if nfs else None,
        "worm": bool(m.get("wormSpec")), "noext": [_s(x, 20) for x in m.get("blockedFileExtensions") or []][:50], "quotas": None,
    }  # fmt: skip


def _quotas(get, path: str) -> list[dict]:
    return [{"who": _s(q.get("principalName")), "kind": _s(q.get("principalType"), 10), "bytes": q.get("sizeInBytes") or 0, "how": _s(q.get("enforcementType"), 10)} for q in prism._pages(get, path)]


def read_files(get) -> list[dict]:
    """The file servers of a Prism Central with their shares. A server whose shares are refused has "shares": None."""
    out = []
    for f in prism._pages(get, "/api/files/v4.0/config/file-servers"):
        fid = _s(f.get("extId"), 64)
        if not fid:
            continue
        base = f"/api/files/v4.0/config/file-servers/{fid}/mount-targets"
        got = prism._try(prism._pages, get, base)
        shares = None if got is None else [_share(m) for m in got if isinstance(m, dict)]
        out.append({"id": fid, "name": _s(f.get("name")), "version": _s(f.get("version"), 40), "domain": _s(f.get("dnsDomainName")), "cluster": _s(f.get("clusterExtId"), 64), "shares": shares})
    todo = [(f["id"], x) for f in out for x in f["shares"] or [] if x["id"]][:MOST_QUOTAS]
    asked = prism._each(get, lambda g, i: _quotas(g, f"/api/files/v4.0/config/file-servers/{todo[i][0]}/mount-targets/{todo[i][1]['id']}/quota-policies"), list(range(len(todo))))
    for i, q in asked.items():
        todo[i][1]["quotas"] = q
    return out


def _ips(x) -> list[str]:
    out = []
    for a in x if isinstance(x, list) else []:
        v = a.get("ipv4") if isinstance(a, dict) else None
        if isinstance(v, dict) and v.get("value"):
            out.append(_s(v["value"], 45))
    return out[:16]


def _bucket(b: dict) -> dict:
    return {"name": _s(b.get("name")), "owner": _s(b.get("ownerName")), "versions": _s(b.get("versioningState"), 12), "lock": bool(b.get("isObjectLockEnabled")),
            "lockSecs": b.get("objectLockRetentionSecs") or 0, "objects": b.get("objectCount"), "used": b.get("storageUsageBytes"), "web": bool(b.get("isStaticWebsiteEnabled")),
            "nfs": bool(b.get("isMultiProtocolAccessEnabled")), "out": _s(b.get("outboundReplicationStatus"), 30), "in": _s(b.get("inboundReplicationStatus"), 30)}


def read_objects(get) -> list[dict]:
    """The object stores of a Prism Central with their buckets. A store whose buckets are not given has "buckets": None."""
    for v in ("v4.1", "v4.0"):  # the buckets came with 4.1; a Prism Central that only has 4.0 still gives its stores
        base = f"/api/objects/{v}/config/object-stores"
        try:
            stores = prism._pages(get, base)
            break
        except prism.Refused:
            if v == "v4.0":
                raise
    out = []
    for o in stores:
        oid = _s(o.get("extId"), 64)
        if not oid:
            continue
        got = prism._try(prism._pages, get, f"{base}/{oid}/buckets")
        out.append({"id": oid, "name": _s(o.get("name")), "domain": _s(o.get("domain")), "region": _s(o.get("region"), 60), "state": _s(o.get("state"), 40),
                    "version": _s(o.get("deploymentVersion"), 40),
                    "nodes": o.get("numWorkerNodes") or 0, "cap": o.get("totalCapacityGiB"), "used": o.get("storageUsageBytes"), "objects": o.get("objectCount"),
                    "cluster": _s(o.get("clusterExtId"), 64),
                    "ips": _ips(o.get("publicNetworkIps")), "buckets": None if got is None else [_bucket(b) for b in got if isinstance(b, dict) and b.get("name")]})
    return out


def keep(s, pc: Element, got: dict, clusters: dict[str, str], when: str) -> list[str]:
    """Keep both parts of a reading. One that Prism Central did not give keeps what was kept, with the hour of the reading that gave it."""
    words = []
    for part, rows, word, under in ((FILES, got.get("files"), "file server(s)", "shares"), (OBJECTS, got.get("objstores"), "object store(s)", "buckets")):
        if rows is None:
            continue
        for r in rows:
            r["on"] = clusters.get(r.pop("cluster", ""), "")
        put_setting(s, prism.pc_key(part, pc), {"at": when, "pc": pc.name, "rows": rows})
        n = sum(len(r[under] or []) for r in rows)
        if rows:
            words.append(f"{len(rows)} {word}, {n} {under}")
    if got.get("objstores") is not None and get_setting(s, KEYS, {}):  # a new reading has no policy in it: they are asked again, for the stores that have a key
        try:
            policies(s, pc)
        except Exception:  # noqa: BLE001  never the reading for a policy
            log.exception("bucket policies of %s", pc.name)
    return words


# ---------- the policy of each bucket: who may read, who may write (Jerem, 24 December 2026, 14:29)

KEYS = "nas:keys"  # {object store id: {"acc": a vault account (its user name is the access key, its password the secret key), "url": the S3 endpoint}}
MOST_BUCKETS = 300
READS, WRITES = ("s3:get", "s3:list"), ("s3:put", "s3:delete", "s3:abort", "s3:restore")


def _many(x) -> list:
    return x if isinstance(x, list) else [] if x is None else [x]


def said(doc: dict | None) -> list[dict]:
    """A bucket policy in plain lines: [{"who": [...], "allow", "reads", "writes", "on": the part of the bucket}]. Who is "Everyone" for *."""
    out = []
    for st in _many((doc or {}).get("Statement")):
        if not isinstance(st, dict):
            continue
        p = st.get("Principal")
        names = ["*"] if p == "*" else [str(n) for v in (p.values() if isinstance(p, dict) else [p]) for n in _many(v)]
        who = sorted({"Everyone" if n == "*" else n.rsplit(":user/", 1)[-1][:200] for n in names if n})
        acts = [str(a).lower() for a in _many(st.get("Action"))]
        wide = any(a in ("*", "s3:*") for a in acts)
        parts = sorted({str(x).split(":::", 1)[-1].partition("/")[2] or "the bucket itself" for x in _many(st.get("Resource"))})
        out.append({"who": who, "allow": st.get("Effect") != "Deny", "reads": wide or any(a.startswith(READS) for a in acts), "writes": wide or any(a.startswith(WRITES) for a in acts),
                    "on": ", ".join(parts)[:300]})
    return [x for x in out if x["who"] and (x["reads"] or x["writes"])][:50]


def keys(c: Ctx) -> dict:
    """Administration of Object storage: for each store, the vault account whose access key reads the policies, and its S3 endpoint."""
    if not (c.is_admin or menus.manages(c, "objects")):
        raise Stop(403, "This is for who manages Object storage.")
    kept = get_setting(c.s, KEYS, {})
    stores = [{"id": o["id"], "name": o["name"], "pc": e.name, "guess": f"https://{o['name']}.{o['domain']}" if o["domain"] else "", "acc": (kept.get(o["id"]) or {}).get("acc", ""),
               "url": (kept.get(o["id"]) or {}).get("url", ""), "at": (kept.get(o["id"]) or {}).get("at", ""), "why": (kept.get(o["id"]) or {}).get("why", "")}
              for e, k in _every(c, OBJECTS) for o in k["rows"]]
    accs = [{"id": a.id, "name": a.label} for a in c.s.scalars(select(Account).order_by(Account.name)) if not a.approval]
    return {"stores": stores, "accounts": accs}


def save_key(c: Ctx, f: dict) -> dict:
    """Give a store its access key (a vault account) and its endpoint, or take them away; then read its policies at once."""
    from . import s3

    if not (c.is_admin or menus.manages(c, "objects")):
        raise Stop(403, "This is for who manages Object storage.")
    sid, acc, url = str(f.get("store") or ""), str(f.get("acc") or ""), str(f.get("url") or "").strip().rstrip("/")
    found = next(((e, o) for e, k in _every(c, OBJECTS) for o in k["rows"] if o["id"] == sid), None)
    if found is None:
        raise Stop(404, "This object store is not read any more.")
    kept = dict(get_setting(c.s, KEYS, {}))
    if not acc:
        kept.pop(sid, None)
        put_setting(c.s, KEYS, kept)
        c.audit("Object store key removed", found[1]["name"], "Its bucket policies are not read any more")
        return {"ok": True, "read": 0}
    a = c.s.get(Account, acc)
    if a is None or a.approval:
        raise Stop(400, "Choose a vault account that opens without approval: its user name is the access key, its password the secret key.")
    try:
        s3.Bucket(url, "check-only", "x", "x")  # the same rules as an export to S3: https, no path
    except Refused as e:
        raise Stop(400, str(e)) from None
    kept[sid] = {"acc": acc, "url": url}
    put_setting(c.s, KEYS, kept)
    c.audit("Object store key given", found[1]["name"], f"{a.label}, {url}: the policy of each bucket is read, nothing is written")
    return {"ok": True, "read": policies(c.s, found[0], only=sid)}


def policies(s, pc: Element, only: str = "") -> int:
    """Read the policy of each bucket of the stores of this Prism Central that have a key. Gives how many buckets were asked. Reading only."""
    from concurrent.futures import ThreadPoolExecutor

    from . import s3, web
    from .automation import _account

    kept = get_setting(s, prism.pc_key(OBJECTS, pc), None)
    conf = dict(get_setting(s, KEYS, {}))
    if not kept:
        return 0
    cas, n, when = web.published_cas(s), 0, prism.now().isoformat(timespec="minutes")
    for o in kept["rows"]:
        k = conf.get(o["id"])
        if not k or (only and o["id"] != only) or not o["buckets"]:
            continue
        try:
            access, secret = _account(s, {"acc": k["acc"], "env": "", "name": f"The object store {o['name']}"})
        except Exception as e:  # noqa: BLE001  the account is gone, or sealed with a key this server does not have
            conf[o["id"]] = k | {"at": when, "why": str(e)[:300]}
            continue

        def one(b, k=k, o=o, access=access, secret=secret):
            try:
                if not s3.BUCKET.match(b["name"]):
                    return None, "Its name is not one that S3 takes."
                return said(s3.Bucket(k["url"], b["name"], access, secret, o["region"] or "us-east-1", cas).policy()), ""
            except Refused as e:
                return None, str(e)[:200]

        todo = o["buckets"][:MOST_BUCKETS]
        first = one(todo[0])
        if "cannot be reached" in first[1] or "access key" in first[1] or "secret key" in first[1]:  # the endpoint or the key: the others would say the same, one by one
            got = [first] * len(todo)
        else:
            with ThreadPoolExecutor(8) as pool:
                got = [first, *pool.map(one, todo[1:])]
        for b, (lines, why) in zip(todo, got, strict=True):
            b["policy"], b["policyWhy"] = lines, why
        bad = [w for _, w in got if w]
        conf[o["id"]] = k | {"at": when, "why": bad[0] if bad and len(bad) == len(got) else ""}
        n += len(todo)
    if n:
        put_setting(s, prism.pc_key(OBJECTS, pc), kept)
    put_setting(s, KEYS, conf)
    return n


def _may(b: dict, names: set[str]) -> str:
    """What these names may do in a bucket by its policy: "", Reads, Writes, Reads and writes. A Deny line for them takes that part away."""
    r = w = False
    for x in b.get("policy") or []:
        if not ("Everyone" in x["who"] or any(_named(n, names) for n in x["who"])):
            continue
        if not x["allow"]:
            return ""
        r, w = r or x["reads"], w or x["writes"]
    return "Reads and writes" if r and w else "Reads" if r else "Writes" if w else ""


# ---------- the pages


def _every(c: Ctx, part: str) -> list[tuple[Element, dict]]:
    out = []
    for e in c.s.scalars(select(Element).where(Element.kind == "Prism Central").order_by(Element.name)):
        kept = get_setting(c.s, prism.pc_key(part, e), None)
        if kept:
            out.append((e, kept))
    return out


def _mine(c: Ctx) -> set[str]:
    """The names under which a share may name this person: their login, with and without its domain, and their directory groups."""
    me = (c.me or "").lower()
    names = {me, me.split("@")[0], me.split("\\")[-1]} | {g.partition("|")[2].lower() or g.lower() for g in c.groups or []}  # a group is kept as "<directory>|<name>"
    return {n for n in names if n}


def _named(who: str, names: set[str]) -> bool:
    w = who.lower()
    return w in names or w.split("\\")[-1] in names or w.split("@")[0] in names


def opens(share: dict, names: set[str]) -> str:
    """What these names may do on a share: "", or the widest right. A Deny line for one of them wins. NFS knows machines, not people: never here."""
    best, rank = "", {"READ": 1, "CHANGE": 2, "FULL_CONTROL": 3}
    for a in share.get("acl") or []:
        if not (_named(a["who"], names) or a["who"].lower() in EVERYONE):
            continue
        if not a["allow"]:
            return ""
        if rank.get(a["can"], 0) > rank.get(best, 0):
            best = a["can"]
    return best


def _open_to_all(share: dict) -> str:
    """Why a share is open to everybody: a line for Everyone, or an NFS export for every machine."""
    if any(a["allow"] and a["who"].lower() in EVERYONE for a in share.get("acl") or []):
        return "Everyone may open it"
    nfs = share.get("nfs")
    if nfs and nfs["can"] in ("READ_WRITE", "READ_ONLY") and not nfs["clients"]:
        return "Every machine may mount it"
    return ""


def _fsvms(c: Ctx) -> dict[tuple[str, str], list[dict]]:
    """(cluster name, file server name in small letters) -> its VMs (FSVMs), from the VMs each cluster already gave: NTNX-<file server>-<n>.

    Jerem, 24 December 2026, 14:28: "fsvm with storage ip and front ips". Prism Central's Files API names no VM and no network, so each card
    of an FSVM is said by where it is: on the network of the CVMs, it is the storage card; another one is the client card, the front.
    """
    every = list(c.s.scalars(select(Element)))
    cvms = [ipaddress.ip_address(ip) for e in every if e.kind == "CVM" for ip in e.ips or [] if _ip(ip)]
    names = {e.id: e.name for e in every}
    out: dict[tuple[str, str], list[dict]] = {}
    for cid, kept in vmlists.every(c.s).items():
        for _, v in kept.rows:
            m = re.fullmatch(r"NTNX-(.+)-(\d+)", str(v.get("n") or ""), re.I)
            if not m:
                continue
            cards = []
            for n in v.get("nics") or []:
                net = _net(n.get("cidr"))
                cards.append({"subnet": n.get("name", ""), "vlan": str(n.get("vlan") or ""), "ips": list(n.get("ips") or [])[:8], "storage": bool(net and any(a in net for a in cvms))})
            has = any(x["storage"] for x in cards)
            for x in cards:
                st = x.pop("storage")
                x["role"] = ("Storage and client" if len(cards) == 1 else "Storage") if st else "Client" if has else "Network"
            out.setdefault((names.get(cid, ""), m[1].lower()), []).append({"name": v["n"], "on": v.get("p") == "ON", "host": v.get("host", ""), "cards": cards})
    for rows in out.values():
        rows.sort(key=lambda x: x["name"].lower())
    return out


def _ip(x: str) -> bool:
    try:
        ipaddress.ip_address(x)
    except ValueError:
        return False
    return True


def _net(cidr):
    try:
        return ipaddress.ip_network(cidr, strict=False) if cidr else None
    except ValueError:
        return None


def files(c: Ctx, who: str = "") -> dict:
    """The page Files. who: "What can this person or group open?", for who manages the menu."""
    all_ = c.is_admin or menus.manages(c, "files")
    asked = {x.strip().lower() for x in re.split(r"[,;]", who) if x.strip()} if who and all_ else set()
    names = asked or _mine(c)
    servers, n, wide = [], 0, 0
    fsvms = _fsvms(c) if all_ else {}
    for e, kept in _every(c, FILES):
        for f in kept["rows"]:
            rows = []
            for x in f["shares"] or []:
                can = opens(x, names)
                if not can and (asked or not all_):
                    continue
                why = _open_to_all(x)
                wide += bool(why)
                row = {"id": x["id"], "name": x["name"], "path": x["path"], "proto": x["proto"], "proto2": x["proto2"], "type": x["type"], "max": x["max"], "can": CAN.get(can, ""), "wide": why,
                       "nested": bool(x["parent"]), "worm": x["worm"], "enc": x["enc"], "abe": x["abe"],
                       "squash": (x["nfs"] or {}).get("squash", ""), "nfsCan": (x["nfs"] or {}).get("can", "")}
                if all_:
                    acl = [{"who": a["who"], "allow": a["allow"], "can": CAN.get(a["can"], a["can"])} for a in x["acl"]]
                    row |= {"acl": acl, "nfs": x["nfs"], "quotas": x["quotas"], "noext": x["noext"], "desc": x["desc"]}
                rows.append(row)
            n += len(rows)
            if rows or all_:
                servers.append({"id": f["id"], "name": f["name"], "pc": e.name, "pcId": e.id, "on": f.get("on", ""), "domain": f["domain"], "version": f["version"], "at": kept["at"],
                                "unread": f["shares"] is None, "shares": sorted(rows, key=lambda r: r["name"].lower()), "vms": fsvms.get((f.get("on", ""), f["name"].lower()), [])})
    return {"servers": servers, "n": n, "wide": wide if all_ else 0, "all": all_, "who": sorted(asked), "read": bool(_every(c, FILES)) or _any_pc(c)}


def objects(c: Ctx) -> dict:
    """The page Object storage: the stores and their buckets. A person who only sees the menu gets the buckets they own."""
    all_ = c.is_admin or menus.manages(c, "objects")
    names = _mine(c)
    stores, n = [], 0
    for e, kept in _every(c, OBJECTS):
        for o in kept["rows"]:
            rows = []
            for b in o["buckets"] or []:
                can = "Owner" if _named(b["owner"], names) else _may(b, names)
                if not (all_ or can):
                    continue
                open_ = any(x["allow"] and "Everyone" in x["who"] for x in b.get("policy") or [])
                row = {k: v for k, v in b.items() if k not in ("policy", "policyWhy")} | {"can": can, "wide": "Everyone may " + ("write" if any(x["writes"] and "Everyone" in x["who"] and x["allow"]
                                                                                                                                 for x in b.get("policy") or []) else "read") + " it" if open_ else ""}
                if all_:
                    row |= {"policy": b.get("policy"), "policyWhy": b.get("policyWhy", ""), "read": "policy" in b}
                rows.append(row)
            n += len(rows)
            if rows or all_:
                more = {"cap": o["cap"], "used": o["used"], "objects": o["objects"], "nodes": o["nodes"], "ips": o["ips"], "state": o["state"]} if all_ else {}
                stores.append({"id": o["id"], "name": o["name"], "pc": e.name, "pcId": e.id, "on": o.get("on", ""), "domain": o["domain"], "region": o["region"], "version": o["version"],
                               "at": kept["at"], "unread": o["buckets"] is None, "buckets": sorted(rows, key=lambda b: b["name"].lower())} | more)
    return {"stores": stores, "n": n, "all": all_, "read": bool(_every(c, OBJECTS)) or _any_pc(c)}


def _any_pc(c: Ctx) -> bool:
    """Whether a Prism Central is read at all: else the page says what to do first."""
    return any((e.meta or {}).get("prism", {}).get("at") for e in c.s.scalars(select(Element).where(Element.kind == "Prism Central")))
