"""2.5g: the files of the interface, and the answers of the API, as small as a browser takes them.

- **A file whose name carries the hash of its content** (app-K3J2QX7M.js, p-Network-9XQ1ABCD.js: frontend/build.mjs) never changes: the browser keeps
  it for a year and asks nothing more. After an update the page names other files.
- **Every text file is compressed once** (gzip), kept in memory, and sent so to a browser that takes it; the others get an ETag, and "not changed" (304).
- **The answers of the API to a reading** (GET, JSON, more than 1 KB) are compressed too. A change (POST, PUT, DELETE) never is: showing a password is
  one of them, and a compressed answer must not hold a secret beside words that the asker chose.

Until 2.5f every file went whole at each visit: app.js was 3.4 MB.
"""

import asyncio
import gzip
import hashlib
import mimetypes
import pathlib
import re

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import Response

HASHED = re.compile(r"-[0-9A-Z]{8}\.(js|css)$")  # esbuild's [hash]
TEXT = (".js", ".css", ".html", ".svg", ".json", ".txt", ".map")
YEAR = "public, max-age=31536000, immutable"
SMALL, BIG = 1024, 64 * 1024
_kept: dict[str, tuple[int, int, bytes, bytes | None, str]] = {}  # name -> (changed, size, content, compressed, etag)


def _load(folder: pathlib.Path, name: str):
    """A file of the folder (never one outside it), read again only when it changed."""
    if not name or name.startswith("/") or "\\" in name or ".." in name.split("/") or any(p.startswith(".") for p in name.split("/")):
        return None
    f = folder / name
    try:
        st = f.stat()
    except OSError:
        return None
    if not f.is_file() or folder.resolve() not in f.resolve().parents:
        return None
    key = str(f)
    had = _kept.get(key)
    if had and had[:2] == (st.st_mtime_ns, st.st_size):
        return had
    data = f.read_bytes()
    small = gzip.compress(data, 9, mtime=0) if name.endswith(TEXT) and len(data) >= SMALL else None
    _kept[key] = (st.st_mtime_ns, st.st_size, data, small if small and len(small) < len(data) else None, '"' + hashlib.blake2b(data, digest_size=12).hexdigest() + '"')
    return _kept[key]


def answer(folder: pathlib.Path, name: str, headers: Headers, cache: str = "") -> Response:
    """One file of the interface."""
    got = _load(folder, name)
    if got is None:
        return Response('{"error":"Nothing here."}', 404, media_type="application/json")
    _, _, data, small, etag = got
    out = {"Cache-Control": cache or (YEAR if HASHED.search(name) else "no-cache"), "ETag": etag, "Vary": "Accept-Encoding"}
    if etag in [x.strip().removeprefix("W/") for x in headers.get("if-none-match", "").split(",")]:
        return Response(status_code=304, headers=out)
    kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
    if name.endswith(".js"):
        kind = "text/javascript"  # a module is refused under any other name
    if small is not None and "gzip" in headers.get("accept-encoding", ""):
        return Response(small, media_type=kind, headers=out | {"Content-Encoding": "gzip"})
    return Response(data, media_type=kind, headers=out)


class ApiGzip:
    """The JSON answers to GET /api/..., compressed when they are more than 1 KB and the browser takes gzip."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        """ASGI: the answer is held until its end, then sent compressed or as it is."""
        if scope["type"] != "http" or scope["method"] != "GET" or not scope["path"].startswith("/api/") or "gzip" not in Headers(scope=scope).get("accept-encoding", ""):
            return await self.app(scope, receive, send)
        start, parts, plain = None, [], False

        async def hold(message):
            nonlocal start, plain
            if message["type"] == "http.response.start":
                start = message
                h = Headers(raw=message["headers"])
                plain = not h.get("content-type", "").startswith("application/json") or "content-encoding" in h
                if plain:
                    await send(message)
                return
            if plain or message["type"] != "http.response.body":
                return await send(message)
            parts.append(message.get("body", b""))
            if message.get("more_body"):
                return
            body = b"".join(parts)
            h = MutableHeaders(raw=list(start["headers"]))
            if len(body) >= SMALL:
                body = gzip.compress(body, 5) if len(body) < BIG else await asyncio.to_thread(gzip.compress, body, 3)  # 2.6a: a big one away from the loop
                h["Content-Encoding"] = "gzip"
                h.add_vary_header("Accept-Encoding")
            h["Content-Length"] = str(len(body))
            await send({**start, "headers": h.raw})
            await send({"type": "http.response.body", "body": body})
        await self.app(scope, receive, hold)
