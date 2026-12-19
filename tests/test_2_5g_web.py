"""2.5g: the files of the interface are compressed once and kept by the browser; what a reading of the API answers is compressed too.

Until 2.5f the whole interface (3.4 MB) went at each visit, and /api/state went as it is."""

import gzip
import os

from starlette.datastructures import Headers

from itfactory import webfiles

GZ, NO = Headers({"accept-encoding": "gzip, deflate, br"}), Headers({})


def test_a_file_named_by_its_hash_is_kept_for_a_year(tmp_path):
    text = b"export const page = 'Network';\n" * 400
    (tmp_path / "p-Network-9XQ1ABCD.js").write_bytes(text)
    (tmp_path / "app.css").write_bytes(b"body{margin:0}" * 200)
    r = webfiles.answer(tmp_path, "p-Network-9XQ1ABCD.js", GZ)
    assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=31536000, immutable" and r.headers["content-type"].startswith("text/javascript")
    assert r.headers["content-encoding"] == "gzip" and gzip.decompress(r.body) == text and len(r.body) * 10 < len(text) and r.headers["vary"] == "Accept-Encoding"
    plain = webfiles.answer(tmp_path, "p-Network-9XQ1ABCD.js", NO)
    assert plain.body == text and "content-encoding" not in plain.headers
    css = webfiles.answer(tmp_path, "app.css", GZ)
    assert css.headers["cache-control"] == "no-cache" and css.headers["etag"]  # its name stays: asked again each time, answered "not changed"
    again = webfiles.answer(tmp_path, "app.css", Headers({"if-none-match": css.headers["etag"]}))
    assert again.status_code == 304 and again.body == b""


def test_a_file_that_changed_is_read_again(tmp_path):
    f = tmp_path / "index.html"
    f.write_text("<title>one</title>")
    one = webfiles.answer(tmp_path, "index.html", NO)
    f.write_text("<title>two, longer</title>")
    os.utime(f, ns=(1, 1))
    two = webfiles.answer(tmp_path, "index.html", Headers({"if-none-match": one.headers["etag"]}))
    assert two.status_code == 200 and b"two" in two.body and two.headers["etag"] != one.headers["etag"]


def test_nothing_outside_the_folder(tmp_path):
    (tmp_path / "static").mkdir()
    (tmp_path / "master.key").write_text("secret")
    (tmp_path / "static" / ".env").write_text("secret")
    (tmp_path / "static" / "sub").mkdir()
    os.symlink(tmp_path / "master.key", tmp_path / "static" / "link.js")
    for name in ("../master.key", "sub/../../master.key", "/etc/passwd", ".env", "sub", "", "link.js", "..\\master.key", "nothing.js"):
        assert webfiles.answer(tmp_path / "static", name, GZ).status_code == 404, name


def test_the_page_and_its_files(anyone):
    r = anyone.get("/")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-cache" and "<div id=\"app\">" in r.text
    assert anyone.get("/", headers={"If-None-Match": r.headers["etag"]}).status_code == 304
    assert anyone.get("/static/app.css").headers["content-encoding"] == "gzip"
    assert anyone.get("/static/../master.key").status_code == 404 and anyone.get("/static/nothing.js").status_code == 404
    assert r.headers["x-content-type-options"] == "nosniff" and "script-src 'self'" in r.headers["content-security-policy"]


def test_a_reading_of_the_api_is_compressed_a_change_never(admin):
    r = admin.get("/api/state")
    assert r.status_code == 200 and r.headers["content-encoding"] == "gzip" and r.headers["cache-control"] == "no-store" and r.json()["role"] == "Admin"
    whole = admin.get("/api/state", headers={"Accept-Encoding": "identity"})
    assert "content-encoding" not in whole.headers and whole.json().keys() == r.json().keys()
    assert int(r.headers["content-length"]) * 2 < int(whole.headers["content-length"])
    small = admin.get("/api/public")
    assert "content-encoding" not in small.headers or len(small.content) >= 1024
    made = admin.post("/api/teams", json={"name": "Network", "groups": ["dddddddddddddddd|Network"]})
    assert made.status_code == 200 and "content-encoding" not in made.headers  # a change: its answer may hold a secret (a password shown, a key made)
