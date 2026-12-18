"""2.5d, IT operations in vCenter: the port groups of New subnet, and of the Delete of Subnets and VLANs.

Jerem, 18 December 20:40: "virtual switch is not listed and vmware is not listed too (vswitch standard and dvswitch)".

The readings of vCenter keep their read-only account. What is written here goes with another vault account, chosen in IT operations, Settings,
through the vSphere Web Services API (pyVmomi). In vCenter it needs: Host, Configuration, Network configuration (a standard vSwitch), and dvPort
group, Create and Delete (a distributed switch).

- A standard vSwitch is one on each host: the port group is created on every host of the cluster, one after another. A host that has it already,
  with the same VLAN on the same vSwitch, is left as it is: a change that stopped goes on from there.
- A distributed switch is one for all its hosts: one port group, with static binding, that adds ports by itself.
- Nothing is deleted while a VM or a VMkernel adapter uses it: vCenter is asked just before.
"""

import contextlib

from sqlalchemy import select

from . import dr, itops, prismnet, vcenter, web
from .dr import n_of
from .net import Refused
from .tables import Element

STD, DVS = "standard", "distributed"
NEEDS = {STD: ("Host.Config.Network", "Host, Configuration, Network configuration"), DVS: ("DVPortgroup.Create", "dvPort group, Create"),
         "gone": ("DVPortgroup.Delete", "dvPort group, Delete")}
WAIT = 120  # seconds for a task of vCenter


def words(xs) -> str:
    """a, b and c."""
    xs = [str(x) for x in xs]
    return xs[0] if len(xs) == 1 else f"{', '.join(xs[:-1])} and {xs[-1]}" if xs else ""


def account(s) -> str:
    """The vault account that writes in vCenter."""
    return itops.setting(s).get("accVc") or ""


def why(e: Exception) -> str:
    """A fault of vCenter in words."""
    if type(e).__name__.endswith("NoPermission"):
        need = next((said for key, said in NEEDS.values() if key == getattr(e, "privilegeId", "")), getattr(e, "privilegeId", "") or "a right it does not have")
        return f"vCenter refused: the account needs {need}."
    said = str(getattr(e, "msg", "") or "").strip() or type(e).__name__.rsplit(".", 1)[-1]
    return f"vCenter refused: {said.rstrip('.')}."


@contextlib.contextmanager
def session(s, vc_id: str, acc: str = ""):
    """One vCenter, with the account that writes in it."""
    vc = s.get(Element, vc_id)
    url = ((vc.meta or {}).get("vc") or {}).get("url", "") if vc is not None and vc.kind == "vCenter" else ""
    if not url:
        raise Refused(f"{vc.name if vc is not None else 'This vCenter'} has no address for its readings (Components, Edit).")
    acc = acc or account(s)
    if not acc:
        raise Refused("Choose the account that writes in vCenter first: IT operations, Settings.")
    login, password = dr._account(s, {"acc": acc, "env": "", "name": "IT operations"})
    if itops._SECRETS.get() is not None:
        itops._SECRETS.get().append(password)
    web.check_target(url)
    with vcenter.connected(url, login, password, web.published_cas(s)) as (content, vim):
        try:
            yield Vc(content, vim, vc.name)
        except (Refused, web.Refused):
            raise
        except Exception as e:  # noqa: BLE001  pyVmomi gives each fault its own class; they all have a msg
            if not hasattr(e, "msg"):
                raise
            raise Refused(why(e)) from None


class Vc:
    """What IT operations does in one vCenter."""

    def __init__(self, content, vim, name: str):
        self.content, self.vim, self.name = content, vim, name

    def _all(self, kind) -> list:
        return vcenter._view(self.content, self.vim, kind)

    def hosts(self, cl: str) -> list:
        """The hosts of a cluster, by its id in vCenter."""
        x = next((x for x in self._all(self.vim.ClusterComputeResource) if x._moId == cl), None)
        if x is None:
            raise Refused(f"This cluster is not in {self.name} any more: read it again.")
        return sorted(x.host or [], key=lambda h: h.name.lower())

    def switch(self, name: str, hosts: list):
        """The distributed switch of this name that has hosts of this cluster."""
        ids = {h._moId for h in hosts}
        found = [d for d in self._all(self.vim.DistributedVirtualSwitch) if d.name == name]
        hit = next((d for d in found if ids & self.members(d)), None) or (found[0] if found else None)
        if hit is None:
            raise Refused(f"The distributed switch {name} is not in {self.name} any more: read it again.")
        return hit

    @staticmethod
    def members(d) -> set[str]:
        """The hosts of a distributed switch."""
        return {m.config.host._moId for m in d.config.host or [] if m.config and m.config.host}

    @staticmethod
    def _on_host(h) -> dict:
        """The port groups of the standard vSwitches of a host, by name."""
        return {g.spec.name: g.spec for g in (h.configManager.networkSystem.networkInfo.portgroup or [])}

    @staticmethod
    def _vlan(pg) -> int | None:
        return getattr(getattr(pg.config.defaultPortConfig, "vlan", None), "vlanId", None) if pg.config and pg.config.defaultPortConfig else None

    # ---------- before the last button

    def look(self, kind: str, sw: str, clusters: list[str], name: str, vlan: int) -> dict:
        """What would stop this port group, and what is good to know: {"bad": [...], "warn": [...], "there": the hosts that have it}."""
        hosts = [h for cl in clusters for h in self.hosts(cl)]
        out = {"bad": [], "warn": [], "there": [], "hosts": [h.name for h in hosts]}
        down = [h.name for h in hosts if str(h.runtime.connectionState) != "connected"]
        if down:
            out["bad"].append(f"{words(down)} {'does' if len(down) == 1 else 'do'} not answer {self.name}: no port group can be created there now.")
        up = [h for h in hosts if h.name not in down]
        if kind == STD:
            miss = [h.name for h in up if sw not in {v.name for v in h.configManager.networkSystem.networkInfo.vswitch or []}]
            if miss:
                out["bad"].append(f"{words(miss)} {'has' if len(miss) == 1 else 'have'} no vSwitch named {sw}: choose one that every host has.")
            for h in up:
                have = self._on_host(h)
                g = have.get(name)
                if g is not None and (g.vlanId, g.vswitchName) == (vlan, sw):
                    out["there"].append(h.name)
                elif g is not None:
                    out["bad"].append(f"{h.name} has a port group named {name} already, with VLAN {g.vlanId or 'none'} on {g.vswitchName}.")
            same = sorted({g.name for h in up for g in self._on_host(h).values() if g.vlanId == vlan and g.name != name})
        else:
            d = self.switch(sw, hosts)
            out_ = [h.name for h in up if h._moId not in self.members(d)]
            if out_:
                out["warn"].append(f"{words(out_)} {'is' if len(out_) == 1 else 'are'} not on {sw}: its VMs there cannot use this network.")
            g = next((g for g in d.portgroup or [] if g.name == name), None)
            if g is not None and self._vlan(g) == vlan:
                out["there"] = [h.name for h in up]
            elif g is not None:
                out["bad"].append(f"{sw} has a port group named {name} already, with VLAN {self._vlan(g) or 'none'}.")
            same = sorted({g.name for g in d.portgroup or [] if self._vlan(g) == vlan and g.name != name})
        if same and vlan:
            out["warn"].append(f"VLAN {vlan} is already on {sw}, as {words(same[:4])}: the two are the same network.")
        return out

    # ---------- the writes

    def create(self, st: dict, tell=None) -> dict:
        """The port group of a step: kind, sw, cls, name, vlan."""
        name, vlan, sw, vim = st["name"], int(st["vlan"] or 0), st["sw"], self.vim
        hosts = [h for cl in st["cls"] for h in self.hosts(cl)]
        if st["kind"] == DVS:
            d = self.switch(sw, hosts)
            g = next((g for g in d.portgroup or [] if g.name == name), None)
            if g is not None:
                if self._vlan(g) != vlan:
                    raise Refused(f"{sw} has a port group named {name} already, with VLAN {self._vlan(g) or 'none'}. Nothing was created.")
                return {"state": "exists", "detail": f"{name} is on {sw} already."}
            tag = vim.dvs.VmwareDistributedVirtualSwitch.VlanIdSpec(vlanId=vlan, inherited=False)
            port = vim.dvs.VmwareDistributedVirtualSwitch.VmwarePortConfigPolicy(vlan=tag)
            spec = vim.dvs.DistributedVirtualPortgroup.ConfigSpec(name=name, description="Made by IT Factory, IT operations", type="earlyBinding", numPorts=8, autoExpand=True, defaultPortConfig=port)
            self._follow(d.AddDVPortgroup_Task(spec=[spec]))
            return {"state": "done", "detail": f"Created on {sw}, for its {n_of(len(self.members(d)), 'host')}."}
        done, there = [], []
        for k, h in enumerate(hosts):
            if tell is not None:
                tell(k, len(hosts))
            g = self._on_host(h).get(name)
            if g is not None and (g.vlanId, g.vswitchName) == (vlan, sw):
                there.append(h.name)
                continue
            try:
                if g is not None:
                    raise Refused(f"{h.name} has a port group named {name} already, with VLAN {g.vlanId or 'none'} on {g.vswitchName}.")
                h.configManager.networkSystem.AddPortGroup(portgrp=vim.host.PortGroup.Specification(name=name, vlanId=vlan, vswitchName=sw, policy=vim.host.NetworkPolicy()))
            except Exception as e:  # noqa: BLE001  said with the hosts that have it: the next press goes on from there
                if not isinstance(e, Refused) and not hasattr(e, "msg"):
                    raise
                said = str(e) if isinstance(e, Refused) else why(e)
                ok = done + there
                raise Refused(f"{h.name}: {said}" + (f" It is created on {words(ok)}." if ok else " Nothing was created.")) from None
            done.append(h.name)
        if not done:
            return {"state": "exists", "detail": f"{name} is on {words(there)} already."}
        return {"state": "done", "detail": f"Created on {sw} of {words(done)}" + (f"; {words(there)} had it" if there else "") + "."}

    def users(self, kind: str, name: str, vlan: int, sw: str = "") -> dict:
        """What has a card on a port group: {"vms": names, "vmks": ["vmk1 of esx-1"], "hosts": [host objects], "pg": the distributed one}."""
        vms, vmks, at, pg = set(), [], [], None
        if kind == DVS:
            for d in self._all(self.vim.DistributedVirtualSwitch):
                for g in d.portgroup or []:
                    if g.name == name and (not sw or d.name == sw) and self._vlan(g) == vlan:
                        pg = g
            if pg is not None:
                vms = {v.name for v in pg.vm or []}
                at = [h for h in self._all(self.vim.HostSystem) if h._moId in {x._moId for x in pg.host or []}]
                for h in at:
                    vmks += [f"{n.device} of {h.name}" for n in h.configManager.networkSystem.networkInfo.vnic or []
                             if getattr(getattr(n.spec, "distributedVirtualPort", None), "portgroupKey", "") == pg.key]
        else:
            for h in self._all(self.vim.HostSystem):
                g = self._on_host(h).get(name)
                if g is None or g.vlanId != vlan or (sw and g.vswitchName != sw):
                    continue
                at.append(h)
                vms |= {v.name for n in h.network or [] if n.name == name for v in n.vm or [] if v.runtime.host is not None and v.runtime.host._moId == h._moId}
                vmks += [f"{n.device} of {h.name}" for n in h.configManager.networkSystem.networkInfo.vnic or [] if n.portgroup == name]
        return {"vms": sorted(vms, key=str.lower), "vmks": vmks, "hosts": at, "pg": pg}

    def remove(self, st: dict) -> dict:
        """The port group goes, on every host that has it: refused while something uses it."""
        kind, name, vlan = st["kind"], st["name"], int(st["vlan"] or 0)
        x = self.users(kind, name, vlan, st.get("sw", ""))
        if x["vms"] or x["vmks"]:
            raise Refused(f"Nothing was deleted: {words([*x['vms'][:5], *x['vmks'][:5]])} {'uses' if len(x['vms']) + len(x['vmks']) == 1 else 'use'} it now.")
        kept = {"kind": kind, "name": name, "vlan": str(vlan), "sw": st.get("sw", ""), "cls": st.get("cls") or []}
        if kind == DVS:
            if x["pg"] is None:
                return {"state": "exists", "detail": "It is gone already."}
            self._follow(x["pg"].Destroy_Task())
            return {"state": "done", "detail": f"Deleted from {st.get('sw') or 'its switch'}.", "kept": kept}
        if not x["hosts"]:
            return {"state": "exists", "detail": "It is gone already."}
        done = []
        for h in x["hosts"]:
            try:
                h.configManager.networkSystem.RemovePortGroup(pgName=name)
            except Exception as e:  # noqa: BLE001
                if not hasattr(e, "msg"):
                    raise
                raise Refused(f"{h.name}: {why(e)}" + (f" It is gone from {words(done)}." if done else " Nothing was deleted.")) from None
            done.append(h.name)
        return {"state": "done", "detail": f"Deleted on {words(done)}.", "kept": kept}

    def _follow(self, task) -> None:
        """Wait for a task of vCenter, and say why it failed."""
        for _ in range(WAIT):
            state = str(task.info.state)
            if state == "success":
                return
            if state == "error":
                raise Refused(why(task.info.error))
            prismnet.sleep(1)
        raise Refused(f"{self.name} did not finish after {WAIT // 60} minutes: look at its recent tasks, then press Write it again.")

    def rights(self) -> list[str]:
        """What this account may not do at the top of the inventory, in the words of vCenter."""
        keys = [key for key, _said in NEEDS.values()]
        me = self.content.sessionManager.currentSession
        got = self.content.authorizationManager.HasPrivilegeOnEntities(entity=[self.content.rootFolder], sessionId=me.key, privId=keys)
        ok = {p.privId for x in got or [] for p in x.privAvailability or [] if p.isGranted}
        return [said for key, said in NEEDS.values() if key not in ok]


def do(s, st: dict, work=None) -> dict:
    """One step of a change in vCenter: portgroup, groupgone, or again for one that was deleted."""
    with session(s, st["vc"]) as v:
        if st["do"] == "groupgone":
            return v.remove(st)
        tell = (lambda k, n: work.beat()) if work is not None else None
        return v.create(st["doc"] if st["do"] == "again" else st, tell)


def try_account(s, acc: str) -> list[dict]:
    """Sign in on every vCenter with an account, and ask what it may do there. It writes nothing."""
    rows = []
    for vc in sorted(s.scalars(select(Element).where(Element.kind == "vCenter")), key=lambda e: e.name.lower()):
        if not ((vc.meta or {}).get("vc") or {}).get("url"):
            continue
        row = {"pc": vc.name, "ok": False, "said": ""}
        try:
            with session(s, vc.id, acc) as v:
                miss = v.rights()
                row |= {"ok": not miss, "said": f"Signs in, but it needs also: {'; '.join(miss)}." if miss else "Signs in, and may create and delete port groups."}
        except (Refused, web.Refused) as e:
            row["said"] = str(e)
        rows.append(row)
    return rows
