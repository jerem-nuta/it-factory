"""2.7a: the page Kubernetes of Applications (nkp.py). Reading only: nothing here changes a cluster. The menu decides who gets an answer (menus.py)."""

from fastapi import Depends, Query
from pydantic import BaseModel, Field

from .. import nkp
from ..answer import APIRouter
from ..core import Ctx, Stop, admin, signed_in

router = APIRouter(prefix="/api/kubernetes")


@router.get("")
def clusters(c: Ctx = Depends(signed_in)):
    """The clusters this person may see: GET /api/kubernetes. Their versions, their nodes as they were a minute ago, and what needs someone."""
    return nkp.listed(c)


@router.get("/one")
def cluster(ref: str = Query(max_length=300), c: Ctx = Depends(signed_in)):
    """One cluster: GET /api/kubernetes/one?ref=. Its pools, its nodes, the namespaces this person may see, its last upgrade."""
    return nkp.one(c, ref)


class Ref(BaseModel):
    """The cluster of a request; empty for all of them."""
    ref: str = Field("", max_length=300)


@router.post("/read")
def read(body: Ref, c: Ctx = Depends(signed_in)):
    """Read now: POST /api/kubernetes/read. Admins and the Security right. Activity: "Kubernetes read now"."""
    if not (c.is_admin or c.is_security):
        raise Stop(403, "The state of the nodes is read every minute by itself. Admins and the Security right read the rest now.")
    return {"ok": True, "bad": nkp.read_now(c, body.ref)}


@router.post("/add")
def add(body: Ref, c: Ctx = Depends(admin)):
    """Add a cluster that its management cluster has to Components: POST /api/kubernetes/add. Admins only. Activity: "Component added"."""
    i = nkp.add(c, body.ref)
    c.s.commit()
    return {"ok": True, "id": i}
