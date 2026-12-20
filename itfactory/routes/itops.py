"""2.5a, IT operations: the addresses of Administration, IT operations. Admins only; see itops.py and itopsplan.py."""

from fastapi import Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from ..answer import APIRouter
from .. import cleanask, itops, itopsask, itopsclean, itopsnet, itopsplan, itopsvc, prism, tasks
from ..core import Ctx, Stop, admin
from ..tables import Element, PrismChange

router = APIRouter(prefix="/api/itops")


class OpIn(BaseModel):
    """What an operation sends: its name, and its own form, checked by its planner."""
    model_config = ConfigDict(extra="allow")
    op: str = Field(max_length=20)
    why: str = Field("", max_length=2000)
    typed: str = Field("", max_length=200)
    demand: str = Field("", max_length=32)


class AnswerIn(BaseModel):
    """An approval (the name typed, for a delete) or a refusal (its reason)."""
    typed: str = Field("", max_length=200)
    reason: str = Field("", max_length=500)


class SettingsIn(BaseModel):
    """The account that writes, the environments where another admin approves, and what people may ask for."""
    acc: str = Field("", max_length=32)
    accVc: str | None = Field(None, max_length=32)  # 2.5d: the account that writes in vCenter; None: unchanged
    approve: dict[str, bool] = Field(default_factory=dict)
    sure: bool = False  # 2.6b: it may write, whatever its role in Prism Central says
    ask: dict | None = None  # {"policy", "container", "copies": offered in IT demands; "time"}; None: unchanged


class TestIn(BaseModel):
    """The account to try; vc: on the vCenters (2.5d)."""
    acc: str = Field("", max_length=32)
    vc: bool = False


def _body(x: OpIn) -> dict:
    return x.model_dump()


def _all(c: Ctx, **more):
    c.s.flush()
    return c.done(itops=itops.everything(c), **more)


@router.get("")
def home(c: Ctx = Depends(admin)):
    """The page IT operations: its settings, the changes, the number to approve: GET /api/itops. Admins only."""
    return itops.everything(c)


@router.get("/names")
def names(c: Ctx = Depends(admin)):
    """Same name on every cluster: the subnets by VLAN and the storage containers, on every AHV cluster: GET /api/itops/names. Admins only.

    "reading": how many Prism Centrals are being read now; the page waits for them after Read now, then shows what they say.
    """
    pcs = c.s.scalars(select(Element.id).where(Element.kind == "Prism Central"))
    return itopsplan.names_view(c) | {"reading": sum(1 for i in pcs if tasks.live(c.s, "prism", i) is not None)}


class LockIn(BaseModel):
    """2.5d: a line of Same name on every cluster that stays as it is, and why."""
    key: str = Field(min_length=1, max_length=100)
    why: str = Field("", max_length=300)
    on: bool = True


@router.put("/names/lock")
def lock(body: LockIn, c: Ctx = Depends(admin)):
    """Leave the names of a VLAN or of a container as they are, or allow their change again: PUT /api/itops/names/lock. Admins only.

    Activity: "Names left as they are", "Names may change again".
    """
    itopsplan.lock(c, body.key, body.why, body.on)
    c.s.commit()
    return names(c)


@router.get("/unused")
def unused(c: Ctx = Depends(admin)):
    """2.5d, Clean up: what nothing uses on every Prism Central, from the last readings: GET /api/itops/unused. Admins only."""
    return itopsclean.unused(c)


@router.get("/places")
def places(ids: str = Query("", max_length=2000), c: Ctx = Depends(admin)):
    """2.5d, where subnets of Network are, to choose where to delete them: GET /api/itops/places?ids=a,b. Admins only."""
    return itopsclean.places(c, [x for x in ids.split(",") if x])


@router.get("/switches")
def switches(c: Ctx = Depends(admin)):
    """2.5d, New subnet: the virtual switches of every cluster, and the clusters of vCenter: GET /api/itops/switches. Admins only."""
    return itopsnet.switches(c)


@router.get("/lists")
def lists(c: Ctx = Depends(admin)):
    """What the forms of the operations offer: GET /api/itops/lists. Admins only."""
    return itopsplan.lists(c)


@router.get("/vms")
def vms(q: str = Query("", max_length=200), pc: str = Query("", max_length=32), cl: str = Query("", max_length=32), none: bool = False, some: bool = False,
        limit: int = Query(100, ge=1, le=20000), c: Ctx = Depends(admin)):
    """VMs for the forms, with their policies and plans: GET /api/itops/vms?q=...&pc=...&cl=...&none=true (in no security policy) or &some=true (in a policy or a plan). Admins only."""
    return itopsplan.find_vms(c, q, pc, cl, none, some, limit)


@router.get("/asked/{demand_id}")
def asked(demand_id: str, c: Ctx = Depends(admin)):
    """What an IT demand asks of an operation, to fill its form in: GET /api/itops/asked/{demand_id}. Admins only, once a manager approved."""
    return itopsask.asked(c, demand_id)


@router.post("/look")
def look(body: OpIn, c: Ctx = Depends(admin)):
    """What an operation would write, checked now in Prism Central: POST /api/itops/look. Admins only. It writes nothing."""
    return itopsplan.plan(c, body.op, _body(body)).view(c)


@router.post("/changes")
def submit(body: OpIn, c: Ctx = Depends(admin)):
    """The last button of an operation: POST /api/itops/changes. Admins only.

    Planned again, then kept as a change and begun; its steps that need another admin wait. Activity: "Prism Central change asked",
    then one line for each step.
    """
    x = itops.submit(c, body.op, _body(body))
    return _all(c, change=x.id)


@router.get("/changes/{change_id}")
def change(change_id: str, c: Ctx = Depends(admin)):
    """One change with its steps, and how far it is: GET /api/itops/changes/{change_id}. Admins only."""
    x = c.s.get(PrismChange, change_id)
    if x is None:
        raise Stop(404, "This change does not exist.")
    return itops.view(c, x, full=True)


@router.post("/changes/{change_id}/approve")
def approve(change_id: str, body: AnswerIn, c: Ctx = Depends(admin)):
    """Another admin approves: POST /api/itops/changes/{change_id}/approve. The change goes on by itself.

    Admins only, never the one who asked, never the emergency account. Activity: "Prism Central change approved".
    """
    itops.approve(c, change_id, body.typed)
    return _all(c)


@router.post("/changes/{change_id}/refuse")
def refuse(change_id: str, body: AnswerIn, c: Ctx = Depends(admin)):
    """Another admin refuses, with a reason: POST /api/itops/changes/{change_id}/refuse. Activity: "Prism Central change refused"."""
    itops.refuse(c, change_id, body.reason)
    return _all(c)


@router.post("/changes/{change_id}/cancel")
def cancel(change_id: str, c: Ctx = Depends(admin)):
    """The admin who asked takes it back, while it waits: POST /api/itops/changes/{change_id}/cancel. Activity: "Prism Central change taken back"."""
    itops.cancel(c, change_id)
    return _all(c)


@router.post("/changes/{change_id}/again")
def again(change_id: str, c: Ctx = Depends(admin)):
    """Go on from the step that stopped: POST /api/itops/changes/{change_id}/again. Activity: "Prism Central change written again"."""
    itops.again(c, change_id)
    return _all(c)


@router.post("/changes/{change_id}/stop")
def stop(change_id: str, c: Ctx = Depends(admin)):
    """Stop after the step, or the VM, in progress: POST /api/itops/changes/{change_id}/stop. Activity: "Prism Central change: stop asked"."""
    x = c.s.get(PrismChange, change_id)
    t = tasks.live(c.s, "itops", change_id) if x is not None else None
    if t is None:
        raise Stop(409, "This change is not running.")
    t.stop = True
    c.audit("Prism Central change: stop asked", f"{itops.label(x)}: {x.title}"[:400])
    return _all(c)


@router.post("/changes/{change_id}/back")
def back(change_id: str, c: Ctx = Depends(admin)):
    """Put the old names back, within 30 days: POST /api/itops/changes/{change_id}/back. A new change, checked and written at once."""
    y = itops.back(c, change_id)
    return _all(c, change=y.id)


@router.post("/changes/{change_id}/recreate")
def recreate(change_id: str, c: Ctx = Depends(admin)):
    """Create again what this change deleted: POST /api/itops/changes/{change_id}/recreate. A new change, written at once."""
    y = itops.recreate(c, change_id)
    return _all(c, change=y.id)


@router.put("/settings")
def settings(body: SettingsIn, c: Ctx = Depends(admin)):
    """The account that writes, the approval of each environment and what people may ask for: PUT /api/itops/settings. Admins only.

    Turning an approval off waits for another admin: it becomes a change to approve. Activity: "IT operations settings changed".
    """
    x = itops.save_settings(c, body.acc, body.approve, body.ask, body.accVc, body.sure)
    return _all(c, change=x.id if x is not None else "")


@router.post("/settings/test")
def test(body: TestIn, c: Ctx = Depends(admin)):
    """Sign in on each Prism Central with the account that writes, and ask its versions: POST /api/itops/settings/test. It writes nothing.

    vc: on each vCenter, with the rights the account has there (2.5d).
    """
    return {"rows": itopsvc.try_account(c.s, body.acc) if body.vc else itops.try_account(c, body.acc)}


@router.post("/read")
def read(c: Ctx = Depends(admin)):
    """Read every Prism Central again, now: POST /api/itops/read. Admins only."""
    todo = []
    for e in c.s.scalars(select(Element).where(Element.kind == "Prism Central")):
        if ((e.meta or {}).get("prism") or {}).get("acc") and tasks.live(c.s, "prism", e.id) is None:
            todo.append((prism.reading(c.s, e, c.me, c.name), e.id))
    if not todo:
        raise Stop(409, "A reading runs already, or no Prism Central has an account for its readings.")
    c.s.commit()
    prism.launch(todo)
    return _all(c, reading=len(todo))


# ---------- 2.5g: Clean up by owner, each owner confirms first


class CleanAskIn(BaseModel):
    """The rows of Clean up to ask their owners about."""

    model_config = ConfigDict(extra="forbid")
    keys: list[str] = Field(min_length=1, max_length=300)


@router.post("/unused/ask")
def unused_ask(body: CleanAskIn, c: Ctx = Depends(admin)):
    """2.5g: one question to each owner of the rows ticked, with only their own items: POST /api/itops/unused/ask. Admins only."""
    got = cleanask.ask(c, itopsclean.unused(c)["rows"], body.keys)
    c.s.commit()
    return got


@router.post("/unused/asks/{ask_id}/remind")
def unused_remind(ask_id: str, c: Ctx = Depends(admin)):
    """2.5g: remind an owner who has not answered. Admins only."""
    got = cleanask.remind(c, ask_id)
    c.s.commit()
    return got
