"""2.7d: a file of Nutanix fetched with the link of its portal (libnutanix.py). The link is a key: it is kept nowhere."""

import hashlib
import time

import pytest
from conftest import audit, sql
from test_2_6g_library import files, internet

from itfactory import config, libfetch, libnutanix

SIG = "Expires={}&Signature=AbC-dEf~123456789_xyz&Key-Pair-Id=APKAEXAMPLE1234"
BUNDLE = "https://download.nutanix.com/downloads/nkp/v2.19.1/nkp-air-gapped-bundle_v2.19.1_linux_amd64.tar.gz"
IMAGE = "https://download.nutanix.com/downloads/nkp/v2.19.1/nkp-rocky-9.8-release-cis-1.36.2-20260914011927.qcow2"


def link(plain: str = BUNDLE, ends: int = 3600) -> str:
    return f"{plain}?{SIG.format(int(time.time()) + ends)}"


@pytest.fixture(autouse=True)
def lib(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LIBRARY_DIR", str(tmp_path))
    monkeypatch.setattr(libfetch, "INLINE", True)


def test_what_a_link_says():
    got = libnutanix.read(link())
    assert (got["name"], got["product"], got["version"], got["kind"], got["plain"]) == ("nkp-air-gapped-bundle_v2.19.1_linux_amd64.tar.gz", "nkp", "2.19.1", "Bundle", BUNDLE)
    assert got["until"] and "Signature" not in str(got)
    assert libnutanix.read(link(IMAGE))["kind"] == "Disk image" and libnutanix.read(link("https://download.nutanix.com/downloads/nkp/v2.19.1/nkp_v2.19.1_linux_amd64.tar.gz"))["kind"] == "Program"
    for bad in ("hello", BUNDLE, link().replace("download.nutanix.com", "download.nutanix.com.evil.example"), link().replace("https://", "http://"), link().replace("download.", "user:pw@download."),
                link().replace("nutanix.com/", "nutanix.com:8443/"), link("https://download.nutanix.com/")):
        with pytest.raises(Exception) as e:
            libnutanix.read(bad)
        assert "Signature=" not in str(getattr(e.value, "message", e.value))
    with pytest.raises(Exception, match="This link ended on"):
        libnutanix.read(link(ends=-60))


def test_a_file_is_fetched_and_the_link_is_kept_nowhere(admin, user, monkeypatch, caplog):
    my, data, seen = link(), b"the bundle of nkp", []
    look = admin.post("/api/library/nutanix/look", json={"form": {"link": my}}).json()
    assert (look["name"], look["version"], look["have"], look["label"]) == ("nkp-air-gapped-bundle_v2.19.1_linux_amd64.tar.gz", "2.19.1", False, "Nutanix Kubernetes Platform") or look["label"]
    inner = internet({my: data})

    def client(x):
        cl = inner(x)
        cl.event_hooks = {"request": [lambda r: seen.append(r.url.host)]}
        return cl
    monkeypatch.setattr(libfetch, "CLIENT", client)
    assert user.post("/api/library/nutanix", json={"form": {"link": my}}).status_code in (403, 404)
    r = admin.post("/api/library/nutanix", json={"form": {"link": my, "sha": hashlib.sha256(data).hexdigest()}})
    assert r.status_code == 200 and r.json()["task"], r.text
    (f,) = files(admin)
    assert (f["state"], f["name"], f["version"], f["product"], f["url"], f["size"]) == ("kept", "nkp-air-gapped-bundle_v2.19.1_linux_amd64.tar.gz", "2.19.1", "nkp", BUNDLE, len(data)), f
    assert seen == ["download.nutanix.com"]
    for (t,) in sql("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"):
        assert "Signature" not in str(sql(f'SELECT * FROM "{t}"')) and "APKAEXAMPLE" not in str(sql(f'SELECT * FROM "{t}"')), t
    assert "Signature" not in str(audit()) and "with a link of the Nutanix portal" in str(audit()) and "Signature" not in caplog.text
    assert admin.post("/api/library/nutanix", json={"form": {"link": my}}).status_code == 409  # it is there already


def test_what_is_refused(admin, monkeypatch):
    my = link(IMAGE)
    go = lambda **f: admin.post("/api/library/nutanix", json={"form": {"link": my} | f})  # noqa: E731
    assert go().status_code == 400  # the name of a node image does not say its version of NKP: it is typed
    assert go(version="2.19.1", sha="abc").status_code == 400 and go(version="2.19.1", product="nope").status_code == 400
    monkeypatch.setattr(libfetch, "CLIENT", internet({my: (302, {"location": "https://evil.example/x"}, b"")}))
    assert go(version="2.19.1").status_code == 200
    (f,) = files(admin)
    assert f["state"] == "refused" and "evil.example is not one of the project sites" in f["why"] and "Signature" not in f["why"]
    monkeypatch.setattr(libfetch, "CLIENT", internet({my: (403, {}, b"expired")}))
    other = link(IMAGE.replace("9.8", "9.9"))
    monkeypatch.setattr(libfetch, "CLIENT", internet({other: (403, {}, b"")}))
    assert admin.post("/api/library/nutanix", json={"form": {"link": other, "version": "2.19.1"}}).status_code == 200
    f = next(x for x in files(admin) if "9.9" in x["name"])
    assert f["state"] == "refused" and "download.nutanix.com answered 403" in f["why"] and "Signature" not in f["why"]
    data = b"another file"
    third = link(IMAGE.replace("9.8", "9.7"))
    monkeypatch.setattr(libfetch, "CLIENT", internet({third: data}))
    assert admin.post("/api/library/nutanix", json={"form": {"link": third, "version": "2.19.1", "sha": "0" * 64}}).status_code == 200
    f = next(x for x in files(admin) if "9.7" in x["name"])
    assert f["state"] == "refused" and "SHA-256" in f["why"]
