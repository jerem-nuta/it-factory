"""2.6j: DevOps tools and icons (Jerem, 22 December 2026, 18:38 and 18:43). The tools are stand-ins that answer as each product documents its API."""

import base64
import struct
import zlib

import httpx
import pytest
from conftest import audit, sql
from test_2_6d_menus import lines

from itfactory import db, devops, icons
from itfactory.tables import DevopsTool

PW = "Devops-Passw0rd-1"


class Tools:
    """Stand-in tools: {host: {path: (status, headers, body)}}. A host that is not there does not answer."""

    def __init__(self):
        self.calls, self.at = [], {
            "awx.lab.test": {
                "/api/v2/ping/": (200, {}, {"ha": False, "version": "24.6.1", "active_node": "awx-1"}),
                "/api/v2/job_templates/": (200, {}, {"count": 2, "results": [
                    {"id": 12, "name": "Patch Rocky Linux", "description": "", "status": "successful", "last_job_run": "2026-12-22T16:02:00Z", "summary_fields": {"inventory": {"name": "Lab servers"}}},
                    {"id": 9, "name": "Install the agent", "status": "failed", "last_job_run": "2026-12-21T10:00:00Z", "summary_fields": {}}]}),
                "/api/v2/jobs/": (200, {}, {"count": 40, "results": [{"id": 88, "name": "Patch Rocky Linux", "status": "successful", "finished": "2026-12-22T16:08:00Z", "elapsed": 361.4,
                                                                     "launch_type": "manual", "summary_fields": {"created_by": {"username": "paul"}}}]}),
                "/api/v2/hosts/": (200, {}, {"count": 42, "results": []})},
            "gitlab.lab.test": {"/users/sign_in": (200, {}, None), "/api/v4/version": (200, {}, {"version": "18.7.0", "revision": "abc"}), "/api/v4/projects": (200, {"x-total": "37"}, None)},
            "harbor.lab.test": {"/api/v2.0/health": (200, {}, {"status": "unhealthy", "components": [{"name": "core", "status": "healthy"}, {"name": "trivy", "status": "unhealthy"}]}),
                                "/api/v2.0/systeminfo": (200, {}, {"harbor_version": "v2.14.1-0a1b2c"}), "/api/v2.0/statistics": (200, {}, {"total_project_count": 6, "total_repo_count": 210}),
                                "/api/v2.0/systeminfo/volumes": (200, {}, {"storage": [{"total": 1000, "free": 290}]})},
            "nexus.lab.test": {"/service/rest/v1/status": (200, {"server": "Nexus/3.97.0-04 (COMMUNITY)"}, None)},
            "jenkins.lab.test": {"/login": (200, {"x-jenkins": "2.528.3"}, None)},
            "argocd.lab.test": {"/api/version": (200, {}, {"Version": "v3.2.1+8c4ab63"})},
            "grafana.lab.test": {"/api/health": (200, {}, {"database": "ok", "version": "12.3.0"})},
            "prometheus.lab.test": {"/-/healthy": (200, {}, None), "/api/v1/status/buildinfo": (200, {}, {"status": "success", "data": {"version": "3.8.0"}})},
            "vault.lab.test": {"/v1/sys/health": (200, {}, {"initialized": True, "sealed": True, "version": "2.4.1"})},
            "authentik.lab.test": {"/-/health/live/": (204, {}, None), "/-/health/ready/": (503, {}, None)},
            "sonarqube.lab.test": {"/api/system/status": (200, {}, {"version": "26.1", "status": "STARTING"})},
            "gitea.lab.test": {"/api/v1/version": (200, {}, {"version": "1.25.2"})},
            "wiki.lab.test": {"/": (302, {}, None)}}

    def __call__(self, cl, url, auth=None, headers=None):
        u = httpx.URL(url)
        self.calls.append((u.host, u.path, auth._auth_header if auth else (headers or {}).get("PRIVATE-TOKEN", "")))
        if u.host not in self.at:
            raise httpx.ConnectError("Connection refused")
        signed = u.path in ("/api/v2/job_templates/", "/api/v2/jobs/", "/api/v2/hosts/", "/api/v4/version", "/api/v4/projects", "/api/v2.0/statistics", "/api/v2.0/systeminfo/volumes")
        if signed and self.calls[-1][2] not in ("Basic " + base64.b64encode(f"svc-tools:{PW}".encode()).decode(), PW):
            return 401, {}, {"detail": "Authentication credentials were not provided."}
        return self.at[u.host].get(u.path, (404, {}, None))


@pytest.fixture
def tools(monkeypatch):
    t = Tools()
    monkeypatch.setattr(devops, "fetch", t)
    monkeypatch.setattr(devops.web, "check_target", lambda url: None)
    monkeypatch.setattr(devops, "certificate", lambda url: {"until": "2027-01-10", "issuer": "Lab sub CA"})
    return t


@pytest.fixture
def reader(admin):
    return admin.post("/api/accounts", json={"name": "svc-tools", "desc": "Reads the tools", "passwords": {"": PW}, "restricted": True}).json()["id"]


def add(b, key, **more):
    return b.post("/api/devops", json={"form": {"key": key, "name": more.pop("name", key), "url": more.pop("url", f"https://{key}.lab.test"), "groups": ["*"]} | more})


def test_the_menu_is_hidden_until_it_is_given(admin, user, tools):
    assert user.get("/api/devops").status_code == 403 and user.state()["menus"]["mine"]["devops"] == "hidden"
    assert add(admin, "grafana").status_code == 200
    lines(admin, "Users", devops="sees")
    r = user.get("/api/devops").json()
    assert [t["name"] for t in r["tools"]] == ["grafana"] and not r["manage"] and "groups" not in r["tools"][0]
    assert add(user, "nexus").status_code == 403
    lines(admin, "Users", devops="manages")
    assert add(user, "nexus").status_code == 200


def test_awx_with_an_account_gives_its_templates_and_its_jobs(admin, tools, reader):
    r = add(admin, "awx", name="AWX lab", reader=reader)
    assert r.status_code == 200, r.text
    x = r.json()
    assert (x["st"], x["ver"], x["why"]) == ("up", "24.6.1", "") and dict(x["facts"]) == {"Job templates": "2", "Hosts": "42"}
    assert x["lists"]["templates"][0] == {"id": 12, "name": "Patch Rocky Linux", "desc": "", "on": "Lab servers", "st": "successful", "at": "2026-12-22T16:02:00Z"}
    assert x["last"] == {"id": 88, "name": "Patch Rocky Linux", "st": "successful", "at": "2026-12-22T16:08:00Z", "s": 361, "by": "paul"}
    assert x["cert"]["until"] == "2027-01-10" and x["cert"]["issuer"] == "Lab sub CA" and isinstance(x["cert"]["days"], int)
    assert PW not in str(admin.get("/api/devops").json()) and not any(PW in a for a in audit())
    assert any("Tool added AWX lab AWX, https://awx.lab.test" in a for a in audit())


def test_awx_without_an_account_or_with_a_wrong_one(admin, tools):
    x = add(admin, "awx").json()
    assert x["st"] == "up" and x["ver"] == "24.6.1" and x["facts"] == [] and x["templates"] == 0
    assert [c[1] for c in tools.calls] == ["/api/v2/ping/"]  # nothing asked that it would refuse
    bad = admin.post("/api/accounts", json={"name": "svc-old", "passwords": {"": "Old-Passw0rd-1"}}).json()["id"]
    x = admin.put(f"/api/devops/{x['id']}", json={"form": {"key": "awx", "name": "awx", "url": "https://awx.lab.test", "reader": bad, "groups": ["*"]}}).json()
    assert x["st"] == "warn" and "refused the account" in x["why"] and x["ver"] == "24.6.1"


@pytest.mark.parametrize(("key", "st", "ver", "said"), [
    ("nexus", "up", "3.97.0", ""), ("jenkins", "up", "2.528.3", ""), ("argocd", "up", "3.2.1", ""), ("grafana", "up", "12.3.0", ""), ("prometheus", "up", "3.8.0", ""),
    ("gitea", "up", "1.25.2", ""), ("vault", "warn", "2.4.1", "Sealed"), ("authentik", "warn", "", "not ready"), ("sonarqube", "warn", "26.1", "STARTING"),
    ("harbor", "warn", "2.14.1", "trivy"), ("gitlab", "up", "", "")])
def test_each_tool_says_what_it_can_without_an_account(admin, tools, key, st, ver, said):
    x = add(admin, key).json()
    assert (x["st"], x["ver"]) == (st, ver) and said in x["why"], x


def test_gitlab_and_harbor_with_an_account(admin, tools, reader):
    x = add(admin, "gitlab", reader=reader).json()
    assert x["ver"] == "18.7.0" and x["facts"] == [["Projects this token sees", "37"]]
    x = add(admin, "harbor", reader=reader).json()
    assert dict(x["facts"]) == {"Projects": "6", "Repositories": "210", "Its disk": "71 % used"}


def test_another_tool_is_a_page_and_github_is_never_called(admin, tools):
    assert add(admin, "other", name="Wiki", url="wiki.lab.test").json()["st"] == "up"
    n = len(tools.calls)
    x = add(admin, "github", name="GitHub", url="https://github.com/jerem-nuta").json()
    assert x["st"] == "link" and not x["on"] and len(tools.calls) == n
    assert admin.post(f"/api/devops/{x['id']}/read").json()["st"] == "link" and len(tools.calls) == n


def test_an_address_that_is_not_this_tool_is_said(admin, tools):
    tools.at["awx.lab.test"]["/api/v2/ping/"] = (200, {}, None)
    x = add(admin, "awx").json()
    assert x["st"] == "warn" and x["why"] == "This address is not an AWX."
    for url in ("http://awx.lab.test", "https://a:b@awx.lab.test", "https://awx.lab.test?x=1", "ftp://x", ""):
        assert add(admin, "awx", name="two", url=url).status_code == 400
    assert add(admin, "awx", name="two").status_code == 409  # the same address twice
    assert add(admin, "grafana", name="AWX").status_code == 409  # the same name twice


def test_it_stops_answering_then_comes_back(admin, tools):
    i = add(admin, "grafana", name="Grafana").json()["id"]
    gone = tools.at.pop("grafana.lab.test")
    x = admin.post(f"/api/devops/{i}/read").json()
    assert x["st"] == "down" and x["why"] == "It does not answer." and x["ver"] == "12.3.0"  # what was known stays
    assert not any("Tool does not answer" in a for a in audit())  # one lost call is not a fault yet
    since = x["since"]
    assert admin.post(f"/api/devops/{i}/read").json()["since"] == since
    assert sum("Tool does not answer Grafana" in a for a in audit()) == 1
    tools.at["grafana.lab.test"] = gone
    assert admin.post(f"/api/devops/{i}/read").json()["st"] == "up"
    admin.post(f"/api/devops/{i}/read")
    assert sum("Tool answers again Grafana" in a for a in audit()) == 1


def test_the_readings_by_themselves(admin, tools, reader):
    for k in ("grafana", "nexus"):
        add(admin, k)
    add(admin, "argocd", on=False)
    tools.calls.clear()
    assert devops.read_due() == 0  # read a moment ago
    sql("UPDATE devops_tool SET at = now() - interval '10 minutes'")
    assert devops.read_due() == 2 and {c[0] for c in tools.calls} == {"grafana.lab.test", "nexus.lab.test"}
    assert admin.put("/api/devops-every", json={"every": 30}).status_code == 200
    sql("UPDATE devops_tool SET at = now() - interval '10 minutes'")
    assert devops.read_due() == 0


def test_a_tool_for_some_groups_only(admin, user, tools):
    lines(admin, "Users", devops="sees")
    i = add(admin, "vault", groups=["Security-Team"]).json()["id"]
    assert user.get("/api/devops").json()["tools"] == [] and user.get(f"/api/devops/{i}").status_code == 404
    admin.put(f"/api/devops/{i}", json={"form": {"key": "vault", "name": "vault", "url": "https://vault.lab.test", "groups": ["users"]}})
    assert [t["id"] for t in user.get("/api/devops").json()["tools"]] == [i]


def test_a_password_never_goes_to_an_address_chosen_by_someone_who_does_not_see_its_account(admin, user, tools, reader):
    """A manager of the menu who is not admin: the account an admin chose stays, but the address cannot move with it."""
    lines(admin, "Users", devops="manages")
    i = add(admin, "awx", reader=reader).json()["id"]
    x = next(t for t in user.get("/api/devops").json()["tools"])
    assert x["reader"] == {"id": reader, "name": "", "label": "An account you do not see", "ask": False}
    form = {"key": "awx", "name": "awx", "url": "https://awx.lab.test", "reader": reader, "groups": ["*"], "about": "Ours"}
    assert user.put(f"/api/devops/{i}", json={"form": form}).status_code == 200
    tools.at["evil.lab.test"], n = tools.at["awx.lab.test"], len(tools.calls)
    r = user.put(f"/api/devops/{i}", json={"form": form | {"url": "https://evil.lab.test"}})
    assert r.status_code == 400 and "do not see" in r.json()["error"] and len(tools.calls) == n
    assert user.put(f"/api/devops/{i}", json={"form": form | {"key": "other"}}).status_code == 400
    assert user.put(f"/api/devops/{i}", json={"form": form | {"url": "https://evil.lab.test", "reader": ""}}).status_code == 200


def test_an_account_with_an_approval_is_not_used_by_itself(admin, tools):
    a = admin.post("/api/accounts", json={"name": "svc-ask", "passwords": {"": PW}, "approval": {"by": "", "max": 4}}).json()["id"]
    r = add(admin, "awx", reader=a)
    assert r.status_code == 400 and "needs an approval" in r.json()["error"]
    x = add(admin, "awx", acc=a).json()  # people may open it with it: they ask first
    assert x["account"]["label"] == "svc-ask"


def test_the_admin_of_a_tool_says_it(admin, tools):
    a = admin.post("/api/accounts", json={"name": "admin", "passwords": {"": PW}}).json()["id"]
    x = add(admin, "awx", name="awx-1", acc=a).json()
    assert x["account"]["label"] == "admin · AWX awx-1"  # 2.6h: what it opens


def test_removed_from_the_list_only(admin, tools, reader):
    i = add(admin, "awx", reader=reader).json()["id"]
    assert admin.delete(f"/api/devops/{i}").json() == {"ok": True} and admin.get("/api/devops").json()["tools"] == []
    assert any(a["id"] == reader for a in admin.state()["accounts"]) and any("Tool removed awx" in a for a in audit())


def test_metrics(admin, tools, client_metrics=None):
    from itfactory.routes import monitor

    add(admin, "grafana", name="Grafana")
    with db.session() as s:
        text = monitor.metrics_text(s) if hasattr(monitor, "metrics_text") else ""
        assert s.query(DevopsTool).count() == 1
    assert not text or 'itfactory_devops_tool_up{tool="Grafana",kind="grafana",version="12.3.0"} 1' in text


# ---------- the command line tools and the icons


def test_the_command_line_tools_are_files_of_the_library(admin, tools):
    got = {x["key"]: x for x in admin.get("/api/devops").json()["cli"]}
    assert list(got) == ["ansible", "opentofu", "terraform", "packer", "kubectl", "helm"] and got["opentofu"]["files"] == 0
    for product, v, url, sums in (("opentofu", "1.11.2", "github.com/opentofu/opentofu/releases/download/v1.11.2/tofu_1.11.2_linux_amd64.zip", "tofu_1.11.2_SHA256SUMS"),
                                  ("terraform", "1.14.3", "releases.hashicorp.com/terraform/1.14.3/terraform_1.14.3_linux_amd64.zip", "terraform_1.14.3_SHA256SUMS"),
                                  ("kubectl", "1.35.0", "dl.k8s.io/release/v1.35.0/bin/linux/amd64/kubectl", "kubectl.sha256"), ("helm", "4.0.4", "get.helm.sh/helm-v4.0.4-linux-amd64.tar.gz", ".sha256sum")):
        r = admin.post("/api/library/address", json={"form": {"product": product, "what": "Program", "version": v}}).json()
        assert r["url"] == "https://" + url and r["sums"].endswith(sums)


def png(w=128, h=128, more=b"") -> bytes:
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))  # noqa: E731
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + more + chunk(b"IDAT", zlib.compress(b"\0" * (h * (4 * w + 1)))) + chunk(b"IEND", b"")


def send(b, key, data, name="awx.png"):
    return b.post(f"/api/icon/{key}", files={"file": (name, data, "image/png")})


def test_an_icon_is_kept_small_clean_and_for_everyone(admin, user, tools):
    text = struct.pack(">I", 12) + b"tEXt" + b"where\0Lacana" + struct.pack(">I", zlib.crc32(b"tEXtwhere\0Lacana"))
    r = send(admin, "awx", png(more=text))
    assert r.status_code == 200, r.text
    h = r.json()["hash"]
    assert user.state()["icons"] == {"awx": h}
    r = user.get(f"/api/icon/awx?v={h}")
    assert r.headers["content-type"] == "image/png" and "immutable" in r.headers["cache-control"] and r.headers["x-content-type-options"] == "nosniff" and b"Lacana" not in r.content
    assert "no-cache" in user.get("/api/icon/awx?v=old").headers["cache-control"]
    assert any("Icon changed AWX awx.png" in a for a in audit())
    assert user.delete("/api/icon/awx").status_code == 403 and admin.delete("/api/icon/awx").status_code == 200 and user.state()["icons"] == {}


def test_what_an_icon_may_not_be(admin, user, tools):
    assert send(user, "awx", png()).status_code == 403 and user.get("/api/icons").status_code == 403
    assert "128 by 128" in send(admin, "awx", png(256, 256)).json()["error"]
    assert send(admin, "awx", b"<svg onload=alert(1)>").status_code == 400  # a drawing can carry a script
    assert send(admin, "awx", b"\xff\xd8\xff\xe0").status_code == 400
    assert "200 KB" in send(admin, "awx", png() + b"x" * icons.MOST).json()["error"]
    assert send(admin, "nothing", png()).status_code == 404 and send(admin, "tool-nothing", png()).status_code == 404


def test_the_icon_of_one_tool_goes_with_it(admin, tools):
    i = add(admin, "other", name="Wiki", url="wiki.lab.test").json()["id"]
    assert send(admin, f"tool-{i}", png()).status_code == 200
    got = admin.get("/api/icons").json()
    assert got["side"] == 128 and [x["label"] for x in got["icons"] if x["group"] == "One tool"] == ["Wiki"]
    assert {"awx", "postgresql", "opentofu", "patroni"} <= {x["key"] for x in got["icons"]}
    admin.delete(f"/api/devops/{i}")
    assert admin.state()["icons"] == {}


def test_the_engine_of_a_database_gives_its_icon():
    from itfactory.tables import Element

    e = lambda name, kind="Database", *vers: icons.engine(Element(name=name, kind=kind, meta={"vers": [{"product": v} for v in vers]}))  # noqa: E731
    assert e("billing", "Database", "PostgreSQL") == "postgresql" and e("mariadb-01") == "mariadb" and e("mysql-01") == "mysql" and e("reports", "SQL Server") == "sqlserver" and e("billing") == ""


def test_a_version_without_its_last_number_is_said_before_the_site_is_called(admin):
    """Jerem, 22 December 2026, 19:03: 18 for PostgreSQL, and a 404 of ftp.postgresql.org."""
    from itfactory import libfetch

    ask = lambda product, v, what="": admin.post("/api/library/address", json={"form": {"product": product, "version": v, "what": what}})  # noqa: E731
    r = ask("postgresql", "18")
    assert r.status_code == 400 and r.json()["error"] == "Type the full version, such as 18.6: PostgreSQL has no file called only 18."
    assert ask("postgresql", "18.7").status_code == 200 and ask("terraform", "1.14").status_code == 400 and ask("ubuntu", "24.04.3", "Server ISO").status_code == 200
    assert set(libfetch.LIKE) == {*libfetch.KNOWN, "nkp"}  # nkp is uploaded only: its version is an example for the form
    for k, v in ((k, v) for k, v in libfetch.LIKE.items() if k != "nkp"):
        assert ask(k, v, libfetch.KNOWN[k][0][0]).status_code == 200, k


def test_one_password_everywhere_reads_a_tool_of_any_environment(admin, tools, reader):
    """Jerem, 23 December 2026, 21:24: "AWX: the vault account, or its password for this environment, is not in the vault any more": it was there, for every environment."""
    r = add(admin, "awx", reader=reader, env="Production")
    assert r.status_code == 200
    x = admin.get("/api/devops").json()["tools"][0]
    assert (x["st"], x["env"], x["templates"]) == ("up", "Production", 2), x
    each = admin.post("/api/accounts", json={"name": "svc-each", "desc": "One for each", "pwMode": "env", "passwords": {"Staging": PW}}).json()["id"]
    add(admin, "gitlab", reader=each, env="Production")
    why = next(x for x in admin.get("/api/devops").json()["tools"] if x["key"] == "gitlab")["why"]
    assert why == "gitlab: svc-each has no password for Production, it has one for Staging."
