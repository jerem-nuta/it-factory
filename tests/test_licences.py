"""1.4: licences. Admins only; serial numbers, files, contacts and notes encrypted; attached by the rule of their product."""
import json

from conftest import sql, whole_database
from test_components import add
from test_look_vpcs import ext  # noqa: F401  (fixture)

SERIAL = "QX7KD-2W9MB-HT4RC-PL3VN-XK3P8"
CONTACT = {"name": "Anne Reseller", "company": "Reseller SA", "email": "anne@reseller.example", "phone": "+33 5 56 00 00 01"}


def lic(b, body, file=None, licence_id=None):
    data = {"data": json.dumps({"contact": CONTACT, **body})}
    files = {"file": file} if file else None
    if licence_id:
        return b.put(f"/api/licences/{licence_id}", data=data, files=files)
    return b.post("/api/licences", data=data, files=files)


def products(b):
    return {p["name"]: p for p in b.state()["lic"]["products"]}


def test_only_admins(admin, user, anyone):
    st = admin.state()["lic"]
    assert [p["name"] for p in st["products"]] == ["Nutanix Cloud Infrastructure", "VMware vCenter Server", "VMware vSphere ESXi", "Windows Server 2022 Datacenter",
                                                   "Windows Server 2022 Standard", "Windows Server 2025 Datacenter", "Windows Server 2025 Standard"]
    assert products(admin)["Windows Server 2022 Standard"] | {"id": ""} == {"id": "", "name": "Windows Server 2022 Standard", "vendor": "Microsoft", "rule": "cat",
                                                                             "cat": "w2k22ServerStd", "type": "", "keep": "serial", "unit": "servers"}
    assert "lic" not in user.state()
    assert lic(user, {"prod": "w22std", "serial": SERIAL, "end": "2027-06-30"}).status_code == 403
    assert user.post("/api/licence-products", json={"name": "X", "rule": "none", "keep": "serial"}).status_code == 403
    r = lic(admin, {"prod": "w22std", "serial": SERIAL, "end": "2027-06-30"})
    assert r.status_code == 200, r.text
    i = r.json()["id"]
    assert user.post(f"/api/licences/{i}/serial", json={}).status_code == 403
    assert user.get(f"/api/licences/{i}/file").status_code == 403
    assert anyone.post(f"/api/licences/{i}/serial", json={}).status_code == 401
    assert user.delete(f"/api/licences/{i}").status_code == 403


def test_windows_by_category_and_secrets_encrypted(admin):
    admin.post("/api/servers", json={"f": "win-app01.lab.test", "ip": "10.0.0.11", "env": "Production", "cats": ["w2k22ServerStd"]})
    r = lic(admin, {"prod": "w22std", "serial": SERIAL, "qty": "003", "end": "2027-06-30", "note": "Contract 4471"})
    assert r.status_code == 200, r.text
    i = r.json()["id"]
    x = r.json()["state"]["lic"]["list"][0]
    assert x | {"id": ""} == {"id": "", "prod": "w22std", "tail": "XK3P8", "hasSerial": True, "file": None, "qty": "3", "end": "2027-06-30", "vc": "", "pc": "", "comps": [],
                              "contact": CONTACT, "note": "Contract 4471"}
    assert SERIAL not in json.dumps(r.json()["state"])  # never in the page data
    everything = whole_database()
    for secret in (SERIAL, "Anne Reseller", "anne@reseller.example", "Contract 4471"):
        assert secret not in everything, secret
    assert admin.post(f"/api/licences/{i}/serial", json={"how": "copy"}).json() == {"value": SERIAL}
    acts = [a for a, in sql("SELECT action FROM audit ORDER BY at")]
    assert "Licence added" in acts and "Licence serial copied" in acts
    # the same serial, written another way, is refused
    r = lic(admin, {"prod": "w22dc", "serial": "qx7kd 2w9mb ht4rc pl3vn xk3p8", "end": "2027-01-01"})
    assert r.status_code == 400 and "already in the licence of Windows Server 2022 Standard" in r.json()["error"]
    # changing it without a serial keeps the serial it has
    r = lic(admin, {"prod": "w22std", "qty": "4", "end": ""}, licence_id=i)
    assert r.status_code == 200, r.text
    x = r.json()["state"]["lic"]["list"][0]
    assert x["qty"] == "4" and x["end"] == "" and x["tail"] == "XK3P8"
    assert admin.post(f"/api/licences/{i}/serial", json={}).json() == {"value": SERIAL}


def test_what_is_refused(admin):
    def err(body, file=None):
        r = lic(admin, body, file)
        assert r.status_code == 400, r.text
        return r.json()["error"]
    assert err({"prod": "nope", "serial": SERIAL}) == "Choose a product."
    assert err({"prod": "w22std", "end": "2027-01-01"}) == "Give the serial number."
    assert err({"prod": "nutanix", "end": "2027-01-01"}) == "Add the licence file."
    assert err({"prod": "w22std", "serial": SERIAL, "end": "2027-13-01"}) == "The end date is not a date."
    assert err({"prod": "w22std", "serial": SERIAL, "contact": {}}) == "Give the renewal contact: a name or an email."
    assert "not valid" in err({"prod": "w22std", "serial": SERIAL, "contact": {"email": "anne@"}})
    assert err({"prod": "vcenter", "serial": SERIAL}) == "Choose the vCenter."
    assert err({"prod": "nutanix"}, ("big.lic", b"x" * (1024 * 1024 + 1))) == "A licence file is up to 1 MB."
    assert err({"prod": "nutanix", "pc": "nope"}, ("pc.lic", b"LICENCE")) == "This Prism Central is no longer in Components."


def test_vcenter_esxi_and_nutanix(admin):
    vc = add(admin, "vcenter-lab", kind="vCenter", ips=["10.0.0.51"])
    lab = add(admin, "vsphere-lab", kind="VMware cluster", needs=[vc])
    dev = add(admin, "vsphere-dev", kind="VMware cluster")
    sql("UPDATE element SET roles = CAST(:r AS jsonb) WHERE id = :i", r=json.dumps({"10.0.0.51": "vCenter"}), i=dev)  # made by New cluster: its vCenter address
    other = add(admin, "vsphere-far", kind="VMware cluster")
    sql("UPDATE element SET roles = CAST(:r AS jsonb) WHERE id = :i", r=json.dumps({"10.9.9.9": "vCenter"}), i=other)
    centers = {v["name"]: v for v in admin.state()["lic"]["vcenters"]}
    assert set(centers) == {"vcenter-lab", "vCenter 10.9.9.9"}
    assert set(centers["vcenter-lab"]["clusters"]) == {lab, dev} and centers["vCenter 10.9.9.9"]["clusters"] == [other]
    assert lic(admin, {"prod": "vcenter", "serial": "VC-1", "vc": vc, "end": "2026-11-30"}).status_code == 200
    r = lic(admin, {"prod": "esxi", "serial": "ESX-1", "vc": vc, "clusters": [lab, other], "end": "2027-09-30"})
    assert r.status_code == 400 and r.json()["error"] == "Only clusters of vcenter-lab can be ticked."
    assert lic(admin, {"prod": "esxi", "serial": "ESX-1", "vc": vc, "clusters": [], "end": "2027-09-30"}).json()["error"] == "Tick at least one cluster."
    r = lic(admin, {"prod": "esxi", "serial": "ESX-1", "vc": vc, "clusters": [dev, lab], "qty": "32", "end": "2027-09-30"})
    assert r.status_code == 200, r.text
    assert sorted(r.json()["state"]["lic"]["list"][-1]["comps"]) == sorted([lab, dev])
    assert lic(admin, {"prod": "esxi", "serial": "ESX-2", "vc": "ip:10.9.9.9", "clusters": [other], "end": ""}).status_code == 200
    # Nutanix: a file, linked to a Prism Central
    pc = add(admin, "PC workloads", kind="Prism Central")
    assert lic(admin, {"prod": "nutanix", "pc": add(admin, "app", kind="Application")}, ("pc.lic", b"L")).json()["error"] == "This Prism Central is no longer in Components."
    body = b"NUTANIX-LICENCE-" * 40
    r = lic(admin, {"prod": "nutanix", "pc": pc, "end": "2029-01-31", "serial": "ignored"}, ("pc workloads/../ <x>.lic", body))
    assert r.status_code == 200, r.text
    x = r.json()["state"]["lic"]["list"][-1]
    assert x["file"] == {"name": "_x_.lic", "size": len(body)} and x["hasSerial"] is False and x["pc"] == pc
    g = admin.get(f"/api/licences/{x['id']}/file")
    assert g.content == body and g.headers["content-type"] == "application/octet-stream" and "attachment" in g.headers["content-disposition"]
    assert "NUTANIX-LICENCE" not in whole_database()
    # a new file replaces the old one; without a file the one it has stays
    assert lic(admin, {"prod": "nutanix", "pc": pc, "end": "2029-01-31"}, licence_id=x["id"]).status_code == 200
    assert admin.get(f"/api/licences/{x['id']}/file").content == body
    assert lic(admin, {"prod": "nutanix", "pc": pc, "end": "2030-01-31"}, ("new.lic", b"NEW"), licence_id=x["id"]).status_code == 200
    assert admin.get(f"/api/licences/{x['id']}/file").content == b"NEW"


def test_products(admin):
    backup = add(admin, "veeam01", kind="Backup")
    r = admin.post("/api/licence-products", json={"name": "Veeam Backup", "vendor": "Veeam", "rule": "type", "type": "", "keep": "both", "unit": "instances"})
    assert r.json()["error"] == "Choose the component type."
    r = admin.post("/api/licence-products", json={"name": " Veeam   Backup ", "vendor": "Veeam", "rule": "type", "type": "Backup", "keep": "both", "unit": "instances"})
    assert r.status_code == 200, r.text
    p = products(admin)["Veeam Backup"]
    assert (p["rule"], p["type"], p["keep"], p["unit"]) == ("type", "Backup", "both", "instances")
    assert admin.post("/api/licence-products", json={"name": "veeam backup", "rule": "none", "keep": "serial"}).json()["error"] == "There is already a product called Veeam Backup."
    assert lic(admin, {"prod": p["id"], "comps": [backup], "end": ""}).json()["error"] == "Give the serial number, the file or both."
    assert lic(admin, {"prod": p["id"], "comps": [add(admin, "web", kind="Application")], "serial": "V-1"}).json()["error"] == "Only components of type Backup can be ticked."
    r = lic(admin, {"prod": p["id"], "comps": [backup]}, ("veeam.lic", b"V"))
    assert r.status_code == 200, r.text
    i = r.json()["id"]
    assert admin.delete(f"/api/licence-products/{p['id']}").json()["error"] == "Used by 1 licence. Delete it first."
    # a category product always counts servers; changing the rule forgets what the licences pointed at
    r = admin.put(f"/api/licence-products/{p['id']}", json={"name": "Veeam Backup", "vendor": "Veeam", "rule": "none", "keep": "both", "unit": ""})
    assert r.status_code == 200 and next(x for x in r.json()["state"]["lic"]["list"] if x["id"] == i)["comps"] == []
    assert admin.delete(f"/api/licences/{i}").status_code == 200
    assert admin.delete(f"/api/licence-products/{p['id']}").status_code == 200
    r = admin.post("/api/licence-products", json={"name": "RHEL", "vendor": "Red Hat", "rule": "cat", "cat": "RHEL9", "keep": "serial", "unit": "sockets"})
    assert products(admin)["RHEL"]["unit"] == "servers"
    acts = [a for a, in sql("SELECT action FROM audit ORDER BY at")]
    assert {"Licence product added", "Licence product changed", "Licence product deleted", "Licence deleted"} <= set(acts)


def test_vcenter_is_a_component_type(admin):
    assert "vCenter" in admin.state()["names"]["type"]["items"]


def test_a_1_3_database_is_upgraded_without_losing_anything(admin, user, ext):
    """1.4 only adds tables and the vCenter type. Taking the database back to 1.3 (revision 0009) and up again changes nothing that 1.3 had."""
    from alembic import command
    from sqlalchemy import inspect
    from test_encryption import content
    from test_look_vpcs import save, png, vpc
    from itfactory import db
    i, pid = content(admin, user)
    assert admin.post("/api/vpcs", json=vpc("prod-vpc", ext["ext-nat"])).status_code == 200
    assert save(admin, {"pic": ("p.png", png(), "image/png")}, side="mine", notice="Authorized use only.").status_code == 200
    keep = lambda st: {k: v for k, v in st.items() if k not in ("lic", "names", "book")}  # noqa: E731
    before, before_user = keep(admin.state()), user.state()
    engine = db.db.engine
    with engine.begin() as c:
        command.downgrade(db._alembic(c), "0009")
    assert db.revision(engine) == "0009" and not {"licence", "licence_product"} & set(inspect(engine).get_table_names())
    # an admin who had changed the list of types in 1.3
    sql("INSERT INTO setting (key, value) VALUES ('names.type', CAST(:v AS jsonb))", v=json.dumps({"items": ["Switch", "Other"], "map": {"Switch": "Network"}, "mains": ["Network", "Management"], "icons": {}}))
    db.migrate(engine)
    assert db.revision(engine) == db.newest_revision() == "0028"
    after = admin.state()
    assert keep(after) == before and user.state()["accounts"] == before_user["accounts"]
    assert after["lic"]["list"] == [] and len(after["lic"]["products"]) == 7
    assert after["vpc"]["list"][0]["name"] == "prod-vpc" and after["look"]["notice"] == "Authorized use only."
    types = after["names"]["type"]
    assert types["items"][:4] == ["Switch", "Other", "vCenter", "NSX Manager"] and types["map"]["vCenter"] == types["map"]["NSX Manager"] == "Management"  # NSX and the databases: 2.5e


def test_a_new_master_key_opens_licences_and_phone_codes(admin, user):
    """change-key encrypts the licences again, their files too; and, fixed in 1.4, the phone codes of 1.2."""
    from itfactory import crypto, db, dbmove
    from conftest import Browser
    pc = add(admin, "PC", kind="Prism Central")
    i = lic(admin, {"prod": "nutanix", "pc": pc, "end": "2029-01-31"}, ("pc.lic", b"FILE-BYTES")).json()["id"]
    j = lic(admin, {"prod": "w22std", "serial": SERIAL, "end": "2029-01-31", "note": "n"}).json()["id"]
    assert admin.put("/api/signin-rules", json={"mfa": "choose", "idle": 30, "pause": 60}).status_code == 200
    assert user.post("/api/code/start").status_code == 200  # a phone code being set up
    good, new = crypto._box, crypto.Box(crypto.parse_key(crypto.new_key()))
    try:
        assert dbmove.change_key(db.db.engine, good, new) > 3
        crypto._box = new
        db.check_key(db.db.engine)
        b = Browser()
        assert b.login("alice").status_code == 200
        assert b.get(f"/api/licences/{i}/file").content == b"FILE-BYTES"
        assert b.post(f"/api/licences/{j}/serial", json={}).json() == {"value": SERIAL}
        assert next(x for x in b.state()["lic"]["list"] if x["id"] == j)["contact"] == CONTACT
    finally:
        crypto._box = good

