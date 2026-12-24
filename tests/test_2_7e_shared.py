"""2.7e: the Software library in one folder that every server mounts (LIBRARY_SHARED=yes): a file is where each server looks."""

import hashlib
import io

import pytest
from conftest import sql
from test_2_6g_library import PART, files, folder, send  # noqa: F401

from itfactory import config, db, library, tasks
from itfactory.tables import LibraryFile

pytestmark = pytest.mark.usefixtures("folder")
DATA = b"a file of the library " * 400


def on(admin) -> str:
    with db.session() as s:
        return library.there(s.query(LibraryFile).one())


def test_each_server_keeps_its_own_files_until_the_folder_is_shared(admin, monkeypatch):
    send(admin, DATA)
    monkeypatch.setattr(tasks, "me", lambda: "itf-02")  # the same database, seen from the second server
    assert on(admin) == "It is on the server it-factory-1." or on(admin).startswith("It is on the server ")
    monkeypatch.setattr(config, "LIBRARY_SHARED", True)
    assert on(admin) == "", "the same folder on both: the file is there"
    (f,) = files(admin)
    with db.session() as s:
        p = library.path(s.query(LibraryFile).one())
    p.rename(p.with_suffix(".away"))
    assert on(admin).startswith("Its bytes are not in the shared folder of the library, as itf-02 sees it: is the folder mounted on this server?")
    p.with_suffix(".away").rename(p)
    with db.session() as s:  # any server removes its bytes
        library.remove(s, s.get(LibraryFile, f["id"]))
        s.commit()
    assert not p.exists() and files(admin) == []


def test_an_upload_begun_on_one_server_goes_on_on_another(admin, monkeypatch):
    form = {"product": "oracle", "version": "19c", "name": "p36866578_190000_Linux-x86-64.zip", "size": len(DATA), "sha": hashlib.sha256(DATA).hexdigest(), "kind": "Release update"}
    r = admin.post("/api/library/files", json={"form": form}).json()
    part = lambda i: admin.post(f"/api/library/files/{r['id']}/parts/{i}", files={"part": ("part", io.BytesIO(DATA[i * PART:(i + 1) * PART]))})  # noqa: E731
    assert part(0).status_code == 200 and r["parts"] > 1
    monkeypatch.setattr(tasks, "me", lambda: "itf-02")
    assert part(1).status_code == 409 and "This upload is on the server" in part(1).json()["error"]
    monkeypatch.setattr(config, "LIBRARY_SHARED", True)
    again = admin.post("/api/library/files", json={"form": form}).json()
    assert again["id"] == r["id"] and 0 in again["have"], "the same upload, found from the other server"
    for i in range(1, r["parts"]):
        assert part(i).status_code == 200
    assert admin.post(f"/api/library/files/{r['id']}/done").status_code == 200 and files(admin)[0]["state"] == "kept"
    assert sql("SELECT count(*) FROM library_file")[0][0] == 1
