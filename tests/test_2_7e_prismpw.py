"""2.7e: the passwords of Prism, reading only: what each Prism Central says of its system users, beside the vault. Nothing is changed."""

import fakepc
import pytest
from fakepc import P1, u


@pytest.fixture
def w(admin, monkeypatch):
    w = fakepc.Prisms().install(monkeypatch)
    pc = w.pcs[P1]
    cl = next(iter(pc.db["clusters"].values()))
    w.cluster = cl["name"]
    row = lambda name, kind, status, changed, ends, **more: pc.put("sups", {"extId": u(f"sup {name} {kind} {more.get('hostIp', '')}"), "username": name, "systemType": kind, "status": status,  # noqa: E731
                                                                          "lastUpdateTime": changed, "expiryTime": ends, "hasHspInUse": False} | more)
    row("admin", "PC", "SECURE", "2026-12-12T02:00:00Z", "2027-02-10T02:00:00Z")
    row("admin", "AOS", "DEFAULT", "2026-10-27T02:00:00Z", "2026-12-26T02:00:00Z", clusterExtId=cl["extId"])
    row("nutanix", "AOS", "SECURE", "2026-11-01T02:00:00Z", None, clusterExtId=cl["extId"], hostIp={"ipv4": {"value": "192.0.2.31"}})
    row("root", "AHV", "MULTIPLE_ISSUES", None, None, clusterExtId=cl["extId"], hostIp={"ipv4": {"value": "192.0.2.21"}})
    w.ids = fakepc.lab(admin)
    return w


def test_what_prism_central_says_is_kept_beside_the_vault_and_nothing_is_written(admin, user, w):
    assert not [c for c in w.calls if c[1] != "GET" and not c[2].endswith("/list")], "nothing but reads"
    assert user.get("/api/admin/prism-passwords").status_code == 403
    got = admin.get("/api/admin/prism-passwords").json()
    one = next(p for p in got["pcs"] if p["rows"])
    assert one["pc"] == "pc-anna" and one["read"] and one["v"] in ("v4.4", "v4.0") and [(r["user"], r["type"]) for r in one["rows"]] == [("admin", "PC"), ("admin", "AOS"), ("nutanix", "AOS"), ("root", "AHV")]
    pc, pe, nut, root = one["rows"]
    assert (pc["where"], pc["says"], pc["bad"], pc["vault"], pc["admin"]) == ("pc-anna", "Secure", False, "", True)
    assert (pe["where"], pe["says"], pe["bad"], pe["what"]) == (w.cluster, "Password of Nutanix", True, "Cluster (Prism Element)") and isinstance(pe["left"], int)
    assert nut["host"] == "192.0.2.31" and nut["left"] is None and root["says"] == "Several issues" and root["admin"] is False
    assert got["n"]["all"] == 4 and got["n"]["default"] == 1 and got["n"]["novault"] == 2, got["n"]
    other = next(p for p in got["pcs"] if p["pc"] != "pc-anna")
    assert other["rows"] == [] and other["read"], "a Prism Central that lists none"
    assert "password" not in str(one["rows"]).lower().replace("password of nutanix", ""), "no password is in what is kept"
    # the vault account kept for it (2.6h: the user name, and what it opens)
    assert admin.post("/api/accounts", json={"name": "admin", "use": "Prism Central pc-anna", "passwords": {"": "Admin-Passw0rd-1"}}).status_code == 200
    assert admin.post("/api/accounts", json={"name": "admin", "use": f"Prism Element {w.cluster}", "passwords": {"": "Admin-Passw0rd-2"}}).status_code == 200
    got = admin.get("/api/admin/prism-passwords").json()
    rows = next(p for p in got["pcs"] if p["rows"])["rows"]
    assert rows[0]["vault"] and rows[1]["vault"] and rows[0]["vault"] != rows[1]["vault"] and got["n"]["novault"] == 0 and rows[2]["admin"] is False, "nutanix on the CVMs is not counted: the vault keeps the admins"


def test_a_prism_central_without_the_list_is_said_and_breaks_nothing(admin, monkeypatch):
    w = fakepc.Prisms().install(monkeypatch)
    w.refuse.append("system-user-passwords")  # 403, as a Prism Central whose API has no such list, or whose account may not read it
    fakepc.lab(admin)
    got = admin.get("/api/admin/prism-passwords").json()
    assert [p["read"] for p in got["pcs"]] == [False, False] and got["n"]["all"] == 0
    assert admin.get("/api/state").status_code == 200
