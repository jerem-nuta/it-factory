"""2.7b: what the page Kubernetes changes, and Administration, Kubernetes. See nkpmake.py and nkpfirst.py. The right is checked inside, cluster by cluster."""

from fastapi import Depends, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from .. import nkpfirst, nkpmake
from ..answer import APIRouter
from ..core import Ctx, Stop, admin, signed_in

router = APIRouter()


class ChangeIn(BaseModel):
    """A change: its kind (nodes, pool, upgrade, cluster, first), its form, checked field by field, and why."""

    kind: str = Field(max_length=10)
    form: dict = Field(default_factory=dict)
    why: str = Field("", max_length=1000)


class AnswerIn(BaseModel):
    """The reason of a refusal."""

    reason: str = Field("", max_length=500)


class RulesIn(BaseModel):
    """The rights by management cluster, and the environments where another person approves."""

    rows: dict[str, list[dict]] = Field(default_factory=dict)
    approve: dict[str, bool] = Field(default_factory=dict)


class WriterIn(BaseModel):
    """The token of the account that writes; empty: taken away."""

    token: str = Field("", max_length=5000)


@router.get("/api/kubernetes/choices")
def choices(kind: str = Query(max_length=10), ref: str = Query("", max_length=300), c: Ctx = Depends(signed_in)):
    """What the form of an upgrade or of a new cluster offers: GET /api/kubernetes/choices?kind=&ref=."""
    return nkpmake.choices(c, kind, ref)


@router.get("/api/kubernetes/found")
def found(kind: str = "cluster", pc: str = "", pe: str = "", boss: str = "", version: str = "", subnet: str = "", n: int = 0, c: Ctx = Depends(signed_in)):
    """What the form of a new cluster finds by itself: GET /api/kubernetes/found. The versions, the node images of the Prism Central, a subnet and addresses."""
    return nkpmake.found(c, {"kind": kind, "pc": pc, "pe": pe, "boss": boss, "version": version, "subnet": subnet, "n": n})


class UsualIn(BaseModel):
    """The usual choices for new clusters: by cluster of Nutanix its subnet, its fixed addresses, its container and project; and what people may change."""

    clusters: dict = Field(default_factory=dict)
    lb: int = 10
    subnet: bool = True
    type: bool = True


@router.get("/api/admin/kubernetes/usual")
def usual(c: Ctx = Depends(admin)):
    """The usual choices for new clusters: GET /api/admin/kubernetes/usual. Admins only."""
    from .. import nkpform

    got = nkpmake.choices(c, "first")
    return nkpform.usual(c.s) | {"pcs": got["pcs"]}


@router.put("/api/admin/kubernetes/usual")
def save_usual(body: UsualIn, c: Ctx = Depends(admin)):
    """Save them: PUT /api/admin/kubernetes/usual. Activity: "Usual choices for new clusters changed"."""
    from .. import nkpform

    nkpform.save_usual(c, body.model_dump())
    c.s.commit()
    return {"ok": True}


@router.post("/api/kubernetes/look")
def look(body: ChangeIn, c: Ctx = Depends(signed_in)):
    """What a change would write, checked now: POST /api/kubernetes/look. It writes nothing."""
    return nkpmake.plan(c, body.kind, body.form).view()


@router.get("/api/kubernetes/changes")
def changes(cluster: str = Query("", max_length=80), c: Ctx = Depends(signed_in)):
    """The last changes this person may see: GET /api/kubernetes/changes."""
    return {"rows": nkpmake.listed(c, cluster)}


@router.post("/api/kubernetes/changes")
def submit(body: ChangeIn, c: Ctx = Depends(signed_in)):
    """The last button: POST /api/kubernetes/changes. Checked again, then written, or kept for the approval. Activity: "Kubernetes change asked"."""
    return {"ok": True, "id": nkpmake.submit(c, body.kind, body.form, body.why).id}


@router.get("/api/kubernetes/changes/{change_id}")
def change(change_id: str, c: Ctx = Depends(signed_in)):
    """One change, with its steps: GET /api/kubernetes/changes/{change_id}."""
    return nkpmake.view(c, nkpmake.get(c, change_id), True)


@router.post("/api/kubernetes/changes/{change_id}/{what}")
def act(change_id: str, what: str, body: AnswerIn, c: Ctx = Depends(signed_in)):
    """Approve, refuse, take back, or clean up: POST /api/kubernetes/changes/{change_id}/{what}."""
    if what in ("approve", "refuse"):
        nkpmake.answer(c, change_id, what == "approve", body.reason)
    elif what == "cancel":
        nkpmake.cancel(c, change_id)
    elif what == "clean" and c.is_admin:
        nkpfirst.clean(c, nkpmake.get(c, change_id, True))
    else:
        raise Stop(404, "There is no such button.")
    c.s.commit()
    return {"ok": True}


@router.get("/api/kubernetes/changes/{change_id}/runbook")
def runbook(change_id: str, c: Ctx = Depends(signed_in)):
    """The runbook of a first cluster, without a password: GET /api/kubernetes/changes/{change_id}/runbook."""
    x = nkpmake.get(c, change_id)
    if x.kind != "first":
        raise Stop(404, "This change has no runbook.")
    return PlainTextResponse(nkpfirst.runbook(x), headers={"Content-Disposition": f'attachment; filename="{x.cluster}.md"', "Cache-Control": "no-store"})


@router.get("/api/admin/kubernetes")
def rules(c: Ctx = Depends(admin)):
    """Administration, Kubernetes: the rights, the two accounts, the approvals: GET /api/admin/kubernetes. Admins only."""
    return nkpmake.admin_view(c.s, c)


@router.put("/api/admin/kubernetes")
def save_rules(body: RulesIn, c: Ctx = Depends(admin)):
    """Keep them: PUT /api/admin/kubernetes. Admins only. Activity: "Kubernetes rights changed"."""
    nkpmake.save_rules(c, body.rows, body.approve)
    c.s.commit()
    return {"ok": True}


@router.put("/api/admin/kubernetes/{source_id}/writer")
def writer(source_id: str, body: WriterIn, c: Ctx = Depends(admin)):
    """The account that writes on a management cluster, tried first: PUT /api/admin/kubernetes/{source_id}/writer. Admins only."""
    who = nkpmake.save_writer(c, source_id, body.token)
    c.s.commit()
    return {"ok": True, "user": who}


@router.post("/api/admin/kubernetes/server")
def server(c: Ctx = Depends(admin)):
    """Look at this server again, for the first cluster: POST /api/admin/kubernetes/server. Admins only."""
    nkpfirst.ask(c.s, "look", "This server, looked at", c.me, c.name)
    c.s.commit()
    return {"ok": True}
