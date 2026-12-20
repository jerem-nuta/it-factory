"""Phone code of each person (My account, Phone code), and the sign-in rules of General settings."""

from fastapi import Depends
from pydantic import BaseModel, Field

from ..answer import APIRouter
from .. import crypto, totp
from ..core import Ctx, MFA_RULES, Stop, admin, general, put_setting, rules, signed_in
from ..tables import Directory, PersonCode, now

router = APIRouter(prefix="/api")


def must_have(c: Ctx) -> bool:
    """Whether the sign-in rule asks this person for a phone code."""
    rule = rules(c.s)["mfa"]
    return rule == "all" or (rule == "admin" and c.is_admin)


def my_code(c: Ctx) -> dict:
    """What the Phone code page shows. Sign-ins through Authentik or another provider get their code there."""
    d = c.s.get(Directory, c.row.dir_id)
    mine = c.s.get(PersonCode, c.me)
    on = bool(mine and mine.on)
    return {"rule": rules(c.s)["mfa"], "on": on, "left": len(mine.recovery) if on else 0, "must": must_have(c),
            "here": bool(d) and d.type in ("Active Directory", "LDAP")}


def _mine(c: Ctx) -> PersonCode:
    if c.row.dir_id == "local":
        raise Stop(403, "The emergency account has no phone code: it must work when all else fails.")
    d = c.s.get(Directory, c.row.dir_id)
    if d is None or d.type not in ("Active Directory", "LDAP"):
        raise Stop(403, f"You sign in through {d.name if d else 'a provider'}: it asks for its own second step.")
    if rules(c.s)["mfa"] == "no":
        raise Stop(403, "Phone codes are not used here at the moment.")
    mine = c.s.get(PersonCode, c.me)
    if mine is None:
        mine = PersonCode(person=c.me)
        c.s.add(mine)
    return mine


@router.post("/code/start")
def start(c: Ctx = Depends(signed_in)):
    """A new secret, kept apart until its first code is right: the phone already set up keeps working until then."""
    mine, secret = _mine(c), totp.new_secret()
    mine.next = crypto.box().seal(secret, f"person_code.next:{c.me}")
    c.s.commit()
    return {"key": secret, "uri": totp.uri(secret, c.me, general(c.s)["name"])}


class CodeIn(BaseModel):
    """What the browser sends to POST /api/code/confirm."""
    code: str = Field(min_length=6, max_length=12)


@router.post("/code/confirm")
def confirm(body: CodeIn, c: Ctx = Depends(signed_in)):
    """Confirm: POST /api/code/confirm. Anyone signed in.

    Activity: "Phone code changed", "Phone code turned on".
    """
    mine = _mine(c)
    if not mine.next:
        raise Stop(409, "Start again: scan a new picture first.")
    box = crypto.box()
    secret = box.unseal(mine.next, f"person_code.next:{c.me}")
    step = totp.check(secret, body.code)
    if step is None:
        off = totp.apart(secret, body.code)  # 2.5g
        raise Stop(400, totp.apart_words(off) if off else "Wrong code. Check the time on your phone, and try the next code.")
    was_on, codes = mine.on, totp.recovery_codes()
    mine.secret, mine.next, mine.on, mine.last_step, mine.changed = box.seal(secret, f"person_code:{c.me}"), None, True, step, now()
    mine.recovery = [box.token_hash(totp.clean(x)) for x in codes]
    c.audit("Phone code changed" if was_on else "Phone code turned on")
    return c.done(codes=codes)


@router.post("/code/recovery")
def new_recovery(c: Ctx = Depends(signed_in)):
    """New recovery: POST /api/code/recovery. Anyone signed in.

    Activity: "New recovery codes".
    """
    mine = _mine(c)
    if not mine.on:
        raise Stop(409, "Turn the phone code on first.")
    codes = totp.recovery_codes()
    mine.recovery = [crypto.box().token_hash(totp.clean(x)) for x in codes]
    c.audit("New recovery codes")
    return c.done(codes=codes)


@router.delete("/code")
def turn_off(c: Ctx = Depends(signed_in)):
    """Turn off: DELETE /api/code. Anyone signed in.

    Activity: "Phone code turned off".
    """
    if must_have(c):
        raise Stop(403, "The admins require a phone code for you: it stays on.")
    mine = c.s.get(PersonCode, c.me)
    if mine is not None:
        c.s.delete(mine)
        c.audit("Phone code turned off")
    return c.done()


class PersonIn(BaseModel):
    """What the browser sends to POST /api/code/reset."""
    person: str = Field(min_length=3, max_length=320)


@router.post("/code/reset")
def reset(body: PersonIn, c: Ctx = Depends(admin)):
    """After a lost phone: the person sets up a new code at the next sign-in, when one is required."""
    mine = c.s.get(PersonCode, body.person)
    if mine is None:
        raise Stop(404, "This person has no phone code.")
    c.s.delete(mine)
    c.audit("Phone code reset", body.person)
    return c.done()


class RulesIn(BaseModel):
    """What the browser sends to PUT /api/signin-rules."""
    mfa: str = Field(pattern="^(no|choose|admin|all)$")
    idle: int = Field(ge=5, le=480)
    pause: int = Field(ge=5, le=60)


@router.put("/signin-rules")
def save_rules(body: RulesIn, c: Ctx = Depends(admin)):
    """Save rules: PUT /api/signin-rules. Admins only.

    Activity: "Sign-in rules changed".
    """
    before = rules(c.s)
    put_setting(c.s, "signin", body.model_dump())
    if before != body.model_dump():
        c.audit("Sign-in rules changed", "", f"Phone code: {MFA_RULES[body.mfa]}. Sign out after {body.idle} minutes. Pause of {body.pause} minutes after 5 wrong tries.")
    return c.done()
