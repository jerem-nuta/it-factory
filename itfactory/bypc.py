"""2.6c: what a Prism Central gives to what it manages, by itself.

Jerem, 20 December 2026, 21:46: "If we add a prism central and the clusters managed through it should go directly with the tag and environment";
21:48: "this category should be automatic if possible".

- **Its environment** goes to its clusters that have none, and to their nodes and CVMs: at each reading, and when it changes on the Prism
  Central. A cluster keeps the mark "envBy": the Prism Central gave it. An environment an admin types on the cluster takes the mark off, and
  stays. The environment of a VM was already its category Environment in Prism Central, or else its cluster's.
- **Its region** was already the site of its clusters, their nodes and VMs (companymap.site_of); from 2.6c also of an NDB whose databases run
  there, and of what an NDB deployed.
- **Its categories** are given by tags.py.
Nothing is written in Prism Central.
"""

from sqlalchemy import select

from .tables import Element

BY = "envBy"


def managed(s, pc: Element) -> list[Element]:
    """The clusters this Prism Central manages, as its readings say."""
    from .prism import NX_KINDS

    return [e for e in s.scalars(select(Element).where(Element.kind.in_(NX_KINDS))) if (e.meta or {}).get("pc") == pc.id]


def give_env(s, pc: Element) -> list[str]:
    """Its environment on its clusters that have none, or that it gave one before; their parts follow. Gives the names of the clusters changed."""
    if pc.kind != "Prism Central":
        return []
    out = []
    for cl in managed(s, pc):
        mine = (cl.meta or {}).get(BY) == pc.id
        if (cl.env and not mine) or (cl.env == pc.env and (mine or not pc.env)):
            continue
        old = cl.env
        cl.env = pc.env
        cl.meta = {k: v for k, v in (cl.meta or {}).items() if k != BY} | ({BY: pc.id} if pc.env else {})
        for x in s.scalars(select(Element).where(Element.part == cl.id)):
            if not x.env or x.env == old:
                x.env = pc.env
        out.append(cl.name)
    return out


def typed(e: Element, env: str) -> None:
    """An admin typed the environment of a cluster: it is its own now, and the Prism Central does not change it any more."""
    if env != e.env and (e.meta or {}).get(BY):
        e.meta = {k: v for k, v in e.meta.items() if k != BY}
