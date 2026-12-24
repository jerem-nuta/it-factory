"""2.6e: the menus of Applications in the user area (Jerem, 21 December 2026, 18:32 and 19:45).

Databases (NDB), Kubernetes (NKP), Object storage (Objects), Files (Nutanix Files), AI (Nutanix Enterprise AI) and Business applications. Each is a
menu of Menus and groups (``menus.MENUS``): the server refuses its address to a group that does not see it. Until the readings of 2.6f, Objects,
Files and AI are what IT Factory reads already: the versions that LCM gives each Prism Central and cluster, and the components typed so by hand.
"""

import re

from fastapi import Depends
from pydantic import BaseModel

from .. import apps, icons
from ..answer import APIRouter
from ..core import Ctx, Stop, signed_in
from ..state import hidden
from ..tables import Element

router = APIRouter()
KINDS = ("databases", "kubernetes", "objects", "files", "ai", "business")
# The names LCM gives (2.6c), and the types a person may give a component
PRODUCT = {"objects": re.compile(r"\bobjects?\b", re.I), "files": re.compile(r"\bfiles?\b|file server|\bfsm\b", re.I),
           "ai": re.compile(r"enterprise ai|\bnai\b|gpt.in.a.box", re.I)}
NUTANIX = ("Prism Central", "AHV cluster", "Nutanix ESXi cluster", "Nutanix Hyper-V cluster")


def _version(e: Element, product: str) -> str:
    return next((str(x.get("version") or "") for x in (e.meta or {}).get("vers") or [] if x.get("product") == product), "")


def _row(e: Element, **more) -> dict:
    return {"id": e.id, "name": e.name, "kind": e.kind, "env": e.env or "", "team": e.team or "", "desc": e.descr or ""} | more


def rows(c: Ctx, kind: str) -> list[dict]:
    """What this person sees of one menu of Applications."""
    from sqlalchemy import select

    unseen = hidden(c)
    every = [e for e in c.s.scalars(select(Element)) if e.id not in unseen]
    names = {e.id: e.name for e in every}
    if kind == "databases":
        return [_row(e, on=names.get(e.part, ""), icon=icons.engine(e), version=next((x.get("version", "") for x in (e.meta or {}).get("vers") or []), "")) for e in every if apps.is_db(e)]
    if kind == "business":
        return [_row(e) for e in every if apps.is_app(e)]
    if kind == "kubernetes":
        k8s = [e for e in every if e.kind == "Kubernetes"]
        under = {e.id: sorted(x.name for x in k8s if x.part == e.id) for e in k8s}
        return [_row(e, version=_version(e, "Kubernetes"), nkp=bool((e.meta or {}).get("nkp")), manages=under[e.id], on=names.get(e.part, "")) for e in k8s]
    out = []
    pat = PRODUCT[kind]
    for e in every:
        if pat.search(e.kind or ""):  # typed so by hand
            out.append(_row(e, product=e.kind, version="", on=names.get(e.part, "")))
        elif e.kind in NUTANIX:
            out += [_row(e, product=str(x.get("product")), version=str(x.get("version") or ""), on=e.name) for x in (e.meta or {}).get("vers") or [] if pat.search(str(x.get("product") or ""))]
    return out


@router.get("/api/apps/files/shares")
def file_shares(who: str = "", c: Ctx = Depends(signed_in)):
    """2.7e: the file servers and their shares, as Prism Central gave them: GET /api/apps/files/shares. who: what a person or a group may open (who manages Files)."""
    from .. import nas

    return nas.files(c, who[:300])


@router.get("/api/apps/objects/buckets")
def object_buckets(c: Ctx = Depends(signed_in)):
    """2.7e: the object stores and their buckets: GET /api/apps/objects/buckets."""
    from .. import nas

    return nas.objects(c)


class StoreKey(BaseModel):
    """2.7e: the access key of an object store: a vault account and the S3 endpoint. An empty account takes it away."""

    store: str
    acc: str = ""
    url: str = ""


@router.get("/api/apps/objects/keys")
def object_keys(c: Ctx = Depends(signed_in)):
    """2.7e: for each object store, the vault account and the endpoint that read its bucket policies: GET /api/apps/objects/keys. Who manages Object storage."""
    from .. import nas

    return nas.keys(c)


@router.put("/api/apps/objects/keys")
def object_key(body: StoreKey, c: Ctx = Depends(signed_in)):
    """Give or take away the key of one store, then read its policies: PUT /api/apps/objects/keys. Activity: "Object store key given" or "removed"."""
    from .. import nas

    got = nas.save_key(c, body.model_dump())
    c.s.commit()
    return got


@router.get("/api/apps/{kind}")
def app_list(kind: str, c: Ctx = Depends(signed_in)):
    """GET /api/apps/{kind}: the rows of one menu of Applications, for the person (signed in; the menu itself decides, in core.signed_in)."""
    if kind not in KINDS:
        raise Stop(404, "No such menu.")
    got = sorted(rows(c, kind), key=lambda r: (r.get("on", "").lower(), r["name"].lower(), r.get("product", "")))
    return {"kind": kind, "rows": got, "until": "" if kind in ("databases", "kubernetes", "business", "files", "objects") else "a later version"}  # 2.7e: Files and Objects are read
