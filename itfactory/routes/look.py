"""General settings, Sign-in page: a picture or the usual characters, a logo, a welcome text, and a notice that people may have to accept before anything opens (system use notice, NIST 800-53 AC-8).

The pictures are served by IT Factory itself, so the sign-in page still loads nothing from outside.
"""

import hashlib

from fastapi import Depends, File, Form, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from ..answer import APIRouter
from .. import pictures
from ..core import EMERGENCY, Ctx, Stop, admin, get_setting, put_setting
from ..tables import Audit, Directory, LookFile, Person, Setting, now

router = APIRouter()
LIMITS = {"pic": (2 * 1024 * 1024, "2 MB"), "logo": (300 * 1024, "300 KB")}
WORDS = {"pic": "picture", "logo": "logo"}
DEFAULT = {"side": "chars", "welcome": "", "notice": "", "accept": False}
# 2.5c: the texts a new IT Factory starts with (Jerem, 18 December 17:06: "write a default notice and welcome text (beta etc ..)"), and the
# ones "Use the default texts" puts back. One that is updated keeps its own, empty or not.
FIRST = {"welcome": "Beta version. The inventory, service accounts and IT operations of the lab, in one place. Sign in with your lab account.",
         "notice": "\n".join(("• Beta: pages can change or be wrong, and data may be reset. Never keep your only copy here.",
                              "• Authorized users only, for work on this lab.",
                              "• Your actions are recorded with your name and IP address, each password you show or copy included.",
                              "• Do not share the passwords you see here.",
                              "• Found a problem? Tell the lab admins."))}


def first_texts(s) -> bool:
    """At the start of a new IT Factory (nothing in Activity, no directory, no sign-in page saved): its sign-in page gets its first texts."""
    if s.get(Setting, "look") is not None or s.scalar(select(Audit.id).limit(1)) is not None or s.scalar(select(Directory.id).limit(1)) is not None:
        return False
    s.execute(insert(Setting).values(key="look", value={**DEFAULT, **FIRST}).on_conflict_do_nothing())  # several servers may start together
    return True


def look(s) -> dict:
    """The sign-in page as everyone sees it, before signing in."""
    v = {**DEFAULT, **get_setting(s, "look", {})}
    files = {f.kind: f for f in s.scalars(select(LookFile))}
    pic = files.get("pic")
    return {"side": v["side"] if pic else "chars", "welcome": v["welcome"], "notice": v["notice"], "accept": bool(v["accept"] and v["notice"]),
            "pic": pic.hash if pic else "", "logo": files["logo"].hash if "logo" in files else ""}


def look_admin(s) -> dict:
    """The same, with the names and sizes of the pictures and the default texts, for General settings."""
    files = {f.kind: f for f in s.scalars(select(LookFile))}
    about = lambda f: f"{f.name}, {f.width} × {f.height} pixels, {max(1, round(len(f.data) / 1024))} KB" if f else ""  # noqa: E731
    v = look(s)
    said = s.scalar(select(func.count()).where(Person.prefs["notice"]["h"].astext == _mark(v["notice"]))) if v["accept"] else 0
    return {**v, "picName": about(files.get("pic")), "logoName": about(files.get("logo")), "first": FIRST, "said": said}


# 2.5d (Jerem, 18 December 20:34: "Once someone accepts the disclaimer you don't have to keep it no ?"): each person accepts the notice once,
# after the right password and before anything opens, and once more when an admin changes its text. Until 2.5c: a tick at each sign-in.

def _mark(text: str) -> str:
    """Which text was accepted."""
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def to_accept(s, person: str) -> str:
    """The notice this person still has to accept; nothing once it is done."""
    v = look(s)
    if not v["accept"]:
        return ""
    p = s.get(Person, person)
    done = get_setting(s, "notice:emergency", {}) if person == EMERGENCY else ((p.prefs or {}) if p is not None else {}).get("notice") or {}
    return "" if done.get("h") == _mark(v["notice"]) else v["notice"]


def accept(s, person: str) -> None:
    """Kept with the person: which text, and when."""
    done = {"h": _mark(look(s)["notice"]), "at": now().isoformat(timespec="seconds")}
    if person == EMERGENCY:
        put_setting(s, "notice:emergency", done)
        return
    p = s.get(Person, person)
    if p is None:
        p = Person(id=person)
        s.add(p)
    p.prefs = {**(p.prefs or {}), "notice": done}


def _read(kind: str, upload: UploadFile) -> LookFile:
    most, words = LIMITS[kind]
    data = upload.file.read(most + 1)
    if len(data) > most:
        raise Stop(400, f"This {WORDS[kind]} is larger than {words}.")
    if not data:
        raise Stop(400, f"This {WORDS[kind]} is empty.")
    try:
        typ, data, w, h = pictures.clean(data)
    except pictures.BadPicture as e:
        raise Stop(400, str(e)) from None
    name = (upload.filename or WORDS[kind]).replace("\\", "/").rsplit("/", 1)[-1][:200]
    return LookFile(kind=kind, type=typ, data=data, hash=hashlib.sha256(data).hexdigest()[:16], name=name, width=w, height=h, changed=now())


@router.post("/api/look")
def save_look(side: str = Form(pattern="^(chars|mine)$"), welcome: str = Form("", max_length=200), notice: str = Form("", max_length=800),
              accept: bool = Form(False), drop_pic: bool = Form(False), drop_logo: bool = Form(False),
              pic: UploadFile | None = File(None), logo: UploadFile | None = File(None), c: Ctx = Depends(admin)):
    """Save look: POST /api/look. Admins only.

    Activity: "Sign-in page changed".
    """
    changes = []
    for kind, upload, drop in (("pic", pic, drop_pic), ("logo", logo, drop_logo)):
        old = c.s.get(LookFile, kind)
        if upload is not None and upload.filename:
            new = _read(kind, upload)
            if old is not None:
                c.s.delete(old)
                c.s.flush()
            c.s.add(new)
            changes.append(f"new {WORDS[kind]}: {new.name}, {new.width} × {new.height}")
        elif drop and old is not None:
            c.s.delete(old)
            changes.append(f"{WORDS[kind]} removed")
    c.s.flush()
    if side == "mine" and c.s.get(LookFile, "pic") is None:
        raise Stop(400, "Choose a picture, or keep the usual characters.")
    welcome, notice = welcome.strip(), notice.strip()
    before = {**DEFAULT, **get_setting(c.s, "look", {})}
    after = {"side": side, "welcome": welcome, "notice": notice, "accept": bool(accept and notice)}
    put_setting(c.s, "look", after)
    changes += [f"{k}: {'on' if after[k] is True else 'off' if after[k] is False else after[k] or 'none'}" for k in ("side", "welcome", "notice", "accept") if before[k] != after[k]]
    if changes:
        c.audit("Sign-in page changed", "", "; ".join(changes)[:900])
    return c.done()


@router.get("/look/{kind}")
def picture(kind: str, v: str = ""):
    """Public: the sign-in page shows it before anyone signs in. Its address changes with it, so browsers may keep it."""
    from .. import db
    if kind not in LIMITS:
        raise Stop(404, "Nothing here.")
    with db.session() as s:
        f = s.get(LookFile, kind)
        if f is None:
            raise Stop(404, "Nothing here.")
        cache = "public, max-age=31536000, immutable" if v == f.hash else "no-cache"
        return Response(f.data, media_type=f.type, headers={"Cache-Control": cache, "Content-Disposition": "inline", "X-Content-Type-Options": "nosniff",
                                                            "Content-Security-Policy": "default-src 'none'; sandbox"})
