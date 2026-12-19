"""2.5g: who owns each thing that Clean up finds (Jerem, 19 December 10:04: "for the cleanup operation can you first create a list classified by the owner").

In this order, the first that names a person or a team of IT Factory wins:
1. Prism Central: the owner of a storage container, of a protection policy, of a category, of a recovery plan, the creator of a security policy;
2. IT Factory: the person a subnet was given to through a demand, the person who asked for the change of IT operations that made it;
3. the team that owns its cluster in Components (subnets, containers, volume groups);
4. nobody: the admins decide.
A name Prism gives that is no person here (such as admin) is said, and the next source is looked at.
"""

import re

from sqlalchemy import select

from .companymap import login_of
from .tables import Demand, Directory, Person, PrismChange, Team

MADE = {"subnet": ("subnet",), "container": ("container",), "policy": ("policy",), "protect": ("protect",), "plan": ("protect",), "category": ("policy", "protect")}


class Owners:
    """Read once for a list of Clean up."""

    def __init__(self, lab):
        self.lab, s = lab, lab.c.s
        self.people = {}  # login: (person id, name)
        for p in s.scalars(select(Person)):
            self.people.setdefault(login_of(p.id), (p.id, p.name or p.id))
        self.teams = {t.id: t.name for t in s.scalars(select(Team))}
        self.dirs = [d.name.lower() for d in s.scalars(select(Directory))]
        self.changes = list(s.scalars(select(PrismChange).where(PrismChange.st == "done").order_by(PrismChange.num.desc()).limit(2000)))
        self.subnets = {x.vlan: x for x in lab.subnets if x.vlan and x.given}

    def _users(self, pc) -> dict:
        return self.lab.w.pc_part(pc, "users").get("users") or {}

    def _prism(self, row: dict, pc) -> str:
        """The name Prism Central gives the owner of a row, or ""."""
        what, i, users = row["what"], row["id"], self._users(pc)
        if what == "container":
            cl = next((e for e in self.lab.cls if e.id == row.get("cl")), None)
            ref = next((x.get("owner") or "" for x in (self.lab.boxes(cl) if cl is not None else []) if x.get("id") == i), "")
        elif what == "protect":
            ref = next((x.get("owner") or "" for x in self.lab.pps(pc) if x.get("id") == i), "")
        elif what == "category":
            ref = (self.lab.w.pc_part(pc, "cats").get("owners") or {}).get(i, "")
        elif what == "policy":
            ref = next(((x.meta or {}).get("by") or "" for x in self.lab.sec.pols.values() if x.ext == i or x.id == row.get("ref")), "")
        elif what == "plan":
            ref = next((x.get("owner") or "" for _at, x in self.lab.plans() if x.get("id") == i), "")
        else:
            ref = ""
        return users.get(ref, ref) if ref else ""

    def person(self, name: str) -> tuple[str, str] | None:
        """(person id, name) for a name Prism gives: a person seen here, or a login of a directory of IT Factory, signed in or not yet.

        A person's id is login@directory (sign_in.py). A bare local account of Prism, such as admin, is nobody here.
        """
        p = self.people.get(login_of(name))
        if p:
            return p
        n = str(name or "").strip().lower()
        if "@" in n:
            dom = n.rpartition("@")[2]
            if dom in self.dirs:
                return f"{login_of(n)}@{dom}", name
        elif "\\" in n and len(self.dirs) == 1:
            return f"{login_of(n)}@{self.dirs[0]}", name
        return None

    def _made(self, row: dict) -> tuple[str, str] | None:
        """Who asked for the change of IT operations that made it: (person id, name)."""
        word = re.compile(rf"(?<![\w-]){re.escape(row['name'])}(?![\w-])")
        for x in self.changes:
            if x.kind in MADE.get(row["what"], ()) and word.search(x.title or "") and x.who:
                return x.who, x.who_name or x.who
        return None

    def of(self, row: dict) -> dict:
        """{"key": "p:<person>" | "t:<team>" | "", "name", "src", "said"}: said: a Prism name that is no person here."""
        pc = self.lab.pcs.get(row.get("pc")) or next((e for e in self.lab.w.els.values() if e.id == row.get("pc")), None)
        said = ""
        name = self._prism(row, pc) if pc is not None else ""
        if name:
            p = self.person(name)
            if p:
                return {"key": "p:" + p[0], "name": p[1], "src": f"made it, or owns it, in Prism Central ({pc.name})", "said": ""}
            said = f"made by {name} in Prism, who is no person of IT Factory"
        if row["what"] == "subnet":
            vlan = next((x.get("vlan") for x in self.lab.nets.get(row.get("pc"), []) if x.get("id") == row["id"]), "")
            sub = self.subnets.get(str(vlan)) if vlan else None
            d = self.lab.c.s.get(Demand, sub.given.get("demand")) if sub is not None and sub.given.get("demand") else None
            if d is not None and d.who:
                return {"key": "p:" + d.who, "name": d.who_name or d.who, "src": f"the subnet was given to them ({sub.given.get('num', '')})", "said": said}
        m = self._made(row)
        if m:
            return {"key": "p:" + m[0], "name": m[1], "src": "asked for it in IT operations", "said": said}
        cl = next((e for e in self.lab.cls if e.id == row.get("cl")), None)
        if cl is not None and cl.team and cl.team in self.teams:
            return {"key": "t:" + cl.team, "name": "Team " + self.teams[cl.team], "src": f"the team of the cluster {cl.name} in Components", "said": said}
        return {"key": "", "name": "No owner known", "src": "nothing in Prism, in IT Factory or in Components names one", "said": said}
