"""1.3: the sign-in page (picture, logo, welcome text, notice to accept), and VPCs over the physical network."""
import struct
import zlib

import pytest
from conftest import DIR, PEOPLE, Browser, sql

from itfactory import pictures


# ---------- small real pictures, made here

def png(w=4, h=3, text=b"GPS 43.0 -1.2"):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + b"\x10\x20\x30" * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"tEXt", b"Comment\x00" + text)
            + chunk(b"eXIf", b"MM\x00*" + text) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def jpeg(w=640, h=480):
    seg = lambda m, d: b"\xff" + bytes([m]) + struct.pack(">H", len(d) + 2) + d  # noqa: E731
    return (b"\xff\xd8" + seg(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00") + seg(0xE1, b"Exif\x00\x00GPS here")
            + seg(0xFE, b"made at home") + seg(0xC0, b"\x08" + struct.pack(">HH", h, w) + b"\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01")
            + seg(0xDA, b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00") + b"\x12\x34\x56" + b"\xff\xd9")


def webp(w=300, h=200):
    vp8x = bytes([0x0C, 0, 0, 0]) + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")
    vp8l = bytes([0x2F]) + ((w - 1) | ((h - 1) << 14)).to_bytes(4, "little") + b"\x00"
    body = b"VP8X" + struct.pack("<I", len(vp8x)) + vp8x + b"VP8L" + struct.pack("<I", len(vp8l)) + vp8l + b"EXIF" + struct.pack("<I", 4) + b"GPS!"
    return b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WEBP" + body


def test_pictures_are_read_from_their_bytes_and_cleaned():
    t, data, w, h = pictures.clean(png())
    assert (t, w, h) == ("image/png", 4, 3) and b"GPS" not in data and b"IDAT" in data and data.endswith(b"IEND\xaeB`\x82")
    t, data, w, h = pictures.clean(jpeg())
    assert (t, w, h) == ("image/jpeg", 640, 480) and b"GPS" not in data and b"made at home" not in data and b"JFIF" in data and data.endswith(b"\xff\xd9")
    t, data, w, h = pictures.clean(webp())
    assert (t, w, h) == ("image/webp", 300, 200) and b"GPS" not in data and data[20] & 0x0C == 0 and struct.unpack("<I", data[4:8])[0] == len(data) - 8
    for bad in (b"<svg onload='x'/>", b"GIF89a....", png()[:40], b"\xff\xd8\xff\xe0\x00\x10JFIF", b""):
        with pytest.raises(pictures.BadPicture):
            pictures.clean(bad)
    with pytest.raises(pictures.BadPicture, match="8000"):
        pictures.clean(png(9000, 2))


def save(b, files=None, **form):
    data = {"side": "chars", "welcome": "", "notice": "", "accept": "false", **{k: str(v).lower() if isinstance(v, bool) else v for k, v in form.items()}}
    return b.post("/api/look", data=data, files=files or {})


def test_sign_in_page_settings(admin, user, anyone):
    pub = anyone.get("/api/public").json()["look"]
    assert pub == {"side": "chars", "welcome": "", "notice": "", "accept": False, "pic": "", "logo": ""}
    assert save(user, side="chars").status_code == 403
    r = save(admin, side="mine")
    assert r.status_code == 400 and "Choose a picture" in r.json()["error"]
    r = save(admin, {"pic": ("evil.svg", b"<svg onload='alert(1)'/>", "image/svg+xml")}, side="mine")
    assert r.status_code == 400 and "PNG, JPEG or WebP" in r.json()["error"]
    r = save(admin, {"pic": ("big.png", b"\x89PNG\r\n\x1a\n" + b"0" * (2 * 1024 * 1024), "image/png")}, side="mine")
    assert r.status_code == 400 and "larger than 2 MB" in r.json()["error"]
    r = save(admin, {"logo": ("logo.jpg", jpeg() + b"0" * 310_000, "image/jpeg")})
    assert r.status_code == 400 and "larger than 300 KB" in r.json()["error"]
    r = save(admin, {"pic": ("lab photo.jpg", jpeg(), "image/jpeg"), "logo": ("logo.png", png(), "image/png")}, side="mine",
             welcome=" Lab vault.\nSign in with your lab account. ", notice="Authorized use only.", accept=True)
    assert r.status_code == 200, r.text
    mine = r.json()["state"]["look"]
    assert mine["picName"] == "lab photo.jpg, 640 × 480 pixels, 1 KB" and mine["logoName"].startswith("logo.png, 4 × 3 pixels")
    pub = anyone.get("/api/public").json()["look"]
    assert pub["side"] == "mine" and pub["welcome"] == "Lab vault.\nSign in with your lab account." and pub["accept"] is True and len(pub["pic"]) == 16
    got = anyone.get(f"/look/pic?v={pub['pic']}")
    assert got.status_code == 200 and got.headers["content-type"] == "image/jpeg" and b"GPS" not in got.content
    assert "immutable" in got.headers["cache-control"] and got.headers["x-content-type-options"] == "nosniff" and "sandbox" in got.headers["content-security-policy"]
    assert anyone.get("/look/pic").headers["cache-control"] == "no-cache" and anyone.get("/look/other").status_code == 404
    assert sql("SELECT detail FROM audit WHERE action = 'Sign-in page changed'")
    # the notice can only be required when there is one; the picture can go, and the page goes back to the characters
    r = save(admin, side="mine", notice="", accept=True, drop_logo=True)
    pub = r.json()["state"]["look"]
    assert pub["accept"] is False and pub["logo"] == "" and pub["pic"]
    r = save(admin, side="chars", drop_pic=True)
    assert r.status_code == 200 and anyone.get("/api/public").json()["look"]["pic"] == "" and anyone.get("/look/pic").status_code == 404


def test_notice_must_be_accepted(admin, anyone):
    assert save(admin, notice="Authorized use only.", accept=True).status_code == 200
    r = anyone.post("/api/login", json={"dir": DIR, "user": "bob", "password": PEOPLE["bob"][0]})
    assert r.status_code == 400 and "I have read and accept this notice" in r.json()["error"]
    r = anyone.post("/api/login", json={"dir": DIR, "user": "bob", "password": PEOPLE["bob"][0], "accepted": True})
    assert r.status_code == 200
    rows = admin.get("/api/audit", params={"q": "bob"}).json()["rows"]
    assert next(x for x in rows if x["action"] == "Signed in")["detail"] == "User, notice accepted"
    # sign-in through a provider must say so too
    sso = Browser().get(f"/sso/{DIR}/start", follow_redirects=False)
    assert sso.status_code in (302, 303) and "itfactory_message" in sso.headers.get("set-cookie", "")
    assert "accept" in sso.headers.get("set-cookie", "").lower()


# ---------- VPCs

EXT = [{"name": "ext-routed", "cidr": "172.16.100.0/24", "vlan": "100", "nat": False}, {"name": "ext-nat", "cidr": "192.168.50.0/24", "vlan": "50", "nat": True}]


@pytest.fixture
def ext(admin):
    for x in EXT:
        assert admin.post("/api/vpc-externals", json=x).status_code == 200
    return {x["name"]: x["id"] for x in admin.state()["vpc"]["externals"]}


def vpc(name, ext, mode="nat", plat="nutanix", subnets=(("app", "10.0.2.0/24", "10.0.2.1"),), fips=(), gws=(), peers=(), asn="65010", t0=""):
    return {"name": name, "plat": plat, "mode": mode, "ext": ext, "t0": t0, "subnets": [{"name": n, "cidr": c, "gw": g} for n, c, g in subnets],
            "fips": [{"ext": e, "int": i, "vm": v} for e, i, v in fips], "bgp": {"asn": asn, "gws": [{"name": n, "ip": i} for n, i in gws], "peers": [{"name": n, "ip": i, "asn": a} for n, i, a in peers]}}


def test_vpcs_are_address_spaces(admin, user, ext):
    assert user.post("/api/vpcs", json=vpc("x", ext["ext-nat"])).status_code == 403
    assert "vpc" not in user.state()
    r = admin.post("/api/vpcs", json=vpc("prod-vpc", ext["ext-nat"], fips=[("192.168.50.10", "10.0.2.10", "web01")]))
    assert r.status_code == 200, r.text
    # the same range in another VPC behind NAT: allowed
    assert admin.post("/api/vpcs", json=vpc("dev-vpc", ext["ext-nat"])).status_code == 200
    cases = [
        (vpc("Prod-VPC", ext["ext-nat"]), "already called"),
        (vpc("a", ext["ext-routed"]), "is routed"),
        (vpc("a", ext["ext-nat"], subnets=(("x", "10.0.2.5/24", ""),)), "start of the range, 10.0.2.0/24"),
        (vpc("a", ext["ext-nat"], subnets=(("x", "10.0.0.0/8", ""),)), "/16 to /30"),
        (vpc("a", ext["ext-nat"], subnets=(("x", "10.0.2.0/24", "10.0.3.1"),)), "not in 10.0.2.0/24"),
        (vpc("a", ext["ext-nat"], subnets=(("x", "10.0.2.0/24", ""), ("y", "10.0.2.128/25", ""))), "overlaps x"),
        (vpc("a", ext["ext-nat"], fips=[("192.168.51.1", "10.0.2.5", "")]), "not in ext-nat"),
        (vpc("a", ext["ext-nat"], fips=[("192.168.50.10", "10.0.2.5", "")]), "already a floating IP of prod-vpc"),
        (vpc("a", ext["ext-nat"], fips=[("192.168.50.11", "10.9.9.9", "")]), "none of the subnets"),
        (vpc("a b", ext["ext-nat"]), "not valid"),
    ]
    for body, word in cases:
        r = admin.post("/api/vpcs", json=body)
        assert r.status_code == 400 and word in r.json()["error"], (body["name"], r.text)
    # routed VPCs: never the same range twice, never on top of the physical network
    routed = dict(mode="nonat", ext=ext["ext-routed"], gws=[("gw1", "172.16.100.11"), ("gw2", "172.16.100.12")], peers=[("swa", "172.16.100.2", "65001")])
    r = admin.post("/api/vpcs", json=vpc("nkp-vpc", subnets=(("nkp", "10.30.0.0/24", "10.30.0.1"),), **routed))
    assert r.status_code == 200, r.text
    r = admin.post("/api/vpcs", json=vpc("t1-edge", plat="nsx", t0="t0-edge", subnets=(("web", "10.30.0.0/25", ""),), **routed))
    assert r.status_code == 400 and "also routed in nkp-vpc" in r.json()["error"]
    assert admin.post("/api/subnets", json={"name": "Servers", "cidr": "10.40.0.0/24", "gw": "", "vlan": "", "envs": [], "ranges": []}).status_code == 200
    r = admin.post("/api/vpcs", json=vpc("t1-edge", plat="nsx", t0="t0-edge", subnets=(("web", "10.40.0.0/25", ""),), **routed))
    assert r.status_code == 400 and "physical network" in r.json()["error"]
    r = admin.post("/api/vpcs", json=vpc("t1-edge", plat="nsx", t0="t0-edge", subnets=(("web", "10.31.0.0/24", ""),), **{**routed, "gws": [("up", "10.1.1.1")]}))
    assert r.status_code == 400 and "not in ext-routed" in r.json()["error"]
    r = admin.post("/api/vpcs", json=vpc("t1-edge", plat="nsx", t0="t0-edge", subnets=(("web", "10.31.0.0/24", ""),), **routed))
    assert r.status_code == 200
    v = {x["name"]: x for x in admin.state()["vpc"]["list"]}
    assert v["t1-edge"]["plat"] == "nsx" and v["t1-edge"]["t0"] == "t0-edge" and v["nkp-vpc"]["bgp"]["peers"] == [{"name": "swa", "ip": "172.16.100.2", "asn": "65001"}]
    assert v["prod-vpc"]["fips"] == [{"ext": "192.168.50.10", "int": "10.0.2.10", "vm": "web01"}] and v["dev-vpc"]["bgp"]["gws"] == []
    # an external network in use cannot go, nor change so that a VPC no longer fits
    r = admin.delete(f"/api/vpc-externals/{ext['ext-nat']}")
    assert r.status_code == 400 and "dev-vpc, prod-vpc" in r.json()["error"]
    r = admin.put(f"/api/vpc-externals/{ext['ext-nat']}", json={**EXT[1], "cidr": "192.168.60.0/24"})
    assert r.status_code == 400 and "192.168.50.10" in r.json()["error"]
    r = admin.put(f"/api/vpcs/{v['prod-vpc']['id']}", json=vpc("prod-vpc", ext["ext-nat"], subnets=(("app", "10.0.2.0/24", "10.0.2.1"), ("db", "10.0.3.0/24", ""))))
    assert r.status_code == 200 and len(next(x for x in r.json()["state"]["vpc"]["list"] if x["name"] == "prod-vpc")["subnets"]) == 2
    assert admin.delete(f"/api/vpcs/{v['dev-vpc']['id']}").status_code == 200
    assert {a for (a,) in sql("SELECT action FROM audit")} >= {"VPC added", "Tier-1 gateway added", "VPC changed", "VPC deleted", "External network added"}


def test_underlay_and_import(admin, ext):
    assert admin.post("/api/components", json={"name": "swa", "kind": "Switch", "fqdns": [], "ips": [], "needs": [], "used": []}).status_code == 200
    sw = next(x["id"] for x in admin.state()["elements"] if x["name"] == "swa")
    under = {"tep": "10.50.0.0/24", "mtu": "9000", "hosts": "8", "asn": "65001", "torA": sw, "torB": "", "excl": "10.100.10.0/24, 10.100.11.0/24"}
    r = admin.put("/api/underlay", json=under)
    assert r.status_code == 200 and r.json()["state"]["vpc"]["under"] == under
    for bad, word in (({"tep": "10.50.0.1/24"}, "start of the range"), ({"mtu": "20000"}, "576 to 9216"), ({"torB": sw}, "two different"),
                      ({"torA": "0" * 16}, "no longer on the map"), ({"excl": "nope"}, "not a range"), ({"asn": "0"}, "AS number")):
        r = admin.put("/api/underlay", json={**under, **bad})
        assert r.status_code == 400 and word in r.json()["error"], (bad, r.text)
    # a routed VPC on the TEP pool is refused
    r = admin.post("/api/vpcs", json=vpc("bad", mode="nonat", ext=ext["ext-routed"], subnets=(("x", "10.50.0.0/25", ""),)))
    assert r.status_code == 400 and "TEP pool" in r.json()["error"]
    # import: new names are added, names already here are kept as they are
    assert admin.post("/api/vpcs", json=vpc("qa-vpc", ext["ext-nat"])).status_code == 200
    body = {"vpcs": [vpc("qa-vpc", ext["ext-nat"], subnets=(("other", "10.9.0.0/24", ""),)), vpc("qa2-vpc", ext["ext-nat"], subnets=(("a", "10.0.2.0/24", ""), ("b", "10.0.3.0/24", "")))]}
    r = admin.post("/api/vpcs/import", json=body)
    assert r.status_code == 200 and r.json()["added"] == ["qa2-vpc"]
    names = {x["name"]: x for x in r.json()["state"]["vpc"]["list"]}
    assert names["qa-vpc"]["subnets"][0]["name"] == "app" and len(names["qa2-vpc"]["subnets"]) == 2
    r = admin.post("/api/vpcs/import", json={"vpcs": [vpc("qa3", ext["ext-nat"], subnets=(("a", "10.0.2.5/24", ""),))]})
    assert r.status_code == 400 and r.json()["error"].startswith("qa3: ")


# ---------- what 1.2 stored stays as it was

def test_a_1_2_database_is_upgraded_without_losing_anything(admin, user, ext):
    """1.3 only adds tables. Taking the database back to 1.2 (revision 0008) and up again changes nothing that 1.2 had."""
    from alembic import command
    from sqlalchemy import inspect, text
    from test_encryption import content
    from test_ways import WAYS
    from test_components import add
    from itfactory import db
    i, pid = content(admin, user)
    add(admin, "Prism Central", kind="Management", access=WAYS)
    assert admin.put("/api/signin-rules", json={"mfa": "choose", "idle": 30, "pause": 60}).status_code == 200
    assert user.post("/api/code/start").status_code == 200
    assert admin.post("/api/vpcs", json=vpc("prod-vpc", ext["ext-nat"])).status_code == 200
    assert save(admin, {"pic": ("p.png", png(), "image/png")}, side="mine", notice="Authorized use only.").status_code == 200
    keep = lambda st: {k: v for k, v in st.items() if k not in ("vpc", "vpcFlows", "look", "lic", "book")}  # noqa: E731
    before, before_user = keep(admin.state()), user.state()
    engine = db.db.engine
    with engine.begin() as c:
        command.downgrade(db._alembic(c), "0008")
    assert db.revision(engine) == "0008" and not {"look_file", "vpc", "vpc_external"} & set(inspect(engine).get_table_names())
    db.migrate(engine)
    assert db.revision(engine) == db.newest_revision() == "0022"
    after = admin.state()
    assert keep(after) == before and user.state()["accounts"] == before_user["accounts"]
    assert after["vpc"]["list"] == [] and after["look"]["pic"] == "" and after["rules"] == {"mfa": "choose", "idle": 30, "pause": 60}
    assert next(x for x in after["elements"] if x["name"] == "Prism Central")["access"][0]["label"] == "Prism"
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM person_code")).scalar() == 1
