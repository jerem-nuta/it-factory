"""2.5a: every Nutanix address IT operations uses, in one table, and the version each Prism Central has.

Nutanix keeps its v4 calls working in every later v4 version (nutanix.dev, "Nutanix v4 API Versioning Scheme"), so the calls are
written with the version they were tested with, v4.0. A Prism Central says which version it has itself, without the internet:
OPTIONS /api/<area>/unversioned/info answers {"data": "v4.2"}; Nutanix's own packages ask the same. From it:

- v4, any revision: the calls go out as v4.0; if this Prism Central no longer has v4.0, only the number in the address changes;
- another family (v5): refused, with nothing written. IT Factory must know it first (a new version of IT Factory);
- no answer (an older Prism Central): v4.0, and its own answer says the rest.

2.6k: the projects of Prism Central 7.6 are fields of newer versions only (PROJECTS). A call that needs them is written with that version, on a
Prism Central that has it (with_projects); the security policies always are, so that a policy read and written back keeps its project.

tools/nutanix_api.py reads Nutanix's packages and says, for this table, the fields of each call (tests/nutanix-v4.json, which every
test of IT operations is checked against) and what a newer package changes.
"""

import re

from .net import Refused

TESTED, FAMILY = "v4.0", "v4"
AREAS = ("networking", "clustermgmt", "vmm", "prism", "microseg", "datapolicies", "volumes")
CALLS = (  # method, area, the address after the version
    ("GET", "networking", "config/subnets"), ("GET", "networking", "config/subnets/{extId}"), ("GET", "networking", "config/subnets/{subnetExtId}/vnics"),
    ("POST", "networking", "config/subnets"), ("PUT", "networking", "config/subnets/{extId}"), ("DELETE", "networking", "config/subnets/{extId}"),
    ("GET", "networking", "config/virtual-switches"),
    ("GET", "clustermgmt", "config/clusters"), ("GET", "clustermgmt", "config/storage-containers"), ("GET", "clustermgmt", "config/storage-containers/{extId}"),
    ("POST", "clustermgmt", "config/storage-containers"), ("DELETE", "clustermgmt", "config/storage-containers/{extId}"),
    ("GET", "vmm", "ahv/config/vms/{extId}"), ("POST", "vmm", "ahv/config/vms/{extId}/$actions/associate-categories"),
    ("POST", "vmm", "ahv/config/vms/{extId}/$actions/disassociate-categories"), ("POST", "vmm", "ahv/config/vms/{extId}/$actions/migrate-vm-disks"),
    ("GET", "prism", "config/categories"), ("GET", "prism", "config/categories/{extId}"), ("POST", "prism", "config/categories"), ("DELETE", "prism", "config/categories/{extId}"),
    ("GET", "prism", "config/tasks/{extId}"), ("GET", "prism", "config/domain-managers"),
    ("GET", "microseg", "config/policies"), ("GET", "microseg", "config/policies/{extId}"), ("POST", "microseg", "config/policies"), ("PUT", "microseg", "config/policies/{extId}"),
    ("DELETE", "microseg", "config/policies/{extId}"),
    ("GET", "datapolicies", "config/protection-policies"), ("GET", "datapolicies", "config/protection-policies/{extId}"), ("POST", "datapolicies", "config/protection-policies"),
    ("PUT", "datapolicies", "config/protection-policies/{extId}"), ("DELETE", "datapolicies", "config/protection-policies/{extId}"),
    # 2.5d: the volume groups that nothing uses (Clean up)
    ("GET", "volumes", "config/volume-groups"), ("GET", "volumes", "config/volume-groups/{extId}"), ("GET", "volumes", "config/volume-groups/{volumeGroupExtId}/vm-attachments"),
    ("GET", "volumes", "config/volume-groups/{volumeGroupExtId}/external-iscsi-attachments"), ("GET", "volumes", "config/volume-groups/{volumeGroupExtId}/category-associations"),
    ("DELETE", "volumes", "config/volume-groups/{extId}"),
    # 2.6g: ISOs and disk images between the Software library and Prism Central
    ("GET", "vmm", "content/images"), ("POST", "vmm", "content/images"),
    ("GET", "vmm", "content/images/{extId}"), ("PUT", "vmm", "content/images/{extId}"), ("GET", "vmm", "content/images/{imageExtId}/file"))
PROJECTS = {"prism": "v4.4", "vmm": "v4.3", "microseg": "v4.3"}  # 2.6k: the first version of each area that knows projects (its packages 4.0 to 4.4 read)
ADDRESS = re.compile(r"^/api/([a-z]+)/v4\.0/(.*)$", re.S)
NUMBER = re.compile(r"^v(\d+)\.(\d+)(?:\.([ab]\d+))?$")
PROBE = {"networking": "config/subnets", "clustermgmt": "config/clusters", "vmm": "ahv/config/vms", "prism": "config/categories", "microseg": "config/policies",
         "datapolicies": "config/protection-policies", "volumes": "config/volume-groups"}


def asked(get, area: str) -> str:
    """The version a Prism Central says it has for an area, such as v4.2; empty when it does not say."""
    st, ans, _ = get("OPTIONS", f"/api/{area}/unversioned/info")
    v = ans.get("data") if st == 200 else ""
    return v if isinstance(v, str) and NUMBER.match(v) else ""


def newer(has: str, need: str) -> str:
    """The version to write in an address that needs a field of `need`: need itself, which every later version keeps; nothing when this one is older."""
    a, b = NUMBER.match(has or ""), NUMBER.match(need)
    if not a or (int(a[1]), int(a[2])) < (int(b[1]), int(b[2])) or a[1] != b[1]:
        return ""
    return has if a[3] and a[2] == b[2] else need


def with_projects(get, area: str) -> str:
    """The version of an area that knows projects, on this Prism Central; an empty text when it has none."""
    if not isinstance(get, Versions):
        return ""
    get.of(area)
    return newer(get.has.get(area, ""), PROJECTS[area])


class Versions:
    """The same get(method, path, body, headers), with the version each area of this Prism Central needs. Asked once per area."""

    def __init__(self, get, name: str = "This Prism Central"):
        self.get, self.name, self.has, self.use = get, name, {}, {}

    def of(self, area: str) -> str:
        """The version written in the addresses of this area."""
        if area in self.use:
            return self.use[area]
        has = self.has[area] = asked(self.get, area)
        use = TESTED
        if has and has.split(".")[0] != FAMILY:
            raise Refused(f"{self.name} has version {has} of the Nutanix API for {area}, and this IT Factory knows {FAMILY}. Nothing was written: update IT Factory first.")
        if has and has != TESTED and self.get("GET", f"/api/{area}/{TESTED}/{PROBE[area]}?$page=0&$limit=1")[0] == 404:
            use = has  # v4.0 is gone from this Prism Central: the same call, with the number it has
        if area == "microseg":
            use = newer(has, PROJECTS[area]) or use
        self.use[area] = use
        return use

    def __call__(self, method: str, path: str, body: dict | None = None, headers: dict | None = None):
        """One call, at the version this Prism Central has."""
        m = ADDRESS.match(path)
        if m and m[1] in AREAS:
            path = f"/api/{m[1]}/{self.of(m[1])}/{m[2]}"
        return self.get(method, path, body, headers)
