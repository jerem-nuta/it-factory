"""2.7d: Administration, Kubernetes, the machines for nkp. See nkpbox.py. Admins only."""

from fastapi import Depends
from pydantic import BaseModel, Field

from .. import nkpbox
from ..answer import APIRouter
from ..core import Ctx, admin

router = APIRouter()


class BoxIn(BaseModel):
    """A machine: its name, its address and port, the user and what was typed for it, the SSH key that was compared, its Prism Centrals, a version."""

    form: dict = Field(default_factory=dict)


@router.get("/api/admin/nkp-machines")
def machines(c: Ctx = Depends(admin)):
    """The machines for nkp, with what each one has and runs: GET /api/admin/nkp-machines. Admins only."""
    return nkpbox.view(c)


@router.post("/api/admin/nkp-machines/key")
def key(body: BoxIn, c: Ctx = Depends(admin)):
    """The SSH key a machine shows, before anything is sent to it: POST /api/admin/nkp-machines/key. Admins only."""
    return nkpbox.KEY(str(body.form.get("host") or "").strip().lower(), int(body.form.get("port") or 22))


@router.post("/api/admin/nkp-machines/look")
def look(body: BoxIn, c: Ctx = Depends(admin)):
    """What a machine has, read with what was typed: POST /api/admin/nkp-machines/look. Nothing is written there, nothing typed is kept."""
    return nkpbox.look(c, body.form)


@router.post("/api/admin/nkp-machines")
def setup(body: BoxIn, c: Ctx = Depends(admin)):
    """Set it up: POST /api/admin/nkp-machines. Activity: "NKP machine added", then "NKP machine ready" or "NKP machine not set up"."""
    return {"ok": True, "id": nkpbox.setup(c, body.form)}


@router.put("/api/admin/nkp-machines/{machine_id}")
def change(machine_id: str, body: BoxIn, c: Ctx = Depends(admin)):
    """The Prism Centrals it works for: PUT /api/admin/nkp-machines/{machine_id}. Activity: "NKP machine changed"."""
    nkpbox.change(c, machine_id, body.form)
    c.s.commit()
    return {"ok": True}


@router.post("/api/admin/nkp-machines/{machine_id}/{what}")
def act(machine_id: str, what: str, body: BoxIn, c: Ctx = Depends(admin)):
    """Look again, stop (its job), clean, version, drop or leave: POST /api/admin/nkp-machines/{machine_id}/{what}."""
    nkpbox.act(c, machine_id, what, str(body.form.get("version") or ""))
    return {"ok": True}
