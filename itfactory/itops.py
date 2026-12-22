"""2.5a, IT operations (Jerem, 17 December 20:50 to 18 December 11:00): the workflows that change Prism Central.

Eight operations, started by an admin in Administration, IT operations: Same name on every cluster (subnets, storage containers), New subnet, New
storage container, New security policy, New protection policy with its recovery plan, Monitor to Enforce, Take VMs out, Delete. Each
one is planned (itopsplan.py): what was read, what Prism Central says now, and each step to write. Nothing is written before the last
button, which plans it again and keeps it as a change (CHG-0041, the table prism_change). This file runs the changes:

- the steps are written in order, on the server, as a task: a step that fails stops the change, and Write it again goes on from there;
- **the approval is an option of each environment, off at first** (10:43). Where an environment needs it, a delete, a security policy
  moved to Enforce, VMs taken out of a policy or a plan and a new recovery plan wait for another admin: any admin but the one who asked,
  never the emergency account. Creating and renaming never wait. One approval covers every step of the change that waits. Once
  approved, the change goes on by itself. Two environments: one that needs the approval is enough;
- turning the approval off again waits for another admin too; with one admin only, it cannot be turned on;
- the old names are kept 30 days (Put the old names back), the settings of what was deleted stay in the change (Create it again);
- every step goes to Activity and to syslog.
"""

import contextlib
import contextvars
import datetime as dt
import threading

import httpx
from sqlalchemy import func, select

from . import db, dr, maywrite, ntnxapi, prism, prismdr, prismnet, prismprojects, prismwrite, tasks, vcenter, web
from .approval import ENVS, approvers
from .core import EMERGENCY, Ctx, Stop, get_setting, put_setting, record
from .dr import n_of
from .net import Refused
from .tables import Account, Demand, Element, PrismChange, Subnet, now

SETTING = {"acc": "", "approve": {}}  # "accVc": the account that writes in vCenter (2.5d); "ask": what people may ask for in IT demands (itopsask.py)
KEEP = dt.timedelta(days=30)  # the old names
INLINE = False  # tests: the change runs in the request
RETRY = (10, 30, 60)  # seconds to wait when a Prism Central does not answer, before saying so
LIVE, WAITING = ("running", "wait"), "wait"
_SECRETS: contextvars.ContextVar = contextvars.ContextVar("passwords used by this step", default=None)


def setting(s) -> dict:
    """The settings of IT operations: the vault account that writes, and the environments that need an approval. At first, none."""
    return get_setting(s, "itops", SETTING)


def account(s) -> str:
    """The vault account that writes: its own setting, else the one of Disaster recovery."""
    return setting(s).get("acc") or dr.setting(s).get("acc") or ""


def own_step(st: dict) -> bool:
    """2.5d: a step on IT Factory's own Network: nothing is written in Prism Central."""
    return st["do"] == "netgone" or (st["do"] == "again" and st.get("what") == "net")


def in_vcenter(st: dict) -> bool:
    """2.5d: a step in a vCenter (itopsvc.py)."""
    return bool(st.get("vc")) and (st["do"] in ("portgroup", "groupgone") or (st["do"] == "again" and st.get("what") == "group"))


def left(x: PrismChange) -> list[int]:
    """2.6b: the steps of Clean up that failed while the others went on: they were not written, and can be written again."""
    return [n for n, o in enumerate(x.steps or []) if o.get("alone") and o.get("state") == "later"]


def label(x: PrismChange) -> str:
    """How a change is shown: CHG-0041."""
    return f"CHG-{x.num:04d}"


@contextlib.contextmanager
def writer(s, pc_id: str, acc: str = ""):
    """get(method, address, body, headers) on a Prism Central, with the account that writes and the version of the API it has."""
    pc = s.get(Element, pc_id)
    url = ((pc.meta or {}).get("prism") or {}).get("url", "") if pc else ""
    if not url:
        raise Refused(f"{pc.name if pc else 'This Prism Central'} has no address for its readings (Components, Edit, Versions from Prism).")
    acc = acc or account(s)
    if not acc:
        raise Refused("Choose the account that writes first: IT operations, Settings.")
    login, password = dr._account(s, {"acc": acc, "env": "", "name": "IT operations"})
    if _SECRETS.get() is not None:
        _SECRETS.get().append(password)
    with prismdr.session(url, login, password, web.published_cas(s)) as get:
        yield ntnxapi.Versions(maywrite.watch(get, pc_id, acc), pc.name)  # 2.6b: a write that is refused is kept


def mask(text: str) -> str:
    """A result never shows a password."""
    for p in _SECRETS.get() or []:
        text = text.replace(p, "••••••") if p else text
    return text


# ---------- one step, in Prism Central or in IT Factory


def _ids(get, texts, project=""):
    return prismwrite.cat_ids(get, texts, project)


def _move(s, get, x: PrismChange, st: dict, work, i: int) -> dict:
    """The disks of VMs to another container, one VM at a time. A protected VM leaves its policy for the time of its move."""
    box = prismwrite.find_container(get, st["clExt"], st["ctr"])
    if box is None:
        raise Refused(f"{st['ctr']} is not on {st['clName']}: write the first step again.")
    ext = str(box.get("containerExtId") or box.get("extId") or "")
    total = sum(v.get("gib", 0) for v in st["vms"]) or 1
    gone = sum(v.get("gib", 0) for v in st["vms"] if v.get("ok"))
    for n, v in enumerate(st["vms"]):
        if v.get("ok"):
            continue
        if work.step(f"{v['n']} ({n + 1} of {len(st['vms'])})", i + 1):
            return {"state": "stop", "detail": f"Stopped before {v['n']}, as asked."}
        off = v.get("off") or []
        home = prismprojects.of_vm(get, v["id"]) if off and prismprojects.aware(get) else ""  # 2.6k: its protection comes back from its own project
        if off:
            r = prismwrite.vm_cats(get, v["id"], [], prismwrite.cats_off(get, off))
            if r["state"] == "failed":
                return r | {"detail": f"{v['n']}: {r['detail']}"}
        tell = lambda pct, g=gone, size=v.get("gib", 0): work.count(int(g + size * pct / 100), total)  # noqa: E731
        try:
            r = prismwrite.move_disks(get, v["id"], ext, tell)
        finally:  # whatever happens, it gets its protection back
            back = prismwrite.vm_cats(get, v["id"], _ids(get, off, home), []) if off else {"state": "done"}
        if r["state"] == "failed" or back["state"] == "failed":
            bad = r if r["state"] == "failed" else back
            return bad | {"detail": f"{v['n']}: {bad['detail']}" + (f" Its protection ({', '.join(off)}) is not back: put it back in Prism Central." if off and back["state"] == "failed" else "")}
        v["ok"], gone = True, gone + v.get("gib", 0)
        work.count(gone, total, force=True)
        _save(x.id, i, st)
    return {"state": "done", "detail": f"{len(st['vms'])} VM{'s are' if len(st['vms']) > 1 else ' is'} in {st['ctr']}."}


def _tag(get, x: PrismChange, st: dict, work, i: int) -> dict:
    """Categories put on VMs, and taken off them."""
    add, off = _ids(get, st.get("add") or [], st.get("project") or ""), prismwrite.cats_off(get, st.get("off") or [])
    for v in st["vms"]:
        if v.get("ok"):
            continue
        work.beat()
        r = prismwrite.vm_cats(get, v["id"], add, off)
        if r["state"] == "failed":
            return r | {"detail": f"{v['n']}: {r['detail']}"}
        v["ok"] = True
        _save(x.id, i, st)
    return {"state": "done", "detail": f"{len(st['vms'])} VM{'s' if len(st['vms']) > 1 else ''} changed."}


def _category(s, st: dict) -> dict:
    """A category value on each Prism Central of the step."""
    new = []
    for pid in st["pcs"]:
        with writer(s, pid) as get:
            r = prismdr.ensure_category(get, st["key"], st["value"], "IT Factory, IT operations", (st.get("projects") or {}).get(pid, ""))
        if r["state"] == "failed":
            return r
        if r["state"] == "done":
            new.append(s.get(Element, pid).name)
    return {"state": "done", "detail": f"Created on {' and '.join(new)}."} if new else {"state": "exists", "detail": "It exists already."}


def _linked(vms: int, clients: int) -> str:
    """What is connected to a volume group, in words: "1 VM is", "1 VM and 2 iSCSI clients are"."""
    some = [f"{n} {w}{'s' if n > 1 else ''}" for n, w in ((vms, "VM"), (clients, "iSCSI client")) if n]
    return f"{' and '.join(some)} {'is' if vms + clients == 1 else 'are'}"


def _delete(s, x: PrismChange, st: dict) -> dict:
    """One delete, looked at once more just before: nothing is deleted while something uses it."""
    with writer(s, st["pc"]) as get:
        if st["what"] == "plan":
            return prismwrite.remove_plan(get, st["id"], st["name"])
        if st["what"] == "subnet":
            n = prismwrite.subnet_cards(get, st["id"])
            if n:
                return {"state": "failed", "detail": f"Nothing was deleted: {n} VM card{'s are' if n > 1 else ' is'} on it now."}
        if st["what"] == "vg":  # 2.5d: its data goes with it, so it is looked at once more, and nothing can be created again from it
            try:
                vms, clients = prismwrite.vg_users(get, st["id"], prismwrite.read(get, "vg", st["id"])[0])
            except prismwrite.Refused as e:
                gone = "does not have it any more" in str(e)
                return {"state": "exists", "detail": "It was deleted already in Prism Central."} if gone else {"state": "failed", "detail": f"Nothing was deleted. {e}"}
            if vms or clients:
                return {"state": "failed", "detail": f"Nothing was deleted: {_linked(len(vms), clients)} connected to it now."}
            return {k: v for k, v in prismwrite.remove(get, "vg", st["id"], st["name"], f"delete {st['name']}").items() if k != "kept"}
        r = prismwrite.remove(get, st["what"], st["id"], st["name"], f"delete {st['name']}")
    if st["what"] == "subnet" and r["state"] in ("done", "exists"):
        _follow(s, x, st, st.get("where") or "", st["name"])
    if st.get("soft") and r["state"] == "failed":
        return {"state": "later", "detail": f"{r['detail']} It is not empty yet (a recovery point or an image can be in it): use Delete when it is."}
    return r


def same_net(n: dict, row: Subnet) -> bool:
    """A subnet of Prism is this one of Network: the same range, or the same VLAN when Prism has no range for it."""
    return n.get("cidr") == row.cidr if n.get("cidr") else bool(row.vlan) and n.get("vlan") == row.vlan


def _follow(s, x: PrismChange, st: dict, on: str, old: str, new: str = "") -> None:
    """2.5d: Network follows what was just written: the name a subnet has on this cluster, or a cluster where it is no more.

    Without this the old name stayed there, beside the new one: a reading adds what it finds, and takes nothing away. A subnet of Network
    that this change deletes too stays whole until its own step: Create it again puts it back with its clusters.
    """
    going = {o["id"] for o in x.steps if o["do"] == "netgone"}
    e = s.scalars(select(Element).where(func.lower(Element.name) == on.lower())).first()
    here = lambda a: a.get("name") == old and ((e is not None and a.get("cl") == e.id) or (a.get("clname") or "").lower() == on.lower())  # noqa: E731

    def names(xs: list) -> list:
        out = []
        for a in xs:
            a = {**a, "name": new} if here(a) and new else a
            if (not here(a) or new) and a not in out:
                out.append(a)
        return out

    if st.get("vc"):  # 2.5d: the other port groups of this vCenter
        pgs = (get_setting(s, vcenter.inv_key(st["vc"]), {}) or {}).get("pgs") or []
        left = [{"vlan": str(g.get("vlan") or "")} for g in pgs if (g["kind"], g["sw"], g["name"]) != (st["kind"], st["sw"], st["name"])]
    else:
        left = [n for n in get_setting(s, prism.nets_key(st["pc"]), {}).get("nets") or [] if n.get("id") != st["id"] and (n.get("clname") or "").lower() == on.lower()]
    for row in s.scalars(select(Subnet)):
        if row.id in going:
            continue
        named = any(here(a) for a in row.aliases or [])
        if named:
            row.aliases = names(row.aliases)
        if not new and e is not None and (named or same_net(st, row)) and not any(same_net(n, row) for n in left):  # no other subnet of this cluster is this network
            row.els = [x for x in row.els or [] if x != e.id]
            row.ranges = [r for r in row.ranges or [] if not (r.get("type") == "ipam" and r.get("el") == e.id)]
    vlans = get_setting(s, "vlans", {}).get("list") or []
    if any(here(a) for v in vlans for a in v.get("names") or []):
        put_setting(s, "vlans", {"list": [v for v in ({**v, "names": names(v.get("names") or [])} for v in vlans) if v["names"]]})
    s.commit()


def _joins(s, e: Element | None, name: str, n: dict) -> None:
    """2.5d: a subnet or a port group created again: Network says once more that it is on this cluster, and its name there."""
    for row in s.scalars(select(Subnet)) if e is not None else []:
        if same_net(n, row):
            row.els = list(dict.fromkeys([*(row.els or []), e.id]))
            if name != row.name and not any(a.get("cl") == e.id and a.get("name") == name for a in row.aliases or []):
                row.aliases = [*(row.aliases or []), {"name": name, "clname": e.name, "cl": e.id}]
    s.commit()


def _network(s, st: dict) -> dict:
    """The new subnet in IT Factory's own Network, with the clusters where it was created."""
    import ipaddress

    from . import itopsnet
    from .tables import new_id

    if st.get("ext"):  # 2.5d: an external network of VPCs goes to VPCs and overlay
        return itopsnet.keep_external(s, st)
    if not st["cidr"]:  # 2.5d: without IPAM and without a range: the name of a VLAN
        return itopsnet.keep_vlan(s, st)

    n = ipaddress.ip_network(st["cidr"])
    row = s.scalars(select(Subnet).where(Subnet.cidr == str(n))).first()
    if row is None:
        row = Subnet(
            id=new_id(),
            name=st["name"][:40],
            cidr=str(n),
            lo=int(n.network_address),
            hi=int(n.broadcast_address),
            gw=st.get("gw", ""),
            vlan=str(st["vlan"]),
            who=st["who"],
            groups=st.get("groups") or [],
            person="",
            right="take",
            envs=[],
            els=[],
            ranges=[],
            aliases=[],
        )
        s.add(row)
    row.els = list(dict.fromkeys([*(row.els or []), *[c["cl"] for c in st["clusters"]]]))
    have = {(a.get("cl"), a.get("name")) for a in row.aliases or []}
    row.aliases = [*(row.aliases or []), *[{"name": st["name"], "clname": c["name"], "cl": c["cl"]} for c in st["clusters"] if (c["cl"], st["name"]) not in have]]
    from . import net

    out = list(row.ranges or [])
    for c in st["clusters"]:
        if c.get("pool"):
            one = {"id": new_id(), "type": "ipam", "from": c["pool"][0], "to": c["pool"][1], "note": f"IPAM pool of Prism on {c['name']}"[:80], "el": c["cl"]}
            with contextlib.suppress(net.Refused):  # a pool that overlaps a range already there is left out
                net.check_ranges(n, [*out, one], row.els)
                out.append(one)
    row.ranges = out
    s.commit()
    return {"state": "done", "detail": f"{row.name} is in Network."}


def _do(s, x: PrismChange, st: dict, work, i: int) -> dict:
    """One step. Gives {"state", "detail"}, and "kept" for a delete."""
    do = st["do"]
    if do == "dr":  # a step of Disaster recovery: a missing subnet, a category, the recovery plan
        token = dr.ACCOUNT.set(account(s))
        try:
            return dr._do(s, st["st"])
        finally:
            dr.ACCOUNT.reset(token)
    if do == "category":
        return _category(s, st)
    if do == "network":
        return _network(s, st)
    if do == "delete":
        return _delete(s, x, st)
    if in_vcenter(st):  # 2.5d: a port group
        from . import itopsvc

        r = itopsvc.do(s, st, work)
        doc = st["doc"] if do == "again" else st
        for e in s.scalars(select(Element).where(Element.kind.in_(("VMware cluster", prism.NX["ESXi"][0])))) if do != "portgroup" and r["state"] in ("done", "exists") else []:
            at = vcenter.cluster_in(s, e)
            if at is not None and at[0].id == st["vc"] and at[2]["id"] in doc["cls"]:
                if do == "again":
                    _joins(s, e, doc["name"], {"vlan": doc["vlan"]})
                else:
                    _follow(s, x, st, e.name, st["name"])
        return r
    if do == "netgone" or (do == "again" and st["what"] == "net"):  # 2.5d: IT Factory's own Network
        from . import itopsclean

        return itopsclean.gone(s, st["id"]) if do == "netgone" else itopsclean.back(s, st["doc"])
    if do == "setting":
        cfg = setting(s)
        put_setting(s, "itops", {**cfg, "approve": {**(cfg.get("approve") or {}), st["env"]: st["on"]}})
        s.commit()
        return {"state": "done", "detail": ""}
    with writer(s, st["pc"]) as get:
        if do == "rename":
            r = prismwrite.rename_subnet(get, st["id"], st["old"], st["new"])
            if r["state"] in ("done", "exists"):
                _follow(s, x, st, st.get("cl") or "", st["old"], st["new"])
            return r
        if do == "planmap":
            return prismdr.plan_change(get, st["plan"], lambda spec: prismwrite.plan_subnet(spec, st["az"], st["old"], st["new"]))
        if do == "subnet":
            return prismwrite.new_subnet(get, st["clExt"], st)
        if do == "container":
            return prismwrite.new_container(get, st["clExt"], st["name"], st["set"])
        if do == "move":
            return _move(s, get, x, st, work, i)
        if do == "tag":
            return _tag(get, x, st, work, i)
        if do == "policy":
            return prismwrite.new_policy(get, st)
        if do == "mode":
            return prismwrite.policy_mode(get, st["id"], st["mode"])
        if do == "rules":
            return prismwrite.policy_rules(get, st["id"], st["cat"], st["rules"])
        if do == "protect":
            return prismwrite.new_protection(get, st)
        if do == "ppcats":
            return prismwrite.protection_cats(get, st["id"], st["cats"])
        if do == "again":
            if st["what"] == "plan":
                return prismdr.plan_create(get, st["doc"])
            r, doc = prismwrite.again(get, st["what"], st["doc"]), st["doc"]
            if st["what"] == "subnet" and r["state"] in ("done", "exists"):
                e = next((e for e in s.scalars(select(Element).where(Element.kind == prism.NX["AHV"][0])) if (e.meta or {}).get("ext") == doc.get("clusterReference")), None)
                v4 = (((doc.get("ipConfig") or [{}])[0] or {}).get("ipv4") or {}).get("ipSubnet") or {}
                _joins(s, e, str(doc.get("name") or ""), {"vlan": str(doc.get("networkId") or ""), "cidr": f"{v4['ip']['value']}/{v4['prefixLength']}" if v4.get("ip") else ""})
            return r
    return {"state": "failed", "detail": "A step IT Factory does not know."}


# ---------- a change, step after step


def _save(change_id: str, i: int, st: dict, **more) -> None:
    """Keep one step as it is now; more: other columns of the change."""
    with db.session() as s:
        x = s.get(PrismChange, change_id, with_for_update=True)
        if x is not None:
            x.steps = [dict(st) if n == i else dict(o) for n, o in enumerate(x.steps)]
            x.changed = now()
            for k, v in more.items():
                setattr(x, k, v)
            s.commit()


def attempt(x_id: str, i: int, work) -> dict:
    """Do one step; when its Prism Central does not answer, try again after 10, 30 and 60 seconds."""
    tries, token = 0, maywrite.NOTED.set([])
    try:
        return _attempt(x_id, i, work, tries)
    finally:
        maywrite.NOTED.reset(token)


def _attempt(x_id: str, i: int, work, tries: int) -> dict:
    while True:
        try:
            with db.session() as s:
                x = s.get(PrismChange, x_id)
                st = dict(x.steps[i])
                res = _do(s, x, st, work, i)
                st["refused"] = bool(maywrite.NOTED.get()) and res["state"] in ("failed", "later")  # 2.6b: the account may not do it
                return res | {"step": st}
        except (Refused, web.Refused) as e:
            return {"state": "failed", "detail": str(e)}
        except httpx.HTTPError as e:
            if tries >= len(RETRY):
                return {
                    "state": "failed",
                    "down": True,
                    "detail": f"Prism Central stopped answering, after {tries + 1} tries. {web.why(e)} Write it again: IT Factory first looks at what is there, so nothing is written twice.",
                }
            work.beat()
            prismnet.sleep(RETRY[tries])
            tries += 1
        except Exception as e:  # noqa: BLE001  never leave a step running: say it stopped, and why
            return {"state": "failed", "detail": f"IT Factory stopped on this step: {e.__class__.__name__}."}


def _with(s, st: dict) -> str:
    """The name of the account a step is written with, kept in the step: another one may be chosen after."""
    if own_step(st) or st["do"] in ("network", "setting"):
        return ""
    a = s.get(Account, (setting(s).get("accVc") if in_vcenter(st) else account(s)) or "")
    return a.label if a is not None else ""


def run(change_id: str, by: str, ip: str, tid: str) -> None:
    """Write the steps left, in order, until the end, a step that waits for another admin, a failure, or Stop."""
    work = tasks.Work(tid)
    token = _SECRETS.set([])
    st_, why = "done", ""
    try:
        while True:
            with db.session() as s:
                x = s.get(PrismChange, change_id, with_for_update=True)
                if x is None:
                    work.end("failed", "This change does not exist any more.")
                    return
                i = next((n for n, o in enumerate(x.steps) if o.get("state") not in ("done", "exists", "later")), None)
                if i is None:
                    break
                st = dict(x.steps[i])
                if st.get("gate") and x.by_at is None:  # decided under the lock: an approval given meanwhile is seen
                    x.st, x.changed = WAITING, now()
                    s.commit()
                    work.end("done", f"Step {i + 1} waits for another admin.")
                    _finish(change_id, by, ip, WAITING)
                    return
                n, total, name, with_ = i + 1, len(x.steps), label(x), _with(s, st)
            if work.step(st["title"], n, total):
                st_, why = "stopped", f"Stopped before step {n}, as asked."
                break
            _save(change_id, i, st | {"state": "run", "at": now().isoformat(timespec="seconds"), "with": with_})
            res = attempt(change_id, i, work)
            st = res.pop("step", st)
            if res["state"] == "failed" and st.get("alone") and not res.get("down"):  # 2.5d, Clean up: the others go on
                res["state"] = "later"
            st |= {"state": "" if res["state"] == "stop" else res["state"], "note": mask(res.get("detail") or "")[:600], "at": now().isoformat(timespec="seconds")}
            with db.session() as s:
                x = s.get(PrismChange, change_id, with_for_update=True)
                x.steps = [dict(st) if k == i else dict(o) for k, o in enumerate(x.steps)]
                x.changed = now()
                if res.get("kept"):
                    x.kept = [*x.kept, {"what": st["what"], "name": st["name"], "pc": st.get("vc") or st["pc"], "where": st.get("where", ""), "doc": res["kept"]}]
                if res["state"] != "stop":
                    at = "vCenter" if in_vcenter(st) else "Prism Central"
                    words = {"done": f"{at} step written", "failed": f"{at} change stopped", "exists": f"{at} step not needed", "later": f"{at} step left for later"}
                    if st.get("alone"):  # 2.6b (Jerem, 20:34: "it shouldn't say later but failed")
                        words["later"] = f"{at} step failed"
                    if own_step(st) and res["state"] == "done":  # 2.5d: a step in IT Factory only, under the name it always had
                        words["done"] = "Subnet deleted" if st["do"] == "netgone" else "Subnet created"
                    record(s, by, ip, words[res["state"]], f"{name}, step {n}: {st['title']}"[:400], "; ".join(t for t in (st.get("detail", ""), st["note"]) if t))
                s.commit()
            if res["state"] in ("failed", "stop"):
                st_, why = "stopped", st["note"]
                break
        with db.session() as s:
            x = s.get(PrismChange, change_id, with_for_update=True)
            x.st, x.changed = st_, now()
            own, rest = all(own_step(o) for o in x.steps), left(x) if st_ == "done" else []
            if rest:  # 2.6b: it said "Written" when nothing was
                why = x.steps[rest[0]]["note"]
                record(s, by, ip, "Prism Central change failed", f"{label(x)}: {x.title}"[:400], f"{len(rest)} of {n_of(len(x.steps), 'step')} failed: {why}"[:900])
            elif st_ == "done" and not own:
                record(s, by, ip, "Prism Central change done", f"{label(x)}: {x.title}"[:400], n_of(len(x.steps), "step"))
                if x.demand:
                    _answer(s, x)
            s.commit()
        if rest:
            work.end("failed", f"{len(rest)} of {n_of(len(x.steps), 'step')} failed. {why}")
        else:
            work.end("done" if st_ == "done" else "stopped" if work.stop else "failed", ("Done in IT Factory." if own else "Written.") if st_ == "done" else why)
        _finish(change_id, by, ip, st_)
    finally:
        _SECRETS.reset(token)


def _answer(s, x: PrismChange) -> None:
    """The IT demand this change answers is done: the person who asked reads it there."""
    from .routes import demands

    d = s.get(Demand, x.demand)
    if d is not None and d.st in ("todo", "doing"):
        demands.answered(s, d, x.who, x.who_name, f"{x.title}: written in Prism Central ({label(x)}).")  # 2.5a


def _finish(change_id: str, by: str, ip: str, st: str) -> None:
    """Read again the Prism Centrals that were changed, so that every page shows what is there now."""
    with db.session() as s:
        x = s.get(PrismChange, change_id)
        pcs = [s.get(Element, p) for p in (x.pcs if x is not None else []) if any(o.get("state") == "done" for o in x.steps)]
        pcs = [e for e in pcs if e is not None and ((e.meta or {}).get("prism") or {}).get("acc")]
        vcs = [s.get(Element, i) for i in dict.fromkeys(o["vc"] for o in (x.steps if x is not None else []) if in_vcenter(o) and o.get("state") == "done")]  # 2.5d
        vcs = [e for e in vcs if e is not None and ((e.meta or {}).get("vc") or {}).get("acc")]
        if INLINE:
            for e in pcs:
                with contextlib.suppress(prism.Refused):
                    prism.run_one(s, e, by, ip)
                s.commit()
            for e in vcs:
                with contextlib.suppress(Refused):
                    vcenter.run_one(s, e, by, ip)
                s.commit()
            return
        todo = [(prism.reading(s, e, by, ""), e.id) for e in pcs if tasks.live(s, "prism", e.id) is None]
        more = [(vcenter.reading(s, e, by, ""), e.id) for e in vcs if tasks.live(s, "vcenter", e.id) is None]
        s.commit()
    prism.launch(todo)
    vcenter.launch(more)


def start(c: Ctx, x: PrismChange) -> None:
    """Run the steps left: a task, then a thread (or the request itself in the tests)."""
    x.st, x.changed = "running", now()
    tid = tasks.begin(c.s, "itops", x.id, f"{label(x)}: {x.title}"[:200], by=c.me, by_name=c.name, steps=len(x.steps))
    c.s.commit()
    ip = c.request.client.host if c.request.client else ""
    if INLINE:
        run(x.id, c.me, ip, tid)
        c.s.expire_all()
    else:
        threading.Thread(target=run, args=(x.id, c.me, ip, tid), name="it-operations", daemon=True).start()


def keep(c: Ctx, p, why: str, demand: str = "") -> PrismChange:
    """A plan becomes a change: CHG-0041, with who asked and why."""
    num = (c.s.scalar(select(func.max(PrismChange.num))) or 0) + 1
    x = PrismChange(
        num=num,
        kind=p.kind,
        title=p.title[:300],
        place=p.place[:300],
        envs=sorted(p.envs, key=ENVS.index),
        who=c.me,
        who_name=c.name,
        why=why,
        st="wait",
        gate=p.gate,
        steps=p.steps,
        info=p.info,
        undo=p.undo,
        kept=[],
        pcs=p.pcs,
        demand=demand,
    )
    c.s.add(x)
    c.s.flush()
    c.audit("Prism Central change asked", f"{label(x)}: {x.title}"[:400], "; ".join(t for t in (x.place, ", ".join(x.envs), f"another admin approves: {why}" if p.gate else why) if t))
    return x


def submit(c: Ctx, op: str, body: dict) -> PrismChange:
    """The last button of an operation: planned again, then kept and begun. What needs nobody runs at once."""
    from . import itopsplan

    p = itopsplan.plan(c, op, body)
    if p.errors:
        raise Stop(409, p.errors[0])
    if not p.steps:
        raise Stop(409, "Nothing to write: Prism Central has it already.")
    why = " ".join(str(body.get("why") or "").split())[:2000]
    if p.gate:
        if len(why) < 5:
            raise Stop(400, "Say why: another admin reads it before answering.")
        if not approvers(c.s, c.me):
            raise Stop(409, "No other admin has signed in yet: nobody can approve this change. Ask another admin to sign in once.")
    elif p.typed and str(body.get("typed") or "").strip() != p.typed:
        raise Stop(400, f"Type {p.typed} to delete it.")
    demand = str(body.get("demand") or "")[:32]
    if demand:
        from . import itopsask

        d = itopsask.open_demand(c, demand, op)
    x = keep(c, p, why, demand)
    if demand:
        itopsask.taken(c, d, label(x))
    start(c, x)
    return x


def _get(c: Ctx, cid: str, lock: bool = True) -> PrismChange:
    x = c.s.get(PrismChange, cid, with_for_update=lock)
    if x is None:
        raise Stop(404, "This change does not exist.")
    return x


def waits(x: PrismChange) -> bool:
    """Another admin must still answer."""
    return x.gate and x.by_at is None and x.st in LIVE


def typed(x: PrismChange) -> str:
    """The name to type before a delete is approved, or nothing."""
    return (x.info or {}).get("typed") or next((st["name"] for st in x.steps if st["do"] == "delete" and st.get("gate") and not st.get("soft")), "")


def approve(c: Ctx, cid: str, name: str) -> PrismChange:
    """Another admin approves: the change goes on by itself."""
    x = _get(c, cid)
    if not waits(x):
        raise Stop(409, "This change was answered already.")
    if c.me == EMERGENCY:
        raise Stop(403, "The emergency account cannot approve: sign in with your own account.")
    if x.who == c.me:
        raise Stop(403, "You asked for this change: another admin approves it.")
    want = typed(x)
    if want and name.strip() != want:
        raise Stop(400, f"Type {want} to approve.")
    x.by, x.by_name, x.by_at, x.changed = c.me, c.name, now(), now()
    c.audit("Prism Central change approved", f"{label(x)}: {x.title}"[:400], f"asked by {x.who_name or x.who}")
    if x.st == WAITING:
        start(c, x)
    else:
        c.s.commit()  # its first steps still run: it goes on by itself
    return x


def refuse(c: Ctx, cid: str, reason: str) -> PrismChange:
    """Another admin refuses, with a reason. The steps already written stay."""
    x = _get(c, cid)
    if not waits(x) or x.st != WAITING:
        raise Stop(409, "This change was answered already." if not waits(x) else "Its first steps still run: refuse it once they end.")
    if x.who == c.me or c.me == EMERGENCY:
        raise Stop(403, "Another admin answers this change.")
    reason = " ".join(reason.split())[:500]
    if len(reason) < 5:
        raise Stop(400, "Say why you refuse.")
    x.st, x.by, x.by_name, x.reason, x.changed = "refused", c.me, c.name, reason, now()
    c.audit("Prism Central change refused", f"{label(x)}: {x.title}"[:400], reason)
    return x


def cancel(c: Ctx, cid: str) -> PrismChange:
    """The admin who asked takes it back, while it waits."""
    x = _get(c, cid)
    if x.who != c.me:
        raise Stop(403, "Only the admin who asked takes it back.")
    if x.st != WAITING:
        raise Stop(409, "Only a change that waits can be taken back.")
    x.st, x.changed = "cancelled", now()
    c.audit("Prism Central change taken back", f"{label(x)}: {x.title}"[:400])
    return x


def again(c: Ctx, cid: str) -> PrismChange:
    """Go on with a change that stopped, from the step that stopped, or write again the steps of Clean up that were not written (2.6b).

    Any admin can, after looking at what happened. An account that may not write stops it here, before any step.
    """
    x = _get(c, cid)
    todo = left(x) if x.st == "done" else []
    if x.st != "stopped" and not todo:
        raise Stop(409, "Only a change that stopped is written again.")
    for i, areas in maywrite.places([x.steps[n] for n in todo] or [o for o in x.steps if o.get("state") not in ("done", "exists", "later")]).items():
        pc = c.s.get(Element, i)
        if pc is not None and (why := maywrite.stops(c.s, pc, account(c.s), areas)):
            raise Stop(409, why)
    if todo:
        todo = _gone(c, x, todo)
        if not todo:  # deleted in Prism Central meanwhile: the change is finished
            c.audit("Prism Central change done", f"{label(x)}: {x.title}"[:400], "what was left was deleted already")
            x.changed = now()
            return x
        _renew(c, x, todo)
    c.audit("Prism Central change written again", f"{label(x)}: {x.title}"[:400], f"the {n_of(len(todo), 'step')} that failed" if todo else "from the step that stopped")
    start(c, x)
    return x


def _gone(c: Ctx, x: PrismChange, todo: list[int]) -> list[int]:
    """2.6b: what was deleted in Prism Central meanwhile, by hand or by the other site, needs nothing. Gives the steps still to write."""
    rest, steps = [], [dict(o) for o in x.steps]
    for n in todo:
        st = steps[n]
        if st["do"] == "delete" and st["what"] != "plan":
            try:
                with writer(c.s, st["pc"]) as get:
                    prismwrite.read(get, st["what"], st["id"])
            except (Refused, web.Refused) as e:
                if "does not have it any more" in str(e):
                    st |= {"state": "exists", "note": "It was deleted already in Prism Central.", "refused": False, "at": now().isoformat(timespec="seconds")}
                    continue
            except httpx.HTTPError as e:
                raise Stop(409, f"Prism Central does not answer. {web.why(e)}") from None
        rest.append(n)
    x.steps = steps
    return rest


def _renew(c: Ctx, x: PrismChange, todo: list[int]) -> None:
    """2.6b: the steps not written are planned again, with today's checks: what something uses since stays, and says why."""
    from . import itopsplan

    at = lambda st: (st["do"], st.get("what"), st.get("vc") or st["pc"], st["id"])  # noqa: E731
    p = itopsplan.plan(c, "clean", {"items": [{"what": o.get("what") or "group", "pc": o.get("vc") or o["pc"], "id": o["id"]} for o in (x.steps[n] for n in todo)]})
    new = {at(st): st for st in p.steps}
    if p.errors or not new:
        raise Stop(409, p.errors[0] if p.errors else "Nothing is left to delete.")
    if p.gate and x.by_at is None and not approvers(c.s, x.who):
        raise Stop(409, "No other admin has signed in yet: nobody can approve this change. Ask another admin to sign in once.")
    out = [t for k, t in p.checks if k == "warn" and t.startswith("Left out")]
    x.steps = [(new.get(at(o)) or o | {"note": next((t for t in out if f" {o['name']} " in t), o.get("note", ""))}) if n in todo else dict(o) for n, o in enumerate(x.steps)]
    x.gate = x.gate or p.gate
    x.envs = sorted({*x.envs, *p.envs}, key=ENVS.index)


def back(c: Ctx, cid: str) -> PrismChange:
    """Put the old names back, in the 30 days after a rename: a new change, planned and checked as any other."""
    x = _get(c, cid)
    picks = [{"pc": st["pc"], "id": st["id"], "new": st["old"]} for st in x.steps if st["do"] == "rename" and st.get("state") == "done"]
    if x.kind != "names" or not picks or x.undo.get("by"):
        raise Stop(409, "There are no old names to put back.")
    if now() > x.at + KEEP:
        raise Stop(409, "The old names were kept 30 days: rename it as you want in Same name on every cluster.")
    y = submit(c, "names", {"pick": picks, "why": f"The old names of {label(x)}, back."})
    x = _get(c, cid)
    x.undo = {**x.undo, "by": label(y)}
    return y


def recreate(c: Ctx, cid: str) -> PrismChange:
    """Create again what a change deleted, with the settings kept: a new change."""
    x = _get(c, cid)
    if not x.kept or x.undo.get("by"):
        raise Stop(409, "Nothing to create again.")
    y = submit(c, "again", {"change": cid, "why": f"What {label(x)} deleted, created again."})
    x = _get(c, cid)
    x.undo = {**x.undo, "by": label(y)}
    return y


def _reader(c: Ctx, acc: str) -> None:
    """2.6b: an account that only reads, on every Prism Central that says its role, is not kept as the one that writes."""
    a, rows = c.s.get(Account, acc), []
    for pc in c.s.scalars(select(Element).where(Element.kind == "Prism Central").order_by(Element.name)) if a is not None else []:
        with contextlib.suppress(Refused, web.Refused, httpx.HTTPError), writer(c.s, pc.id, acc) as get:
            rows.append((pc.name, maywrite.look(c.s, pc.id, acc, get, a.name)))
    rows = [(n, r) for n, r in rows if r["can"] is not None]
    if rows and all(r["can"] is False for _n, r in rows):
        raise Stop(409, f"{a.label} only reads: its role on {rows[0][0]} is {' and '.join(rows[0][1]['roles'])}. Choose an account with the role Prism Admin.")


def save_settings(c: Ctx, acc: str, approve_: dict, ask: dict | None = None, acc_vc: str | None = None, sure: bool = False) -> PrismChange | None:
    """The account that writes, the approval of each environment, and what people may ask for. Turning an approval off again waits for another admin."""
    from . import itopsask

    cfg = setting(c.s)
    old, new = cfg.get("approve") or {}, {e: bool(approve_.get(e)) for e in ENVS}
    on = [e for e in ENVS if new[e] and not old.get(e)]
    off = [e for e in ENVS if not new[e] and old.get(e)]
    if (on or off) and not approvers(c.s, c.me):
        raise Stop(409, "No other admin has signed in yet: nobody could approve. Ask another admin to sign in once, then turn it on.")
    vc = cfg.get("accVc", "") if acc_vc is None else acc_vc  # 2.5d: the account that writes in vCenter; None: unchanged
    for a in filter(None, (acc, vc)):
        dr._account(c.s, {"acc": a, "env": "", "name": "IT operations"})  # refused when it needs an approval to open
    if acc and acc != cfg.get("acc") and not sure:
        _reader(c, acc)
    asks = itopsask.save_setting(c, ask) if ask is not None else cfg.get("ask") or {}
    if ask is not None and asks != itopsask.setting(c.s):
        c.audit("IT operations settings changed", "IT demands", itopsask.said(asks))
    put_setting(
        c.s,
        "itops",
        {
            **cfg,
            "ask": asks,
            "acc": acc,
            "accVc": vc,
            "sure": (acc or account(c.s)) if sure else "",  # 2.6b: an admin says it writes, whatever its role says
            "approve": {**old, **dict.fromkeys(on, True)},
            "by": {**(cfg.get("by") or {}), **{e: [c.name, now().isoformat(timespec="minutes")] for e in on}},
        },
    )
    if acc != cfg.get("acc", "") or on:
        c.audit("IT operations settings changed", ", ".join(on) if on else "the account that writes", f"another admin approves in {', '.join(on)}" if on else "")
    if vc != cfg.get("accVc", ""):
        a = c.s.get(Account, vc) if vc else None
        c.audit("IT operations settings changed", "the account that writes in vCenter", a.label if a else "none")
    if not off:
        return None
    from . import itopsplan

    p = itopsplan.off(c, off)
    x = keep(c, p, "The approval is turned off.")
    c.s.commit()
    return x


# ---------- what the pages show


def _time(t) -> str:
    return t.isoformat(timespec="seconds") if t else ""


def view(c: Ctx, x: PrismChange, full: bool = False) -> dict:
    """A change as the pages show it; full: with its steps, for its own page."""
    steps = x.steps or []
    at = next((n for n, o in enumerate(steps) if o.get("state") not in ("done", "exists", "later")), None)
    mine = x.who == c.me
    out = {
        "id": x.id,
        "num": label(x),
        "kind": x.kind,
        "title": x.title,
        "place": x.place,
        "envs": x.envs,
        "whoName": x.who_name or x.who,
        "mine": mine,
        "why": x.why,
        "st": x.st,
        "gate": x.gate,
        "byName": x.by_name or "",
        "byAt": _time(x.by_at),
        "reason": x.reason,
        "n": len(steps),
        "step": (at + 1) if at is not None else len(steps),
        "waits": waits(x),
        "canAnswer": waits(x) and not mine and c.me != EMERGENCY,
        "canRefuse": waits(x) and x.st == WAITING and not mine and c.me != EMERGENCY,
        "canCancel": mine and x.st == WAITING,
        "canAgain": x.st == "stopped" or (x.st == "done" and bool(left(x))),
        "left": len(left(x)) if x.st == "done" else 0,  # 2.6b: not written, while the others were
        "refused": any(o.get("refused") or "may not do it" in (o.get("note") or "") for o in steps if o.get("state") == "failed" or (o.get("alone") and o.get("state") == "later")),
        "typed": typed(x) if waits(x) else "",
        "at": _time(x.at),
        "changed": _time(x.changed),
        "demand": x.demand,
        "canBack": x.kind == "names" and x.st in ("done", "stopped") and not x.undo.get("by") and now() <= x.at + KEEP and any(o["do"] == "rename" and o.get("state") == "done" for o in steps),
        "keepUntil": _time(x.at + KEEP) if x.kind == "names" else "",
        "canCreate": bool(x.kept) and not x.undo.get("by") and x.st in ("done", "stopped"),
        "undoBy": x.undo.get("by", ""),
    }
    if full:
        show = ("title", "detail", "gate", "state", "note", "at")
        lost_ = set(left(x))  # 2.6b: shown as failed
        out["steps"] = [
            {k: o.get(k, "") for k in show} | {"left": n in lost_} | ({"vms": [{"n": v["n"], "ok": bool(v.get("ok"))} for v in o["vms"]]} if o.get("vms") else {})
            for n, o in enumerate(steps)
        ]
        out["info"] = x.info
        t = tasks.live(c.s, "itops", x.id)
        if t is not None:
            u = tasks.durations(c.s, {"itops"})
            out["task"] = tasks.view(t, u, now())
        # 2.5d: the accounts of its steps, one in Prism Central, one in vCenter; none when it is written in IT Factory only
        prism_ = any(o["do"] != "network" and not own_step(o) and not in_vcenter(o) for o in steps)
        used = [account(c.s) if prism_ else "", setting(c.s).get("accVc") or "" if any(in_vcenter(o) for o in steps) else ""]
        now_ = [a.label for a in (c.s.get(Account, i) for i in dict.fromkeys(used) if i) if a is not None]
        out["accNames"] = list(dict.fromkeys(o["with"] for o in steps if o.get("with"))) or now_  # 2.6b: the one it was written with, not the one chosen since
        out["accNow"] = now_
    return out


def everything(c: Ctx) -> dict:
    """The page IT operations: its settings, its changes, the number to approve."""
    cfg, acc = setting(c.s), account(c.s)
    rows = list(c.s.scalars(select(PrismChange).order_by(PrismChange.num.desc()).limit(300)))
    a = c.s.get(Account, acc) if acc else None
    others = approvers(c.s, c.me)
    from . import itopsask

    return {
        "ask": itopsask.setting(c.s),
        "acc": cfg.get("acc") or "",
        "accUsed": acc,
        "accName": a.label if a else "",
        "accReads": maywrite.only_reads(c.s, acc),  # 2.6b: where it only reads
        "sure": bool(acc) and cfg.get("sure") == acc,
        "accVc": cfg.get("accVc") or "",
        "accVcName": v.label if (v := c.s.get(Account, cfg.get("accVc") or "")) is not None else "",
        "vcs": sum(1 for e in c.s.scalars(select(Element).where(Element.kind == "vCenter")) if ((e.meta or {}).get("vc") or {}).get("url")),
        "approve": {e: bool((cfg.get("approve") or {}).get(e)) for e in ENVS},
        "setBy": cfg.get("by") or {},
        "envs": ENVS,
        "changes": [view(c, x) for x in rows],
        "others": others,
        "canAsk": c.me != EMERGENCY,
        "toApprove": to_approve(c),
    }


def to_approve(c: Ctx) -> int:
    """How many changes this admin can answer: the number in the menu."""
    if not c.is_admin or c.me == EMERGENCY:
        return 0
    return sum(1 for x in c.s.scalars(select(PrismChange).where(PrismChange.gate.is_(True), PrismChange.st.in_(LIVE))) if waits(x) and x.who != c.me)


def lost(row: dict) -> None:
    """The server that ran a change stopped: the change says at which step, and Write it again goes on from there."""
    with db.session() as s:
        x = s.get(PrismChange, row["ref"], with_for_update=True)
        if x is None or x.st != "running":
            return
        x.steps = [
            o | ({"state": "failed", "note": "The server of IT Factory stopped during this step. Write it again: IT Factory first looks at what is there."} if o.get("state") == "run" else {})
            for o in x.steps
        ]
        x.st, x.changed = "stopped", now()
        record(s, row.get("by") or "IT Factory", "", "Prism Central change stopped", f"{label(x)}: {x.title}"[:400], "the server stopped")
        s.commit()


tasks.HANDLERS["itops"] = lost
tasks.WORDS["itops"] = "IT operations"
tasks.STOPPABLE.add("itops")


def try_account(c: Ctx, acc: str) -> list[dict]:
    """Sign in on every Prism Central with an account, read one subnet and one policy, ask the versions it has and the role of the account. It writes nothing."""
    rows = []
    for pc in sorted(c.s.scalars(select(Element).where(Element.kind == "Prism Central")), key=lambda e: e.name.lower()):
        if not ((pc.meta or {}).get("prism") or {}).get("url"):
            continue
        row = {"pc": pc.name, "ok": False, "said": "", "has": {}, "use": {}, "may": None, "role": ""}
        try:
            with writer(c.s, pc.id, acc or account(c.s)) as get:
                bad = []
                for area in ntnxapi.AREAS:
                    st, ans, _ = get("GET", f"/api/{area}/{ntnxapi.TESTED}/{ntnxapi.PROBE[area]}?$page=0&$limit=1")
                    if st == 401:
                        raise Refused("Prism Central refused the user name or the password.")
                    if st != 200:
                        bad.append(f"{area} ({st})")
                row |= {"ok": not bad, "has": get.has, "use": get.use}
                a = c.s.get(Account, acc or account(c.s))
                may = maywrite.tried(c.s, pc, a.id, get, a.name)  # 2.6b: may it write there? Every part answered to an account that only reads
                row |= {"may": may["may"], "role": may["role"], "said": f"Signs in, but these parts do not answer: {', '.join(bad)}." if bad else may["said"]}
        except (Refused, web.Refused) as e:
            row["said"] = str(e)
        except httpx.HTTPError as e:
            row["said"] = f"It does not answer. {web.why(e)}"
        rows.append(row)
    return rows
