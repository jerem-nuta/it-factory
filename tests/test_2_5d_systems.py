"""2.5d: the operating system of each VM as tags (Jerem, 18 December 19:56: "tag them with their os type family Microsoft or Linux ... and
eventualy the version Windows 11, Windows 2022, RedHat 6, Red Hat 8, rocky linux")."""

import pytest

from itfactory import osname


@pytest.mark.parametrize("text,want", [
    # Nutanix Guest Tools
    ("windows:64:WindowsServer2008R2Standard", ("Microsoft", "Windows 2008 R2")), ("windows:64:Windows Server 2022 Standard", ("Microsoft", "Windows 2022")),
    ("windows:64:Windows7Professional", ("Microsoft", "Windows 7")), ("windows:64:Windows11Enterprise", ("Microsoft", "Windows 11")), ("windows:64:", ("Microsoft", "")),
    ("linux:64:Rocky Linux-9.4", ("Linux", "Rocky Linux 9")), ("linux:64:CentOS Linux release 7.9.2009 (Core)", ("Linux", "CentOS 7")), ("linux:64:Red Hat Enterprise Linux 8.10 (Ootpa)", ("Linux", "Red Hat 8")),
    ("linux:64:Ubuntu-22.04", ("Linux", "Ubuntu 22.04")), ("linux:64:", ("Linux", "")), ("linux:64:rhel-6.10", ("Linux", "Red Hat 6")),
    # VMware Tools
    ("Red Hat Enterprise Linux 8 (64-bit)", ("Linux", "Red Hat 8")), ("Microsoft Windows Server 2022 (64-bit)", ("Microsoft", "Windows 2022")), ("Microsoft Windows 11 (64-bit)", ("Microsoft", "Windows 11")),
    ("Rocky Linux (64-bit)", ("Linux", "Rocky Linux")), ("Ubuntu Linux (64-bit)", ("Linux", "Ubuntu")), ("SUSE Linux Enterprise 15 (64-bit)", ("Linux", "SUSE 15")), ("Debian GNU/Linux 12 (64-bit)", ("Linux", "Debian 12")),
    ("Oracle Linux 9 (64-bit)", ("Linux", "Oracle Linux 9")), ("Other 5.x or later Linux (64-bit)", ("Linux", "")), ("Microsoft Windows Server 2012 (64-bit)", ("Microsoft", "Windows 2012")),
    ("FreeBSD 13 or later versions (64-bit)", ("", "FreeBSD 13")), ("VMware Photon OS (64-bit)", ("Linux", "Photon OS")), ("Amazon Linux 2 (64-bit)", ("Linux", "Amazon Linux 2")),
    # the system of a VM as vCenter keeps it: some names came before the product had its own
    ("RHEL_8_64", ("Linux", "Red Hat 8")), ("RHEL_6", ("Linux", "Red Hat 6")), ("ROCKYLINUX_64", ("Linux", "Rocky Linux")), ("ROCKY_9_64", ("Linux", "Rocky Linux 9")), ("WINDOWS_9_SERVER_64", ("Microsoft", "Windows 2016")),
    ("WINDOWS_9_64", ("Microsoft", "Windows 10")), ("WINDOWS_SERVER_2019", ("Microsoft", "Windows 2019")), ("WINDOWS_SERVER_2021", ("Microsoft", "Windows 2022")), ("WINDOWS_11_64", ("Microsoft", "Windows 11")),
    ("WINDOWS_8_SERVER_64", ("Microsoft", "Windows 2012")), ("WIN_NET_ENTERPRISE_64", ("Microsoft", "Windows 2003")), ("windows2019srvNext_64Guest", ("Microsoft", "Windows 2022")),
    ("windows2022srvNext_64Guest", ("Microsoft", "Windows 2025")), ("ubuntu64Guest", ("Linux", "Ubuntu")), ("sles15_64Guest", ("Linux", "SUSE 15")), ("OTHER_5X_LINUX_64", ("Linux", "")),
    ("ORACLE_LINUX_8_64", ("Linux", "Oracle Linux 8")), ("CENTOS_64", ("Linux", "CentOS")), ("SOLARIS_11_64", ("", "Solaris 11")), ("DARWIN_23_64", ("", "macOS")),
    ("OTHER_64", ("", "")), ("", ("", "")), ("Unknown", ("", "")),
])
def test_one_name_for_each_way_to_write_it(text, want):
    assert osname.of(text) == want
    assert all(osname.known(t) for t in osname.tags(text))


def test_the_family_said_apart():
    assert osname.of("Server 2022", "WINDOWS") == ("Microsoft", "Windows 2022") and osname.of("", "LINUX") == ("Linux", "")
    assert not osname.known("Production") and not osname.known("Windows team") and not osname.known("Red Hat subscriptions")


# ---------- the readings

def vms_of(b, cl):
    return {v["n"]: v for v in b.get(f"/api/clusters/{cl}/vms").json()["vms"]}


def test_nutanix_guest_tools_give_the_system_of_a_vm_and_of_its_component(admin, carol, monkeypatch):
    import fakepc
    from conftest import sql
    w = fakepc.Prisms().install(monkeypatch)
    a, u = w.pcs[fakepc.P1], fakepc.u
    a.db["vms"][u("vm pay-db-01")]["guestTools"] = {"isInstalled": True, "guestOsVersion": "linux:64:Rocky Linux-9.4"}
    a.db["vms"][u("vm web-01")]["guestTools"] = {"isInstalled": True, "guestOsVersion": "windows:64:WindowsServer2012R2Standard"}
    a.db["vms"][u("vm web-02")]["guestTools"] = {"isInstalled": False}
    a.put("esx", {"extId": u("vm erp-01"), "name": "erp-01", "cluster": {"extId": u("angharad")}, "powerState": "ON", "numCpus": 1, "memorySizeBytes": 1 << 30, "guestOsName": "Red Hat Enterprise Linux 8 (64-bit)"})
    ids = fakepc.lab(admin)
    got = vms_of(admin, ids["anna"])
    assert (got["pay-db-01"]["ost"], got["pay-db-01"]["osby"]) == (["Linux", "Rocky Linux 9"], "Nutanix Guest Tools")
    assert got["web-01"]["ost"] == ["Microsoft", "Windows 2012 R2"] and "ost" not in got["web-02"]  # nothing is guessed
    assert (vms_of(admin, ids["angharad"])["erp-01"]["ost"], vms_of(admin, ids["angharad"])["erp-01"]["osby"]) == (["Linux", "Red Hat 8"], "vCenter")
    # Go to: "windows 2012" is a group of the map, and its VMs open from it; a person counts theirs only
    hit = next(h for h in admin.get("/api/map/find?q=windows 2012").json()["hits"] if h["level"] == "group")
    assert (hit["ref"], hit["kind"], hit["n"]) == ("g:System:Windows 2012 R2", "System", 1)
    assert [b["name"] for b in admin.get("/api/map/group?key=System&value=Windows 2012 R2").json()["boxes"]] == ["web-01"]
    assert [h["n"] for h in admin.get("/api/map/find?q=linux").json()["hits"] if h["name"] == "Linux"] == [2]
    assert [h["n"] for h in carol.get("/api/map/find?q=linux").json()["hits"] if h["name"] == "Linux"] == [1]  # pay-db-01 is hers
    assert admin.get(f"/api/map/focus?ref=v:{ids['anna']}:{u('vm web-01')}").json()["center"]["details"]["ost"] == ["Microsoft", "Windows 2012 R2"]
    # a VM made a component has them as its categories, under one main name
    assert admin.post(f"/api/clusters/{ids['anna']}/vms/components", json={"ids": [u("vm web-01"), u("vm web-02")]}).status_code == 200

    def tags_of(name):
        return next(x for x in admin.state()["elements"] if x["name"] == name)["meta"].get("tags") or []
    assert tags_of("web-01") == ["VM", "Microsoft", "Windows 2012 R2"] and tags_of("web-02") == ["VM"]  # 2.6c: VM on every VM
    cat = admin.state()["names"]["cat"]
    assert cat["map"]["Windows 2012 R2"] == cat["map"]["Microsoft"] == "Operating systems"
    # the VM is upgraded: the next reading changes the tag; one that an admin took off does not come back
    sql("update element set meta = jsonb_set(meta, '{tags}', '[\"Windows 2012 R2\"]') where name = 'web-01'")
    a.db["vms"][u("vm web-01")]["guestTools"]["guestOsVersion"] = "windows:64:Windows Server 2022 Standard"
    assert admin.post(f"/api/components/{ids['pc-anna']}/prism/read").json()["ok"]
    assert tags_of("web-01") == ["Windows 2022"]


def test_a_system_renamed_in_categories_is_given_under_its_new_name(admin, monkeypatch):
    from itfactory import db, tags
    from itfactory.tables import Element
    with db.session() as s:
        s.add(Element(name="vm-a", kind="VM", meta={"vm": {"cl": "x", "id": "1", "os": ["Linux", "Red Hat 8"]}}))
        s.commit()
        tags.renamed(s, "Red Hat 8", "RHEL 8")
        tags.renamed(s, "Linux", "")  # deleted
        s.commit()
        s.add(Element(name="vm-b", kind="VM", meta={"vm": {"cl": "x", "id": "2", "os": ["Linux", "Red Hat 8"]}}))
        s.commit()
        got = {e.name: tags.of(e) for e in s.query(Element).filter(Element.kind == "VM")}
    assert got == {"vm-a": ["VM", "RHEL 8"], "vm-b": ["VM", "RHEL 8"]}


def test_vmware_tools_say_the_system_that_runs(admin, monkeypatch):
    """Without VMware Tools, the system chosen when the VM was made, marked as declared."""
    import test_2_4a_vcenter as vsphere
    from itfactory import vcenter, web
    rest = {**vsphere.REST, "/api/vcenter/vm/vm-1/guest/identity": {"name": "ROCKYLINUX_64", "family": "LINUX", "full_name": {"default_message": "Rocky Linux 9 (64-bit)", "id": "x", "args": []}, "host_name": "web", "ip_address": ""}}
    for i in ("vm-1", "vm-2"):
        rest[f"/api/vcenter/vm/{i}"] = {**rest[f"/api/vcenter/vm/{i}"], "guest_OS": "WINDOWS_SERVER_2021"}

    def fetch(c, base, path, token="", method="GET", auth=None):
        if path == "/api/session":
            return (201, "tok") if method == "POST" else (204, {})
        return (200, rest[path]) if path in rest else (404, {})
    monkeypatch.setattr(vcenter, "fetch", fetch)
    monkeypatch.setattr(vcenter, "ws_read", lambda *a: dict(vsphere.WS))
    monkeypatch.setattr(web, "check_target", lambda url: None)
    vid, r = vsphere.setup(admin)
    assert r["ok"], r
    assert admin.post(f"/api/components/{vid}/vcenter/clusters/add", json={"keys": ["domain-c8"]}).status_code == 200
    assert admin.post(f"/api/components/{vid}/vcenter/read").json()["ok"]
    prod = next(x for x in admin.state()["elements"] if x["name"] == "vsphere-prod")["id"]
    got = vms_of(admin, prod)
    assert (got["web-vs-01"]["ost"], got["web-vs-01"]["osby"], got["web-vs-01"]["os"]) == (["Linux", "Rocky Linux 9"], "VMware Tools", "Rocky Linux 9 (64-bit)")
    assert (got["db-vs-01"]["ost"], got["db-vs-01"]["osby"]) == (["Microsoft", "Windows 2022"], "declared")
