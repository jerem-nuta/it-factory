"""2.5a, IT operations: what IT Factory writes in a Prism Central, one call at a time.

Each function makes one change and gives {"state": "done" | "exists" | "failed", "detail", and what the next step needs}. The rules of
nutanix.dev, for every one of them:

- an object is read alone just before (GET), then changed or deleted with its ETag (If-Match): what someone else wrote in between is
  never lost. When Prism Central answers 412 (the object changed), it is read again and the change is made again, three times at most;
- a POST, PUT or DELETE has its own NTNX-Request-Id, the same one when it is sent again after a 429 or a 503;
- the answer is a task: it is followed until it ends (prism.v4.config tasks; v3 tasks for recovery plans).

get is the call of prismdr.session, with the version this Prism Central needs (ntnxapi.Versions). The password is never here.
"""

import copy
import re

from . import prismdr, prismnet, prismprojects
from .net import Refused

LONG = 24 * 3600  # seconds to follow the move of the disks of one VM: terabytes take hours
TASK_WAIT = prismdr.TASK_WAIT
MADE = ("extId", "links", "tenantId", "$reserved", "$unknownFields", "$objectType")  # never sent when an object is created
NOT_SENT = {  # what Prism Central adds by itself: not sent when a deleted object is created again
    "subnet": (
        "metadata",
        "ipUsage",
        "virtualSwitch",
        "vpc",
        "clusterName",
        "hypervisorType",
        "bridgeName",
        "migrationState",
        "reservedIpAddresses",
        "dynamicIpAddresses",
        "ipPrefix",
        "isAdvancedNetworking",
    ),
    "container": (
        "containerExtId",
        "ownerExtId",
        "clusterExtId",
        "storagePoolExtId",
        "isMarkedForRemoval",
        "maxCapacityBytes",
        "logicalImplicitReservedCapacityBytes",
        "isInternal",
        "isEncrypted",
        "isSoftwareEncryptionEnabled",
        "isNfsWhitelistInherited",
        "nfsWhitelistAddress",
        "affinityHostExtId",
        "clusterName",
        "cacheDeduplication",
        "isInlineEcEnabled",
        "hasHigherEcFaultDomainPreference",
        "erasureCodeDelaySecs",
    ),
    "policy": ("createdBy", "creationTime", "lastUpdateTime", "isSystemDefined", "securedGroups"),
    "protect": ("ownerExtId",),
    "category": ("ownerUuid", "associations", "detailedAssociations", "type"),
}
LISTS = {
    "image": "vmm/v4.0/content/images",  # 2.7d
    "subnet": "networking/v4.0/config/subnets",
    "container": "clustermgmt/v4.0/config/storage-containers",
    "policy": "microseg/v4.0/config/policies",
    "protect": "datapolicies/v4.0/config/protection-policies",
    "category": "prism/v4.0/config/categories",
    "vg": "volumes/v4.0/config/volume-groups",
}
WORD = {"subnet": "the subnet", "container": "the storage container", "policy": "the security policy", "protect": "the protection policy", "category": "the category", "plan": "the recovery plan",
        "vg": "the volume group", "image": "the image"}
done = lambda detail="", **more: {"state": "done", "detail": detail, **more}  # noqa: E731
exists = lambda detail="", **more: {"state": "exists", "detail": detail, **more}  # noqa: E731
failed = lambda detail: {"state": "failed", "detail": detail}  # noqa: E731


def q(text: str) -> str:
    """A text inside a $filter: its quotes doubled."""
    return text.replace("'", "''")


def why(st: int, ans: dict, what: str) -> str:
    """What a refusal means, in words."""
    if st == 401:
        return f"Prism Central refused to {what}: the user name or the password of the account that writes is wrong."
    if st == 403:
        said = prismnet._error(ans)  # 2.6b: its own words too: an approval policy, a role, an object of the other site
        return f"Prism Central refused to {what}: the account that writes may not do it." + (f" It says: {said}" if said else "")
    if st == 404:
        return f"Prism Central does not have it any more: it was asked to {what}."
    return f"Prism Central answered {st} when asked to {what}. {prismnet._error(ans)}".strip()


def follow(get, ans: dict, wait: int = TASK_WAIT, tell=None) -> dict:
    """Follow a v4 task until it ends. tell(percent) is called at each reading. Gives the extId made, when the task says it."""
    task = str(((ans.get("data") or {}) if isinstance(ans.get("data"), dict) else {}).get("extId") or "")
    if not task:
        return done()
    waited, quiet = 0, 0
    while waited <= wait:
        st, body, _ = get("GET", f"/api/prism/v4.0/config/tasks/{task}")
        data = body.get("data") or {}
        status = str(data.get("status") or "").upper()
        if st == 200 and status == "SUCCEEDED":
            made = [str(x.get("extId") or "") for x in data.get("entitiesAffected") or [] if isinstance(x, dict)]
            return done(ext=made[0] if made else "")
        if st == 200 and status in ("FAILED", "CANCELED", "CANCELLED"):
            errs = data.get("errorMessages") or []
            return failed(("Prism Central did not do it: " + (str(errs[0].get("message", "")) if errs and isinstance(errs[0], dict) else "its task failed, with no reason given.")).strip())
        quiet = quiet + 1 if st != 200 else 0
        if quiet > 10:
            return failed(why(st, body, "follow its task") + " The change may be made: look at the tasks of Prism Central.")
        if tell:
            tell(int(data.get("progressPercentage") or 0))
        pause = 2 if waited < 60 else 10
        prismnet.sleep(pause)
        waited += pause
    return failed(f"Prism Central did not finish within {wait // 60} minutes: look at its tasks.")


def read(get, kind: str, ext: str) -> tuple[dict, str]:
    """One object and its ETag."""
    st, ans, hdrs = get("GET", f"/api/{LISTS[kind]}/{ext}")
    if st != 200 or not isinstance(ans.get("data"), dict):
        raise Refused(why(st, ans, f"read {WORD[kind]}"))
    return ans["data"], prismdr._etag(hdrs)


def find(get, kind: str, text: str, **more) -> list[dict]:
    """The objects of a list that match a $filter, and whose fields are exactly those given."""
    st, ans, _ = get("GET", f"/api/{LISTS[kind]}?$filter={text}&$limit=100")
    if st != 200:
        raise Refused(why(st, ans, f"look for {WORD[kind]}"))
    return [x for x in ans.get("data") or [] if isinstance(x, dict) and all(x.get(k) == v for k, v in more.items())]


def change(get, kind: str, ext: str, edit, what: str) -> dict:
    """Read an object, edit(doc) it (False: nothing to change), write it whole with its ETag; read again when someone changed it meanwhile."""
    st, ans, again = 0, {}, 0
    for again in range(3):  # noqa: B007  said after the loop
        doc, etag = read(get, kind, ext)
        new = copy.deepcopy(doc)
        if edit(new) is False:
            return exists("Prism Central has it already.")
        st, ans = prismdr._send(get, "PUT", f"/api/{LISTS[kind]}/{ext}", new, {"If-Match": etag})
        if st != 412:
            break
    if st not in (200, 202):
        return failed(why(st, ans, what) if st != 412 else f"Someone is changing {WORD[kind]} at the same time in Prism Central: try again in a moment.")
    return follow(get, ans) | ({"detail": "Someone had changed it since the check: read again, then written."} if again else {})


def remove(get, kind: str, ext: str, name: str, what: str) -> dict:
    """Delete an object that still has the name seen at the check. "kept" holds its settings, to create it again."""
    st, ans, doc = 0, {}, {}
    for _ in range(3):
        try:
            doc, etag = read(get, kind, ext)
        except Refused as e:
            return exists("It was deleted already in Prism Central.") if "does not have it any more" in str(e) else failed(str(e))
        now_named = str(doc.get("name") or f"{doc.get('key', '')}: {doc.get('value', '')}")
        if now_named != name:
            return failed(f"Nothing was deleted: it is now named {now_named} in Prism Central, not {name}.")
        st, ans = prismdr._send(get, "DELETE", f"/api/{LISTS[kind]}/{ext}", None, {"If-Match": etag})
        if st != 412:
            break
    if st not in (200, 202, 204):
        return failed(why(st, ans, what) if st != 412 else f"Nothing was deleted: someone is changing {WORD[kind]} at the same time.")
    return follow(get, ans) | {"kept": doc}


def again(get, kind: str, doc: dict) -> dict:
    """Create again what was deleted, with the settings kept."""
    new = {k: copy.deepcopy(v) for k, v in doc.items() if k not in MADE and k not in NOT_SENT[kind] and v is not None}
    for r in new.get("rules") or []:
        for k in ("extId", "links", "tenantId", "$reserved", "$unknownFields"):
            r.pop(k, None)
    head = {"X-Cluster-Id": str(doc.get("clusterExtId") or "")} if kind == "container" else {}
    return make(get, kind, new, head)


def make(get, kind: str, doc: dict, headers: dict | None = None) -> dict:
    """Create an object; gives its extId in "ext" when Prism Central says it."""
    st, ans = prismdr._send(get, "POST", f"/api/{LISTS[kind]}", doc, headers or {})
    if st not in (200, 201, 202):
        return failed(why(st, ans, f"create {WORD[kind]}"))
    if kind == "category":
        return done(ext=str((ans.get("data") or {}).get("extId") or ""))
    return follow(get, ans)


# ---------- volume groups (2.5d)

def vg_users(get, ext: str, doc: dict) -> tuple[set[str], int]:
    """What is connected to a volume group right now: the uuids of the VMs, and how many iSCSI clients.

    A Prism Central says it in the volume group itself since v4.1, and in two lists. One that says it nowhere raises: not known is not "nothing".
    """
    vms, clients, said = set(), set(), "attachments" in doc
    for x in doc.get("attachments") or []:
        x = x.get("attachment") if isinstance(x, dict) and isinstance(x.get("attachment"), dict) else x
        if isinstance(x, dict):
            (clients if "iscsi" in str(x.get("$objectType") or "").lower() or x.get("clusterReference") else vms).add(str(x.get("extId") or "?"))
    for part, found in (("vm-attachments", vms), ("external-iscsi-attachments", clients)):
        st, ans, _ = get("GET", f"/api/{LISTS['vg']}/{ext}/{part}?$limit=100")
        if st == 200:
            found |= {str(x.get("extId") or "?") for x in ans.get("data") or [] if isinstance(x, dict)}
        elif not said:
            raise Refused(why(st, ans, "look for what is connected to the volume group"))
    return vms, len(clients)


def vg_cats(get, ext: str) -> set[str]:
    """The categories of a volume group: a protection policy copies it by them."""
    st, ans, _ = get("GET", f"/api/{LISTS['vg']}/{ext}/category-associations?$limit=100")
    if st != 200:
        raise Refused(why(st, ans, "read the categories of the volume group"))
    return {str(x.get("extId") or "") for x in ans.get("data") or [] if isinstance(x, dict)}


# ---------- subnets


def rename_subnet(get, ext: str, old: str, new: str) -> dict:
    """A subnet takes its new name; refused when it no longer has the name seen at the check."""

    def edit(doc):
        if doc.get("name") == new:
            return False
        if doc.get("name") != old:
            raise Refused(f"Not renamed: it is now named {doc.get('name')} in Prism Central, not {old}.")
        doc["name"] = new

    return change(get, "subnet", ext, edit, f"rename {old}")


def subnet_cards(get, ext: str) -> int:
    """How many VM cards are on a subnet."""
    st, ans, _ = get("GET", f"/api/{LISTS['subnet']}/{ext}/vnics?$page=0&$limit=1")
    if st != 200:
        raise Refused(why(st, ans, "list the VM cards of the subnet"))
    n = (ans.get("metadata") or {}).get("totalAvailableResults")
    return int(n) if isinstance(n, int) else len(ans.get("data") or [])


def new_subnet(get, cluster: str, st: dict) -> dict:
    """A VLAN subnet on a cluster (its extId), on the virtual switch chosen; nothing when the VLAN is there already."""
    same = find(get, "subnet", f"networkId eq {int(st['vlan'])}", clusterReference=cluster)
    same = [x for x in same if str(x.get("subnetType") or "VLAN").upper() == "VLAN" and str(x.get("virtualSwitchReference") or "") in ("", st.get("vs") or str(x.get("virtualSwitchReference") or ""))]
    if same:
        return exists(f"VLAN {st['vlan']} is there already, as {same[0].get('name', 'a subnet')}: nothing was created.", ext=str(same[0].get("extId") or ""))
    doc = prismnet.body(
        st["name"],
        cluster,
        int(st["vlan"]),
        st["cidr"],
        st.get("gw", ""),
        tuple(st["pool"]) if st.get("pool") else None,
        st.get("dns") or [],
        st.get("domain", ""),
        "Made by IT Factory, IT operations",
        bool(st.get("ipam")),
    )
    if st.get("vs"):
        doc["virtualSwitchReference"] = st["vs"]
    if st.get("ext"):  # 2.5d: VPCs reach the outside through it; NAT is on by itself when nothing is said
        doc |= {"isExternal": True, "isNatEnabled": bool(st.get("nat"))}
    if st.get("adv"):  # 2.5d: the network controller, or VLAN basic networking; else what this Prism Central has by default
        doc["isAdvancedNetworking"] = st["adv"] == "controller"
    return make(get, "subnet", doc)


# ---------- storage containers


def container_doc(name: str, x: dict) -> dict:
    """The v4 storage container to create (clustermgmt.v4.config.StorageContainer). x: rf, comp, delay, dedup, ec, adv and res in bytes."""
    doc = {"name": name, "replicationFactor": int(x.get("rf") or 2), "isCompressionEnabled": bool(x.get("comp")), "onDiskDedup": x.get("dedup") or "OFF", "erasureCode": x.get("ec") or "OFF"}
    if doc["isCompressionEnabled"]:
        doc["compressionDelaySecs"] = int(x.get("delay") or 0)
    if x.get("adv"):
        doc["logicalAdvertisedCapacityBytes"] = int(x["adv"])
    if x.get("res"):
        doc["logicalExplicitReservedCapacityBytes"] = int(x["res"])
    return doc


def find_container(get, cluster: str, name: str) -> dict | None:
    """The container of this name on a cluster."""
    return next(iter(find(get, "container", f"name eq '{q(name)}'", name=name, clusterExtId=cluster)), None)


def new_container(get, cluster: str, name: str, settings: dict) -> dict:
    """A storage container on a cluster; nothing when this name is there already."""
    hit = find_container(get, cluster, name)
    if hit:
        return exists(f"{name} is there already: nothing was created.", ext=str(hit.get("containerExtId") or hit.get("extId") or ""))
    return make(get, "container", container_doc(name, settings), {"X-Cluster-Id": cluster})


def vm(get, ext: str) -> tuple[dict, str]:
    """A VM and its ETag."""
    st, ans, hdrs = get("GET", f"/api/vmm/v4.0/ahv/config/vms/{ext}")
    if st != 200 or not isinstance(ans.get("data"), dict):
        raise Refused(why(st, ans, "read the VM"))
    return ans["data"], prismdr._etag(hdrs)


def boxes(x: dict) -> set[str]:
    """The storage containers of the disks of a VM (not its volume groups)."""
    return {str((((d.get("backingInfo") or {}).get("storageContainer")) or {}).get("extId") or "") for d in x.get("disks") or [] if isinstance(d, dict)} - {""}


def move_disks(get, vm_ext: str, container: str, tell=None) -> dict:
    """Every disk of a VM to another container of its cluster, while it runs."""
    st, ans = 0, {}
    for _ in range(3):
        x, etag = vm(get, vm_ext)
        if boxes(x) <= {container}:
            return exists("Its disks are there already.")
        body = {"migrateDisks": {"$objectType": "vmm.v4.ahv.config.AllDisksMigrationPlan", "storageContainer": {"extId": container}}}
        st, ans = prismdr._send(get, "POST", f"/api/vmm/v4.0/ahv/config/vms/{vm_ext}/$actions/migrate-vm-disks", body, {"If-Match": etag})
        if st != 412:
            break
    if st not in (200, 202):
        return failed(why(st, ans, "move the disks of the VM"))
    return follow(get, ans, LONG, tell)


# ---------- categories


def cat_ids(get, texts: list[str], project: str = "") -> list[str]:
    """The extIds of categories written "Key: Value", for the VMs of a project; refused when one does not exist on this Prism Central."""
    out = []
    for t in texts:
        k, _, v = t.partition(": ")
        ext = prismdr.find_category(get, k, v, project)
        if not ext:
            raise Refused(f"The category {t} does not exist on this Prism Central{' in the project of this VM' if project else ''}.")
        out.append(ext)
    return out


def cats_off(get, texts: list[str]) -> list[str]:
    """The extIds of categories to take off a VM: each one with this key and value, whatever its project (the VM has one of them)."""
    out = []
    for t in texts:
        k, _, v = t.partition(": ")
        hits = [str(x.get("extId") or "") for x in prismdr.categories(get, k, v)]
        if not hits:
            raise Refused(f"The category {t} does not exist on this Prism Central.")
        out += hits
    return out


def vm_cats(get, vm_ext: str, add: list[str], off: list[str]) -> dict:
    """Categories (extIds) put on a VM, and taken off it."""
    out = exists("Nothing to change.")
    for ids, take in ((off, True), (add, False)):  # off first: a VM has one value of AppType
        if ids:
            r = prismdr.vm_categories(get, vm_ext, ids, remove=take)
            if r["state"] == "failed":
                return r
            out = r if r["state"] == "done" else out
    return out


# ---------- Flow security policies


def describe(text: str) -> str:
    """A description Nutanix accepts for a security policy: letters, digits and _:.()- only."""
    return re.sub(r"\s+", " ", re.sub(r"[^A-Za-z0-9 _:.()-]", " ", text)).strip()[:500]


def rule(sec: list[str], r: dict, ids) -> dict:
    """One rule of an application policy. r: dir (in, out), cats, net, any, ports [["TCP", 443, 443]], all; sec: the secured group by extId."""
    side = "src" if r["dir"] == "in" else "dest"
    sp = {"$objectType": "microseg.v4.config.ApplicationRuleSpec", "securedGroupCategoryReferences": sec}
    if r.get("cats"):
        sp[f"{side}CategoryReferences"] = ids(r["cats"])
    elif r.get("net"):
        ip, _, size = r["net"].partition("/")
        sp[f"{side}Subnet"] = {"value": ip, "prefixLength": int(size or 32)}
    else:
        sp[f"{side}AllowSpec"] = "ALL"
    ports = r.get("ports") or []
    if not ports:
        sp["isAllProtocolAllowed"] = True
    for proto, key in (("TCP", "tcpServices"), ("UDP", "udpServices")):
        rows = [{"startPort": int(a), "endPort": int(b)} for p, a, b in ports if p == proto]
        if rows:
            sp[key] = rows
    if any(p == "ICMP" for p, *_ in ports):
        sp["icmpServices"] = [{"isAllAllowed": True}]
    return {"type": "APPLICATION", "spec": sp}


def policy_doc(get, st: dict) -> dict:
    """The application policy of a step: its secured category, its tiers, its rules, inside its group, its mode."""
    seen: dict[str, str] = {}
    home = st.get("project") or ""

    def ids(texts):
        for t in texts:
            if t not in seen:
                seen[t] = cat_ids(get, [t], home)[0]
        return [seen[t] for t in texts]

    rules = [rule(ids([st["cat"], *([r["tier"]] if r.get("tier") else [])]), r, ids) for r in st["rules"]]
    rules.append(
        {"type": "INTRA_GROUP", "spec": {"$objectType": "microseg.v4.config.IntraEntityGroupRuleSpec", "securedGroupCategoryReferences": ids([st["cat"]]), "securedGroupAction": st["within"]}}
    )
    return {
        "name": st["name"],
        "type": "APPLICATION",
        "description": describe(st.get("descr") or "Made by IT Factory"),
        "state": st["mode"],
        "scope": "ALL_VLAN",
        "isHitlogEnabled": not home,  # 2.6k: Prism Central 7.6 has hit logs outside projects only
        "rules": rules,
    } | ({"projectExtId": home} if home else {})


def new_policy(get, st: dict) -> dict:
    """A security policy; nothing when its name is there already."""
    hit = find(get, "policy", f"name eq '{q(st['name'])}'", name=st["name"])
    if hit:
        return exists(f"{st['name']} is there already: nothing was created.", ext=str(hit[0].get("extId") or ""))
    return make(get, "policy", policy_doc(get, st))


def policy_mode(get, ext: str, mode: str) -> dict:
    """A security policy goes to Monitor or Enforce."""

    def edit(doc):
        if doc.get("state") == mode:
            return False
        doc["state"] = mode

    return change(get, "policy", ext, edit, f"move the security policy to {mode.lower()}")


def policy_rules(get, ext: str, cat: str, rules: list[dict]) -> dict:
    """More rules in an application policy, each for its whole secured group or one tier."""
    new = []
    home = prismprojects.clean(read(get, "policy", ext)[0].get("projectExtId"))
    for r in rules:
        ids = lambda texts: cat_ids(get, texts, home)  # noqa: E731
        new.append(rule(ids([cat, *([r["tier"]] if r.get("tier") else [])]), r, ids))

    def edit(doc):
        plain = lambda r: {k: v for k, v in (r.get("spec") or {}).items() if k not in ("$reserved", "$unknownFields")}  # noqa: E731
        have = [plain(r) for r in doc.get("rules") or []]
        todo = [r for r in new if plain(r) not in have]
        if not todo:
            return False
        doc["rules"] = (doc.get("rules") or []) + todo

    return change(get, "policy", ext, edit, "add the rules to the security policy")


# ---------- protection policies


def protect_doc(get, st: dict) -> dict:
    """A protection policy between two clusters: its category, its copies both ways, how many are kept on each side."""

    def loc(label, dm, cl, first):
        sub = {"$objectType": "datapolicies.v4.config.NutanixCluster", "clusterExtIds": [cl]}
        return {"label": label, "domainManagerExtId": dm, "isPrimary": first, "replicationSubLocation": sub}

    def schedule(here, there):
        out = {"recoveryPointType": st["type"], "recoveryPointObjectiveTimeSeconds": int(st["rpo"])}
        if int(st["rpo"]):  # a synchronous policy keeps no copies of its own
            out["retention"] = {"$objectType": "datapolicies.v4.config.LinearRetention", "local": int(here), "remote": int(there)}
        return out

    return {
        "name": st["name"],
        "description": "Made by IT Factory, IT operations",
        "categoryIds": cat_ids(get, [st["cat"]]),
        "replicationLocations": [loc("primary", st["dm"], st["cl"], True), loc("recovery", st["toDm"], st["toCl"], False)],
        "replicationConfigurations": [
            {"sourceLocationLabel": "primary", "remoteLocationLabel": "recovery", "schedule": schedule(st["keep"], st["toKeep"])},
            {"sourceLocationLabel": "recovery", "remoteLocationLabel": "primary", "schedule": schedule(st["toKeep"], st["keep"])},
        ],
    }


def new_protection(get, st: dict) -> dict:
    """A protection policy; nothing when its name is there already."""
    hit = find(get, "protect", f"name eq '{q(st['name'])}'", name=st["name"])
    if hit:
        return exists(f"{st['name']} is there already: nothing was created.", ext=str(hit[0].get("extId") or ""))
    return make(get, "protect", protect_doc(get, st))


def protection_cats(get, ext: str, texts: list[str]) -> dict:
    """A protection policy protects these categories, and only them."""
    ids = cat_ids(get, texts)

    def edit(doc):
        if sorted(doc.get("categoryIds") or []) == sorted(ids):
            return False
        doc["categoryIds"] = ids

    return change(get, "protect", ext, edit, "change the categories of the protection policy")


# ---------- recovery plans (v3)


def plan_subnet(spec: dict, az: str, old: str, new: str) -> bool:
    """In the network mappings of a plan, the subnet old of an availability zone is now new. False when no mapping names it."""
    hit = False
    for m in ((spec.get("resources") or {}).get("parameters") or {}).get("network_mapping_list") or []:
        for z in m.get("availability_zone_network_mapping_list") or []:
            if z.get("availability_zone_url") == az:
                for k in ("recovery_network", "test_network"):
                    if (z.get(k) or {}).get("name") == old:
                        z[k]["name"] = new
                        hit = True
    return hit


def remove_plan(get, uuid_: str, name: str) -> dict:
    """Delete a recovery plan (v3) that still has this name; "kept" holds its spec."""
    st, ans = prismdr.plan_get(get, uuid_)
    if st == 404:
        return exists("It was deleted already in Prism Central.")
    if st != 200:
        return failed(why(st, ans, "read the recovery plan"))
    spec = ans.get("spec") or {}
    if spec.get("name") != name:
        return failed(f"Nothing was deleted: it is now named {spec.get('name')} in Prism Central, not {name}.")
    st, ans = prismdr._send(get, "DELETE", f"/api/nutanix/v3/recovery_plans/{uuid_}", None, {})
    if st not in (200, 202, 204):
        return failed(why(st, ans, f"delete the recovery plan {name}"))
    return prismdr.follow_v3(get, ans) | {"kept": spec}


# ---------- read for the checks


def switches(get, clusters=()) -> list[dict]:
    """The virtual switches of a Prism Central: [{"id", "name", "default", "clusters"}].

    clusters (2.5d): the extIds that must have one. A cluster the list leaves out is asked alone, with the header X-Cluster-Id, which Nutanix
    keeps for this list only (ntnx-networking-py-client 4.4.2, list_virtual_switches).
    """
    path = "/api/networking/v4.0/config/virtual-switches?$page=0&$limit=100"
    st, ans, _ = get("GET", path)
    if st != 200:
        raise Refused(why(st, ans, "list the virtual switches"))

    def rows(data, alone: str = "") -> list[dict]:
        return [{"id": str(x.get("extId") or ""), "name": str(x.get("name") or ""), "default": bool(x.get("isDefault")),
                 "clusters": {str(k.get("extId") or "") for k in x.get("clusters") or [] if isinstance(k, dict)} - {""} or ({alone} if alone else set())} for x in data or []]

    out = rows(ans.get("data"))
    for ext in clusters:
        if any(ext in x["clusters"] for x in out):
            continue
        st, ans, _ = get("GET", path, None, {"X-Cluster-Id": ext})
        for x in rows(ans.get("data"), ext) if st == 200 else []:
            hit = next((y for y in out if y["id"] == x["id"]), None)
            if hit is not None:
                hit["clusters"] |= x["clusters"]
            else:
                out.append(x)
    return out


def domain_manager(get) -> str:
    """The extId of this Prism Central itself, which a protection policy names."""
    st, ans, _ = get("GET", "/api/prism/v4.0/config/domain-managers?$page=0&$limit=1")
    ext = str(((ans.get("data") or [{}])[0] or {}).get("extId") or "") if st == 200 else ""
    if not ext:
        raise Refused(why(st, ans, "say its own identifier"))
    return ext
