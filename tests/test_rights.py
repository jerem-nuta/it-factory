"""Nothing can be reached without the right. A new address must be added to one of these lists on purpose."""

import pytest
from conftest import APP
from fastapi.routing import APIRoute
from itfactory import core

OPEN = {"GET /api/public", "POST /api/login", "POST /api/login/code", "POST /api/login/accept", "POST /api/logout",
        "POST /api/login/new-password",  # 2.2: an expired AD password changed at sign-in; AD checks the current one
        # 2.4b: a read-only server asks and reports, signed with its identity key; its locked page, and the key shares typed there
        "POST /api/readonly/ask", "POST /api/readonly/status", "GET /api/readonly/here", "POST /api/readonly/here/share"}
USERS = {
    "GET /api/cleanup/asks", "GET /api/cleanup/asks/{ask_id}", "PUT /api/cleanup/asks/{ask_id}",  # 2.5g: the owners answer Clean up
    "GET /api/state", "PUT /api/emergency", "POST /api/accounts/{account_id}/reveal", "POST /api/accounts/{account_id}/key", "GET /api/access", "POST /api/secrets",
    "POST /api/secrets/{secret_id}/reveal", "PUT /api/secrets/{secret_id}/user", "GET /api/apps/{kind}", "GET /api/apps/files/shares", "GET /api/apps/objects/buckets", "GET /api/apps/objects/keys", "PUT /api/apps/objects/keys", "GET /api/databases/ndbs", "GET /api/databases/choices", "POST /api/databases/check", "POST /api/databases", "GET /api/databases/made", "GET /api/databases/groups", "GET /api/databases/{did}/delete", "POST /api/databases/{did}/delete", "POST /api/databases/{did}/keep", "POST /api/databases/{did}/backups/delete", "POST /api/databases/{did}/storage", "DELETE /api/secrets/{secret_id}", "POST /api/requests", "POST /api/requests/{request_id}/csr",
    "POST /api/requests/{request_id}/key", "GET /api/certs/{cert_id}/files/{part}", "PUT /api/subnets/{subnet_id}", "PUT /api/subnets/{subnet_id}/ips",
    "DELETE /api/subnets/{subnet_id}/ips/{ip}", "GET /api/models/{model_id}", "POST /api/envs", "DELETE /api/envs/{env_id}", "POST /api/forms",
    "PUT /api/forms/{form_id}", "DELETE /api/forms/{form_id}", "POST /api/calls",
    "POST /api/asks", "POST /api/asks/{ask_id}/approve", "POST /api/asks/{ask_id}/refuse", "POST /api/asks/{ask_id}/cancel", "POST /api/asks/{ask_id}/close",
    "POST /api/project-requests", "POST /api/project-requests/{request_id}/cancel", "PUT /api/projects/{project_id}/status",
    "POST /api/projects/{project_id}/give", "PUT /api/me/prefs", "POST /api/subnets/{subnet_id}/scan", "GET /api/subnets/{subnet_id}/scan",
    "POST /api/projects/{project_id}/links", "DELETE /api/projects/{project_id}/links/{link_id}", "POST /api/projects/{project_id}/files",
    "GET /api/projects/{project_id}/files/{file_id}", "DELETE /api/projects/{project_id}/files/{file_id}",
    "GET /api/projects/{project_id}/notes", "POST /api/projects/{project_id}/notes", "PUT /api/projects/{project_id}/notes/{note_id}", "DELETE /api/projects/{project_id}/notes/{note_id}",  # 2.6k
    "PUT /api/projects/{project_id}/objective", "PUT /api/projects/{project_id}/dates", "POST /api/projects/{project_id}/due-requests",
    "POST /api/due-requests/{request_id}/cancel", "POST /api/project-requests/{request_id}/files", "GET /api/project-requests/{request_id}/files/{file_id}",
    "POST /api/bookings", "POST /api/bookings/{booking_id}/cancel", "POST /api/bookings/{booking_id}/end",
    # IT demands (1.9): anyone signed in sends one; who may approve, take or answer is checked inside, demand by demand
    "POST /api/demands", "POST /api/demands/{demand_id}/approve", "POST /api/demands/{demand_id}/refuse", "POST /api/demands/{demand_id}/take",
    "POST /api/demands/{demand_id}/done", "POST /api/demands/{demand_id}/cancel", "POST /api/demands/{demand_id}/messages", "POST /api/demands/{demand_id}/run",
    # 2.6g: the Software library: who sees the menu; who manages it is checked inside (test_2_6g_library.py)
    "GET /api/library", "GET /api/library/versions/{product}", "POST /api/library/guess", "POST /api/library/apps", "DELETE /api/library/apps/{key}", "POST /api/library/oracle", "POST /api/library/oracle/look", "POST /api/library/nutanix", "POST /api/library/nutanix/look", "GET /api/library/inbox", "POST /api/library/inbox", "POST /api/library/prism", "POST /api/library/prism/category", "POST /api/library/files", "POST /api/library/files/{file_id}/parts/{n}", "POST /api/library/files/{file_id}/done", "POST /api/library/files/{file_id}/link", "POST /api/library/files/{file_id}/retire", "POST /api/library/files/{file_id}/delete", "POST /api/library/address", "POST /api/library/fetch", "GET /api/library/prisms", "GET /api/library/prisms/{pc_id}", "POST /api/library/files/{file_id}/prism", "POST /api/library/copy", "GET /api/library/sets/{kit}/{system}", "POST /api/library/hostkey", "POST /api/library/check", "POST /api/library/builds", "GET /api/library/builds/{build_id}", "POST /api/library/builds/{build_id}/{what}", "GET /api/library/builds/{build_id}/files/{what}",
    # 2.6j: the DevOps tools and the icons: who sees the menu; who manages it is checked inside (test_2_6j_devops.py)
    "GET /api/devops", "POST /api/devops", "GET /api/devops/{tool_id}", "PUT /api/devops/{tool_id}", "DELETE /api/devops/{tool_id}", "POST /api/devops/{tool_id}/read", "GET /api/devops-groups",
    "GET /api/icons", "GET /api/icon/{key}", "POST /api/icon/{key}", "DELETE /api/icon/{key}",
    "POST /api/code/start", "POST /api/code/confirm", "POST /api/code/recovery", "DELETE /api/code",
    "GET /api/clusters/{cluster_id}/vms",  # 2.1: the VMs of a cluster, for anyone who sees it
    "GET /api/clusters/{cluster_id}/vgs",  # 2.5d: its volume groups, cut for each person inside (those of their own VMs)
    "GET /api/clusters/{cluster_id}/vms/{vm_id}", "GET /api/vms", "GET /api/vms/find", "GET /api/traffic",  # 2.2: the page of a VM, Open a VM, VM traffic
    "GET /api/tasks", "GET /api/tasks/{task_id}", "POST /api/tasks/{task_id}/stop",  # 2.3: Running tasks, each person's own (admins: the admin ones)
    "GET /api/demo",  # 2.2: the sample answers of the demo; the admin view only for admins, checked inside
    "POST /api/menus/ask",  # 2.6d: a person asks for a menu their groups do not see
    "POST /api/red/close", "POST /api/red/open",  # 2.6d: the red button, for the members of the red team (checked inside)
    # 2.2, Ask for a subnet: anyone signed in asks when admins offer it; who sees and gives the subnets is checked inside
    "GET /api/ops-ask/{kind}", "POST /api/ops-ask/{kind}", "POST /api/ops-ask/policy/seen",  # 2.5a: their own VMs only
    "POST /api/subnet-requests", "GET /api/demands/{demand_id}/subnets", "POST /api/demands/{demand_id}/subnet", "POST /api/demands/{demand_id}/subnet/prism",
    # 2.7e: Reset an AD password by IT demand: anyone asks (when an admin turned it on), the team that answers resets, the person who asked sees it
    "GET /api/adpw/accounts", "POST /api/adpw-requests", "GET /api/demands/{demand_id}/adreset", "POST /api/demands/{demand_id}/adreset", "POST /api/demands/{demand_id}/adreset/show",
    # 2.2, AD passwords: my own, when an admin turned it on (checked inside)
    "GET /api/me/ad-password", "POST /api/me/ad-password",
    "GET /api/bookings/{booking_id}/run",  # 2.2: the run of a cluster to deploy, for who booked it (checked inside) and admins
    # 2.3c: the map of the whole company, cut for each person inside (itfactory/companymap.py)
    "GET /api/map/world", "GET /api/map/region", "GET /api/map/site", "GET /api/map/rack", "GET /api/map/focus", "GET /api/map/find", "GET /api/map/group",
    "GET /api/map/talk",
    "GET /api/map/apps",  # 2.5e: the Application view; what is of other teams is locked, as everywhere on the map
    # 2.3c, Disaster recovery: anyone asks for their own VMs, cancels their own request, takes out the VM they own (checked inside)
    "GET /api/dr", "POST /api/dr/requests", "POST /api/dr/requests/{request_id}/cancel", "POST /api/dr/out",
    # 2.7c: live monitoring: who sees the menu, cut for each person inside; who manages it is checked inside (test_2_7c_pages.py)
    "GET /api/live", "GET /api/live/clusters", "GET /api/live/cluster", "GET /api/live/vms", "GET /api/live/vm", "POST /api/live/vm/now", "GET /api/live/backups", "GET /api/live/history",
    "POST /api/live/alerts/{alert_id}/seen", "GET /api/admin/live", "PUT /api/admin/live", "PUT /api/admin/live/own/{component_id}", "POST /api/admin/live/read", "POST /api/admin/live/hycu",
    "DELETE /api/admin/live/hycu/{component_id}",
    "GET /api/storage", "GET /api/storage/vms", "GET /api/backups",  # 2.3c: Storage, Backup and replication, cut for each person inside
    "GET /api/business", "POST /api/business/requests",  # 2.3c: the Business view, for the members of the business group (checked inside)
    "POST /api/lint",  # 2.3c: Check what people paste, as they type
    # 2.7a: the clusters of NKP, cut for each person inside; who may press Read now is checked inside (test_2_7a_nkp.py)
    "GET /api/kubernetes", "GET /api/kubernetes/one", "POST /api/kubernetes/read",
    # 2.7b: what a person may change in NKP, and with the images, is checked inside, by the RBAC settings of the cluster and of the registry
    "GET /api/kubernetes/choices", "GET /api/kubernetes/found", "POST /api/kubernetes/look", "GET /api/kubernetes/changes", "POST /api/kubernetes/changes", "GET /api/kubernetes/changes/{change_id}",
    "POST /api/kubernetes/changes/{change_id}/{what}", "GET /api/kubernetes/changes/{change_id}/runbook",
    "GET /api/library/images", "POST /api/library/images/check", "POST /api/library/images/load", "POST /api/library/images/stop", "POST /api/library/images/copy",
    "POST /api/library/images/delete", "POST /api/library/images/account",
    # 2.4a, Security: the Map and Protections cut for each person inside; Sources and changes and Read now for admins and the Security right
    "GET /api/security/map", "GET /api/security/find", "GET /api/security/protections", "GET /api/security/policies/{policy_id}",
    "GET /api/security/sources", "POST /api/security/sources/{source_id}/read",
    # 2.4c: Kubernetes clusters in Security (admins and the Security right, checked inside); kubeconfigs and My clouds, each person's own
    "POST /api/security/k8s/test", "POST /api/security/k8s", "DELETE /api/security/k8s/{source_id}",
    "POST /api/secrets/kubeconfig", "PUT /api/secrets/{secret_id}/kubeconfig", "POST /api/secrets/{secret_id}/kubeconfig/get",
    "GET /api/my-clouds", "POST /api/my-clouds", "PUT /api/my-clouds/{cloud_id}", "DELETE /api/my-clouds/{cloud_id}", "POST /api/my-clouds/{cloud_id}/share",
    "POST /api/my-clouds/{cloud_id}/ask",
    "GET /api/map/k8s",  # 2.4d: inside a Kubernetes cluster of the map; the nodes for admins and the Security right, the namespaces cut by team (checked inside)
}
MANAGERS = {  # people in a group with the Manager right, whether they are admins or users
    "PUT /api/projects/{project_id}/critical", "PUT /api/projects/{project_id}/firm", "POST /api/due-requests/{request_id}/approve",
    "POST /api/due-requests/{request_id}/refuse",
}


def every_route(routes=None):
    for r in APP.routes if routes is None else routes:
        if isinstance(r, APIRoute):
            for m in r.methods - {"HEAD"}:
                yield f"{m} {r.path}", r
        elif getattr(r, "original_router", None) is not None:
            yield from every_route(r.original_router.routes)


ROUTES = dict(every_route())
API = {k: r for k, r in ROUTES.items() if " /api" in k}


def needs(route, what, seen=None):
    return any(d.call is what or needs(d, what) for d in (route.dependant if hasattr(route, "dependant") else route).dependencies)


def fill(path):
    for name in ("task_id", "name", "job_id", "account_id", "server_id", "secret_id", "request_id", "cert_id", "subnet_id", "model_id", "env_id", "form_id", "dir_id", "component_id", "team_id", "ask_id", "project_id", "link_id", "file_id", "policy_id", "source_id", "cloud_id", "change_id", "alert_id"):
        path = path.replace("{%s}" % name, "0" * 16)
    return path.replace("{ip}", "10.0.0.1").replace("{part}", "cert")


def test_there_are_routes():
    assert len(API) > 50


def test_every_address_is_in_one_list():
    from itfactory.routes import workflows
    admins = {k for k, r in API.items() if needs(r, core.admin)}
    managers = {k for k, r in API.items() if needs(r, workflows.manager)}
    maints = {k for k, r in API.items() if needs(r, core.maint)}  # 2.3: the Maintenance view
    assert managers == MANAGERS
    assert {k.split(" ")[1].split("/")[2] for k in maints} == {"updates", "addons", "flows-settings", "replication", "db", "maintenance", "maint-admins", "local-accounts", "ha", "logs", "break-glass", "keys", "readonly", "pitr", "red"}  # ha, logs: 2.3b; break-glass: 2.3c; keys, readonly: 2.4b; pitr: 2.5f; red: 2.6d
    assert set(API) - admins - managers - maints - OPEN == USERS


def test_maintenance_addresses_refuse_admins_and_users(admin, user):
    for name, route in API.items():
        if needs(route, core.maint):
            method, path = name.split(" ")
            for b in (admin, user):
                r = b.request(method, fill(path), json={} if method != "GET" else None)
                assert r.status_code == 403 and r.json().get("maint") is False, (name, r.status_code, r.text[:200])


@pytest.mark.parametrize("name", sorted(set(API) - OPEN))
def test_nothing_without_signing_in(anyone, name):
    method, path = name.split(" ")
    assert anyone.request(method, fill(path), json={} if method != "GET" else None).status_code == 401


def test_admin_addresses_refuse_users(user):
    for name, route in API.items():
        if needs(route, core.admin):
            method, path = name.split(" ")
            r = user.request(method, fill(path), json={} if method != "GET" else None)
            assert r.status_code == 403, (name, r.status_code, r.text[:200])


def test_a_user_cannot_change_the_emergency_password(user):
    assert user.put("/api/emergency", json={"password": "x" * 20}).status_code == 403


def test_what_a_user_sees_holds_no_settings(user):
    s = user.state()
    assert s["role"] == "User" and s["map"] == {} and "web" not in s and "db" not in s and "emergency" not in s and s["people"] == []
    assert s["dirs"] == [{"id": "d" * 16, "name": "lab.test", "type": "Active Directory", "on": True}]
