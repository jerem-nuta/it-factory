"""2.7b: the container images of the Software library, and the registry in its Administration. See registry.py and nkpcli.py."""

from fastapi import Depends
from pydantic import BaseModel, Field

from .. import library, nkpcli, nkpfirst, registry, relay
from ..answer import APIRouter
from ..core import Ctx, Stop, admin, signed_in
from ..net import Refused

router = APIRouter()


class FormIn(BaseModel):
    """A form: its fields are checked one by one where they are used."""

    form: dict = Field(default_factory=dict)


@router.get("/api/library/images")
def images(c: Ctx = Depends(signed_in)):
    """The tab Container images: GET /api/library/images. The versions of NKP, the other images, and what this person may do."""
    out = registry.view(c)
    return out | {
        "load": nkpcli.state(c.s) if out["may"]["load"] else {},
        "bundles": nkpcli.bundles(c.s) if out["may"]["load"] else [],
        "parts": [{"key": k, "label": p[0], "more": p[1]} for k, p in nkpcli.PARTS.items()],
        "room": library.disk()["free"] if out["may"]["load"] else 0,
        "others": [{"id": x["id"], "name": x["name"], "host": x["host"], "project": x["project"]} for x in registry.setting(c.s)["others"]],
    }


@router.post("/api/library/images/check")
def check(body: FormIn, c: Ctx = Depends(signed_in)):
    """What a load would do, checked now: POST /api/library/images/check."""
    return nkpcli.check(c, body.form)


@router.post("/api/library/images/load")
def load(body: FormIn, c: Ctx = Depends(signed_in)):
    """Load an NKP version: POST /api/library/images/load. Activity: "NKP images loading"."""
    return {"ok": True, "task": nkpcli.load(c, body.form)}


@router.post("/api/library/images/stop")
def stop(c: Ctx = Depends(signed_in)):
    """Stop the load: POST /api/library/images/stop."""
    nkpcli.stop(c)
    c.s.commit()
    return {"ok": True}


@router.post("/api/library/images/copy")
def copy(body: FormIn, c: Ctx = Depends(signed_in)):
    """Copy an image from Docker Hub: POST /api/library/images/copy. Activity: "Container image copied"."""
    try:
        got = registry.copy(c, str(body.form.get("image") or "")[:300])
    except Refused as e:
        raise Stop(502, str(e)) from None
    c.s.commit()
    return {"ok": True, "image": got}


@router.post("/api/library/images/delete")
def delete(body: FormIn, c: Ctx = Depends(signed_in)):
    """Delete an image or an NKP version that no cluster uses: POST /api/library/images/delete."""
    f = body.form
    registry.remove(c, str(f.get("name") or ""), str(f.get("tag") or ""), str(f.get("version") or ""), str(f.get("to") or "own"))
    c.s.commit()
    return {"ok": True}


@router.post("/api/library/images/account")
def account(body: FormIn, c: Ctx = Depends(signed_in)):
    """The account of a folder, for those who upload there: POST /api/library/images/account. Activity: "Registry password shown"."""
    out = registry.team_password(c, str(body.form.get("folder") or ""))
    c.s.commit()
    return out


# ---------- Administration, Software library


@router.get("/api/admin/library/registry")
def look(c: Ctx = Depends(admin)):
    """The registry, Docker Hub, the other registries, the rights: GET /api/admin/library/registry."""
    return registry.admin_view(c.s) | {"maint": c.is_maint, "runs": relay.ready() and "hub-login" in (nkpfirst.hello().get("runs") or [])}


@router.post("/api/admin/library/registry/test")
def test(c: Ctx = Depends(admin)):
    """Test it: POST /api/admin/library/registry/test. A small image is written, read and removed."""
    why = registry.test(c)
    c.s.commit()
    return {"ok": not why, "why": why}


@router.put("/api/admin/library/registry/hub")
def hub(body: FormIn, c: Ctx = Depends(admin)):
    """The account of Docker Hub: PUT /api/admin/library/registry/hub. Tried first. Activity: "Docker Hub account changed"."""
    was = registry.setting(c.s)["hub"]["server"]
    why = registry.save_hub(c, body.form)
    if "refused" in why:
        raise Stop(400, why)
    if was or registry.setting(c.s)["hub"]["server"]:
        try:
            nkpfirst.hub_server(c)
        except Refused as e:
            why = f"{why} {e}".strip()
    c.s.commit()
    return {"ok": True, "why": why}


@router.put("/api/admin/library/registry/rbac")
def rbac(body: FormIn, c: Ctx = Depends(admin)):
    """Who does what with the images: PUT /api/admin/library/registry/rbac."""
    registry.save_rbac(c, [x for x in body.form.get("rows") or [] if isinstance(x, dict)])
    c.s.commit()
    return {"ok": True}


@router.put("/api/admin/library/registry/other")
def other(body: FormIn, c: Ctx = Depends(admin)):
    """Another registry, tried first: PUT /api/admin/library/registry/other."""
    i = registry.save_other(c, body.form)
    c.s.commit()
    return {"ok": True, "id": i}


@router.post("/api/admin/library/registry/password")
def password(body: FormIn, c: Ctx = Depends(admin)):
    """A new password for an account of the registry, or the one of registry-pull shown: POST /api/admin/library/registry/password."""
    if body.form.get("show"):
        v = registry.pull_password(c)
        c.s.commit()
        return {"ok": True, "value": v}
    registry.renew(c, str(body.form.get("name") or ""), bool(body.form.get("sure")))
    c.s.commit()
    return {"ok": True, "value": ""}
