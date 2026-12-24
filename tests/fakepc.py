"""2.5a: two stand-in Prism Centrals for IT operations, read and written as the real ones.

Every body sent is checked against Nutanix's own description of its API (tests/nutanix-v4.json, made by tools/nutanix_api.py from the
v4.0 packages): a field Nutanix does not know, a value it does not accept, a needed field left out, a text too long or with a
character it refuses stop the test. And the rules of nutanix.dev: each write has its NTNX-Request-Id; a PUT, a DELETE or an action on a
VM needs the ETag read just before (428 without it, 412 when the object changed); a write answers with a task to follow.

pc-anna (DC1) has anna (AHV, Production) and angharad (ESXi, Lab); pc-vortirgen (DC2) has vortirgen (AHV, Production) and blanchefleur
(AHV, Staging). The names are those of the sample of 2.5a.
"""

import base64
import copy
import datetime as dt
import json
import pathlib
import re
import uuid

import httpx

API = json.loads((pathlib.Path(__file__).parent / "nutanix-v4.json").read_text())
NEW = json.loads((pathlib.Path(__file__).parent / "nutanix-v4-projects.json").read_text())  # 2.6k: the first versions with projects
P1, P2 = "https://10.68.40.61:9440", "https://10.68.40.62:9440"
GIB, TIB = 1 << 30, 1 << 40
UUID = re.compile(r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")
SIMPLE = {"str": str, "int": int, "bool": bool, "float": (int, float)}


def u(name: str) -> str:
    """The uuid of a thing of the stand-in, from its name: the same at every run."""
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, name))


def check(kind: str, doc, at: str = "", api: dict = API) -> None:
    """A body is what Nutanix describes: raises AssertionError with the field that is not."""
    at = at or kind
    if kind.startswith("list["):
        assert isinstance(doc, list), f"{at}: a list is expected, not {type(doc).__name__}"
        for i, x in enumerate(doc):
            check(kind[5:-1], x, f"{at}[{i}]", api)
        return
    if kind in SIMPLE:
        assert isinstance(doc, SIMPLE[kind]) and (kind == "bool" or not isinstance(doc, bool)), f"{at}: {kind} is expected, not {doc!r}"
        return
    m = api["models"].get(kind)
    if m is None:
        return  # object, datetime
    if "values" in m:
        assert doc in m["values"], f"{at}: {doc!r} is not one of {m['values']}"
        return
    assert isinstance(doc, dict), f"{at}: an object is expected, not {doc!r}"
    for k, v in doc.items():
        if k in ("$objectType", "$reserved", "$unknownFields", "links", "tenantId"):
            continue
        f = m["fields"].get(k)
        assert f is not None, f"{at}: Nutanix has no field {k} in {kind}"
        if v is None:
            continue
        if f["kind"] == "one of":
            for i, one in enumerate(v if f.get("many") else [v]):
                t = (one or {}).get("$objectType")
                assert t in f["of"], f"{at}.{k}: $objectType {t!r} is not one of {f['of']}"
                check(t, one, f"{at}.{k}[{i}]" if f.get("many") else f"{at}.{k}", api)
            continue
        check(f["kind"], v, f"{at}.{k}", api)
        size = len(v) if isinstance(v, str) else v if isinstance(v, int) and not isinstance(v, bool) else None
        if size is not None:
            assert size <= f.get("max", size), f"{at}.{k}: more than {f.get('max')}"
            assert size >= f.get("min", size), f"{at}.{k}: less than {f.get('min')}"
        if isinstance(v, str) and f.get("pattern"):
            assert re.search(f["pattern"], v), f"{at}.{k}: {v!r} has a character Nutanix refuses ({f['pattern']})"
    for k, f in m["fields"].items():
        assert not f.get("needed") or doc.get(k) is not None, f"{at}: {k} is needed"


def match(q: str, doc: dict) -> bool:
    """The few $filter forms used: name eq 'x' and networkId eq 145."""
    for one in re.split(r"\s+and\s+", q.strip()):
        m = re.fullmatch(r"([\w/]+) eq ('(?:[^']|'')*'|\d+|true|false)", one.strip())
        assert m, f"a filter the stand-in does not know: {one}"
        v = doc
        for k in m[1].split("/"):
            v = (v or {}).get(k) if isinstance(v, dict) else None
        want = m[2][1:-1].replace("''", "'") if m[2].startswith("'") else {"true": True, "false": False}.get(m[2], None)
        if want is None:
            want = int(m[2])
        if v != want:
            return False
    return True


class PC:
    """One Prism Central: what it holds, by the address of its lists."""

    LISTS = {"networking/config/subnets": "subnets", "networking/config/virtual-switches": "vss", "networking/config/vpcs": "vpcs",
             "clustermgmt/config/clusters": "clusters", "clustermgmt/config/hosts": "hosts", "clustermgmt/config/storage-containers": "ctrs",
             "vmm/ahv/config/vms": "vms", "vmm/esxi/config/vms": "esx", "vmm/content/images": "images", "prism/config/categories": "cats", "prism/config/domain-managers": "dms",
             "microseg/config/policies": "pols", "microseg/config/address-groups": "ags", "microseg/config/service-groups": "sgs",
             "datapolicies/config/protection-policies": "pps", "volumes/config/volume-groups": "vgs", "volumes/config/iscsi-clients": "iscsi", "iam/authn/users": "users",
             "iam/authn/user-groups": "ugs", "iam/authz/roles": "roles", "iam/authz/authorization-policies": "acps",  # 2.6b: who may do what
             "dataprotection/config/recovery-points": "rps", "lifecycle/resources/entities": "lcm",
             "files/config/file-servers": "fss", "objects/config/object-stores": "oss",  # 2.7e
             "clustermgmt/config/system-user-passwords": "sups"}  # 2.7e: the system users of Prism
    UNDER = {"mount-targets": "shares", "buckets": "buckets", "quota-policies": "quotas"}  # 2.7e: the lists under a file server, a share, an object store: each row says its owner in "_of"

    def __init__(self, url: str, name: str, has: str = "v4.2"):
        self.url, self.name, self.has, self.ext = url, name, has, u(name)
        self.db = {k: {} for k in {*self.LISTS.values(), *self.UNDER.values()}}
        self.plans: dict[str, dict] = {}  # v3: uuid -> {"spec", "metadata"}
        self.etags: dict[str, int] = {}
        self.tasks: dict[str, dict] = {}
        self.projects = False  # 2.6k: Prism Central 7.6: see Prisms.seven_six
        self.db["dms"][self.ext] = {"extId": self.ext, "config": {"name": name}}

    def put(self, part: str, doc: dict) -> dict:
        """Add or change an object, with a new ETag."""
        self.db[part][doc["extId"]] = doc
        self.etags[doc["extId"]] = self.etags.get(doc["extId"], 0) + 1
        return doc

    def named(self, part: str, name: str) -> dict:
        """The object of this name."""
        return next(x for x in self.db[part].values() if x.get("name") == name)

    def cat(self, text: str) -> str:
        """The extId of "Key: Value", or an empty text."""
        k, _, v = text.partition(": ")
        return next((x["extId"] for x in self.db["cats"].values() if (x["key"], x["value"]) == (k, v)), "")

    def cats_of(self, vm: str) -> list[str]:
        """The categories of a VM by name."""
        x = next(x for x in self.db["vms"].values() if x["name"] == vm)
        return sorted(f"{self.db['cats'][c['extId']]['key']}: {self.db['cats'][c['extId']]['value']}" for c in x["categories"])


class Prisms:
    """Both Prism Centrals. prismnet._http and prism.fetch are replaced by it: see install()."""

    def __init__(self):
        self.pcs = {P1: PC(P1, "pc-anna"), P2: PC(P2, "pc-vortirgen")}
        self.calls: list[tuple[str, str, str, dict | None]] = []  # every write: (Prism Central, method, address, body)
        self.reads: list[str] = []
        self.pauses: list[float] = []  # the seconds a reading waited (pace.sleep)
        self.down: set[str] = set()  # these addresses do not answer
        self.refuse: list[str] = []  # 403 for these parts of an address
        self.readers: set[str] = set()  # 2.6b: these logins get 403 for each write
        self.fail: dict[str, str] = {}  # part of "METHOD address": the message of the task that fails
        self.busy: dict[str, int] = {}  # part of "METHOD address": how many times it answers 429 first
        self.meanwhile: dict[str, callable] = {}  # part of "METHOD address": run once just before, as someone else would
        self.polls = 1  # a task succeeds at this reading
        self.gone40 = False  # the address v4.0 is not served any more
        self.logins: set[str] = set()
        self.said: dict[str, list[dict]] = {}  # 2.7c: "pc-anna alerts", "pc-anna audits", "pc-anna events": what serviceability gives
        self.load: dict[str, dict] = {}  # 2.7c: the name of a cluster, a node or a VM -> its metrics, over the usual ones
        self.picky: set[str] = set()  # 2.7c: a query with one of these is refused with 400
        self.now = lambda: dt.datetime.now(dt.UTC)
        fill(self)

    # ---------- the two ways IT Factory calls

    def install(self, monkeypatch) -> "Prisms":
        """Take the place of the network."""
        from itfactory import pace, prism, prismnet, web
        monkeypatch.setattr(pace, "sleep", self.pauses.append)
        monkeypatch.setattr(prismnet, "_http", self)
        monkeypatch.setattr(prismnet, "sleep", lambda s: None)
        monkeypatch.setattr(prism, "fetch", self.fetch)
        monkeypatch.setattr(web, "check_target", lambda url: None)
        return self

    def fetch(self, c, base, path, auth, body=None):
        """prism.fetch: a reading."""
        st, ans, heads = self(c, "GET" if body is None else "POST", base + path, auth, body, {"NTNX-Request-Id": "read"})
        return st, ans | ({"_after": int(heads["Retry-After"])} if "Retry-After" in heads else {})  # as prism.fetch does

    def __call__(self, c, method, url, auth, body=None, headers=None):
        """prismnet._http: one call."""
        pc = next(p for k, p in self.pcs.items() if url.startswith(k))
        path = url[len(pc.url):]
        key = f"{method} {path}"
        if pc.url in self.down:
            raise httpx.ConnectError("refused")
        if auth is not None:
            self.logins.add(auth._auth_header if hasattr(auth, "_auth_header") else "")
        for k in list(self.meanwhile):
            if k in key:
                self.meanwhile.pop(k)()
        for k, n in list(self.busy.items()):
            if k in key and n > 0:
                self.busy[k] = n - 1
                return 429, {}, {"Retry-After": "1"}
        if any(k in path for k in self.refuse):
            return 403, {"data": {"error": [{"message": "Access denied"}]}}, {}
        if method in ("POST", "PUT", "DELETE") and not path.endswith("/list") and self.readers and login(auth) in self.readers:
            return 403, {"data": {"error": [{"message": "User is not allowed to do this operation"}]}}, {}
        if method == "OPTIONS":
            return 200, {"data": pc.has}, {}
        if path.startswith("/api/nutanix/v3/"):
            return self.v3(pc, method, path, copy.deepcopy(body), headers or {})
        m = re.match(r"^/api/([a-z]+)/(v4\.\d+)/([^?]*)(?:\?(.*))?$", path)
        new = bool(m) and pc.projects and m[2] == NEW["versions"].get(m[1])
        if not m or (self.gone40 and m[2] == "v4.0") or (m[2] != "v4.0" and not new and not (self.gone40 and m[2] == pc.has)):
            return 404, {}, {}
        self.api = NEW if new else API
        st, ans, heads = self.v4(pc, method, m[1], m[3], m[4] or "", copy.deepcopy(body), headers or {})
        if pc.projects and not new:  # the older versions say nothing of projects
            for x in ans.get("data") if isinstance(ans.get("data"), list) else [ans.get("data")]:
                for k in ("projectExtId", "isSharedWithAllProjects", "sharedWithProjects") if isinstance(x, dict) else ():
                    x.pop(k, None)
        return st, ans, heads

    def seven_six(self, url: str = P1) -> PC:
        """2.6k: this Prism Central is a 7.6: each VM has the id of its project, all zeros when it has none; its categories and policies are in no project."""
        pc = self.pcs[url]
        pc.projects, pc.has = True, "v4.4"
        for v in pc.db["vms"].values():
            v["projectExtId"] = u(f"project {pc.name} {v['_p']}") if v["_p"] else "00000000-0000-0000-0000-000000000000"
        return pc

    # ---------- v4

    def v4(self, pc: PC, method: str, area: str, rest: str, query: str, body, headers):
        """A v4 call."""
        parts = rest.split("/")
        key = f"{area}/{rest}"
        if method == "GET" and key in PC.LISTS:
            return self.listed(list(pc.db[PC.LISTS[key]].values()), query, key)
        if key.startswith("prism/config/tasks/"):
            return self.task(pc, parts[-1])
        if method == "GET" and area in ("files", "objects") and parts[-1] in PC.UNDER and len(parts) >= 4:  # 2.7e
            return self.listed([{k: v for k, v in x.items() if k != "_of"} for x in pc.db[PC.UNDER[parts[-1]]].values() if x["_of"] == parts[-2]], query, key)
        if area == "monitoring" and method == "GET" and parts[0] == "serviceability":
            return self.lines(self.said.get(f"{pc.name} {parts[1]}", []), query)
        if "stats" in parts[:2] and "$samplingInterval=" in query and "$samplingInterval=3600" not in query:
            return self.live(pc, area, parts, query)
        if "/stats/" in f"/{rest}/":
            return 200, {"data": self.stats(pc, rest)}, {}
        owner = next((v for k, v in PC.LISTS.items() if key.startswith(k + "/")), None) or ("new" if method == "POST" and key in PC.LISTS else None)
        if owner is None:
            return 404, {}, {}
        if method == "GET":
            return self.one(pc, owner, key)
        self.written(pc, method, area, rest, body, headers)
        if owner == "new":
            return self.create(pc, PC.LISTS[key], body, headers)
        ext, action = self.target(key)
        x = pc.db[owner].get(ext)
        if x is None:
            return 404, {"data": {"error": [{"message": "It does not exist"}]}}, {}
        if headers.get("If-Match") is None:
            return 428, {"data": {"error": [{"message": "If-Match is needed"}]}}, {}
        if headers["If-Match"] != f"etag-{pc.etags.get(ext, 1)}":
            return 412, {"data": {"error": [{"message": "The object changed"}]}}, {}
        why = next((m for k, m in self.fail.items() if k in f"{method} /{key}"), "")
        if why:
            return 202, self.begin(pc, why), {}
        if action:
            return 202, self.begin(pc, self.act(pc, x, action, body)), {}
        if method == "DELETE":
            return self.delete(pc, owner, x)
        assert body.get("extId") in (None, ext), "the document sent is the one read"
        if owner == "ctrs" and body["name"] != x["name"]:
            return 202, self.begin(pc, "Storage container rename is not supported on AHV"), {}
        pc.put(owner, x | body | {"extId": ext})
        return 202, self.begin(pc, "", ext), {}

    @staticmethod
    def target(key: str) -> tuple[str, str]:
        """The object of an address, and the action asked on it."""
        obj, _, action = key.partition("/$actions/")
        return obj.rsplit("/", 1)[1], action

    def listed(self, rows: list[dict], query: str, key: str):
        """A list, with $filter, $page and $limit."""
        q = dict(x.split("=", 1) for x in query.split("&") if "=" in x)
        if q.get("$filter"):
            rows = [x for x in rows if match(q["$filter"], x)]
        n, page = int(q.get("$limit", 50)), int(q.get("$page", 0))
        assert n <= 100, "at most 100 at a time"
        return 200, {"data": copy.deepcopy(rows[page * n:(page + 1) * n]), "metadata": {"totalAvailableResults": len(rows)}}, {}

    def one(self, pc: PC, owner: str, key: str):
        """One object with its ETag, or the list under it."""
        bits = key.split("/")
        if bits[-1] == "vnics":
            return self.listed([{"extId": u(f"{v['name']} nic"), "vmReference": v["extId"]} for v in pc.db["vms"].values() for n in v["nics"]
                                if n["networkInfo"]["subnet"]["extId"] == bits[-2]], "", key)
        if bits[-2] in pc.db["vgs"]:
            return self.group(pc, pc.db["vgs"][bits[-2]], bits[-1], key)
        if bits[-1] in ("disks", "host-nics"):
            return 200, {"data": []}, {}
        x = pc.db[owner].get(bits[-1])
        if x is None:
            return 404, {}, {}
        self.reads.append(f"{pc.name} {key}")
        return 200, {"data": {k: v for k, v in copy.deepcopy(x).items() if not k.startswith("_")}}, {"ETag": f"etag-{pc.etags.get(bits[-1], 1)}"}

    def group(self, pc: PC, x: dict, part: str, key: str):
        """2.5d: what is under a volume group: its disks, what is connected to it, its categories."""
        rows = {"disks": [{"extId": u(f"{x['name']} {i}"), "index": i, "diskSizeBytes": n * GIB} | ({"storageContainerId": x["_ctr"]} if x.get("_ctr") else {}) for i, n in enumerate(x.get("_disks") or [])],
                "vm-attachments": [{"extId": v} for v in self.linked(pc, x)[0]], "external-iscsi-attachments": [{"extId": c, "clusterReference": x["clusterReference"]} for c in self.linked(pc, x)[1]],
                "category-associations": [{"extId": c, "entityType": "CATEGORY"} for c in x.get("_cats") or []]}
        return self.listed(rows[part], "", key)

    @staticmethod
    def linked(pc: PC, x: dict) -> tuple[list[str], list[str]]:
        """The VMs and the iSCSI clients connected to a volume group."""
        return ([v["extId"] for v in pc.db["vms"].values() if any(d["backingInfo"].get("volumeGroupExtId") == x["extId"] for d in v["disks"])],
                [c["extId"] for c in pc.db["iscsi"].values() if any(x["extId"] in t["iscsiTargetName"] or t["iscsiTargetName"].endswith(":" + x["targetName"]) for t in c["attachedTargets"])])

    def written(self, pc: PC, method: str, area: str, rest: str, body, headers) -> None:
        """The rules every write obeys, and its body against Nutanix's description."""
        assert UUID.match(headers.get("NTNX-Request-Id", "")), "every write has a request id"
        self.calls.append((pc.name, method, f"{area}/{rest}", copy.deepcopy(body)))
        shape = re.sub(r"/[0-9a-f]{8}-[0-9a-f-]{27}", "/{extId}", f"{method} {area} {rest}")
        call = self.api["calls"].get(shape)
        assert call is not None, f"not a call of itfactory/ntnxapi.py: {shape}"
        for h in call["headers"]:
            assert headers.get(h), f"{shape} needs the header {h}"
        if call["body"]:
            check(call["body"], body, api=self.api)

    def create(self, pc: PC, part: str, body: dict, headers):
        """POST on a list."""
        why = next((m for k, m in self.fail.items() if k in f"POST {part}"), "")
        if why:
            return 202, self.begin(pc, why), {}
        ext = str(uuid.uuid4())
        x = {**body, "extId": ext}
        if part == "cats":
            if any((c["key"], c["value"]) == (body["key"], body["value"]) and c.get("projectExtId", "") == body.get("projectExtId", "") for c in pc.db["cats"].values()):
                return 409, {"data": {"error": [{"message": "The category exists"}]}}, {}
            return 201, {"data": pc.put(part, x)}, {}
        if part == "subnets":
            if any(s["networkId"] == body["networkId"] and s["clusterReference"] == body["clusterReference"] for s in pc.db[part].values()):
                return 409, {"data": {"error": [{"message": "VLAN in use"}]}}, {}
        if part == "ctrs":
            cl = headers["X-Cluster-Id"]
            assert cl in pc.db["clusters"], "X-Cluster-Id is a cluster of this Prism Central"
            if any(c["clusterExtId"] == cl and c["name"] == body["name"] for c in pc.db[part].values()):
                return 202, self.begin(pc, "Storage container name already exists"), {}
            x |= {"containerExtId": ext, "clusterExtId": cl, "isInternal": False}
        elif part == "pols" and pc.projects:
            refs = set(re.findall(r"[0-9a-f]{8}-[0-9a-f-]{27}", json.dumps(body["rules"])))
            if any(c.get("projectExtId", "") != body.get("projectExtId", "") for c in (pc.db["cats"][r] for r in refs if r in pc.db["cats"])):
                return 202, self.begin(pc, "The categories of the policy are not in its project"), {}
            if body.get("projectExtId") and body.get("isHitlogEnabled"):
                return 202, self.begin(pc, "Hit logs are not supported for a policy of a project"), {}
        if part in ("pols", "pps") and any(p["name"] == body["name"] for p in pc.db[part].values()):
            return 409, {"data": {"error": [{"message": "The name is in use"}]}}, {}
        pc.put(part, x)
        return 202, self.begin(pc, "", ext), {}

    def delete(self, pc: PC, part: str, x: dict):
        """DELETE, refused as Prism Central does while something uses the object."""
        ext = x["extId"]
        why = ""
        if part == "subnets" and any(n["networkInfo"]["subnet"]["extId"] == ext for v in pc.db["vms"].values() for n in v["nics"]):
            why = "The subnet has virtual NICs"
        if part == "vgs" and any(self.linked(pc, x)):
            why = "The volume group is attached"
        if part == "ctrs" and any((d["backingInfo"].get("storageContainer") or {}).get("extId") == ext for v in pc.db["vms"].values() for d in v["disks"]):
            why = "The storage container is not empty"
        if part == "ctrs" and x.get("_group"):  # 2.7b, as Jerem's lab said on 23 December 2026, 21:56
            return 500, {"data": {"error": [{"message": f"Failed to delete the Storage Container with the containerExtId - {ext} due to - Storage container {ext} is referenced by a "
                                                        "resource group. Remove the reference before deleting."}]}}, {}
        if part == "cats":
            uses = [p for p in pc.db["pps"].values() if ext in (p.get("categoryIds") or [])] + [p for p in pc.db["pols"].values() if ext in json.dumps(p)]
            if uses or any(c["extId"] == ext for v in pc.db["vms"].values() for c in v["categories"]):
                return 409, {"data": {"error": [{"message": "The category is in use"}]}}, {}
        if not why:
            pc.db[part].pop(ext)
        return (204, {}, {}) if part == "cats" else (202, self.begin(pc, why), {})

    def act(self, pc: PC, vm: dict, action: str, body: dict) -> str:
        """An action on a VM. Gives why it fails, or nothing."""
        if action in ("associate-categories", "disassociate-categories"):
            want = [c["extId"] for c in body["categories"]]
            assert all(c in pc.db["cats"] for c in want), "the categories exist on this Prism Central"
            if pc.projects and action.startswith("assoc") and any((pc.db["cats"][c].get("projectExtId") or "0") != ("0" if set(vm["projectExtId"]) <= {"0", "-"} else vm["projectExtId"]) for c in want):
                return (f"Failed to perform the operation 'Associate VM categories' on the VM with UUID '{vm['extId']}' and the project with UUID '{vm['projectExtId']}' because the project "  # as Jerem's lab, 22:29
                        "association check failed. The VM cannot be associated with entity 'Category'")
            have = [c for c in vm["categories"] if c["extId"] not in want]
            vm["categories"] = have + ([{"extId": c} for c in want] if action.startswith("assoc") else [])
            pc.put("vms", vm)
            return ""
        assert action == "migrate-vm-disks"
        to = body["migrateDisks"]["storageContainer"]["extId"]
        ctr = pc.db["ctrs"].get(to)
        if ctr is None or ctr["clusterExtId"] != vm["cluster"]["extId"]:
            return "The storage container is on another cluster"
        mine = {c["extId"] for c in vm["categories"]}
        if any(mine & set(p.get("categoryIds") or []) for p in pc.db["pps"].values()):
            return "The VM is protected"
        for d in vm["disks"]:
            if "storageContainer" in d["backingInfo"]:
                d["backingInfo"]["storageContainer"]["extId"] = to
        pc.put("vms", vm)
        return ""

    # ---------- tasks

    def begin(self, pc: PC, why: str, ext: str = "") -> dict:
        """A task: it ends at its polls-th reading."""
        t = f"ZXJnb24=:{uuid.uuid4()}"
        pc.tasks[t] = {"left": self.polls, "why": why, "ext": ext}
        return {"data": {"$objectType": "prism.v4.config.TaskReference", "extId": t}}

    def task(self, pc: PC, t: str):
        """GET of a task."""
        x = pc.tasks[t]
        x["left"] -= 1
        if x["left"] > 0:
            return 200, {"data": {"extId": t, "status": "RUNNING", "progressPercentage": max(1, 100 - 25 * x["left"])}}, {}
        if x["why"]:
            return 200, {"data": {"extId": t, "status": "FAILED", "errorMessages": [{"message": x["why"]}]}}, {}
        return 200, {"data": {"extId": t, "status": "SUCCEEDED", "progressPercentage": 100, "entitiesAffected": [{"extId": x["ext"]}] if x["ext"] else []}}, {}

    # ---------- 2.7c: live monitoring

    def lines(self, rows: list[dict], query: str):
        """Alerts, audits, events: isResolved eq false, creationTime gt, $orderby a date desc."""
        if any(x in query for x in self.picky):
            return 400, {"data": {"error": [{"message": "Invalid query"}]}}, {}
        q = dict(x.split("=", 1) for x in query.split("&") if "=" in x)
        f = q.get("$filter", "")
        assert f in ("", "isResolved eq false") or re.fullmatch(r"creationTime gt \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", f), f
        if f == "isResolved eq false":
            rows = [x for x in rows if not x.get("isResolved")]
        elif f:
            rows = [x for x in rows if dt.datetime.fromisoformat(x["creationTime"]) > dt.datetime.fromisoformat(f[16:])]
        if q.get("$orderby"):
            k, _, way = q["$orderby"].partition(" ")
            assert k in ("creationTime", "lastUpdatedTime") and way == "desc"
            rows = sorted(rows, key=lambda x: x.get(k) or x["creationTime"], reverse=True)
        n, page = int(q.get("$limit", 50)), int(q.get("$page", 0))
        return 200, {"data": copy.deepcopy(rows[page * n:(page + 1) * n]), "metadata": {"totalAvailableResults": len(rows)}}, {}

    def live(self, pc: PC, area: str, parts: list[str], query: str):
        """The statistics with a sampling interval: a list of {"value", "timestamp"} for a cluster or a node, points for a VM."""
        q = dict(x.split("=", 1) for x in query.split("&") if "=" in x)
        start, end, step = dt.datetime.fromisoformat(q["$startTime"]), dt.datetime.fromisoformat(q["$endTime"]), int(q["$samplingInterval"])
        assert start < end and step >= 30
        at = [start + dt.timedelta(seconds=step * i) for i in range(1, int((end - start).total_seconds() // step) + 1)]
        z = lambda t: t.isoformat().replace("+00:00", "Z")  # noqa: E731
        if area == "clustermgmt":
            what = "hosts" if len(parts) == 5 else "clusters"
            x = pc.db[what][parts[-1]]
            name = x.get("name") or x["hostName"]
            usual = {"hypervisorCpuUsagePpm": 390000, "aggregateHypervisorMemoryUsagePpm": 580000, "controllerAvgIoLatencyUsecs": 900, "controllerNumIops": 5200, "ioBandwidthKbps": 88000,
                     "storageCapacityBytes": 80 * TIB, "storageUsageBytes": 41 * TIB}
            return 200, {"data": {"extId": parts[-1]} | {k: [{"value": v, "timestamp": z(t)} for t in at] for k, v in (usual | self.load.get(name, {})).items()}}, {}
        usual = {"hypervisorCpuUsagePpm": 220000, "hypervisorMemoryUsagePpm": 610000, "controllerAvgIoLatencyMicros": 1800, "controllerNumIops": 140, "controllerIoBandwidthKbps": 3100,
                 "hypervisorNumReceivedBytes": 3072000, "hypervisorNumTransmittedBytes": 3072000, "hypervisorTimespanMicros": 30_000_000, "hypervisorCpuReadyTimePpm": 6000,
                 "hypervisorMemoryBalloonReclaimedBytes": 0, "hypervisorNumReceivePacketsDropped": 0}

        def points(name: str) -> list[dict]:
            return [{"timestamp": z(t), **usual, **self.load.get(name, {})} for t in at]
        vms = pc.db["vms" if parts[0] == "ahv" else "esx"]
        if len(parts) == 6:  # one disk
            return 200, {"data": {"extId": parts[5], "vmExtId": parts[3], "stats": points(f"{vms[parts[3]]['name']} {parts[5][:4]}")}}, {}
        if len(parts) == 4:
            return 200, {"data": {"extId": parts[3], "stats": points(vms[parts[3]]["name"])}}, {}
        n, page, rows = int(q["$limit"]), int(q["$page"]), list(vms.values())
        if "refuses a list that names none" in self.load and not str(q.get("$select") or "").startswith("stats/"):  # 2.8: as Jerem's Prism Central did, 24 December 2026
            return 400, {"data": {"error": [{"message": "Failed to perform the operation as the request is invalid.", "validationErrorMessages": [{"message": "No stats attributes were selected."}]}]}}, {}
        named = self.load.get("only when asked by name") is None or q.get("$select") == "*" or str(q.get("$select") or "").startswith("stats/")
        return 200, {"data": [{"extId": x["extId"], "stats": points(x["name"]) if named else []} for x in rows[page * n:(page + 1) * n]], "metadata": {"totalAvailableResults": len(rows)}}, {}

    def stats(self, pc: PC, rest: str) -> dict:
        """A few numbers of a cluster or a container."""
        ext = rest.rsplit("/", 1)[1]
        if "storage-containers" in rest:
            return {"storageUsageBytes": sum(d["backingInfo"]["diskSizeBytes"] for v in pc.db["vms"].values() for d in v["disks"] if (d["backingInfo"].get("storageContainer") or {}).get("extId") == ext)}
        free = {"anna": 40, "vortirgen": 38, "blanchefleur": 71, "angharad": 22}[pc.db["clusters"][ext]["name"]]
        return {"storageCapacityBytes": (free + 30) * TIB, "storageUsageBytes": 30 * TIB, "freePhysicalStorageBytes": free * TIB, "cpuCapacityHz": 10 ** 12, "cpuUsageHz": 3 * 10 ** 11,
                "memoryCapacityBytes": 4 * TIB, "overallMemoryUsageBytes": 2 * TIB}

    # ---------- v3: the recovery plans

    def v3(self, pc: PC, method: str, path: str, body, headers):
        """The v3 calls IT Factory makes."""
        p = path.removeprefix("/api/nutanix/v3/")
        if p == "recovery_plans/list":
            rows = [copy.deepcopy(x) | {"status": {"state": "COMPLETE"}} for x in pc.plans.values()]
            return 200, {"entities": rows, "metadata": {"total_matches": len(rows)}}, {}
        if p == "vms/list":
            rows = [{"metadata": {"uuid": v["extId"], "owner_reference": {"name": v["_o"]}, "project_reference": {"name": v["_p"]}}} for v in pc.db["vms"].values()]
            return 200, {"entities": rows[body["offset"]:body["offset"] + 500]}, {}
        if p.startswith("tasks/"):
            return 200, {"status": "SUCCEEDED"}, {}
        done = {"status": {"execution_context": {"task_uuid": str(uuid.uuid4())}}}
        self.calls += [(pc.name, method, p, copy.deepcopy(body))] if method != "GET" else []
        why = next((m for k, m in self.fail.items() if k in f"{method} {p}"), "")
        if why:
            return 422, {"message_list": [{"message": why}], "message": why}, {}
        if p == "recovery_plans" and method == "POST":
            uid = str(uuid.uuid4())
            assert body["metadata"]["kind"] == "recovery_plan" and body["spec"]["name"]
            pc.plans[uid] = {"spec": body["spec"], "metadata": {"kind": "recovery_plan", "uuid": uid, "spec_version": 0}}
            return 202, done | {"metadata": {"uuid": uid}}, {}
        uid = p.rsplit("/", 1)[1]
        if uid not in pc.plans:
            return 404, {}, {}
        if method == "GET":
            return 200, copy.deepcopy(pc.plans[uid]) | {"api_version": "3.1"}, {}
        if method == "DELETE":
            pc.plans.pop(uid)
            return 202, done, {}
        assert body["metadata"]["spec_version"] == pc.plans[uid]["metadata"]["spec_version"], "written with the spec_version read"
        pc.plans[uid] = {"spec": body["spec"], "metadata": body["metadata"] | {"spec_version": body["metadata"]["spec_version"] + 1}}
        return 202, done, {}


# ---------- what they hold at the start

def login(auth) -> str:
    """The user name a call signs in with."""
    return base64.b64decode(auth._auth_header.split()[1]).decode().partition(":")[0]


def roles(w: Prisms, who: dict[str, str], groups: dict[str, str] | None = None, kind: str = "LDAP") -> None:
    """2.6b: the authorization policies of both Prism Centrals, as v4 iam gives them. who: login -> role; groups: the DN of a group -> role."""
    for pc in w.pcs.values():
        for part in ("users", "ugs", "roles", "acps"):
            pc.db[part].clear()
        for name in ("Super Admin", "Prism Admin", "Prism Viewer", "Flow Viewer", "Subnet Maker", "Night Viewer"):
            pc.put("roles", {"extId": u(f"role {name}"), "displayName": name, "isSystemDefined": name not in ("Subnet Maker", "Night Viewer"), "operations": []})
        pc.put("users", {"extId": u("user admin"), "username": "admin", "userType": "LOCAL"})
        rows = [("Super Admin", {"user": {"uuid": {"anyof": [u("user admin")]}}})]
        for n, role in who.items():
            pc.put("users", {"extId": u(f"user {n}"), "username": n, "userType": kind})
            rows += [(role, {"user": {"uuid": {"anyof": [u(f"user {n}")]}}})] if role else []
        for dn, role in (groups or {}).items():
            pc.put("ugs", {"extId": u(f"group {dn}"), "name": dn.partition(",")[0][3:], "distinguishedName": dn, "groupType": "LDAP"})
            rows.append((role, {"user": {"group": {"anyof": [u(f"group {dn}")]}}}))
        for i, (role, who_) in enumerate(rows):
            pc.put("acps", {"extId": u(f"acp {i}"), "displayName": f"{role}_acp", "role": u(f"role {role}"), "identities": [{"$reserved": who_} if i % 2 else who_],
                            "entities": [{"$reserved": {"*": {"*": {"eq": "*"}}}}]})


def fill(w: Prisms) -> None:
    """The lab of the sample: names that differ, a payroll to secure and to copy, an old subnet and an old container."""
    a, b = w.pcs[P1], w.pcs[P2]
    for pc, name, hyp, nodes in ((a, "anna", "AHV", 4), (a, "angharad", "ESX", 4), (b, "vortirgen", "AHV", 4), (b, "blanchefleur", "AHV", 5)):
        pc.put("clusters", {"extId": u(name), "name": name, "config": {"hypervisorTypes": [hyp], "clusterFunction": ["AOS"], "buildInfo": {"version": "7.3"}}, "network": {}})
        pc.put("vss", {"extId": u(f"vs0 {name}"), "name": "vs0", "isDefault": True, "bondMode": "ACTIVE_BACKUP", "mtu": 1500, "clusters": [{"extId": u(name), "hosts": []}]})
        for n in range(1, nodes + 1):
            pc.put("hosts", {"extId": u(f"{name}-{n}"), "hostName": f"{name}-{n}", "cluster": {"uuid": u(name)}, "hypervisor": {"fullName": "Nutanix 2024" if hyp == "AHV" else "VMware ESXi 8"}})
    a.put("vss", {"extId": u("vs1 anna"), "name": "vs1", "isDefault": False, "bondMode": "BALANCE_TCP", "mtu": 9000, "clusters": [{"extId": u("anna"), "hosts": []}]})
    for pc in (a, b):
        pc.put("clusters", {"extId": pc.ext, "name": pc.name, "config": {"hypervisorTypes": ["AHV"], "clusterFunction": ["PRISM_CENTRAL"]}, "network": {}})
        for k, v in (("AppType", "Unclassified"), ("AppType", "CRM"), ("AppType", "Web"), ("AppTier", "Web"), ("AppTier", "App"), ("AppTier", "DB"), ("Environment", "Production"),
                     ("Environment", "Staging"), ("Backup", "Hourly"), ("ProtectionPolicy", "pp-web"), ("RecoveryPlan", "rp-web"), ("AppType", "Old")):
            pc.put("cats", {"extId": u(f"{pc.name} {k}: {v}"), "key": k, "value": v, "type": "USER"})

    def net(pc, cl, name, vlan, cidr, gw="", pool=None):
        ip, _, size = cidr.partition("/")
        v4 = {"ipSubnet": {"ip": {"value": ip, "prefixLength": 32}, "prefixLength": int(size)}}
        if gw:
            v4["defaultGatewayIp"] = {"value": gw, "prefixLength": 32}
        if pool:
            v4["poolList"] = [{"startIp": {"value": pool[0], "prefixLength": 32}, "endIp": {"value": pool[1], "prefixLength": 32}}]
        pc.put("subnets", {"extId": u(f"net {cl} {vlan}"), "name": name, "subnetType": "VLAN", "networkId": vlan, "clusterReference": u(cl), "virtualSwitchReference": u(f"vs0 {cl}"),
                           "ipConfig": [{"ipv4": v4}], "isExternal": False, "description": ""})
    for pc, cl, name, vlan, cidr, gw, pool in (
            (a, "anna", "prod-web", 141, "10.68.41.0/24", "10.68.41.1", ("10.68.41.100", "10.68.41.199")), (b, "vortirgen", "VLAN141", 141, "10.68.41.0/24", "10.68.41.1", None),
            (b, "blanchefleur", "Prod_Web", 141, "10.68.41.0/24", "10.68.41.1", None),
            (a, "anna", "mgmt", 140, "10.68.40.32/27", "10.68.40.33", None), (b, "vortirgen", "Management", 140, "10.68.40.32/27", "10.68.40.33", None), (b, "blanchefleur", "mgmt", 140, "10.68.40.32/27", "10.68.40.33", None),
            (a, "anna", "DMZ-160", 160, "10.68.60.0/26", "10.68.60.1", None), (b, "vortirgen", "dmz", 160, "10.68.60.0/26", "10.68.60.1", None),
            (a, "anna", "crm", 143, "10.68.43.0/24", "10.68.43.1", None), (b, "vortirgen", "crm", 143, "10.68.43.0/24", "10.68.43.1", None),
            (a, "anna", "payroll", 145, "10.68.45.0/25", "10.68.45.1", None), (b, "vortirgen", "payroll", 145, "10.68.45.0/25", "10.68.45.1", None),
            (b, "blanchefleur", "test-old", 713, "10.71.3.0/24", "10.71.3.1", ("10.71.3.50", "10.71.3.99")), (a, "anna", "old-dmz", 712, "10.71.2.0/24", "10.71.2.1", None),
            (b, "vortirgen", "old-dmz", 712, "10.71.2.0/24", "10.71.2.1", None)):
        net(pc, cl, name, vlan, cidr, gw, pool)

    def ctr(pc, cl, name, **more):
        ext = u(f"ctr {cl} {name}")
        pc.put("ctrs", {"extId": ext, "containerExtId": ext, "name": name, "clusterExtId": u(cl), "storagePoolExtId": u(f"pool {cl}"), "replicationFactor": 2, "isCompressionEnabled": True,
                        "compressionDelaySecs": 0, "onDiskDedup": "OFF", "erasureCode": "OFF", "isInternal": False, "maxCapacityBytes": 60 * TIB, **more})
    for pc, cl in ((a, "anna"), (b, "vortirgen"), (b, "blanchefleur"), (a, "angharad")):
        ctr(pc, cl, "SelfServiceContainer", isInternal=True)
    ctr(a, "anna", "prod-ctr")
    ctr(b, "vortirgen", "default-container-90210")
    ctr(b, "blanchefleur", "prod-ctr")
    ctr(b, "blanchefleur", "old-ctr", erasureCode="ON")
    ctr(b, "blanchefleur", "msp-00063ff0-76d3-4436-1ab9-7cc255904d14")  # 2.6d: the Kubernetes under Objects, whose disks are no VM's
    ctr(b, "blanchefleur", "objectsd8317067b371b41a96a98004b9b4fd130")  # and the data of its object store

    def vm(pc, cl, name, ip, vlan, cats, gib=100, box="prod-ctr", owner="alice", project="", on=True, tid=None):
        pc.put("vms", {"extId": u(f"vm {name}"), "name": name, "cluster": {"extId": u(cl)}, "powerState": "ON" if on else "OFF", "numSockets": 2, "numCoresPerSocket": 1,
                       "memorySizeBytes": 8 * GIB, "categories": [{"extId": pc.cat(c)} for c in cats], "_o": owner, "_p": project,
                       "nics": [{"networkInfo": {"subnet": {"extId": u(f"net {cl} {vlan}")}, "ipv4Config": {"ipAddress": {"value": ip}}}}],
                       "disks": [{"extId": u(f"disk {name}"), "diskAddress": {"busType": "SCSI", "index": 0}, "backingInfo": {"diskSizeBytes": gib * GIB, "storageContainer": {"extId": u(f"ctr {cl} {box}")}}}]})
        assert all(c["extId"] for c in pc.db["vms"][u(f"vm {name}")]["categories"]), cats
    env = "Environment: Production"
    for name, ip, cats in (("pay-web-01", 11, ["AppType: Unclassified", env]), ("pay-web-02", 12, ["AppType: Unclassified", env]), ("pay-app-01", 21, [env]), ("pay-db-01", 31, [env])):
        vm(a, "anna", name, f"10.68.45.{ip}", 145, cats, 155, owner="carol", project="Payroll")
    for name, ip, tier in (("crm-web-01", 11, "Web"), ("crm-app-01", 21, "App"), ("crm-db-01", 31, "DB")):
        vm(a, "anna", name, f"10.68.43.{ip}", 143, ["AppType: CRM", f"AppTier: {tier}", env], owner="bob")
    for name, ip in (("web-01", 11), ("web-02", 12), ("web-old-01", 51), ("web-old-02", 52)):
        vm(a, "anna", name, f"10.68.41.{ip}", 141, ["AppType: Web", "AppTier: Web", "ProtectionPolicy: pp-web", "RecoveryPlan: rp-web", env])
    for name, ip, gib, cats in (("reports-01", 61, 320, []), ("jenkins-01", 62, 210, []), ("gitlab-01", 63, 400, []), ("kafka-01", 71, 250, ["Backup: Hourly"]), ("kafka-02", 72, 250, ["Backup: Hourly"])):
        vm(b, "vortirgen", name, f"10.68.41.{ip}", 141, [env, *cats], gib, "default-container-90210")
    vm(b, "blanchefleur", "stage-01", "10.68.41.81", 141, ["Environment: Staging"])

    def policy(pc, name, cat, state, rules):
        pc.put("pols", {"extId": u(f"{pc.name} {name}"), "name": name, "type": "APPLICATION", "state": state, "scope": "ALL_VLAN", "isHitlogEnabled": True, "description": "", "rules": rules,
                        "lastUpdateTime": "2026-12-04T09:00:00Z"})
        assert cat

    def app(pc, cat, src, port, tier=""):
        sec = [pc.cat(cat)] + ([pc.cat(tier)] if tier else [])
        return {"extId": str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{cat}{src}{port}{tier}")), "type": "APPLICATION",
                "spec": {"$objectType": "microseg.v4.config.ApplicationRuleSpec", "securedGroupCategoryReferences": sec, "srcSubnet": {"value": src, "prefixLength": 32}, "isAllProtocolAllowed": False,
                         "tcpServices": [{"startPort": port, "endPort": port}]}}
    policy(a, "app-crm", a.cat("AppType: CRM"), "MONITOR", [app(a, "AppType: CRM", "10.68.40.61", 9100), app(a, "AppType: CRM", "10.68.41.20", 443, "AppTier: Web")])
    policy(a, "app-web", a.cat("AppType: Web"), "ENFORCE", [app(a, "AppType: Web", "10.68.40.61", 9100)])
    policy(a, "unclassified-monitor", a.cat("AppType: Unclassified"), "MONITOR",
           [{"extId": u("rule unclassified"), "type": "APPLICATION", "spec": {"$objectType": "microseg.v4.config.ApplicationRuleSpec", "securedGroupCategoryReferences": [a.cat("AppType: Unclassified")],
                                                                             "srcAllowSpec": "ALL", "isAllProtocolAllowed": True}}])

    def protect(pc, name, cats, frm, to, rpo=3600):
        loc = lambda lab, p, cl, first: {"label": lab, "domainManagerExtId": p.ext, "isPrimary": first,  # noqa: E731
                                         "replicationSubLocation": {"$objectType": "datapolicies.v4.config.NutanixCluster", "clusterExtIds": [u(cl)]}}
        sch = {"recoveryPointType": "CRASH_CONSISTENT", "recoveryPointObjectiveTimeSeconds": rpo, "retention": {"$objectType": "datapolicies.v4.config.LinearRetention", "local": 24, "remote": 48}}
        pc.put("pps", {"extId": u(f"{pc.name} {name}"), "name": name, "description": "", "categoryIds": [pc.cat(c) for c in cats],
                       "replicationLocations": [loc("primary", *frm, True), loc("recovery", *to, False)],
                       "replicationConfigurations": [{"sourceLocationLabel": "primary", "remoteLocationLabel": "recovery", "schedule": sch}, {"sourceLocationLabel": "recovery", "remoteLocationLabel": "primary", "schedule": sch}]})
    protect(a, "pp-web", ["ProtectionPolicy: pp-web"], (a, "anna"), (b, "vortirgen"))
    protect(b, "pp-kafka", ["Backup: Hourly"], (b, "vortirgen"), (a, "anna"))
    plan = {"spec": {"name": "rp-web", "description": "", "resources": {
        "stage_list": [{"stage_work": {"recover_entities": {"entity_info_list": [{"categories": {"RecoveryPlan": "rp-web"}}]}}, "delay_time_secs": 0}],
        "parameters": {"primary_location_index": 0, "availability_zone_list": [{"availability_zone_url": a.ext, "cluster_reference_list": [{"kind": "cluster", "uuid": u("anna")}]},
                                                                               {"availability_zone_url": b.ext, "cluster_reference_list": [{"kind": "cluster", "uuid": u("vortirgen")}]}],
                       "network_mapping_list": [{"availability_zone_network_mapping_list": [{"availability_zone_url": a.ext, "recovery_network": {"name": "prod-web"}},
                                                                                            {"availability_zone_url": b.ext, "recovery_network": {"name": "VLAN141"}}]}]}}},
            "metadata": {"kind": "recovery_plan", "uuid": u("rp-web"), "spec_version": 4}}
    a.plans[u("rp-web")], b.plans[u("rp-web")] = copy.deepcopy(plan), copy.deepcopy(plan)
    a.put("rps", {"extId": u("recovery point"), "creationTime": "2026-12-18T09:00:00Z", "recoveryPointType": "CRASH_CONSISTENT", "locationReferences": [{"locationExtId": u("vortirgen")}],
                  "vmRecoveryPoints": [{"vmExtId": u(f"vm {n}")} for n in ("web-01", "web-02", "web-old-01", "web-old-02")]})


PVCS = {n: f"{n}a7c1d2e-4b1f-4c55-9d0e-{n * 12}" for n in "123"}  # the claims of Kubernetes behind three volume groups


def volume_groups(w: Prisms) -> dict[str, str]:
    """2.5d: volume groups on pc-anna, as in the lab of Jerem (18 December 21:29): those of Kubernetes and of NDB, one over iSCSI, and some that nothing uses.

    Gives their uuids by name. Every object is put as Prism Central gives it: a VM has the volume group as a disk, an iSCSI client has its target.
    """
    a = w.pcs[P1]

    def vg(name, disks, cl="anna", cats=(), **more):
        ext = u(f"vg {name}")
        a.put("vgs", {"extId": ext, "name": name, "description": "", "clusterReference": u(cl), "sharingStatus": "NOT_SHARED", "targetName": f"{name.lower()}-{ext}", "usageType": "USER", "isHidden": False,
                      "shouldLoadBalanceVmAttachments": False, "storageFeatures": {}, "_disks": disks, "_cats": [a.cat(c) for c in cats], **more})
        return ext

    def give(vm, ext):
        v = a.named("vms", vm)
        v["disks"].append({"diskAddress": {"busType": "SCSI", "index": len(v["disks"])}, "backingInfo": {"$objectType": "vmm.v4.ahv.config.ADSFVolumeGroupReference", "volumeGroupExtId": ext}})
        a.put("vms", v)

    def client(iqn, targets, ip=""):
        a.put("iscsi", {"extId": u(iqn), "iscsiInitiatorName": iqn, "clusterReference": u("anna"), "targetParams": [], "attachedTargets": [{"iscsiTargetName": t, "numVirtualTargets": 32} for t in targets],
                        **({"iscsiInitiatorNetworkId": {"ipv4": {"value": ip, "prefixLength": 32}}} if ip else {})})
    out = {}
    for name, disks, more in ((f"pvc-{PVCS['1']}", [20], {}), (f"pvc-{PVCS['2']}", [8], {}), (f"pvc-{PVCS['3']}", [50], {}), ("ERA_pay-db-01_7969a10f", [100, 200], {}), ("ERA_gone_b750d547", [60], {}),
                              ("shared-data", [500, 500], {"sharingStatus": "SHARED"}), ("old-iscsi-data", [256], {"description": "Test of the old backup server"}), ("copied-data", [10], {"cats": ["ProtectionPolicy: pp-web"]}),
                              ("hidden-one", [5], {"isHidden": True}), ("lab-data", [1024], {"cl": "angharad"})):
        out[name] = vg(name, disks, **more)
    iqn = "iqn.2010-06.com.nutanix:"
    give("crm-app-01", out[f"pvc-{PVCS['1']}"])
    give("pay-db-01", out["ERA_pay-db-01_7969a10f"])
    client("iqn.1991-05.com.microsoft:crm-db-01.lab.test", [f"{iqn}shared-data-{out['shared-data']}-tgt0"])
    client("iqn.1994-05.com.redhat:3f2a9c11b7", [f"{iqn}shared-data-{out['shared-data']}"], "10.68.41.63")  # gitlab-01, on the other Prism Central
    client("iqn.1994-05.com.redhat:77aa00bb11", [f"{iqn}shared-data-{out['shared-data']}"])  # nobody knows it
    client("iqn.1994-05.com.redhat:idle", [])
    return out


def lab(admin) -> dict:
    """Both Prism Centrals in Components with their clusters, read once, and the account that writes. Gives the component ids by name."""
    from itfactory import db, prism, prismnet
    from itfactory.tables import Element
    read = admin.post("/api/accounts", json={"name": "svc-itf-read", "desc": "Reads Prism", "passwords": {"": "Read-Passw0rd-7"}}).json()["id"]
    write = admin.post("/api/accounts", json={"name": "svc-itf-write", "desc": "Writes in Prism", "passwords": {"": "Write-Passw0rd-7"}}).json()["id"]
    assert prismnet._http.__class__ is Prisms, "install() first"
    with db.session() as s:
        pcs = [Element(name=n, kind="Prism Central", meta={"region": r, "prism": {"url": url, "acc": read, "env": ""}})
               for n, url, r in (("pc-anna", P1, "Paris · DC1"), ("pc-vortirgen", P2, "Lyon · DC2"))]
        s.add_all(pcs)
        s.add_all([Element(name=n, kind=k, env=e, meta={}) for n, k, e in (("anna", "AHV cluster", "Production"), ("angharad", "Nutanix ESXi cluster", "Lab"),
                                                                         ("vortirgen", "AHV cluster", "Production"), ("blanchefleur", "AHV cluster", "Staging"))])
        s.commit()
        for e in pcs:
            prism.run_one(s, e, "test")
            s.commit()
        ids = {e.name: e.id for e in s.query(Element)}
    return ids | {"read": read, "write": write}
