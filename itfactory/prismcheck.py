"""2.5a: a read-only check of the Prism Central addresses IT operations uses (python -m itfactory prism-check).

It asks each Prism Central of Components, with the account of its readings, which v4 version it has, then reads one object of each
kind. It changes nothing. It prints no name, no address and no password of yours: only the answers (200, 403...), how many objects
there are, the names of the fields, and a few words of the API itself (VLAN, APPLICATION, ENFORCE...).
"""

import httpx
from sqlalchemy import select

from itfactory import db, prism, prismnet, web
from itfactory.tables import Element

AREAS = ("networking", "clustermgmt", "vmm", "prism", "microseg", "datapolicies", "dataprotection", "volumes")
READS = (("Subnets", "networking", "config/subnets"), ("Virtual switches", "networking", "config/virtual-switches"),
         ("VPCs", "networking", "config/vpcs"), ("Floating IPs", "networking", "config/floating-ips"),
         ("Storage containers", "clustermgmt", "config/storage-containers"), ("VMs", "vmm", "ahv/config/vms"), ("Categories", "prism", "config/categories"),
         ("Security policies", "microseg", "config/policies"), ("Address groups", "microseg", "config/address-groups"),
         ("Service groups", "microseg", "config/service-groups"), ("Protection policies", "datapolicies", "config/protection-policies"),
         ("Prism Centrals", "prism", "config/domain-managers"), ("Volume groups", "volumes", "config/volume-groups"), ("iSCSI clients", "volumes", "config/iscsi-clients"))
WORDS = {"subnetType", "state", "type", "scope", "erasureCode", "onDiskDedup", "replicationFactor", "secureGroupAction", "recoveryPointType", "isPrimary", "$objectType",
         "recoveryPointObjectiveTimeSeconds", "status", "bondMode", "usageType", "sharingStatus", "attachmentType"}


def fields(x, at="", depth=0) -> list[str]:
    """The names of the fields of an answer, never their values, except the words of the API itself."""
    out = []
    for k, v in (x.items() if isinstance(x, dict) else ()):
        if k in ("$reserved", "$unknownFields", "links", "tenantId") or (k == "$objectType" and not at):
            continue
        one = v[0] if isinstance(v, list) and v else v
        name = f"{at}{k}{'[]' if isinstance(v, list) else ''}"
        if isinstance(one, dict) and depth < 4:
            out += fields(one, name + ".", depth + 1) or [name]
        else:
            word = k in WORDS and (isinstance(one, (bool, int)) or (isinstance(one, str) and (k == "$objectType" or one.isupper())))
            out.append(f"{name}={one}" if word else name)
    return out


def one(get, say) -> None:
    """One Prism Central."""
    for a in AREAS:
        st, ans, _ = get("OPTIONS", f"/api/{a}/unversioned/info")
        say(f"  version of {a}: {ans.get('data') if st == 200 and isinstance(ans.get('data'), str) else f'answer {st}'}")
    for what, area, path in READS:
        st, ans, _ = get("GET", f"/api/{area}/v4.0/{path}?$page=0&$limit=1")
        rows = ans.get("data") if isinstance(ans.get("data"), list) else []
        line = f"  {what}: {st}, {(ans.get('metadata') or {}).get('totalAvailableResults', len(rows))} there"
        ext = str((rows[0] if rows else {}).get("extId") or "")
        doc = rows[0] if rows else {}
        if ext:
            st, ans, hdrs = get("GET", f"/api/{area}/v4.0/{path}/{ext}")
            line += f"; alone: {st}, ETag {'yes' if any(k.lower() == 'etag' and v for k, v in (hdrs or {}).items()) else 'no'}"
            doc = ans.get("data") if isinstance(ans.get("data"), dict) else doc
            if what == "Subnets":
                line += f"; its VM cards: {get('GET', f'/api/{area}/v4.0/{path}/{ext}/vnics?$page=0&$limit=1')[0]}"
        say(line)
        if doc:
            say("      " + ", ".join(fields(doc)))
    st, ans, _ = get("POST", "/api/nutanix/v3/recovery_plans/list", {"kind": "recovery_plan", "length": 1, "offset": 0})
    say(f"  Recovery plans (v3): {st}, {(ans.get('metadata') or {}).get('total_matches', len(ans.get('entities') or []))} there")
    for v in ("v4.2", "v4.3"):
        say(f"  Recovery plans ({v}): {get('GET', f'/api/datapolicies/{v}/config/recovery-plans?$page=0&$limit=1')[0]}")


def main(say=print) -> None:
    """Every Prism Central of Components that has an address and an account for its readings."""
    if db.db.engine is None:
        db.connect()
    with db.session() as s:
        pcs = [e for e in s.scalars(select(Element).where(Element.kind == "Prism Central").order_by(Element.id)) if ((e.meta or {}).get("prism") or {}).get("url")]
        if not pcs:
            say("No Prism Central has an address for its readings yet: Administration, Components, the Prism Central, Versions from Prism.")
        for n, e in enumerate(pcs, 1):
            say(f"Prism Central {n} of {len(pcs)}")
            try:
                cfg = e.meta["prism"]
                login, password = prism.credentials(s, cfg)
                web.check_target(cfg["url"])
                auth = httpx.BasicAuth(login, password)
                with web.client(web.published_cas(s), timeout=30) as c:
                    one(lambda m, p, d=None, h=None, c=c, b=cfg["url"].rstrip("/"), a=auth: prismnet._http(c, m, b + p, a, d, h), say)
            except (prism.Refused, web.Refused) as x:
                say(f"  Not read: {type(x).__name__}. Look at this Prism Central in Components: its last reading says why.")
            except httpx.HTTPError as x:
                say(f"  Not read: {web.why(x)}")
    say("End of the check: nothing was changed.")


if __name__ == "__main__":
    main()
