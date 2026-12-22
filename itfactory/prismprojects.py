"""2.6k: the projects of Prism Central 7.6 in what IT Factory writes.

Jerem's lab, 22 December 2026, 22:29: "The VM cannot be associated with entity 'Category' ... because the project association check failed". From
7.6, a category and a security policy belong to a project; two projects can have the same key and value; a policy acts on the VMs of its own
project only, and its hit logs exist outside projects only. The project of a VM cannot be changed there (22:34), and a Prism Central may show no
project named Default (22:37): so the project is read from the VM itself, by its id. All zeros, or nothing: the VM is in no project.

A protection policy made on 7.6 fails for a VM of a project, and the failover of a recovery plan may fail (Projects guide, p. 46 to 48).
An older Prism Central knows nothing of this, and nothing changes for it. The first version of each area with projects: ntnxapi.PROJECTS.
"""

import re

from . import ntnxapi
from .net import Refused

ONE_BY_ONE = 20  # so many VMs are asked one by one; for more, one VM for each project of the last reading


def clean(ext) -> str:
    """The id of a project, or an empty text for no project."""
    x = str(ext or "")
    return "" if set(x) <= {"0", "-"} else x


def of_vm(get, vm: str) -> str:
    """The project of a VM, asked now."""
    ver = ntnxapi.with_projects(get, "vmm")
    st, ans, _ = get("GET", f"/api/vmm/{ver}/ahv/config/vms/{vm}")
    if st != 200:
        raise Refused(f"Prism Central answered {st} when asked for the project of a VM.")
    d = ans.get("data") or {}
    return clean(d.get("projectExtId") or (d.get("project") or {}).get("extId"))


def aware(get) -> bool:
    """Whether this Prism Central has projects on its categories, its VMs and its policies."""
    return all(ntnxapi.with_projects(get, a) for a in ntnxapi.PROJECTS)


def homes(get, vms: list[dict]) -> dict[str, str]:
    """The project of each VM ({"id", "n", "pj"}): {name of the VM: id of its project}. Nothing on a Prism Central without them."""
    if not aware(get):
        return {}
    if len(vms) <= ONE_BY_ONE:
        return {v["n"]: of_vm(get, v["id"]) for v in vms}
    by: dict[str, str] = {}
    for v in vms:
        pj = str(v.get("pj") or "")
        if pj not in by:
            by[pj] = of_vm(get, v["id"])
    return {v["n"]: by[str(v.get("pj") or "")] for v in vms}


def usable(x: dict, project: str) -> bool:
    """Whether a category can be put on the VMs of a project (an empty text: of no project)."""
    if x.get("isSharedWithAllProjects") is True:
        return True
    own = clean(x.get("projectExtId"))
    return own == project or (bool(project) and project in (x.get("sharedWithProjects") or []))


def there(get, texts, project: str) -> set[str]:
    """Which of these categories ("Key: Value") exist for the VMs of this project."""
    from . import prismdr

    return {t for t in texts if prismdr.find_category(get, t.partition(": ")[0], t.partition(": ")[2], project)}


def since_76(pc) -> bool:
    """Whether a Prism Central is 7.6 or later, from the version its last reading kept."""
    ver = next((str(x.get("version") or "") for x in ((pc.meta or {}).get("vers") or []) if x.get("product") == "Prism Central"), "")
    m = re.search(r"(\d+)\.(\d+)", ver)
    return bool(m) and 7 <= int(m[1]) < 2000 and (int(m[1]), int(m[2])) >= (7, 6)


def inside(vms: list[dict]) -> dict[str, list[str]]:
    """The VMs that the last reading saw in a project: {project: [VMs]}. Outside: no name, Default, or _internal."""
    out: dict[str, list[str]] = {}
    for v in vms:
        pj = str(v.get("pj") or "").strip()
        if pj.lower() not in ("", "default", "_internal"):
            out.setdefault(pj, []).append(v["n"])
    return out


def refused(pc, vms: list[dict], what: str) -> str:
    """Why copies or a recovery plan cannot take these VMs, or an empty text."""
    some = inside(vms) if since_76(pc) else {}
    if not some:
        return ""
    said = "; ".join(f"{', '.join(ns[:5])}{' and others' if len(ns) > 5 else ''} {'is' if len(ns) == 1 else 'are'} in the project {pj}" for pj, ns in sorted(some.items()))
    why = (
        "a protection policy made there copies only VMs that are in no project (Default): for the others its task fails"
        if what == "copies"
        else "the failover of a VM of a project may fail, and it would arrive outside its project"
    )
    return f"{said}. {pc.name} is a Prism Central 7.6 or later: {why}."
