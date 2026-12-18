"""2.1: what the dependency map by levels needs: the region of a Prism Central, and the Prism Central and vCenter of a Nutanix cluster.

Reading a Prism Central sets it on each cluster it manages; an admin may set it by hand, and the region, in Edit."""

import test_2_0b_prism_import as base
from test_2_1_inventory import inv  # noqa: F401  the stand-in Prism Central with its inventory


def comp(b, name):
    return base.el(b, name)


def put(b, x, **more):
    return b.put(f"/api/components/{x['id']}", json={**{k: x[k] for k in ("name", "kind", "fqdns", "ips")}, **more})


def test_region_prism_central_and_vcenter(admin, user, inv):  # noqa: F811
    pc = admin.post("/api/components", json={"name": "pc-fra", "kind": "Prism Central", "ips": ["10.70.40.61"]}).json()["id"]
    vc = admin.post("/api/components", json={"name": "vcenter-fra", "kind": "vCenter", "ips": ["10.70.40.70"]}).json()["id"]
    cl = admin.post("/api/components", json={"name": "angharad", "kind": "Nutanix ESXi cluster", "ips": ["10.68.230.50"]}).json()["id"]
    assert put(admin, comp(admin, "pc-fra"), region="  Frankfurt ·  DC2 ").status_code == 200
    assert comp(admin, "pc-fra")["meta"]["region"] == "Frankfurt · DC2"
    assert put(admin, comp(admin, "angharad"), pc=pc, vc=vc).status_code == 200
    m = comp(admin, "angharad")["meta"]
    assert (m["pc"], m["vc"]) == (pc, vc)
    r = put(admin, comp(admin, "angharad"), pc=vc)
    assert r.status_code == 400 and "Choose a Prism Central" in r.json()["error"]
    assert put(admin, comp(admin, "angharad"), vc="").status_code == 200 and "vc" not in comp(admin, "angharad")["meta"]
    assert put(admin, comp(admin, "angharad")).status_code == 200 and comp(admin, "angharad")["meta"]["pc"] == pc  # not sent: kept
    assert put(admin, comp(admin, "vcenter-fra"), region="x", pc=pc).status_code == 200 and not {"region", "pc"} & set(comp(admin, "vcenter-fra")["meta"])  # not for a vCenter
    assert put(user, comp(admin, "pc-fra"), region="y").status_code == 403
    assert cl


def test_reading_a_prism_central_sets_it_on_its_clusters(admin, inv):  # noqa: F811
    pc, _ = base.setup(admin)
    assert admin.post(f"/api/components/{pc}/prism/clusters/add", json={"keys": [base.ANNA, base.VORT]}).status_code == 200
    admin.post(f"/api/components/{pc}/prism/read")
    assert comp(admin, "anna")["meta"]["pc"] == pc and comp(admin, "vortirgen")["meta"]["pc"] == pc
