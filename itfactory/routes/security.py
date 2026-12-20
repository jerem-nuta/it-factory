"""2.4a: Security, the protections IT Factory reads (security.py). Reading only: nothing here changes a rule anywhere.

Everyone signed in reaches the Map and Protections, cut by the server: admins and the Security right see everything, a user the rules
that touch their own VMs. Sources and changes, and Read now, are for admins and the Security right.
"""

import re

from fastapi import Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from ..answer import APIRouter
from .. import apps, crypto, k8s, prism, security, tasks
from ..core import Ctx, Stop, client_ip, signed_in
from ..tables import Account, AccountPassword, Element, SecChange, SecGroup, SecMember, SecPolicy, SecRule, SecSource, SecWorkload, new_id

K8S_NAME = re.compile(r"^[a-z0-9]([a-z0-9-]{0,40}[a-z0-9])?$")

router = APIRouter(prefix="/api")


def full(c: Ctx = Depends(signed_in)) -> Ctx:
    """Admins and the Security right."""
    if not (c.is_admin or c.is_security):
        raise Stop(403, "Only admins and the Security right see where Security reads.")
    return c


@router.get("/security/map")
def security_map(ref: str = Query("", max_length=200), c: Ctx = Depends(signed_in)):
    """The Map: GET /api/security/map?ref=wl:<id> | cat:<source>:<category> | net:<cidr>. Empty: where to start."""
    return security.focus(c, ref)


@router.get("/security/find")
def security_find(q: str = Query("", max_length=80), c: Ctx = Depends(signed_in)):
    """Go to: GET /api/security/find?q=web. VMs, applications and categories, subnets, as this person may see them."""
    return security.find(c, q)


@router.get("/security/protections")
def security_protections(c: Ctx = Depends(signed_in)):
    """Protections: every policy this person may see, and Only what needs me."""
    return security.protections(c)


@router.get("/security/policies/{policy_id}")
def security_policy(policy_id: str, c: Ctx = Depends(signed_in)):
    """One policy with its rules and what Flow logs saw on each in 24 hours."""
    return security.policy(c, policy_id)


@router.get("/security/sources")
def security_sources(c: Ctx = Depends(full)):
    """Sources and changes: where Security reads, the last reading, and what each reading changed. Admins and the Security right."""
    return security.sources(c)


@router.post("/security/sources/{source_id}/read")
def security_read(source_id: str, c: Ctx = Depends(full)):
    """Read now: the Prism Central of a source is read again, as at the automatic scan. Admins and the Security right.

    Activity: "Security read now", then what the reading says (Versions read from Prism, Security rules changed).
    """
    x = c.s.get(SecSource, source_id)
    if x is not None and x.kind == "k8s":  # 2.4c: a Kubernetes cluster, read here and now
        c.audit("Security read now", x.name)
        try:
            lines = k8s.read(c.s, x)
        except k8s.Refused as err:
            c.s.commit()
            return {"ok": False, "error": str(err), **security.sources(c)}
        c.s.commit()
        return {"ok": True, "lines": lines, **security.sources(c)}
    e = c.s.get(Element, x.ref) if x is not None and x.ref else None
    if e is None or not ((e.meta or {}).get("prism") or {}).get("url"):
        raise Stop(404, "This source is not read any more.")
    if tasks.live(c.s, "prism", e.id):
        raise Stop(409, f"{e.name} is being read now. Wait for the end: the Running tasks panel shows it.")
    c.audit("Security read now", e.name)
    tid = prism.reading(c.s, e, c.me, c.name, work=False)
    c.s.commit()
    work = tasks.Work(tid)
    try:
        lines = prism.read_with(work, prism.run_one, c.s, e, c.me, client_ip(c.request))
    except prism.Refused as err:
        c.s.commit()
        work.end("stopped" if work.stop else "failed", str(err))
        return {"ok": False, "error": str(err), **security.sources(c)}
    c.s.commit()
    work.end("done", "; ".join(lines)[:600] or "no change")
    return {"ok": True, "lines": lines, **security.sources(c)}


# ---------- 2.4c: Kubernetes clusters (admins and the Security right)

class K8sIn(BaseModel):
    """What the browser sends to test or add a Kubernetes cluster. The token goes to the vault, never into a log."""
    name: str = Field("", max_length=42)
    url: str = Field(max_length=300)
    ca: str = Field("", max_length=20000)  # its own CA, pasted; empty: the CAs published in Certificates
    token: str = Field(min_length=20, max_length=8000)


def _api(c: Ctx, body: K8sIn) -> tuple[k8s.Api, str]:
    url = k8s.check_url(body.url)
    k8s.address_ok(url)
    ca = k8s.valid_ca(body.ca) if body.ca.strip() else ""
    return k8s.Api(url, ca or k8s.web.published_cas(c.s), body.token.strip()), ca


@router.post("/security/k8s/test")
def k8s_test(body: K8sIn, c: Ctx = Depends(full)):
    """Test it: POST /api/security/k8s/test. Who the account is, what it may do, what the cluster has; nothing is kept."""
    api, _ca = _api(c, body)
    try:
        return k8s.test(api)
    except k8s.Refused as e:
        raise Stop(400, str(e)) from None


@router.post("/security/k8s")
def k8s_add(body: K8sIn, c: Ctx = Depends(full)):
    """Add a Kubernetes cluster: POST /api/security/k8s. Admins and the Security right.

    Tested first: an account that can read Secrets or change anything is refused (decision 14). The token is kept as the vault account
    k8s-<name>-read (admins only), then the cluster is read once. Activity: "Kubernetes cluster added".
    """
    name = body.name.strip().lower()
    if not K8S_NAME.match(name):
        raise Stop(400, "The name of the cluster: small letters, digits and dashes, such as cka-lab.")
    if c.s.scalars(select(SecSource).where(SecSource.kind == "k8s", SecSource.name == name)).first():
        raise Stop(409, f"A cluster called {name} is read already.")
    api, ca = _api(c, body)
    try:
        t = k8s.test(api)
    except k8s.Refused as e:
        raise Stop(400, str(e)) from None
    if not t["ok"]:
        raise Stop(409, "This account can do more than read: " + " ".join(t["problems"]), test=t)
    acc_name, i = f"k8s-{name}-read", 1
    taken = {a.name for a in c.s.scalars(select(Account))}
    while acc_name in taken:
        i += 1
        acc_name = f"k8s-{name}-read-{i}"
    acc = Account(id=new_id(), name=acc_name, descr=f"Read-only ServiceAccount of the Kubernetes cluster {name}, for Security", restricted=True)
    c.s.add(acc)
    c.s.flush()
    c.s.add(AccountPassword(account_id=acc.id, env="", secret=crypto.box().seal(body.token.strip(), f"account password:{acc.id}:")))
    src = SecSource(id=new_id(), kind="k8s", ref="", name=name, meta={"url": api.url, "ca": ca, "account": acc.id, "user": t.get("user", ""),
                                                                    "found": t.get("found", {})})
    c.s.add(src)
    c.s.flush()
    c.audit("Kubernetes cluster added", name, f"{api.url}, read as {t.get('user') or 'its ServiceAccount'}, token in the vault as {acc_name}")
    try:
        lines = k8s.read(c.s, src)
    except k8s.Refused as e:
        lines = [str(e)]
    c.s.commit()
    return {"ok": True, "lines": lines, **security.sources(c)}


@router.delete("/security/k8s/{source_id}")
def k8s_remove(source_id: str, c: Ctx = Depends(full)):
    """Stop reading a Kubernetes cluster: DELETE /api/security/k8s/{source_id}. Its vault account stays for the admins to remove."""
    x = c.s.get(SecSource, source_id)
    if x is None or x.kind != "k8s":
        raise Stop(404, "This cluster is not read any more.")
    for m in (SecRule, SecPolicy, SecGroup, SecMember, SecWorkload):
        c.s.execute(delete(m).where(m.source == x.id))
    c.s.execute(delete(SecChange).where(SecChange.source == x.id))
    from .. import k8sinv
    k8sinv.forget(c.s, x.id)  # 2.4d: its inventory and the teams of its namespaces
    apps.forget_k8s(c.s, x.id)  # 2.5e: its component stays, until an admin deletes it
    c.s.delete(x)
    c.audit("Kubernetes cluster removed", x.name)
    c.s.commit()
    return security.sources(c)

