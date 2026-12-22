"""2.3c, Disaster recovery: what IT Factory writes in a Prism Central, with the vault account of Disaster recovery.

Each function makes one change and gives {"state": "done" | "exists" | "failed", "detail"}; the caller writes the step and
Activity. Every change is read first (GET), then sent with the ETag Prism gave (If-Match), so nothing written by someone
else in between is lost; a 429 or 503 is sent again with the same NTNX-Request-Id (prismnet._call).

- categories: v4 prism config categories (GET with $filter, POST);
- the categories of a VM: v4 vmm, $actions/associate-categories and disassociate-categories, with the VM's ETag;
- a protection policy protects one more category: v4 datapolicies, GET then PUT with its ETag;
- recovery plans: the v3 API (v4 has none yet): POST /api/nutanix/v3/recovery_plans, GET then PUT with spec_version;
- subnets: prismnet.create (2.2).

Tasks are followed until they end, two minutes at most: v4 /api/prism/v4.0/config/tasks/{id}, v3 /api/nutanix/v3/tasks/{uuid}.
The password is never kept nor shown.
"""

import contextlib
import copy
import uuid

import httpx

from . import ntnxapi, prismnet, prismprojects, web
from .net import Refused

TASK_WAIT = 120


@contextlib.contextmanager
def session(url: str, login: str, password: str, cas: str):
    """A function get(method, path, body=None, headers=None) -> (status, answer, headers) for one Prism Central."""
    web.check_target(url)
    base, auth = url.rstrip("/"), httpx.BasicAuth(login, password)
    with web.client(cas, timeout=prismnet.TIMEOUT) as c:
        yield lambda m, p, d=None, h=None: prismnet._http(c, m, base + p, auth, d, h)


def _err(st: int, ans: dict, what: str) -> dict:
    if st in (401, 403):
        said = prismnet._error(ans) if st == 403 else ""  # 2.6b: its own words too
        return {"state": "failed", "detail": f"Prism Central refused to {what}: the account that writes may not do it"
                + (" (user name or password)." if st == 401 else ".") + (f" It says: {said}" if said else "")}
    return {"state": "failed", "detail": f"Prism Central answered {st} when asked to {what}. {prismnet._error(ans)}".strip()}


def _send(get, method: str, path: str, doc: dict, headers: dict) -> tuple[int, dict]:
    """A change, with its ETag, and the same request id when it is sent again after a 429 or 503."""
    rid = str(uuid.uuid4())
    for wait in (*prismnet.RETRIES, None):
        st, ans, hdrs = get(method, path, doc, {"NTNX-Request-Id": rid, "Content-Type": "application/json", **headers})
        if st not in (429, 503) or wait is None:
            return st, ans
        prismnet.sleep(wait)
    return st, ans


def _etag(hdrs: dict) -> str:
    return str((hdrs or {}).get("ETag") or (hdrs or {}).get("etag") or "")


def follow_v4(get, ans: dict) -> dict:
    """Follow a v4 task until it ends."""
    task = ((ans.get("data") or {}).get("extId")) or ""
    if not task:
        return {"state": "done", "detail": ""}
    waited = 0
    while waited <= TASK_WAIT:
        st, body, _ = get("GET", f"/api/prism/v4.0/config/tasks/{task}")
        data = body.get("data") or {}
        status = str(data.get("status") or "").upper()
        if st == 200 and status == "SUCCEEDED":
            return {"state": "done", "detail": ""}
        if st == 200 and status in ("FAILED", "CANCELED", "CANCELLED"):
            errs = data.get("errorMessages") or []
            return {"state": "failed", "detail": ("The task of Prism Central failed. " + (str(errs[0].get("message", "")) if errs and isinstance(errs[0], dict) else "")).strip()}
        prismnet.sleep(2)
        waited += 2
    return {"state": "failed", "detail": "Prism Central did not finish within two minutes: look at its tasks."}


def follow_v3(get, ans: dict) -> dict:
    """Follow a v3 task (status.execution_context.task_uuid) until it ends."""
    task = (((ans.get("status") or {}).get("execution_context") or {}).get("task_uuid")) or ""
    if not task:
        return {"state": "done", "detail": ""}
    waited = 0
    while waited <= TASK_WAIT:
        st, body, _ = get("GET", f"/api/nutanix/v3/tasks/{task}")
        status = str(body.get("status") or "").upper()
        if st == 200 and status == "SUCCEEDED":
            return {"state": "done", "detail": ""}
        if st == 200 and status in ("FAILED", "ABORTED"):
            return {"state": "failed", "detail": ("The task of Prism Central failed. " + str(body.get("error_detail") or "")).strip()}
        prismnet.sleep(2)
        waited += 2
    return {"state": "failed", "detail": "Prism Central did not finish within two minutes: look at its tasks."}


# ---------- categories

def categories(get, key: str, value: str) -> list[dict]:
    """Every category with this key and value: from Prism Central 7.6, each project can have its own (2.6k)."""
    ver = ntnxapi.with_projects(get, "prism")
    st, ans, _ = get("GET", f"/api/prism/{ver or 'v4.0'}/config/categories?$filter=key eq '{key}' and value eq '{value}'&$limit={100 if ver else 10}")
    if st != 200:
        raise Refused(_err(st, ans, f"read the category {key}: {value}")["detail"])
    return [x for x in ans.get("data") or [] if x.get("key") == key and x.get("value") == value]


def find_category(get, key: str, value: str, project: str = "") -> str:
    """The extId of a category value for the VMs of a project (an empty text: of no project), or an empty text when it does not exist."""
    hits = categories(get, key, value)
    if ntnxapi.with_projects(get, "prism"):
        hits = sorted((x for x in hits if prismprojects.usable(x, project)), key=lambda x: prismprojects.clean(x.get("projectExtId")) != project)
    return str(hits[0].get("extId") or "") if hits else ""


def ensure_category(get, key: str, value: str, why: str, project: str = "") -> dict:
    """The category value exists after this, for this project; created when it did not."""
    try:
        ext = find_category(get, key, value, project)
    except Refused as e:
        return {"state": "failed", "detail": str(e)}
    if ext:
        return {"state": "exists", "detail": f"{key}: {value} exists already.", "ext": ext}
    ver = ntnxapi.with_projects(get, "prism") if project else ""
    doc = {"key": key, "value": value, "description": why[:200]} | ({"projectExtId": project} if ver else {})
    st, ans = _send(get, "POST", f"/api/prism/{ver or 'v4.0'}/config/categories", doc, {})
    if st not in (200, 201, 202):
        return _err(st, ans, f"create the category {key}: {value}")
    ext = str(((ans.get("data") or {}).get("extId")) or "")
    return {"state": "done", "detail": f"{key}: {value} created.", "ext": ext}


def vm_categories(get, vm: str, cats: list[str], remove: bool = False) -> dict:
    """Add (or take off) category values on one VM: its ETag read first."""
    st, ans, hdrs = get("GET", f"/api/vmm/v4.0/ahv/config/vms/{vm}")
    if st != 200:
        return _err(st, ans, "read the VM")
    have = {str(c.get("extId")) for c in (ans.get("data") or {}).get("categories") or [] if isinstance(c, dict)}
    todo = [c for c in cats if (c in have) == remove]
    if not todo:
        return {"state": "exists", "detail": "Nothing to change: " + ("it has none of them." if remove else "it has them already.")}
    action = "disassociate-categories" if remove else "associate-categories"
    st, ans = _send(get, "POST", f"/api/vmm/v4.0/ahv/config/vms/{vm}/$actions/{action}", {"categories": [{"extId": c} for c in todo]}, {"If-Match": _etag(hdrs)})
    if st not in (200, 202):
        return _err(st, ans, "change the categories of the VM")
    return follow_v4(get, ans)


def protect(get, policy: str, cat: str) -> dict:
    """A protection policy (by name) protects one more category value: read with its ETag, then written whole."""
    st, ans, _ = get("GET", f"/api/datapolicies/v4.0/config/protection-policies?$filter=name eq '{policy}'")
    if st != 200:
        return _err(st, ans, f"read the protection policy {policy}")
    hit = next((x for x in ans.get("data") or [] if x.get("name") == policy), None)
    if hit is None:
        return {"state": "failed", "detail": f"No protection policy named {policy} on this Prism Central."}
    ext = hit.get("extId", "")
    st, ans, hdrs = get("GET", f"/api/datapolicies/v4.0/config/protection-policies/{ext}")
    if st != 200:
        return _err(st, ans, f"read the protection policy {policy}")
    doc = copy.deepcopy(ans.get("data") or {})
    if cat in (doc.get("categoryIds") or []):
        return {"state": "exists", "detail": f"{policy} protects it already."}
    doc["categoryIds"] = (doc.get("categoryIds") or []) + [cat]
    for k in ("links", "tenantId", "$reserved", "$objectType", "$unknownFields"):
        doc.pop(k, None)
    st, ans = _send(get, "PUT", f"/api/datapolicies/v4.0/config/protection-policies/{ext}", doc, {"If-Match": _etag(hdrs)})
    if st not in (200, 202):
        return _err(st, ans, f"change the protection policy {policy}")
    return follow_v4(get, ans)


# ---------- recovery plans (v3)

def plan_get(get, uuid_: str) -> tuple[int, dict]:
    """A recovery plan as Prism Central has it (v3: spec, metadata, status)."""
    st, ans, _ = get("GET", f"/api/nutanix/v3/recovery_plans/{uuid_}")
    return st, ans


def plan_create(get, spec: dict) -> dict:
    """A new recovery plan; gives its uuid in "ext"."""
    st, ans = _send(get, "POST", "/api/nutanix/v3/recovery_plans", {"api_version": "3.1.0", "metadata": {"kind": "recovery_plan"}, "spec": spec}, {})
    if st not in (200, 201, 202):
        return _err(st, ans, f"create the recovery plan {spec.get('name', '')}")
    res = follow_v3(get, ans)
    return res | {"ext": str((ans.get("metadata") or {}).get("uuid") or "")}


def plan_change(get, uuid_: str, change) -> dict:
    """Read a recovery plan, change its spec with change(spec) (which gives False when there is nothing to do), write it back."""
    st, ans = plan_get(get, uuid_)
    if st != 200:
        return _err(st, ans, "read the recovery plan")
    spec, meta = copy.deepcopy(ans.get("spec") or {}), copy.deepcopy(ans.get("metadata") or {})
    if change(spec) is False:
        return {"state": "exists", "detail": "The recovery plan has it already."}
    st, ans = _send(get, "PUT", f"/api/nutanix/v3/recovery_plans/{uuid_}", {"api_version": ans.get("api_version") or "3.1.0", "metadata": meta, "spec": spec}, {})
    if st not in (200, 202):
        return _err(st, ans, f"change the recovery plan {spec.get('name', '')}")
    return follow_v3(get, ans)
