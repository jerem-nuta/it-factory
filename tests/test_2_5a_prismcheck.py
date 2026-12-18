"""2.5a: the read-only check of the addresses IT operations uses (python -m itfactory prism-check)."""

import fakepc
from itfactory import prismcheck


def test_the_check_reads_and_says_no_name(admin, monkeypatch):
    w = fakepc.Prisms().install(monkeypatch)
    fakepc.lab(admin)
    w.calls.clear()
    lines = []
    prismcheck.main(lines.append)
    text = "\n".join(lines)
    assert not w.calls, "nothing is written"
    assert lines[0] == "Prism Central 1 of 2" and lines[-1] == "End of the check: nothing was changed."
    assert "  version of networking: v4.2" in lines
    assert "  Subnets: 200, 6 there; alone: 200, ETag yes; its VM cards: 200" in lines, text
    assert "ipConfig[].ipv4.ipSubnet.ip.value" in text and "subnetType=VLAN" in text and "state=MONITOR" in text
    assert "spec.$objectType=microseg.v4.config.ApplicationRuleSpec" in text
    for secret in ("anna", "prod-web", "10.68", "Passw0rd", "svc-itf", "pp-web", "rp-web", "app-crm", "Payroll"):
        assert secret not in text, secret


def test_the_check_says_what_does_not_answer(admin, monkeypatch):
    w = fakepc.Prisms().install(monkeypatch)
    fakepc.lab(admin)
    w.down.add(fakepc.P1)
    w.refuse.append("/api/microseg/")
    lines = []
    prismcheck.main(lines.append)
    text = "\n".join(lines)
    assert "  Not read: It does not answer." in lines
    assert "  Security policies: 403, 0 there" in text


def test_the_check_runs_as_one_paste(admin):
    """As the test guide asks on 2.4e: the file given to python through the keyboard of the container."""
    import pathlib
    import subprocess
    import sys

    from itfactory import db
    from itfactory.tables import Element
    acc = admin.post("/api/accounts", json={"name": "svc-itf-read", "desc": "Reads Prism", "passwords": {"": "Read-Passw0rd-7"}}).json()["id"]
    with db.session() as s:
        s.add(Element(name="pc-anna", kind="Prism Central", meta={"prism": {"url": "https://127.0.0.1:9440", "acc": acc, "env": ""}}))
        s.commit()
    r = subprocess.run([sys.executable, "-"], input=pathlib.Path(prismcheck.__file__).read_text(), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines() == ["Prism Central 1 of 1", "  Not read: Refused. Look at this Prism Central in Components: its last reading says why.", "End of the check: nothing was changed."]
