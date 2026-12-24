"""2.7e: a file brought to the server with scp is taken from the inbox of the library (libinbox.py)."""

import hashlib
import os
import shutil
import time

import pytest
from conftest import audit
from test_2_6g_library import files, folder  # noqa: F401

from itfactory import libinbox, library

DATA = b"an installer brought with scp " * 300
NAME = "LINUX.X64_193000_db_home.zip"


@pytest.fixture
def inbox(folder, monkeypatch):  # noqa: F811
    monkeypatch.setattr(library, "INLINE", True)
    d = libinbox.folder()
    yield d
    shutil.rmtree(d, ignore_errors=True)


def drop(d, name=NAME, data=DATA, age=120):
    p = d / name
    p.write_bytes(data)
    os.utime(p, (time.time() - age, time.time() - age))
    return p


def test_a_file_of_the_inbox_is_taken_with_its_sha(admin, user, inbox):
    p = drop(inbox)
    drop(inbox, "still coming.iso")
    drop(inbox, "p6880880_190000_Linux-x86-64.zip", age=2)
    (inbox / ".hidden").write_text("x")
    os.symlink("/etc/passwd", inbox / "link.zip")
    assert user.get("/api/library/inbox").status_code in (403, 404)
    rows = {r["name"]: r for r in admin.get("/api/library/inbox").json()["rows"]}
    assert set(rows) == {NAME, "still coming.iso", "p6880880_190000_Linux-x86-64.zip"}, "no hidden file, no link"
    assert (rows[NAME]["product"], rows[NAME]["kind"], rows[NAME]["why"], rows[NAME]["size"]) == ("oracle", "Installer", "", len(DATA))
    assert "refused" in rows["still coming.iso"]["why"] and "still being copied" in rows["p6880880_190000_Linux-x86-64.zip"]["why"]
    form = {"name": NAME, "product": "oracle", "version": "19c", "kind": "Installer", "sha": hashlib.sha256(DATA).hexdigest()}
    take = lambda b=admin, **f: b.post("/api/library/inbox", json={"form": form | f})  # noqa: E731
    assert take(user).status_code in (403, 404) and take(name="../../etc/passwd").status_code == 400 and take(name="link.zip").status_code == 404
    assert take(name="p6880880_190000_Linux-x86-64.zip").status_code == 409 and take(sha="").status_code == 400 and p.exists(), "nothing moved yet"
    r = take()
    assert r.status_code == 200 and r.json()["task"], r.text
    (f,) = files(admin)
    assert (f["name"], f["state"], f["size"], f["way"]) == (NAME, "kept", len(DATA), "inbox") and not p.exists()
    assert any("Library file taken from the inbox" in a for a in audit()) and any("Library file kept" in a for a in audit())
    assert NAME not in {r["name"] for r in admin.get("/api/library/inbox").json()["rows"]}


def test_a_wrong_sha_keeps_nothing(admin, inbox):
    p = drop(inbox)
    r = admin.post("/api/library/inbox", json={"form": {"name": NAME, "product": "oracle", "version": "19c", "kind": "Installer", "sha": "0" * 64}})
    assert r.status_code == 200
    assert [f["state"] for f in files(admin)] in ([], ["refused"]) and not p.exists(), "as for an upload: removed, and said"
    assert any("Library file refused" in a for a in audit())


def test_a_sha_pasted_in_the_field_of_the_patch_goes_to_its_own(admin, folder, monkeypatch):  # noqa: F811
    """Jerem, 24 December 2026, 14:05: "This patch is too long, or has a character that is refused: D668002664D9399CF61EB03C0D1E3687121FC890"."""
    from test_2_6g_library import send

    monkeypatch.setattr(library, "INLINE", True)
    sha = hashlib.sha256(DATA).hexdigest()
    r = send(admin, DATA, name="LINUX.X64_193000_grid_home.zip", sha=" ", product="oraclegrid", kind="Installer", patch=sha.upper())
    assert r.status_code == 200, r.text
    (f,) = files(admin)
    assert (f["state"], f["patch"], f["sha"]) == ("kept", "", sha)
    other = send(admin, DATA + b"x", name="p6880880_190000_Linux-x86-64.zip", product="oracle", kind="OPatch", patch="f" * 64, ok=400)
    assert "holds a SHA-256, and it is not the one of the field SHA-256" in other.json()["error"]
    long = send(admin, DATA + b"y", name="p6880881_190000_Linux-x86-64.zip", product="oracle", kind="OPatch", patch="Z" * 61, ok=400)
    assert long.json()["error"].endswith("A patch number is a number, such as 36866578.")


def test_a_file_of_my_oracle_support_is_known_by_its_name():
    """2.7e: My Oracle Support gives no download script any more (its new portal, December 2025): its files come with a browser, then scp.
    Their name says what they are; the patch 6880880 is OPatch, whatever the release."""
    from itfactory import library

    assert library.guess("p6880880_190000_Linux-x86-64.zip") == {"product": "oracle", "version": "19c", "kind": "OPatch", "platform": "Linux x86-64", "patch": "6880880"}
    assert library.guess("p6880880_230000_Linux-x86-64.zip")["kind"] == "OPatch"
    assert library.guess("p37957391_190000_Linux-x86-64.zip") | {"version": ""} == {"product": "oracle", "version": "", "kind": "Release update", "platform": "Linux x86-64", "patch": "37957391"}
    assert "OPatch" in library.PRODUCTS["oracle"]["kinds"] and "OPatch" in library.PRODUCTS["oraclegrid"]["kinds"]
