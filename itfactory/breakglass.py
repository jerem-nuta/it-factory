"""2.3c: the break-glass export.

Jerem, 14 December: "a break-glass kit kept offline (master key, emergency password, an encrypted export of the 10 to 20
passwords needed to rebuild the lab)". Item 7 of 2.3, kept in 2.3c on 17 December 08:07.

A maintenance admin ticks the vault accounts that rebuild the lab, types a password for the file twice and a phone code, and
gets one HTML page, it-factory-break-glass-<date>.html. In it: the accounts (passwords, SSH keys, servers), the IT Factory master
key and, if typed, the emergency password, encrypted with AES-256-GCM under a key made from the file's password (PBKDF2-SHA256,
600,000 rounds). The page opens in any browser, offline, without IT Factory: it decrypts with the browser's own WebCrypto, and its
Content-Security-Policy lets it reach nothing. The file is made in memory and never kept on the server. The password of the file
and the emergency password are never kept, logged or shown. Activity records who made it, when, and which accounts are in it.

The ticked accounts are kept (setting "breakglass") with a mark of each one's passwords and key: the page then says which
changed since the last file, and the Maintenance menu shows how many.

Accounts that need someone's approval go in the file without one: a maintenance admin runs the server, its database and its
master key, so the file gives them nothing they could not reach; the export has its own checks (a maintenance admin, a phone
code, Activity).
"""

import base64
import datetime as dt
import hashlib
import html
import json
import os
import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import select

from . import __version__, crypto, totp
from .core import general, get_setting, put_setting, secret_setting, Ctx, Stop
from .tables import Account, AccountPassword, AccountServer, PersonCode, Server, now

KEY = "breakglass"  # {"ids": [...], "master": bool, "last": {"at", "by", "n", "ids", "names", "marks", "keyId", "master", "emergency"}}
WRONG = "breakglass-wrong"  # {keyed hash of the person: [times of wrong phone codes]}
ROUNDS = 600_000  # PBKDF2-SHA256, as OWASP asks in 2023 and after
AAD = "IT Factory break-glass 1"
MOST = 60  # accounts in one file
LEAST = 14  # characters in the password of the file


def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode()


def _key_text() -> tuple[str, str]:
    """The master key as in its file (base64), and its key id."""
    try:
        raw = crypto.load_key()
    except crypto.KeyProblem:
        return "", crypto.box().key_id.hex()
    return _b64(raw), crypto.Box(raw).key_id.hex()


def _passwords(c: Ctx, ids: list[str]) -> dict[str, list[AccountPassword]]:
    out: dict[str, list[AccountPassword]] = {}
    for row in c.s.scalars(select(AccountPassword).where(AccountPassword.account_id.in_(ids)).order_by(AccountPassword.env)):
        out.setdefault(row.account_id, []).append(row)
    return out


def _servers(c: Ctx, ids: list[str]) -> dict[str, list[Server]]:
    out: dict[str, list[Server]] = {}
    for aid, x in c.s.execute(select(AccountServer.account_id, Server).join(Server, Server.id == AccountServer.server_id).where(AccountServer.account_id.in_(ids)).order_by(Server.f)):
        out.setdefault(aid, []).append(x)
    return out


def _mark(a: Account, pws: list[AccountPassword]) -> str:
    """Changes when a password or the SSH key of the account changes."""
    h = hashlib.sha256()
    for p in pws:
        h.update(f"{p.env}\x00{p.changed.isoformat()}\x00".encode())
        h.update(hashlib.sha256(p.secret).digest())
    h.update(hashlib.sha256(a.secret or b"").digest())
    return h.hexdigest()[:20]


def _bucket(s) -> tuple[dict | None, str]:
    """2.5f: the bucket of Restore to any minute, with its keys and the key of its encryption, and a mark of it; None when it was never on.

    Without the key of its encryption nobody reads the bucket, and the server that had it is the one that is lost.
    """
    cfg, raw = get_setting(s, "pitr"), secret_setting(s, "pitr")
    sec = json.loads(raw) if raw else {}
    if not sec.get("pass"):
        return None, ""
    d = {k: cfg.get(k, "") for k in ("endpoint", "bucket", "region", "access")} | {"secret": sec.get("secret", ""), "pass": sec["pass"]}
    return d, hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()[:20]


def _stale(s, last: dict) -> bool:
    """The last file has the master key, and not this bucket, or not its keys of now."""
    return bool(last.get("master")) and _bucket(s)[1] not in ("", last.get("bucket", ""))


def changed(c: Ctx) -> int:
    """How many things changed since the last file: accounts in it, accounts gone, the master key, the bucket of 2.5f. For the Maintenance menu."""
    kept = get_setting(c.s, KEY, {})
    last = kept.get("last")
    if not last:
        return 0
    ids = list(last.get("marks", {}))
    accounts = {a.id: a for a in c.s.scalars(select(Account).where(Account.id.in_(ids)))}
    pws = _passwords(c, ids)
    n = sum(1 for i, m in last["marks"].items() if i not in accounts or _mark(accounts[i], pws.get(i, [])) != m)
    return n + (1 if last.get("master") and last.get("keyId") != crypto.box().key_id.hex() else 0) + _stale(c.s, last)


def view(c: Ctx) -> dict:
    """GET /api/break-glass."""
    kept = get_setting(c.s, KEY, {"ids": [], "master": True, "last": None})
    last = kept.get("last")
    ids = set(kept.get("ids", []))
    accounts = c.s.scalars(select(Account)).all()
    every = [a.id for a in accounts]
    pws, servers = _passwords(c, every), _servers(c, every)
    rows = []
    for a in accounts:
        mine = pws.get(a.id, [])
        newest = max((p.changed for p in mine), default=None)
        rows.append({"id": a.id, "name": a.label, "descr": a.descr, "where": [x.f for x in servers.get(a.id, [])][:4], "more": max(0, len(servers.get(a.id, [])) - 4),
                     "envs": [p.env or "Same everywhere" for p in mine], "key": a.secret is not None, "approval": bool(a.approval),
                     "changed": newest.isoformat(timespec="seconds") if newest else "", "in": a.id in ids,
                     "since": bool(last) and a.id in last.get("marks", {}) and last["marks"][a.id] != _mark(a, mine)})
    rows.sort(key=lambda r: (not r["in"], r["name"].lower()))
    there = {a.id for a in accounts}
    gone = [n for i, n in zip(last.get("ids", []), last.get("names", []), strict=False) if i not in there] if last else []
    key_id = crypto.box().key_id.hex()
    mine = c.s.get(PersonCode, c.me)
    return {"accounts": rows, "master": kept.get("master", True), "keyId": key_id, "keyFile": "/etc/it-factory/master.key",
            "last": {k: last[k] for k in ("at", "by", "n", "names", "master", "emergency")} if last else None,
            "changed": [r["name"] for r in rows if r["since"]], "gone": gone, "keyChanged": bool(last) and bool(last.get("master")) and last.get("keyId") != key_id,
            "bucket": _bucket(c.s)[0] is not None, "bucketChanged": bool(last) and _stale(c.s, last),
            "code": bool(mine and mine.on), "emergencyOn": bool(get_setting(c.s, "emergency", {}).get("on")), "least": LEAST, "most": MOST}


def fresh_code(c: Ctx, code: str, what: str = "Making this file", refused: str = "Break-glass file refused") -> None:
    """A fresh phone code of the person, used once. Five wrong codes in 15 minutes: a pause until 15 minutes after the last.

    2.4b: also for Maintenance, Keys (the vault key, the key shares) and for opening a read-only server from the primary.
    """
    mine = c.s.get(PersonCode, c.me)
    if mine is None or not mine.on or mine.secret is None:
        raise Stop(403, f"{what} needs your phone code, and this account has none. The emergency account cannot "
                        + ("make it" if what == "Making this file" else "do it") + ": sign in with your own maintenance account.")
    who, t = crypto.box().token_hash(c.me), now()
    wrong = get_setting(c.s, WRONG, {})
    times = [x for x in wrong.get(who, []) if dt.datetime.fromisoformat(x) > t - dt.timedelta(minutes=15)]
    if len(times) >= 5:
        wait = int((dt.datetime.fromisoformat(times[-1]) + dt.timedelta(minutes=15) - t).total_seconds() // 60) + 1
        raise Stop(429, f"Too many wrong phone codes. Try again in {wait} minute{'s' if wait > 1 else ''}.")
    step = totp.check(crypto.box().unseal(mine.secret, f"person_code:{c.me}"), code, mine.last_step)
    if step is None:
        wrong[who] = times + [t.isoformat()]
        put_setting(c.s, WRONG, wrong)
        c.audit(refused, "wrong phone code")
        c.s.commit()
        raise Stop(400, "Wrong phone code. Check the time on your phone, and type the next code.")
    mine.last_step = step  # kept now: whatever happens next, this code cannot be used again
    wrong.pop(who, None)
    put_setting(c.s, WRONG, wrong)
    c.s.commit()


_code = fresh_code


def _emergency_ok(c: Ctx, password: str) -> bool:
    e = get_setting(c.s, "emergency", {"on": False, "hash": ""})
    try:
        return bool(e.get("hash")) and PasswordHasher().verify(e["hash"], password)
    except (VerificationError, InvalidHashError):
        return False


def seal(data: dict, password: str) -> dict:
    """The kit encrypted under the password of the file, as the page decrypts it with WebCrypto."""
    salt, iv = os.urandom(16), os.urandom(12)
    key = hashlib.pbkdf2_hmac("sha256", unicodedata.normalize("NFC", password).encode(), salt, ROUNDS, 32)
    return {"v": 1, "rounds": ROUNDS, "aad": AAD, "salt": _b64(salt), "iv": _b64(iv), "data": _b64(AESGCM(key).encrypt(iv, json.dumps(data).encode(), AAD.encode()))}


def open_kit(kit: dict, password: str) -> dict:
    """What the page does, in Python: for the tests and for a check by hand."""
    key = hashlib.pbkdf2_hmac("sha256", unicodedata.normalize("NFC", password).encode(), base64.b64decode(kit["salt"]), kit["rounds"], 32)
    return json.loads(AESGCM(key).decrypt(base64.b64decode(kit["iv"]), base64.b64decode(kit["data"]), kit["aad"].encode()))


def make(c: Ctx, body: dict) -> tuple[str, str]:
    """POST /api/break-glass: the file name and the page. Nothing is kept but the list of accounts and their marks."""
    ids = list(dict.fromkeys(str(x) for x in body.get("ids") or []))
    master = bool(body.get("master"))
    if not ids and not master:
        raise Stop(400, "Tick at least one account, or the master key.")
    if len(ids) > MOST:
        raise Stop(400, f"{MOST} accounts at most in one file: keep the ones that rebuild the lab.")
    password = body.get("password") or ""
    if len(password) < LEAST:
        raise Stop(400, f"The password of the file needs {LEAST} characters or more. A sentence is easier to keep.")
    if password != (body.get("again") or ""):
        raise Stop(400, "The two passwords of the file are not the same.")
    accounts = {a.id: a for a in c.s.scalars(select(Account).where(Account.id.in_(ids)))}
    if len(accounts) != len(ids):
        raise Stop(404, "An account you ticked is no longer in the vault. Read the page again.")
    _code(c, body.get("code") or "")
    emergency = body.get("emergency") or ""
    if emergency and not _emergency_ok(c, emergency):
        c.audit("Break-glass file refused", "not the emergency password")
        c.s.commit()
        raise Stop(400, "This is not the emergency password. Type it again, or leave it empty, with a new phone code.")
    pws, servers, box = _passwords(c, ids), _servers(c, ids), crypto.box()
    t = now().astimezone(_zone())
    rows = []
    for i in ids:
        a = accounts[i]
        rows.append({"name": a.name, "use": a.use, "descr": a.descr, "servers": [{"f": x.f, "ip": x.ip, "env": x.env} for x in servers.get(i, [])],
                     "passwords": [{"env": p.env, "value": box.unseal(p.secret, f"account password:{a.id}:{p.env}")} for p in pws.get(i, [])],
                     "key": box.unseal(a.secret, f"account key:{a.id}") if a.secret is not None else "", "public": a.public_key})
    key_text, key_id = _key_text()
    vault_raw = crypto.load_vault() if master and get_setting(c.s, "vault", {}).get("on") else None  # 2.4b: both keys, once the vault has its own
    bucket, mark = _bucket(c.s) if master else (None, "")  # 2.5f: what opens the bucket of Restore to any minute
    data = {"made": t.isoformat(timespec="seconds"), "madeText": _when(t), "by": c.name, "app": general(c.s)["name"], "server": str(c.request.base_url).rstrip("/"),
            "version": __version__, "accounts": rows, "master": {"key": key_text, "id": key_id, "file": "/etc/it-factory/master.key"} if master else None,
            "vault": {"key": _b64(vault_raw), "id": crypto.vault_id(vault_raw).hex(), "file": "/etc/it-factory/vault/vault.key"} if vault_raw else None,
            "bucket": bucket, "emergency": emergency or None}
    names = [accounts[i].name for i in ids]
    put_setting(c.s, KEY, {"ids": ids, "master": master, "last": {"at": t.isoformat(timespec="seconds"), "by": c.name, "n": len(ids), "ids": ids, "names": names, "master": master,
                                                                 "vault": bool(vault_raw), "bucket": mark,
                                                                 "emergency": bool(emergency), "keyId": key_id, "marks": {i: _mark(accounts[i], pws.get(i, [])) for i in ids}}})
    also = ("; vault key: yes" if vault_raw else "") + ("; bucket of Restore to any minute: yes" if bucket else "")
    c.audit("Break-glass file made", f"{len(ids)} account{'s' if len(ids) != 1 else ''}",
            f"{', '.join(names) or 'no account'}; master key: {'yes' if master else 'no'}{also}; emergency password: {'yes' if emergency else 'no'}")
    c.s.commit()
    head = {"madeText": _when(t), "by": c.name, "n": len(ids), "master": master, "emergency": bool(emergency), "app": data["app"]}
    return f"it-factory-break-glass-{t:%Y-%m-%d}.html", page(head, seal(data, password))


def _zone() -> dt.tzinfo:
    from . import state
    return state.ZONE


def _when(t: dt.datetime) -> str:
    return f"{t.day} {t:%B %Y} at {t:%H:%M}"


def page(head: dict, kit: dict) -> str:
    """The file: one HTML page that opens offline. Its script and its style are allowed by their hashes, and nothing else."""
    script = SCRIPT.strip()
    style = STYLE.strip()
    csp = (f"default-src 'none'; script-src 'sha256-{_b64(hashlib.sha256(script.encode()).digest())}'; style-src 'sha256-{_b64(hashlib.sha256(style.encode()).digest())}'; "
           "base-uri 'none'; form-action 'none'")
    what = f"{head['n']} account{'s' if head['n'] != 1 else ''}" + (", the master key" if head["master"] else "") + (", the emergency password" if head["emergency"] else "")
    return (TEMPLATE.replace("%CSP%", csp).replace("%STYLE%", style).replace("%SCRIPT%", script).replace("%KIT%", json.dumps(kit))
            .replace("%APP%", html.escape(head["app"])).replace("%WHEN%", html.escape(head["madeText"])).replace("%BY%", html.escape(head["by"])).replace("%WHAT%", html.escape(what)))


TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="%CSP%">
<meta name="referrer" content="no-referrer">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%APP% break-glass kit, %WHEN%</title>
<style>%STYLE%</style>
</head>
<body>
<main>
<header>
<h1>%APP% break-glass kit</h1>
<p class="meta">Made on %WHEN% by %BY%. In it: %WHAT%.</p>
</header>
<section id="lock" aria-label="Open the kit">
<p>Type the password of this file. Nothing leaves this computer: the page decrypts the kit itself, and cannot reach any network.</p>
<form id="form" autocomplete="off">
<label for="pw">Password of the file</label>
<div class="row"><input id="pw" type="password" autocomplete="off" spellcheck="false" required autofocus><button id="go" type="submit">Open</button></div>
</form>
<p id="msg" role="alert"></p>
</section>
<div id="kit-view" hidden></div>
</main>
<script type="application/json" id="kit">%KIT%</script>
<script>%SCRIPT%</script>
</body>
</html>
"""

STYLE = """
:root { color-scheme: light; }
body { margin: 0; background: #f4f1ec; color: #1d1b16; font: 16px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
main { max-width: 920px; margin: 0 auto; padding: 32px 24px 60px; }
h1 { font-size: 30px; margin: 0 0 4px; letter-spacing: -0.01em; }
h2 { font-size: 21px; margin: 0 0 8px; }
.meta { margin: 0; color: #5b554a; }
section { background: #fff; border: 1px solid #ddd5c6; border-radius: 14px; padding: 20px 22px; margin-top: 20px; }
label { display: block; font-weight: 600; margin-bottom: 6px; }
.row { display: flex; flex-wrap: wrap; gap: 10px; }
input { flex: 1 1 260px; min-height: 46px; padding: 0 12px; border: 1px solid #8a826f; border-radius: 10px; font: inherit; }
button { min-height: 46px; padding: 0 20px; border: 0; border-radius: 10px; background: #7a1f1f; color: #fff; font: inherit; font-weight: 600; cursor: pointer; }
button.quiet { background: #fff; color: #1d1b16; border: 1px solid #8a826f; }
button:disabled { opacity: 0.6; cursor: default; }
#msg { min-height: 1.5em; margin: 12px 0 0; color: #8a1c1c; font-weight: 600; }
.warn { background: #fff4d6; border-color: #e7c66b; }
dl { display: grid; grid-template-columns: max-content 1fr; gap: 6px 16px; margin: 10px 0 0; }
dt { color: #5b554a; }
dd { margin: 0; min-width: 0; }
code, pre { font: 15px/1.45 ui-monospace, "Cascadia Mono", Menlo, Consolas, monospace; overflow-wrap: anywhere; word-break: break-all; }
code.pw { display: inline-block; padding: 2px 8px; border-radius: 6px; background: #f4f1ec; font-size: 17px; }
pre { white-space: pre-wrap; margin: 0; padding: 10px; border-radius: 8px; background: #f4f1ec; font-size: 12px; }
ul { margin: 0; padding-left: 20px; }
.tools { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 16px; }
.sheet h2 { font-size: 24px; }
@media print {
  body { background: #fff; }
  main { padding: 0; max-width: none; }
  .tools, #lock { display: none; }
  section { break-inside: avoid; border-color: #999; }
  .sheet { break-before: page; }
}
"""

SCRIPT = r"""
(() => {
  const kit = JSON.parse(document.getElementById('kit').textContent);
  const $ = (id) => document.getElementById(id);
  const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
  const el = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  };
  const pair = (dl, k, v) => {
    dl.append(el('dt', '', k));
    const d = el('dd');
    d.append(v);
    dl.append(d);
  };
  if (!window.crypto || !crypto.subtle) {
    $('msg').textContent = 'This browser cannot open the file. Open it from a file on this computer, in a recent Firefox, Chrome, Edge or Safari.';
    $('go').disabled = true;
    return;
  }
  function show(d) {
    const v = $('kit-view');
    const top = el('section', 'warn');
    top.append(el('h2', '', 'Use it only when ' + d.app + ' cannot be used'));
    top.append(el('p', '', 'Then change every password you used here, and make a new file. From ' + d.server + ', ' + d.app + ' ' + d.version + '.'));
    const tools = el('div', 'tools');
    const print = el('button', '', 'Print');
    print.type = 'button';
    print.addEventListener('click', () => window.print());
    const close = el('button', 'quiet', 'Close');
    close.type = 'button';
    close.addEventListener('click', () => location.reload());
    tools.append(print, close);
    top.append(tools);
    v.append(top);
    for (const a of d.accounts) {
      const s = el('section');
      s.append(el('h2', '', a.name + (a.use ? ' · ' + a.use : '')));
      if (a.descr) s.append(el('p', 'meta', a.descr));
      const dl = el('dl');
      if (a.servers.length) {
        const ul = el('ul');
        for (const x of a.servers) ul.append(el('li', '', x.f + (x.ip ? ' (' + x.ip + ')' : '') + (x.env ? ', ' + x.env : '')));
        pair(dl, 'On', ul);
      }
      for (const p of a.passwords) pair(dl, p.env ? 'Password, ' + p.env : 'Password', el('code', 'pw', p.value));
      if (!a.passwords.length && !a.key) pair(dl, 'Password', el('span', '', 'none in the vault'));
      if (a.public) pair(dl, 'SSH public key', el('pre', '', a.public));
      if (a.key) pair(dl, 'SSH private key', el('pre', '', a.key));
      s.append(dl);
      v.append(s);
    }
    if (d.emergency) {
      const s = el('section');
      s.append(el('h2', '', 'Emergency account of ' + d.app));
      const dl = el('dl');
      pair(dl, 'Sign in as', el('code', 'pw', 'emergency'));
      pair(dl, 'Password', el('code', 'pw', d.emergency));
      s.append(dl);
      s.append(el('p', 'meta', 'It signs in without a phone code, when the directory is down. Each sign-in is written in Activity.'));
      v.append(s);
    }
    if (d.master) {
      const s = el('section', 'sheet');
      s.append(el('h2', '', d.app + ' master key'));
      s.append(el('p', '', 'On a sheet of its own: keep it apart from the database backups. Together they open every password; apart, each one is useless.'));
      const dl = el('dl');
      pair(dl, 'Master key', el('code', 'pw', d.master.key || 'not readable on the server when the file was made: take it from your safe copy'));
      pair(dl, 'Key id', el('code', '', d.master.id));
      pair(dl, 'Goes in', el('code', '', d.master.file));
      s.append(dl);
      const how = 'On a new server, before anything else: sudo sh -c \'cat > ' + d.master.file + '\', paste it, press Enter, then Ctrl+D.';
      s.append(el('p', 'meta', how + ' Then restore the last backup: DEPLOYMENT, Migration 2.'));
      v.append(s);
    }
    if (d.vault) {
      const s = el('section', 'sheet');
      s.append(el('h2', '', d.app + ' vault key'));
      s.append(el('p', '', 'The vault has its own key: account passwords, SSH private keys and My secrets open with it. Keep it with the master key, apart from the backups.'));
      const dl = el('dl');
      pair(dl, 'Vault key', el('code', 'pw', d.vault.key));
      pair(dl, 'Key id', el('code', '', d.vault.id));
      pair(dl, 'Goes in', el('code', '', d.vault.file));
      s.append(dl);
      s.append(el('p', 'meta', 'On a new server, after the master key: sudo mkdir -p /etc/it-factory/vault, then sudo sh -c \'cat > ' + d.vault.file + '\', paste it, press Enter, then Ctrl+D.'));
      v.append(s);
    }
    if (d.bucket) {
      const s = el('section', 'sheet');
      s.append(el('h2', '', 'The bucket of Restore to any minute'));
      s.append(el('p', '', 'Every change of ' + d.app + ' of the last 30 days, encrypted. With the master key it gives everything: keep this sheet apart from that one.'));
      const dl = el('dl');
      pair(dl, 'Address', el('code', '', d.bucket.endpoint));
      pair(dl, 'Bucket', el('code', '', d.bucket.bucket));
      pair(dl, 'Region', el('code', '', d.bucket.region));
      pair(dl, 'Access key', el('code', 'pw', d.bucket.access));
      pair(dl, 'Secret key', el('code', 'pw', d.bucket.secret));
      pair(dl, 'Key of its encryption', el('code', 'pw', d.bucket.pass));
      s.append(dl);
      s.append(el('p', 'meta', 'The server is lost: on a new one, sudo bash scripts/rebuild.sh, then type minute. It asks for these lines, and brings back the last second.'));
      v.append(s);
    }
    $('lock').hidden = true;
    v.hidden = false;
  }
  $('form').addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const pw = $('pw').value;
    $('pw').value = '';
    $('go').disabled = true;
    $('msg').textContent = 'Opening...';
    try {
      const enc = new TextEncoder();
      const base = await crypto.subtle.importKey('raw', enc.encode(pw.normalize('NFC')), 'PBKDF2', false, ['deriveKey']);
      const key = await crypto.subtle.deriveKey({ name: 'PBKDF2', hash: 'SHA-256', salt: bytes(kit.salt), iterations: kit.rounds }, base, { name: 'AES-GCM', length: 256 }, false, ['decrypt']);
      const plain = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: bytes(kit.iv), additionalData: enc.encode(kit.aad) }, key, bytes(kit.data));
      $('msg').textContent = '';
      show(JSON.parse(new TextDecoder().decode(plain)));
    } catch (e) {
      $('msg').textContent = 'Wrong password, or the file is damaged. Nothing is shown.';
      $('go').disabled = false;
      $('pw').focus();
    }
  });
})();
"""
