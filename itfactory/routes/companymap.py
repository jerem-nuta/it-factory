"""2.3c: the map of the whole company, for everyone signed in. What each answer holds is cut for the person (itfactory/companymap.py).

Places are given by their id as a query parameter: the sites drawn from the regions of the Prism Centrals have ids such as
"vs:Paris · DC1" until an admin types the places.
"""

from fastapi import Depends
from pydantic import BaseModel, Field

from ..answer import APIRouter
from .. import companymap as m
from ..core import Ctx, Stop, admin, signed_in

router = APIRouter(prefix="/api/map")


def _found(x: dict) -> dict:
    if x.get("missing"):
        raise Stop(404, "This is not on the map, or not for you.")
    return x


@router.get("/world")
def world(c: Ctx = Depends(signed_in)):
    """The whole company: GET /api/map/world."""
    return m.world(c)


@router.get("/region")
def region(id: str, c: Ctx = Depends(signed_in)):  # noqa: A002  the place's id
    """One region: GET /api/map/region?id=."""
    return _found(m.region(c, id[:200]))


@router.get("/site")
def site(id: str, view: str = "logical", c: Ctx = Depends(signed_in)):  # noqa: A002
    """One site, logical or physical: GET /api/map/site?id=&view=logical|physical."""
    return _found(m.site(c, id[:200], "physical" if view == "physical" else "logical"))


@router.get("/rack")
def rack(id: str, c: Ctx = Depends(signed_in)):  # noqa: A002
    """One rack, unit by unit (admins): GET /api/map/rack?id=."""
    x = _found(m.rack(c, id[:200]))
    if x.get("refused"):
        raise Stop(403, x["refused"])
    return x


@router.get("/apps")
def apps(c: Ctx = Depends(signed_in)):
    """2.5e, the Application view: the databases by engine, the applications and the namespaces: GET /api/map/apps."""
    from .. import views
    return views.board(c)


@router.get("/focus")
def focus(ref: str, depth: int = 1, c: Ctx = Depends(signed_in)):
    """Focus on a component (c:<id>) or a VM (v:<cluster id>:<VM id>): GET /api/map/focus?ref=&depth=1|2."""
    return _found(m.focus(c, ref[:200], 2 if depth >= 2 else 1))


@router.get("/find")
def find(q: str = "", c: Ctx = Depends(signed_in)):
    """Go to: GET /api/map/find?q=."""
    return m.find(c, q)


@router.get("/group")
def group(key: str, value: str, c: Ctx = Depends(signed_in)):
    """The VMs of an AppType, an owner, a project or a system: GET /api/map/group?key=AppType|Owner|Project|System&value=."""
    if key not in ("AppType", "Owner", "Project", "System"):
        raise Stop(400, "Group by AppType, Owner, Project or System.")
    return m.group(c, key, value[:120])


@router.get("/talk")
def talk(id: str, by: str = "site", c: Ctx = Depends(signed_in)):  # noqa: A002
    """Who can talk in a region, by site or by environment: GET /api/map/talk?id=&by=site|env."""
    return _found(m.talk(c, id[:200], "env" if by == "env" else "site"))


# ---------- 2.4d: inside a Kubernetes cluster (k8sinv.py)

@router.get("/k8s")
def k8s(id: str, view: str = "", ns: str = "", c: Ctx = Depends(signed_in)):  # noqa: A002  the cluster's id in Security
    """Inside a cluster: GET /api/map/k8s?id=&view=nodes|ns&ns=. The nodes for admins and the Security right; the namespaces of a team for it."""
    from .. import k8sinv
    return k8sinv.view(c, id[:40], "nodes" if view == "nodes" else "ns", ns[:253])


class NsTeam(BaseModel):
    """A namespace given to a team; team empty: the label team= decides again."""
    id: str = Field(max_length=40)
    ns: str = Field(max_length=253)
    team: str = Field("", max_length=32)


@router.put("/k8s/team")
def k8s_team(body: NsTeam, c: Ctx = Depends(admin)):
    """Give a namespace to a team: PUT /api/map/k8s/team. Admins only. Activity: "Namespace given to a team"."""
    from .. import k8sinv
    return k8sinv.set_team(c, body.id, body.ns, body.team)
