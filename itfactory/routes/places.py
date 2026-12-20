"""2.3c, Administration, Places and links: the places of the map of the whole company.

The regions, sites, rooms, rows and racks, the lines between regions and sites, and where each component is (its place, its
units in a rack, its team).

The page sends the whole tree and every line at once (typed, or read from a CSV file in the browser); the server checks all of
it and saves it in one step. A place that goes away takes its components out of it only when the admin confirms.
"""

from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import select

from ..answer import APIRouter
from .. import companymap as m
from ..core import Ctx, Stop, admin
from ..tables import Element, Place, PlaceLink, Team, new_id

router = APIRouter(prefix="/api")
MAX_PLACES, MAX_LINKS = 3000, 1000


class PlaceIn(BaseModel):
    """A place as the page sends it."""

    id: str = Field(default="", max_length=40)  # empty or "new:<n>" for a new one
    kind: str = Field(max_length=8)
    name: str = Field(max_length=200)
    parent: str = Field(default="", max_length=40)
    meta: dict = Field(default_factory=dict)
    sort: int = 0


class LinkIn(BaseModel):
    """A line as the page sends it."""

    id: str = Field(default="", max_length=40)
    a: str = Field(max_length=40)
    b: str = Field(max_length=40)
    kind: str = Field(default="dedicated", max_length=10)
    provider: str = Field(default="", max_length=200)
    bw: int = 0
    lat: float | None = None
    use: int | None = None
    pair: str = Field(default="", max_length=100)
    a_dev: str = Field(default="", max_length=40)
    b_dev: str = Field(default="", max_length=40)
    note: str = Field(default="", max_length=400)


class PlacesIn(BaseModel):
    """Every place and every line."""

    places: list[PlaceIn] = Field(default_factory=list, max_length=MAX_PLACES)
    links: list[LinkIn] = Field(default_factory=list, max_length=MAX_LINKS)
    confirm: bool = False


def _text(v, n: int) -> str:
    return " ".join(str(v or "").split())[:n]


def _meta(kind: str, x: dict) -> dict:
    """Only the fields each kind of place has, cleaned."""
    if kind == "region":
        countries = x.get("countries") or []
        countries = [_text(c, 60) for c in (countries if isinstance(countries, list) else str(countries).split(","))]
        return {"countries": [c for c in countries if c][:40], "owners": _text(x.get("owners"), 200)}
    if kind == "site":
        t = str(x.get("type") or "dc")
        if t not in m.SITE_TYPES:
            raise Stop(400, f"A site is a datacenter, a cloud, an edge site or an office, not {t}.")
        return {"type": t, "city": _text(x.get("city"), 80), "metro": _text(x.get("metro"), 60), "provider": _text(x.get("provider"), 80)}
    if kind == "rack":
        try:
            u = int(x.get("u") or 42)
        except (TypeError, ValueError):
            raise Stop(400, "The height of a rack is a number of units.") from None
        if not 1 <= u <= 60:
            raise Stop(400, "A rack has 1 to 60 units.")
        return {"u": u}
    return {}


def view(s) -> dict:
    """The places and lines, for the admins' state."""
    return {"places": [{"id": p.id, "kind": p.kind, "name": p.name, "parent": p.parent, "meta": p.meta or {}, "sort": p.sort}
                       for p in s.scalars(select(Place).order_by(Place.sort, Place.name))],
            "links": [{"id": x.id, "a": x.a, "b": x.b, "kind": x.kind, "provider": x.provider, "bw": x.bw, "lat": x.lat, "use": x.use, "pair": x.pair,
                       "aDev": x.a_dev, "bDev": x.b_dev, "note": x.note} for x in s.scalars(select(PlaceLink))],
            "kinds": m.LINE_KINDS, "siteTypes": m.SITE_TYPES}


@router.put("/places")
def save(body: PlacesIn, c: Ctx = Depends(admin)):
    """Save every place and line: PUT /api/places {places, links, confirm}. Admins."""
    s = c.s
    before = {p.id: p for p in s.scalars(select(Place))}
    ids: dict[str, str] = {}
    for x in body.places:
        if x.id and not x.id.startswith("new:") and x.id not in before:
            raise Stop(400, "A place to change no longer exists. Open the page again.")
        if x.id in ids:
            raise Stop(400, "The same place is sent twice.")
        ids[x.id or f"new:{len(ids)}"] = x.id if x.id in before else new_id()
    rows = []
    for k, x in zip(ids, body.places, strict=True):
        if x.kind not in m.KINDS:
            raise Stop(400, f"A place is a region, a site, a room, a row or a rack, not {x.kind}.")
        name = _text(x.name, 80)
        if not name:
            raise Stop(400, f"Every {x.kind} needs a name.")
        parent = ids.get(x.parent, x.parent) if x.parent else ""
        rows.append({"key": k, "id": ids[k], "kind": x.kind, "name": name, "parent": parent, "meta": _meta(x.kind, x.meta), "sort": len(rows)})  # the order sent
    by = {r["id"]: r for r in rows}
    seen_names = set()
    for r in rows:
        p = by.get(r["parent"]) if r["parent"] else None
        if r["parent"] and p is None:
            raise Stop(400, f"{r['name']}: the place it is in is not on the list.")
        if (p["kind"] if p else "") not in m.PARENTS[r["kind"]]:
            where = {"region": "at the top", "site": "in a region", "room": "in a site", "row": "in a site or a room", "rack": "in a site, a room or a row"}[r["kind"]]
            raise Stop(400, f"{r['name']}: a {r['kind']} goes {where}.")
        key = (r["parent"], r["name"].lower())
        if key in seen_names:
            raise Stop(400, f"Two places named {r['name']} in the same place.")
        seen_names.add(key)
    links = []
    for x in body.links:
        a, b = ids.get(x.a, x.a), ids.get(x.b, x.b)
        if a not in by or b not in by or by[a]["kind"] not in ("region", "site") or by[b]["kind"] not in ("region", "site"):
            raise Stop(400, "A line goes between two regions or two sites on the list.")
        if a == b:
            raise Stop(400, f"A line of {by[a]['name']} must go to another place.")
        if x.kind not in m.LINE_KINDS:
            raise Stop(400, f"A line is one of: {', '.join(m.LINE_KINDS.values())}.")
        if x.bw < 0 or x.bw > 10_000_000 or (x.lat is not None and not 0 <= x.lat <= 10_000) or (x.use is not None and not 0 <= x.use <= 100):
            raise Stop(400, f"Line {by[a]['name']} to {by[b]['name']}: bandwidth in Mbit/s, latency in ms, use in %.")
        for d in (x.a_dev, x.b_dev):
            if d and s.get(Element, d) is None:
                raise Stop(400, "A device at the end of a line is not a component.")
        links.append(PlaceLink(id=x.id if x.id and not x.id.startswith("new:") else new_id(), a=a, b=b, kind=x.kind, provider=_text(x.provider, 80), bw=x.bw, lat=x.lat,
                               use=x.use, pair=_text(x.pair, 40), a_dev=x.a_dev, b_dev=x.b_dev, note=_text(x.note, 200)))
    gone = set(before) - set(by)
    placed = [e for e in s.scalars(select(Element).where(Element.place.in_(gone)))] if gone else []
    if placed and not body.confirm:
        raise Stop(409, f"{len(placed)} component(s) are in the places you remove: " + ", ".join(sorted(e.name for e in placed)[:10])
                   + (" and more" if len(placed) > 10 else "") + ". Confirm to take them out of their place.", components=[e.name for e in placed][:200])
    for e in placed:
        e.place, e.u = "", None
    changed = 0
    for r in rows:
        p = before.get(r["id"])
        if p is None:
            s.add(Place(id=r["id"], kind=r["kind"], name=r["name"], parent=r["parent"], meta=r["meta"], sort=r["sort"]))
        elif (p.kind, p.name, p.parent, p.meta, p.sort) != (r["kind"], r["name"], r["parent"], r["meta"], r["sort"]):
            p.kind, p.name, p.parent, p.meta, p.sort = r["kind"], r["name"], r["parent"], r["meta"], r["sort"]
            changed += 1
    for pid in gone:
        s.delete(before[pid])
    old_links = list(s.scalars(select(PlaceLink)))
    for x in old_links:
        s.delete(x)
    s.flush()
    s.add_all(links)
    added = len([r for r in rows if r["id"] not in before])
    c.audit("Places changed", f"{len(rows)} place(s), {len(links)} line(s)",
            f"{added} added, {changed} changed, {len(gone)} removed" + (f"; taken out of their place: {', '.join(e.name for e in placed)}" if placed else ""))
    return c.done()


class WhereRow(BaseModel):
    """Where one component is."""

    id: str = Field(max_length=40)
    place: str = Field(default="", max_length=40)
    u: int | None = None
    uh: int = 1
    team: str = Field(default="", max_length=40)


class WhereIn(BaseModel):
    """Where some components are."""

    rows: list[WhereRow] = Field(max_length=5000)


@router.get("/places/stands")
def stands(c: Ctx = Depends(admin)):
    """What each component that is not physical is, and what it runs on: GET /api/places/stands. Admins. A component not listed goes in a rack."""
    w = m.World(c)
    return {"rows": {e.id: x for e in w.els.values() if (x := w.stands(e))["as"] != "device"}}


def _fits(w: m.World, e: Element, p: Place) -> None:
    """Only what is physical goes in a rack (Jerem, 18 December 14:50); a CVM is where its node is, and any other VM where its cluster is."""
    on = w.stands(e)
    if on["as"] == "node":
        raise Stop(400, f"{e.name} is a virtual machine: it is where its node is. Place {on['name']}.")
    if on["as"] != "device" and p.kind in ("rack", "row"):
        why = {"vm": f"it is a virtual machine of {on.get('name')}: it is where this cluster is", "virtual": "it is a virtual machine: choose a site or a room",
               "group": "it is made of other components: choose a site or a room, and place its nodes, hosts or switches in the racks"}[on["as"]]
        raise Stop(400, f"Only what is physical goes in a rack. {e.name}: {why}.")


@router.put("/places/where")
def where(body: WhereIn, c: Ctx = Depends(admin)):
    """Where components are: PUT /api/places/where {rows: [{id, place, u, uh, team}]}. Admins.

    What is physical goes in any place, the rest in a site or a room, and a CVM nowhere: it is on its node (2.5a). Units only in a rack,
    inside its height, and never over another component's units.
    """
    s = c.s
    w = m.World(c)
    places = {p.id: p for p in s.scalars(select(Place))}
    teams = {t.id: t.name for t in s.scalars(select(Team))}
    els = {e.id: e for e in s.scalars(select(Element))}
    sent = {}
    for r in body.rows:
        e = els.get(r.id)
        if e is None:
            raise Stop(400, "A component on the list no longer exists. Open the page again.")
        if r.place and r.place not in places:
            raise Stop(400, f"{e.name}: its place does not exist.")
        if r.place:
            _fits(w, e, places[r.place])
        if r.team and r.team not in teams:
            raise Stop(400, f"{e.name}: its team does not exist.")
        if r.u is not None:
            p = places.get(r.place)
            if p is None or p.kind != "rack":
                raise Stop(400, f"{e.name}: units are given in a rack only.")
            size = int((p.meta or {}).get("u") or 42)
            if not 1 <= r.u or r.u + max(1, r.uh) - 1 > size or not 1 <= r.uh <= 20:
                raise Stop(400, f"{e.name}: units {r.u} to {r.u + max(1, r.uh) - 1} are not inside {p.name} ({size} units).")
        sent[e.id] = r
    # units taken in each rack, by what is not sent and by what is
    taken: dict[str, dict[int, str]] = {}
    for e in els.values():
        r = sent.get(e.id)
        if r is None and e.id in w.els and w.stands(e)["as"] != "device":
            continue  # a VM left in a rack before 2.5a takes no unit there
        place, u, uh = (r.place, r.u, max(1, r.uh)) if r else (e.place, e.u, max(1, e.uh or 1))
        if u is not None and place:
            for k in range(u, u + uh):
                other = taken.setdefault(place, {}).get(k)
                if other:
                    raise Stop(400, f"Unit {k} of {places[place].name if place in places else 'a rack'} holds {els[other].name} and {e.name}.")
                taken[place][k] = e.id
    moved = []
    for eid, r in sent.items():
        e = els[eid]
        new = (r.place, r.u, max(1, r.uh), r.team)
        if (e.place, e.u, e.uh or 1, e.team) != new:
            e.place, e.u, e.uh, e.team = new
            moved.append(e.name)
    if moved:
        c.audit("Components placed", ", ".join(moved[:20]) + (f" and {len(moved) - 20} more" if len(moved) > 20 else ""), f"{len(moved)} component(s)")
    return c.done(moved=len(moved))


@router.post("/places/from-prism")
def from_prism(c: Ctx = Depends(admin)):
    """Make the places the map draws from the regions of the Prism Centrals real: POST /api/places/from-prism. Admins.

    Each region text ("Paris · DC1") becomes a site in a region named by its first part; each Prism Central is put in its site.
    Places that exist already are kept; nothing is removed.
    """
    s = c.s
    places = list(s.scalars(select(Place)))
    regions = {p.name.lower(): p for p in places if p.kind == "region"}
    sites = {(p.parent, p.name.lower()): p for p in places if p.kind == "site"}
    made, put = [], []
    for e in s.scalars(select(Element).where(Element.kind == "Prism Central")):
        t = " ".join(str((e.meta or {}).get("region") or "").split())[:80]
        if not t:
            continue
        reg = t.split(" · ")[0].strip() if " · " in t else t
        r = regions.get(reg.lower())
        if r is None:
            r = Place(id=new_id(), kind="region", name=reg[:80], parent="", meta={"countries": [], "owners": ""}, sort=0)
            s.add(r)
            regions[reg.lower()] = r
            made.append(f"region {reg}")
        x = sites.get((r.id, t.lower()))
        if x is None:
            x = Place(id=new_id(), kind="site", name=t, parent=r.id, meta={"type": "dc", "city": "", "metro": "", "provider": ""}, sort=0)
            s.add(x)
            sites[(r.id, t.lower())] = x
            made.append(f"site {t}")
        if not e.place:
            e.place = x.id
            put.append(e.name)
    if not made and not put:
        raise Stop(400, "No Prism Central has a region that is not a place already. Give each one a region in Components, Edit.")
    c.audit("Places made from Prism Central regions", ", ".join(made) or "none", f"Prism Centrals placed: {', '.join(put) or 'none'}")
    return c.done(made=len(made), placed=len(put))
