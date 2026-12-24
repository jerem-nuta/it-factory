"""2.7d: several images to several Prism Centrals in one go, and the category NKPImage on the node images of NKP (libimages.add_many, mark)."""

import pytest
from conftest import audit
from test_2_6g_library import files, folder, pcs, send  # noqa: F401

NODE = "nkp-rocky-9.8-release-cis-1.36.2-20260914011927.qcow2"
pytestmark = pytest.mark.usefixtures("folder")


def targets(admin):
    out = []
    for p in admin.get("/api/library/prisms").json()["prisms"]:
        there = admin.get(f"/api/library/prisms/{p['id']}").json()
        out.append({"pc": p["id"], "name": p["name"], "clusters": [there["clusters"][0]["id"]]})
    return out


def test_several_files_go_to_several_prism_centrals(admin, user, pcs):  # noqa: F811
    send(admin, b"qcow2" * 300, name=NODE, product="nkp", version="2.19.0", kind="Disk image")
    send(admin, b"iso" * 300, name="Rocky-9.7-x86_64-minimal.iso", product="rocky", version="9.7", kind="ISO")
    ids, ts = [f["id"] for f in files(admin)], targets(admin)
    assert len(ts) >= 2, "the stand-in lab has two Prism Centrals"
    pcs.calls.clear()
    go = lambda b=admin, **f: b.post("/api/library/prism", json={"form": {"files": ids, "targets": [{"pc": t["pc"], "clusters": t["clusters"]} for t in ts]} | f})  # noqa: E731
    assert go(files=[]).status_code == 400 and go(targets=[{"pc": ts[0]["pc"], "clusters": ["nope"]}]).status_code == 400 and go(user).status_code in (403, 404)
    assert [c for c in pcs.calls if c[1] != "GET"] == [], "everything is checked before the first one starts"
    r = go().json()
    assert len(r["tasks"]) == len(ids) * len(ts) and r["skipped"] == [], r
    posts = [c for c in pcs.calls if c[1] == "POST" and c[2] == "vmm/content/images"]
    assert sorted((c[0], c[3]["name"]) for c in posts) == sorted((t["name"], n) for t in ts for n in (NODE, "Rocky-9.7-x86_64-minimal.iso"))
    cats = [c for c in pcs.calls if c[1] == "POST" and c[2] == "prism/config/categories"]
    assert [(c[3]["key"], c[3]["value"]) for c in cats] == [("NKPImage", "2.19.0")] * len(ts), "made once on each Prism Central"
    for c in posts:  # the node image of NKP carries its category; the ISO carries none
        assert bool(c[3].get("categoryExtIds")) == (c[3]["name"] == NODE), c[3]
    assert any("Image sent to Prism Central" in x and "with the category NKPImage: 2.19.0" in x for x in audit())
    again = go().json()
    assert again["tasks"] == [] and len(again["skipped"]) == len(ids) * len(ts) and again["skipped"][0]["why"] == "It has an image of this name already"


def test_the_category_is_put_on_an_image_that_is_there(admin, user, pcs):  # noqa: F811
    send(admin, b"qcow2" * 300, name="golden-nodes.qcow2", product="golden", version="v1", kind="Disk image")
    t = targets(admin)[0]
    assert admin.post("/api/library/prism", json={"form": {"files": [files(admin)[0]["id"]], "targets": [{"pc": t["pc"], "clusters": t["clusters"]}]}}).status_code == 200
    mark = lambda b=admin, **f: b.post("/api/library/prism/category", json={"form": {"pc": t["pc"], "image": "golden-nodes.qcow2", "version": "2.19.0"} | f})  # noqa: E731
    assert mark(version="latest").status_code == 400 and mark(image="nope").status_code == 404 and mark(user).status_code in (403, 404)
    pcs.calls.clear()
    r = mark()
    assert r.status_code == 200 and r.json() == {"ok": True, "was": False}, r.text
    put = next(c for c in pcs.calls if c[1] == "PUT")
    assert put[2].startswith("vmm/content/images/") and len(put[3]["categoryExtIds"]) == 1 and put[3]["name"] == "golden-nodes.qcow2"
    assert mark().json() == {"ok": True, "was": True} and any("Category put on an image golden-nodes.qcow2" in x for x in audit())
    assert mark(version="2.19.1").status_code == 200  # another version takes the place of the first: one version on an image
    last = [c for c in pcs.calls if c[1] == "PUT"][-1]
    assert len(last[3]["categoryExtIds"]) == 1 and last[3]["categoryExtIds"] != put[3]["categoryExtIds"]
