"""Administration, Licences (1.4). Admins only: the page, its data and every call.

A product says what its licences attach to:
  cat   every server of a category, now and later (one category per Windows edition, such as w2k22ServerStd)
  vc    one vCenter: a component of type vCenter, or the vCenter address of a VMware cluster made with New cluster
  vcc   clusters of a vCenter (ESXi)
  pc    one Prism Central, usually with its licence file (Nutanix)
  type  components of a type, ticked one by one
  none  nothing: the licence is kept with its end date and its renewal contact

The serial number, the file, the renewal contact and the note are encrypted. The serial is never in the page data:
showing or copying it asks the server, and that is written in Activity, as for passwords.
"""

import datetime as dt
import json
import re

from fastapi import Depends, File, Form, Response, UploadFile
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, select

from ..answer import APIRouter
from .. import crypto
from ..core import Ctx, Stop, admin
from ..tables import Dependency, Element, Licence, LicenceProduct, new_id, now

router = APIRouter(prefix="/api")
RULES = {"cat": "every server of a category", "vc": "a vCenter", "vcc": "clusters of a vCenter", "pc": "a Prism Central", "type": "components of a type", "none": "nothing"}
KEEP = {"serial": "serial number", "file": "licence file", "both": "serial number and file"}
FILE_MAX = 1024 * 1024
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def tail(serial: str) -> str:
    """The last 5 characters of a serial number: the only part kept in clear, to tell licences apart."""
    return re.sub(r"[^A-Za-z0-9]", "", serial)[-5:]


def same(serial: str) -> str:
    """Two serials are the same whatever their dashes, spaces and case."""
    return re.sub(r"[^A-Za-z0-9]", "", serial).upper()


# ---------- the vCenters and what they manage

def vcenters(s) -> dict[str, dict]:
    """Id -> {"name", "ips"}: components of type vCenter, and the vCenter addresses of VMware clusters that match none of them."""
    out = {e.id: {"name": e.name, "ips": set(e.ips or [])} for e in s.scalars(select(Element).where(Element.kind == "vCenter"))}
    known = {ip for v in out.values() for ip in v["ips"]}
    for e in s.scalars(select(Element).where(Element.kind == "VMware cluster")):
        for ip, role in (e.roles or {}).items():
            if role == "vCenter" and ip not in known:
                out[f"ip:{ip}"] = {"name": f"vCenter {ip}", "ips": {ip}}
                known.add(ip)
    return out


def vc_clusters(s, vc: str, centers: dict[str, dict]) -> list[Element]:
    """VMware clusters of a vCenter: those that depend on it, and those whose vCenter address is one of its addresses."""
    ips = centers.get(vc, {}).get("ips", set())
    needs = set(s.scalars(select(Dependency.element_id).where(Dependency.needs_id == vc)))
    return [e for e in s.scalars(select(Element).where(Element.kind == "VMware cluster").order_by(func.lower(Element.name)))
            if e.id in needs or any(role == "vCenter" and ip in ips for ip, role in (e.roles or {}).items())]


# ---------- what the page gets

def contact_of(x: Licence) -> dict:
    """The renewal contact of a licence (it is encrypted in the database)."""
    try:
        c = json.loads(x.contact or "{}")
    except ValueError:
        c = {}
    return {k: str(c.get(k, "")) for k in ("name", "company", "email", "phone")}


def everything(s) -> dict:
    """Products and licences for the Licences page, without serial numbers or files."""
    centers = vcenters(s)
    return {
        "products": [{"id": p.id, "name": p.name, "vendor": p.vendor, "rule": p.rule, "cat": p.cat, "type": p.type, "keep": p.keep, "unit": p.unit}
                     for p in s.scalars(select(LicenceProduct).order_by(func.lower(LicenceProduct.name)))],
        "list": [{"id": x.id, "prod": x.product, "tail": x.tail, "hasSerial": bool(x.serial), "file": {"name": x.file_name, "size": x.file_size} if x.file_data else None,
                  "qty": x.qty, "end": x.end.isoformat() if x.end else "", "vc": x.vc, "pc": x.pc, "comps": x.comps or [], "contact": contact_of(x), "note": x.note}
                 for x in s.scalars(select(Licence).order_by(Licence.changed))],
        "vcenters": [{"id": k, "name": v["name"], "clusters": [e.id for e in vc_clusters(s, k, centers)]} for k, v in sorted(centers.items(), key=lambda kv: kv[1]["name"].lower())],
    }


# ---------- products

class ProductIn(BaseModel):
    """What the browser sends to POST /api/licence-products and PUT /api/licence-products/{product_id}."""
    name: str = Field(min_length=1, max_length=80)
    vendor: str = Field("", max_length=60)
    rule: str = Field(pattern="^(cat|vc|vcc|pc|type|none)$")
    cat: str = Field("", max_length=80)
    type: str = Field("", max_length=80)
    keep: str = Field(pattern="^(serial|file|both)$")
    unit: str = Field("", max_length=30)


def _product(c: Ctx, b: ProductIn, product_id: str) -> dict:
    name = " ".join(b.name.split())
    if not name:
        raise Stop(400, "Give it a name.")
    for p in c.s.scalars(select(LicenceProduct)):
        if p.id != product_id and p.name.lower() == name.lower():
            raise Stop(400, f"There is already a product called {p.name}.")
    if b.rule == "cat" and not b.cat.strip():
        raise Stop(400, "Choose the category.")
    if b.rule == "type" and not b.type.strip():
        raise Stop(400, "Choose the component type.")
    return {"name": name, "vendor": b.vendor.strip(), "rule": b.rule, "cat": b.cat.strip() if b.rule == "cat" else "", "type": b.type.strip() if b.rule == "type" else "",
            "keep": b.keep, "unit": "servers" if b.rule == "cat" else b.unit.strip()}


def _what(p: dict) -> str:
    return f"{p['vendor'] or 'no vendor'}; attached to {RULES[p['rule']]}{' ' + p['cat'] if p['cat'] else ''}{' ' + p['type'] if p['type'] else ''}; keeps the {KEEP[p['keep']]}"


@router.post("/licence-products")
def add_product(body: ProductIn, c: Ctx = Depends(admin)):
    """Add product: POST /api/licence-products. Admins only.

    Activity: "Licence product added".
    """
    p = _product(c, body, "")
    c.s.add(LicenceProduct(id=new_id(), changed=now(), **p))
    c.audit("Licence product added", p["name"], _what(p))
    return c.done()


@router.put("/licence-products/{product_id}")
def change_product(product_id: str, body: ProductIn, c: Ctx = Depends(admin)):
    """Change product: PUT /api/licence-products/{product_id}. Admins only.

    Activity: "Licence product changed".
    """
    row = c.s.get(LicenceProduct, product_id)
    if row is None:
        raise Stop(404, "This product does not exist any more.")
    p = _product(c, body, product_id)
    if p["rule"] != row.rule:  # what the licences pointed at no longer means anything
        for x in c.s.scalars(select(Licence).where(Licence.product == product_id)):
            x.vc, x.pc, x.comps = "", "", []
    for k, v in p.items():
        setattr(row, k, v)
    row.changed = now()
    c.audit("Licence product changed", p["name"], _what(p))
    return c.done()


@router.delete("/licence-products/{product_id}")
def delete_product(product_id: str, c: Ctx = Depends(admin)):
    """Delete product: DELETE /api/licence-products/{product_id}. Admins only.

    Activity: "Licence product deleted".
    """
    row = c.s.get(LicenceProduct, product_id)
    if row is None:
        raise Stop(404, "This product does not exist any more.")
    n = c.s.scalar(select(func.count()).select_from(Licence).where(Licence.product == product_id))
    if n:
        raise Stop(400, f"Used by {n} licence{'s' if n > 1 else ''}. Delete {'it' if n == 1 else 'them'} first.")
    c.audit("Licence product deleted", row.name)
    c.s.delete(row)
    return c.done()


# ---------- licences

class ContactIn(BaseModel):
    """Part of what the browser sends."""
    name: str = Field("", max_length=80)
    company: str = Field("", max_length=80)
    email: str = Field("", max_length=120)
    phone: str = Field("", max_length=30)


class LicenceIn(BaseModel):
    """Part of what the browser sends."""
    prod: str = Field(min_length=1, max_length=32)
    serial: str = Field("", max_length=120)  # empty when changing a licence: the serial it has is kept
    qty: str = Field("", max_length=7, pattern=r"^\d{0,7}$")
    end: str = Field("", max_length=10)  # YYYY-MM-DD, or empty: it never ends
    vc: str = Field("", max_length=48)
    clusters: list[str] = Field(default_factory=list, max_length=200)
    pc: str = Field("", max_length=32)
    comps: list[str] = Field(default_factory=list, max_length=500)
    contact: ContactIn = Field(default_factory=ContactIn)
    note: str = Field("", max_length=1000)


def _body(data: str) -> LicenceIn:
    try:
        return LicenceIn.model_validate_json(data)
    except ValidationError as e:
        err = e.errors()[0]
        raise Stop(400, f"{'.'.join(str(x) for x in err['loc']) or 'The licence'}: {err['msg']}") from None


def _upload(file: UploadFile | None) -> tuple[str, bytes] | None:
    if file is None or not file.filename:
        return None
    name = re.sub(r"[^\w .()-]+", "_", file.filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]).strip()[:200] or "licence"
    data = file.file.read(FILE_MAX + 1)
    if len(data) > FILE_MAX:
        raise Stop(400, "A licence file is up to 1 MB.")
    if not data:
        raise Stop(400, "This file is empty.")
    return name, data


def _check(c: Ctx, b: LicenceIn, row: Licence | None, upload) -> tuple[LicenceProduct, dict]:
    """The licence as it will be stored, or the first reason it cannot be."""
    p = c.s.get(LicenceProduct, b.prod)
    if p is None:
        raise Stop(400, "Choose a product.")
    serial = b.serial.strip()
    has_serial = bool(serial) or bool(row and row.serial)
    has_file = upload is not None or bool(row and row.file_data)
    if p.keep == "serial" and not has_serial:
        raise Stop(400, "Give the serial number.")
    if p.keep == "file" and not has_file:
        raise Stop(400, "Add the licence file.")
    if p.keep == "both" and not has_serial and not has_file:
        raise Stop(400, "Give the serial number, the file or both.")
    if serial and p.keep != "file":
        for x in c.s.scalars(select(Licence)):
            if (row is None or x.id != row.id) and x.serial and same(x.serial) == same(serial):
                other = c.s.get(LicenceProduct, x.product)
                raise Stop(400, f"This serial number is already in the licence of {other.name if other else 'another product'}.")
    out = {"vc": "", "pc": "", "comps": []}
    if p.rule in ("vc", "vcc"):
        centers = vcenters(c.s)
        if b.vc not in centers:
            raise Stop(400, "Choose the vCenter." if not b.vc else "This vCenter is no longer in Components.")
        out["vc"] = b.vc
        if p.rule == "vcc":
            mine = {e.id for e in vc_clusters(c.s, b.vc, centers)}
            if not b.clusters:
                raise Stop(400, "Tick at least one cluster.")
            if not set(b.clusters) <= mine:
                raise Stop(400, f"Only clusters of {centers[b.vc]['name']} can be ticked.")
            out["comps"] = sorted(set(b.clusters))
    elif p.rule == "pc":
        e = c.s.get(Element, b.pc) if b.pc else None
        if e is None or e.kind != "Prism Central":
            raise Stop(400, "Choose the Prism Central." if not b.pc else "This Prism Central is no longer in Components.")
        out["pc"] = e.id
    elif p.rule == "type":
        if not b.comps:
            raise Stop(400, "Tick at least one component.")
        kinds = dict(c.s.execute(select(Element.id, Element.kind).where(Element.id.in_(b.comps))).all())
        if any(kinds.get(i) != p.type for i in b.comps):
            raise Stop(400, f"Only components of type {p.type} can be ticked.")
        out["comps"] = sorted(set(b.comps))
    end = None
    if b.end:
        try:
            end = dt.date.fromisoformat(b.end)
        except ValueError:
            raise Stop(400, "The end date is not a date.") from None
    ct = {k: " ".join(v.split()) for k, v in b.contact.model_dump().items()}
    if not ct["name"] and not ct["email"]:
        raise Stop(400, "Give the renewal contact: a name or an email.")
    if ct["email"] and not EMAIL.match(ct["email"]):
        raise Stop(400, "The email is not valid, such as anne@reseller.example.")
    out |= {"product": p.id, "qty": b.qty.lstrip("0") if b.qty.strip("0") else "", "end": end, "contact": json.dumps(ct), "note": b.note.strip()}
    if p.keep == "file":
        out |= {"serial": "", "tail": ""}
    elif serial:
        out |= {"serial": serial, "tail": tail(serial)}
    if p.keep == "serial":
        out |= {"file_name": "", "file_size": 0, "file_data": None}
    return p, out


def _summary(p: LicenceProduct, x: Licence) -> str:
    parts = [f"serial ending {x.tail}" if x.tail else "", f"file {x.file_name}" if x.file_data else "", f"quantity {x.qty}" if x.qty else "",
             f"ends {x.end.isoformat()}" if x.end else "no end date", f"renewal {contact_of(x)['name'] or contact_of(x)['email']}"]
    return ", ".join(v for v in parts if v)


def _store(c: Ctx, x: Licence, out: dict, upload) -> None:
    for k, v in out.items():
        setattr(x, k, v)
    if upload is not None and out.get("file_data", 1) is not None:
        name, data = upload
        x.file_name, x.file_size, x.file_data = name, len(data), crypto.box().seal_bytes(data, f"licence file:{x.id}")
    x.by, x.changed = c.me, now()


@router.post("/licences")
def add_licence(data: str = Form(), file: UploadFile | None = File(None), c: Ctx = Depends(admin)):
    """Add licence: POST /api/licences. Admins only.

    Activity: "Licence added".
    """
    b = _body(data)
    upload = _upload(file)
    p, out = _check(c, b, None, upload)
    x = Licence(id=new_id(), serial="", tail="", file_name="", file_size=0, file_data=None)
    _store(c, x, out, upload)
    c.s.add(x)
    c.audit("Licence added", p.name, _summary(p, x))
    return c.done(id=x.id)


@router.put("/licences/{licence_id}")
def change_licence(licence_id: str, data: str = Form(), file: UploadFile | None = File(None), c: Ctx = Depends(admin)):
    """Change licence: PUT /api/licences/{licence_id}. Admins only.

    Activity: "Licence changed".
    """
    x = c.s.get(Licence, licence_id)
    if x is None:
        raise Stop(404, "This licence does not exist any more.")
    b = _body(data)
    upload = _upload(file)
    p, out = _check(c, b, x, upload)
    _store(c, x, out, upload)
    c.audit("Licence changed", p.name, _summary(p, x) + (", new serial number" if b.serial.strip() else "") + (", new file" if upload else ""))
    return c.done()


@router.delete("/licences/{licence_id}")
def delete_licence(licence_id: str, c: Ctx = Depends(admin)):
    """Delete licence: DELETE /api/licences/{licence_id}. Admins only.

    Activity: "Licence deleted".
    """
    x = c.s.get(Licence, licence_id)
    if x is None:
        raise Stop(404, "This licence does not exist any more.")
    p = c.s.get(LicenceProduct, x.product)
    c.audit("Licence deleted", p.name if p else "", _summary(p, x) if p else "")
    c.s.delete(x)
    return c.done()


class Reveal(BaseModel):
    """What the browser sends to POST /api/licences/{licence_id}/serial."""
    how: str = Field("show", pattern="^(show|copy)$")


@router.post("/licences/{licence_id}/serial")
def reveal_serial(licence_id: str, body: Reveal, c: Ctx = Depends(admin)):
    """Reveal serial: POST /api/licences/{licence_id}/serial. Admins only.

    Activity: "Licence serial shown", "Licence serial copied".
    """
    x = c.s.get(Licence, licence_id)
    if x is None:
        raise Stop(404, "This licence does not exist any more.")
    if not x.serial:
        raise Stop(404, "This licence has no serial number.")
    p = c.s.get(LicenceProduct, x.product)
    c.audit("Licence serial shown" if body.how == "show" else "Licence serial copied", p.name if p else "", f"serial ending {x.tail}")
    c.s.commit()
    return {"value": x.serial}


@router.get("/licences/{licence_id}/file")
def get_file(licence_id: str, c: Ctx = Depends(admin)):
    """Get file: GET /api/licences/{licence_id}/file. Admins only.

    Activity: "Licence file downloaded".
    """
    x = c.s.get(Licence, licence_id)
    if x is None or not x.file_data:
        raise Stop(404, "This licence has no file.")
    p = c.s.get(LicenceProduct, x.product)
    c.audit("Licence file downloaded", p.name if p else "", x.file_name)
    data = crypto.box().unseal_bytes(x.file_data, f"licence file:{x.id}")
    c.s.commit()
    return Response(data, media_type="application/octet-stream", headers={"Content-Disposition": f'attachment; filename="{x.file_name}"', "X-Content-Type-Options": "nosniff"})

