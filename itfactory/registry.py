"""2.7b: the container registry inside IT Factory (samples 1 to 5 of demo-2.7b).

Jerem, 23 December 2026, 12:22: "Could we use the internal registry for nkp ? Dark site or just to keep things on the registry ?"; 12:24: "But I
thought to add this fonction to our repository"; 12:26: "We need also a docker hub account to be used".

The program is **zot** (Apache 2.0), a service of its own beside IT Factory (the profile "registry", scripts/setup-registry.sh): an update of the pages
does not stop it. IT Factory writes its files in config.REGISTRY_CONF: config.json (who may do what), htpasswd, the certificate of IT Factory, the
account of Docker Hub. zot reads each again as it changes, without a restart (tried on 2.1.24). Its accounts:

- registry-pull only reads: the nodes of the clusters;
- registry-push writes: IT Factory only, never shown;
- team-<folder>: one for each directory group that uploads: it writes in its folder and reads the rest;
- load-<...>: made for one load of NKP and removed at its end, because the program nkp takes its password on its command line.

Another registry (Harbor) is an address, a project and two accounts of the vault. Docker Hub is asked only for the folders of the setting: never for
the folder of a team, or somebody else's image of the same name could come in.
"""

import json
import os
import pathlib
import re
import secrets
import shutil
import threading
import time

import bcrypt
import httpx
from cryptography import x509
from sqlalchemy import select

from . import config, crypto, db, menus, web
from .core import Ctx, Stop, get_setting, put_setting, record, secret_setting
from .net import Refused
from .tables import Account, AccountPassword, SecSource, now

KEY, KEPT, SEEN = "registry", "registrynkp", "registryimages"  # the setting (its secret: the passwords); the NKP versions loaded; the images counted last
PUSH, PULL = "registry-push", "registry-pull"
HUB = "https://registry-1.docker.io"
HUB_TOKEN = "https://auth.docker.io/token?service=registry.docker.io&scope=repository:library/alpine:pull"  # noqa: S105  an address
DEFAULTS = {
    "others": [],
    "rbac": [],
    "hub": {"user": "", "registry": False, "clusters": False, "server": False, "at": "", "ok": False},
    "folders": ["library", "mesosphere", "nutanix"],
}
FOLDER = re.compile(r"^[a-z0-9]([a-z0-9-]{0,38}[a-z0-9])?$")
IMAGE = re.compile(r"^[a-z0-9]+(?:[._/-]+[a-z0-9]+)*$")
TAG = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
ACCEPT = ", ".join(
    [
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.docker.distribution.manifest.v2+json",
    ]
)
MOST = 3000  # images listed
_lock = threading.Lock()


def setting(s) -> dict:
    """The setting, without its passwords."""
    got = get_setting(s, KEY, {}) or {}
    return DEFAULTS | got | {"hub": DEFAULTS["hub"] | (got.get("hub") or {})}


def _keys(s) -> dict:
    """The passwords: {account: password, "hub": token}. Sealed with the setting."""
    try:
        return json.loads(secret_setting(s, KEY) or "{}")
    except ValueError:
        return {}


def save(s, st: dict, keys: dict | None = None) -> None:
    """Keep the setting, and its passwords when they change."""
    put_setting(s, KEY, st, secret=json.dumps(keys) if keys is not None else None)


def address() -> str:
    """The address of the registry, as a node or a person types it."""
    return f"{config.HOST}:{config.REGISTRY_PORT}"


def on() -> bool:
    """Whether the service of this server is set up: its folder is there, and IT Factory may write in it."""
    return os.access(config.REGISTRY_CONF, os.W_OK) and os.path.exists(os.path.join(config.REGISTRY_CONF, "on"))


# ---------- its files


def ca_pem(s) -> str:
    """The certificates a node or a program needs to trust IT Factory: the CAs above its certificate, or itself when it signed itself."""
    pem = (get_setting(s, "tls") or {}).get("cert", "")
    chain = x509.load_pem_x509_certificates(pem.encode()) if pem else []
    if not chain:
        raise Refused("IT Factory has no HTTPS certificate yet: open Administration, General settings.")
    known = chain[1:]
    cas = web.published_cas(s)
    if cas.strip():
        known = known + x509.load_pem_x509_certificates(cas.encode())
    at, out = chain[0], []
    while at.issuer != at.subject and len(out) < 6:
        up = next((k for k in known if k.subject == at.issuer and _signed(at, k)), None)
        if up is None:
            break
        out.append(up)
        at = up
    if not out:
        if chain[0].issuer != chain[0].subject:
            raise Refused("The CA of the certificate of IT Factory is not known: publish it in Certificates first.")
        out = [chain[0]]
    from .pki import pem as text

    return "".join(text(k) for k in out)


def _signed(x, by) -> bool:
    try:
        x.verify_directly_issued_by(by)
        return True
    except Exception:  # noqa: BLE001  any reason: this is not the one that signed it
        return False


def conf(st: dict, extra: tuple[str, ...] = ()) -> dict:
    """The settings of zot: HTTPS, who may do what in which folder, and Docker Hub when it is asked for."""
    every, read = ["read", "create", "update", "delete"], ["read"]
    teams = {r["folder"]: f"team-{r['folder']}" for r in st["rbac"] if r.get("folder") and r["folder"] != "*"}
    boss, look = [PUSH, *extra], [PULL, *sorted(teams.values())]
    repos = {
        f"{f}/**": {"policies": [{"users": [*boss, t], "actions": every}, {"users": [x for x in look if x != t], "actions": read}], "defaultPolicy": []}
        for f, t in sorted(teams.items())
    }
    repos["**"] = {"policies": [{"users": boss, "actions": every}, {"users": look, "actions": read}], "defaultPolicy": []}
    out = {
        "distSpecVersion": "1.1.1",
        "storage": {"rootDirectory": "/registry", "dedupe": True, "gc": True, "gcDelay": "2h", "gcInterval": "24h"},
        "http": {
            "address": "0.0.0.0",  # noqa: S104  in its container
            "port": "5443",
            "realm": "it-factory",
            "compat": ["docker2s2"],
            "tls": {"cert": "/conf/cert.pem", "key": "/conf/key.pem"},  # noqa: S104  in its container
            "auth": {"htpasswd": {"path": "/conf/htpasswd"}},
            "accessControl": {"repositories": repos},
        },
        "log": {"level": "warn"},
    }
    if st["hub"]["registry"] and st["hub"]["user"]:
        out["extensions"] = {
            "sync": {
                "enable": True,
                "credentialsFile": "/conf/hub.json",
                "registries": [
                    {
                        "urls": [HUB],
                        "onDemand": True,
                        "tlsVerify": True,
                        "maxRetries": 2,
                        "retryDelay": "20s",
                        "content": [{"prefix": f"{f}/**"} for f in st["folders"] if f not in teams],
                    }
                ],
            }
        }
    return out


def _put(name: str, text: str) -> bool:
    """One file of the registry, whole at once. Gives whether it changed."""
    p = pathlib.Path(config.REGISTRY_CONF) / name
    if p.is_file() and p.read_text() == text:
        return False
    tmp = p.with_name(name + ".part")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.replace(tmp, p)
    return True


def _hashes(keys: dict[str, str]) -> str:
    """Htpasswd. The passwords are 32 random characters, so a short hash is enough, and a node that asks 300 images is answered fast. One that is right is kept."""
    p, was = pathlib.Path(config.REGISTRY_CONF) / "htpasswd", {}
    if p.is_file():
        was = dict(x.split(":", 1) for x in p.read_text().splitlines() if ":" in x)
    out = []
    for u, pw in sorted(keys.items()):
        h = was.get(u, "")
        if not h or not bcrypt.checkpw(pw.encode(), h.encode()):
            h = bcrypt.hashpw(pw.encode(), bcrypt.gensalt(5, prefix=b"2a")).decode()
        out.append(f"{u}:{h}")
    return "\n".join(out) + "\n"


def write(s, extra: dict[str, str] | None = None) -> bool:
    """Bring the files of the registry in step with the setting. Makes the passwords that are missing. Gives whether something changed."""
    if not on():
        return False
    st, keys = setting(s), _keys(s)
    want = {PUSH, PULL} | {f"team-{r['folder']}" for r in st["rbac"] if r.get("folder") and r["folder"] != "*"}
    new = {k: v for k, v in keys.items() if k in want or k == "hub"} | {k: secrets.token_urlsafe(24) for k in want if k not in keys}
    if new != keys:
        save(s, st, new)
    extra = extra or {}
    tls = get_setting(s, "tls") or {}
    with _lock:
        if not tls.get("cert"):
            return False
        ch = [
            _put("cert.pem", tls["cert"]),
            _put("key.pem", secret_setting(s, "tls")),
            _put("htpasswd", _hashes({k: v for k, v in (new | extra).items() if k != "hub"})),
            _put("hub.json", json.dumps({"registry-1.docker.io": {"username": st["hub"]["user"], "password": new.get("hub", "")}} if st["hub"]["registry"] else {})),
            _put("config.json", json.dumps(conf(st, tuple(sorted(extra))), indent=1)),
        ]
    return any(ch)


_busy: set[str] = set()  # the accounts of the loads that run in this process


class once:  # noqa: N801  used as a function: with once(...) as (user, password)
    """An account that writes, for one load: made, then removed."""

    def __enter__(self) -> tuple[str, str]:
        self.user, pw = f"load-{secrets.token_hex(4)}", secrets.token_urlsafe(24)
        _busy.add(self.user)
        with db.session() as s:
            write(s, {self.user: pw})
            s.commit()
        time.sleep(WAIT)  # zot reads its files again
        return self.user, pw

    def __exit__(self, *a):
        _busy.discard(self.user)
        with db.session() as s:
            write(s)
            s.commit()


WAIT = 3.0


def tick() -> None:
    """Each minute: a renewed certificate, or a setting changed on another server, reaches the registry. Not during a load, whose account would go."""
    if not on() or _busy:
        return
    with db.session() as s:
        write(s)
        s.commit()


# ---------- the calls


class Registry:
    """One registry over its API (v2), with one account. base: its project in a Harbor."""

    def __init__(self, url: str, user: str, password: str, cas: str, base: str = ""):
        self.url, self.auth, self.cas, self.base = url.rstrip("/"), (user, password), cas, base.strip("/")
        self.bearer: dict[str, str] = {}

    def name(self, image: str) -> str:
        """The image with the project before it."""
        return f"{self.base}/{image}" if self.base else image

    def call(self, method: str, path: str, **kw) -> httpx.Response:
        """One call. A registry that gives tokens (Harbor) is asked for one."""
        headers = {"Accept": ACCEPT} | kw.pop("headers", {})
        try:
            r = http(self, method, self.url + path, headers, self.auth, **kw)
            if r.status_code == 401 and r.headers.get("www-authenticate", "").lower().startswith("bearer "):
                token = self._token(r.headers["www-authenticate"])
                r = http(self, method, self.url + path, headers | {"Authorization": f"Bearer {token}"}, None, **kw)
        except httpx.HTTPError as e:
            raise Refused(f"The registry {self.url.removeprefix('https://')}: {web.why(e)}") from None
        if r.status_code == 401:
            raise Refused(f"The registry {self.url.removeprefix('https://')} refused the account {self.auth[0]}.")
        return r

    def _token(self, said: str) -> str:
        """A token, asked where the registry says, only on its own host."""
        got = dict(re.findall(r'(\w+)="([^"]*)"', said))
        realm = got.get("realm", "")
        if httpx.URL(realm).host != httpx.URL(self.url).host or not realm.startswith("https://"):
            raise Refused("This registry sends to another server for its sign-in: that is refused.")
        r = http(self, "GET", realm, {}, self.auth, params={k: v for k, v in got.items() if k in ("service", "scope")})
        return str((r.json() if r.status_code == 200 else {}).get("token") or "")

    def has(self, image: str, tag: str) -> bool:
        """Whether this image is there."""
        return self.call("HEAD", f"/v2/{self.name(image)}/manifests/{tag}").status_code == 200

    def images(self) -> list[str]:
        """Every image of the registry."""
        out, last = [], ""
        while len(out) < MOST:
            r = self.call("GET", f"/v2/_catalog?n=500{'&last=' + last if last else ''}")
            got = (r.json().get("repositories") or []) if r.status_code == 200 else []
            fresh = [x for x in got if x not in out[-500:]]
            out += fresh
            if len(got) < 500 or not fresh:
                break
            last = got[-1]
        return out

    def tags(self, image: str) -> list[str]:
        """The tags of an image."""
        r = self.call("GET", f"/v2/{self.name(image)}/tags/list")
        return [str(t) for t in (r.json().get("tags") or [])] if r.status_code == 200 else []

    def size(self, image: str, tag: str) -> int:
        """The bytes of an image: its layers and its configuration, for one platform."""
        r = self.call("GET", f"/v2/{self.name(image)}/manifests/{tag}")
        d = r.json() if r.status_code == 200 else {}
        if d.get("manifests"):
            one = next((m for m in d["manifests"] if (m.get("platform") or {}).get("architecture") == "amd64"), d["manifests"][0])
            r = self.call("GET", f"/v2/{self.name(image)}/manifests/{one['digest']}")
            d = r.json() if r.status_code == 200 else {}
        return int((d.get("config") or {}).get("size") or 0) + sum(int(x.get("size") or 0) for x in d.get("layers") or [])

    def delete(self, image: str, tag: str) -> bool:
        """Remove a tag. The bytes go with the next cleaning of the registry, when nothing else holds them."""
        return self.call("DELETE", f"/v2/{self.name(image)}/manifests/{tag}").status_code in (200, 202, 404)

    def works(self) -> str:
        """A small image written, read and removed. Empty when all is right, else why not."""
        name, blob = self.name("it-factory/check"), b"{}"
        import hashlib

        d = "sha256:" + hashlib.sha256(blob).hexdigest()
        r = self.call("POST", f"/v2/{name}/blobs/uploads/")
        if r.status_code != 202:
            return "It does not take an image from this account." if r.status_code == 403 else f"It answered {r.status_code} to an image."
        to = httpx.URL(self.url).join(r.headers["location"])
        if to.host != httpx.URL(self.url).host:
            return "It sends the images to another server: that is refused."
        r = self.call("PUT", str(to).removeprefix(self.url) + ("&" if to.query else "?") + f"digest={d}", content=blob, headers={"Content-Type": "application/octet-stream"})
        if r.status_code != 201:
            return f"It answered {r.status_code} to an image."
        m = {
            "schemaVersion": 2,
            "mediaType": "application/vnd.oci.image.manifest.v1+json",
            "config": {"mediaType": "application/vnd.oci.image.config.v1+json", "digest": d, "size": len(blob)},
            "layers": [],
        }
        r = self.call("PUT", f"/v2/{name}/manifests/check", content=json.dumps(m).encode(), headers={"Content-Type": m["mediaType"]})
        if r.status_code != 201 or not self.has("it-factory/check", "check"):
            return "The image written could not be read again."
        self.delete("it-factory/check", "check")
        return ""


def http(r: Registry, method: str, url: str, headers: dict, auth, **kw) -> httpx.Response:
    """One HTTPS call to a registry. The tests replace it."""
    with web.client(r.cas, timeout=30) as c:
        return c.request(method, url, headers=headers, auth=auth, **kw)


def own(s, write_: bool = False) -> Registry:
    """The registry of IT Factory, with the account that reads, or the one that writes."""
    if not on():
        raise Refused("The registry is off: Administration, Software library turns it on.")
    k = _keys(s)
    if PULL not in k:
        write(s)
        k = _keys(s)
    who = PUSH if write_ else PULL
    return Registry(f"https://{address()}", who, k.get(who, ""), ca_pem(s))


def _vault(s, acc: str) -> tuple[str, str]:
    a = s.get(Account, acc)
    row = s.get(AccountPassword, (a.id, "")) if a else None
    if row is None:
        raise Refused("The account of this registry is not in the vault any more, or it has no password.")
    return a.name, crypto.box().unseal(row.secret, f"account password:{a.id}:")


def other(s, rid: str, write_: bool = False) -> Registry:
    """Another registry (Harbor), with one of its two accounts of the vault."""
    x = next((x for x in setting(s)["others"] if x["id"] == rid), None)
    if x is None:
        raise Refused("This registry is not in the list any more.")
    return Registry(f"https://{x['host']}", *_vault(s, x["push"] if write_ else x["pull"]), web.published_cas(s), x["project"])


def of(s, to: str, write_: bool = False) -> Registry:
    """The registry chosen in a form: "own", or the id of another one."""
    return own(s, write_) if to == "own" else other(s, to, write_)


def label(s, to: str) -> str:
    """How a registry is called on the pages."""
    if to == "own":
        return "The registry of IT Factory"
    return next((x["name"] for x in setting(s)["others"] if x["id"] == to), "A registry that was removed")


# ---------- who may do what


def may(c: Ctx) -> dict:
    """What this person may do with the images: see, load NKP, copy, upload in which folders, delete in which ones."""
    if menus.manages(c, "library"):
        return {"see": True, "load": True, "copy": True, "folders": ["*"], "del": ["*"], "boss": True}
    mine = {g.partition("|")[2].lower() for g in c.groups}
    rows = [r for r in setting(c.s)["rbac"] if r["group"].lower() in mine]
    f = sorted({r["folder"] for r in rows if r.get("folder")})
    return {
        "see": bool(rows),
        "load": any(r.get("load") for r in rows),
        "copy": "*" in f,
        "folders": f,
        "del": sorted({r["folder"] for r in rows if r.get("folder") and r.get("del")}),
        "boss": False,
    }


def need(c: Ctx, what: str) -> dict:
    """The rights of this person, or a refusal."""
    m = may(c)
    if not m["see"]:
        raise Stop(403, "Your groups do not see the container images. An admin gives them in Administration, Software library.")
    if what != "see" and not m[what]:
        raise Stop(403, "Your groups may not do this: Administration, Software library, RBAC settings of the images.")
    return m


# ---------- the images


def disk() -> dict:
    """The room where the images are."""
    try:
        d = shutil.disk_usage(config.REGISTRY_DIR)
    except OSError:
        return {"total": 0, "free": 0, "used": 0}
    return {"total": d.total, "free": d.free, "used": d.total - d.free}


def same_disk() -> bool:
    """The library and the registry are on one disk: what one takes, the other has not."""
    try:
        return os.stat(config.REGISTRY_DIR).st_dev == os.stat(config.LIBRARY_DIR).st_dev
    except OSError:
        return False


def versions(s) -> dict:
    """The NKP versions loaded: {to: {version: {"images": {part: [name:tag]}, "size", "at", "by", "name", "ok"}}}."""
    return get_setting(s, KEPT, {}) or {}


def keep_version(s, to: str, version: str, row: dict | None) -> None:
    """Keep, or forget, a version of a registry."""
    v = versions(s)
    of_ = dict(v.get(to) or {})
    if row is None:
        of_.pop(version, None)
    else:
        of_[version] = row
    put_setting(s, KEPT, {**v, to: of_})


def clusters(s) -> list[dict]:
    """The clusters read by IT Factory: their registry mirror and what their pods run. [{"name", "nkp", "mirror", "images"}]."""
    from . import k8sinv, nkp

    out: dict[str, dict] = {}
    for src in s.scalars(select(SecSource).where(SecSource.kind == "k8s")):
        inv, live = get_setting(s, k8sinv.key(src.id), {}) or {}, get_setting(s, nkp.live_key(src.id), {}) or {}
        out.setdefault(src.name, {"name": src.name, "nkp": "", "mirror": "", "images": set()})["images"] |= {p.get("image", "") for p in inv.get("pods") or []}
        for x in ((live.get("man") or inv.get("nkp") or {}).get("clusters")) or []:
            y = out.setdefault(x["name"], {"name": x["name"], "nkp": "", "mirror": "", "images": set()})
            y["nkp"], y["mirror"] = x.get("nkp", ""), x.get("mirror", "")
    return sorted(out.values(), key=lambda x: x["name"])


def _short(image: str) -> str:
    """An image without the name of its registry and its digest: docker.io/library/nginx:1.29 and nginx:1.29 are library/nginx:1.29."""
    x = image.split("@", 1)[0]
    first, _, rest = x.partition("/")
    if rest and ("." in first or ":" in first or first == "localhost"):
        x = rest
    elif not rest:
        x = "library/" + x
    return x


def users(s, name: str, tag: str, every: list[dict] | None = None) -> list[str]:
    """The clusters whose pods run this image."""
    return [c["name"] for c in (every if every is not None else clusters(s)) if f"{name}:{tag}" in {_short(i) for i in c["images"]}]


def version_users(s, version: str, to: str = "own", every: list[dict] | None = None) -> list[str]:
    """The clusters of this NKP version that take their images from this registry."""
    host = address() if to == "own" else next((x["host"] for x in setting(s)["others"] if x["id"] == to), "-")
    return [c["name"] for c in (every if every is not None else clusters(s)) if c["nkp"] == version and host in c["mirror"]]


def count(s, force: bool = False) -> dict:
    """The images that are not those of NKP, with their size: asked of the registry every ten minutes at most, or after a change."""
    was = get_setting(s, SEEN, {}) or {}
    if not force and was.get("at", 0) > time.time() - 600:
        return was
    r = own(s)
    nkp = {i for v in (versions(s).get("own") or {}).values() for xs in v["images"].values() for i in xs}
    old = {x["name"]: x for x in was.get("rows") or []}
    rows = []
    for name in r.images():
        tags = [t for t in r.tags(name) if f"{name}:{t}" not in nkp]
        if not tags or name.startswith("it-factory/"):
            continue
        tags = tags[-20:]
        sizes = {t: (old.get(name, {}).get("sizes") or {}).get(t) or r.size(name, t) for t in tags}
        rows.append({"name": name, "tags": tags[::-1], "sizes": sizes})
        if len(rows) >= 500:
            break
    out = {"at": time.time(), "rows": rows}
    put_setting(s, SEEN, out)
    return out


def view(c: Ctx) -> dict:
    """The tab Container images (sample 1)."""
    m, s = need(c, "see"), c.s
    st, every = setting(s), clusters(s)
    out = {
        "on": on(),
        "address": address(),
        "may": m,
        "hub": {"on": st["hub"]["registry"] and bool(st["hub"]["user"]), "user": st["hub"]["user"] if m["boss"] else "", "ok": st["hub"]["ok"], "at": st["hub"]["at"]},
        "folders": st["folders"],
        "disk": disk() if on() else {"total": 0, "free": 0, "used": 0},
        "why": "",
        "versions": [],
        "images": [],
        "teams": [],
    }
    names = {"own": "The registry of IT Factory", **{x["id"]: x["name"] for x in st["others"]}}
    for to, vs in versions(s).items():
        if to in names:
            out["versions"] += [
                {
                    "v": v,
                    "to": to,
                    "where": names[to],
                    "parts": sorted(x["images"], key=["platform", "apps", "catalog"].index),
                    "n": sum(len(i) for i in x["images"].values()),
                    "size": x["size"],
                    "at": x["at"],
                    "by": x["name"],
                    "ok": x["ok"],
                    "used": version_users(s, v, to, every),
                }
                for v, x in vs.items()
            ]
    out["versions"].sort(key=lambda x: [int(n) for n in re.findall(r"\d+", x["v"])], reverse=True)
    if on():
        try:
            got = count(s)
            s.commit()
        except Refused as e:
            out["why"], got = str(e), get_setting(s, SEEN, {}) or {}
        teams = {r["folder"]: r["group"] for r in st["rbac"] if r.get("folder")}
        for x in got.get("rows") or []:
            f = x["name"].split("/", 1)[0]
            source = f"Uploaded by {teams[f]}" if f in teams else "Docker Hub" if f in st["folders"] else "Uploaded"
            out["images"].append(
                {
                    "name": x["name"],
                    "tags": x["tags"],
                    "size": sum(x["sizes"].values()),
                    "from": source,
                    "used": sorted({u for t in x["tags"] for u in users(s, x["name"], t, every)}),
                    "del": "*" in m["del"] or f in m["del"],
                }
            )
        out["images"].sort(key=lambda x: x["name"])
        out["teams"] = [{"folder": f, "user": f"team-{f}"} for f in teams if f != "*" and ("*" in m["folders"] or f in m["folders"])]
    out["used"] = sorted({c_["name"] for c_ in every if address() in c_["mirror"]})
    return out


def copy(c: Ctx, image: str) -> str:
    """Copy an image from Docker Hub now: the registry is asked for it, takes it there, and keeps it."""
    need(c, "copy")
    st = setting(c.s)
    if not (st["hub"]["registry"] and st["hub"]["user"]):
        raise Stop(409, "The registry does not take images from Docker Hub: Administration, Software library, Docker Hub account.")
    name, _, tag = _short(image.strip()).rpartition(":")
    if not name:
        raise Stop(400, "Type the image with its version, such as nginx:1.29.")
    if not IMAGE.match(name) or not TAG.match(tag):
        raise Stop(400, "This is not the name of an image.")
    if name.split("/", 1)[0] not in st["folders"]:
        raise Stop(409, f"Images of {name.split('/', 1)[0]} are not taken from Docker Hub: an admin adds this folder in Administration, Software library.")
    r = own(c.s)
    r_ = r.call("GET", f"/v2/{name}/manifests/{tag}")
    if r_.status_code != 200:
        raise Stop(502, f"Docker Hub did not give {name}:{tag}, or the registry cannot reach it.")
    count(c.s, True)
    c.audit("Container image copied", f"{name}:{tag}", "from Docker Hub")
    return f"{name}:{tag}"


def remove(c: Ctx, name: str, tag: str, version: str = "", to: str = "own") -> None:
    """Delete an image, or an NKP version. Never one that a cluster uses."""
    m = need(c, "see")
    every = clusters(c.s)
    if version:
        if not m["load"] or "*" not in m["del"]:
            raise Stop(403, "Your groups may not delete an NKP version.")
        row = (versions(c.s).get(to) or {}).get(version)
        if row is None:
            raise Stop(404, "This version is not in the registry.")
        used = version_users(c.s, version, to, every)
        if used:
            raise Stop(409, f"NKP {version} is used by {', '.join(used)}. A node that is added or upgraded takes its images here.")
        try:
            r = of(c.s, to, True)
            others = {i for v, x in (versions(c.s).get(to) or {}).items() if v != version for xs in x["images"].values() for i in xs}
            for i in {i for xs in row["images"].values() for i in xs} - others:
                r.delete(*i.rsplit(":", 1))
        except Refused as e:
            raise Stop(502, str(e)) from None
        keep_version(c.s, to, version, None)
        c.audit("NKP version deleted", f"NKP {version}", label(c.s, to))
        return
    f = name.split("/", 1)[0]
    if not IMAGE.match(name) or not TAG.match(tag):
        raise Stop(400, "This is not the name of an image.")
    if "*" not in m["del"] and f not in m["del"]:
        raise Stop(403, "Your groups may not delete images of this folder.")
    if any(f"{name}:{tag}" in xs for v in (versions(c.s).get("own") or {}).values() for xs in v["images"].values()):
        raise Stop(409, "This image belongs to an NKP version: delete the version.")
    used = users(c.s, name, tag, every)
    if used:
        raise Stop(409, f"{name}:{tag} is used by {', '.join(used)}.")
    try:
        if not own(c.s, True).delete(name, tag):
            raise Stop(502, "The registry refused to delete it.")
    except Refused as e:
        raise Stop(502, str(e)) from None
    count(c.s, True)
    c.audit("Container image deleted", f"{name}:{tag}")


def team_password(c: Ctx, folder: str) -> dict:
    """The account of a folder, for those who upload there. Activity: "Registry password shown"."""
    m = need(c, "see")
    if "*" not in m["folders"] and folder not in m["folders"]:
        raise Stop(403, "Your groups do not upload in this folder.")
    pw = _keys(c.s).get(f"team-{folder}")
    if not pw:
        raise Stop(404, "There is no such folder.")
    c.audit("Registry password shown", f"team-{folder}")
    return {"user": f"team-{folder}", "value": pw}


# ---------- Administration


def admin_view(s) -> dict:
    """Administration, Software library: the registry, Docker Hub, the other registries, the rights (sample 4)."""
    st = setting(s)
    names = {a.id: a.label for a in s.scalars(select(Account))} if st["others"] else {}
    return {
        "on": on(),
        "address": address(),
        "disk": disk() if on() else {"total": 0, "free": 0, "used": 0},
        "works": get_setting(s, "registryworks", {}) or {},
        "hub": st["hub"],
        "folders": st["folders"],
        "rbac": st["rbac"],
        "others": [x | {"pushName": names.get(x["push"], ""), "pullName": names.get(x["pull"], "")} for x in st["others"]],
        "accounts": [
            {"name": PULL, "may": "Read", "for": "The nodes of the clusters. Put in each new cluster by itself"},
            {"name": PUSH, "may": "Read and write", "for": "IT Factory only. Nobody can copy it"},
        ],
        "used": sorted({c["name"] for c in clusters(s) if address() in c["mirror"]}),
    }


def test(c: Ctx) -> str:
    """Test it: a small image written, read and removed."""
    try:
        write(c.s)
        c.s.commit()
        why = own(c.s, True).works()
    except Refused as e:
        why = str(e)
    put_setting(c.s, "registryworks", {"ok": not why, "why": why, "at": now().isoformat(timespec="minutes")})
    c.audit("Registry tested", address(), why or "it works")
    return why


def hub_ok(s, user: str, token: str) -> str:
    """Ask Docker Hub whether it takes this account. Empty: yes. Only its sign-in address is called, with the proxy of the library."""
    from . import library

    proxy = library.rules(s)["proxy"]
    try:
        with httpx.Client(verify=web.tls(web.published_cas(s)), timeout=20, proxy=proxy or None, trust_env=False) as h:
            r = hub_call(h, HUB_TOKEN, (user, token))
    except httpx.HTTPError as e:
        return f"Docker Hub cannot be reached from this server. {web.why(e)}"
    return "" if r.status_code == 200 else "Docker Hub refused this user name or this token." if r.status_code in (401, 403) else f"Docker Hub answered {r.status_code}."


def hub_call(h: httpx.Client, url: str, auth) -> httpx.Response:
    """The call itself. The tests replace it."""
    return h.get(url, auth=auth)


def save_hub(c: Ctx, f: dict) -> str:
    """The account of Docker Hub and what it is used for. It is tried first. Gives why it was refused, or nothing."""
    st, keys = setting(c.s), _keys(c.s)
    user, token = str(f.get("user") or "").strip()[:100], str(f.get("token") or "")
    if token and len(token) > 300:
        raise Stop(400, "This is not an access token of Docker Hub.")
    if not user:
        st["hub"] = dict(DEFAULTS["hub"])
        save(c.s, st, {k: v for k, v in keys.items() if k != "hub"})
        write(c.s)
        c.audit("Docker Hub account removed")
        return ""
    if user != st["hub"]["user"] and not token:
        raise Stop(400, "Type the access token of this account.")
    token = token or keys.get("hub", "")
    why = hub_ok(c.s, user, token)
    if "refused" in why:
        return why
    folders = [str(x).strip().lower() for x in f.get("folders") or st["folders"] if str(x).strip()]
    if any(not FOLDER.match(x) for x in folders):
        raise Stop(400, "A folder of Docker Hub is written as in its images: library, mesosphere, nutanix.")
    taken = {r["folder"] for r in st["rbac"] if r.get("folder")} & set(folders)
    if taken:
        raise Stop(409, f"{', '.join(sorted(taken))} is the folder of a team here: Docker Hub is never asked for it.")
    st["hub"] = {
        "user": user,
        "registry": bool(f.get("registry")),
        "clusters": bool(f.get("clusters")),
        "server": bool(f.get("server")),
        "ok": not why,
        "at": now().isoformat(timespec="minutes"),
    }
    st["folders"] = list(dict.fromkeys(folders))[:40]
    save(c.s, st, keys | {"hub": token})
    write(c.s)
    c.audit("Docker Hub account changed", user, ", ".join(k for k in ("registry", "clusters", "server") if st["hub"][k]) or "used for nothing")
    return why


def hub_account(s) -> tuple[str, str]:
    """The account of Docker Hub, for a new cluster or for this server."""
    st = setting(s)
    if not st["hub"]["user"]:
        raise Refused("No Docker Hub account yet: Administration, Software library.")
    return st["hub"]["user"], _keys(s).get("hub", "")


def save_rbac(c: Ctx, rows: list[dict]) -> None:
    """The directory groups and what each may do with the images."""
    st, out = setting(c.s), []
    for r in rows[:100]:
        g, f = str(r.get("group") or "").strip()[:200], str(r.get("folder") or "").strip().lower()
        if not g or g.lower() in {x["group"].lower() for x in out}:
            continue
        if f and f != "*" and not FOLDER.match(f):
            raise Stop(400, f"The folder of {g}: small letters, digits and dashes, such as shop.")
        if f and f != "*" and f in st["folders"]:
            raise Stop(409, f"{f} is a folder taken from Docker Hub: choose another one for {g}.")
        if f and f != "*" and any(x["folder"] == f for x in out):
            raise Stop(409, f"The folder {f} is given twice.")
        out.append({"group": g, "folder": f, "load": bool(r.get("load")), "del": bool(r.get("del")) and bool(f)})
    st["rbac"] = out
    save(c.s, st)
    write(c.s)
    said = [f"{r['group']}: " + ({"": "sees", "*": "uploads everywhere"}.get(r["folder"]) or f"uploads in {r['folder']}") for r in out]
    c.audit("Registry rights changed", "", "; ".join(said)[:400] or "no group")


def save_other(c: Ctx, f: dict) -> str:
    """Add, change or remove another registry. It is tried first. Gives its id."""
    from .tables import new_id

    st = setting(c.s)
    rid = str(f.get("id") or "")
    if f.get("gone"):
        st["others"] = [x for x in st["others"] if x["id"] != rid]
        save(c.s, st)
        c.audit("Registry removed from the list", str(f.get("name") or rid)[:80])
        return ""
    name, host, project = (
        str(f.get("name") or "").strip()[:60],
        str(f.get("host") or "").strip().lower().removeprefix("https://").rstrip("/"),
        str(f.get("project") or "").strip().strip("/"),
    )
    if not name or not re.fullmatch(r"[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?(:\d{1,5})?", host):
        raise Stop(400, "Give its name and its address, such as registry-01.lab.example.")
    if project and not IMAGE.match(project):
        raise Stop(400, "The project is written as in its images, such as nkp.")
    for k in ("push", "pull"):
        if c.s.get(Account, str(f.get(k) or "")) is None:
            raise Stop(400, "Choose both accounts in the vault: one that writes, one that only reads.")
    x = {"id": rid or new_id(), "name": name, "host": host, "project": project, "push": f["push"], "pull": f["pull"]}
    try:
        web.check_target(f"https://{host}")
        why = Registry(f"https://{host}", *_vault(c.s, x["push"]), web.published_cas(c.s), project).works()
        if not why and Registry(f"https://{host}", *_vault(c.s, x["pull"]), web.published_cas(c.s), project).call("GET", "/v2/").status_code != 200:
            why = "The account that reads is refused."
    except Refused as e:
        why = str(e)
    if why:
        raise Stop(400, why)
    st["others"] = [y for y in st["others"] if y["id"] != x["id"]] + [x]
    save(c.s, st)
    c.audit("Registry added to the list" if not rid else "Registry changed", name, f"{host}, project {project or 'none'}")
    return x["id"]


def renew(c: Ctx, who: str, sure: bool) -> None:
    """A new password for an account of the registry."""
    keys = _keys(c.s)
    if who not in keys or who == "hub":
        raise Stop(404, "There is no such account.")
    used = admin_view(c.s)["used"] if who == PULL else []
    if used and not sure:
        raise Stop(
            409, f"{', '.join(used)} take their images with this password. After the change, a node that is added there waits until you give that cluster the new one.", sure=True
        )
    save(c.s, setting(c.s), keys | {who: secrets.token_urlsafe(24)})
    write(c.s)
    c.audit("Registry password changed", who)


def pull_password(c: Ctx) -> str:
    """The password of registry-pull, for a cluster that IT Factory did not make. Admins only."""
    if not c.is_admin:
        raise Stop(403, "Only an admin sees this password.")
    record(c.s, c.me, "", "Registry password shown", PULL, "")
    return _keys(c.s).get(PULL, "")
