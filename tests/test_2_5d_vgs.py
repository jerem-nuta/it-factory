"""2.5d: the volume groups: which VMs use each one, and the delete of those that nothing uses.

Jerem, 18 December 21:29: "We have volumes groups but which one is used by which vms ?"; 21:31: "if not used it can be deleted (volume group) ?".
On the stand-in Prism Centrals of fakepc.py, with the volume groups his picture shows: pvc-... of Kubernetes, ERA_... of NDB, and others over iSCSI."""

import fakepc
import pytest
from conftest import _as
from fakepc import GIB, P1, PVCS, u
from itfactory import db, itops, k8sinv, prism
from itfactory.core import get_setting, put_setting
from itfactory.tables import Element, SecSource


@pytest.fixture
def w(monkeypatch):
    monkeypatch.setattr(itops, "INLINE", True)
    return fakepc.Prisms().install(monkeypatch)


@pytest.fixture
def lab(w, admin):
    ext = fakepc.volume_groups(w)
    ids = fakepc.lab(admin)
    assert admin.put("/api/itops/settings", json={"acc": ids["write"], "approve": {}}).status_code == 200
    with db.session() as s:
        src = SecSource(kind="k8s", ref="", name="nkp-prod", meta={})
        s.add(src)
        s.flush()
        raw = {"pvs": [{"metadata": {"name": f"pvc-{PVCS[k]}"}, "spec": {"csi": {"driver": "csi.nutanix.com", "volumeHandle": h}, "claimRef": {"namespace": "shop", "name": c}}, "status": {"phase": "Bound"}}
                       for k, h, c in (("1", f"NutanixVolumes-{ext['pvc-' + PVCS['1']]}", "data-db-0"), ("2", "another-way-to-say-it", "logs-0"))]
               + [{"metadata": {"name": "pv-files"}, "spec": {"nfs": {"server": "files.lab.test", "path": "/x"}}, "status": {}}]}
        put_setting(s, k8sinv.key(src.id), k8sinv.inventory(raw))
        s.commit()
    return ids | {"ext": ext}


def groups(b, ids, cl="anna"):
    r = b.get(f"/api/clusters/{ids[cl]}/vgs")
    assert r.status_code == 200, r.text
    return r.json()


def look(b, *items):
    r = b.post("/api/itops/look", json={"op": "clean", "items": list(items)})
    assert r.status_code == 200, r.text
    return r.json()


def unused(b):
    return b.get("/api/itops/unused").json()


def test_who_uses_each_volume_group(lab, admin):
    got = groups(admin, lab)
    rows = {x["name"]: x for x in got["rows"]}
    who = lambda n: [(x["k"], x["n"], x.get("on", ""), x["how"]) for x in rows[n]["by"]]  # noqa: E731
    k1, k2, k3 = (f"pvc-{PVCS[n]}" for n in "123")
    # a VM that has it as a disk, and the claim of Kubernetes its volume is for
    assert who(k1) == [("vm", "crm-app-01", "anna", "disk")] and rows[k1]["claim"] == {"ns": "shop", "name": "data-db-0", "on": "nkp-prod", "st": "Bound"} and rows[k1]["state"] == "used"
    # over iSCSI: by the name in the IQN, by the address, or the client as it is
    assert who("shared-data") == [("vm", "crm-db-01", "anna", "iSCSI"), ("vm", "gitlab-01", "vortirgen", "iSCSI"), ("iscsi", "iqn.1994-05.com.redhat:77aa00bb11", "", "iSCSI")]
    assert who("ERA_pay-db-01_7969a10f") == [("vm", "pay-db-01", "anna", "disk")]
    # nothing is connected: what IT Factory knows of it
    assert {n: (x["state"], x["why"]) for n, x in rows.items() if not x["by"]} == {
        k2: ("k8s", "Nothing is connected to it now, but its volume is still in nkp-prod"),
        k3: ("ask", "A volume of Kubernetes: no cluster read in Security has it"),
        "ERA_gone_b750d547": ("ndb", "NDB made it, and deletes it itself"),
        "hidden-one": ("own", "Nutanix keeps it for itself"),
        "old-iscsi-data": ("free", "No VM and no iSCSI client uses it"), "copied-data": ("free", "No VM and no iSCSI client uses it")}
    assert (got["n"], got["free"], got["part"], rows["shared-data"]["size"], rows["shared-data"]["disks"], rows["shared-data"]["share"]) == (9, 2, False, 1000 * GIB, 2, "SHARED")
    assert rows["old-iscsi-data"]["descr"] == "Test of the old backup server"


def test_a_user_sees_those_of_their_own_vms(lab, admin):
    carol, bob = groups(_as("carol"), lab), groups(_as("bob"), lab)
    assert [x["name"] for x in carol["rows"]] == ["ERA_pay-db-01_7969a10f"] and carol["n"] == 9  # carol owns the pay VMs
    shared = next(x for x in bob["rows"] if x["name"] == "shared-data")  # bob owns the crm VMs
    assert [(x["k"], x["n"]) for x in shared["by"]] == [("vm", "crm-db-01"), ("locked", "another team"), ("iscsi", "iqn.1994-05.com.redhat:77aa00bb11")]
    assert all(x["claim"] is None for x in bob["rows"]) and not any("gitlab" in str(x) or "alice" in str(x) for x in bob["rows"])
    assert _as("bob").get("/api/clusters/nothing/vgs").status_code == 404 and admin.get(f"/api/clusters/{lab['pc-anna']}/vgs").status_code == 404


def test_the_page_of_a_vm_names_its_volume_groups(lab, admin):
    v = next(x for x in admin.get(f"/api/clusters/{lab['anna']}/vms").json()["vms"] if x["n"] == "pay-db-01")
    assert admin.get(f"/api/clusters/{lab['anna']}/vms/{v['id']}").json()["vgs"] == [{"name": "ERA_pay-db-01_7969a10f", "size": 300 * GIB, "disks": 2}]


def test_iscsi_clients_not_given_leave_those_of_before_or_nothing_to_delete(lab, admin, w):
    w.refuse = ["config/iscsi-clients"]
    assert admin.post(f"/api/components/{lab['pc-anna']}/prism/read").json()["ok"]
    rows = {x["name"]: x for x in groups(admin, lab)["rows"]}
    assert len(rows["shared-data"]["by"]) == 3 and rows["old-iscsi-data"]["state"] == "free"  # known from the reading before
    with db.session() as s:
        put_setting(s, prism.vgs_key(lab["anna"]), {})
        s.commit()
    assert admin.post(f"/api/components/{lab['pc-anna']}/prism/read").json()["ok"]
    got = groups(admin, lab)
    assert got["free"] == 0 and next(x for x in got["rows"] if x["name"] == "old-iscsi-data")["why"] == "Prism Central did not give its iSCSI clients"
    assert not [r for r in unused(admin)["rows"] if r["what"] == "vg" and r["on"] == "anna"]


def test_clean_up_lists_those_that_nothing_uses_and_says_the_others(lab, admin):
    got = unused(admin)
    assert [(r["name"], r["on"], r["why"], r["more"]) for r in got["rows"] if r["what"] == "vg"] == [
        ("copied-data", "anna", "No VM and no iSCSI client is connected to it", "10 GiB"), ("lab-data", "angharad", "No VM and no iSCSI client is connected to it", "1.0 TiB"),
        ("old-iscsi-data", "anna", "No VM and no iSCSI client is connected to it", "256 GiB")]
    assert got["n"]["vg"] == 3 and {x["name"]: x["state"] for x in got["unsure"]} == {f"pvc-{PVCS['2']}": "k8s", f"pvc-{PVCS['3']}": "ask", "ERA_gone_b750d547": "ndb"}


def test_one_that_nothing_uses_is_deleted_with_its_data(lab, admin, w):
    a, ext = w.pcs[P1], lab["ext"]["old-iscsi-data"]
    it = {"what": "vg", "pc": lab["pc-anna"], "id": ext}
    p = look(admin, it)
    assert p["errors"] == [] and p["title"] == "Delete the volume group old-iscsi-data" and p["typed"] == "old-iscsi-data"
    assert ["ok", "No VM and no iSCSI client is connected to it, and no protection policy copies it"] in p["checks"]
    assert ["warn", "Its data is deleted with it: 256 GiB. Nothing can create it again."] in p["checks"]
    assert p["info"]["kept"] == "Its data goes with it, and nothing can create it again." and p["steps"][0]["detail"] == "Volume group. 1 disk, 256 GiB, with the data."
    r = admin.post("/api/itops/changes", json={"op": "clean", "items": [it], "typed": "old-iscsi-data", "why": "The old backup server is gone."})
    assert r.status_code == 200, r.text
    x = admin.get("/api/itops/changes/" + r.json()["change"]).json()
    assert x["st"] == "done" and x["steps"][0]["state"] == "done" and ext not in a.db["vgs"]
    assert x["canCreate"] is False  # nothing is kept to create an empty one
    assert [c for c in w.calls if c[1] == "DELETE"] == [("pc-anna", "DELETE", f"volumes/config/volume-groups/{ext}", None)]
    assert admin.post(f"/api/components/{lab['pc-anna']}/prism/read").json()["ok"] and "old-iscsi-data" not in {x["name"] for x in groups(admin, lab)["rows"]}


def test_one_that_is_used_or_not_sure_stays(lab, admin, w):
    it = lambda n: {"what": "vg", "pc": lab["pc-anna"], "id": lab["ext"][n]}  # noqa: E731
    assert "The volume group shared-data stays on anna. crm-db-01, gitlab-01 and iqn.1994-05.com.redhat:77aa00bb11 use it." in look(admin, it("shared-data"))["errors"][0]
    assert "its volume is still in nkp-prod" in look(admin, it(f"pvc-{PVCS['2']}"))["errors"][0]
    assert "no cluster read in Security has it" in look(admin, it(f"pvc-{PVCS['3']}"))["errors"][0]
    assert "NDB made it" in look(admin, it("ERA_gone_b750d547"))["errors"][0] and "Nutanix keeps it for itself" in look(admin, it("hidden-one"))["errors"][0]
    # a protection policy copies this one, by its category: Prism Central says it when it is asked
    assert "The protection policy pp-web copies it." in look(admin, it("copied-data"))["errors"][0]
    p = look(admin, it("copied-data"), it("old-iscsi-data"))  # the others go on
    assert len(p["steps"]) == 1 and any("Left out, the volume group copied-data on anna: The protection policy pp-web copies it." in t for _k, t in p["checks"])


def test_one_connected_since_the_reading_stays(lab, admin, w):
    a, ext = w.pcs[P1], lab["ext"]["old-iscsi-data"]
    it = {"what": "vg", "pc": lab["pc-anna"], "id": ext}
    connect = lambda: a.put("iscsi", {"extId": u("late"), "iscsiInitiatorName": "iqn.1994-05.com.redhat:late", "clusterReference": u("anna"),  # noqa: E731
                                      "attachedTargets": [{"iscsiTargetName": f"iqn.2010-06.com.nutanix:old-iscsi-data-{ext}"}]})
    connect()
    assert "On anna, 1 iSCSI client is connected to it now." in look(admin, it)["errors"][0]
    a.db["iscsi"].pop(u("late"))
    # between the check and the delete: looked at once more, just before
    real, n = w.group, [0]

    def group(pc, x, part, key):
        if part == "external-iscsi-attachments" and x["extId"] == ext:
            n[0] += 1
            if n[0] == 2:
                connect()
        return real(pc, x, part, key)
    w.group = group
    r = admin.post("/api/itops/changes", json={"op": "clean", "items": [it], "typed": "old-iscsi-data", "why": "Old."})
    assert r.status_code == 200, r.text
    x = admin.get("/api/itops/changes/" + r.json()["change"]).json()
    assert x["steps"][0]["state"] in ("failed", "later") and "Nothing was deleted: 1 iSCSI client is connected to it now." in x["steps"][0]["note"] and ext in a.db["vgs"]


def test_a_prism_central_that_does_not_say_who_uses_it_deletes_nothing(lab, admin, w):
    w.refuse = ["/vm-attachments"]
    p = look(admin, {"what": "vg", "pc": lab["pc-anna"], "id": lab["ext"]["old-iscsi-data"]})
    assert "may not do it" in p["errors"][0] or "refused" in p["errors"][0], p["errors"]


def test_the_approval_of_the_environment_counts(lab, admin, w):
    adam = _as("adam")
    assert admin.put("/api/itops/settings", json={"acc": lab["write"], "approve": {"Production": True}}).status_code == 200
    rows = {r["name"]: r for r in unused(admin)["rows"] if r["what"] == "vg"}
    assert rows["old-iscsi-data"]["gate"] is True and rows["lab-data"]["gate"] is False  # anna is in Production, angharad in Lab
    r = admin.post("/api/itops/changes", json={"op": "clean", "items": [{"what": "vg", "pc": lab["pc-anna"], "id": lab["ext"]["old-iscsi-data"]}], "why": "The old backup server is gone."})
    assert r.status_code == 200 and "change" in r.json(), r.text
    x = admin.get("/api/itops/changes/" + r.json()["change"]).json()
    assert x["waits"] and lab["ext"]["old-iscsi-data"] in w.pcs[P1].db["vgs"]
    assert adam.post(f"/api/itops/changes/{x['id']}/approve", json={"typed": "old-iscsi-data"}).status_code == 200
    assert lab["ext"]["old-iscsi-data"] not in w.pcs[P1].db["vgs"]


def test_one_that_a_protection_domain_copies_stays(lab, admin):
    with db.session() as s:
        e = s.get(Element, lab["anna"])
        e.meta = {**e.meta, "prot": {**(e.meta.get("prot") or {}), "pds": [{"name": "pd-old", "on": True, "vms": [], "to": [], "every": "", "vgs": [lab["ext"]["old-iscsi-data"]]}]}}
        s.commit()
    assert next(x for x in groups(admin, lab)["rows"] if x["name"] == "old-iscsi-data")["why"] == "The protection domain pd-old copies it"
    assert "old-iscsi-data" not in {r["name"] for r in unused(admin)["rows"]}


def test_volumes_of_a_kubernetes_cluster_read_before_2_5d_are_not_guessed(lab, admin):
    with db.session() as s:
        src = s.query(SecSource).filter(SecSource.kind == "k8s").one()
        inv = get_setting(s, k8sinv.key(src.id), {})
        inv.pop("vols")
        put_setting(s, k8sinv.key(src.id), inv)
        s.commit()
    assert {x["state"] for x in groups(admin, lab)["rows"] if x["name"].startswith("pvc-") and not x["by"]} == {"ask"}
