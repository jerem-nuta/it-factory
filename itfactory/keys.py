"""2.4b: the keys of IT Factory, as the protection of the read-only server's passwords was agreed on 17 December.

Give the vault its own key: every value of the vault (account passwords, SSH private keys, My secrets, passwords waiting in a
rotation or a reset, booking passwords) sealed again with the vault key, in one transaction: all or nothing. Only once every
copy of IT Factory has the same vault key (scripts/vault-key.sh puts it beside the master key, ha.sh copies it to the full
servers, never to a read-only one).

Key shares: an unlock key, cut in three shares of which any two open (Shamir, over GF(256)). From it comes an X25519 key pair:
its public part seals a copy of both keys kept in the database (the escrow), so a read-only server opens when the primary is
gone; IT Factory keeps only the public part and a fingerprint of each share. A key change seals the escrow again with the same
public part: the shares stay good.

Opening a read-only server from the primary: the read-only server makes a one-time key pair in memory (X25519 and ML-KEM-768),
shows its fingerprint and asks the primary; a maintenance admin compares the fingerprint, gives a fresh phone code, and the
primary seals both keys to that one-time pair (HKDF-SHA256 over both shared secrets, AES-256-GCM). The answer reaches the
read-only server through its copy of the database; only the one-time pair in its memory opens it.
"""

import base64
import datetime as dt
import hashlib
import json
import os
import secrets

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, mlkem, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from sqlalchemy import text

from . import crypto
from .core import Stop, get_setting, put_setting
from .tables import now

B64 = lambda b: base64.b64encode(b).decode()  # noqa: E731
UNB64 = lambda t: base64.b64decode(t.encode())  # noqa: E731
OPEN_HOURS = 12  # decision 1: the vault of a read-only server opens for 12 hours at a time


def pub_raw(k) -> bytes:
    """The raw bytes of a public key (X25519, Ed25519 or ML-KEM-768)."""
    if hasattr(k, "public_bytes_raw"):
        return k.public_bytes_raw()
    return k.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def fingerprint(*parts: bytes) -> str:
    """What two people compare by eye, as the sample shows it: 7F3A 91C2 · 5D0E 44B8 (64 bits of SHA-256)."""
    h = hashlib.sha256(b"".join(parts)).hexdigest()[:16].upper()
    return f"{h[0:4]} {h[4:8]} · {h[8:12]} {h[12:16]}"


# ---------- the vault key

# (table, id column, sealed column, how the place is made from the row) of every value the vault key seals
VAULT_VALUES = [
    ("account_password", ("account_id", "env"), "secret", lambda r: f"account password:{r[0]}:{r[1]}"),
    ("account", ("id",), "secret", lambda r: f"account key:{r[0]}"),
    ("personal_secret", ("id",), "secret", lambda r: f"personal secret:{r[0]}"),
]  # a booking's passwords live a deployment long, inside its run: sealed with the vault key from the move on
VAULT_COLUMNS = [("account", "pending", "account.pending"), ("demand", "handout", "demand.handout")]


def state(s) -> dict:
    """The setting "vault": whether the vault has its own key, its id, when and by whom."""
    return get_setting(s, "vault", {"on": False})


def load_state(s) -> None:
    """At start: seal new vault values with the vault key once the vault has its own key."""
    crypto.VAULT_ON = bool(state(s).get("on"))


def give_vault_key(s, who: str) -> dict:
    """Give the vault its own key: every vault value sealed again with the vault key, in this transaction (all or nothing)."""
    box = crypto.box()
    if not box.vault_id:
        raise Stop(409, "This server has no vault key: run scripts/vault-key.sh on it first (DEPLOYMENT, step 44).")
    if state(s).get("on"):
        raise Stop(409, "The vault has its own key already.")
    from .replication import copies
    vid = box.vault_id.hex()
    others = [x for x in copies(s) if x["alive"] and not x["me"] and x.get("vault") != vid]
    if others:
        raise Stop(409, "Every server must have the same vault key first: " + ", ".join(x["name"] for x in others) + " has not. Run scripts/vault-key.sh --send on this one.")
    n = 0
    for table, ids, col, place in VAULT_VALUES:
        for row in s.execute(text(f"SELECT {', '.join(ids)}, {col} FROM {table} WHERE {col} IS NOT NULL")).all():  # noqa: S608  names from the list above
            blob = bytes(row[-1])
            if blob[:1] == crypto.VAULT:
                continue
            p = place(row)
            new = box.seal_vault(box.unseal_bytes(blob, p), p)
            s.execute(text(f"UPDATE {table} SET {col} = :v WHERE " + " AND ".join(f"{k} = :k{i}" for i, k in enumerate(ids))),  # noqa: S608
                      {"v": new, **{f"k{i}": row[i] for i in range(len(ids))}})
            n += 1
    for table, col, place in VAULT_COLUMNS:
        n += _reseal_column(s, box, table, col, lambda r, place=place: place)
    put_setting(s, "vault", {"on": True, "id": vid, "at": now().isoformat(timespec="minutes"), "by": who, "values": n})
    crypto.VAULT_ON = True
    reseal_escrow(s)
    return {"values": n, "id": vid}


def _reseal_column(s, box, table: str, col: str, place) -> int:
    n = 0
    for rid, blob in s.execute(text(f"SELECT id, {col} FROM {table} WHERE {col} IS NOT NULL")).all():  # noqa: S608  fixed names
        blob = bytes(blob)
        if blob[:1] == crypto.VAULT:
            continue
        p = place((rid,))
        s.execute(text(f"UPDATE {table} SET {col} = :v WHERE id = :i"), {"v": box.seal_vault(box.unseal_bytes(blob, p), p), "i": rid})  # noqa: S608
        n += 1
    return n


# ---------- key shares (Shamir, 2 of 3, over GF(256))

def _gmul(a: int, b: int) -> int:
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = (a << 1) ^ (0x11B if a & 0x80 else 0)
        b >>= 1
    return r & 0xFF


def _ginv(a: int) -> int:
    r = 1
    for _ in range(254):  # a^254 = a^-1 in GF(256)
        r = _gmul(r, a)
    return r


def split(secret: bytes, n: int = 3, k: int = 2) -> list[bytes]:
    """Cut a secret in n shares, any k of which give it back: share i is i, then one byte for each byte of the secret."""
    coef = [[b] + [secrets.randbelow(256) for _ in range(k - 1)] for b in secret]
    out = []
    for x in range(1, n + 1):
        ys = []
        for c in coef:
            y, xp = 0, 1
            for a in c:
                y ^= _gmul(a, xp)
                xp = _gmul(xp, x)
            ys.append(y)
        out.append(bytes([x]) + bytes(ys))
    return out


def join(shares: list[bytes]) -> bytes:
    """The secret back from k shares (Lagrange at 0)."""
    xs = [sh[0] for sh in shares]
    if len(set(xs)) != len(xs):
        raise Stop(400, "The same share was given twice: two different shares are needed.")
    out = []
    for i in range(1, len(shares[0])):
        v = 0
        for j, sh in enumerate(shares):
            num, den = 1, 1
            for m, other in enumerate(shares):
                if m != j:
                    num = _gmul(num, other[0])
                    den = _gmul(den, sh[0] ^ other[0])
            v ^= _gmul(sh[i], _gmul(num, _ginv(den)))
        out.append(v)
    return bytes(out)


ALPHA = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # 32 signs, no 0/O nor 1/I
CHECK_BITS = 44  # 256 bits of the share and 44 bits of check: 60 signs, 15 groups of 4


def share_text(sh: bytes) -> str:
    """A share as people copy it, as the sample shows it: ITF2- then 15 groups of 4 signs (the share and its check)."""
    check = int(hashlib.sha256(sh).hexdigest(), 16) >> (256 - CHECK_BITS)
    v = (int.from_bytes(sh[1:], "big") << CHECK_BITS) | check
    signs = "".join(ALPHA[(v >> (5 * i)) & 31] for i in range(59, -1, -1))
    return f"ITF{sh[0]}-" + "-".join(signs[i:i + 4] for i in range(0, 60, 4))


def share_bytes(textual: str) -> bytes:
    """A share typed back: spaces, dashes and case do not matter; a wrong sign is caught by its check."""
    t = "".join(textual.upper().split()).replace("-", "")
    if not t.startswith("ITF") or len(t) < 4 or not t[3].isdigit():
        raise Stop(400, "This is not a key share: it starts with ITF and its number, such as ITF2-.")
    n, body = int(t[3]), t[4:]
    if n not in (1, 2, 3):
        raise Stop(400, "A key share is numbered 1, 2 or 3.")
    if len(body) != 60:
        raise Stop(400, f"Share {n} is not complete: it has 15 groups of 4 signs.")
    bad = sorted({ch for ch in body if ch not in ALPHA})
    if bad:
        raise Stop(400, f"Share {n} has a sign that is never in a share: {' '.join(bad)} (there is no 0, O, 1 or I).")
    v = 0
    for ch in body:
        v = (v << 5) | ALPHA.index(ch)
    sh = bytes([n]) + (v >> CHECK_BITS).to_bytes(32, "big")
    if int(hashlib.sha256(sh).hexdigest(), 16) >> (256 - CHECK_BITS) != v & ((1 << CHECK_BITS) - 1):
        raise Stop(400, f"Share {n} has a mistake: check it again, sign by sign.")
    return sh


def _unlock_pair(unlock: bytes) -> x25519.X25519PrivateKey:
    seed = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"it-factory unlock key").derive(unlock)
    return x25519.X25519PrivateKey.from_private_bytes(seed)


def _seal_to(pub: x25519.X25519PublicKey, data: bytes, info: bytes) -> dict:
    eph = x25519.X25519PrivateKey.generate()
    k = HKDF(algorithm=hashes.SHA256(), length=32, salt=pub_raw(pub), info=info).derive(eph.exchange(pub))
    nonce = os.urandom(12)
    return {"eph": B64(pub_raw(eph.public_key())), "nonce": B64(nonce), "ct": B64(AESGCM(k).encrypt(nonce, data, info))}


def _open_from(priv: x25519.X25519PrivateKey, box: dict, info: bytes) -> bytes:
    pub = priv.public_key()
    k = HKDF(algorithm=hashes.SHA256(), length=32, salt=pub_raw(pub), info=info).derive(priv.exchange(x25519.X25519PublicKey.from_public_bytes(UNB64(box["eph"]))))
    return AESGCM(k).decrypt(UNB64(box["nonce"]), UNB64(box["ct"]), info)


def _master_bytes() -> bytes:
    return crypto.load_key()


def make_shares(s, who: str, holders: list[str]) -> list[str]:
    """Make the unlock key, cut it in three shares (any two open), one for each holder, and seal a copy of both keys to it. Shown once."""
    unlock = secrets.token_bytes(32)
    pair = _unlock_pair(unlock)
    shares = split(unlock)
    at = now().isoformat(timespec="minutes")
    put_setting(s, "unlock", {"pub": B64(pub_raw(pair.public_key())), "at": at, "by": who,
                              "shares": [{"n": sh[0], "fp": hashlib.sha256(sh).hexdigest()[:16], "holder": h, "at": at} for sh, h in zip(shares, holders, strict=True)]})
    reseal_escrow(s)
    return [share_text(sh) for sh in shares]


def check_share(s, textual: str) -> int:
    """One share typed on a locked read-only server, named at once when it is wrong: its number."""
    u = get_setting(s, "unlock", None)
    if not u:
        raise Stop(409, "No key shares were made on the primary (Maintenance, Keys): this server opens from the primary only.")
    sh = share_bytes(textual)
    if {x["n"]: x["fp"] for x in u["shares"]}.get(sh[0]) != hashlib.sha256(sh).hexdigest()[:16]:
        raise Stop(400, f"Share {sh[0]} is not one of the shares of this IT Factory (or new shares were made since).")
    return sh[0]


def reseal_escrow(s, master: bytes | None = None) -> bool:
    """Seal a copy of both keys to the unlock key's public part (after the shares are made, the vault key given, a key change)."""
    u = get_setting(s, "unlock", None)
    if not u:
        return False
    pub = x25519.X25519PublicKey.from_public_bytes(UNB64(u["pub"]))
    vault = crypto.load_vault()
    raw = json.dumps({"master": B64(master or _master_bytes()), "vault": B64(vault) if vault else ""}).encode()
    put_setting(s, "escrow", {"at": now().isoformat(timespec="minutes"), **_seal_to(pub, raw, b"it-factory escrow")})
    return True


def open_with_shares(s, texts: list[str]) -> tuple[bytes, bytes | None]:
    """Two shares typed on a locked read-only server: both keys, from the escrow kept in the database."""
    u, esc = get_setting(s, "unlock", None), get_setting(s, "escrow", None)
    if not u or not esc:
        raise Stop(409, "No key shares were made on the primary (Maintenance, Keys): this server opens from the primary only.")
    shares = [share_bytes(t) for t in texts if t.strip()]
    if len(shares) < 2:
        raise Stop(400, "Type two shares, from two different people.")
    known = {x["n"]: x["fp"] for x in u["shares"]}
    for sh in shares:
        if known.get(sh[0]) != hashlib.sha256(sh).hexdigest()[:16]:
            raise Stop(400, f"Share {sh[0]} is not one of the shares of this IT Factory (or it was made again since).")
    pair = _unlock_pair(join(shares[:2]))
    if B64(pub_raw(pair.public_key())) != u["pub"]:
        raise Stop(400, "These shares do not open the keys.")
    keys = json.loads(_open_from(pair, esc, b"it-factory escrow"))
    return UNB64(keys["master"]), (UNB64(keys["vault"]) if keys.get("vault") else None)


# ---------- opening a read-only server from the primary

class OneTime:
    """The one-time key pair a locked read-only server keeps in memory while it waits for its keys."""

    def __init__(self):
        self.x = x25519.X25519PrivateKey.generate()
        self.k = mlkem.MLKEM768PrivateKey.generate()
        self.made = now()

    def public(self) -> dict:
        """What the read-only server sends with its ask."""
        return {"x": B64(pub_raw(self.x.public_key())), "k": B64(pub_raw(self.k.public_key())), "fp": self.fp()}

    def fp(self) -> str:
        """The fingerprint shown on the locked page and on the primary."""
        return fingerprint(pub_raw(self.x.public_key()), pub_raw(self.k.public_key()))

    def open(self, answer: dict) -> tuple[bytes, bytes | None, str]:
        """The keys the primary sealed to this pair: (master, vault, until). Anything else, or a copied answer, opens nothing."""
        if answer.get("fp") != self.fp():
            raise Stop(400, "This answer was sealed for another key pair.")
        try:
            shared = self.x.exchange(x25519.X25519PublicKey.from_public_bytes(UNB64(answer["eph"]))) + self.k.decapsulate(UNB64(answer["kem"]))
            key = HKDF(algorithm=hashes.SHA256(), length=32, salt=self.fp().encode(), info=b"it-factory read-only keys").derive(shared)
            keys = json.loads(AESGCM(key).decrypt(UNB64(answer["nonce"]), UNB64(answer["ct"]), self.fp().encode()))
        except Exception:  # noqa: BLE001  any tampering ends here, said once
            raise Stop(400, "The answer does not open with this server's one-time key.") from None
        return UNB64(keys["master"]), (UNB64(keys["vault"]) if keys.get("vault") else None), keys["until"]


def seal_for(public: dict, hours: int = OPEN_HOURS, vault: bool = True) -> dict:
    """On the primary: the keys sealed to a read-only server's one-time pair, after a maintenance admin approved its fingerprint.

    vault False: the master key alone (the inventory, no password), with no time limit; True: the vault key too, for hours.
    """
    x = x25519.X25519PublicKey.from_public_bytes(UNB64(public["x"]))
    k = mlkem.MLKEM768PublicKey.from_public_bytes(UNB64(public["k"]))
    fp = fingerprint(pub_raw(x), pub_raw(k))
    if fp != public.get("fp"):
        raise Stop(400, "The fingerprint does not match the key pair it came with.")
    eph = x25519.X25519PrivateKey.generate()
    kem_secret, kem_ct = k.encapsulate()
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=fp.encode(), info=b"it-factory read-only keys").derive(eph.exchange(x) + kem_secret)
    vkey = crypto.load_vault() if vault else None
    until = (now() + dt.timedelta(hours=hours)).isoformat(timespec="seconds") if vkey else ""
    data = json.dumps({"master": B64(_master_bytes()), "vault": B64(vkey) if vkey else "", "until": until}).encode()
    nonce = os.urandom(12)
    return {"fp": fp, "eph": B64(pub_raw(eph.public_key())), "kem": B64(kem_ct), "nonce": B64(nonce), "ct": B64(AESGCM(key).encrypt(nonce, data, fp.encode())),
            "until": until}


# ---------- who asks: the identity of a read-only server

def identity() -> ed25519.Ed25519PrivateKey:
    """A new identity key, made on the read-only server when it is added; its public part is kept on the primary."""
    return ed25519.Ed25519PrivateKey.generate()


def signed(priv: ed25519.Ed25519PrivateKey, body: dict) -> dict:
    """An ask, signed by the read-only server: the primary checks it with the public part it keeps."""
    raw = json.dumps(body, sort_keys=True).encode()
    return {"body": body, "sig": B64(priv.sign(raw))}


def check_signed(pub_b64: str, msg: dict) -> dict:
    """The body of a signed ask, or Stop when the signature is not of this server."""
    try:
        ed25519.Ed25519PublicKey.from_public_bytes(UNB64(pub_b64)).verify(UNB64(msg["sig"]), json.dumps(msg["body"], sort_keys=True).encode())
    except Exception:  # noqa: BLE001
        raise Stop(403, "This ask is not signed by the read-only server it names.") from None
    return msg["body"]
