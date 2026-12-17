"""2.3c: Check what people paste: each kind, the secrets, the route, and the server's own check of an automation step."""

import pytest
from itfactory import lint


def errors(kind, text):
    return [(p["line"], p["msg"]) for p in lint.check(kind, text)["problems"] if p["level"] == "error"]


def test_json_is_strict():
    assert lint.check("json", '{"a": 1, "b": [true, null]}')["ok"]
    assert errors("json", '{"name": "a",\n "vlan": 120,\n "name": "b"}') == [(3, 'The name "name" is twice in the same object: the second would win without a word.')]
    assert errors("json", '{"a": 1,}')[0][1] in ("A comma is left before } or ]: remove it.", "A name must be in double quotes. Or a comma is left before } or ].")
    assert errors("json", '{"a": 1\n "b": 2}') == [(2, "A comma is missing between two values.")]
    assert errors("json", '{"a": NaN}') == [(1, "NaN is not JSON: write a number, or null.")]
    r = lint.check("json", "{“a”: 1}")
    assert not r["ok"] and r["fixed"] == '{"a": 1}'


def test_yaml_safe_load_tabs_duplicates_and_aliases():
    assert lint.check("yaml", "a: 1\nb:\n  - x\n")["ok"]
    r = lint.check("yaml", "a: 1\nb:\n\t- x\n")
    assert not r["ok"] and r["problems"][0]["line"] == 3 and r["fixed"] == "a: 1\nb:\n  - x\n"
    assert errors("yaml", "a: 1\na: 2\n") == [(2, "The key a is twice here: the second would win without a word.")]
    assert errors("yaml", "a: !!python/object/apply:os.system ['id']\n")[0][1].startswith("A tag")
    bomb = "a: &a [x, x]\n" + "".join(f"b{i}: &b{i} [*{'a' if i == 0 else 'b' + str(i - 1)}, *{'a' if i == 0 else 'b' + str(i - 1)}]\n" for i in range(30))
    assert "aliases" in errors("yaml", bomb)[0][1]
    assert errors("yaml", "a: b: c\n")[0][1].startswith("A colon here starts a new mapping")


def test_cloud_init_with_its_schema():
    good = "#cloud-config\npackages: [git]\nwrite_files:\n  - path: /etc/motd\n    permissions: '0644'\n    content: hello\nusers:\n  - default\n  - name: sysadmin\n    ssh_authorized_keys:\n      - ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAILDOhqNdENIXDhYj4o61wuVa0E/OWLdVSPEiCU5TbAsL sysadmin\n"
    assert lint.check("cloud-init", good) == {"kind": "cloud-init", "ok": True, "problems": [], "more": 0, "fixed": ""}
    bad = "#cloud-config\nwrite_files:\n  - path: /etc/x\n    permissions: 0644\npackage: [git]\npower_state:\n  mode: restart\n"
    e = errors("cloud-init", bad)
    assert (4, "write_files[0].permissions must be a text, not a whole number. Write it in quotes, such as '0644': without them YAML reads 0644 as the number 420.") in e
    assert (5, "package is not a cloud-init key. Did you mean packages?") in e
    assert any(line == 7 and "power_state.mode must be one of: poweroff, reboot, halt" in m for line, m in e)
    r = lint.check("cloud-init", "packages: [git]\n")
    assert not r["ok"] and r["fixed"] == "#cloud-config\npackages: [git]\n"
    assert errors("cloud-init", "#cloud-config\nwrite_files:\n  - content: x\n") == [(3, "write_files[0] needs path.")]
    # the sample of the handover: the schema is right, and the one error is its lab password in clear
    import pathlib
    sample = pathlib.Path(__file__).parent.parent / "deploy" / "cloud-init" / "it-factory-server.yaml"
    r = lint.check("cloud-init", sample.read_text())
    assert [p["msg"].split(".")[0] for p in r["problems"] if p["level"] == "error"] == ["A password or a secret in clear, for plain_text_passwd"], r["problems"]


def test_shell_is_read_never_run(tmp_path):
    marker = tmp_path / "ran"
    r = lint.check("shell", f"#!/bin/bash\ntouch {marker}\nif true; then\n  echo hi\n")
    assert not r["ok"] and r["problems"][0]["line"] == 5 and "ends too early" in r["problems"][0]["msg"]
    assert lint.check("shell", f"#!/bin/bash\ntouch {marker}\n")["ok"] and not marker.exists()
    r = lint.check("shell", '#!/bin/bash\nrm -rf $DIR/*\n')
    assert r["ok"] and r["problems"][0]["level"] == "warning" and "SC2115" in r["problems"][0]["msg"]  # ShellCheck, shipped as a wheel


def test_unattend_and_kickstart():
    head = '<?xml version="1.0"?>\n<unattend xmlns="urn:schemas-microsoft-com:unattend">\n'
    comp = '<component name="Microsoft-Windows-Shell-Setup" processorArchitecture="amd64" publicKeyToken="31bf3856ad364e35" language="neutral" versionScope="nonSxS">'
    ok = head + f'<settings pass="specialize">{comp}<ComputerName>*</ComputerName></component></settings>\n<settings pass="oobeSystem">{comp}</component></settings>\n</unattend>\n'
    assert lint.check("unattend", ok)["ok"], lint.check("unattend", ok)["problems"]
    pw = head + f'<settings pass="oobeSystem">{comp}<UserAccounts><AdministratorPassword>\n<Value>UABAAHMA</Value><PlainText>false</PlainText></AdministratorPassword></UserAccounts></component></settings>\n</unattend>'
    assert errors("unattend", pw) == [(4, "A password in AdministratorPassword: base64 there is not encryption. Use a placeholder filled from the vault.")]
    assert "DOCTYPE" in errors("unattend", '<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><unattend/>')[0][1]
    assert "Not well-formed XML" in errors("unattend", "<unattend><settings></unattend>")[0][1]
    assert lint.check("unattend", head.replace("oobe", "") + '<settings pass="oobe"/></unattend>')["problems"][0]["msg"].startswith('"oobe" is not a pass. Did you mean oobeSystem?')
    ks = "lang en_US.UTF-8\nrootpw --iscrypted $6$abc$def\n%packages\n@core\n%end\n%post\necho done\n%end\n"
    assert lint.check("kickstart", ks)["ok"]
    assert errors("kickstart", "rootpw Secret123\n%packages\n@core\n") == [(1, "A password in clear for rootpw. Use --iscrypted with a hash, --lock and an SSH key, or a placeholder filled from the vault."),
                                                                         (2, "%packages is not closed with %end.")]


@pytest.mark.parametrize("text", [
    '{"password": "Nutanix/4u"}', "password: Nutanix/4u", "export DB_PASSWORD=Nutanix/4u", "curl -u admin:Nutanix/4u https://pc:9440",
    "Authorization: Basic YWRtaW46TnV0YW5peC80dQ==", "-----BEGIN OPENSSH PRIVATE KEY-----", "token: glpat-AbCdEfGhIjKlMnOpQrStUv",
    "url: https://admin:Nutanix4u@pc.lab:9440/api",
])
def test_secrets_are_refused(text):
    assert [p for p in lint.secrets(text) if p["level"] == "error"]


@pytest.mark.parametrize("text", [
    '{"password": "{{ pw }}"}', "password: ${DB_PASSWORD}", 'password: "<the password>"', "lock_passwd: true", "ssh_pwauth: false",
    "password_length: 16", "token_url: https://sso/token", 'secret: "{var.pc_password}"', "password: '****'",
])
def test_placeholders_are_not_secrets(text):
    assert [p for p in lint.secrets(text) if p["level"] == "error"] == []


def test_a_password_hash_is_a_warning():
    r = lint.check("yaml", "passwd: $6$rounds=4096$saltsalt$hash\n")
    assert r["ok"] and r["problems"][0]["level"] == "warning" and "hash" in r["problems"][0]["msg"]


def test_the_route_and_the_server_check_of_a_step(admin, user, anyone):
    assert anyone.post("/api/lint", json={"kind": "json", "text": "{}"}).status_code == 401
    r = user.post("/api/lint", json={"kind": "auto", "text": "#cloud-config\npackage: [git]\n"})
    assert r.status_code == 200 and r.json()["kind"] == "cloud-init" and not r.json()["ok"]
    assert user.post("/api/lint", json={"kind": "auto", "text": "x" * (lint.MOST + 1)}).status_code == 400
    step = {"how": "http", "name": "Create", "base": "https://pc.lab.test:9440", "auth": "basic", "method": "POST", "path": "/api/nutanix/v3/subnets",
            "body": '{\n  "name": "{{name}}",\n  "vlan": {{vlan}},\n  "name": "x"\n}'}
    form = {"name": "Subnet", "fields": [{"id": "name", "kind": "text", "label": "Name"}, {"id": "vlan", "kind": "number", "label": "VLAN"}],
            "auto": {"on": True, "when": "team", "steps": [step]}}
    r = admin.post("/api/demand-forms", json=form)
    assert r.status_code == 400 and r.json()["error"] == 'Step 1 (Create), body is not valid JSON: line 4, column 3: The name "name" is twice in the same object: the second would win without a word.'
    step["body"] = '{\n  "name": "{{name}}",\n  "vlan": {{vlan}},\n  "password": "Nutanix/4u"\n}'
    r = admin.post("/api/demand-forms", json=form)
    assert r.status_code == 400 and r.json()["error"].startswith("Step 1 (Create), body, line 4: A password or a secret in clear, for password.")
    step["body"] = '{\n  "name": "{{name}}",\n  "vlan": {{vlan}}\n}'
    step["headers"] = [{"k": "X-Api-Key", "v": "abcdef0123456789"}]
    assert "header X-Api-Key" in admin.post("/api/demand-forms", json=form).json()["error"]
    step["headers"] = []
    assert admin.post("/api/demand-forms", json=form).status_code == 200


def test_the_password_of_the_vault_account_in_a_body(admin):
    """2.3c: {{vault.password}}, for a sample that had a password in its body: shown masked, never typed in the form."""
    acc = admin.post("/api/accounts", json={"name": "svc-new-user", "passwords": {"": "Vault-Passw0rd-1"}}).json()["id"]
    fields = [{"id": "login", "kind": "text", "label": "Login"}]
    step = {"how": "http", "name": "Create the user", "base": "https://pc.lab.test:9440", "auth": "none", "method": "POST", "path": "/api/users",
            "body": '{"login": "{{login}}", "password": "{{vault.password}}"}'}
    r = admin.post("/api/demand-forms/automation/preview", json={"fields": fields, "auto": {"on": True, "steps": [step]}, "answers": {"login": "ann"}})
    assert r.status_code == 400 and "with a vault account to sign in" in r.json()["error"]
    step |= {"auth": "basic", "acc": acc}
    r = admin.post("/api/demand-forms/automation/preview", json={"fields": fields, "auto": {"on": True, "steps": [step]}, "answers": {"login": "ann"}})
    assert r.status_code == 200, r.text
    text = r.json()["calls"][0]["text"]
    assert '"login": "ann"' in text and "Vault-Passw0rd-1" not in text and '"password": "' in text
    step["path"] = "/api/users/{{vault.password}}"
    assert "only {{vault.password}}, in a body or a header" in admin.post("/api/demand-forms/automation/preview", json={"fields": fields, "auto": {"on": True, "steps": [step]}, "answers": {}}).json()["error"]


def test_a_placeholder_filled_for_the_check_is_not_a_secret():
    """The browser checks a body with each {{placeholder}} as 1 and spaces, so that columns stay in place."""
    assert [p for p in lint.secrets('{"admin_password": "1                 "}') if p["level"] == "error"] == []
