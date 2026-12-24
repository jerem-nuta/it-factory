"""2.7e: Nutanix Files and Nutanix Objects, read from Prism Central with the account that reads (nas.py). Nothing is written."""

import fakepc
import pytest
from conftest import DIR
from fakepc import P1, u

from itfactory import db, prism
from itfactory.tables import Element, GroupRight


def fill(w: fakepc.Prisms, url: str = P1) -> None:
    """A file server with three shares and an NFS export, an object store with three buckets."""
    pc = w.pcs[url]
    fs, osid = u("fs-paris"), u("objects-paris")
    cl = next(iter(pc.db["clusters"].values()))["extId"]
    pc.put("fss", {"extId": fs, "name": "fs-paris", "version": "5.1.1", "dnsDomainName": "lab.example", "clusterExtId": cl})
    ace = lambda who, can, allow=True: {"userOrGroupName": who, "accessType": can, "permissionType": "ALLOW" if allow else "DENY"}  # noqa: E731
    for name, more in (("finance", {"protocol": "SMB", "smbProperties": {"shareACL": [ace("LAB\\Network", "CHANGE"), ace("LAB\\Admins", "FULL_CONTROL")], "isAccessBasedEnumerationEnabled": True}}),
                       ("public", {"protocol": "SMB", "smbProperties": {"shareACL": [ace("Everyone", "READ")]}}),
                       ("hr", {"protocol": "SMB", "maxSizeGB": 200, "smbProperties": {"shareACL": [ace("LAB\\Users", "READ"), ace("bob", "FULL_CONTROL", False)], "isSmb3EncryptionEnabled": True}}),
                       ("builds", {"protocol": "NFS", "nfsProperties": {"accessType": "READ_WRITE", "squashType": "ROOT_SQUASH", "authenticationType": "SYSTEM"}})):
        pc.put("shares", {"extId": u(f"share {name}"), "name": name, "path": f"/{name}", "type": "GENERAL", "_of": fs} | more)
    for i in (1, 2, 3):  # its three VMs: one card on the network of the CVMs (storage), one for the clients
        pc.put("vms", {"extId": u(f"vm fsvm {i}"), "name": f"NTNX-fs-paris-{i}", "cluster": {"extId": cl}, "powerState": "ON", "numSockets": 4, "numCoresPerSocket": 1, "memorySizeBytes": 12 * 2**30,
                       "categories": [], "_o": "admin", "_p": "", "disks": [],
                       "nics": [{"networkInfo": {"subnet": {"extId": u("net anna 140")}, "ipv4Config": {"ipAddress": {"value": f"10.68.40.{60 + i}"}}}},
                                {"networkInfo": {"subnet": {"extId": u("net anna 145")}, "ipv4Config": {"ipAddress": {"value": f"10.68.45.{60 + i}"}}}}]})
    pc.put("quotas", {"extId": u("q1"), "principalName": "LAB\\Users", "principalType": "GROUP", "sizeInBytes": 50 * 2**30, "enforcementType": "HARD", "_of": u("share hr")})
    pc.put("oss", {"extId": osid, "name": "objects-paris", "domain": "objects.lab.example", "region": "paris", "state": "OBJECT_STORE_AVAILABLE", "numWorkerNodes": 3, "totalCapacityGiB": 2048,
                   "storageUsageBytes": 310 * 2**30, "objectCount": 120000, "clusterExtId": cl, "publicNetworkIps": [{"ipv4": {"value": "192.0.2.90"}}]})
    for name, owner, more in (("backups", "svc-hycu", {"isObjectLockEnabled": True, "objectLockRetentionSecs": 30 * 86400, "versioningState": "ENABLED"}), ("carol-data", "carol", {}), ("logs", "alice", {})):
        pc.put("buckets", {"extId": u(f"bucket {name}"), "name": name, "ownerName": owner, "objectCount": 10, "storageUsageBytes": 2**30, "_of": osid} | more)


@pytest.fixture
def w(admin, monkeypatch):
    w = fakepc.Prisms().install(monkeypatch)
    fill(w)
    w.ids = fakepc.lab(admin)
    return w


def menu(admin, group: str, **levels) -> None:
    assert admin.put("/api/menus", json={"lines": {f"{DIR}|{group.lower()}": levels}}).status_code == 200


def test_the_reading_keeps_shares_and_buckets_and_writes_nothing(admin, w):
    assert not [c for c in w.calls if c[1] != "GET" and not c[2].endswith("/list")], "nothing but reads"
    got = admin.get("/api/apps/files/shares").json()
    (fs,) = got["servers"]
    assert (fs["name"], fs["pc"], fs["on"], fs["version"], got["n"], got["all"]) == ("fs-paris", "pc-anna", "anna", "5.1.1", 4, True), got
    by = {x["name"]: x for x in fs["shares"]}
    assert by["finance"]["acl"] == [{"who": "LAB\\Network", "allow": True, "can": "Changes"}, {"who": "LAB\\Admins", "allow": True, "can": "Full control"}] and by["finance"]["abe"]
    assert by["public"]["wide"] == "Everyone may open it" and by["builds"]["wide"] == "Every machine may mount it" and got["wide"] == 2 and not by["hr"]["wide"]
    assert by["hr"]["quotas"] == [{"who": "LAB\\Users", "kind": "GROUP", "bytes": 50 * 2**30, "how": "HARD"}] and by["hr"]["max"] == 200 and by["hr"]["enc"]
    assert by["builds"]["nfs"]["squash"] == "ROOT_SQUASH" and by["builds"]["proto"] == "NFS"
    assert (by["builds"]["squash"], by["builds"]["nfsCan"], by["finance"]["abe"], by["hr"]["abe"]) == ("ROOT_SQUASH", "READ_WRITE", True, False)
    vms = fs["vms"]
    assert [v["name"] for v in vms] == ["NTNX-fs-paris-1", "NTNX-fs-paris-2", "NTNX-fs-paris-3"] and all(v["on"] and len(v["cards"]) == 2 for v in vms), vms
    assert {c["role"] for v in vms for c in v["cards"]} <= {"Storage", "Client", "Network"} and all(c["ips"] for v in vms for c in v["cards"]), vms
    obj = admin.get("/api/apps/objects/buckets").json()
    (st,) = obj["stores"]
    assert (st["name"], st["on"], st["nodes"], st["ips"], obj["n"]) == ("objects-paris", "anna", 3, ["192.0.2.90"], 3) and st["buckets"][0] | {} == st["buckets"][0]
    b = {x["name"]: x for x in st["buckets"]}
    assert b["backups"]["lock"] and b["backups"]["lockSecs"] == 30 * 86400 and b["backups"]["versions"] == "ENABLED" and b["carol-data"]["owner"] == "carol"
    with db.session() as s:
        said = s.get(Element, w.ids["pc-anna"]).meta["prism"]
    assert "1 file server(s), 4 shares" in str(said) and "1 object store(s), 3 buckets" in str(said)


def test_a_person_sees_what_their_groups_may_open(admin, user, carol, w):
    assert user.get("/api/apps/files/shares").status_code in (403, 404)  # the menus start hidden
    menu(admin, "Users", files="sees", objects="sees")
    bob = user.get("/api/apps/files/shares").json()
    names = lambda r: sorted(x["name"] for f in r["servers"] for x in f["shares"])  # noqa: E731
    assert names(bob) == ["public"] and not bob["all"] and bob["wide"] == 0, "hr has a Deny line for bob; finance is for Network"
    assert "acl" not in bob["servers"][0]["shares"][0] and "quotas" not in str(bob)
    assert bob["servers"][0]["vms"] == [], "the VMs of a file server and their addresses are for who manages Files"
    car = carol.get("/api/apps/files/shares").json()
    assert names(car) == ["finance", "hr", "public"] and {x["name"]: x["can"] for x in car["servers"][0]["shares"]} == {"finance": "Changes", "hr": "Reads", "public": "Reads"}
    assert user.get("/api/apps/files/shares?who=network").json()["who"] == [], "only who manages Files asks for someone else"
    assert [x["name"] for s in carol.get("/api/apps/objects/buckets").json()["stores"] for x in s["buckets"]] == ["carol-data"]
    assert user.get("/api/apps/objects/buckets").json()["stores"] == [] and "cap" not in str(carol.get("/api/apps/objects/buckets").json())


def test_what_can_this_group_open(admin, carol, w):
    got = admin.get("/api/apps/files/shares?who=Network").json()
    assert got["who"] == ["network"] and sorted((x["name"], x["can"]) for f in got["servers"] for x in f["shares"]) == [("finance", "Changes"), ("public", "Reads")]
    assert [x["name"] for f in admin.get("/api/apps/files/shares?who=bob").json()["servers"] for x in f["shares"]] == ["public"], "a Deny line wins"
    with db.session() as s:  # the group Network gets a right, then a line of Menus and groups
        s.add(GroupRight(dir_id=DIR, name="Network", right="User"))
        s.commit()
    menu(admin, "Network", files="manages")
    assert carol.get("/api/apps/files/shares?who=users").json()["n"] == 2 and carol.get("/api/apps/files/shares").json()["all"]


def test_a_prism_central_without_files_keeps_what_was_read(admin, w):
    w.refuse += ["/api/files/", "/buckets"]
    with db.session() as s:
        prism.run_one(s, s.get(Element, w.ids["pc-anna"]), "test")
        s.commit()
    assert admin.get("/api/apps/files/shares").json()["n"] == 4, "refused this time: the shares of the reading before stay"
    (st,) = admin.get("/api/apps/objects/buckets").json()["stores"]
    assert st["unread"] and st["buckets"] == [], "the store is there, its buckets were not given"
    assert admin.delete(f"/api/components/{w.ids['pc-anna']}").status_code in (200, 409)


def test_the_policy_of_a_bucket_says_who_reads_and_who_writes(admin, user, carol, w, monkeypatch):
    """Jerem, 24 December 2026, 14:29: "Policy for bucket agree just permissions to read and write"."""
    import httpx
    from conftest import audit

    from itfactory import s3
    asked = []
    docs = {"backups": {"Statement": [{"Effect": "Allow", "Principal": {"AWS": ["arn:aws:iam::1:user/svc-hycu"]}, "Action": ["s3:GetObject", "s3:PutObject", "s3:ListBucket"],
                                       "Resource": ["arn:aws:s3:::backups", "arn:aws:s3:::backups/*"]}]},
            "logs": {"Statement": [{"Effect": "Allow", "Principal": "*", "Action": "s3:GetObject", "Resource": "arn:aws:s3:::logs/public/*"},
                                   {"Effect": "Allow", "Principal": {"AWS": "carol"}, "Action": "s3:*", "Resource": "arn:aws:s3:::logs/*"}]}}

    def answer(r: httpx.Request) -> httpx.Response:
        asked.append((r.method, r.url.host, r.url.path, r.url.query.decode(), r.headers["authorization"][:60]))
        name = r.url.path.strip("/")
        if name not in docs:
            return httpx.Response(404, content=b"<Error><Code>NoSuchBucketPolicy</Code></Error>")
        return httpx.Response(200, json=docs[name])
    monkeypatch.setattr(s3.web, "client", lambda cas="", timeout=0: httpx.Client(transport=httpx.MockTransport(answer)))
    monkeypatch.setattr(s3.web, "check_target", lambda url: None)
    acc = admin.post("/api/accounts", json={"name": "AKIAOBJECTSREAD", "desc": "Reads the bucket policies", "passwords": {"": "s3-Secret-Key-77"}}).json()["id"]
    k = admin.get("/api/apps/objects/keys").json()
    (st,) = k["stores"]
    assert st["guess"] == "https://objects-paris.objects.lab.example" and acc in {a["id"] for a in k["accounts"]} and user.get("/api/apps/objects/keys").status_code in (403, 404)
    put = lambda **f: admin.put("/api/apps/objects/keys", json={"store": st["id"], "acc": acc, "url": "https://objects.lab.example"} | f)  # noqa: E731
    assert put(url="http://objects.lab.example").status_code == 400 and put(store="nope").status_code == 404 and not asked
    r = put()
    assert r.status_code == 200 and r.json()["read"] == 3, r.text
    assert {a[0] for a in asked} == {"GET"} and {a[3] for a in asked} == {"policy"} and all(a[4].startswith("AWS4-HMAC-SHA256 Credential=AKIAOBJECTSREAD") for a in asked), "reads only, signed"
    b = {x["name"]: x for x in admin.get("/api/apps/objects/buckets").json()["stores"][0]["buckets"]}
    assert b["backups"]["policy"] == [{"who": ["svc-hycu"], "allow": True, "reads": True, "writes": True, "on": "*, the bucket itself"}] and b["backups"]["wide"] == ""
    assert b["logs"]["wide"] == "Everyone may read it" and b["logs"]["policy"][0]["on"] == "public/*" and b["carol-data"]["policy"] == [] and b["carol-data"]["read"]
    assert "s3-Secret-Key-77" not in str(admin.get("/api/apps/objects/buckets").json()) + str(admin.get("/api/apps/objects/keys").json()) + str(audit())
    menu(admin, "Users", objects="sees")
    mine = {x["name"]: x["can"] for s_ in carol.get("/api/apps/objects/buckets").json()["stores"] for x in s_["buckets"]}
    assert mine == {"carol-data": "Owner", "logs": "Reads and writes"} and "policy" not in str(carol.get("/api/apps/objects/buckets").json())
    assert [x["name"] for s_ in user.get("/api/apps/objects/buckets").json()["stores"] for x in s_["buckets"]] == ["logs"], "open to everybody"
    with db.session() as s:  # a new reading keeps the policies: they are asked again
        prism.run_one(s, s.get(Element, w.ids["pc-anna"]), "test")
        s.commit()
    assert admin.get("/api/apps/objects/buckets").json()["stores"][0]["buckets"][0]["read"]
    assert admin.put("/api/apps/objects/keys", json={"store": st["id"], "acc": ""}).status_code == 200 and any("Object store key removed" in a for a in audit())
