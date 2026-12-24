"""2.7d: what the form of a new NKP cluster finds and proposes by itself (nkpform.py)."""

import socket
import threading

import pytest
from conftest import audit
from test_2_7b_first import first, server  # noqa: F401
from test_2_7b_images import form, keep, reg  # noqa: F401
from test_2_7b_nkp import bad, lab, look, new, ready  # noqa: F401

from itfactory import db, nkpform
from itfactory.tables import Element

ROCKY = "nkp-rocky-9.8-release-cis-1.36.2-20260914011927.qcow2"


def test_what_a_name_says():
    assert nkpform.image_of("nkp-rocky-9.7-release-cis-1.34.3-20260504011927.qcow2") == {"system": "Rocky Linux 9.7", "k8s": "1.34.3", "made": "20260504011927"}
    assert nkpform.image_of("nkp-ubuntu-22.04-1.33.5-20260104141512") == {"system": "Ubuntu 22.04", "k8s": "1.33.5", "made": "20260104141512"}
    assert nkpform.image_of("nkp-rocky-9.8-release-cis-1.36.2.qcow2") == {"system": "Rocky Linux 9.8", "k8s": "1.36.2", "made": ""}
    assert nkpform.image_of("Rocky-9-GenericCloud.latest.x86_64.qcow2") is None and nkpform.image_of("my-nkp-node") is None


class Pc:
    """A Prism Central that answers the three lists the form reads."""

    def __init__(self):
        self.cats = [{"extId": "c-219", "key": "NKPImage", "value": "2.19.0"}, {"extId": "c-2191", "key": "NKPImage", "value": "2.19.1"}]
        self.images = [
            {"extId": "i1", "name": "golden-nodes", "type": "DISK_IMAGE", "categoryExtIds": ["c-219"], "clusterLocationExtIds": ["ext-cluster-b"]},  # renamed: its category still says it
            {"extId": "i2", "name": ROCKY, "type": "DISK_IMAGE", "categoryExtIds": ["c-2191"]},  # the same Kubernetes, another NKP
            {"extId": "i3", "name": "nkp-rocky-9.8-release-cis-1.36.2-20260801000000.qcow2", "type": "DISK_IMAGE"},
            {"extId": "i4", "name": "nkp-rocky-9.6-release-1.35.1-20260301000000.qcow2", "type": "DISK_IMAGE"},
            {"extId": "i5", "name": "Rocky-9-GenericCloud.qcow2", "type": "DISK_IMAGE"},
            {"extId": "i6", "name": "nkp-tools.iso", "type": "ISO_IMAGE"},
        ]
        self.asked = []

    def get(self, method, path, *a):
        self.asked.append(path)
        assert method == "GET"
        if "categories" in path:
            return 200, {"data": self.cats}, {}
        if "clusters" in path:
            return 200, {"data": [{"extId": "ext-cluster-a", "name": "cluster-a"}, {"extId": "ext-cluster-b", "name": "cluster-b"}]}, {}
        return 200, {"data": self.images}, {}


@pytest.fixture
def pc(monkeypatch):
    import contextlib

    p = Pc()
    monkeypatch.setattr(nkpform, "reader", contextlib.contextmanager(lambda s, e: (yield p.get)))
    return p


def test_images_are_found_by_category_then_by_name(admin, ready, pc):  # noqa: F811
    with db.session() as s:
        e = s.get(Element, ready.pc)
        got = nkpform.found(s, e, "2.19.0", "1.36.2", "cluster-b")
        assert [r["name"] for r in got["rows"]] == ["golden-nodes", "nkp-rocky-9.8-release-cis-1.36.2-20260801000000.qcow2", ROCKY, "nkp-rocky-9.6-release-1.35.1-20260301000000.qcow2"]
        by = {r["name"]: r for r in got["rows"]}
        assert got["pick"] == "golden-nodes" and by["golden-nodes"] | {"made": ""} == {"name": "golden-nodes", "nkp": "2.19.0", "k8s": "", "system": "", "made": "", "by": "category", "here": True, "fits": True}
        assert not by[ROCKY]["fits"] and by[ROCKY]["nkp"] == "2.19.1"  # the name alone would have said yes: the category knows better
        assert by["nkp-rocky-9.8-release-cis-1.36.2-20260801000000.qcow2"]["fits"] and not by["nkp-rocky-9.6-release-1.35.1-20260301000000.qcow2"]["fits"]
        assert "Rocky-9-GenericCloud.qcow2" not in by and "nkp-tools.iso" not in by  # a plain image has no Kubernetes in it
        assert not nkpform.found(s, e, "2.19.0", "1.36.2", "cluster-a")["rows"][0]["name"] == "golden-nodes"  # it is on cluster-b only
        assert all("$filter=key eq 'NKPImage'" in a or "images" in a or "clusters" in a for a in pc.asked)


def test_no_reading_account_says_why(admin, ready):  # noqa: F811
    with db.session() as s:
        got = nkpform.found(s, s.get(Element, ready.pc), "2.19.0")
    assert got["rows"] == [] and "has no account for its readings" in got["why"]


def test_addresses_are_proposed_beside_the_pool(admin, ready):  # noqa: F811
    with db.session() as s:
        taken = {"198.51.100.2": "the VM old"}
        got = nkpform.proposed(s, taken, ["k8s-nodes", "vm-lan"], "cluster-a")
        assert (got["subnet"], got["why"], got["of"], got["none"]) == ("k8s-nodes", "It has a pool of addresses", 111, "")
        assert (got["api"], got["lbFrom"], got["lbTo"]) == ("198.51.100.121", "198.51.100.122", "198.51.100.131")  # .1 to .9 hold a taken one; the pool is .10 to .120
        assert nkpform.proposed(s, taken, ["vm-lan"], "cluster-a")["none"].startswith("No subnet of this cluster has a pool")
        x = nkpform.subnet_named(s, "k8s-nodes")
        gw, x.gw = x.gw, ""  # Network does not know the gateway: the first and the last address are never proposed
        assert nkpform.proposed(s, {}, ["k8s-nodes"], "cluster-a", "", 3)["api"] == "198.51.100.2"
        x.gw = gw
        # the admins keep a range for NKP
        c = type("C", (), {"s": s, "audit": lambda *a: None})()
        nkpform.save_usual(c, {"clusters": {"cluster-a": {"subnet": "k8s-nodes", "from": "198.51.100.200", "to": "198.51.100.212"}}, "lb": 5})
        s.flush()
        got = nkpform.proposed(s, taken | {"198.51.100.201": "nkp-one"}, ["k8s-nodes"], "cluster-a")
        assert (got["why"], got["kept"], got["api"], got["lbFrom"], got["lbTo"]) == ("Proposed for cluster-a by your admins", True, "198.51.100.202", "198.51.100.203", "198.51.100.207")
        full = nkpform.proposed(s, {f"198.51.100.{i}": "x" for i in range(200, 213, 3)}, ["k8s-nodes"], "cluster-a")
        assert full["api"] == "" and full["none"].startswith("The addresses kept for NKP in Kubernetes nodes have no 6 free in a row any more.")
        with pytest.raises(Exception, match="is in a range that Prism Central or a DHCP gives"):
            nkpform.save_usual(c, {"clusters": {"cluster-a": {"subnet": "k8s-nodes", "from": "198.51.100.100", "to": "198.51.100.130"}}})
        s.rollback()


def test_something_answers_there(monkeypatch):
    monkeypatch.undo()  # the real one
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(5)
    threading.Thread(target=lambda: [srv.accept() for _ in range(3)], daemon=True).start()
    monkeypatch.setattr(nkpform, "PORTS", (srv.getsockname()[1],))
    monkeypatch.setattr(nkpform.scanner, "ping", lambda ip, t: False)
    assert nkpform.quiet(["127.0.0.1", "127.0.0.2"]) in ({"127.0.0.1": f"the port {srv.getsockname()[1]}"}, {"127.0.0.1": f"the port {srv.getsockname()[1]}", "127.0.0.2": f"the port {srv.getsockname()[1]}"})
    srv.close()


def test_the_check_refuses_an_address_that_answers(admin, ready, monkeypatch):  # noqa: F811
    assert "Nothing answers there" in {x["t"] for x in look(admin, "cluster", **new(ready)).json()["lines"]}
    f = new(ready)
    monkeypatch.setattr(nkpform, "_answers", lambda ip: "a ping" if ip == f["lbFrom"] else "")
    assert bad(look(admin, "cluster", **f).json()) == {"Nothing answers there": f"{f['lbFrom']} answers (a ping): something uses it that Network does not know"}


def test_what_the_form_finds(admin, user, ready, pc):  # noqa: F811
    ch = admin.get("/api/kubernetes/choices", params={"kind": "cluster"}).json()
    b, p = ch["bosses"][0], ch["pcs"][0]
    got = admin.get("/api/kubernetes/found", params={"pc": p["id"], "pe": "cluster-b", "boss": b["id"]}).json()
    assert got["versions"] == [{"v": "2.19.0", "ok": True, "why": "Its program is in the library"}] and got["pick"] == "golden-nodes" and got["images"][0]["by"] == "category"
    assert got["net"]["subnet"] in p["clusters"][1]["subnets"] + p["clusters"][0]["subnets"] + [""] and got["to"]["lb"] == 10 and got["library"] == []
    assert user.get("/api/kubernetes/found", params={"pc": p["id"], "pe": "cluster-b"}).status_code == 403
    assert admin.put("/api/admin/kubernetes/usual", json={"clusters": {"cluster-b": {"subnet": "k8s-nodes", "ctr": "k8s-stg", "project": "k8s-stg"}}, "lb": 8, "type": False}).status_code == 200
    u = admin.get("/api/admin/kubernetes/usual").json()
    assert (u["lb"], u["type"], u["subnet"], u["clusters"]["cluster-b"]["ctr"]) == (8, False, True, "k8s-stg") and u["pcs"][0]["name"] == "pc-a"
    assert any("Usual choices for new clusters changed" in x for x in audit()) and user.get("/api/admin/kubernetes/usual").status_code == 403
    assert admin.put("/api/admin/kubernetes/usual", json={"lb": 0}).status_code == 400
